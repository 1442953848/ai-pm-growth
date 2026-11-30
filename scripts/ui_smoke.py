"""Browser-level smoke test for registration, onboarding and dashboard."""

from __future__ import annotations

import os
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:8787")
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
BROWSER_EXECUTABLE = os.getenv("BROWSER_EXECUTABLE", EDGE)
SKIP_LIVE_INTEL = os.getenv("SKIP_LIVE_INTEL", "0") == "1"
ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "ui-smoke"


def main() -> int:
    OUTPUT.mkdir(exist_ok=True)
    email = f"ui-{int(time.time())}@example.com"
    with sync_playwright() as playwright:
        launch_options = {"headless": True}
        if BROWSER_EXECUTABLE and Path(BROWSER_EXECUTABLE).exists():
            launch_options["executable_path"] = BROWSER_EXECUTABLE
        browser = playwright.chromium.launch(**launch_options)
        page = browser.new_page(viewport={"width": 1440, "height": 1100})
        console_errors: list[str] = []
        page.on("pageerror", lambda error: console_errors.append(f"pageerror: {error}"))
        page.on(
            "console",
            lambda message: console_errors.append(f"console: {message.text}")
            if message.type == "error"
            and not message.text.startswith("Failed to load resource")
            else None,
        )
        page.on(
            "response",
            lambda response: console_errors.append(
                f"http {response.status}: {response.url}"
            )
            if response.status >= 400 and not response.url.endswith("/api/me")
            else None,
        )
        page.on("dialog", lambda dialog: dialog.accept())
        page.goto(BASE_URL, wait_until="networkidle")
        page.get_by_text("非认证自学产品：不授予证书、学分或职业资格，不保证就业结果。").wait_for()
        page.get_by_role("button", name="创建账号").click()
        page.locator("#register-name").fill("产品学习者")
        page.locator("#register-email").fill(email)
        page.locator("#register-password").fill("test-password-123")
        page.get_by_role("button", name="创建我的成长路径").click()
        page.get_by_role("button", name="开始 3 分钟设置").wait_for()
        page.screenshot(path=str(OUTPUT / "01-onboarding-entry.png"), full_page=True)
        page.get_by_role("button", name="开始 3 分钟设置").click()
        page.get_by_role("heading", name="先诊断，再生成路线").wait_for()
        page.screenshot(path=str(OUTPUT / "01b-diagnostic.png"), full_page=True)
        page.get_by_label("你的行业或工作背景").fill("能源与工程")
        for select in page.locator(".diagnostic-item select").all():
            select.select_option(index=1)
        page.get_by_role("button", name="完成诊断并生成路径").click()
        page.get_by_role("heading", name="今天，推进第 1 周").wait_for()
        page.get_by_text("计划运行中").wait_for()
        page.screenshot(path=str(OUTPUT / "02-dashboard.png"), full_page=True)
        page.get_by_role("button", name="成长路径 02").click()
        page.get_by_role("heading", name="成长路径").wait_for()
        page.screenshot(path=str(OUTPUT / "03-path.png"), full_page=True)
        page.get_by_role("button", name="进入任务").click()
        page.locator("#modal-root").get_by_role("heading", name="选岗位、做诊断、定作品").wait_for()
        page.locator(".modal .close").click()
        page.evaluate("navigate('dashboard')")
        page.get_by_role("button", name="进入今日任务").wait_for()
        page.get_by_role("button", name="进入今日任务").click()
        page.locator("#modal-root").get_by_role("heading", name="选岗位、做诊断、定作品").wait_for()
        page.get_by_role("heading", name="本周信息包已经替你整理好").wait_for()
        if page.locator(".knowledge-card").count() < 3:
            raise AssertionError("任务信息包没有提供至少 3 个知识卡")
        page.locator(".knowledge-card details").first.click()
        page.get_by_role("button", name="这条有用").first.click()
        page.get_by_text("已记录，这类资料会获得更高排序").wait_for()
        page.screenshot(path=str(OUTPUT / "04a-task-briefing.png"), full_page=True)
        page.get_by_role("button", name="把证据模板填入下方").wait_for()
        page.get_by_role("button", name="我不会做，第一步是什么？").click()
        page.get_by_text("规则提示", exact=True).or_(page.get_by_text("模型教练", exact=True)).wait_for()
        page.screenshot(path=str(OUTPUT / "04-task.png"), full_page=True)
        page.get_by_role("button", name="清空对话").click()
        page.get_by_text("还没有提问。先自己尝试 10 分钟，再把卡点具体描述出来。").wait_for()
        page.locator('#task-form textarea[name="evidence"]').fill("这是一段准备清空的临时草稿。")
        page.get_by_role("button", name="清空草稿和本轮评审").click()
        page.get_by_text("当前任务已重置到可重新开始状态").wait_for()
        page.locator('#task-form textarea[name="evidence"]').wait_for(state="visible")
        if page.locator('#task-form textarea[name="evidence"]').input_value() != "":
            raise AssertionError("清空草稿后证据输入框仍有内容")
        page.locator("#artifact-file").set_input_files(
            {
                "name": "week-01-evidence.md",
                "mimeType": "text/markdown",
                "buffer": (
                    "# 目标岗位分析\n\n"
                    "## 输入\n五份公开 JD。\n\n"
                    "## 结果\n能力差距和项目方向。\n\n"
                    "## 失败边界\n样本不足时不推断全市场。\n"
                ).encode("utf-8"),
            }
        )
        page.get_by_role("button", name="上传并校验文件").click()
        page.get_by_text("week-01-evidence.md", exact=False).wait_for()
        page.screenshot(path=str(OUTPUT / "04b-evidence-artifact.png"), full_page=True)
        page.locator('#task-form textarea[name="evidence"]').fill(
            "我完成了五份公开 JD 拆解，逐份记录了岗位责任、业务流程、AI 能力要求、数据与安全边界，以及我当前可验证的证据差距。"
            "产物保存在 evidence.md，链接为 https://example.com/evidence.md。"
            "随后我把结果整理成目标岗位画像、三项优先学习任务和毕业项目选择说明，并标出了不能夸大或尚未实装的部分。"
        )
        page.locator('#task-form textarea[name="reflection"]').fill(
            "最初只关注技术关键词，后来补充了业务对象和用户角色，下一步会用测试验证岗位匹配结果。"
        )
        for checkbox in page.locator('#task-form input[type="checkbox"]').all():
            checkbox.check()
        page.get_by_role("button", name="AI 评审证据").click()
        page.get_by_text("规则降级评审", exact=True).or_(
            page.get_by_text("模型评审", exact=True)
        ).first.wait_for()
        page.screenshot(path=str(OUTPUT / "05-ai-review.png"), full_page=True)
        page.get_by_role("button", name="确认提交并解锁下一周").click()
        page.get_by_role("heading", name="今天，推进第 2 周").wait_for()
        page.get_by_role("button", name="生成本周调整").click()
        page.get_by_text("规则降级").or_(page.get_by_text("模型判断")).last.wait_for()
        page.screenshot(path=str(OUTPUT / "06-next-week.png"), full_page=True)
        page.evaluate("navigate('portfolio')")
        page.get_by_role("heading", name="能力作品集").wait_for()
        page.get_by_role("button", name="允许公开").first.click()
        page.get_by_role("button", name="生成公开链接").wait_for()
        page.get_by_role("button", name="生成公开链接").click()
        page.get_by_role("button", name="撤销公开").wait_for()
        page.screenshot(path=str(OUTPUT / "06b-portfolio-share.png"), full_page=True)
        page.get_by_role("button", name="撤销公开").click()
        page.get_by_role("button", name="生成公开链接").wait_for()
        page.evaluate("navigate('content')")
        page.get_by_role("heading", name="内容中心").wait_for()
        page.get_by_role("heading", name="不授予证书、学分或职业资格").wait_for()
        page.get_by_role("heading", name="认证机构级体系对标").wait_for()
        page.get_by_text("对标，不等同认证", exact=True).wait_for()
        page.screenshot(path=str(OUTPUT / "06c-credential-policy.png"), full_page=True)
        page.locator("details").filter(has_text="查看公开标准、机构与产品落实规则").click()
        page.screenshot(path=str(OUTPUT / "06c-framework-benchmark.png"), full_page=True)
        page.get_by_role("button", name="阅读").first.click()
        page.locator(".resource-content").wait_for()
        page.screenshot(path=str(OUTPUT / "06c-content-resource.png"), full_page=True)
        page.locator(".modal .close").click()
        page.evaluate("navigate('intel')")
        page.get_by_role("heading", name="行业情报").wait_for()
        if not SKIP_LIVE_INTEL:
            page.locator(".intel-card").first.wait_for()
            if page.locator(".intel-card").count() < 1:
                raise AssertionError("行业情报页没有自动整理结果")
            with page.expect_response(
                lambda response: response.url.endswith("/api/intel/refresh")
                and response.request.method == "POST"
            ) as intel_response:
                page.locator("#refresh-intel").click()
            if intel_response.value.status != 200:
                raise AssertionError(
                    f"行业情报刷新失败：HTTP {intel_response.value.status}"
                )
            page.locator("#refresh-intel").wait_for()
        page.screenshot(path=str(OUTPUT / "06d-intel.png"), full_page=True)
        page.evaluate("navigate('path')")
        page.get_by_role("button", name="查看记录").click()
        page.locator("#modal-root").get_by_text("历史记录只读").wait_for()
        if not page.locator('#task-form textarea[name="evidence"]').is_disabled():
            raise AssertionError("已通过任务的历史证据应只读")
        page.locator(".modal .close").click()
        page.evaluate("navigate('model-settings')")
        page.get_by_role("heading", name="模型设置").wait_for()
        page.screenshot(path=str(OUTPUT / "07-model-settings.png"), full_page=True)
        page.get_by_role("button", name="打开站内问教练").click()
        page.get_by_role("heading", name="站内问教练").wait_for()
        page.get_by_role("button", name="Moonshot 怎么配置？").click()
        page.get_by_text("规则帮助", exact=True).or_(
            page.get_by_text("模型回答", exact=True)
        ).first.wait_for()
        page.screenshot(path=str(OUTPUT / "08-mentor.png"), full_page=True)
        page.get_by_role("button", name="清空对话历史").click()
        page.get_by_text("把问题写具体：你在哪个页面、想完成什么、实际发生了什么。").wait_for()
        page.get_by_role("button", name="关闭").click()
        page.evaluate("navigate('dashboard')")
        page.set_viewport_size({"width": 390, "height": 844})
        page.screenshot(path=str(OUTPUT / "09-mobile.png"), full_page=True)

        page.set_viewport_size({"width": 1440, "height": 1100})
        page.evaluate("navigate('projects')")
        page.get_by_role("button", name="创建项目").first.click()
        page.locator("#project-form").wait_for()
        page.locator('#project-form input[name="name"]').fill("我的岗位匹配助手")
        page.locator('#project-form textarea[name="problem"]').fill(
            "求职者无法把公开 JD 转成可验证的能力差距，导致学习没有优先级。"
        )
        page.locator('#project-form input[name="prd_url"]').fill("https://example.com/prd")
        page.locator('#project-form input[name="code_url"]').fill("https://example.com/code")
        page.locator('#project-form input[name="demo_url"]').fill("https://example.com/demo")
        page.locator('#project-form textarea[name="eval_summary"]').fill(
            "完成 10 份公开 JD 离线分析，记录测试通过率、失败输入和当前样本局限。"
        )
        page.locator('#project-form textarea[name="retro"]').fill(
            "第一版只统计关键词，后来增加了用户、流程、技术和安全边界，并补充了回归测试。"
        )
        for checkbox in page.locator('#project-form input[type="checkbox"]').all():
            checkbox.check()
        page.get_by_role("button", name="保存并 AI 评审").click()
        page.locator("#project-review-result").get_by_text(
            "规则降级", exact=True
        ).or_(
            page.locator("#project-review-result").get_by_text("模型评审", exact=True)
        ).first.wait_for()
        page.locator(".modal .close").click()
        project_card = page.locator("article.card").filter(has_text="我的岗位匹配助手").first
        project_card.wait_for()
        page.screenshot(path=str(OUTPUT / "10-project-crud.png"), full_page=True)
        project_card.get_by_role("button", name="删除").click()
        page.get_by_text("还没有项目").wait_for()

        page.evaluate("navigate('jobs')")
        page.locator("#job-form input[name='title']").fill("UI CRUD 测试岗位")
        page.locator("#job-form input[name='company']").fill("示例企业")
        page.locator("#job-form textarea[name='jd_text']").fill(
            "负责需求分析、PRD、RAG、SQL 指标、权限和评测，需要与研发和业务协作。" * 3
        )
        page.get_by_role("button", name="分析并保存").click()
        job_item = page.locator(".job-item").filter(has_text="UI CRUD 测试岗位")
        job_item.wait_for()
        job_item.get_by_role("button", name="加入投递看板").click()
        application_row = page.locator(".application-row").filter(has_text="UI CRUD 测试岗位")
        application_row.wait_for()
        application_row.get_by_role("button", name="编辑进展").click()
        page.locator('#application-form select[name="status"]').select_option("interview")
        page.locator('#application-form input[name="next_action"]').fill("准备 RAG 案例题")
        page.get_by_role("button", name="保存", exact=True).click()
        page.locator(".application-row").filter(has_text="面试中").wait_for()
        job_item.get_by_role("button", name="查看详情").click()
        page.get_by_role("heading", name="UI CRUD 测试岗位").wait_for()
        page.locator("#edit-job").click()
        page.locator("#job-edit-form input[name='title']").fill("UI CRUD 测试岗位（已编辑）")
        page.locator("#job-edit-form input[name='company']").fill("成都示例企业")
        page.get_by_role("button", name="保存并重新分析").click()
        job_item = page.locator(".job-item").filter(has_text="UI CRUD 测试岗位（已编辑）")
        job_item.wait_for()
        page.screenshot(path=str(OUTPUT / "11-job-crud.png"), full_page=True)
        job_item.get_by_role("button", name="查看详情").click()
        page.get_by_role("heading", name="UI CRUD 测试岗位（已编辑）").wait_for()
        page.locator(".modal .close").click()
        job_item.get_by_role("button", name="删除").click()
        page.get_by_text("导入第一份公开 JD。").wait_for()
        application_row = page.locator(".application-row").first
        application_row.get_by_role("button", name="编辑进展").click()
        page.get_by_role("button", name="删除记录").click()
        page.get_by_text("还没有投递记录。可从岗位机会加入，或手动添加。").wait_for()

        page.locator("#account-settings").click()
        page.locator('#profile-settings-form input[name="display_name"]').fill("产品学习者二号")
        page.get_by_role("button", name="保存学习目标").click()
        page.locator("#user-name").filter(has_text="产品学习者二号").wait_for()
        page.locator("#account-settings").click()
        export_status = page.evaluate(
            "fetch('/api/account/export').then(response => response.status)"
        )
        if export_status != 200:
            raise AssertionError(f"账号数据导出失败：HTTP {export_status}")
        page.screenshot(path=str(OUTPUT / "12-account-lifecycle.png"), full_page=True)
        page.locator('#account-delete-form input[name="current_password"]').fill("test-password-123")
        page.locator('#account-delete-form input[name="confirmation"]').fill("删除我的账号")
        page.get_by_role("button", name="永久注销并删除数据").click()
        page.wait_for_timeout(500)
        page.screenshot(path=str(OUTPUT / "13-after-account-delete.png"), full_page=True)
        page.locator("#auth-screen:not(.hidden)").wait_for()
        page.locator("#login-form button").wait_for(state="visible")
        if console_errors:
            raise AssertionError("浏览器控制台错误：\n" + "\n".join(console_errors))
        browser.close()
    print(f"ui smoke passed; screenshots in {OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
