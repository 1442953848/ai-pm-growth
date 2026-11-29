# Security Policy

## Supported versions

Security fixes are applied to the latest `main` branch. The project is currently
pre-1.0 and does not maintain multiple release branches.

## Reporting a vulnerability

Please do not open a public issue for vulnerabilities involving authentication,
credential exposure, cross-user access, SSRF, prompt injection, or public
portfolio exposure.

Use GitHub's private vulnerability reporting / Security Advisories for this
repository. Include:

- affected version or commit;
- reproduction steps;
- expected and actual behavior;
- whether user data or credentials may have been exposed;
- a minimal proof of concept, if safe to share.

## Operational security

- Do not commit `.env`, `data/*.db`, `data/.model_encryption_key`, backups, or
  logs.
- API keys configured by users are encrypted at rest. The encryption key must
  be backed up separately.
- Put a production deployment behind HTTPS. The Docker image intentionally
  binds to `0.0.0.0` inside the container; expose it only through a controlled
  reverse proxy or private network.
- The built-in SQLite deployment is intended for personal or small trusted
  installations, not a multi-tenant high-concurrency service.
