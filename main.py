"""AI PM Growth product API and web application."""

from __future__ import annotations

import base64
import hashlib
import ipaddress
import json
import os
import secrets
import shutil
import socket
import threading
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import markdown
from fastapi import Cookie, Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ai_service import AIService
from auth import (
    SESSION_COOKIE,
    SESSION_DAYS,
    authenticate,
    create_session,
    create_user,
    require_csrf,
    require_user,
)
from db import (
    connection,
    init_db,
    load_assessment_rubric,
    load_credential_framework,
    load_credential_policy,
    load_curriculum,
    load_diagnostic,
    load_project_templates,
    load_skills,
    load_version_info,
)
from intel import (
    intel_snapshot,
    refresh_intel,
    start_background_refresh,
    start_refresh_scheduler,
)
from learning_brief import build_task_briefing
from llm import ModelConfig, ModelUnavailable, parse_json_object
from secrets_store import decrypt_secret, encrypt_secret
from web_import import ImportErrorSafe, fetch_public_html

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
SOURCE_REGISTRY = ROOT / "content" / "source_registry.json"
TEACHING_ROOT = ROOT / "content" / "library"
APP_VERSION = "0.1.3"
MAX_ARTIFACT_BYTES = 2_000_000
ARTIFACT_MIME_TYPES = {
    ".md": "text/markdown",
    ".txt": "text/plain",
    ".json": "application/json",
    ".csv": "text/csv",
    ".py": "text/x-python",
    ".html": "text/html",
    ".sql": "application/sql",
}


def artifact_root() -> Path:
    return Path(os.getenv("APP_ARTIFACT_ROOT", ROOT / "data" / "artifacts"))

AUTH_ATTEMPTS: dict[str, list[float]] = {}
AUTH_LOCK = threading.Lock()


def check_auth_rate(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    client_key = forwarded.split(",", 1)[0].strip() if forwarded else (
        request.client.host if request.client else "unknown"
    )
    now = time.monotonic()
    with AUTH_LOCK:
        attempts = [value for value in AUTH_ATTEMPTS.get(client_key, []) if now - value < 600]
        if len(attempts) >= 12:
            raise HTTPException(status_code=429, detail="登录尝试过多，请稍后再试")
        attempts.append(now)
        AUTH_ATTEMPTS[client_key] = attempts
    return client_key


def clear_auth_rate(client_key: str) -> None:
    with AUTH_LOCK:
        AUTH_ATTEMPTS.pop(client_key, None)


def validate_model_base_url(base_url: str, provider: str) -> str:
    normalized = base_url.rstrip("/")
    parsed = urlparse(normalized)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("模型地址必须是有效的 http/https URL")
    if parsed.username or parsed.password:
        raise ValueError("模型地址不能包含用户名或密码")
    allow_private = os.getenv("ALLOW_PRIVATE_MODEL_BASE_URL", "0") == "1"
    local_ollama = provider == "ollama" and parsed.hostname in {
        "localhost",
        "127.0.0.1",
        "::1",
    }
    if parsed.scheme == "http" and not (allow_private or local_ollama):
        raise ValueError("远程模型必须使用 HTTPS；本地模型需启用 ALLOW_PRIVATE_MODEL_BASE_URL")
    try:
        addresses = {
            ipaddress.ip_address(item[4][0])
            for item in socket.getaddrinfo(parsed.hostname, parsed.port or 443)
        }
    except socket.gaierror as exc:
        raise ValueError("模型地址无法解析") from exc
    if not allow_private and not local_ollama:
        for address in addresses:
            if (
                address.is_private
                or address.is_loopback
                or address.is_link_local
                or address.is_reserved
            ):
                raise ValueError("为安全起见，不允许使用私网模型地址")
    return normalized


def set_session_cookie(
    request: Request, response: Response, token: str
) -> None:
    forwarded_proto = request.headers.get("x-forwarded-proto", "")
    secure = forwarded_proto == "https" or request.url.scheme == "https"
    response.set_cookie(
        SESSION_COOKIE,
        token,
        httponly=True,
        samesite="lax",
        secure=secure,
        max_age=SESSION_DAYS * 24 * 3600,
        path="/",
    )


class RegisterRequest(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=200)
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=2, max_length=40)


class LoginRequest(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=200)
    password: str = Field(min_length=1, max_length=128)


class OnboardingRequest(BaseModel):
    target_role: str = Field(min_length=2, max_length=100)
    target_city: str = Field(default="成都", max_length=40)
    target_salary: str = Field(default="18-25K", max_length=40)
    weekly_hours: int = Field(ge=3, le=40)
    industry_background: str = Field(default="", max_length=500)
    pace: str = Field(default="standard", pattern="^(slow|standard|sprint)$")
    baseline: dict[str, int] = Field(default_factory=dict)
    diagnostic_answers: dict[str, int] | None = None


class ProfileUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=40)
    target_role: str = Field(min_length=2, max_length=100)
    target_city: str = Field(default="成都", max_length=40)
    target_salary: str = Field(default="18-25K", max_length=40)
    weekly_hours: int = Field(ge=3, le=40)
    industry_background: str = Field(default="", max_length=500)
    pace: str = Field(default="standard", pattern="^(slow|standard|sprint)$")


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class AccountDeleteRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    confirmation: str = Field(min_length=1, max_length=40)


class TaskReviewRequest(BaseModel):
    evidence: str = Field(min_length=60, max_length=20_000)
    reflection: str = Field(min_length=20, max_length=5_000)
    gate_checks: list[str] = Field(min_length=1, max_length=10)
    artifact_ids: list[str] = Field(min_length=1, max_length=10)


class TaskDraftRequest(BaseModel):
    evidence: str = Field(default="", max_length=20_000)
    reflection: str = Field(default="", max_length=5_000)
    step_progress: list[int] = Field(default_factory=list, max_length=20)
    time_spent_seconds: int = Field(default=0, ge=0, le=86400)


class TaskSubmitRequest(BaseModel):
    review_id: str = Field(min_length=8, max_length=64)


class ArtifactUploadRequest(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    filename: str = Field(min_length=1, max_length=255)
    content_base64: str = Field(min_length=1, max_length=3_000_000)


class TutorQuestion(BaseModel):
    question: str = Field(min_length=2, max_length=2_000)


class MentorQuestion(BaseModel):
    question: str = Field(min_length=2, max_length=2_000)
    page: str = Field(default="dashboard", max_length=40)


class BriefingFeedbackRequest(BaseModel):
    source_id: str = Field(min_length=1, max_length=300)
    useful: bool
    reason: str = Field(default="", max_length=500)


class PortfolioShareRequest(BaseModel):
    rotate: bool = False


class PortfolioVisibilityRequest(BaseModel):
    kind: str = Field(pattern="^(task|project)$")
    item_id: str = Field(min_length=1, max_length=64)
    visible: bool


class ProjectCreate(BaseModel):
    template_id: str
    name: str = Field(min_length=2, max_length=100)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    problem: str | None = Field(default=None, max_length=10_000)
    prd_url: str | None = Field(default=None, max_length=2_000)
    code_url: str | None = Field(default=None, max_length=2_000)
    demo_url: str | None = Field(default=None, max_length=2_000)
    eval_summary: str | None = Field(default=None, max_length=10_000)
    retro: str | None = Field(default=None, max_length=10_000)
    gate_checks: list[str] | None = Field(default=None, max_length=20)
    status: str | None = Field(default=None, pattern="^(draft|review|ready)$")


class JobCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    company: str = Field(default="", max_length=200)
    source_url: str = Field(default="", max_length=2_000)
    jd_text: str = Field(default="", max_length=100_000)


class JobUpdate(JobCreate):
    pass


class ApplicationCreate(BaseModel):
    job_id: str | None = Field(default=None, max_length=64)
    company: str = Field(default="", max_length=200)
    title: str = Field(min_length=2, max_length=200)
    status: str = Field(
        default="saved",
        pattern="^(saved|applied|screening|interview|offer|rejected|withdrawn)$",
    )
    resume_version: str = Field(default="", max_length=100)
    applied_at: str | None = Field(default=None, max_length=40)
    next_action: str = Field(default="", max_length=500)
    next_action_at: str | None = Field(default=None, max_length=40)
    notes: str = Field(default="", max_length=5000)


class ApplicationUpdate(BaseModel):
    company: str | None = Field(default=None, max_length=200)
    title: str | None = Field(default=None, min_length=2, max_length=200)
    status: str | None = Field(
        default=None,
        pattern="^(saved|applied|screening|interview|offer|rejected|withdrawn)$",
    )
    resume_version: str | None = Field(default=None, max_length=100)
    applied_at: str | None = Field(default=None, max_length=40)
    next_action: str | None = Field(default=None, max_length=500)
    next_action_at: str | None = Field(default=None, max_length=40)
    notes: str | None = Field(default=None, max_length=5000)


class CoachRequest(BaseModel):
    refresh: bool = True


class ModelSettingsRequest(BaseModel):
    provider: str = Field(pattern="^(moonshot|openai-compatible|ollama)$")
    base_url: str = Field(min_length=8, max_length=500)
    model: str = Field(min_length=1, max_length=200)
    api_key: str = Field(default="", max_length=1000)
    enabled: bool = True


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def project_content_hash(project: dict) -> str:
    payload = {
        field: project.get(field, "")
        for field in (
            "name",
            "problem",
            "prd_url",
            "code_url",
            "demo_url",
            "eval_summary",
            "retro",
        )
    }
    gates = project.get("gate_checks") or []
    if isinstance(gates, str):
        try:
            gates = json.loads(gates)
        except json.JSONDecodeError:
            gates = []
    payload["gate_checks"] = sorted(gates)
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def record_ai_run(
    *,
    user_id: str,
    run_kind: str,
    subject_id: str,
    input_payload: dict,
    result,
) -> str:
    run_id = uuid.uuid4().hex
    with connection() as conn:
        conn.execute(
            """
            INSERT INTO ai_runs(
                id, user_id, run_kind, subject_id, prompt_version,
                provider, model, mode, status, input_json, output_json,
                latency_ms, input_tokens, output_tokens, error_code, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'completed', ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                user_id,
                run_kind,
                subject_id,
                result.prompt_version,
                result.provider,
                result.model,
                result.mode,
                json.dumps(input_payload, ensure_ascii=False),
                json.dumps(result.output, ensure_ascii=False),
                result.latency_ms,
                result.input_tokens,
                result.output_tokens,
                result.error_code,
                utc_now(),
            ),
        )
        conn.commit()
    return run_id


def curriculum_weeks() -> list[dict]:
    return load_curriculum()["weeks"]


def score_diagnostic(answers: dict[str, int]) -> tuple[dict[str, float], dict]:
    diagnostic = load_diagnostic()
    questions = diagnostic["questions"]
    expected = {item["id"] for item in questions}
    if set(answers) != expected:
        raise HTTPException(status_code=422, detail="必须完成全部入门诊断")
    totals: dict[str, float] = {}
    maximums: dict[str, float] = {}
    for question in questions:
        skill_id = question["skill_id"]
        allowed = {option["score"] for option in question["options"]}
        value = answers[question["id"]]
        if value not in allowed:
            raise HTTPException(status_code=422, detail="诊断选项无效")
        totals[skill_id] = totals.get(skill_id, 0) + value
        maximums[skill_id] = maximums.get(skill_id, 0) + max(allowed)
    baseline = {
        skill["id"]: round(
            totals.get(skill["id"], 0)
            / maximums.get(skill["id"], 1)
            * 5,
            1,
        )
        for skill in load_skills()
    }
    return baseline, {
        "version": diagnostic["version"],
        "answers": answers,
        "computed_baseline": baseline,
    }


def ensure_task_rows(user_id: str) -> None:
    with connection() as conn:
        existing = {
            row["week"]
            for row in conn.execute(
                "SELECT week FROM task_progress WHERE user_id = ?", (user_id,)
            )
        }
        if len(existing) == 24:
            return
        for week in curriculum_weeks():
            if week["week"] not in existing:
                conn.execute(
                    "INSERT INTO task_progress(user_id, week, status) VALUES (?, ?, ?)",
                    (user_id, week["week"], "available" if week["week"] == 1 else "locked"),
                )
        conn.commit()


def current_week(user_id: str) -> int:
    ensure_task_rows(user_id)
    with connection() as conn:
        rows = conn.execute(
            "SELECT week, status FROM task_progress WHERE user_id = ? ORDER BY week",
            (user_id,),
        ).fetchall()
    for row in rows:
        if row["status"] != "passed":
            return row["week"]
    return 24


def user_bundle(user: dict) -> dict:
    user_id = user.get("user_id") or user.get("id")
    with connection() as conn:
        profile = dict(
            conn.execute(
                "SELECT * FROM profiles WHERE user_id = ?", (user_id,)
            ).fetchone()
        )
        scores = [
            dict(row)
            for row in conn.execute(
                "SELECT skill_id, score, source FROM skill_scores WHERE user_id = ?",
                (user_id,),
            )
        ]
    return {
        "user": {
            "id": user_id,
            "email": user["email"],
            "display_name": user["display_name"],
            "role": user["role"],
        },
        "csrf": user["csrf_token"],
        "profile": profile,
        "skills": scores,
    }


def resource_index() -> list[dict]:
    if not TEACHING_ROOT.exists():
        return []
    candidates: list[Path] = []
    candidates.extend(sorted(TEACHING_ROOT.glob("*.md")))
    candidates.extend(sorted((TEACHING_ROOT / "配套实例册").glob("*.md")))
    candidates.extend(sorted((TEACHING_ROOT / "labs").glob("*/README.md")))
    resources = []
    for path in candidates:
        if path.name in {"教材合订本.md", "README.md"}:
            continue
        text = path.read_text(encoding="utf-8")
        heading = next(
            (
                line.removeprefix("#").strip()
                for line in text.splitlines()
                if line.startswith("# ")
            ),
            path.stem,
        )
        relative = path.relative_to(TEACHING_ROOT)
        resource_id = str(relative.with_suffix("")).replace("\\", "/")
        resources.append(
            {
                "id": resource_id,
                "title": heading,
                "path": str(relative),
                "kind": (
                    "实例"
                    if "配套实例册" in str(relative)
                    else "项目"
                    if "labs" in str(relative)
                    else "教材"
                ),
            }
        )
    return resources


@asynccontextmanager
async def app_lifespan(_app: FastAPI):
    start_refresh_scheduler()
    yield


def build_app(
    db_path: Path | None = None,
    ai_service: AIService | None = None,
) -> FastAPI:
    if db_path:
        os.environ["APP_DB_PATH"] = str(db_path)
    init_db(db_path)
    service = ai_service or AIService()
    app = FastAPI(
        title="AI 产品成长舱",
        version=APP_VERSION,
        lifespan=app_lifespan,
    )
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    def user_model_row(user_id: str):
        with connection() as conn:
            return conn.execute(
                "SELECT * FROM user_model_configs WHERE user_id=?", (user_id,)
            ).fetchone()

    def service_for_user(user_id: str) -> tuple[AIService, str]:
        row = user_model_row(user_id)
        if not row:
            return service, "system"
        if not row["enabled"]:
            return AIService(ModelConfig("disabled", "", "", "", enabled=False)), "user"
        try:
            api_key = (
                decrypt_secret(row["api_key_encrypted"])
                if row["api_key_encrypted"]
                else ""
            )
        except RuntimeError:
            return AIService(ModelConfig("disabled", "", "", "", enabled=False)), "user"
        config = ModelConfig(
            provider=row["provider"],
            base_url=row["base_url"],
            api_key=api_key,
            model=row["model"],
        )
        return AIService(config), "user"

    def model_settings_payload(user_id: str) -> dict:
        current, source = service_for_user(user_id)
        status = current.status()
        row = user_model_row(user_id)
        hint = None
        if row:
            try:
                key = (
                    decrypt_secret(row["api_key_encrypted"])
                    if row["api_key_encrypted"]
                    else ""
                )
                hint = f"••••{key[-4:]}" if key else None
            except RuntimeError:
                hint = None
        return {
            "configured": bool(row),
            "source": source,
            "provider": row["provider"] if row else status["provider"],
            "base_url": row["base_url"] if row else "",
            "model": row["model"] if row else status["model"],
            "enabled": bool(row["enabled"]) if row else status["enabled"],
            "has_key": bool(row and row["api_key_encrypted"]),
            "key_hint": hint,
            "last_test_status": row["last_test_status"] if row else None,
            "last_test_at": row["last_test_at"] if row else None,
        }

    def intel_for_task(task: dict, limit: int = 5) -> list[dict]:
        skills = set(task.get("skills", []))
        snapshot = intel_snapshot(limit=100, allow_refresh=False)
        return [
            item
            for item in snapshot["items"]
            if skills & set(item.get("skill_ids", []))
        ][:limit]

    def artifact_payload(row) -> dict:
        return {
            "id": row["id"],
            "week": row["week"],
            "title": row["title"],
            "original_name": row["original_name"],
            "sha256": row["sha256"],
            "size_bytes": row["size_bytes"],
            "mime_type": row["mime_type"],
            "created_at": row["created_at"],
        }

    def artifact_context(row) -> dict:
        path = (artifact_root() / row["stored_path"]).resolve()
        if not path.is_relative_to(artifact_root().resolve()) or not path.is_file():
            raise HTTPException(status_code=409, detail="证据附件文件缺失")
        try:
            excerpt = path.read_text(encoding="utf-8")[:3000]
        except UnicodeDecodeError:
            excerpt = ""
        return {**artifact_payload(row), "content_excerpt": excerpt}

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=()"
        )
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            "connect-src 'self'; object-src 'none'; frame-ancestors 'none'; "
            "base-uri 'self'; form-action 'self'"
        )
        if request.headers.get("x-forwarded-proto") == "https":
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains"
            )
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "product": "AI PM Growth"}

    @app.get("/api/intel")
    def industry_intel(
        limit: int = Query(default=30, ge=1, le=100),
        skill_id: str | None = Query(default=None, max_length=40),
        user: dict = Depends(require_user),
    ) -> dict:
        if skill_id and skill_id not in {item["id"] for item in load_skills()}:
            raise HTTPException(status_code=422, detail="未知能力维度")
        snapshot = intel_snapshot(
            limit=limit,
            skill_id=skill_id,
            allow_refresh=True,
        )
        ensure_task_rows(user["user_id"])
        week = current_week(user["user_id"])
        current_task = next(item for item in curriculum_weeks() if item["week"] == week)
        current_skills = set(current_task.get("skills", []))
        for item in snapshot["items"]:
            item["current_relevance"] = len(
                current_skills & set(item.get("skill_ids", []))
            )
        snapshot["items"].sort(
            key=lambda item: str(item.get("published_at", "")),
            reverse=True,
        )
        snapshot["items"].sort(
            key=lambda item: item["current_relevance"],
            reverse=True,
        )
        snapshot["current_task"] = {
            "week": week,
            "title": current_task["title"],
            "skills": sorted(current_skills),
        }
        snapshot["refreshing"] = snapshot["refreshing"] or start_background_refresh(
            force=False
        )
        return snapshot

    @app.post("/api/intel/refresh")
    def refresh_industry_intel(
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        return refresh_intel()

    @app.get("/api/ai/status")
    def ai_status(user: dict = Depends(require_user)) -> dict:
        current, source = service_for_user(user["user_id"])
        return {**current.status(), "source": source}

    @app.get("/api/model-settings")
    def get_model_settings(user: dict = Depends(require_user)) -> dict:
        return model_settings_payload(user["user_id"])

    @app.put("/api/model-settings")
    def save_model_settings(
        payload: ModelSettingsRequest,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        try:
            base_url = validate_model_base_url(payload.base_url, payload.provider)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        existing = user_model_row(user["user_id"])
        encrypted = existing["api_key_encrypted"] if existing else ""
        if payload.api_key.strip():
            encrypted = encrypt_secret(payload.api_key.strip())
        if not encrypted and payload.provider != "ollama":
            raise HTTPException(status_code=422, detail="请填写模型 API 密钥")
        with connection() as conn:
            conn.execute(
                """
                INSERT INTO user_model_configs(
                    user_id, provider, base_url, model, api_key_encrypted,
                    enabled, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    provider=excluded.provider,
                    base_url=excluded.base_url,
                    model=excluded.model,
                    api_key_encrypted=excluded.api_key_encrypted,
                    enabled=excluded.enabled,
                    updated_at=excluded.updated_at
                """,
                (
                    user["user_id"],
                    payload.provider,
                    base_url,
                    payload.model.strip(),
                    encrypted,
                    1 if payload.enabled else 0,
                    utc_now(),
                ),
            )
            conn.commit()
        return model_settings_payload(user["user_id"])

    @app.post("/api/model-settings/test")
    def test_model_settings(
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        row = user_model_row(user["user_id"])
        if not row:
            raise HTTPException(status_code=422, detail="请先保存自己的模型配置")
        current, _ = service_for_user(user["user_id"])
        if not current.config.enabled:
            raise HTTPException(status_code=422, detail="模型配置未启用或无法解密")
        started = time.perf_counter()
        try:
            completion = current.gateway.complete(
                system="你是连接测试助手。只输出 JSON 对象。",
                user='请输出 {"ok": true}',
            )
            parse_json_object(completion.content)
            result = {
                "ok": True,
                "provider": completion.provider,
                "model": completion.model,
                "latency_ms": completion.latency_ms,
            }
            status = "ok"
        except (ModelUnavailable, ValueError) as exc:
            result = {
                "ok": False,
                "error_code": getattr(exc, "code", "INVALID_OUTPUT"),
                "error": str(exc),
                "latency_ms": round((time.perf_counter() - started) * 1000),
            }
            status = "failed"
        with connection() as conn:
            conn.execute(
                """
                UPDATE user_model_configs
                SET last_test_status=?, last_test_at=?, updated_at=?
                WHERE user_id=?
                """,
                (status, utc_now(), utc_now(), user["user_id"]),
            )
            conn.commit()
        return result

    @app.delete("/api/model-settings")
    def delete_model_settings(
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        with connection() as conn:
            conn.execute(
                "DELETE FROM user_model_configs WHERE user_id=?",
                (user["user_id"],),
            )
            conn.commit()
        return {"ok": True}

    @app.get("/api/ai/history")
    def ai_history(
        kind: str | None = Query(default=None, max_length=40),
        limit: int = Query(default=20, ge=1, le=100),
        user: dict = Depends(require_user),
    ) -> list[dict]:
        query = """
            SELECT id, run_kind, subject_id, prompt_version, provider,
                   model, mode, status, output_json, latency_ms,
                   input_tokens, output_tokens, error_code, created_at
            FROM ai_runs WHERE user_id = ?
        """
        params: list[Any] = [user["user_id"]]
        if kind:
            query += " AND run_kind = ?"
            params.append(kind)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        with connection() as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            {
                **dict(row),
                "output": json.loads(row["output_json"]),
            }
            for row in rows
        ]

    @app.get("/api/mentor/history")
    def mentor_history(
        limit: int = Query(default=30, ge=1, le=100),
        user: dict = Depends(require_user),
    ) -> list[dict]:
        with connection() as conn:
            rows = conn.execute(
                """
                SELECT id, page, role, content, created_at
                FROM mentor_messages WHERE user_id=?
                ORDER BY created_at DESC LIMIT ?
                """,
                (user["user_id"], limit),
            ).fetchall()
        return [dict(row) for row in rows][::-1]

    @app.delete("/api/mentor/history")
    def clear_mentor_history(
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        with connection() as conn:
            conn.execute(
                "DELETE FROM mentor_messages WHERE user_id=?",
                (user["user_id"],),
            )
            conn.commit()
        return {"ok": True}

    @app.post("/api/mentor/ask")
    def mentor_ask(
        payload: MentorQuestion,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        ensure_task_rows(user["user_id"])
        week_number = current_week(user["user_id"])
        task = next(item for item in curriculum_weeks() if item["week"] == week_number)
        task = {**task, "latest_intel": intel_for_task(task)}
        with connection() as conn:
            profile = dict(
                conn.execute(
                    "SELECT * FROM profiles WHERE user_id=?", (user["user_id"],)
                ).fetchone()
            )
            skills = [
                dict(row)
                for row in conn.execute(
                    "SELECT skill_id, score, source FROM skill_scores WHERE user_id=?",
                    (user["user_id"],),
                )
            ]
            history = [
                dict(row)
                for row in conn.execute(
                    """
                    SELECT role, content, page, created_at FROM mentor_messages
                    WHERE user_id=? ORDER BY created_at DESC LIMIT 8
                    """,
                    (user["user_id"],),
                )
            ][::-1]
            error_rows = conn.execute(
                """
                SELECT run_kind, error_code FROM ai_runs
                WHERE user_id=? AND error_code IS NOT NULL
                ORDER BY created_at DESC LIMIT 5
                """,
                (user["user_id"],),
            ).fetchall()
        recent_errors = [
            f"{row['run_kind']}:{row['error_code']}" for row in error_rows
        ]
        current_service, _ = service_for_user(user["user_id"])
        result = current_service.mentor(
            question=payload.question,
            page=payload.page,
            profile=profile,
            task=task,
            history=history,
            skills=skills,
            recent_errors=recent_errors,
        )
        run_id = record_ai_run(
            user_id=user["user_id"],
            run_kind="mentor",
            subject_id=payload.page,
            input_payload={
                "question": payload.question,
                "page": payload.page,
                "recent_errors": recent_errors,
            },
            result=result,
        )
        now = utc_now()
        with connection() as conn:
            conn.execute(
                """
                INSERT INTO mentor_messages(id,user_id,page,role,content,created_at)
                VALUES (?,?,?,'user',?,?)
                """,
                (uuid.uuid4().hex, user["user_id"], payload.page, payload.question, now),
            )
            conn.execute(
                """
                INSERT INTO mentor_messages(id,user_id,page,role,content,created_at)
                VALUES (?,?,?,'assistant',?,?)
                """,
                (
                    uuid.uuid4().hex,
                    user["user_id"],
                    payload.page,
                    result.output["answer"],
                    utc_now(),
                ),
            )
            conn.commit()
        return {
            "run_id": run_id,
            "reply": result.output,
            "runtime": {
                "mode": result.mode,
                "provider": result.provider,
                "model": result.model,
                "latency_ms": result.latency_ms,
                "error_code": result.error_code,
            },
        }

    @app.post("/api/auth/register")
    def register(
        payload: RegisterRequest, request: Request, response: Response
    ) -> dict:
        client_key = check_auth_rate(request)
        try:
            user = create_user(payload.email, payload.password, payload.display_name)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        token, csrf, expires = create_session(user["id"])
        clear_auth_rate(client_key)
        set_session_cookie(request, response, token)
        return {"user": user, "csrf": csrf, "expires_at": expires.isoformat()}

    @app.post("/api/auth/login")
    def login(
        payload: LoginRequest, request: Request, response: Response
    ) -> dict:
        client_key = check_auth_rate(request)
        user = authenticate(payload.email, payload.password)
        if not user:
            raise HTTPException(status_code=401, detail="邮箱或密码错误")
        clear_auth_rate(client_key)
        token, csrf, expires = create_session(user["id"])
        set_session_cookie(request, response, token)
        return {"user": user, "csrf": csrf, "expires_at": expires.isoformat()}

    @app.post("/api/auth/logout")
    def logout(
        response: Response,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
        session_token: str | None = Cookie(default=None, alias=SESSION_COOKIE),
    ) -> dict:
        require_csrf(user, csrf)
        from auth import hash_token

        if session_token:
            with connection() as conn:
                conn.execute(
                    "DELETE FROM sessions WHERE token_hash = ?",
                    (hash_token(session_token),),
                )
                conn.commit()
        response.delete_cookie(SESSION_COOKIE, path="/")
        return {"ok": True}

    @app.get("/api/me")
    def me(user: dict = Depends(require_user)) -> dict:
        ensure_task_rows(user["user_id"])
        return user_bundle(user)

    @app.get("/api/account/export")
    def export_account_data(user: dict = Depends(require_user)) -> JSONResponse:
        with connection() as conn:
            user_row = dict(
                conn.execute(
                    """
                    SELECT id, email, display_name, role, created_at
                    FROM users WHERE id=?
                    """,
                    (user["user_id"],),
                ).fetchone()
            )
            profile = dict(
                conn.execute(
                    "SELECT * FROM profiles WHERE user_id=?", (user["user_id"],)
                ).fetchone()
            )
            skills = [
                dict(row)
                for row in conn.execute(
                    "SELECT * FROM skill_scores WHERE user_id=? ORDER BY skill_id",
                    (user["user_id"],),
                )
            ]
            tasks = [
                dict(row)
                for row in conn.execute(
                    "SELECT * FROM task_progress WHERE user_id=? ORDER BY week",
                    (user["user_id"],),
                )
            ]
            artifacts = [
                dict(row)
                for row in conn.execute(
                    """
                    SELECT id, week, title, original_name, stored_path, sha256,
                           size_bytes, mime_type, created_at
                    FROM task_artifacts WHERE user_id=? ORDER BY created_at
                    """,
                    (user["user_id"],),
                )
            ]
            projects = [
                dict(row)
                for row in conn.execute(
                    "SELECT * FROM projects WHERE user_id=? ORDER BY created_at",
                    (user["user_id"],),
                )
            ]
            jobs = [
                {
                    **dict(row),
                    "analysis": json.loads(row["analysis_json"]),
                }
                for row in conn.execute(
                    "SELECT * FROM jobs WHERE user_id=? ORDER BY captured_at",
                    (user["user_id"],),
                )
            ]
            applications = [
                dict(row)
                for row in conn.execute(
                    """
                    SELECT * FROM applications WHERE user_id=?
                    ORDER BY created_at
                    """,
                    (user["user_id"],),
                )
            ]
            tutor_messages = [
                dict(row)
                for row in conn.execute(
                    """
                    SELECT week, role, content, created_at
                    FROM tutor_messages WHERE user_id=?
                    ORDER BY week, created_at
                    """,
                    (user["user_id"],),
                )
            ]
            mentor_messages = [
                dict(row)
                for row in conn.execute(
                    """
                    SELECT page, role, content, created_at
                    FROM mentor_messages WHERE user_id=?
                    ORDER BY created_at
                    """,
                    (user["user_id"],),
                )
            ]
            activity = [
                dict(row)
                for row in conn.execute(
                    """
                    SELECT event_type, detail_json, created_at
                    FROM activity WHERE user_id=? ORDER BY created_at
                    """,
                    (user["user_id"],),
                )
            ]
            ai_runs = [
                {
                    **dict(row),
                    "input": json.loads(row["input_json"]),
                    "output": json.loads(row["output_json"]),
                }
                for row in conn.execute(
                    """
                    SELECT run_kind, subject_id, prompt_version, provider, model,
                           mode, status, input_json, output_json, latency_ms,
                           input_tokens, output_tokens, error_code, created_at
                    FROM ai_runs WHERE user_id=? ORDER BY created_at
                    """,
                    (user["user_id"],),
                )
            ]
        for task in tasks:
            for field in ("gate_checks", "step_progress_json"):
                try:
                    task[field] = json.loads(task.get(field) or "[]")
                except json.JSONDecodeError:
                    pass
            for field in ("ai_review_json",):
                try:
                    task[field] = json.loads(task.get(field) or "{}")
                except json.JSONDecodeError:
                    pass
        for project in projects:
            for field in ("gate_checks",):
                try:
                    project[field] = json.loads(project.get(field) or "[]")
                except json.JSONDecodeError:
                    pass
            for field in ("ai_review_json",):
                try:
                    project[field] = json.loads(project.get(field) or "{}")
                except json.JSONDecodeError:
                    pass
        for event in activity:
            try:
                event["detail"] = json.loads(event.pop("detail_json"))
            except json.JSONDecodeError:
                event["detail"] = {}
        for artifact in artifacts:
            path = (artifact_root() / artifact.pop("stored_path")).resolve()
            artifact["content_base64"] = (
                base64.b64encode(path.read_bytes()).decode("ascii")
                if path.is_relative_to(artifact_root().resolve()) and path.is_file()
                else None
            )
        payload = {
            "exported_at": utc_now(),
            "product": "AI PM Growth",
            "user": user_row,
            "profile": profile,
            "skills": skills,
            "tasks": tasks,
            "task_artifacts": artifacts,
            "projects": projects,
            "jobs": jobs,
            "applications": applications,
            "tutor_messages": tutor_messages,
            "mentor_messages": mentor_messages,
            "activity": activity,
            "ai_runs": ai_runs,
            "model_configuration": {
                "configured": bool(user_model_row(user["user_id"])),
                "secret_exported": False,
            },
        }
        return JSONResponse(
            payload,
            headers={
                "Content-Disposition": (
                    f'attachment; filename="ai-pm-growth-{user["user_id"]}.json"'
                )
            },
        )

    @app.delete("/api/account")
    def delete_account(
        payload: AccountDeleteRequest,
        response: Response,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        if payload.confirmation.strip() != "删除我的账号":
            raise HTTPException(status_code=422, detail="确认文字不正确")
        if not authenticate(user["email"], payload.current_password):
            raise HTTPException(status_code=403, detail="当前密码错误")
        with connection() as conn:
            result = conn.execute("DELETE FROM users WHERE id=?", (user["user_id"],))
            if result.rowcount == 0:
                raise HTTPException(status_code=404, detail="账号不存在")
            conn.commit()
        artifact_dir = artifact_root() / user["user_id"]
        if artifact_dir.is_relative_to(artifact_root().resolve()):
            shutil.rmtree(artifact_dir, ignore_errors=True)
        response.delete_cookie(SESSION_COOKIE, path="/")
        return {"ok": True}

    @app.get("/api/diagnostic")
    def diagnostic_questions(user: dict = Depends(require_user)) -> dict:
        return load_diagnostic()

    @app.put("/api/profile/onboarding")
    def onboarding(
        payload: OnboardingRequest,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        existing_profile = None
        with connection() as conn:
            existing_profile = conn.execute(
                "SELECT onboarding_complete FROM profiles WHERE user_id=?",
                (user["user_id"],),
            ).fetchone()
        if existing_profile and existing_profile["onboarding_complete"]:
            raise HTTPException(
                status_code=409,
                detail="已完成目标设置，请使用个人资料编辑",
            )
        known = {skill["id"] for skill in load_skills()}
        baseline_source = "self_rated"
        diagnostic_data: dict = {}
        baseline = payload.baseline
        if payload.diagnostic_answers is not None:
            baseline, diagnostic_data = score_diagnostic(payload.diagnostic_answers)
            baseline_source = "diagnostic"
        else:
            if set(baseline) != known:
                raise HTTPException(status_code=422, detail="必须完成全部八维基线")
            if any(value < 0 or value > 5 for value in baseline.values()):
                raise HTTPException(status_code=422, detail="基线分数必须在 0-5")
        with connection() as conn:
            conn.execute(
                """
                UPDATE profiles SET target_role=?, target_city=?, target_salary=?,
                    weekly_hours=?, industry_background=?, pace=?,
                    onboarding_complete=1, diagnostic_json=?, updated_at=?
                WHERE user_id=?
                """,
                (
                    payload.target_role.strip(),
                    payload.target_city.strip(),
                    payload.target_salary.strip(),
                    payload.weekly_hours,
                    payload.industry_background.strip(),
                    payload.pace,
                    json.dumps(diagnostic_data, ensure_ascii=False),
                    utc_now(),
                    user["user_id"],
                ),
            )
            for skill_id, value in baseline.items():
                conn.execute(
                    """
                    INSERT INTO skill_scores(user_id, skill_id, score, source, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(user_id, skill_id) DO UPDATE SET
                        score=excluded.score, source=excluded.source,
                        updated_at=excluded.updated_at
                    """,
                    (user["user_id"], skill_id, float(value), baseline_source, utc_now()),
                )
            conn.execute(
                "INSERT INTO activity(user_id, event_type, detail_json) VALUES (?, 'onboarding_completed', ?)",
                (user["user_id"], json.dumps({"role": payload.target_role}, ensure_ascii=False)),
            )
            conn.commit()
        response_payload = payload.model_dump()
        response_payload["baseline"] = baseline
        response_payload["baseline_source"] = baseline_source
        return {"profile": response_payload, "next": "/api/curriculum"}

    @app.put("/api/profile")
    def update_profile(
        payload: ProfileUpdateRequest,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        with connection() as conn:
            if payload.display_name is not None:
                conn.execute(
                    "UPDATE users SET display_name=? WHERE id=?",
                    (payload.display_name.strip(), user["user_id"]),
                )
            result = conn.execute(
                """
                UPDATE profiles
                SET target_role=?, target_city=?, target_salary=?,
                    weekly_hours=?, industry_background=?, pace=?, updated_at=?
                WHERE user_id=?
                """,
                (
                    payload.target_role.strip(),
                    payload.target_city.strip(),
                    payload.target_salary.strip(),
                    payload.weekly_hours,
                    payload.industry_background.strip(),
                    payload.pace,
                    utc_now(),
                    user["user_id"],
                ),
            )
            if result.rowcount == 0:
                raise HTTPException(status_code=404, detail="个人资料不存在")
            conn.execute(
                "INSERT INTO activity(user_id,event_type,detail_json) VALUES (?, 'profile_updated', ?)",
                (
                    user["user_id"],
                    json.dumps(
                        {"display_name_changed": payload.display_name is not None},
                        ensure_ascii=False,
                    ),
                ),
            )
            conn.commit()
        response_payload = payload.model_dump(exclude={"display_name"})
        if payload.display_name is not None:
            response_payload["display_name"] = payload.display_name.strip()
        return {"ok": True, "profile": response_payload}

    @app.post("/api/auth/change-password")
    def change_password(
        payload: PasswordChangeRequest,
        request: Request,
        response: Response,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        if not authenticate(user["email"], payload.current_password):
            raise HTTPException(status_code=403, detail="当前密码错误")
        from auth import hash_password

        password_hash, salt = hash_password(payload.new_password)
        with connection() as conn:
            conn.execute(
                "UPDATE users SET password_hash=?, salt=? WHERE id=?",
                (password_hash, salt, user["user_id"]),
            )
            conn.execute(
                "DELETE FROM sessions WHERE user_id=?", (user["user_id"],)
            )
            conn.execute(
                "INSERT INTO activity(user_id,event_type,detail_json) VALUES (?, 'password_changed', '{}')",
                (user["user_id"],),
            )
            conn.commit()
        token, new_csrf, expires = create_session(user["user_id"])
        set_session_cookie(request, response, token)
        return {"ok": True, "csrf": new_csrf, "expires_at": expires.isoformat()}

    @app.get("/api/curriculum")
    def curriculum(user: dict = Depends(require_user)) -> dict:
        ensure_task_rows(user["user_id"])
        with connection() as conn:
            progress = {
                row["week"]: dict(row)
                for row in conn.execute(
                    "SELECT * FROM task_progress WHERE user_id = ?", (user["user_id"],)
                )
            }
        data = load_curriculum()
        weeks = []
        for week in data["weeks"]:
            item = dict(week)
            item["progress"] = progress.get(week["week"])
            weeks.append(item)
        return {
            "version": data["version"],
            "stages": data["stages"],
            "weeks": weeks,
            "current_week": current_week(user["user_id"]),
        }

    @app.get("/api/tasks/{week}/artifacts")
    def task_artifacts(
        week: int,
        user: dict = Depends(require_user),
    ) -> list[dict]:
        task = next((item for item in curriculum_weeks() if item["week"] == week), None)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        with connection() as conn:
            rows = conn.execute(
                """
                SELECT id, week, title, original_name, stored_path, sha256,
                       size_bytes, mime_type, created_at
                FROM task_artifacts
                WHERE user_id=? AND week=?
                ORDER BY created_at
                """,
                (user["user_id"], week),
            ).fetchall()
        return [artifact_payload(row) for row in rows]

    @app.post("/api/tasks/{week}/artifacts")
    def upload_task_artifact(
        week: int,
        payload: ArtifactUploadRequest,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        task = next((item for item in curriculum_weeks() if item["week"] == week), None)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        if week != current_week(user["user_id"]):
            raise HTTPException(status_code=409, detail="只能为当前任务上传证据")
        original_name = Path(payload.filename).name
        suffix = Path(original_name).suffix.lower()
        if suffix not in ARTIFACT_MIME_TYPES:
            raise HTTPException(
                status_code=422,
                detail="证据附件仅支持 Markdown、文本、JSON、CSV、Python、HTML 和 SQL",
            )
        try:
            raw = base64.b64decode(payload.content_base64, validate=True)
        except Exception as exc:
            raise HTTPException(status_code=422, detail="证据附件编码无效") from exc
        if len(raw) > MAX_ARTIFACT_BYTES:
            raise HTTPException(status_code=413, detail="证据附件不能超过 2MB")
        if len(raw.strip()) < 20:
            raise HTTPException(status_code=422, detail="证据附件内容过短")
        artifact_id = uuid.uuid4().hex
        user_dir = artifact_root() / user["user_id"]
        user_dir.mkdir(parents=True, exist_ok=True)
        target = (user_dir / f"{artifact_id}{suffix}").resolve()
        if not target.is_relative_to(artifact_root().resolve()):
            raise HTTPException(status_code=422, detail="证据附件路径无效")
        target.write_bytes(raw)
        digest = hashlib.sha256(raw).hexdigest()
        stored_path = str(target.relative_to(artifact_root().resolve()))
        with connection() as conn:
            conn.execute(
                """
                INSERT INTO task_artifacts(
                    id,user_id,week,title,original_name,stored_path,sha256,
                    size_bytes,mime_type,created_at
                ) VALUES (?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    artifact_id,
                    user["user_id"],
                    week,
                    payload.title.strip(),
                    original_name,
                    stored_path,
                    digest,
                    len(raw),
                    ARTIFACT_MIME_TYPES[suffix],
                    utc_now(),
                ),
            )
            row = conn.execute(
                """
                SELECT id, week, title, original_name, stored_path, sha256,
                       size_bytes, mime_type, created_at
                FROM task_artifacts WHERE id=? AND user_id=?
                """,
                (artifact_id, user["user_id"]),
            ).fetchone()
            conn.execute(
                """
                INSERT INTO activity(user_id,event_type,detail_json)
                VALUES (?, 'task_artifact_uploaded', ?)
                """,
                (
                    user["user_id"],
                    json.dumps(
                        {"week": week, "artifact_id": artifact_id, "sha256": digest},
                        ensure_ascii=False,
                    ),
                ),
            )
            conn.commit()
        return artifact_payload(row)

    @app.delete("/api/tasks/{week}/artifacts/{artifact_id}")
    def delete_task_artifact(
        week: int,
        artifact_id: str,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        if week != current_week(user["user_id"]):
            raise HTTPException(status_code=409, detail="只能删除当前任务的证据")
        with connection() as conn:
            row = conn.execute(
                """
                SELECT stored_path FROM task_artifacts
                WHERE id=? AND user_id=? AND week=?
                """,
                (artifact_id, user["user_id"], week),
            ).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="证据附件不存在")
            conn.execute(
                "DELETE FROM task_artifacts WHERE id=? AND user_id=? AND week=?",
                (artifact_id, user["user_id"], week),
            )
            conn.execute(
                """
                INSERT INTO activity(user_id,event_type,detail_json)
                VALUES (?, 'task_artifact_deleted', ?)
                """,
                (
                    user["user_id"],
                    json.dumps(
                        {"week": week, "artifact_id": artifact_id},
                        ensure_ascii=False,
                    ),
                ),
            )
            conn.commit()
        path = (artifact_root() / row["stored_path"]).resolve()
        if path.is_relative_to(artifact_root().resolve()) and path.is_file():
            path.unlink()
        return {"ok": True}

    @app.post("/api/tasks/{week}/review")
    def review_task(
        week: int,
        payload: TaskReviewRequest,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        task = next((item for item in curriculum_weeks() if item["week"] == week), None)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        if week != current_week(user["user_id"]):
            raise HTTPException(status_code=409, detail="请先完成当前任务")
        if set(payload.gate_checks) != set(task["gate"]):
            raise HTTPException(status_code=422, detail="必须确认全部门槛")
        artifact_ids = list(dict.fromkeys(payload.artifact_ids))
        placeholders = ",".join("?" for _ in artifact_ids)
        # The SQL structure depends only on list length; all values remain bound.
        artifact_query = f"""
            SELECT id, week, title, original_name, stored_path, sha256,
                   size_bytes, mime_type, created_at
            FROM task_artifacts
            WHERE user_id=? AND week=? AND id IN ({placeholders})
            ORDER BY created_at
        """  # nosec B608
        with connection() as conn:
            artifact_rows = conn.execute(
                artifact_query,
                (user["user_id"], week, *artifact_ids),
            ).fetchall()
            if len(artifact_rows) != len(artifact_ids):
                raise HTTPException(status_code=422, detail="必须提交当前任务的有效证据附件")
            previous_row = conn.execute(
                """
                SELECT output_json FROM ai_runs
                WHERE user_id=? AND run_kind='task_review' AND subject_id=?
                ORDER BY created_at DESC LIMIT 1
                """,
                (user["user_id"], str(week)),
            ).fetchone()
        artifacts = [artifact_context(row) for row in artifact_rows]
        previous_review = (
            json.loads(previous_row["output_json"]) if previous_row else None
        )
        current_service, _ = service_for_user(user["user_id"])
        result = current_service.review_task(
            task,
            payload.evidence,
            payload.reflection,
            payload.gate_checks,
            previous_review,
            artifacts=artifacts,
        )
        run_id = record_ai_run(
            user_id=user["user_id"],
            run_kind="task_review",
            subject_id=str(week),
            input_payload={**payload.model_dump(), "artifacts": artifacts},
            result=result,
        )
        with connection() as conn:
            conn.execute(
                """
                INSERT INTO task_progress(
                    user_id, week, status, evidence, reflection, gate_checks,
                    attempts, score, ai_review_json, ai_review_id, review_attempts, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?, ?, 1, ?)
                ON CONFLICT(user_id, week) DO UPDATE SET
                    status=excluded.status, evidence=excluded.evidence,
                    reflection=excluded.reflection, gate_checks=excluded.gate_checks,
                    score=excluded.score, ai_review_json=excluded.ai_review_json,
                    ai_review_id=excluded.ai_review_id,
                    review_attempts=task_progress.review_attempts+1,
                    updated_at=excluded.updated_at
                """,
                (
                    user["user_id"],
                    week,
                    "reviewed" if result.output["verdict"] == "pass" else "rework",
                    payload.evidence,
                    payload.reflection,
                    json.dumps(payload.gate_checks, ensure_ascii=False),
                    result.output["score"],
                    json.dumps(result.output, ensure_ascii=False),
                    run_id,
                    utc_now(),
                ),
            )
            conn.commit()
        return {
            "review_id": run_id,
            "review": result.output,
            "runtime": {
                "mode": result.mode,
                "provider": result.provider,
                "model": result.model,
                "prompt_version": result.prompt_version,
                "latency_ms": result.latency_ms,
                "error_code": result.error_code,
            },
        }

    @app.post("/api/tasks/{week}/guide")
    def task_guide(
        week: int,
        payload: CoachRequest,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        task = next((item for item in curriculum_weeks() if item["week"] == week), None)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        if week > current_week(user["user_id"]):
            raise HTTPException(status_code=409, detail="任务尚未解锁")
        if not payload.refresh:
            with connection() as conn:
                cached = conn.execute(
                    """
                    SELECT id, output_json, provider, model, mode, prompt_version,
                           latency_ms, error_code, created_at
                    FROM ai_runs
                    WHERE user_id=? AND run_kind='task_guide' AND subject_id=?
                      AND prompt_version IN ('task-guide-v2','task-guide-fallback-v2')
                    ORDER BY created_at DESC LIMIT 1
                    """,
                    (user["user_id"], str(week)),
                ).fetchone()
            if cached:
                return {
                    "run_id": cached["id"],
                    "guide": json.loads(cached["output_json"]),
                    "runtime": {
                        "mode": cached["mode"],
                        "provider": cached["provider"],
                        "model": cached["model"],
                        "prompt_version": cached["prompt_version"],
                        "latency_ms": cached["latency_ms"],
                        "error_code": cached["error_code"],
                        "cached": True,
                    },
                }
        with connection() as conn:
            profile = dict(
                conn.execute(
                    "SELECT * FROM profiles WHERE user_id=?", (user["user_id"],)
                ).fetchone()
            )
            skills = [
                dict(row)
                for row in conn.execute(
                    "SELECT skill_id, score, source FROM skill_scores WHERE user_id=?",
                    (user["user_id"],),
                )
            ]
            previous = conn.execute(
                """
                SELECT output_json FROM ai_runs
                WHERE user_id=? AND run_kind='task_review' AND subject_id=?
                ORDER BY created_at DESC LIMIT 1
                """,
                (user["user_id"], str(week)),
            ).fetchone()
        previous_review = json.loads(previous["output_json"]) if previous else None
        current_service, _ = service_for_user(user["user_id"])
        result = current_service.guide_task(
            profile,
            task,
            skills,
            previous_review,
            resource_index(),
        )
        run_id = record_ai_run(
            user_id=user["user_id"],
            run_kind="task_guide",
            subject_id=str(week),
            input_payload={
                "profile": profile,
                "task_week": week,
                "skills": skills,
                "previous_review": previous_review,
            },
            result=result,
        )
        return {
            "run_id": run_id,
            "guide": result.output,
            "runtime": {
                "mode": result.mode,
                "provider": result.provider,
                "model": result.model,
                "prompt_version": result.prompt_version,
                "latency_ms": result.latency_ms,
                "error_code": result.error_code,
                "cached": False,
            },
        }

    @app.get("/api/tasks/{week}/briefing")
    def task_briefing(
        week: int,
        user: dict = Depends(require_user),
    ) -> dict:
        task = next((item for item in curriculum_weeks() if item["week"] == week), None)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        with connection() as conn:
            profile = dict(
                conn.execute(
                    "SELECT * FROM profiles WHERE user_id=?", (user["user_id"],)
                ).fetchone()
            )
            skills = [
                dict(row)
                for row in conn.execute(
                    "SELECT skill_id, score, source FROM skill_scores WHERE user_id=?",
                    (user["user_id"],),
                )
            ]
            feedback_rows = conn.execute(
                """
                SELECT source_id,
                       SUM(CASE WHEN useful=1 THEN 1 ELSE -1 END) AS score
                FROM briefing_feedback
                WHERE user_id=? AND week=?
                GROUP BY source_id
                """,
                (user["user_id"], week),
            ).fetchall()
        intel = intel_snapshot(limit=100, allow_refresh=True)
        return build_task_briefing(
            task=task,
            profile=profile,
            skills=skills,
            resources=resource_index(),
            intel_items=intel["items"],
            feedback_scores={
                row["source_id"]: int(row["score"] or 0)
                for row in feedback_rows
            },
        )

    @app.post("/api/tasks/{week}/briefing/feedback")
    def record_briefing_feedback(
        week: int,
        payload: BriefingFeedbackRequest,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        if not next((item for item in curriculum_weeks() if item["week"] == week), None):
            raise HTTPException(status_code=404, detail="任务不存在")
        if payload.source_id not in {item["id"] for item in resource_index()}:
            raise HTTPException(status_code=422, detail="资料来源不存在")
        with connection() as conn:
            conn.execute(
                """
                INSERT INTO briefing_feedback(
                    id,user_id,week,source_id,useful,reason,created_at
                ) VALUES (?,?,?,?,?,?,?)
                """,
                (
                    uuid.uuid4().hex,
                    user["user_id"],
                    week,
                    payload.source_id,
                    1 if payload.useful else 0,
                    payload.reason.strip(),
                    utc_now(),
                ),
            )
            conn.commit()
        return {"ok": True}

    @app.put("/api/tasks/{week}/draft")
    def save_task_draft(
        week: int,
        payload: TaskDraftRequest,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        if week != current_week(user["user_id"]):
            raise HTTPException(status_code=409, detail="当前任务不可编辑")
        with connection() as conn:
            conn.execute(
                """
                INSERT INTO task_progress(
                    user_id, week, status, draft_evidence, draft_reflection,
                    step_progress_json, time_spent_seconds, updated_at
                ) VALUES (?, ?, 'available', ?, ?, ?, ?, ?)
                ON CONFLICT(user_id, week) DO UPDATE SET
                    status=CASE WHEN task_progress.status IN ('reviewed','rework')
                                THEN 'rework' ELSE task_progress.status END,
                    draft_evidence=excluded.draft_evidence,
                    draft_reflection=excluded.draft_reflection,
                    step_progress_json=excluded.step_progress_json,
                    time_spent_seconds=excluded.time_spent_seconds,
                    updated_at=excluded.updated_at
                """,
                (
                    user["user_id"],
                    week,
                    payload.evidence,
                    payload.reflection,
                    json.dumps(payload.step_progress),
                    payload.time_spent_seconds,
                    utc_now(),
                ),
            )
            conn.commit()
        return {
            "saved": True,
            "saved_at": utc_now(),
            "review_invalidated": True,
        }

    @app.delete("/api/tasks/{week}/draft")
    def clear_task_draft(
        week: int,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        task = next((item for item in curriculum_weeks() if item["week"] == week), None)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        if week != current_week(user["user_id"]):
            raise HTTPException(status_code=409, detail="当前任务不可修改")
        with connection() as conn:
            artifact_rows = conn.execute(
                "SELECT stored_path FROM task_artifacts WHERE user_id=? AND week=?",
                (user["user_id"], week),
            ).fetchall()
            result = conn.execute(
                """
                UPDATE task_progress
                SET status='available', draft_evidence='', draft_reflection='',
                    step_progress_json='[]', time_spent_seconds=0,
                    evidence='', reflection='', gate_checks='[]', score=NULL,
                    ai_review_json='{}', ai_review_id=NULL, updated_at=?
                WHERE user_id=? AND week=?
                """,
                (utc_now(), user["user_id"], week),
            )
            if result.rowcount == 0:
                raise HTTPException(status_code=404, detail="任务进度不存在")
            conn.execute(
                "DELETE FROM task_artifacts WHERE user_id=? AND week=?",
                (user["user_id"], week),
            )
            conn.execute(
                """
                INSERT INTO activity(user_id,event_type,detail_json)
                VALUES (?, 'task_draft_cleared', ?)
                """,
                (user["user_id"], json.dumps({"week": week})),
            )
            conn.commit()
        for row in artifact_rows:
            path = (artifact_root() / row["stored_path"]).resolve()
            if path.is_relative_to(artifact_root().resolve()) and path.is_file():
                path.unlink()
        return {"ok": True}

    @app.get("/api/tasks/{week}/tutor")
    def tutor_history(
        week: int,
        user: dict = Depends(require_user),
    ) -> list[dict]:
        with connection() as conn:
            rows = conn.execute(
                """
                SELECT id, role, content, created_at FROM tutor_messages
                WHERE user_id=? AND week=? ORDER BY created_at ASC LIMIT 50
                """,
                (user["user_id"], week),
            ).fetchall()
        return [dict(row) for row in rows]

    @app.delete("/api/tasks/{week}/tutor")
    def clear_tutor_history(
        week: int,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        with connection() as conn:
            conn.execute(
                "DELETE FROM tutor_messages WHERE user_id=? AND week=?",
                (user["user_id"], week),
            )
            conn.commit()
        return {"ok": True}

    @app.post("/api/tasks/{week}/tutor")
    def ask_tutor(
        week: int,
        payload: TutorQuestion,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        task = next((item for item in curriculum_weeks() if item["week"] == week), None)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        if week > current_week(user["user_id"]):
            raise HTTPException(status_code=409, detail="任务尚未解锁")
        with connection() as conn:
            history = [
                dict(row)
                for row in conn.execute(
                    """
                    SELECT role, content, created_at FROM tutor_messages
                    WHERE user_id=? AND week=? ORDER BY created_at DESC LIMIT 8
                    """,
                    (user["user_id"], week),
                )
            ][::-1]
            profile = dict(
                conn.execute(
                    "SELECT * FROM profiles WHERE user_id=?", (user["user_id"],)
                ).fetchone()
            )
            skills = [
                dict(row)
                for row in conn.execute(
                    "SELECT skill_id, score, source FROM skill_scores WHERE user_id=?",
                    (user["user_id"],),
                )
            ]
            draft_row = conn.execute(
                """
                SELECT draft_evidence, draft_reflection, step_progress_json
                FROM task_progress WHERE user_id=? AND week=?
                """,
                (user["user_id"], week),
            ).fetchone()
        task_context = {
            **task,
            "draft": dict(draft_row) if draft_row else {},
            "latest_intel": intel_for_task(task),
        }
        current_service, _ = service_for_user(user["user_id"])
        result = current_service.tutor(
            profile,
            task_context,
            payload.question,
            history,
            skills,
        )
        run_id = record_ai_run(
            user_id=user["user_id"],
            run_kind="tutor",
            subject_id=str(week),
            input_payload={"question": payload.question, "history": history},
            result=result,
        )
        now = utc_now()
        with connection() as conn:
            conn.execute(
                "INSERT INTO tutor_messages(id,user_id,week,role,content,created_at) VALUES (?,?,?,'user',?,?)",
                (uuid.uuid4().hex, user["user_id"], week, payload.question, now),
            )
            conn.execute(
                "INSERT INTO tutor_messages(id,user_id,week,role,content,created_at) VALUES (?,?,?,'assistant',?,?)",
                (
                    uuid.uuid4().hex,
                    user["user_id"],
                    week,
                    result.output["answer"],
                    utc_now(),
                ),
            )
            conn.commit()
        return {
            "run_id": run_id,
            "reply": result.output,
            "runtime": {
                "mode": result.mode,
                "provider": result.provider,
                "model": result.model,
                "latency_ms": result.latency_ms,
                "error_code": result.error_code,
            },
        }

    @app.post("/api/tasks/{week}/submit")
    def submit_task(
        week: int,
        payload: TaskSubmitRequest,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        task = next((item for item in curriculum_weeks() if item["week"] == week), None)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        if week != current_week(user["user_id"]):
            raise HTTPException(status_code=409, detail="请先完成当前任务")
        with connection() as conn:
            review = conn.execute(
                """
                SELECT * FROM ai_runs
                WHERE id=? AND user_id=? AND run_kind='task_review' AND subject_id=?
                """,
                (payload.review_id, user["user_id"], str(week)),
            ).fetchone()
            latest = conn.execute(
                """
                SELECT id FROM ai_runs
                WHERE user_id=? AND run_kind='task_review' AND subject_id=?
                ORDER BY created_at DESC LIMIT 1
                """,
                (user["user_id"], str(week)),
            ).fetchone()
            if not review or not latest or latest["id"] != review["id"]:
                raise HTTPException(status_code=409, detail="请使用最新一次评审")
            review_output = json.loads(review["output_json"])
            if review_output.get("verdict") != "pass":
                raise HTTPException(status_code=422, detail="评审尚未通过")
            review_input = json.loads(review["input_json"])
            review_artifact_ids = list(
                dict.fromkeys(review_input.get("artifact_ids", []))
            )
            if not review_artifact_ids:
                raise HTTPException(status_code=409, detail="评审缺少证据附件")
            placeholders = ",".join("?" for _ in review_artifact_ids)
            # The SQL structure depends only on list length; all values remain bound.
            available_artifact_query = f"""
                SELECT COUNT(*) FROM task_artifacts
                WHERE user_id=? AND week=? AND id IN ({placeholders})
            """  # nosec B608
            available_artifact_count = conn.execute(
                available_artifact_query,
                (user["user_id"], week, *review_artifact_ids),
            ).fetchone()[0]
            if available_artifact_count != len(review_artifact_ids):
                raise HTTPException(status_code=409, detail="证据附件已变化，请重新评审")
            task_row = conn.execute(
                "SELECT * FROM task_progress WHERE user_id=? AND week=?",
                (user["user_id"], week),
            ).fetchone()
            if not task_row:
                raise HTTPException(status_code=409, detail="评审状态缺失")
            score = float(review_output["score"])
            conn.execute(
                """
                UPDATE task_progress
                SET status='passed', attempts=attempts+1, score=?, updated_at=?
                WHERE user_id=? AND week=?
                """,
                (score, utc_now(), user["user_id"], week),
            )
            for skill_id in task["skills"]:
                conn.execute(
                    """
                    INSERT INTO skill_scores(user_id, skill_id, score, source, updated_at)
                    VALUES (?, ?, 1.5, 'task_gate', ?)
                    ON CONFLICT(user_id, skill_id) DO UPDATE SET
                        score=MIN(5, skill_scores.score + 0.4),
                        source='task_gate', updated_at=excluded.updated_at
                    """,
                    (user["user_id"], skill_id, utc_now()),
                )
            conn.execute(
                "INSERT INTO activity(user_id, event_type, detail_json) VALUES (?, 'task_passed', ?)",
                (
                    user["user_id"],
                    json.dumps(
                        {
                            "week": week,
                            "score": score,
                            "ai_run_id": payload.review_id,
                            "mode": review["mode"],
                        }
                    ),
                ),
            )
            conn.commit()
        next_week = min(25, week + 1)
        if next_week <= 24:
            with connection() as conn:
                conn.execute(
                    "UPDATE task_progress SET status='available' WHERE user_id=? AND week=? AND status='locked'",
                    (user["user_id"], next_week),
                )
                conn.commit()
        return {"status": "passed", "score": score, "next_week": next_week}

    @app.get("/api/dashboard")
    def dashboard(user: dict = Depends(require_user)) -> dict:
        ensure_task_rows(user["user_id"])
        week_number = current_week(user["user_id"])
        task = next(item for item in curriculum_weeks() if item["week"] == week_number)
        task = {**task, "latest_intel": intel_for_task(task)}
        with connection() as conn:
            scores = [
                dict(row)
                for row in conn.execute(
                    "SELECT skill_id, score, source FROM skill_scores WHERE user_id=?",
                    (user["user_id"],),
                )
            ]
            passed = conn.execute(
                "SELECT COUNT(*) n FROM task_progress WHERE user_id=? AND status='passed'",
                (user["user_id"],),
            ).fetchone()["n"]
            projects = conn.execute(
                "SELECT COUNT(*) n FROM projects WHERE user_id=?",
                (user["user_id"],),
            ).fetchone()["n"]
            jobs = conn.execute(
                "SELECT COUNT(*) n FROM jobs WHERE user_id=?",
                (user["user_id"],),
            ).fetchone()["n"]
            profile = dict(
                conn.execute(
                    "SELECT * FROM profiles WHERE user_id=?", (user["user_id"],)
                ).fetchone()
            )
            progress_row = conn.execute(
                "SELECT * FROM task_progress WHERE user_id=? AND week=?",
                (user["user_id"], week_number),
            ).fetchone()
        return {
            "profile": profile,
            "week": week_number,
            "task": {**task, "progress": dict(progress_row) if progress_row else None},
            "skills": scores,
            "passed_tasks": passed,
            "total_tasks": 24,
            "projects": projects,
            "jobs": jobs,
        }

    @app.post("/api/ai/coach")
    def coach(
        payload: CoachRequest,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        ensure_task_rows(user["user_id"])
        week_number = current_week(user["user_id"])
        task = next(item for item in curriculum_weeks() if item["week"] == week_number)
        with connection() as conn:
            profile = dict(
                conn.execute(
                    "SELECT * FROM profiles WHERE user_id=?", (user["user_id"],)
                ).fetchone()
            )
            skills = [
                dict(row)
                for row in conn.execute(
                    "SELECT skill_id, score, source FROM skill_scores WHERE user_id=?",
                    (user["user_id"],),
                )
            ]
            jobs = [
                {
                    **dict(row),
                    "analysis": json.loads(row["analysis_json"]),
                }
                for row in conn.execute(
                    """
                    SELECT title, company, analysis_json, captured_at
                    FROM jobs WHERE user_id=? ORDER BY captured_at DESC LIMIT 5
                    """,
                    (user["user_id"],),
                )
            ]
        current_service, _ = service_for_user(user["user_id"])
        result = current_service.coach(profile, task, skills, jobs)
        run_id = record_ai_run(
            user_id=user["user_id"],
            run_kind="coach",
            subject_id=str(week_number),
            input_payload={
                "profile": profile,
                "task_week": week_number,
                "skills": skills,
                "job_titles": [job["title"] for job in jobs],
            },
            result=result,
        )
        return {
            "run_id": run_id,
            "advice": result.output,
            "runtime": {
                "mode": result.mode,
                "provider": result.provider,
                "model": result.model,
                "prompt_version": result.prompt_version,
                "latency_ms": result.latency_ms,
                "error_code": result.error_code,
            },
        }

    @app.get("/api/project-templates")
    def project_templates(user: dict = Depends(require_user)) -> list[dict]:
        return load_project_templates()

    @app.get("/api/projects")
    def projects(user: dict = Depends(require_user)) -> list[dict]:
        with connection() as conn:
            return [
                dict(row)
                for row in conn.execute(
                    "SELECT * FROM projects WHERE user_id=? ORDER BY updated_at DESC",
                    (user["user_id"],),
                )
            ]

    @app.post("/api/projects")
    def create_project(
        payload: ProjectCreate,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        if payload.template_id not in {item["id"] for item in load_project_templates()}:
            raise HTTPException(status_code=422, detail="未知项目模板")
        project_id = uuid.uuid4().hex
        with connection() as conn:
            conn.execute(
                "INSERT INTO projects(id,user_id,template_id,name) VALUES (?,?,?,?)",
                (project_id, user["user_id"], payload.template_id, payload.name),
            )
            conn.execute(
                "INSERT INTO activity(user_id,event_type,detail_json) VALUES (?, 'project_created', ?)",
                (user["user_id"], json.dumps({"project_id": project_id})),
            )
            conn.commit()
        return {"id": project_id, "status": "draft"}

    @app.put("/api/projects/{project_id}")
    def update_project(
        project_id: str,
        payload: ProjectUpdate,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        updates = payload.model_dump(exclude_unset=True)
        with connection() as conn:
            project = conn.execute(
                "SELECT * FROM projects WHERE id=? AND user_id=?",
                (project_id, user["user_id"]),
            ).fetchone()
            if not project:
                raise HTTPException(status_code=404, detail="项目不存在")
            checks = updates.get(
                "gate_checks", json.loads(project["gate_checks"])
            )
            material_fields = {
                "name",
                "problem",
                "prd_url",
                "code_url",
                "demo_url",
                "eval_summary",
                "retro",
                "gate_checks",
            }
            material_change = bool(material_fields & updates.keys())
            merged = {**dict(project), **updates}
            merged_hash = project_content_hash(merged)
            if material_change and "status" not in updates:
                updates["status"] = "review"
            if material_change:
                updates["ai_review_json"] = "{}"
                updates["ai_review_id"] = None
                updates["reviewed_hash"] = None
                updates["public_visible"] = 0
            target_status = updates.get("status", project["status"])
            if target_status == "ready":
                if material_change:
                    raise HTTPException(
                        status_code=422,
                        detail="项目内容已改变，请重新执行 AI 评审",
                    )
                if project["reviewed_hash"] != merged_hash:
                    raise HTTPException(
                        status_code=422,
                        detail="项目评审结论已过期，请重新评审",
                    )
                latest_review = conn.execute(
                    """
                    SELECT output_json FROM ai_runs
                    WHERE user_id=? AND run_kind='project_review' AND subject_id=?
                    ORDER BY created_at DESC LIMIT 1
                    """,
                    (user["user_id"], project_id),
                ).fetchone()
                if not latest_review or json.loads(
                    latest_review["output_json"]
                ).get("verdict") != "ready":
                    raise HTTPException(
                        status_code=422, detail="项目必须先通过 AI 评审"
                    )
                template = next(
                    (
                        item
                        for item in load_project_templates()
                        if item["id"] == project["template_id"]
                    ),
                    None,
                )
                if not template or set(checks) != set(template["gate"]):
                    raise HTTPException(status_code=422, detail="项目门槛未全部确认")
                if not all(
                    str(merged.get(field, "")).strip()
                    for field in (
                        "problem",
                        "prd_url",
                        "code_url",
                        "demo_url",
                        "eval_summary",
                        "retro",
                    )
                ):
                    raise HTTPException(
                        status_code=422,
                        detail="进入作品集前必须补齐问题、PRD、代码、演示、评测和复盘",
                    )
            if "gate_checks" in updates:
                updates["gate_checks"] = json.dumps(
                    updates["gate_checks"], ensure_ascii=False
                )
            if updates:
                updates["updated_at"] = utc_now()
                assignments = ", ".join(f"{key}=?" for key in updates)
                conn.execute(
                    f"UPDATE projects SET {assignments} WHERE id=? AND user_id=?",  # nosec B608
                    (*updates.values(), project_id, user["user_id"]),
                )
                conn.commit()
        return {"ok": True}

    @app.delete("/api/projects/{project_id}")
    def delete_project(
        project_id: str,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        with connection() as conn:
            project = conn.execute(
                "SELECT name FROM projects WHERE id=? AND user_id=?",
                (project_id, user["user_id"]),
            ).fetchone()
            result = conn.execute(
                "DELETE FROM projects WHERE id=? AND user_id=?",
                (project_id, user["user_id"]),
            )
            if result.rowcount == 0:
                raise HTTPException(status_code=404, detail="项目不存在")
            conn.execute(
                "INSERT INTO activity(user_id,event_type,detail_json) VALUES (?, 'project_deleted', ?)",
                (
                    user["user_id"],
                    json.dumps(
                        {"project_id": project_id, "name": project["name"]},
                        ensure_ascii=False,
                    ),
                ),
            )
            conn.commit()
        return {"ok": True}

    @app.post("/api/projects/{project_id}/review")
    def review_project(
        project_id: str,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        with connection() as conn:
            project_row = conn.execute(
                "SELECT * FROM projects WHERE id=? AND user_id=?",
                (project_id, user["user_id"]),
            ).fetchone()
        if not project_row:
            raise HTTPException(status_code=404, detail="项目不存在")
        project = dict(project_row)
        project["gate_checks"] = json.loads(project.get("gate_checks") or "[]")
        template = next(
            (
                item
                for item in load_project_templates()
                if item["id"] == project["template_id"]
            ),
            None,
        )
        if not template:
            raise HTTPException(status_code=422, detail="项目模板不存在")
        previous_review = (
            json.loads(project.get("ai_review_json") or "{}")
            if project.get("ai_review_json")
            else None
        )
        current_service, _ = service_for_user(user["user_id"])
        result = current_service.review_project(project, template, previous_review)
        missing = [
            field
            for field in (
                "problem",
                "prd_url",
                "code_url",
                "demo_url",
                "eval_summary",
                "retro",
            )
            if len(str(project.get(field, "")).strip()) < 10
        ]
        gate_missing = [
            gate
            for gate in template.get("gate", [])
            if gate not in project.get("gate_checks", [])
        ]
        invalid_links = [
            field
            for field in ("prd_url", "code_url", "demo_url")
            if project.get(field)
            and urlparse(str(project[field])).scheme not in {"http", "https"}
        ]
        if result.output["verdict"] == "ready" and (
            missing or gate_missing or invalid_links
        ):
            result.output["verdict"] = "rework"
            result.output["score"] = min(result.output["score"], 70)
            result.output["missing_artifacts"] = sorted(
                set(result.output.get("missing_artifacts", []))
                | set(missing)
                | {f"门槛未确认：{item}" for item in gate_missing}
                | {f"链接格式无效：{item}" for item in invalid_links}
            )
            result.output["next_actions"] = [
                "补齐项目必填字段和全部项目门槛后重新评审"
            ] + result.output.get("next_actions", [])[:4]
            result.output["coach_summary"] = (
                "服务端完整性校验未通过，不能进入作品集。"
                + result.output.get("coach_summary", "")
            )
        run_id = record_ai_run(
            user_id=user["user_id"],
            run_kind="project_review",
            subject_id=project_id,
            input_payload={"project": project, "template_id": template["id"]},
            result=result,
        )
        with connection() as conn:
            project_hash = project_content_hash(project)
            conn.execute(
                """
                UPDATE projects
                SET ai_review_json=?, ai_review_id=?, reviewed_hash=?,
                    status=?, updated_at=?
                WHERE id=? AND user_id=?
                """,
                (
                    json.dumps(result.output, ensure_ascii=False),
                    run_id,
                    project_hash,
                    "ready" if result.output["verdict"] == "ready" else "review",
                    utc_now(),
                    project_id,
                    user["user_id"],
                ),
            )
            conn.commit()
        return {
            "review_id": run_id,
            "review": result.output,
            "runtime": {
                "mode": result.mode,
                "provider": result.provider,
                "model": result.model,
                "prompt_version": result.prompt_version,
                "latency_ms": result.latency_ms,
                "error_code": result.error_code,
            },
        }

    @app.get("/api/jobs")
    def jobs(user: dict = Depends(require_user)) -> list[dict]:
        with connection() as conn:
            rows = conn.execute(
                "SELECT * FROM jobs WHERE user_id=? ORDER BY captured_at DESC",
                (user["user_id"],),
            ).fetchall()
        return [
            {**dict(row), "analysis": json.loads(row["analysis_json"])} for row in rows
        ]

    @app.get("/api/jobs/{job_id}")
    def job_detail(job_id: str, user: dict = Depends(require_user)) -> dict:
        with connection() as conn:
            row = conn.execute(
                "SELECT * FROM jobs WHERE id=? AND user_id=?",
                (job_id, user["user_id"]),
            ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="岗位不存在")
        return {**dict(row), "analysis": json.loads(row["analysis_json"])}

    @app.put("/api/jobs/{job_id}")
    def update_job(
        job_id: str,
        payload: JobUpdate,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        with connection() as conn:
            existing = conn.execute(
                "SELECT id FROM jobs WHERE id=? AND user_id=?",
                (job_id, user["user_id"]),
            ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="岗位不存在")

        title = payload.title.strip()
        company = payload.company.strip()
        source_url = payload.source_url.strip()
        jd_text = payload.jd_text.strip()
        source_kind = "manual"
        if source_url:
            parsed_url = urlparse(source_url)
            if parsed_url.scheme not in {"http", "https"} or not parsed_url.hostname:
                raise HTTPException(status_code=422, detail="岗位链接必须是 HTTP/HTTPS 地址")
            source_kind = "public_url"
            if not jd_text:
                try:
                    imported_title, imported_text = fetch_public_html(source_url)
                except ImportErrorSafe as exc:
                    raise HTTPException(status_code=422, detail=str(exc)) from exc
                title = title or imported_title or source_url
                jd_text = imported_text
        if len(jd_text) < 50:
            raise HTTPException(status_code=422, detail="JD 文本太短")

        current_service, _ = service_for_user(user["user_id"])
        result = current_service.analyze_job(title, jd_text)
        analysis = {
            **result.output,
            "_runtime": {
                "mode": result.mode,
                "provider": result.provider,
                "model": result.model,
                "prompt_version": result.prompt_version,
                "latency_ms": result.latency_ms,
                "error_code": result.error_code,
            },
        }
        with connection() as conn:
            update_result = conn.execute(
                """
                UPDATE jobs
                SET company=?, title=?, source_url=?, source_kind=?,
                    jd_text=?, analysis_json=?, captured_at=?
                WHERE id=? AND user_id=?
                """,
                (
                    company,
                    title,
                    source_url,
                    source_kind,
                    jd_text,
                    json.dumps(analysis, ensure_ascii=False),
                    utc_now(),
                    job_id,
                    user["user_id"],
                ),
            )
            if update_result.rowcount == 0:
                raise HTTPException(status_code=404, detail="岗位不存在")
            conn.execute(
                "INSERT INTO activity(user_id,event_type,detail_json) VALUES (?, 'job_updated', ?)",
                (
                    user["user_id"],
                    json.dumps(
                        {
                            "job_id": job_id,
                            "title": title,
                            "source_kind": source_kind,
                        },
                        ensure_ascii=False,
                    ),
                ),
            )
            conn.commit()
        record_ai_run(
            user_id=user["user_id"],
            run_kind="job_analysis",
            subject_id=job_id,
            input_payload={
                "title": title,
                "company": company,
                "source_url": source_url,
                "jd_text": jd_text,
                "operation": "update",
            },
            result=result,
        )
        return {
            "id": job_id,
            "analysis": analysis,
            "source_kind": source_kind,
            "updated": True,
        }

    @app.delete("/api/jobs/{job_id}")
    def delete_job(
        job_id: str,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        with connection() as conn:
            result = conn.execute(
                "DELETE FROM jobs WHERE id=? AND user_id=?",
                (job_id, user["user_id"]),
            )
            if result.rowcount == 0:
                raise HTTPException(status_code=404, detail="岗位不存在")
            conn.execute(
                "INSERT INTO activity(user_id,event_type,detail_json) VALUES (?, 'job_deleted', ?)",
                (user["user_id"], json.dumps({"job_id": job_id})),
            )
            conn.commit()
        return {"ok": True}

    @app.post("/api/jobs")
    def create_job(
        payload: JobCreate,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        title = payload.title.strip()
        company = payload.company.strip()
        source_url = payload.source_url.strip()
        jd_text = payload.jd_text.strip()
        source_kind = "manual"
        if source_url:
            parsed_url = urlparse(source_url)
            if parsed_url.scheme not in {"http", "https"} or not parsed_url.hostname:
                raise HTTPException(status_code=422, detail="岗位链接必须是 HTTP/HTTPS 地址")
            source_kind = "public_url"
            if not jd_text:
                try:
                    imported_title, imported_text = fetch_public_html(source_url)
                except ImportErrorSafe as exc:
                    raise HTTPException(status_code=422, detail=str(exc)) from exc
                title = title or imported_title or source_url
                jd_text = imported_text
        if len(jd_text) < 50:
            raise HTTPException(status_code=422, detail="JD 文本太短")
        current_service, _ = service_for_user(user["user_id"])
        result = current_service.analyze_job(title, jd_text)
        analysis = {
            **result.output,
            "_runtime": {
                "mode": result.mode,
                "provider": result.provider,
                "model": result.model,
                "prompt_version": result.prompt_version,
                "latency_ms": result.latency_ms,
                "error_code": result.error_code,
            },
        }
        job_id = uuid.uuid4().hex
        with connection() as conn:
            conn.execute(
                """
                INSERT INTO jobs(id,user_id,company,title,source_url,source_kind,jd_text,analysis_json,captured_at)
                VALUES (?,?,?,?,?,?,?,?,?)
                """,
                (
                    job_id,
                    user["user_id"],
                    company,
                    title,
                    source_url,
                    source_kind,
                    jd_text,
                    json.dumps(analysis, ensure_ascii=False),
                    utc_now(),
                ),
            )
            conn.execute(
                "INSERT INTO activity(user_id,event_type,detail_json) VALUES (?, 'job_imported', ?)",
                (user["user_id"], json.dumps({"job_id": job_id})),
            )
            conn.commit()
        record_ai_run(
            user_id=user["user_id"],
            run_kind="job_analysis",
            subject_id=job_id,
            input_payload={
                "title": title,
                "company": company,
                "source_url": source_url,
                "jd_text": jd_text,
            },
            result=result,
        )
        return {"id": job_id, "analysis": analysis, "source_kind": source_kind}

    @app.get("/api/applications")
    def applications(user: dict = Depends(require_user)) -> list[dict]:
        with connection() as conn:
            return [
                dict(row)
                for row in conn.execute(
                    """
                    SELECT * FROM applications WHERE user_id=?
                    ORDER BY
                        CASE status
                            WHEN 'interview' THEN 1
                            WHEN 'offer' THEN 2
                            WHEN 'screening' THEN 3
                            WHEN 'applied' THEN 4
                            WHEN 'saved' THEN 5
                            WHEN 'rejected' THEN 6
                            ELSE 7
                        END,
                        updated_at DESC
                    """,
                    (user["user_id"],),
                )
            ]

    @app.post("/api/applications")
    def create_application(
        payload: ApplicationCreate,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        company = payload.company.strip()
        title = payload.title.strip()
        with connection() as conn:
            if payload.job_id:
                job = conn.execute(
                    "SELECT company, title FROM jobs WHERE id=? AND user_id=?",
                    (payload.job_id, user["user_id"]),
                ).fetchone()
                if not job:
                    raise HTTPException(status_code=404, detail="岗位不存在")
                duplicate = conn.execute(
                    """
                    SELECT id FROM applications
                    WHERE user_id=? AND job_id=?
                    """,
                    (user["user_id"], payload.job_id),
                ).fetchone()
                if duplicate:
                    raise HTTPException(status_code=409, detail="该岗位已在投递看板")
                company = company or job["company"]
                title = title or job["title"]
            application_id = uuid.uuid4().hex
            now = utc_now()
            applied_at = payload.applied_at or (
                now if payload.status != "saved" else None
            )
            conn.execute(
                """
                INSERT INTO applications(
                    id,user_id,job_id,company,title,status,resume_version,
                    applied_at,next_action,next_action_at,notes,created_at,updated_at
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    application_id,
                    user["user_id"],
                    payload.job_id,
                    company,
                    title,
                    payload.status,
                    payload.resume_version.strip(),
                    applied_at,
                    payload.next_action.strip(),
                    payload.next_action_at,
                    payload.notes.strip(),
                    now,
                    now,
                ),
            )
            conn.execute(
                "INSERT INTO activity(user_id,event_type,detail_json) VALUES (?, 'application_created', ?)",
                (
                    user["user_id"],
                    json.dumps(
                        {"application_id": application_id, "job_id": payload.job_id},
                        ensure_ascii=False,
                    ),
                ),
            )
            conn.commit()
        return {"id": application_id}

    @app.put("/api/applications/{application_id}")
    def update_application(
        application_id: str,
        payload: ApplicationUpdate,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        updates = payload.model_dump(exclude_unset=True)
        with connection() as conn:
            existing = conn.execute(
                "SELECT * FROM applications WHERE id=? AND user_id=?",
                (application_id, user["user_id"]),
            ).fetchone()
            if not existing:
                raise HTTPException(status_code=404, detail="投递记录不存在")
            if updates.get("status") and updates["status"] != "saved" and not (
                updates.get("applied_at") or existing["applied_at"]
            ):
                updates["applied_at"] = utc_now()
            if updates:
                updates["updated_at"] = utc_now()
                assignments = ", ".join(f"{key}=?" for key in updates)
                conn.execute(
                    f"UPDATE applications SET {assignments} WHERE id=? AND user_id=?",  # nosec B608
                    (*updates.values(), application_id, user["user_id"]),
                )
                conn.execute(
                    "INSERT INTO activity(user_id,event_type,detail_json) VALUES (?, 'application_updated', ?)",
                    (
                        user["user_id"],
                        json.dumps(
                            {"application_id": application_id, "fields": list(updates)},
                            ensure_ascii=False,
                        ),
                    ),
                )
                conn.commit()
        return {"ok": True}

    @app.delete("/api/applications/{application_id}")
    def delete_application(
        application_id: str,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        with connection() as conn:
            result = conn.execute(
                "DELETE FROM applications WHERE id=? AND user_id=?",
                (application_id, user["user_id"]),
            )
            if result.rowcount == 0:
                raise HTTPException(status_code=404, detail="投递记录不存在")
            conn.execute(
                "INSERT INTO activity(user_id,event_type,detail_json) VALUES (?, 'application_deleted', ?)",
                (
                    user["user_id"],
                    json.dumps({"application_id": application_id}),
                ),
            )
            conn.commit()
        return {"ok": True}

    @app.get("/api/portfolio")
    def portfolio(user: dict = Depends(require_user)) -> dict:
        with connection() as conn:
            profile = dict(
                conn.execute(
                    "SELECT * FROM profiles WHERE user_id=?", (user["user_id"],)
                ).fetchone()
            )
            tasks = [
                {**dict(row), "week_data": None}
                for row in conn.execute(
                    """
                    SELECT week, evidence, reflection, score, public_visible
                    FROM task_progress
                    WHERE user_id=? AND status='passed'
                    ORDER BY week
                    """,
                    (user["user_id"],),
                )
            ]
            for item in tasks:
                item["week_data"] = next(
                    week for week in curriculum_weeks() if week["week"] == item["week"]
                )
            projects = [
                dict(row)
                for row in conn.execute(
                    """
                    SELECT * FROM projects WHERE user_id=? AND status='ready'
                    ORDER BY updated_at DESC
                    """,
                    (user["user_id"],),
                )
            ]
        return {
            "display_name": user["display_name"],
            "target_role": profile["target_role"],
            "target_city": profile["target_city"],
            "public_token": profile.get("public_token"),
            "public_path": (
                f"/portfolio/{profile['public_token']}"
                if profile.get("public_token")
                else None
            ),
            "tasks": tasks,
            "projects": projects,
        }

    @app.put("/api/portfolio/visibility")
    def set_portfolio_visibility(
        payload: PortfolioVisibilityRequest,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        with connection() as conn:
            if payload.kind == "task":
                try:
                    week = int(payload.item_id)
                except ValueError as exc:
                    raise HTTPException(status_code=422, detail="任务周次无效") from exc
                result = conn.execute(
                    """
                    UPDATE task_progress SET public_visible=?, updated_at=?
                    WHERE user_id=? AND week=? AND status='passed'
                    """,
                    (
                        1 if payload.visible else 0,
                        utc_now(),
                        user["user_id"],
                        week,
                    ),
                )
            else:
                result = conn.execute(
                    """
                    UPDATE projects SET public_visible=?, updated_at=?
                    WHERE id=? AND user_id=? AND status='ready'
                    """,
                    (
                        1 if payload.visible else 0,
                        utc_now(),
                        payload.item_id,
                        user["user_id"],
                    ),
                )
            if result.rowcount == 0:
                raise HTTPException(
                    status_code=404,
                    detail="只有已通过的任务或 ready 项目可以设置公开",
                )
            conn.commit()
        return {"ok": True, "visible": payload.visible}

    @app.post("/api/portfolio/share")
    def share_portfolio(
        payload: PortfolioShareRequest,
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        with connection() as conn:
            row = conn.execute(
                "SELECT public_token FROM profiles WHERE user_id=?",
                (user["user_id"],),
            ).fetchone()
            token = row["public_token"] if row else None
            if not token or payload.rotate:
                token = secrets.token_urlsafe(18)
                conn.execute(
                    "UPDATE profiles SET public_token=? WHERE user_id=?",
                    (token, user["user_id"]),
                )
            conn.commit()
        return {"token": token, "path": f"/portfolio/{token}"}

    @app.delete("/api/portfolio/share")
    def revoke_portfolio(
        user: dict = Depends(require_user),
        csrf: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict:
        require_csrf(user, csrf)
        with connection() as conn:
            conn.execute(
                "UPDATE profiles SET public_token=NULL WHERE user_id=?",
                (user["user_id"],),
            )
            conn.execute(
                "INSERT INTO activity(user_id,event_type,detail_json) VALUES (?, 'portfolio_revoked', '{}')",
                (user["user_id"],),
            )
            conn.commit()
        return {"ok": True}

    @app.get("/portfolio/{token}", include_in_schema=False)
    def public_portfolio(token: str) -> FileResponse:
        with connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM profiles WHERE public_token=?", (token,)
            ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="作品集不存在或未公开")
        return FileResponse(STATIC / "portfolio.html")

    @app.get("/api/public/portfolio/{token}")
    def public_portfolio_data(token: str) -> dict:
        with connection() as conn:
            profile = conn.execute(
                "SELECT user_id, target_role, target_city FROM profiles WHERE public_token=?",
                (token,),
            ).fetchone()
            if not profile:
                raise HTTPException(status_code=404, detail="作品集不存在")
            user_row = conn.execute(
                "SELECT display_name FROM users WHERE id=?", (profile["user_id"],)
            ).fetchone()
            tasks = [
                dict(row)
                for row in conn.execute(
                    """
                    SELECT week, evidence, reflection, score
                    FROM task_progress
                    WHERE user_id=? AND status='passed' AND public_visible=1
                    ORDER BY week
                    """,
                    (profile["user_id"],),
                )
            ]
            projects = [
                dict(row)
                for row in conn.execute(
                    """
                    SELECT name, problem, prd_url, code_url, demo_url,
                           eval_summary, retro
                    FROM projects
                    WHERE user_id=? AND status='ready' AND public_visible=1
                    """,
                    (profile["user_id"],),
                )
            ]
        return {
            "display_name": user_row["display_name"],
            "target_role": profile["target_role"],
            "target_city": profile["target_city"],
            "tasks": tasks,
            "projects": projects,
        }

    @app.get("/api/content")
    def content_meta(user: dict = Depends(require_user)) -> dict:
        sources = []
        if SOURCE_REGISTRY.exists():
            sources = json.loads(SOURCE_REGISTRY.read_text(encoding="utf-8"))
        version_info = load_version_info()
        return {
            "curriculum_version": version_info["curriculum_version"],
            "content_review_date": version_info["content_review_date"],
            "skills": load_skills(),
            "sources": sources,
            "product_version": APP_VERSION,
            "credential_policy": load_credential_policy(),
            "credential_framework": load_credential_framework(),
            "assessment_rubric": load_assessment_rubric(),
            "resources": resource_index(),
        }

    @app.get("/api/resources/{resource_id:path}")
    def resource_detail(resource_id: str, user: dict = Depends(require_user)) -> dict:
        resource = next(
            (item for item in resource_index() if item["id"] == resource_id),
            None,
        )
        if not resource:
            raise HTTPException(status_code=404, detail="内容不存在")
        path = (TEACHING_ROOT / resource["path"]).resolve()
        if not path.is_relative_to(TEACHING_ROOT.resolve()) or not path.is_file():
            raise HTTPException(status_code=404, detail="内容不存在")
        source = path.read_text(encoding="utf-8")
        body = markdown.markdown(
            source,
            extensions=["tables", "fenced_code", "sane_lists"],
        )
        return {**resource, "html": body}

    @app.get("/api/resource")
    def resource_detail_query(
        resource_id: str = Query(min_length=1, max_length=300),
        user: dict = Depends(require_user),
    ) -> dict:
        return resource_detail(resource_id, user)

    return app


app = build_app()
