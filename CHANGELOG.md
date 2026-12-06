# Changelog

All notable changes are documented here. The format follows Keep a Changelog
and the project follows Semantic Versioning once a public release is created.

## [0.1.3] - 2026-12-06

### Changed

- Updated safety and evaluation guidance to combine static evals, production
  monitoring, and adversarial auditing.
- Reinforced per-metric hard gates so an improved average score cannot hide a
  regression in a critical metric.
- Added AI-generated-code security review, supply-chain scanning, and human
  review requirements to the release checklist.
- Updated the technology radar with Adopt/Trial/Assess decisions for current
  official evaluation and API changes.
- Added repeatable monthly source checking, offline curriculum building, and a
  single curriculum regression command.

## [0.1.2] - 2026-11-30

### Added

- Added an explicit four-level credential architecture: self-study record,
  portfolio evidence, independent human assessment, and accredited personnel
  certification.
- Added a formal assessment blueprint with weighted dimensions, evidence
  requirements, minimum-section rules, and a prohibition on treating internal AI
  review as certification.
- Added public benchmark mapping to SFIA, DigComp, UNESCO AI competency
  frameworks, ACM/IEEE-CS/AAAI CS2023, ISO/IEC 17024, and official vendor AI
  certification pages.
- The UI now exposes benchmark alignment, current maturity, and the exact
  requirements missing before formal credentialing.

## [0.1.1] - 2026-11-30

### Changed

- Added an explicit non-accredited credential policy to the API, web interface,
  source documentation, README, and release notes.
- Clarified that the 24-week route is an editorial hypothesis rather than an
  institutionally accredited curriculum.
- Clarified that source traceability, project evidence, certificates, credits,
  employment outcomes, and third-party verification are distinct claims.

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

### Content integrity

- Added an explicit non-accredited credential policy in source, API, UI, README,
  and release documentation. The curriculum does not claim institutional
  endorsement, certificates, credits, employment outcomes, or third-party
  verification.
