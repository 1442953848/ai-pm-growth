# Privacy

AI PM Growth is local-first by default.

## Data stored

The application stores account, profile, task, project, job, application,
conversation, review, portfolio, and industry-cache data in the configured
SQLite database. Uploaded evidence files live in the configured artifact root.
Model API keys are encrypted separately.

No analytics, telemetry, advertising SDK, or third-party tracking is included.

## Outbound requests

The application makes outbound requests only when:

- it refreshes the fixed official RSS/Atom sources;
- a signed-in user imports an explicitly supplied public job URL;
- a signed-in user configures and invokes an external model provider.

User-supplied job URLs are checked to block loopback, private, link-local, and
reserved destinations. Industry feeds use a fixed domain allowlist.

## Public content

Published portfolios require an explicit share action. Tasks and projects are
private by default and must be individually marked public. Revoking sharing or
rotating the token invalidates the previous public URL immediately.

## User control

Authenticated users can export their structured data and delete their account.
Account deletion cascades through user-owned learning data. API keys are never
included in the export.

## Operator responsibility

Anyone deploying the software is responsible for HTTPS, access control,
backups, retention policy, and any local privacy or regulatory obligations.
