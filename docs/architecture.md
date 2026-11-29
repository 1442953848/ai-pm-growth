# Architecture

## Runtime shape

```text
Browser SPA
  ├── dashboard / path / evidence workbench
  ├── project and job workflows
  ├── portfolio and account lifecycle
  ├── model settings
  └── industry intelligence
        │
        ▼
FastAPI application
  ├── session authentication + CSRF
  ├── deterministic gates and ownership rules
  ├── AI orchestration with schema validation
  ├── curated learning-brief builder
  ├── official RSS/Atom intelligence collector
  └── public portfolio API
        │
        ▼
SQLite
  ├── users / sessions / profiles / skills
  ├── task progress / drafts / reviews / artifact metadata
  ├── projects / jobs / applications / activity / AI runs
  ├── tutor and mentor conversations
  └── industry-intelligence cache
```

## Trust boundaries

1. The browser never receives stored model API keys.
2. Every user-owned query is scoped by `user_id`.
3. Mutation endpoints require a session-bound CSRF token.
4. User-supplied public job URLs go through strict public-network validation.
5. Industry feeds are fixed, non-user-editable sources in a domain allowlist.
6. AI output is structured, schema-checked, recorded, and never granted authority
   to bypass evidence or project gates.
7. Public portfolio access exists only after an explicit share action, and only
   items individually marked public are included.

## Information pipeline

```text
Curated library + official feeds
→ task-to-chapter mapping
→ relevance ranking
→ summaries, excerpts and citations
→ task brief
→ learner judgment, practice and evidence
```

The brief remains available when the configured model provider is unavailable.
The interface labels deterministic fallbacks and does not claim they are model
judgments.

## Persistence

SQLite keeps the project easy to self-host. Schema initialization is idempotent
and includes additive migrations for earlier local databases. Backups use the
SQLite backup API and are excluded from Git. Uploaded evidence files live under
the configured artifact root and are removed with the owning task or account.

## Scaling boundary

This version is intentionally optimized for one person or a small trusted group.
A multi-tenant public deployment should move sessions and business data to a
managed database, isolate background jobs, use object storage for uploads, and
add centralized rate limiting and observability.
