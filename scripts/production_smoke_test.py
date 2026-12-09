#!/usr/bin/env python3
"""Run read-only smoke checks against a deployed Universal Binance AI Backend."""

import argparse
import os
import sys

import httpx


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=os.getenv("UBAI_BASE_URL"), required=False)
    parser.add_argument("--username", default=os.getenv("UBAI_USERNAME"), required=False)
    parser.add_argument("--password", default=os.getenv("UBAI_PASSWORD"), required=False)
    args = parser.parse_args()
    if not args.base_url or not args.username or not args.password:
        parser.error("provide --base-url, --username and --password, or UBAI_BASE_URL/UBAI_USERNAME/UBAI_PASSWORD")

    base = args.base_url.rstrip("/")
    checks: list[tuple[str, bool, str, str]] = []
    with httpx.Client(follow_redirects=False, timeout=90) as client:
        health = client.get(f"{base}/health")
        checks.append(("health", health.status_code == 200 and health.json().get("status") == "ok", str(health.status_code), "PASS"))

        login = client.post(f"{base}/login", data={"username": args.username, "password": args.password})
        checks.append(("login", login.status_code == 303 and bool(client.cookies), str(login.status_code), "PASS"))

        dashboard = client.get(f"{base}/dashboard")
        checks.append(("dashboard", dashboard.status_code == 200 and "Live data source status" in dashboard.text, str(dashboard.status_code), "PASS"))

        preflight = client.get(f"{base}/api/v1/research/preflight")
        preflight_data = preflight.json()
        fallback = preflight_data.get("capabilities", {}).get("public_snapshot_fallback", {})
        checks.append(("preflight", preflight.status_code == 200 and fallback.get("status") == "CONFIGURED", str(preflight.status_code), "PASS"))

        snapshot = client.get(f"{base}/api/v1/markets/global/snapshot?per_page=3")
        snapshot_data = snapshot.json()
        snapshot_ok = snapshot.status_code == 200 and snapshot_data.get("source") in {
            "CoinGecko public API", "CoinPaprika public API fallback"
        } and len(snapshot_data.get("items", [])) <= 3
        nested_error = snapshot_data.get("error", {}).get("details", {}).get("error", {})
        snapshot_rate_limited = snapshot.status_code == 429 and (
            snapshot_data.get("error", {}).get("code") == "PUBLIC_SNAPSHOT_RATE_LIMITED"
            or nested_error.get("code") == "PUBLIC_SNAPSHOT_RATE_LIMITED"
        )
        checks.append(("public_snapshot", snapshot_ok or snapshot_rate_limited, str(snapshot.status_code), "PASS" if snapshot_ok else "WARN" if snapshot_rate_limited else "FAIL"))

    failed = [name for name, ok, _, _ in checks if not ok]
    for name, ok, detail, label in checks:
        print(f"{label if ok else 'FAIL'} {name} ({detail})")
    if failed:
        print("Failed checks: " + ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
