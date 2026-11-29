"""Fail when a local Markdown link points to a missing repository file."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]
LINK_PATTERN = re.compile(r"(?<!!)\[[^\]]*\]\(([^)]+)\)")


def without_code_blocks(text: str) -> str:
    return re.sub(r"```.*?```", "", text, flags=re.DOTALL)


def main() -> int:
    failures: list[str] = []
    for source in ROOT.rglob("*.md"):
        if source.name == "教材合订本.md":
            continue
        if any(
            part in {".git", "node_modules", "backups", "logs", "ui-smoke", "dogfood-output"}
            for part in source.parts
        ):
            continue
        text = without_code_blocks(source.read_text(encoding="utf-8"))
        for raw_target in LINK_PATTERN.findall(text):
            target = raw_target.strip().split(" ", 1)[0].strip("<>")
            parsed = urlparse(target)
            if parsed.scheme or target.startswith(("#", "mailto:")):
                continue
            local = unquote(parsed.path)
            if not local:
                continue
            resolved = (source.parent / local).resolve()
            if not resolved.exists():
                failures.append(
                    f"{source.relative_to(ROOT)} -> {target}"
                )
    if failures:
        print("Broken local Markdown links:")
        for failure in failures:
            print(f"- {failure}")
        return 1
    print("All local Markdown links resolve.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
