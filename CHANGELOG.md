# Changelog

All notable changes are documented here. The format follows Keep a Changelog
and the project follows Semantic Versioning once a public release is created.

## [Unreleased]

### Added

- Information-first task briefs generated from the curated learning library.
- Automatic official-source industry intelligence with relevance classification.
- Per-user model configuration with encrypted API keys.
- Full CRUD and ownership checks for projects, jobs, task drafts, and profiles.
- Public portfolio token rotation and revocation.
- Account data export and account deletion.
- Independent dogfooding reports, browser smoke tests, Docker, and CI.

### Security

- CSRF checks for mutations, server-side sessions, PBKDF2 password hashing,
  strict public URL validation for user-supplied job links, and a fixed-domain
  allowlist for industry feeds.
