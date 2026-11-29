"""Run every bundled teaching lab from its own directory."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
LABS = ROOT / "content" / "library" / "labs"


def run(cwd: Path, *args: str) -> None:
    print(f"\n[{cwd.name}] {' '.join(args)}")
    subprocess.run(args, cwd=cwd, check=True)


def main() -> int:
    python = sys.executable
    run(LABS / "python_basics", python, "run_examples.py")
    run(LABS / "python_basics", python, "-m", "unittest", "-v")
    run(
        LABS / "job_analyzer",
        python,
        "analyze.py",
        "--jd",
        "examples/jd.txt",
        "--profile",
        "examples/profile.json",
        "--output",
        "report.md",
    )
    run(LABS / "job_analyzer", python, "-m", "unittest", "-v")
    run(LABS / "prompt_lab", python, "run_eval.py")
    run(LABS / "prompt_lab", python, "-m", "unittest", "-v")
    run(LABS / "sql_market", python, "run_queries.py")
    run(LABS / "sql_market", python, "-m", "unittest", "-v")
    run(LABS / "rag_assistant", python, "run_eval.py")
    run(LABS / "rag_assistant", python, "-m", "unittest", "-v")
    run(LABS / "workflow_agent", python, "run_eval.py")
    run(LABS / "workflow_agent", python, "-m", "unittest", "-v")
    run(LABS / "mini_web_app", python, "-m", "unittest", "-v")
    print("\nAll teaching labs passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
