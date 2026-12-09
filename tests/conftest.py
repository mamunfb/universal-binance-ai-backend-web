"""Keep the test suite independent from a developer's local production .env."""

import os


# These values must be set before any test imports app.config.settings.
# Assignment is intentional: a shell-level production .env must not leak into tests.
os.environ["APP_ENV"] = "testing"
os.environ["PERSONAL_API_KEY"] = ""
os.environ["AI_CLIENT_API_KEYS"] = "{}"
