# Release process

## v0.1.0 public preview gate

1. `python -m unittest -v` passes.
2. `python scripts/test_labs.py` passes.
3. `node --check static/app.js` passes.
4. Playwright browser smoke passes against a fresh database.
5. `pip check` reports no broken requirements.
6. `ruff check .`, `pip-audit -r requirements.lock`, and Bandit medium/high
   checks pass.
7. `git diff --cached --check` passes.
8. Secret and local-path scans return no matches.
9. The staged file list contains no database, logs, encryption key, generated
   build artifact, or personal evidence.
10. GitHub Actions passes on the initial commit.
11. README contains the real repository URL after the remote exists.

## First release

```bash
git tag -a v0.1.0 -m "AI PM Growth v0.1.0 public preview"
git push origin main
git push origin v0.1.0
```

Create a GitHub release from the tag describing it as a public preview. Include
the supported Python version, known limitations, and screenshots.

## Post-release

- Keep the default branch protected after the first release.
- Require CI before merge.
- Use Dependabot PRs for dependency updates.
- Add migration notes before any persistent-schema change.
- Never attach a real user database or model encryption key to a release.
