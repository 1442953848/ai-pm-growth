"""SQLite persistence for the AI PM Growth product."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_DB = ROOT / "data" / "product.db"
CONTENT_DIR = ROOT / "content"
SEED_SKILLS = CONTENT_DIR / "skills.json"
SEED_CURRICULUM = CONTENT_DIR / "curriculum.json"
SEED_PROJECTS = CONTENT_DIR / "projects.json"
SEED_DIAGNOSTIC = CONTENT_DIR / "diagnostic.json"
CREDENTIAL_POLICY = CONTENT_DIR / "credential_policy.json"
CREDENTIAL_FRAMEWORK = CONTENT_DIR / "credential_framework.json"
ASSESSMENT_RUBRIC = CONTENT_DIR / "assessment_rubric.json"
VERSION_FILE = ROOT / "VERSION.json"


def db_path() -> Path:
    return Path(os.getenv("APP_DB_PATH", DEFAULT_DB))


@contextmanager
def connection(path: Path | None = None):
    target = path or db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
    finally:
        conn.close()


def init_db(path: Path | None = None) -> None:
    with connection(path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT UNIQUE NOT NULL,
                display_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'learner',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                csrf_token TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS profiles (
                user_id TEXT PRIMARY KEY,
                target_city TEXT NOT NULL DEFAULT '成都',
                target_role TEXT NOT NULL DEFAULT '企业 AI 应用产品经理',
                target_salary TEXT NOT NULL DEFAULT '18-25K',
                weekly_hours INTEGER NOT NULL DEFAULT 11,
                industry_background TEXT NOT NULL DEFAULT '',
                pace TEXT NOT NULL DEFAULT 'standard',
                onboarding_complete INTEGER NOT NULL DEFAULT 0,
                public_token TEXT UNIQUE,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS skill_scores (
                user_id TEXT NOT NULL,
                skill_id TEXT NOT NULL,
                score REAL NOT NULL DEFAULT 1,
                source TEXT NOT NULL DEFAULT 'baseline',
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (user_id, skill_id),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS task_progress (
                user_id TEXT NOT NULL,
                week INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'available',
                evidence TEXT NOT NULL DEFAULT '',
                reflection TEXT NOT NULL DEFAULT '',
                gate_checks TEXT NOT NULL DEFAULT '[]',
                attempts INTEGER NOT NULL DEFAULT 0,
                score REAL,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (user_id, week),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                template_id TEXT NOT NULL,
                name TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'draft',
                problem TEXT NOT NULL DEFAULT '',
                prd_url TEXT NOT NULL DEFAULT '',
                code_url TEXT NOT NULL DEFAULT '',
                demo_url TEXT NOT NULL DEFAULT '',
                eval_summary TEXT NOT NULL DEFAULT '',
                retro TEXT NOT NULL DEFAULT '',
                gate_checks TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS task_artifacts (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                week INTEGER NOT NULL,
                title TEXT NOT NULL,
                original_name TEXT NOT NULL,
                stored_path TEXT NOT NULL,
                sha256 TEXT NOT NULL,
                size_bytes INTEGER NOT NULL,
                mime_type TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (user_id, week)
                    REFERENCES task_progress(user_id, week) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                company TEXT NOT NULL DEFAULT '',
                title TEXT NOT NULL,
                source_url TEXT NOT NULL DEFAULT '',
                source_kind TEXT NOT NULL DEFAULT 'manual',
                jd_text TEXT NOT NULL,
                analysis_json TEXT NOT NULL DEFAULT '{}',
                captured_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS applications (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                job_id TEXT,
                company TEXT NOT NULL DEFAULT '',
                title TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'saved',
                resume_version TEXT NOT NULL DEFAULT '',
                applied_at TEXT,
                next_action TEXT NOT NULL DEFAULT '',
                next_action_at TEXT,
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS activity (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                detail_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS ai_runs (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                run_kind TEXT NOT NULL,
                subject_id TEXT NOT NULL DEFAULT '',
                prompt_version TEXT NOT NULL,
                provider TEXT NOT NULL,
                model TEXT NOT NULL,
                mode TEXT NOT NULL,
                status TEXT NOT NULL,
                input_json TEXT NOT NULL DEFAULT '{}',
                output_json TEXT NOT NULL DEFAULT '{}',
                latency_ms INTEGER NOT NULL DEFAULT 0,
                input_tokens INTEGER,
                output_tokens INTEGER,
                error_code TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS user_model_configs (
                user_id TEXT PRIMARY KEY,
                provider TEXT NOT NULL,
                base_url TEXT NOT NULL,
                model TEXT NOT NULL,
                api_key_encrypted TEXT NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 1,
                last_test_status TEXT,
                last_test_at TEXT,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS tutor_messages (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                week INTEGER NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS mentor_messages (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                page TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS intel_items (
                id TEXT PRIMARY KEY,
                source_id TEXT NOT NULL,
                source_name TEXT NOT NULL,
                source_tier TEXT NOT NULL DEFAULT 'B',
                title TEXT NOT NULL,
                url TEXT UNIQUE NOT NULL,
                summary TEXT NOT NULL DEFAULT '',
                published_at TEXT NOT NULL,
                fetched_at TEXT NOT NULL,
                skill_ids_json TEXT NOT NULL DEFAULT '[]',
                matched_keywords_json TEXT NOT NULL DEFAULT '[]',
                why_relevant TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS intel_state (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS briefing_feedback (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                week INTEGER NOT NULL,
                source_id TEXT NOT NULL,
                useful INTEGER NOT NULL,
                reason TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
            CREATE INDEX IF NOT EXISTS idx_tasks_user ON task_progress(user_id);
            CREATE INDEX IF NOT EXISTS idx_projects_user ON projects(user_id);
            CREATE INDEX IF NOT EXISTS idx_task_artifacts_user
                ON task_artifacts(user_id, week, created_at);
            CREATE INDEX IF NOT EXISTS idx_jobs_user ON jobs(user_id);
            CREATE INDEX IF NOT EXISTS idx_applications_user
                ON applications(user_id, updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_ai_runs_user ON ai_runs(user_id, run_kind, created_at);
            CREATE INDEX IF NOT EXISTS idx_tutor_messages_user
                ON tutor_messages(user_id, week, created_at);
            CREATE INDEX IF NOT EXISTS idx_mentor_messages_user
                ON mentor_messages(user_id, created_at);
            CREATE INDEX IF NOT EXISTS idx_intel_published
                ON intel_items(published_at DESC);
            CREATE INDEX IF NOT EXISTS idx_intel_source
                ON intel_items(source_id, published_at DESC);
            CREATE INDEX IF NOT EXISTS idx_briefing_feedback_user
                ON briefing_feedback(user_id, week, source_id);
            """
        )
        ensure_column(conn, "task_progress", "ai_review_json", "TEXT NOT NULL DEFAULT '{}'")
        ensure_column(conn, "task_progress", "ai_review_id", "TEXT")
        ensure_column(conn, "task_progress", "review_attempts", "INTEGER NOT NULL DEFAULT 0")
        ensure_column(conn, "projects", "ai_review_json", "TEXT NOT NULL DEFAULT '{}'")
        ensure_column(conn, "projects", "ai_review_id", "TEXT")
        ensure_column(conn, "projects", "reviewed_hash", "TEXT")
        ensure_column(conn, "task_progress", "draft_evidence", "TEXT NOT NULL DEFAULT ''")
        ensure_column(conn, "task_progress", "draft_reflection", "TEXT NOT NULL DEFAULT ''")
        ensure_column(conn, "task_progress", "step_progress_json", "TEXT NOT NULL DEFAULT '[]'")
        ensure_column(conn, "task_progress", "time_spent_seconds", "INTEGER NOT NULL DEFAULT 0")
        ensure_column(conn, "task_progress", "public_visible", "INTEGER NOT NULL DEFAULT 0")
        ensure_column(conn, "projects", "public_visible", "INTEGER NOT NULL DEFAULT 0")
        ensure_column(conn, "profiles", "diagnostic_json", "TEXT NOT NULL DEFAULT '{}'")
        conn.commit()


def ensure_column(conn: sqlite3.Connection, table: str, column: str, ddl: str) -> None:
    existing = {
        row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
    }
    if column not in existing:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def load_curriculum() -> dict:
    return json.loads(SEED_CURRICULUM.read_text(encoding="utf-8"))


def load_skills() -> list[dict]:
    return json.loads(SEED_SKILLS.read_text(encoding="utf-8"))


def load_project_templates() -> list[dict]:
    return json.loads(SEED_PROJECTS.read_text(encoding="utf-8"))


def load_diagnostic() -> dict:
    return json.loads(SEED_DIAGNOSTIC.read_text(encoding="utf-8"))


def load_credential_policy() -> dict:
    return json.loads(CREDENTIAL_POLICY.read_text(encoding="utf-8"))


def load_credential_framework() -> dict:
    return json.loads(CREDENTIAL_FRAMEWORK.read_text(encoding="utf-8"))


def load_assessment_rubric() -> dict:
    return json.loads(ASSESSMENT_RUBRIC.read_text(encoding="utf-8"))


def load_version_info() -> dict:
    return json.loads(VERSION_FILE.read_text(encoding="utf-8"))
