"""Encrypt per-user model credentials at rest."""

from __future__ import annotations

import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from db import ROOT


KEY_FILE = ROOT / "data" / ".model_encryption_key"


def get_fernet() -> Fernet:
    env_key = os.getenv("MODEL_ENCRYPTION_KEY", "").strip()
    if env_key:
        key = env_key.encode()
    else:
        KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
        if KEY_FILE.exists():
            key = KEY_FILE.read_bytes().strip()
        else:
            key = Fernet.generate_key()
            KEY_FILE.write_bytes(key)
    try:
        return Fernet(key)
    except ValueError as exc:
        raise RuntimeError("MODEL_ENCRYPTION_KEY 格式无效") from exc


def encrypt_secret(value: str) -> str:
    if not value:
        raise ValueError("密钥不能为空")
    return get_fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_secret(value: str) -> str:
    try:
        return get_fernet().decrypt(value.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise RuntimeError("模型密钥无法解密，请重新配置") from exc
