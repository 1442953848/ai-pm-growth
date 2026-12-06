"""Run the curriculum and product checks used by the monthly update task."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(*args: str) -> None:
    print("+", " ".join(args))
    subprocess.run(args, cwd=ROOT, check=True)


def main() -> int:
    python = sys.executable
    run(python, "scripts/build_curriculum.py")
    run(python, "scripts/check_links.py")
    run(python, "scripts/test_labs.py")
    run(python, "-m", "unittest", "-v")
    node = shutil.which("node")
    if node:
        run(node, "--check", "static/app.js")
    else:
        print("node not found; JavaScript syntax check skipped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
