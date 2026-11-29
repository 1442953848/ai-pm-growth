"""Build information-first learning briefs from the curated content library."""

from __future__ import annotations

import json
import re
from pathlib import Path

from intel import SKILL_NAMES, SKILL_TERMS


ROOT = Path(__file__).resolve().parent / "content" / "library"

PREFERRED_RESOURCES_BY_WEEK = {
    1: ("01-成都岗位地图", "配套实例册/01", "00-课程总览"),
    2: ("07-产品思维", "配套实例册/06"),
    3: ("10-Agent工具调用", "03-AI与LLM基础", "配套实例册/02"),
    4: ("03-AI与LLM基础", "配套实例册/03"),
    5: ("08-PRD", "配套实例册/06"),
    6: ("06-数据SQL", "配套实例册/05"),
    7: ("05-Python", "配套实例册/04"),
    8: ("04-Prompt", "配套实例册/03"),
    9: ("09-RAG", "配套实例册/07", "rag_assistant"),
    10: ("10-Agent", "配套实例册/08", "workflow_agent"),
    11: ("11-Web", "配套实例册/09", "mini_web_app"),
    12: ("12-AI安全", "配套实例册/10"),
    13: ("13-项目实战", "01-成都岗位地图"),
    14: ("13-项目实战", "job_analyzer", "01-成都岗位地图"),
    15: ("06-数据SQL", "sql_market", "13-项目实战"),
    16: ("09-RAG", "rag_assistant", "13-项目实战"),
    17: ("10-Agent", "workflow_agent", "13-项目实战"),
    18: ("13-项目实战", "07-产品思维", "18-事实来源"),
    19: ("11-Web", "12-AI安全", "13-项目实战"),
    20: ("14-作品集", "配套实例册/11", "13-项目实战"),
    21: ("01-成都岗位地图", "14-作品集"),
    22: ("14-作品集", "配套实例册/11"),
    23: ("14-作品集", "17-综合题库", "01-成都岗位地图"),
    24: ("15-技术雷达", "14-作品集", "16-24周学习计划"),
}


def _clean_markdown(value: str) -> str:
    value = re.sub(r"```[a-zA-Z0-9_-]*\n?", "", value)
    value = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", value)
    value = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", value)
    value = re.sub(r"[*_`>#]+", "", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def _bigrams(value: str) -> set[str]:
    lowered = value.lower()
    return {
        lowered[index : index + 2]
        for index in range(max(0, len(lowered) - 1))
        if lowered[index : index + 2].strip()
    }


def _sections(markdown: str) -> list[dict]:
    lines = markdown.splitlines()
    result: list[dict] = []
    title = "章节概览"
    body: list[str] = []

    def flush() -> None:
        text = "\n".join(body).strip()
        if len(_clean_markdown(text)) >= 80:
            result.append({"title": title, "body": text})

    for line in lines:
        if line.startswith("## ") or line.startswith("### "):
            flush()
            title = line.lstrip("#").strip()
            body = []
        elif line.startswith("# "):
            continue
        else:
            body.append(line)
    flush()
    return result


def _takeaways(body: str, limit: int = 3) -> list[str]:
    bullets = []
    table_rows = []
    for line in body.splitlines():
        stripped = line.strip()
        if re.match(r"^[-*]\s+", stripped) or re.match(r"^\d+\.\s+", stripped):
            text = re.sub(r"^[-*]\s+|^\d+\.\s+", "", stripped)
            text = _clean_markdown(text)
            if len(text) >= 8:
                bullets.append(text[:240])
        elif stripped.startswith("|") and stripped.endswith("|"):
            cells = [
                _clean_markdown(item).strip()
                for item in stripped.strip("|").split("|")
            ]
            if cells and not all(set(item) <= {"-", ":", " "} for item in cells):
                meaningful = [item for item in cells if item]
                if len(meaningful) >= 2:
                    table_rows.append("：".join(meaningful[:2])[:240])
    if bullets:
        return bullets[:limit]
    if table_rows:
        return table_rows[:limit]
    plain = _clean_markdown(body)
    sentences = [
        item.strip()
        for item in re.split(r"(?<=[。！？.!?])\s*", plain)
        if len(item.strip()) >= 12
    ]
    return [item[:240] for item in sentences[:limit]]


def _task_terms(task: dict) -> tuple[set[str], list[str], set[str]]:
    terms = [
        task.get("title", ""),
        task.get("why", ""),
        task.get("practice", ""),
        task.get("evidence", ""),
        *task.get("learn", []),
        *task.get("gate", []),
        *[
            term
            for skill_id in task.get("skills", [])
            for term in SKILL_TERMS.get(skill_id, [])
        ],
    ]
    strong = [item.lower() for item in terms if item]
    return _bigrams(" ".join(strong)), strong, set(task.get("skills", []))


def _section_score(
    section: dict,
    resource: dict,
    task_bigrams: set[str],
    strong_terms: list[str],
    task_skills: set[str],
    preferred: tuple[str, ...],
    feedback_scores: dict[str, int],
) -> float:
    text = f"{resource.get('title', '')} {section['title']} {section['body']}"
    lowered = text.lower()
    score = len(task_bigrams & _bigrams(text)) * 0.8
    for term in strong_terms:
        if term and term in lowered:
            score += 10 if len(term) >= 3 else 4
    for skill_id in task_skills:
        if any(term in lowered for term in SKILL_TERMS.get(skill_id, [])):
            score += 4
    if resource.get("kind") == "实例":
        score += 3
    if resource.get("kind") == "项目":
        score += 2
    if any(term in section["title"] for term in ("模板", "示例", "步骤", "清单", "验收")):
        score += 2
    resource_path = resource.get("path", "").replace("\\", "/")
    if any(hint in resource_path for hint in preferred):
        score += 45
    if resource_path.startswith(("00-", "15-", "16-", "17-", "18-")) and not any(
        hint in resource_path for hint in preferred
    ):
        score -= 10
    score -= feedback_scores.get(resource.get("id", ""), 0) * 12
    return score


def _candidate_sections(
    resources: list[dict],
    preferred: tuple[str, ...],
) -> list[dict]:
    candidates: list[dict] = []
    preferred_resources = [
        resource
        for resource in resources
        if any(
            hint in resource.get("path", "").replace("\\", "/")
            for hint in preferred
        )
    ]
    selected_resources = preferred_resources if len(preferred_resources) >= 2 else resources
    for resource in selected_resources:
        if resource.get("path", "").endswith(("README.md", "教材合订本.md")):
            continue
        path = (ROOT / resource["path"]).resolve()
        if not path.is_relative_to(ROOT.resolve()) or not path.is_file():
            continue
        markdown = path.read_text(encoding="utf-8")
        for section in _sections(markdown):
            candidates.append(
                {
                    **section,
                    "resource": resource,
                }
            )
    return candidates


def _resource_reason(resource: dict, task_skills: set[str]) -> str:
    names = "、".join(
        SKILL_NAMES.get(skill_id, skill_id) for skill_id in sorted(task_skills)
    )
    if resource.get("kind") == "实例":
        return f"直接给出可照着改的实例，用于补强{names}。"
    if resource.get("kind") == "项目":
        return f"对应可运行项目，可作为{names}的证据。"
    return f"解释本周会用到的基础概念与判断规则，服务于{names}。"


def build_task_briefing(
    *,
    task: dict,
    profile: dict,
    skills: list[dict],
    resources: list[dict],
    intel_items: list[dict],
    feedback_scores: dict[str, int] | None = None,
) -> dict:
    task_bigrams, strong_terms, task_skills = _task_terms(task)
    preferred = PREFERRED_RESOURCES_BY_WEEK.get(task["week"], ())
    feedback_scores = feedback_scores or {}
    ranked = sorted(
        (
            {
                **section,
                "score": _section_score(
                    section,
                    section["resource"],
                    task_bigrams,
                    strong_terms,
                    task_skills,
                    preferred,
                    feedback_scores,
                ),
            }
            for section in _candidate_sections(resources, preferred)
        ),
        key=lambda item: -item["score"],
    )
    cards: list[dict] = []
    per_resource: dict[str, int] = {}
    seen_titles: set[str] = set()
    for section in ranked:
        resource_id = section["resource"]["id"]
        normalized_title = re.sub(r"\s+", "", section["title"])
        if normalized_title in seen_titles or per_resource.get(resource_id, 0) >= 3:
            continue
        if section["score"] <= 1:
            continue
        excerpt = _clean_markdown(section["body"])[:1200].strip()
        if len(excerpt) < 80:
            continue
        cards.append(
            {
                "title": section["title"],
                "takeaways": _takeaways(section["body"]),
                "excerpt": excerpt,
                "source_id": resource_id,
                "source_title": section["resource"]["title"],
                "source_kind": section["resource"]["kind"],
                "source_path": section["resource"]["path"],
            }
        )
        seen_titles.add(normalized_title)
        per_resource[resource_id] = per_resource.get(resource_id, 0) + 1
        if len(cards) >= 5:
            break

    example = next(
        (
            card
            for card in cards
            if card["source_kind"] in {"实例", "项目"}
            or any(term in card["title"] for term in ("模板", "示例", "步骤"))
        ),
        cards[0] if cards else None,
    )

    scored_resources: list[tuple[float, dict]] = []
    for resource in resources:
        if resource.get("path", "").endswith(("README.md", "教材合订本.md")):
            continue
        score = sum(
            section["score"]
            for section in ranked
            if section["resource"]["id"] == resource["id"] and section["score"] > 1
        )
        if score:
            scored_resources.append((score, resource))
    recommended = []
    seen_resources: set[str] = set()
    for _, resource in sorted(scored_resources, key=lambda item: -item[0]):
        if resource["id"] in seen_resources:
            continue
        recommended.append(
            {
                **resource,
                "reason": _resource_reason(resource, task_skills),
            }
        )
        seen_resources.add(resource["id"])
        if len(recommended) >= 6:
            break

    task_skill_scores = [
        item
        for item in skills
        if item.get("skill_id") in task_skills
    ]
    weakest = min(
        task_skill_scores,
        key=lambda item: item.get("score", 0),
        default=None,
    )
    lowest_note = (
        f"你在本周相关能力中较低的是“{SKILL_NAMES.get(weakest['skill_id'], weakest['skill_id'])}”"
        f"（{float(weakest['score']):.1f}/5），信息包会优先解释这部分。"
        if weakest
        else "信息包会优先解释本周任务直接需要的能力。"
    )
    relevant_intel = sorted(
        (
            item
            for item in intel_items
            if task_skills & set(item.get("skill_ids", []))
        ),
        key=lambda item: (
            -len(task_skills & set(item.get("skill_ids", []))),
            str(item.get("published_at", "")),
        ),
    )[:5]
    evidence = task.get("evidence", "本周证据")
    practice = task.get("practice", "完成本周实操")
    summary = (
        f"这周不是从零搜索“{task['title']}”。系统已经从教材、实例和项目库中筛出相关段落，"
        f"并围绕“{practice}”整理成可执行信息。你最终要交付的是：{evidence}。"
    )
    first_action = (
        f"先读下面 3 个关键结论，再用同一业务场景完成“{practice}”。"
    )
    must_read = []
    for card in cards:
        for takeaway in card["takeaways"]:
            must_read.append(f"{card['title']}：{takeaway}")
            break
        if len(must_read) >= 3:
            break
    return {
        "week": task["week"],
        "title": task["title"],
        "one_sentence": summary,
        "personal_context": (
            f"目标：{profile.get('target_city', '成都')} · "
            f"{profile.get('target_role', 'AI 产品经理')}。{lowest_note}"
        ),
        "system_did": [
            f"从 {len(resources)} 项课程与项目资料中筛出 {len(cards)} 个高相关内容块",
            f"把本周任务映射到 {len(task_skills)} 项能力："
            + "、".join(SKILL_NAMES.get(item, item) for item in sorted(task_skills)),
            f"接入 {len(relevant_intel)} 条相关行业情报"
            if relevant_intel
            else "行业情报正在后台首次同步，内部资料已可立即使用",
            "按任务门槛预先生成阅读顺序、实例方向和证据检查规则",
        ],
        "must_read": must_read,
        "knowledge_cards": cards,
        "worked_example": example,
        "quality_rules": task.get("gate", []),
        "recommended_resources": recommended,
        "intel_items": relevant_intel,
        "first_action": first_action,
        "source_count": len(recommended),
    }
