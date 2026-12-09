import pytest
from fastapi.testclient import TestClient

from app import auth, main
from app.config import settings


@pytest.fixture(autouse=True)
def owner_credentials(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "development")
    monkeypatch.setattr(settings, "owner_username", "owner")
    monkeypatch.setattr(settings, "owner_password", "correct-horse-battery")
    monkeypatch.setattr(settings, "owner_password_hash", "")
    monkeypatch.setattr(settings, "session_secret", "test-session-secret")
    monkeypatch.setattr(settings, "session_ttl_hours", 12)
    monkeypatch.setattr(settings, "session_cookie_secure", False)
    monkeypatch.setattr(settings, "personal_api_key", "")
    monkeypatch.setattr(settings, "login_max_attempts", 5)
    monkeypatch.setattr(settings, "login_window_minutes", 15)
    monkeypatch.setattr(settings, "login_lock_minutes", 15)
    auth.login_limiter.reset()
    yield
    auth.login_limiter.reset()


@pytest.fixture
def client():
    return TestClient(main.app)


def login(client, password="correct-horse-battery", next_path="/dashboard"):
    return client.post(
        "/login",
        data={"username": "owner", "password": password, "next": next_path},
        follow_redirects=False,
    )


def test_dashboard_redirects_to_login(client):
    response = client.get("/dashboard", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login?next=/dashboard"


def test_login_page_renders(client):
    response = client.get("/login")
    assert response.status_code == 200
    assert "Sign in" in response.text
    assert 'name="password"' in response.text


def test_login_sets_session_and_dashboard_loads(client):
    response = login(client)
    assert response.status_code == 303
    assert response.headers["location"] == "/dashboard"
    assert auth.SESSION_COOKIE_NAME in response.cookies
    dashboard = client.get("/dashboard")
    assert dashboard.status_code == 200
    assert "Binance AI Market Research" in dashboard.text


def test_wrong_password_is_rejected(client):
    response = login(client, password="wrong-password")
    assert response.status_code == 401
    assert "Invalid username or password" in response.text
    assert client.get("/dashboard", follow_redirects=False).status_code == 303


def test_wrong_username_is_rejected(client):
    response = client.post(
        "/login",
        data={"username": "someone", "password": "correct-horse-battery"},
        follow_redirects=False,
    )
    assert response.status_code == 401


def test_open_redirect_is_replaced_with_dashboard(client):
    response = login(client, next_path="//evil.example/steal")
    assert response.status_code == 303
    assert response.headers["location"] == "/dashboard"


def test_logout_clears_session(client):
    login(client)
    assert client.get("/dashboard").status_code == 200
    response = client.post("/logout", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    assert client.get("/dashboard", follow_redirects=False).status_code == 303


def test_session_cookie_authorizes_api(client, monkeypatch):
    monkeypatch.setattr(settings, "personal_api_key", "k" * 40)
    assert client.get("/api/v1/history/collector/status").status_code == 401
    login(client)
    response = client.get("/api/v1/history/collector/status")
    assert response.status_code == 200


def test_login_rate_limit_blocks_after_failures(client):
    for _ in range(5):
        assert login(client, password="wrong-password").status_code == 401
    response = login(client)
    assert response.status_code == 429
    assert "Too many failed attempts" in response.text


def test_login_disabled_when_no_password_configured(client, monkeypatch):
    monkeypatch.setattr(settings, "owner_password", "")
    monkeypatch.setattr(settings, "owner_password_hash", "")
    page = client.get("/login")
    assert page.status_code == 503
    assert "Login is not configured" in page.text


def test_password_hash_round_trip():
    stored = auth.hash_password("a-strong-password", iterations=10_000)
    assert stored.startswith("pbkdf2_sha256$")
    assert auth.verify_password("a-strong-password", password_hash=stored)
    assert not auth.verify_password("wrong", password_hash=stored)


def test_tampered_session_token_is_rejected():
    token = auth.create_session_token("owner")
    body, signature = token.rsplit(".", 1)
    replacement = "A" if signature[-1] != "A" else "B"
    tampered = body + "." + signature[:-1] + replacement
    assert auth.verify_session_token(tampered) is None


def test_expired_session_token_is_rejected():
    token = auth.create_session_token("owner", now=1_000_000)
    assert auth.verify_session_token(token) is None
