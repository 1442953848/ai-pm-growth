"""Create a small normalized SQLite market from bundled sample data."""

from __future__ import annotations

import csv
import sqlite3
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def initialize(target: str | Path = ROOT / "market.db") -> Path:
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        target.unlink()
    connection = sqlite3.connect(target)
    try:
        connection.executescript(
            """
            CREATE TABLE jobs (
                job_id INTEGER PRIMARY KEY,
                company TEXT NOT NULL,
                title TEXT NOT NULL,
                role_type TEXT NOT NULL,
                city TEXT NOT NULL,
                salary_low INTEGER NOT NULL,
                salary_high INTEGER NOT NULL
            );
            CREATE TABLE skills (
                skill_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL
            );
            CREATE TABLE job_skills (
                job_id INTEGER NOT NULL,
                skill_id INTEGER NOT NULL,
                PRIMARY KEY (job_id, skill_id),
                FOREIGN KEY (job_id) REFERENCES jobs(job_id) ON DELETE CASCADE,
                FOREIGN KEY (skill_id) REFERENCES skills(skill_id) ON DELETE CASCADE
            );
            """
        )
        with (ROOT / "data" / "jobs.csv").open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                connection.execute(
                    """
                    INSERT INTO jobs(job_id,company,title,role_type,city,salary_low,salary_high)
                    VALUES (?,?,?,?,?,?,?)
                    """,
                    (
                        int(row["job_id"]),
                        row["company"],
                        row["title"],
                        row["role_type"],
                        row["city"],
                        int(row["salary_low"]),
                        int(row["salary_high"]),
                    ),
                )
                for skill in row["skills"].split("|"):
                    connection.execute(
                        "INSERT OR IGNORE INTO skills(name) VALUES (?)",
                        (skill.strip(),),
                    )
                    skill_id = connection.execute(
                        "SELECT skill_id FROM skills WHERE name=?",
                        (skill.strip(),),
                    ).fetchone()[0]
                    connection.execute(
                        "INSERT INTO job_skills(job_id,skill_id) VALUES (?,?)",
                        (int(row["job_id"]), skill_id),
                    )
        connection.commit()
    finally:
        connection.close()
    return target


if __name__ == "__main__":
    path = initialize()
    print(f"created {path}")
