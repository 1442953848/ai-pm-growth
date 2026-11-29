"""Runnable rule-based JD analyzer used by course week 1 and project A."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path


SKILL_ALIASES = {
    "需求分析": ["需求分析", "需求调研", "用户研究"],
    "业务流程": ["业务流程", "流程梳理", "业务抽象"],
    "PRD": ["prd", "产品需求文档"],
    "原型": ["原型", "axure", "figma"],
    "项目管理": ["项目管理", "跨团队", "交付"],
    "数据分析": ["数据分析", "经营分析"],
    "SQL": ["sql", "数据库查询"],
    "指标": ["指标", "kpi", "度量"],
    "BI": ["bi", "看板", "报表"],
    "大模型": ["大模型", "llm"],
    "Prompt": ["prompt", "提示词"],
    "RAG": ["rag", "知识库", "检索增强"],
    "Agent": ["agent", "智能体"],
    "API": ["api", "接口"],
    "Python": ["python"],
    "安全合规": ["安全", "合规", "隐私"],
    "权限": ["权限", "角色控制"],
    "评测": ["评测", "效果评估", "badcase"],
    "商业化": ["商业化", "roi", "客户成功"],
}


def analyze_jd(text: str, profile: dict) -> dict:
    lowered = text.lower()
    counts: Counter[str] = Counter()
    evidence: dict[str, list[str]] = {}
    for skill, aliases in SKILL_ALIASES.items():
        hits = [alias for alias in aliases if alias.lower() in lowered]
        if hits:
            counts[skill] = len(hits)
            evidence[skill] = hits
    required = set(counts)
    owned = {
        str(item).strip()
        for item in profile.get("evidenced_skills", [])
        if str(item).strip()
    }
    matched = sorted(required & owned)
    missing = sorted(required - owned)
    coverage = len(matched) / len(required) if required else 0.0
    return {
        "required_skill_count": len(required),
        "evidenced_skill_count": len(matched),
        "coverage": round(coverage, 3),
        "matched": matched,
        "missing": missing,
        "evidence": evidence,
    }


def render_report(title: str, text: str, profile: dict, result: dict) -> str:
    lines = [
        f"# JD 分析：{title}",
        "",
        "> 覆盖率只表示预设词表中的命中与个人证据交集，不是录用概率。",
        "",
        "## 基本结论",
        "",
        f"- 预设技能命中：{result['required_skill_count']}",
        f"- 有证据技能：{result['evidenced_skill_count']}",
        f"- 规则覆盖率：{result['coverage']:.1%}",
        "",
        "## 已覆盖能力",
        "",
    ]
    lines.extend(f"- {item}" for item in result["matched"]) if result["matched"] else lines.append("- 暂无")
    lines.extend(["", "## 能力缺口", ""])
    lines.extend(f"- {item}" for item in result["missing"]) if result["missing"] else lines.append("- 暂无")
    lines.extend(
        [
            "",
            "## 命中依据",
            "",
            "| 能力 | 原文关键词 |",
            "|---|---|",
        ]
    )
    for skill, hits in sorted(result["evidence"].items()):
        lines.append(f"| {skill} | {'、'.join(hits)} |")
    lines.extend(
        [
            "",
            "## 必须人工复核",
            "",
            "- 词表未覆盖的职责。",
            "- 工作年限是否真实匹配。",
            "- 证据深度是否足以支撑面试追问。",
            "- 岗位是否仍在招聘以及薪资口径。",
            "",
            "## 输入 JD",
            "",
            text.strip(),
            "",
        ]
    )
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="规则版公开 JD 分析器")
    parser.add_argument("--jd", default="examples/jd.txt")
    parser.add_argument("--profile", default="examples/profile.json")
    parser.add_argument("--output", default="report.md")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    text = Path(args.jd).read_text(encoding="utf-8")
    profile = json.loads(Path(args.profile).read_text(encoding="utf-8"))
    result = analyze_jd(text, profile)
    report = render_report(profile.get("target_title", "目标岗位"), text, profile, result)
    Path(args.output).write_text(report, encoding="utf-8")
    print(
        f"required_skill_count={result['required_skill_count']} "
        f"evidenced_skill_count={result['evidenced_skill_count']} "
        f"coverage={result['coverage']:.3f}"
    )
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
