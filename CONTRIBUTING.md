# Contributing

## Development setup

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8787
```

Open `http://127.0.0.1:8787`, create a local account, and complete onboarding.

## Tests

```bash
python -m unittest -v
python scripts/test_labs.py
node --check static/app.js
python scripts/ui_smoke.py
```

`scripts/ui_smoke.py` uses Playwright. Set `BROWSER_EXECUTABLE` if Chromium is
installed at a non-default location.

## Pull request expectations

- Keep changes focused and explain the user problem.
- Add or update tests for API, authorization, persistence, or failure-path
  changes.
- Do not include database files, API keys, tokens, screenshots containing
  personal data, or generated user data.
- Update documentation when setup, configuration, privacy, or deployment
  behavior changes.
- Preserve the service-side gates: model output cannot self-approve evidence,
  mutate permissions, or bypass CSRF or ownership checks.

## Product contribution principles

- Information comes before assignment: show the evidence, examples, and
  decision rules before asking the learner to produce output.
- Automation must expose its sources and failure state.
- Do not fabricate user evidence, employment outcomes, or model-backed results.
- Optimize for a beginner who does not know what to search for next.
