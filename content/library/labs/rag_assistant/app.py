"""CLI for the permission-aware extractive RAG teaching project."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from rag_engine import RagAssistant, load_documents


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="无密钥本地 RAG 教学助手")
    parser.add_argument("question")
    parser.add_argument("--role", choices=["employee", "finance", "security"], default="employee")
    parser.add_argument("--as-of", default="2026-11-28")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    documents = load_documents(Path(__file__).with_name("docs.json"))
    answer = RagAssistant(documents).ask(
        args.question,
        role=args.role,
        as_of=args.as_of,
    )
    print(json.dumps(answer, ensure_ascii=False, indent=2))
    return {"answered": 0, "insufficient_evidence": 2, "requires_human": 3}[
        answer["status"]
    ]


if __name__ == "__main__":
    raise SystemExit(main())
