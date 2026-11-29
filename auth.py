"""Password authentication and server-side sessions."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import Cookie, Header, HTTPException, Request

from db import connection


SESSION_COOKIE = "pm_session"
SESSION_DAYS = 7
PBKDF2_ITERATIONS = 310_000


def hash_password(password: str, salt_hex: str | None = None) -> tuple[str, str]:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS
    )
    return digest.hex(), salt.hex()


def verify_password(password: str, salt_hex: str, expected_hash: str) -> bool:
    actual, _ = hash_password(password, salt_hex)
    return hmac.compare_digest(actual, expected_hash)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session(user_id: str) -> tuple[str, str, datetime]:
    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(24)
    expires = datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)
    with connection() as conn:
        conn.execute(
            "DELETE FROM sessions WHERE expires_at < ?",
            (datetime.now(timezone.utc).isoformat(),),
        )
        conn.execute(
            """
            INSERT INTO sessions(token_hash, user_id, csrf_token, expires_at)
            VALUES (?, ?, ?, ?)
            """,
            (hash_token(token), user_id, csrf, expires.isoformat()),
        )
        conn.commit()
    return token, csrf, expires


def get_session(token: str | None) -> dict | None:
    if not token:
        return None
    with connection() as conn:
        row = conn.execute(
            """
            SELECT s.user_id, s.csrf_token, s.expires_at,
                   u.email, u.display_name, u.role
            FROM sessions s JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = ?
            """,
            (hash_token(token),),
        ).fetchone()
    if not row:
        return None
    if datetime.fromisoformat(row["expires_at"]) <= datetime.now(timezone.utc):
        return None
    return dict(row)


def require_user(
    session_token: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> dict:
    session = get_session(session_token)
    if not session:
        raise HTTPException(status_code=401, detail="请先登录")
    return session


def require_csrf(
    user: dict,
    csrf_header: str | None,
) -> None:
    if not csrf_header or not hmac.compare_digest(
        csrf_header, user["csrf_token"]
    ):
        raise HTTPException(status_code=403, detail="CSRF 校验失败")


def create_user(email: str, password: str, display_name: str) -> dict:
    user_id = uuid.uuid4().hex
    password_hash, salt = hash_password(password)
    with connection() as conn:
        try:
            conn.execute(
                """
                INSERT INTO users(id, email, display_name, password_hash, salt)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, email.lower().strip(), display_name.strip(), password_hash, salt),
            )
            conn.execute("INSERT INTO profiles(user_id) VALUES (?)", (user_id,))
            conn.execute(
                """
                INSERT INTO activity(user_id, event_type, detail_json)
                VALUES (?, 'account_created', '{}')
                """,
                (user_id,),
            )
            conn.commit()
        except Exception as exc:
            conn.rollback()
            if "UNIQUE" in str(exc):
                raise ValueError("该邮箱已注册") from exc
            raise
    return {
        "id": user_id,
        "email": email.lower().strip(),
        "display_name": display_name.strip(),
        "role": "learner",
    }


def authenticate(email: str, password: str) -> dict | None:
    with connection() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?",
            (email.lower().strip(),),
        ).fetchone()
    if not row or not verify_password(password, row["salt"], row["password_hash"]):
        return None
    return {
        "id": row["id"],
        "email": row["email"],
        "display_name": row["display_name"],
        "role": row["role"],
    }
