from __future__ import annotations

import base64
import json
import os
import sqlite3
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from ai_service import AIService
from intel import parse_feed
from llm import ChatCompletionsGateway, ModelConfig
from main import build_app


class ProductTests(unittest.TestCase):
    def setUp(self) -> None:
        self.previous_intel_env = os.environ.get("INTEL_DISABLE_REFRESH")
        self.previous_artifact_env = os.environ.get("APP_ARTIFACT_ROOT")
        os.environ["INTEL_DISABLE_REFRESH"] = "1"
        self.tempdir = tempfile.TemporaryDirectory()
        self.db = Path(self.tempdir.name) / "test.db"
        self.artifacts = Path(self.tempdir.name) / "artifacts"
        os.environ["APP_ARTIFACT_ROOT"] = str(self.artifacts)
        self.ai_service = AIService(
            ModelConfig("disabled", "", "", "", enabled=False)
        )
        self.app = build_app(self.db, ai_service=self.ai_service)
        self.client = TestClient(self.app)
        response = self.client.post(
            "/api/auth/register",
            json={
                "email": "learner@example.com",
                "password": "secure-password",
                "display_name": "学习者",
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.csrf = response.json()["csrf"]

    def tearDown(self) -> None:
        self.tempdir.cleanup()
        if self.previous_intel_env is None:
            os.environ.pop("INTEL_DISABLE_REFRESH", None)
        else:
            os.environ["INTEL_DISABLE_REFRESH"] = self.previous_intel_env
        if self.previous_artifact_env is None:
            os.environ.pop("APP_ARTIFACT_ROOT", None)
        else:
            os.environ["APP_ARTIFACT_ROOT"] = self.previous_artifact_env

    def mutations(self, path: str, method: str = "POST", **kwargs):
        headers = kwargs.pop("headers", {})
        headers["X-CSRF-Token"] = self.csrf
        return self.client.request(method, path, headers=headers, **kwargs)

    def upload_artifact(self, week: int = 1, suffix: str = ".md") -> str:
        content = (
            "# 本周证据\n\n"
            "## 实际输入\n公开岗位样本。\n\n"
            "## 实际产物\n分析文档与测试记录。\n\n"
            "## 失败边界\n样本不足时明确说明限制。\n"
        ).encode("utf-8")
        response = self.mutations(
            f"/api/tasks/{week}/artifacts",
            json={
                "title": "本周交付证据",
                "filename": f"evidence{suffix}",
                "content_base64": base64.b64encode(content).decode("ascii"),
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["id"]

    def test_health_and_home(self) -> None:
        response = self.client.get("/api/health")
        self.assertEqual(response.json()["status"], "ok")
        self.assertEqual(response.headers["x-content-type-options"], "nosniff")
        self.assertEqual(response.headers["cache-control"], "no-store")
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("AI 产品成长舱", response.text)

    def test_me_requires_session(self) -> None:
        client = TestClient(self.app)
        self.assertEqual(client.get("/api/me").status_code, 401)

    def test_onboarding_creates_skill_scores(self) -> None:
        baseline = {
            "business": 2,
            "discovery": 1,
            "product": 2,
            "data": 1,
            "ai": 1,
            "engineering": 0,
            "safety": 1,
            "career": 2,
        }
        response = self.mutations(
            "/api/profile/onboarding",
            method="PUT",
            json={
                "target_role": "企业 AI 应用产品经理",
                "target_city": "成都",
                "target_salary": "18-25K",
                "weekly_hours": 11,
                "industry_background": "能源",
                "pace": "standard",
                "baseline": baseline,
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        me = self.client.get("/api/me").json()
        self.assertEqual(me["profile"]["onboarding_complete"], 1)
        self.assertEqual(len(me["skills"]), 8)

    def test_scenario_diagnostic_sets_calibrated_baseline(self) -> None:
        diagnostic = self.client.get("/api/diagnostic")
        self.assertEqual(diagnostic.status_code, 200, diagnostic.text)
        body = diagnostic.json()
        self.assertEqual(len(body["questions"]), 10)
        answers = {question["id"]: 0 for question in body["questions"]}
        response = self.mutations(
            "/api/profile/onboarding",
            method="PUT",
            json={
                "target_role": "企业 AI 应用产品经理",
                "target_city": "成都",
                "target_salary": "18-25K",
                "weekly_hours": 11,
                "industry_background": "能源",
                "pace": "standard",
                "baseline": {},
                "diagnostic_answers": answers,
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["profile"]["baseline_source"], "diagnostic")
        me = self.client.get("/api/me").json()
        self.assertEqual({item["source"] for item in me["skills"]}, {"diagnostic"})
        stored = json.loads(me["profile"]["diagnostic_json"])
        self.assertEqual(stored["version"], body["version"])
        self.assertEqual(stored["answers"], answers)
        self.assertEqual(set(stored["computed_baseline"].values()), {0.0})

    def test_task_requires_all_gates_and_unlocks_next(self) -> None:
        curriculum = self.client.get("/api/curriculum").json()
        task = curriculum["weeks"][0]
        wrong = self.mutations(
            f"/api/tasks/{task['week']}/review",
            json={
                "evidence": "这是一个足够长的证据说明，用来证明实际产出了可验证文档。" * 3,
                "reflection": "我发现了问题，并记录了下一版要如何验证和修改的具体方式。",
                "gate_checks": task["gate"][:-1],
            },
        )
        self.assertEqual(wrong.status_code, 422)
        artifact_id = self.upload_artifact(task["week"])
        review = self.mutations(
            f"/api/tasks/{task['week']}/review",
            json={
                "evidence": (
                    "这是一个足够长的证据说明，用来证明实际产出了可验证文档、测试结果和 https 链接。"
                    "产物保存在 evidence.md，可回查链接为 https://example.com/evidence.md。"
                    "我完成了岗位分析，并把结果写入文档，同时检查了失败场景和下一步修改。"
                ),
                "reflection": "我发现了问题，并记录了下一版要如何验证和修改的具体方式。",
                "gate_checks": task["gate"],
                "artifact_ids": [artifact_id],
            },
        )
        self.assertEqual(review.status_code, 200, review.text)
        self.assertEqual(review.json()["runtime"]["mode"], "fallback")
        review_id = review.json()["review_id"]
        response = self.mutations(
            f"/api/tasks/{task['week']}/submit",
            json={"review_id": review_id},
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["next_week"], 2)
        curriculum = self.client.get("/api/curriculum").json()
        self.assertEqual(curriculum["current_week"], 2)

    def test_task_guide_contains_steps_template_and_example(self) -> None:
        response = self.mutations(
            "/api/tasks/1/guide",
            json={"refresh": True},
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertGreaterEqual(len(body["guide"]["steps"]), 3)
        self.assertIn("## 实际输入", body["guide"]["evidence_template"])
        self.assertTrue(body["guide"]["example_excerpt"])
        self.assertTrue(body["guide"]["quick_check_question"])
        self.assertEqual(body["runtime"]["mode"], "fallback")

    def test_keyword_only_evidence_cannot_pass_rule_review(self) -> None:
        task = self.client.get("/api/curriculum").json()["weeks"][0]
        artifact_id = self.upload_artifact()
        response = self.mutations(
            "/api/tasks/1/review",
            json={
                "evidence": (
                    "文档 代码 测试 指标 数据 结果 http 文档 代码 测试 "
                    "我完成了非常完整的任务并取得了优秀结果。" * 4
                ),
                "reflection": "这次完成得很好，下次继续保持，没有任何问题需要修改。",
                "gate_checks": task["gate"],
                "artifact_ids": [artifact_id],
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["runtime"]["mode"], "fallback")
        self.assertEqual(response.json()["review"]["verdict"], "rework")
        self.assertEqual(
            response.json()["review"]["evidence_quality"],
            "insufficient_structure",
        )

    def test_task_briefing_provides_structured_information(self) -> None:
        connection = sqlite3.connect(self.db)
        try:
            connection.execute(
                """
                INSERT INTO intel_items(
                    id, source_id, source_name, source_tier, title, url, summary,
                    published_at, fetched_at, skill_ids_json,
                    matched_keywords_json, why_relevant
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    "intel-test",
                    "test-source",
                    "官方测试来源",
                    "A",
                    "Agent evaluation release",
                    "https://example.com/agent-release",
                    "New evaluation tools for production AI agents.",
                    "2026-11-30T00:00:00+00:00",
                    "2026-11-30T00:00:00+00:00",
                    '["career", "ai"]',
                    '["agent", "evaluation"]',
                    "与 AI 方案、求职与表达直接相关。",
                ),
            )
            connection.commit()
        finally:
            connection.close()

        response = self.client.get("/api/tasks/1/briefing")
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertGreaterEqual(len(body["knowledge_cards"]), 3)
        self.assertGreaterEqual(len(body["recommended_resources"]), 3)
        self.assertEqual(len(body["must_read"]), 3)
        self.assertTrue(body["knowledge_cards"][0]["takeaways"])
        self.assertTrue(body["knowledge_cards"][0]["excerpt"])
        self.assertTrue(body["system_did"])
        self.assertEqual(body["intel_items"][0]["title"], "Agent evaluation release")
        self.assertTrue(body["first_action"])

        intel = self.client.get("/api/intel")
        self.assertEqual(intel.status_code, 200, intel.text)
        self.assertEqual(len(intel.json()["sources"]), 6)
        self.assertEqual(intel.json()["items"][0]["source_name"], "官方测试来源")
        self.assertEqual(intel.json()["items"][0]["current_relevance"], 1)
        self.assertEqual(intel.json()["current_task"]["week"], 1)
        feedback = self.mutations(
            "/api/tasks/1/briefing/feedback",
            json={
                "source_id": body["knowledge_cards"][0]["source_id"],
                "useful": False,
                "reason": "当前任务不需要这一节",
            },
        )
        self.assertEqual(feedback.status_code, 200, feedback.text)
        invalid_feedback = self.mutations(
            "/api/tasks/1/briefing/feedback",
            json={"source_id": "missing/source", "useful": True},
        )
        self.assertEqual(invalid_feedback.status_code, 422)

    def test_task_draft_can_be_resumed(self) -> None:
        draft = {
            "evidence": "我已经完成了一部分公开岗位分析，稍后继续补齐证据位置。",
            "reflection": "目前卡在无法判断哪些技能是真正必须的。",
            "step_progress": [0, 1],
            "time_spent_seconds": 420,
        }
        response = self.mutations("/api/tasks/1/draft", method="PUT", json=draft)
        self.assertEqual(response.status_code, 200, response.text)
        curriculum = self.client.get("/api/curriculum").json()
        saved = curriculum["weeks"][0]["progress"]
        self.assertEqual(saved["draft_evidence"], draft["evidence"])
        self.assertEqual(saved["time_spent_seconds"], 420)

    def test_task_tutor_gives_scaffolded_guidance(self) -> None:
        response = self.mutations(
            "/api/tasks/1/tutor",
            json={"question": "我不会做，第一步是什么？"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["runtime"]["mode"], "fallback")
        self.assertIn("输入", body["reply"]["answer"])
        self.assertTrue(body["reply"]["next_action"])
        history = self.client.get("/api/tasks/1/tutor").json()
        self.assertEqual([item["role"] for item in history], ["user", "assistant"])

    def test_global_mentor_help_is_available_from_page_context(self) -> None:
        response = self.mutations(
            "/api/mentor/ask",
            json={"question": "模型设置怎么用？", "page": "model-settings"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["runtime"]["mode"], "fallback")
        self.assertIn("模型设置", body["reply"]["answer"])
        self.assertGreaterEqual(len(body["reply"]["steps"]), 1)
        history = self.client.get("/api/mentor/history").json()
        self.assertEqual([item["role"] for item in history], ["user", "assistant"])

    def test_mutations_require_csrf(self) -> None:
        response = self.client.post(
            "/api/projects",
            json={"template_id": "job-match", "name": "我的岗位助手"},
        )
        self.assertEqual(response.status_code, 403)

    def test_project_workflow(self) -> None:
        template = self.client.get("/api/project-templates").json()[0]
        create = self.mutations(
            "/api/projects",
            json={"template_id": "job-match", "name": "我的岗位助手"},
        )
        self.assertEqual(create.status_code, 200, create.text)
        project_id = create.json()["id"]
        update = self.mutations(
            f"/api/projects/{project_id}",
            method="PUT",
            json={
                "problem": "公开 JD 难以转化为有证据的能力差距，用户无法判断该补什么。",
                "prd_url": "https://example.com/prd",
                "code_url": "https://example.com/code",
                "demo_url": "https://example.com/demo",
                "eval_summary": "完成 10 份 JD 分析，并记录规则与失败边界。",
                "retro": "最初忽略证据，后来补充了可追溯说明和测试。",
                "gate_checks": template["gate"],
                "status": "review",
            },
        )
        self.assertEqual(update.status_code, 200, update.text)
        review = self.mutations(f"/api/projects/{project_id}/review", json={})
        self.assertEqual(review.status_code, 200, review.text)
        self.assertEqual(review.json()["runtime"]["mode"], "fallback")
        self.assertEqual(len(self.client.get("/api/projects").json()), 1)

    def test_project_cannot_self_approve_without_ai_review(self) -> None:
        create = self.mutations(
            "/api/projects",
            json={"template_id": "job-match", "name": "不能自批的项目"},
        )
        project_id = create.json()["id"]
        template = self.client.get("/api/project-templates").json()[0]
        response = self.mutations(
            f"/api/projects/{project_id}",
            method="PUT",
            json={
                "problem": "这是一个足够清晰的项目问题与用户损失说明。",
                "prd_url": "https://example.com/prd",
                "code_url": "https://example.com/code",
                "demo_url": "https://example.com/demo",
                "eval_summary": "完成离线测试并记录局限。",
                "retro": "复盘失败并补充了回归测试。",
                "gate_checks": template["gate"],
                "status": "ready",
            },
        )
        self.assertEqual(response.status_code, 422)
        self.assertIn("AI 评审", response.json()["detail"])

    def test_project_review_expires_after_content_change_and_project_can_be_deleted(self) -> None:
        template = self.client.get("/api/project-templates").json()[0]
        project_id = self.mutations(
            "/api/projects",
            json={"template_id": "job-match", "name": "待删除项目"},
        ).json()["id"]
        self.mutations(
            f"/api/projects/{project_id}",
            method="PUT",
            json={
                "problem": "这是一个足够清楚的项目问题，说明用户和损失。",
                "prd_url": "https://example.com/prd",
                "code_url": "https://example.com/code",
                "demo_url": "https://example.com/demo",
                "eval_summary": "完成 10 条测试并记录失败边界和局限。",
                "retro": "复盘失败原因并补充回归测试及下一轮验证。",
                "gate_checks": template["gate"],
                "status": "review",
            },
        )
        self.mutations(f"/api/projects/{project_id}/review", json={})
        changed = self.mutations(
            f"/api/projects/{project_id}",
            method="PUT",
            json={"problem": "项目问题已经发生重大变化，需要重新判断用户和证据。"},
        )
        self.assertEqual(changed.status_code, 200)
        project = self.client.get("/api/projects").json()[0]
        self.assertEqual(project["status"], "review")
        self.assertIsNone(project["reviewed_hash"])
        delete = self.mutations(f"/api/projects/{project_id}", method="DELETE")
        self.assertEqual(delete.status_code, 200, delete.text)
        self.assertEqual(self.client.get("/api/projects").json(), [])

    def test_job_can_be_viewed_and_deleted(self) -> None:
        created = self.mutations(
            "/api/jobs",
            json={
                "title": "待删除岗位",
                "company": "示例企业",
                "source_url": "",
                "jd_text": "负责需求分析、PRD、RAG、SQL 指标、权限和评测。" * 3,
            },
        )
        job_id = created.json()["id"]
        detail = self.client.get(f"/api/jobs/{job_id}")
        self.assertEqual(detail.status_code, 200)
        self.assertIn("需求分析", detail.json()["jd_text"])
        deleted = self.mutations(f"/api/jobs/{job_id}", method="DELETE")
        self.assertEqual(deleted.status_code, 200, deleted.text)
        self.assertEqual(self.client.get("/api/jobs").json(), [])

    def test_job_can_be_edited_and_reanalyzed(self) -> None:
        created = self.mutations(
            "/api/jobs",
            json={
                "title": "AI 产品经理",
                "company": "旧公司",
                "source_url": "",
                "jd_text": "负责需求分析、PRD、SQL 指标和公开数据整理。" * 3,
            },
        )
        self.assertEqual(created.status_code, 200, created.text)
        job_id = created.json()["id"]
        updated = self.mutations(
            f"/api/jobs/{job_id}",
            method="PUT",
            json={
                "title": "Agent 产品经理",
                "company": "成都示例公司",
                "source_url": "",
                "jd_text": "负责 Agent 产品设计、RAG 评测、权限审计和 Python API 联调。" * 3,
            },
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertTrue(updated.json()["updated"])
        job = self.client.get(f"/api/jobs/{job_id}").json()
        self.assertEqual(job["title"], "Agent 产品经理")
        self.assertEqual(job["company"], "成都示例公司")
        self.assertIn("权限审计", job["jd_text"])
        self.assertIn("_runtime", job["analysis"])
        self.assertIn(
            "ai",
            {item["skill_id"] for item in job["analysis"]["skills"]},
        )
        history = self.client.get(
            "/api/ai/history", params={"kind": "job_analysis"}
        ).json()
        self.assertGreaterEqual(len(history), 2)

    def test_application_pipeline_crud(self) -> None:
        job_id = self.mutations(
            "/api/jobs",
            json={
                "title": "投递看板岗位",
                "company": "成都示例企业",
                "source_url": "",
                "jd_text": "负责需求分析、PRD、RAG、SQL 和评测。" * 3,
            },
        ).json()["id"]
        created = self.mutations(
            "/api/applications",
            json={
                "job_id": job_id,
                "company": "",
                "title": "投递看板岗位",
                "status": "saved",
                "resume_version": "v1",
            },
        )
        self.assertEqual(created.status_code, 200, created.text)
        application_id = created.json()["id"]
        duplicate = self.mutations(
            "/api/applications",
            json={
                "job_id": job_id,
                "title": "投递看板岗位",
                "status": "saved",
            },
        )
        self.assertEqual(duplicate.status_code, 409)
        updated = self.mutations(
            f"/api/applications/{application_id}",
            method="PUT",
            json={
                "status": "interview",
                "next_action": "准备案例题",
                "notes": "一面主要追问 RAG 评测。",
            },
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        application = self.client.get("/api/applications").json()[0]
        self.assertEqual(application["status"], "interview")
        self.assertTrue(application["applied_at"])
        deleted = self.mutations(
            f"/api/applications/{application_id}",
            method="DELETE",
        )
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(self.client.get("/api/applications").json(), [])

    def test_task_artifacts_and_conversations_can_be_cleared(self) -> None:
        draft = {
            "evidence": "这是一段还需要继续完成的证据草稿。",
            "reflection": "还没有完成验证，需要继续补充测试结果。",
            "step_progress": [0, 1],
            "time_spent_seconds": 300,
        }
        self.assertEqual(
            self.mutations("/api/tasks/1/draft", method="PUT", json=draft).status_code,
            200,
        )
        self.assertEqual(
            self.mutations(
                "/api/tasks/1/tutor",
                json={"question": "我不知道下一步应该做什么"},
            ).status_code,
            200,
        )
        self.upload_artifact()
        self.assertEqual(
            self.mutations(
                "/api/mentor/ask",
                json={"question": "这个页面怎么使用？", "page": "dashboard"},
            ).status_code,
            200,
        )

        cleared = self.mutations("/api/tasks/1/draft", method="DELETE")
        self.assertEqual(cleared.status_code, 200, cleared.text)
        progress = self.client.get("/api/curriculum").json()["weeks"][0]["progress"]
        self.assertEqual(progress["status"], "available")
        self.assertEqual(progress["draft_evidence"], "")
        self.assertEqual(progress["draft_reflection"], "")
        self.assertEqual(progress["step_progress_json"], "[]")
        self.assertEqual(progress["time_spent_seconds"], 0)
        self.assertEqual(self.client.get("/api/tasks/1/artifacts").json(), [])
        self.assertEqual(list(self.artifacts.glob("**/*.md")), [])

        self.assertEqual(
            self.mutations("/api/tasks/1/tutor", method="DELETE").status_code,
            200,
        )
        self.assertEqual(self.client.get("/api/tasks/1/tutor").json(), [])
        self.assertEqual(
            self.mutations("/api/mentor/history", method="DELETE").status_code,
            200,
        )
        self.assertEqual(self.client.get("/api/mentor/history").json(), [])

    def test_user_resources_are_isolated_between_accounts(self) -> None:
        job_id = self.mutations(
            "/api/jobs",
            json={
                "title": "账号一岗位",
                "company": "账号一公司",
                "source_url": "",
                "jd_text": "负责需求分析、PRD、RAG 和 SQL 指标，并完成安全评测。" * 3,
            },
        ).json()["id"]
        project_id = self.mutations(
            "/api/projects",
            json={"template_id": "job-match", "name": "账号一项目"},
        ).json()["id"]
        application_id = self.mutations(
            "/api/applications",
            json={
                "title": "账号一投递",
                "company": "账号一公司",
                "status": "applied",
                "resume_version": "v1",
            },
        ).json()["id"]
        artifact_id = self.upload_artifact()
        self.mutations(
            "/api/tasks/1/draft",
            method="PUT",
            json={
                "evidence": "账号一的私有草稿内容。",
                "reflection": "账号一的私有复盘内容。",
                "step_progress": [0],
                "time_spent_seconds": 60,
            },
        )

        second = TestClient(self.app)
        registered = second.post(
            "/api/auth/register",
            json={
                "email": "second@example.com",
                "password": "second-secure-password",
                "display_name": "第二学习者",
            },
        )
        self.assertEqual(registered.status_code, 200, registered.text)
        second_csrf = registered.json()["csrf"]

        def second_mutation(path: str, method: str = "POST", **kwargs):
            headers = kwargs.pop("headers", {})
            headers["X-CSRF-Token"] = second_csrf
            return second.request(method, path, headers=headers, **kwargs)

        self.assertEqual(second.get(f"/api/jobs/{job_id}").status_code, 404)
        self.assertEqual(
            second_mutation(
                f"/api/jobs/{job_id}",
                method="PUT",
                json={
                    "title": "越权修改",
                    "company": "越权公司",
                    "source_url": "",
                    "jd_text": "试图修改另一个账号岗位内容的越权请求。" * 3,
                },
            ).status_code,
            404,
        )
        self.assertEqual(
            second_mutation(f"/api/jobs/{job_id}", method="DELETE").status_code,
            404,
        )
        self.assertEqual(
            second_mutation(f"/api/projects/{project_id}", method="DELETE").status_code,
            404,
        )
        self.assertEqual(
            second_mutation(
                f"/api/applications/{application_id}",
                method="DELETE",
            ).status_code,
            404,
        )
        self.assertEqual(second.get("/api/projects").json(), [])
        self.assertEqual(second.get("/api/jobs").json(), [])
        self.assertEqual(second.get("/api/applications").json(), [])
        self.assertEqual(second.get("/api/tasks/1/artifacts").json(), [])
        second_gate = second.get("/api/curriculum").json()["weeks"][0]["gate"]
        stolen_artifact_review = second_mutation(
            "/api/tasks/1/review",
            json={
                "evidence": "试图借用另一个账号的证据附件完成当前任务。" * 4,
                "reflection": "这是越权测试，应该被服务端拒绝，并且不修改任何数据。",
                "gate_checks": second_gate,
                "artifact_ids": [artifact_id],
            },
        )
        self.assertEqual(stolen_artifact_review.status_code, 422)
        second_progress = second.get("/api/curriculum").json()["weeks"][0]["progress"]
        self.assertEqual(second_progress["draft_evidence"], "")
        self.assertEqual(len(self.client.get("/api/jobs").json()), 1)
        self.assertEqual(len(self.client.get("/api/projects").json()), 1)

    def test_profile_and_password_can_be_updated(self) -> None:
        profile = self.mutations(
            "/api/profile",
            method="PUT",
            json={
                "display_name": "新的学习名称",
                "target_role": "Agent 产品经理",
                "target_city": "成都",
                "target_salary": "20-30K",
                "weekly_hours": 12,
                "industry_background": "能源",
                "pace": "standard",
            },
        )
        self.assertEqual(profile.status_code, 200, profile.text)
        self.assertEqual(
            self.client.get("/api/me").json()["user"]["display_name"],
            "新的学习名称",
        )
        changed = self.mutations(
            "/api/auth/change-password",
            json={
                "current_password": "secure-password",
                "new_password": "new-secure-password",
            },
        )
        self.assertEqual(changed.status_code, 200, changed.text)
        other = TestClient(self.app)
        self.assertEqual(
            other.post(
                "/api/auth/login",
                json={"email": "learner@example.com", "password": "secure-password"},
            ).status_code,
            401,
        )
        self.assertEqual(
            other.post(
                "/api/auth/login",
                json={"email": "learner@example.com", "password": "new-secure-password"},
            ).status_code,
            200,
        )

    def test_account_data_can_be_exported_and_account_deleted(self) -> None:
        self.mutations(
            "/api/projects",
            json={"template_id": "job-match", "name": "导出前的项目"},
        )
        self.mutations(
            "/api/applications",
            json={
                "title": "导出前投递",
                "company": "示例公司",
                "status": "applied",
                "resume_version": "v1",
            },
        )
        exported = self.client.get("/api/account/export")
        self.assertEqual(exported.status_code, 200, exported.text)
        self.assertIn("attachment", exported.headers["content-disposition"])
        body = exported.json()
        self.assertEqual(body["user"]["email"], "learner@example.com")
        self.assertEqual(body["projects"][0]["name"], "导出前的项目")
        self.assertEqual(body["applications"][0]["title"], "导出前投递")
        self.assertFalse(body["model_configuration"]["secret_exported"])
        self.assertNotIn("password_hash", exported.text)
        self.assertNotIn("api_key_encrypted", exported.text)

        wrong_phrase = self.mutations(
            "/api/account",
            method="DELETE",
            json={
                "current_password": "secure-password",
                "confirmation": "随便删除",
            },
        )
        self.assertEqual(wrong_phrase.status_code, 422)
        wrong_password = self.mutations(
            "/api/account",
            method="DELETE",
            json={
                "current_password": "wrong-password",
                "confirmation": "删除我的账号",
            },
        )
        self.assertEqual(wrong_password.status_code, 403)
        user_id = self.client.get("/api/me").json()["user"]["id"]
        deleted = self.mutations(
            "/api/account",
            method="DELETE",
            json={
                "current_password": "secure-password",
                "confirmation": "删除我的账号",
            },
        )
        self.assertEqual(deleted.status_code, 200, deleted.text)
        self.assertEqual(self.client.get("/api/me").status_code, 401)
        self.assertEqual(
            self.client.post(
                "/api/auth/login",
                json={"email": "learner@example.com", "password": "secure-password"},
            ).status_code,
            401,
        )
        connection = sqlite3.connect(self.db)
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM projects WHERE user_id=?", (user_id,)
                ).fetchone()[0],
                0,
            )
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM users WHERE id=?", (user_id,)
                ).fetchone()[0],
                0,
            )
        finally:
            connection.close()

    def test_private_url_import_is_blocked(self) -> None:
        response = self.mutations(
            "/api/jobs",
            json={
                "title": "测试岗位",
                "company": "测试公司",
                "source_url": "http://127.0.0.1/private",
                "jd_text": "",
            },
        )
        self.assertEqual(response.status_code, 422)
        self.assertIn("内网", response.json()["detail"])

    def test_manual_job_analysis(self) -> None:
        response = self.mutations(
            "/api/jobs",
            json={
                "title": "企业 AI 产品经理",
                "company": "示例公司",
                "source_url": "",
                "jd_text": "负责需求分析、PRD、RAG、Agent 和 SQL 指标，重视权限与评测。" * 3,
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        skills = {item["skill_id"] for item in response.json()["analysis"]["skills"]}
        self.assertTrue({"discovery", "product", "ai", "data"}.issubset(skills))

    def test_content_resources_are_available_in_product(self) -> None:
        content = self.client.get("/api/content").json()
        self.assertGreater(len(content["resources"]), 10)
        self.assertEqual(content["curriculum_version"], "2.1")
        self.assertEqual(content["content_review_date"], "2026-12-06")
        self.assertEqual(content["credential_policy"]["status"], "non_accredited")
        self.assertFalse(content["credential_policy"]["credential_issued"])
        self.assertFalse(content["credential_policy"]["external_endorsement"])
        framework = content["credential_framework"]
        self.assertEqual(
            [item["id"] for item in framework["levels"]],
            [
                "self_study",
                "portfolio_evidence",
                "independent_assessment",
                "accredited_certification",
            ],
        )
        self.assertEqual(framework["levels"][-1]["status"], "not_available")
        self.assertGreaterEqual(len(framework["benchmarks"]), 6)
        self.assertEqual(
            content["assessment_rubric"]["status"],
            "portfolio_evidence_only",
        )
        offline = Path(__file__).resolve().parent / "content" / "library" / "教材在线版.html"
        self.assertTrue(offline.is_file())
        offline_text = offline.read_text(encoding="utf-8")
        self.assertIn("非认证", offline_text)
        self.assertIn("三层评测证据", offline_text)
        self.assertGreater(offline.stat().st_size, 100_000)
        first = content["resources"][0]
        response = self.client.get(
            "/api/resource", params={"resource_id": first["id"]}
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("<h1", response.json()["html"])

    def test_public_portfolio_requires_explicit_share(self) -> None:
        template = self.client.get("/api/project-templates").json()[0]
        create = self.mutations(
            "/api/projects",
            json={"template_id": "job-match", "name": "公开项目"},
        )
        project_id = create.json()["id"]
        self.mutations(
            f"/api/projects/{project_id}",
            method="PUT",
            json={
                "problem": "公开问题需要清晰说明用户、流程、损失和现有替代方案。",
                "prd_url": "https://example.com/prd",
                "code_url": "https://example.com/code",
                "demo_url": "https://example.com/demo",
                "eval_summary": "完成 10 条离线测试，记录通过率、失败边界和当前样本局限。",
                "retro": "复盘了第一版的失败原因，补充了回归测试和下一轮验证计划。",
                "gate_checks": template["gate"],
                "status": "review",
            },
        )
        self.mutations(f"/api/projects/{project_id}/review", json={})
        share = self.mutations("/api/portfolio/share", json={})
        self.assertEqual(share.status_code, 200, share.text)
        public_client = TestClient(self.app)
        public = public_client.get(f"/api/public/portfolio/{share.json()['token']}")
        self.assertEqual(public.status_code, 200)
        self.assertEqual(public.json()["projects"], [])
        visible = self.mutations(
            "/api/portfolio/visibility",
            method="PUT",
            json={"kind": "project", "item_id": project_id, "visible": True},
        )
        self.assertEqual(visible.status_code, 200, visible.text)
        public = public_client.get(f"/api/public/portfolio/{share.json()['token']}")
        self.assertEqual(public.json()["projects"][0]["name"], "公开项目")
        self.mutations(
            f"/api/projects/{project_id}",
            method="PUT",
            json={"problem": "项目内容发生更新，必须重新评审并重新确认是否公开。"},
        )
        hidden = public_client.get(f"/api/public/portfolio/{share.json()['token']}")
        self.assertEqual(hidden.json()["projects"], [])
        same = self.mutations("/api/portfolio/share", json={"rotate": False}).json()
        self.assertEqual(same["token"], share.json()["token"])
        rotated = self.mutations("/api/portfolio/share", json={"rotate": True}).json()
        self.assertNotEqual(rotated["token"], share.json()["token"])
        self.assertEqual(
            public_client.get(f"/api/public/portfolio/{share.json()['token']}").status_code,
            404,
        )
        revoked = self.mutations("/api/portfolio/share", method="DELETE")
        self.assertEqual(revoked.status_code, 200)
        self.assertEqual(
            public_client.get(f"/api/public/portfolio/{rotated['token']}").status_code,
            404,
        )

    def test_invalid_login_does_not_reveal_account(self) -> None:
        client = TestClient(self.app)
        response = client.post(
            "/api/auth/login",
            json={"email": "missing@example.com", "password": "wrong"},
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["detail"], "邮箱或密码错误")

    def test_ai_status_and_history_endpoints(self) -> None:
        status = self.client.get("/api/ai/status")
        self.assertEqual(status.status_code, 200)
        self.assertFalse(status.json()["enabled"])
        task = self.client.get("/api/curriculum").json()["weeks"][0]
        artifact_id = self.upload_artifact(task["week"])
        review = self.mutations(
            f"/api/tasks/{task['week']}/review",
            json={
                "evidence": (
                    "完成公开岗位分析、流程梳理和文档记录，包含 https 链接、测试结果、"
                    "失败样例和指标说明。具体产物见 evidence.md 和 "
                    "https://example.com/evidence.md，并说明与目标岗位的关系和下一步验证方式。"
                ),
                "reflection": "最初只记录结论，后来补充了失败原因、验证方法和下一轮修正动作。",
                "gate_checks": task["gate"],
                "artifact_ids": [artifact_id],
            },
        )
        self.assertEqual(review.status_code, 200, review.text)
        history = self.client.get("/api/ai/history", params={"kind": "task_review"})
        self.assertEqual(history.status_code, 200)
        self.assertEqual(history.json()[0]["mode"], "fallback")

    def test_user_can_configure_own_model_without_key_echo(self) -> None:
        secret = "sk-user-private-1234"
        response = self.mutations(
            "/api/model-settings",
            method="PUT",
            json={
                "provider": "openai-compatible",
                "base_url": "https://1.1.1.1/v1",
                "model": "example-model",
                "api_key": secret,
                "enabled": True,
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertNotIn(secret, response.text)
        settings = self.client.get("/api/model-settings").json()
        self.assertTrue(settings["has_key"])
        self.assertTrue(settings["key_hint"].endswith("1234"))
        self.assertEqual(settings["source"], "user")
        connection = sqlite3.connect(self.db)
        try:
            stored = connection.execute(
                "SELECT api_key_encrypted FROM user_model_configs"
            ).fetchone()[0]
        finally:
            connection.close()
        self.assertNotIn(secret, stored)

    def test_private_model_url_is_blocked(self) -> None:
        response = self.mutations(
            "/api/model-settings",
            method="PUT",
            json={
                "provider": "openai-compatible",
                "base_url": "https://127.0.0.1/v1",
                "model": "private-model",
                "api_key": "test",
                "enabled": True,
            },
        )
        self.assertEqual(response.status_code, 422)

    def test_local_ollama_can_be_configured_without_key(self) -> None:
        response = self.mutations(
            "/api/model-settings",
            method="PUT",
            json={
                "provider": "ollama",
                "base_url": "http://127.0.0.1:11434/v1",
                "model": "qwen2.5:7b",
                "api_key": "",
                "enabled": True,
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        settings = self.client.get("/api/model-settings").json()
        self.assertTrue(settings["configured"])
        self.assertFalse(settings["has_key"])
        self.assertEqual(settings["provider"], "ollama")

    def test_saved_user_model_is_used_for_connection_test(self) -> None:
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                self.rfile.read(length)
                body = json.dumps(
                    {"choices": [{"message": {"content": '{"ok": true}'}}]}
                ).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format, *args):
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            response = self.mutations(
                "/api/model-settings",
                method="PUT",
                json={
                    "provider": "ollama",
                    "base_url": f"http://127.0.0.1:{server.server_port}/v1",
                    "model": "test-local-model",
                    "api_key": "",
                    "enabled": True,
                },
            )
            self.assertEqual(response.status_code, 200, response.text)
            test = self.mutations("/api/model-settings/test", json={})
            self.assertEqual(test.status_code, 200, test.text)
            self.assertTrue(test.json()["ok"])
            self.assertEqual(test.json()["model"], "test-local-model")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


class AIServiceTests(unittest.TestCase):
    @staticmethod
    def task_payload():
        return {
            "verdict": "pass",
            "score": 86,
            "evidence_quality": "strong",
            "criteria": [
                {"criterion": "问题", "score": 22, "evidence": "用户与问题清楚", "gap": ""},
                {"criterion": "产品", "score": 22, "evidence": "范围清楚", "gap": ""},
                {"criterion": "技术", "score": 21, "evidence": "边界清楚", "gap": ""},
                {"criterion": "风险", "score": 21, "evidence": "有人审", "gap": ""},
            ],
            "strengths": ["证据可追溯"],
            "gaps": [],
            "next_actions": ["进入下一周"],
            "missing_evidence": [],
            "risk_flags": [],
            "coach_summary": "证据充分，可以进入下一周。",
        }

    def test_model_mode_and_structured_validation(self):
        payload = self.task_payload()

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": json.dumps(payload, ensure_ascii=False)}}],
                    "usage": {"prompt_tokens": 100, "completion_tokens": 80},
                },
            )

        config = ModelConfig(
            provider="test-provider",
            base_url="https://model.invalid/v1",
            api_key="test-only",
            model="test-model",
        )
        gateway = ChatCompletionsGateway(
            config,
            client=httpx.Client(transport=httpx.MockTransport(handler)),
        )
        service = AIService(config, gateway)
        result = service.review_task(
            {"week": 1, "title": "测试", "gate": ["A"], "practice": "练习", "evidence": "证据"},
            "包含 https 链接、测试和文档的完整证据" * 5,
            "我完成了验证，并记录失败原因和下一版修正动作。",
            ["A"],
            artifacts=[{"title": "evidence.md", "sha256": "abc"}],
        )
        self.assertEqual(result.mode, "model")
        self.assertEqual(result.provider, "test-provider")
        self.assertEqual(result.output["score"], 86)

    def test_invalid_model_output_is_repaired_on_second_pass(self):
        calls = {"count": 0}

        def handler(request: httpx.Request) -> httpx.Response:
            calls["count"] += 1
            content = (
                "不是 JSON"
                if calls["count"] == 1
                else json.dumps(self.task_payload(), ensure_ascii=False)
            )
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": content}}]},
            )

        config = ModelConfig(
            provider="test-provider",
            base_url="https://model.invalid/v1",
            api_key="test-only",
            model="test-model",
        )
        service = AIService(
            config,
            ChatCompletionsGateway(
                config,
                client=httpx.Client(transport=httpx.MockTransport(handler)),
            ),
        )
        result = service.review_task(
            {"week": 1, "title": "测试", "gate": ["A"], "practice": "练习", "evidence": "证据"},
            "包含 https 链接、测试和文档的完整证据" * 5,
            "我完成了验证，并记录失败原因和下一版修正动作。",
            ["A"],
            artifacts=[{"title": "evidence.md", "sha256": "abc"}],
        )
        self.assertEqual(result.mode, "model")
        self.assertEqual(calls["count"], 2)


class IntelTests(unittest.TestCase):
    def test_rss_item_is_cleaned_classified_and_normalized(self) -> None:
        payload = b"""
        <rss><channel><item>
          <title>New Agent API</title>
          <link>https://example.com/new-agent-api</link>
          <description><![CDATA[
            <p>How to evaluate an AI agent, reduce risk and add safety checks.</p>
          ]]></description>
          <pubDate>Mon, 30 Nov 2026 08:00:00 GMT</pubDate>
        </item></channel></rss>
        """
        items = parse_feed(
            {"id": "test-source", "name": "Test Source", "tier": "A"},
            payload,
        )
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item["title"], "New Agent API")
        self.assertNotIn("<p>", item["summary"])
        self.assertTrue(item["url"].startswith("https://"))
        self.assertTrue({"ai", "engineering", "safety"}.intersection(item["skill_ids"]))
        self.assertEqual(item["published_at"], "2026-11-30T08:00:00+00:00")


if __name__ == "__main__":
    unittest.main()
