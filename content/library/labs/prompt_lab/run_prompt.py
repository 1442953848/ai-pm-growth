"""Run one prompt-lab question in mock mode by default."""

from __future__ import annotations

import argparse
import json

from evaluator import validate_output
from model_client import mock_prompt, real_prompt


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Prompt 结构化输出实验")
    parser.add_argument("question")
    parser.add_argument("--source", default="")
    parser.add_argument("--real", action="store_true")
    parser.add_argument("--version", choices=["v1", "v2"], default="v2")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    output = (
        real_prompt(args.question, args.source)
        if args.real
        else mock_prompt(args.version, args.question, args.source)
    )
    print(json.dumps({"output": output}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
