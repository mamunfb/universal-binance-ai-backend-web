"""Generate a PBKDF2 password hash for OWNER_PASSWORD_HASH.

Usage:
    PYTHONPATH=backend python scripts/hash_password.py "your-strong-password"
"""

import getpass
import sys

from app.auth import hash_password


def main() -> int:
    password = sys.argv[1] if len(sys.argv) > 1 else getpass.getpass("Password: ")
    if len(password) < 12:
        print("Use a password of at least 12 characters.", file=sys.stderr)
        return 2
    print(hash_password(password))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
