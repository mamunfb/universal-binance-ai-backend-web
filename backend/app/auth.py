"""Single-owner session authentication for the private dashboard.

The API keeps its Bearer-key authentication for AI clients. This module adds a
browser login for the owner: PBKDF2 password verification, a signed HttpOnly
session cookie, and an in-memory brute-force limiter.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import html
import json
import secrets
import time
from dataclasses import dataclass, field

from fastapi import Request

from app.config import settings

SESSION_COOKIE_NAME = "ubai_session"
_PBKDF2_ALGORITHM = "pbkdf2_sha256"
_FALLBACK_SECRET = secrets.token_bytes(32)


def hash_password(password: str, *, iterations: int = 600_000) -> str:
    """Return a salted PBKDF2-SHA256 password hash."""
    if not password:
        raise ValueError("password must not be empty")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return "$".join(
        (
            _PBKDF2_ALGORITHM,
            str(iterations),
            base64.b64encode(salt).decode("ascii"),
            base64.b64encode(digest).decode("ascii"),
        )
    )


def verify_password(
    password: str, *, password_hash: str = "", plain_password: str = ""
) -> bool:
    """Verify a password against a stored hash, or a dev-only plain value."""
    if password_hash:
        try:
            algorithm, iterations, salt_b64, digest_b64 = password_hash.split("$", 3)
            if algorithm != _PBKDF2_ALGORITHM:
                return False
            salt = base64.b64decode(salt_b64)
            expected = base64.b64decode(digest_b64)
            actual = hashlib.pbkdf2_hmac(
                "sha256", password.encode("utf-8"), salt, int(iterations)
            )
            return hmac.compare_digest(actual, expected)
        except (TypeError, ValueError):
            return False
    if plain_password:
        return hmac.compare_digest(
            password.encode("utf-8"), plain_password.encode("utf-8")
        )
    return False


def login_configured() -> bool:
    """Return True when an owner password is configured."""
    return bool(settings.owner_password_hash or settings.owner_password)


def _session_secret() -> bytes:
    value = (
        settings.session_secret
        or settings.personal_api_key
        or settings.owner_password_hash
        or settings.owner_password
    )
    return value.encode("utf-8") if value else _FALLBACK_SECRET


def _b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _b64decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def create_session_token(username: str, *, now: float | None = None) -> str:
    """Create a signed, expiring session token."""
    issued = int(now if now is not None else time.time())
    payload = {
        "sub": username,
        "iat": issued,
        "exp": issued + settings.session_ttl_hours * 3600,
    }
    body = _b64encode(
        json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    signature = hmac.new(
        _session_secret(), body.encode("ascii"), hashlib.sha256
    ).digest()
    return f"{body}.{_b64encode(signature)}"


def verify_session_token(token: str | None) -> dict | None:
    """Validate a session token and return its payload, or None."""
    if not token or "." not in token:
        return None
    body, signature = token.rsplit(".", 1)
    expected = hmac.new(
        _session_secret(), body.encode("ascii"), hashlib.sha256
    ).digest()
    try:
        supplied = _b64decode(signature)
    except (TypeError, ValueError):
        return None
    if _b64encode(supplied) != signature:
        return None
    if not hmac.compare_digest(supplied, expected):
        return None
    try:
        payload = json.loads(_b64decode(body).decode("utf-8"))
    except (TypeError, ValueError, UnicodeDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    if payload.get("sub") != settings.owner_username:
        return None
    try:
        expires_at = int(payload.get("exp", 0))
    except (TypeError, ValueError):
        return None
    if expires_at < int(time.time()):
        return None
    return payload


def session_from_request(request: Request) -> dict | None:
    """Return the verified session payload for a request, or None."""
    return verify_session_token(request.cookies.get(SESSION_COOKIE_NAME))


def safe_next_path(value: str | None) -> str:
    """Allow only local absolute paths as post-login destinations."""
    if not value or not value.startswith("/") or value.startswith("//"):
        return "/dashboard"
    if "\\" in value or "\n" in value or "\r" in value:
        return "/dashboard"
    return value


@dataclass
class LoginRateLimiter:
    """Track failed logins per client address in process memory."""

    failures: dict[str, list[float]] = field(default_factory=dict)
    locked_until: dict[str, float] = field(default_factory=dict)

    def _now(self) -> float:
        return time.monotonic()

    def is_locked(self, key: str) -> bool:
        until = self.locked_until.get(key)
        if until is None:
            return False
        if until <= self._now():
            self.reset_key(key)
            return False
        return True

    def record_failure(self, key: str) -> None:
        now = self._now()
        window = settings.login_window_minutes * 60
        attempts = [item for item in self.failures.get(key, []) if now - item < window]
        attempts.append(now)
        self.failures[key] = attempts
        if len(attempts) >= settings.login_max_attempts:
            self.locked_until[key] = now + settings.login_lock_minutes * 60

    def reset_key(self, key: str) -> None:
        self.failures.pop(key, None)
        self.locked_until.pop(key, None)

    def reset(self) -> None:
        self.failures.clear()
        self.locked_until.clear()


login_limiter = LoginRateLimiter()


def client_key(request: Request) -> str:
    """Return the direct client address used for login rate limiting."""
    return request.client.host if request.client else "unknown"


def render_login_page(
    *,
    next_path: str = "/dashboard",
    error: str = "",
    configured: bool = True,
    app_name: str = "Universal Binance AI Backend",
) -> str:
    """Render the self-contained dark-theme login page."""
    safe_next = html.escape(next_path, quote=True)
    safe_name = html.escape(app_name)
    if not configured:
        notice = (
            '<p class="notice error">Login is not configured. Set '
            "OWNER_PASSWORD_HASH and SESSION_SECRET on the server, then reload "
            "this page.</p>"
        )
        form = ""
    else:
        notice = f'<p class="notice error">{html.escape(error)}</p>' if error else ""
        form = f"""
      <form method="post" action="/login" autocomplete="on">
        <input type="hidden" name="next" value="{safe_next}">
        <label for="username">Username</label>
        <input id="username" name="username" type="text" autocomplete="username" required autofocus>
        <label for="password">Password</label>
        <input id="password" name="password" type="password" autocomplete="current-password" required>
        <button type="submit">Sign in</button>
      </form>"""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sign in · {safe_name}</title>
<style>
:root{{color-scheme:dark;font:15px system-ui;background:#0b1020;color:#e8edf8}}
*{{box-sizing:border-box}}
body{{margin:0;min-height:100vh;display:grid;place-items:center;padding:22px}}
.card{{width:100%;max-width:380px;background:#151d32;border:1px solid #293653;border-radius:14px;padding:26px}}
h1{{font-size:21px;margin:0 0 6px}}
p.sub{{color:#aab8d0;margin:0 0 20px;font-size:14px}}
label{{display:block;color:#aebbd2;font-size:13px;margin:14px 0 6px}}
input{{width:100%;padding:12px;border-radius:8px;border:1px solid #354565;background:#0e172a;color:#eef}}
input:focus{{outline:2px solid #315fe7;border-color:#315fe7}}
button{{width:100%;margin-top:20px;padding:12px;border:0;border-radius:8px;background:#315fe7;color:#fff;font-weight:650;font-size:15px;cursor:pointer}}
button:hover{{background:#3f6cf0}}
.notice{{padding:10px 12px;border-radius:8px;font-size:14px;margin:0 0 8px}}
.notice.error{{background:#3a1d2a;border:1px solid #7a2f47;color:#ffc7d6}}
.foot{{color:#7f8da8;font-size:12px;margin-top:18px;line-height:1.5}}
</style>
</head>
<body>
<main class="card">
  <h1>{safe_name}</h1>
  <p class="sub">Private research dashboard</p>
  {notice}{form}
  <p class="foot">This page is for the project owner only. AI clients use their own Bearer API keys.</p>
</main>
</body>
</html>"""
