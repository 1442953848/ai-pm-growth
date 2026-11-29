"""Run the bundled SQL exercise and print each result."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from init_db import initialize


ROOT = Path(__file__).resolve().parent


def statements(sql_text: str) -> list[str]:
    without_comments = "\n".join(
        line for line in sql_text.splitlines() if not line.strip().startswith("--")
    )
    return [item.strip() for item in without_comments.split(";") if item.strip()]


def main() -> int:
    database = initialize(ROOT / "market.db")
    queries = statements((ROOT / "queries.sql").read_text(encoding="utf-8"))
    connection = sqlite3.connect(database)
    try:
        for index, query in enumerate(queries, start=1):
            rows = connection.execute(query).fetchall()
            columns = [item[0] for item in connection.execute(query).description]
            print(f"\n查询 {index}: {' | '.join(columns)}")
            for row in rows:
                print(" | ".join(str(item) for item in row))
    finally:
        connection.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
