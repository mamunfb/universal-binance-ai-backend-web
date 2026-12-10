
### 2026-12-10 07:38 BST — Explicit freshness status added to run records
- Commit: pending; the fix adds `freshness` to executed phase records and uses `UNKNOWN` when an upstream freshness value is not supplied. Unexecuted prerequisite phases use `NOT_EXECUTED`.
- Deployment: Not yet deployed; GitHub push and Render verification follow after commit.
- Tests: Targeted run-all/dashboard/phase/mode tests passed `37`; full suite passed `609`. Python compilation, dashboard JavaScript syntax, and `git diff --check` passed.
- Evidence checked: The dashboard phase detail now displays freshness separately from execution timing and source URLs. No execution timestamp is interpreted as market-data freshness.
- Remaining limitation: Most current providers do not expose a measured freshness age, so `UNKNOWN` remains the honest value until source-specific freshness is available. Authenticated owner smoke tests still require the existing browser session.
- Next step: Push the fix, verify Render deployment and live protected boundary, then continue source-specific freshness audit.
