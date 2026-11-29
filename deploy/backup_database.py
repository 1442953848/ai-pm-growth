"""Create a consistent SQLite backup and retain the newest 14 copies."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "product.db"
BACKUP_DIR = ROOT / "backups"


def main() -> int:
    if not SOURCE.exists():
        raise SystemExit(f"database not found: {SOURCE}")
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    target = BACKUP_DIR / f"product-{datetime.now():%Y%m%d-%H%M%S}.db"
    source = sqlite3.connect(SOURCE)
    destination = sqlite3.connect(target)
    try:
        source.backup(destination)
    finally:
        destination.close()
        source.close()
    backups = sorted(BACKUP_DIR.glob("product-*.db"), key=lambda item: item.stat().st_mtime, reverse=True)
    for old in backups[14:]:
        old.unlink()
    print(f"backup created: {target}")
    print("remember: back up data/.model_encryption_key separately in a secure vault")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
