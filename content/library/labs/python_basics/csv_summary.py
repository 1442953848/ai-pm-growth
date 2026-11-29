"""Read a small jobs CSV and calculate salary summaries by job type."""

from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path


def _salary_midpoint(row: dict) -> float:
    low = float(row["salary_low"])
    high = float(row["salary_high"])
    if low <= 0 or high < low:
        raise ValueError("salary range is invalid")
    return (low + high) / 2


def summarize(path: str | Path) -> dict:
    groups: dict[str, list[float]] = defaultdict(list)
    with Path(path).open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            groups[row["job_type"]].append(
                (
                    float(row["salary_low"]),
                    float(row["salary_high"]),
                    _salary_midpoint(row),
                )
            )
    return {
        job_type: {
            "count": len(values),
            "avg_low": round(sum(item[0] for item in values) / len(values) / 1000, 1),
            "avg_high": round(sum(item[1] for item in values) / len(values) / 1000, 1),
            "average_midpoint": round(
                sum(item[2] for item in values) / len(values), 1
            ),
        }
        for job_type, values in sorted(groups.items())
    }
