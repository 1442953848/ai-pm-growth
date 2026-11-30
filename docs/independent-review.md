# Independent review log

An independent review session inspected the product as a release candidate rather
than as the implementation author. Its strongest objection was structural: the
product had made learning more information-rich, but several claims were still
only documentation or presenter text.

## Release-blocking findings and resolution

| Finding | Resolution | Current evidence |
|---|---|---|
| Seven “labs” contained only README instructions | All seven now have source code, bundled data, executable entry points, and tests | `python scripts/test_labs.py` |
| Keyword-only prose could pass fallback review | Task review now requires an uploaded supported file, validates ownership and checksum, and rejects unsupported prose structure | `test_keyword_only_evidence_cannot_pass_rule_review`, `test_task_artifacts_and_conversations_can_be_cleared` |
| Beginner baseline was an unexplained 0-5 slider | Ten scenario questions now produce a calibrated eight-dimension baseline and retain the raw answer record | `/api/diagnostic`, `test_scenario_diagnostic_sets_calibrated_baseline` |
| Weeks 21-24 had no application workflow | Added application pipeline CRUD, resume version, next action, interview notes, and status counts | `test_application_pipeline_crud` |
| Portfolio published every passed item | Visibility is now item-level; content changes reset publication; public API filters private items | `test_public_portfolio_requires_explicit_share` |
| Information package could become another wall of text | Added three required takeaways, collapsed knowledge cards, worked example, and explicit relevance feedback | Task information package and briefing-feedback API |
| Git repository was not independently publishable | Initialized a standalone `main` repository; generated data, secrets, build files, and screenshots from tests are ignored | `git add --dry-run`, `.gitignore` |
| CI omitted hands-on labs and browser behavior | CI now runs all Lab suites, desktop/mobile Playwright smoke, and a Docker build | `.github/workflows/ci.yml` |

## Remaining external release actions

- Create or select a GitHub repository.
- Authenticate Git/GitHub for the owner account.
- Push the initial commit and wait for CI.
- Create the `v0.1.0` tag after CI passes.

Those actions require the repository owner’s external account and remote URL.
The local project intentionally does not fabricate them.

## Post-release credential audit

A user review identified that the editorial 24-week route had no external
institutional accreditation. That criticism is valid and the product must not
imply otherwise.

The project now exposes a machine-readable `non_accredited` policy in
`content/credential_policy.json`, surfaces it on the home/auth screen and content
center, documents the distinction between traceable sources and institutional
endorsement, and adds the disclaimer to the public release notes.

The product still does not issue certificates, credits, degrees, professional
qualifications, employment guarantees, or third-party credential verification.
