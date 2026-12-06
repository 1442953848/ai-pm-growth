"""Build the downloadable Markdown bundle and offline HTML edition."""

from __future__ import annotations

import html
import re
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "content" / "library"


def ordered_files() -> list[Path]:
    files = sorted(LIBRARY.glob("[0-1][0-9]-*.md"))
    files.extend(sorted((LIBRARY / "配套实例册").glob("*.md")))
    files.extend(sorted((LIBRARY / "labs").glob("*/README.md")))
    return files


def main() -> int:
    files = ordered_files()
    parts = []
    toc = []
    markdown_parts = []
    for path in files:
        text = path.read_text(encoding="utf-8").strip()
        relative = path.relative_to(LIBRARY)
        anchor = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "-", relative.stem).strip("-")
        parts.append(f'<section id="{anchor}">\n{markdown.markdown(text, extensions=["tables", "fenced_code", "toc", "sane_lists"])}\n</section>')
        heading = next(
            (line.lstrip("#").strip() for line in text.splitlines() if line.startswith("# ")),
            path.stem,
        )
        toc.append(f'<li><a href="#{anchor}">{html.escape(heading)}</a></li>')
        markdown_parts.append(
            f"<!-- source: {relative.as_posix()} -->\n\n{text}\n"
        )
    bundle = "\n\n---\n\n".join(markdown_parts)
    (LIBRARY / "教材合订本.md").write_text(bundle.rstrip() + "\n", encoding="utf-8")
    title = "AI 产品经理与开发能力从零教材（非认证）"
    document = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
<style>
:root{{--ink:#173033;--muted:#66777a;--paper:#fffdf8;--bg:#f2efe7;--teal:#0b766d;--line:#ddd8ce}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.75 system-ui,"Microsoft YaHei",sans-serif}}
.layout{{display:grid;grid-template-columns:290px minmax(0,1fr);min-height:100vh}} nav{{position:sticky;top:0;height:100vh;overflow:auto;padding:28px 22px;background:#102a2b;color:white}}
nav h1{{font-size:20px;line-height:1.3}} nav p{{color:#a9c4c0;font-size:13px}} nav ol{{padding-left:20px}} nav a{{color:#dcece9;text-decoration:none;font-size:13px}}
main{{max-width:980px;padding:48px 42px 100px}} section{{background:var(--paper);border:1px solid var(--line);border-radius:16px;padding:28px;margin:0 0 22px;box-shadow:0 12px 30px rgba(20,40,40,.06)}}
h1,h2,h3{{line-height:1.3}} h1{{font-size:34px}} h2{{font-size:25px;border-bottom:1px solid var(--line);padding-bottom:8px}} h3{{font-size:20px}}
code{{background:#ece8df;padding:2px 5px;border-radius:5px}} pre{{overflow:auto;background:#102a2b;color:#eef7f4;padding:16px;border-radius:10px}} pre code{{background:transparent;padding:0}}
table{{border-collapse:collapse;width:100%;display:block;overflow:auto}} th,td{{border:1px solid var(--line);padding:8px 10px;text-align:left}} blockquote{{margin-left:0;border-left:4px solid #e87943;padding:10px 16px;background:#fae4d6}}
.notice{{background:#fae4d6;border:1px solid #edc6b2;border-radius:10px;padding:12px;color:#7a3d1e}} @media(max-width:800px){{.layout{{display:block}}nav{{position:static;height:auto}}main{{padding:20px}}}}
</style></head><body><div class="layout"><nav><h1>{html.escape(title)}</h1>
<p>非认证自学资料，不授予证书、学分、学位或职业资格。</p><ol>{''.join(toc)}</ol></nav>
<main><div class="notice">本离线教材是独立编辑方案，没有院校、政府机构、厂商或行业协会背书。来源可追溯不等同于认证。</div>{''.join(parts)}</main></div></body></html>
"""
    (LIBRARY / "教材在线版.html").write_text(document, encoding="utf-8")
    print(f"built {len(files)} source files")
    print(LIBRARY / "教材在线版.html")
    print(LIBRARY / "教材合订本.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
