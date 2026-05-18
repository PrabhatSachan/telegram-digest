# Contributing

This is a personal-use project. Contributions are welcome but the bar is high — every change must be useful to a solo operator running this on their own Telegram account.

---

## Ground rules

- **No new dependencies without justification.** Each dependency is a maintenance burden. If the standard library covers it, use the standard library.
- **Tests are not optional.** Every new feature needs tests. Every bug fix needs a test that catches the bug before the fix.
- **No breaking changes to `.env.example`.** Adding new optional variables is fine. Renaming or removing required variables is a breaking change — needs a major version bump and a migration note in CHANGELOG.md.
- **Privacy first.** Nothing that causes message data to leave the operator's machine without explicit opt-in.

---

## How to contribute

1. Fork the repo
2. Create a branch: `feature/your-feature` or `fix/your-fix`
3. Write a failing test first (RED)
4. Write the implementation (GREEN)
5. Refactor if needed — test must stay green
6. Open a pull request against `main`

---

## Running tests

```bash
pip install -r requirements.txt
python -m pytest tests/ -v
```

All 37 tests must pass before a PR is reviewed.

---

## Reporting bugs

Open an issue with:
- Python version (`python --version`)
- Operating system
- Steps to reproduce
- Expected behaviour vs actual behaviour
- Relevant log lines from `logs/YYYY-MM-DD.log`

Do not include your session string, API credentials, or any message content in issues.
