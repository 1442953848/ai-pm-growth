const state = {
  me: null,
  csrf: "",
  route: "dashboard",
  dashboard: null,
  curriculum: null,
  projects: [],
  templates: [],
  jobs: [],
  applications: [],
  content: null,
  portfolio: null,
  aiStatus: null,
  intel: null,
  intelPoll: null,
};

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function parseJsonArray(value) {
  try {
    const parsed = JSON.parse(value || "[]");
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

const SKILL_LABELS = {
  business: "业务与流程",
  discovery: "用户与需求",
  product: "产品定义",
  data: "数据与指标",
  ai: "AI 方案",
  engineering: "工程与开发",
  safety: "安全与合规",
  career: "求职与表达",
};

function skillLabel(id) {
  return SKILL_LABELS[id] || id;
}

function shortDate(value) {
  if (!value) return "时间未知";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? String(value).slice(0, 10)
    : date.toLocaleDateString("zh-CN", { month: "short", day: "numeric" });
}

function projectStatusLabel(status) {
  return {
    draft: "草稿",
    review: "待评审 / 返工",
    ready: "已通过，可展示",
  }[status] || status;
}

async function loadCoach() {
  const target = $("#coach-output");
  if (!target) return;
  target.innerHTML = "正在结合当前任务、能力证据和最近岗位判断…";
  try {
    const data = await api("/api/ai/coach", { method: "POST", body: JSON.stringify({ refresh: true }) });
    const advice = data.advice;
    target.innerHTML = `
      <div class="meta-row">
        <span class="chip ${data.runtime.mode === "model" ? "" : "orange"}">${data.runtime.mode === "model" ? "模型判断" : "规则降级"}</span>
        <span class="chip">${escapeHtml(data.runtime.provider)} / ${escapeHtml(data.runtime.model)}</span>
        <span class="chip">${data.runtime.latency_ms}ms</span>
      </div>
      <h4>${escapeHtml(advice.focus)}</h4>
      <p>${escapeHtml(advice.why_now)}</p>
      <ul>${advice.actions.map(item => `<li>${escapeHtml(item)}</li>`).join("")}</ul>
      <div class="kv"><span>成功标准</span><span>${advice.success_criteria.map(escapeHtml).join(" · ")}</span><span>注意</span><span>${advice.watch_out.map(escapeHtml).join(" · ")}</span></div>
      ${data.runtime.error_code ? `<p class="muted">降级原因：${escapeHtml(data.runtime.error_code)}</p>` : ""}
    `;
  } catch (error) {
    target.innerHTML = `<div class="error-box">${escapeHtml(error.message)}</div>`;
  }
}

function toast(message, isError = false) {
  const el = $("#toast");
  el.textContent = message;
  el.className = `toast${isError ? " error" : ""}`;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => el.classList.add("hidden"), 3200);
}

async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (options.body && !(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }
  if (state.csrf && !["GET", "HEAD"].includes((options.method || "GET").toUpperCase())) {
    headers["X-CSRF-Token"] = state.csrf;
  }
  const response = await fetch(path, { ...options, headers, credentials: "same-origin" });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    if (response.status === 401 && state.me) logoutLocal();
    throw new Error(data.detail || `请求失败 (${response.status})`);
  }
  return data;
}

function logoutLocal() {
  state.me = null;
  state.csrf = "";
  $("#app").classList.add("hidden");
  $("#auth-screen").classList.remove("hidden");
  $$("[data-auth-tab]").forEach(item => {
    item.classList.toggle("active", item.dataset.authTab === "login");
  });
  $("#login-form").classList.remove("hidden");
  $("#register-form").classList.add("hidden");
}

async function loadMe() {
  try {
    const data = await api("/api/me");
    state.me = data;
    state.csrf = data.csrf;
    state.aiStatus = await api("/api/ai/status");
    showApp();
    await navigate("dashboard");
  } catch {
    $("#app").classList.add("hidden");
    $("#auth-screen").classList.remove("hidden");
  }
}

function showApp() {
  $("#auth-screen").classList.add("hidden");
  $("#app").classList.remove("hidden");
  $("#user-name").textContent = state.me.user.display_name;
  $("#avatar").textContent = state.me.user.display_name.slice(0, 1).toUpperCase();
  $("#user-goal").textContent = state.me.profile.onboarding_complete
    ? state.me.profile.target_role
    : "先完成目标设置";
}

async function navigate(route) {
  state.route = route;
  $$("#main-nav button").forEach(button => button.classList.toggle("active", button.dataset.route === route));
  location.hash = route;
  const main = $("#main-content");
  main.innerHTML = `<div class="empty">正在加载…</div>`;
  try {
    if (route === "dashboard") await renderDashboard();
    if (route === "path") await renderPath();
    if (route === "projects") await renderProjects();
    if (route === "jobs") await renderJobs();
    if (route === "portfolio") await renderPortfolio();
    if (route === "content") await renderContent();
    if (route === "intel") await renderIntel();
    if (route === "model-settings") await renderModelSettings();
  } catch (error) {
    main.innerHTML = `<div class="error-box">${escapeHtml(error.message)}</div>`;
  }
}

async function renderModelSettings() {
  const settings = await api("/api/model-settings");
  const presets = {
    moonshot: { base: "https://api.moonshot.cn/v1", model: "kimi-k3" },
    "openai-compatible": { base: "", model: "" },
    ollama: { base: "http://127.0.0.1:11434/v1", model: "qwen2.5:7b" },
  };
  const provider = settings.provider || "openai-compatible";
  const preset = presets[provider] || presets["openai-compatible"];
  $("#main-content").innerHTML = `
    ${pageHead("YOUR MODEL", "模型设置", "模型凭证由用户自己配置，后端加密保存，浏览器只看到掩码。")}
    <section class="grid-2">
      <article class="card">
        <h2>配置模型服务</h2>
        <form id="model-form">
          <div class="field"><label>服务类型<select name="provider" id="model-provider">
            <option value="moonshot" ${provider === "moonshot" ? "selected" : ""}>Moonshot</option>
            <option value="openai-compatible" ${provider === "openai-compatible" ? "selected" : ""}>OpenAI-compatible</option>
            <option value="ollama" ${provider === "ollama" ? "selected" : ""}>本地 Ollama</option>
          </select></label></div>
          <div class="field"><label>Base URL<input name="base_url" id="model-base" value="${escapeHtml(settings.base_url || preset.base)}" required></label><div class="field-note">例如 https://api.example.com/v1。远程地址必须 HTTPS。</div></div>
          <div class="field"><label>模型名<input name="model" id="model-name" value="${escapeHtml(settings.model || preset.model)}" required></label></div>
          <div class="field"><label>API Key<input name="api_key" id="model-key" type="password" autocomplete="new-password" placeholder="${settings.has_key ? `已保存 ${escapeHtml(settings.key_hint || "密钥")}，留空则不修改` : "输入模型服务密钥"}" ${settings.has_key ? "" : "required"}></label><div class="field-note">密钥只在服务端加密保存，不会回传给前端明文。</div></div>
          <label class="chip"><input type="checkbox" name="enabled" ${settings.enabled ? "checked" : ""}> 启用个人模型配置</label>
          <div class="modal-actions" style="position:static;justify-content:flex-start">
            <button type="submit" class="primary">保存配置</button>
            <button type="button" class="secondary" id="test-model">测试连接</button>
            ${settings.configured ? `<button type="button" class="secondary" id="delete-model">改用系统默认</button>` : ""}
          </div>
          <div id="model-test-result"></div>
        </form>
      </article>
      <article class="card">
        <h2>当前状态</h2>
        <div class="kv">
          <span>来源</span><span>${settings.source === "user" ? "用户自己的配置" : "系统默认 / 规则"}</span>
          <span>Provider</span><span>${escapeHtml(settings.provider || "未配置")}</span>
          <span>Model</span><span>${escapeHtml(settings.model || "未配置")}</span>
          <span>密钥</span><span>${settings.has_key ? escapeHtml(settings.key_hint || "已加密") : "未配置"}</span>
          <span>上次测试</span><span>${escapeHtml(settings.last_test_status || "未测试")} ${escapeHtml(settings.last_test_at || "")}</span>
        </div>
        <h3>安全说明</h3>
        <ul class="muted"><li>API Key 使用 Fernet 加密存储，更新时留空保留旧密钥。</li><li>模型只能生成结构化建议，不能执行付款、修改代码或绕过用户权限。</li><li>模型不可用时会显示错误码并降级到规则，不会伪造 AI 结论。</li></ul>
      </article>
    </section>`;
  $("#model-provider").addEventListener("change", event => {
    const next = presets[event.target.value];
    if (next) {
      $("#model-base").value = next.base;
      $("#model-name").value = next.model;
      $("#model-key").required = event.target.value !== "ollama";
    }
  });
  $("#model-form").addEventListener("submit", async event => {
    event.preventDefault();
    const form = new FormData(event.target);
    try {
      await api("/api/model-settings", { method: "PUT", body: JSON.stringify({
        provider: form.get("provider"), base_url: form.get("base_url"),
        model: form.get("model"), api_key: form.get("api_key"),
        enabled: form.get("enabled") === "on",
      })});
      state.aiStatus = await api("/api/ai/status");
      toast("个人模型配置已加密保存");
      await renderModelSettings();
    } catch (error) { toast(error.message, true); }
  });
  $("#test-model")?.addEventListener("click", async () => {
    const output = $("#model-test-result");
    output.innerHTML = `<div class="empty">正在测试模型连接…</div>`;
    try {
      const result = await api("/api/model-settings/test", { method: "POST", body: "{}" });
      output.innerHTML = result.ok
        ? `<div class="error-box" style="background:#dff2e4;color:#146a3a">连接成功：${escapeHtml(result.provider)} / ${escapeHtml(result.model)} · ${result.latency_ms}ms</div>`
        : `<div class="error-box">连接失败：${escapeHtml(result.error_code)} · ${escapeHtml(result.error)}</div>`;
    } catch (error) { output.innerHTML = `<div class="error-box">${escapeHtml(error.message)}</div>`; }
  });
  $("#delete-model")?.addEventListener("click", async () => {
    try {
      await api("/api/model-settings", { method: "DELETE" });
      state.aiStatus = await api("/api/ai/status");
      toast("已改为使用系统默认配置");
      await renderModelSettings();
    } catch (error) { toast(error.message, true); }
  });
}

function pageHead(kicker, title, subtitle, action = "") {
  return `<div class="page-head">
    <div><p class="eyebrow">${escapeHtml(kicker)}</p><h1>${escapeHtml(title)}</h1><p class="muted">${escapeHtml(subtitle)}</p></div>
    <div>${action}</div>
  </div>`;
}

function skillBars(scores) {
  return Object.entries(SKILL_LABELS).map(([id, name]) => {
    const score = scores.find(item => item.skill_id === id)?.score ?? 0;
    return `<div class="metric"><span>${name}</span><div class="metric-bar"><i style="width:${score / 5 * 100}%"></i></div><strong>${Number(score).toFixed(1)}</strong></div>`;
  }).join("");
}

async function renderDashboard() {
  const [data, intel] = await Promise.all([
    api("/api/dashboard"),
    api("/api/intel?limit=20"),
  ]);
  state.dashboard = data;
  state.intel = intel;
  const task = data.task;
  const relevantIntel = intel.items.filter(item =>
    item.skill_ids.some(skill => task.skills.includes(skill))
  ).slice(0, 3);
  const percent = Math.round(data.passed_tasks / data.total_tasks * 100);
  const onboarding = state.me.profile.onboarding_complete;
  const aiLabel = state.aiStatus?.enabled
    ? `${escapeHtml(state.aiStatus.provider)} · ${escapeHtml(state.aiStatus.model)}`
    : "模型未配置 · 规则降级";
  $("#main-content").innerHTML = `
    ${pageHead("TODAY / 成长闭环", `今天，推进第 ${data.week} 周`, `${data.profile.target_city} · ${data.profile.target_role}`, `<span class="chip orange">非认证自学方案</span><span class="chip">${onboarding ? "计划运行中" : "待完成定位"}</span><span class="chip ${state.aiStatus?.enabled ? "" : "orange"}" style="margin-left:8px">${aiLabel}</span>`)}
    ${!onboarding ? `<section class="card accent" style="margin-bottom:20px">
      <h2>先建立你的个人路线</h2>
      <p>完成岗位目标和八维基线后，系统会确定当前差距，并让今日任务、项目与求职雷达使用同一套证据。</p>
      <button class="primary" onclick="openOnboarding()">开始 3 分钟设置</button>
    </section>` : ""}
    <section class="grid-2">
      <article class="card dark">
        <span class="chip orange">第 ${task.week} 周 · ${escapeHtml(task.stage)}</span>
        <h2 class="mission-title">${escapeHtml(task.title)}</h2>
        <p class="lead">${escapeHtml(task.why)}</p>
        <div class="meta-row"><span class="chip">${task.skills.length} 个能力</span><span class="chip">证据门槛 ${task.gate.length} 项</span></div>
        <div class="cta-row">
          <button class="primary" onclick="openTask(${task.week})">进入今日任务</button>
          <button class="secondary" onclick="navigate('path')">查看完整路径</button>
        </div>
      </article>
      <article class="card">
        <h3>计划进度</h3>
        <div class="progress-ring" style="--value:${percent}"><strong>${percent}%</strong><span>${data.passed_tasks}/24 完成</span></div>
        <div class="kv"><span>目标</span><span>${escapeHtml(data.profile.target_role)}</span><span>投入</span><span>每周 ${data.profile.weekly_hours} 小时</span><span>项目</span><span>${data.projects} 个</span></div>
      </article>
    </section>
    <section class="grid-2" style="margin-top:20px">
      <article class="card">
        <div class="section-head"><h3 style="margin:0">本周任务链</h3><span class="chip">证据驱动</span></div>
        <div class="kv"><span>学习</span><span>${escapeHtml(task.learn.join(" · "))}</span></div>
        <div class="kv" style="margin-top:10px"><span>实操</span><span>${escapeHtml(task.practice)}</span></div>
        <div class="kv" style="margin-top:10px"><span>交付</span><span>${escapeHtml(task.evidence)}</span></div>
      </article>
      <article class="card">
        <h3>能力雷达</h3>
        <div class="metric-list">${skillBars(data.skills)}</div>
      </article>
    </section>
    <section class="card" style="margin-top:20px">
      <div class="section-head" style="margin:0 0 10px">
        <div><span class="eyebrow">AI COACH</span><h3 style="margin:4px 0">让模型基于当前进度重新判断优先级</h3></div>
        <button class="secondary" onclick="loadCoach()">生成本周调整</button>
      </div>
      <div id="coach-output" class="muted">${state.aiStatus?.enabled ? "模型已配置。点击后读取目标、当前任务、能力分数和最近岗位。" : "当前没有可用模型，调用时会明确显示规则降级结论。"}</div>
    </section>
    <section class="card" style="margin-top:20px">
      <div class="section-head" style="margin:0 0 10px">
        <div><span class="eyebrow">INTELLIGENCE</span><h3 style="margin:4px 0">与你本周能力相关的最新变化</h3></div>
        <button class="secondary" onclick="navigate('intel')">查看完整情报</button>
      </div>
      ${relevantIntel.length ? `<div class="source-list">${relevantIntel.map(item => `
        <div class="source-row"><div><strong>${escapeHtml(item.title)}</strong><div class="muted">${escapeHtml(item.source_name)} · ${item.skill_ids.map(skillLabel).join("、")} · ${escapeHtml(item.why_relevant)}</div></div><a href="${escapeHtml(item.url)}" target="_blank" rel="noreferrer">原文</a></div>
      `).join("")}</div>` : `<p class="muted">${intel.refreshing ? "系统正在后台同步官方来源，完成后会自动出现在这里。" : "暂未发现与本周任务直接相关的新变化。进入任务仍会提供完整站内信息包。"}</p>`}
    </section>
    <section class="grid-3" style="margin-top:20px">
      <button class="card" onclick="navigate('projects')"><span class="eyebrow">BUILD</span><h3>项目工作台</h3><p class="muted">把任务证据组装成可演示作品。</p></button>
      <button class="card" onclick="navigate('jobs')"><span class="eyebrow">MARKET</span><h3>求职雷达</h3><p class="muted">导入真实 JD，让计划跟市场变化。</p></button>
      <button class="card" onclick="navigate('portfolio')"><span class="eyebrow">PROVE</span><h3>作品集</h3><p class="muted">将通过门槛的任务和项目对外展示。</p></button>
    </section>`;
}

async function renderPath() {
  const data = await api("/api/curriculum");
  state.curriculum = data;
  $("#main-content").innerHTML = `
    ${pageHead("24-WEEK ROADMAP", "成长路径", "从岗位目标倒推任务，每一周都必须留下证据。", `<span class="chip">v${escapeHtml(data.version)}</span>`)}
    <section class="stage-grid">${data.stages.map((stage, index) => `
      <article class="card stage">
        <div class="stage-number">0${index + 1}</div>
        <div><strong>${escapeHtml(stage.name)}</strong><p class="muted">${escapeHtml(stage.outcome)}</p></div>
        <span class="chip">第 ${stage.weeks[0]}-${stage.weeks.at(-1)} 周</span>
      </article>`).join("")}</section>
    <div class="section-head"><h2>每周任务</h2><span class="muted">当前：第 ${data.current_week} 周</span></div>
    <section class="week-list">${data.weeks.map(week => {
      const progress = week.progress || {};
      const status = progress.status || (week.week === 1 ? "available" : "locked");
      const statusName = {passed:"已通过", available:"可开始", locked:"未解锁", reviewed:"评审通过待确认", rework:"需返工"}[status] || status;
      const canOpen = status !== "locked";
      const actionName = status === "passed" ? "查看记录" : week.week === data.current_week ? "进入任务" : "查看任务";
      return `<article class="week-row ${status} ${week.week === data.current_week ? "current" : ""}">
        <div class="week-number">W${String(week.week).padStart(2, "0")}</div>
        <div><strong>${escapeHtml(week.title)}</strong><small>${escapeHtml(week.practice)}</small></div>
        <div class="week-actions"><span class="status ${status}">${statusName}</span>${canOpen ? `<button class="secondary" onclick="openTask(${week.week})">${actionName}</button>` : ""}</div>
      </article>`;
    }).join("")}</section>`;
}

async function renderProjects() {
  const [projects, templates] = await Promise.all([api("/api/projects"), api("/api/project-templates")]);
  state.projects = projects;
  state.templates = templates;
  $("#main-content").innerHTML = `
    ${pageHead("PROJECT WORKBENCH", "项目工作台", "项目不是功能展示，而是问题、取舍、评测和复盘组成的产品证据。")}
    <div class="section-head"><h2>选择项目模板</h2></div>
    <section class="project-grid">${templates.map(template => `
      <article class="card project-card">
        <div class="topline"><span class="chip">${escapeHtml(template.stage)}</span><span class="muted">模板</span></div>
        <h3>${escapeHtml(template.name)}</h3>
        <p class="muted">${escapeHtml(template.problem)}</p>
        <ul>${template.gate.map(item => `<li>${escapeHtml(item)}</li>`).join("")}</ul>
        <button class="primary" onclick="createProject('${template.id}', '${escapeHtml(template.name)}')">创建项目</button>
      </article>`).join("")}</section>
    <div class="section-head"><h2>我的项目</h2><span class="muted">${projects.length} 个</span></div>
    ${projects.length ? `<section class="project-grid">${projects.map(project => `
      <article class="card">
        <div class="topline"><span class="chip ${project.status === "ready" ? "" : "orange"}">${escapeHtml(projectStatusLabel(project.status))}</span><span class="muted">${escapeHtml(project.template_id)}</span></div>
        <h3>${escapeHtml(project.name)}</h3>
        <p class="muted">${escapeHtml(project.problem || "补充项目问题和用户证据。")}</p>
        <div class="cta-row"><button class="secondary" onclick="openProject('${project.id}')">编辑项目</button><button class="secondary" onclick="deleteProject('${project.id}')">删除</button></div>
      </article>`).join("")}</section>` : `<div class="empty">还没有项目。先选择一个模板。</div>`}`;
}

async function renderJobs() {
  const [jobs, applications] = await Promise.all([
    api("/api/jobs"),
    api("/api/applications"),
  ]);
  state.jobs = jobs;
  state.applications = applications;
  const applicationStatus = {
    saved: "已收藏",
    applied: "已投递",
    screening: "筛选中",
    interview: "面试中",
    offer: "Offer",
    rejected: "未通过",
    withdrawn: "已撤回",
  };
  const applicationCounts = Object.fromEntries(
    Object.keys(applicationStatus).map(key => [
      key,
      applications.filter(item => item.status === key).length,
    ])
  );
  $("#main-content").innerHTML = `
    ${pageHead("JOB MARKET RADAR", "求职雷达", "导入公开 JD，发现真实差距，并把缺口映射回成长任务。")}
    <section class="job-layout">
      <article class="card">
        <h2>导入岗位</h2>
        <form id="job-form">
          <div class="field"><label>岗位名称<input name="title" placeholder="例如：企业 AI 产品经理" required></label></div>
          <div class="field"><label>公司（可选）<input name="company"></label></div>
          <div class="field"><label>公开网页 URL（可选）<input name="source_url" type="url" placeholder="https://..."></label><div class="field-note">只抓取公开 HTML；不绕过登录、验证码和访问控制。</div></div>
          <div class="field"><label>或直接粘贴公开 JD<textarea name="jd_text" placeholder="岗位职责与要求……"></textarea></label></div>
          <button class="primary" type="submit">分析并保存</button>
        </form>
      </article>
      <article class="card">
        <h2>岗位机会</h2>
        <div class="job-list">${jobs.length ? jobs.map(job => `
          <div class="job-item">
            <span class="chip">${job.source_kind === "public_url" ? "网络导入" : "手动输入"}</span>
            <span class="chip ${job.analysis._runtime?.mode === "model" ? "" : "orange"}">${job.analysis._runtime?.mode === "model" ? "模型分析" : "规则降级"}</span>
            <strong>${escapeHtml(job.title)}</strong>
            <p class="muted">${escapeHtml(job.company || "公司未填写")} · 识别 ${job.analysis.skills?.length || 0} 类能力 · 采集于 ${escapeHtml(shortDate(job.captured_at))}</p>
            <div class="meta-row">${(job.analysis.skills || []).map(item => `<span class="chip">${escapeHtml(item.skill_id)}</span>`).join("")}</div>
            ${job.analysis.gaps?.length ? `<small class="muted">${job.analysis.gaps.map(escapeHtml).join(" · ")}</small>` : ""}
            <div class="cta-row"><button class="secondary" onclick="openJob('${job.id}')">查看详情</button><button class="secondary" onclick="addJobToPipeline('${job.id}')">加入投递看板</button><button class="secondary" onclick="openJobEditor('${job.id}')">编辑并重新分析</button><button class="secondary" onclick="deleteJob('${job.id}')">删除</button></div>
          </div>`).join("") : `<div class="empty">导入第一份公开 JD。</div>`}</div>
      </article>
    </section>`;
  $("#main-content").insertAdjacentHTML("beforeend", `
    <div class="section-head"><h2>投递转化工作台</h2><button class="primary" onclick="openApplicationEditor()">手动添加投递</button></div>
    <section class="application-stats">${Object.entries(applicationStatus).map(([key, label]) => `<div class="card compact-stat"><strong>${applicationCounts[key]}</strong><span>${label}</span></div>`).join("")}</section>
    ${applications.length ? `<section class="application-list">${applications.map(item => `
      <article class="card application-row">
        <div><span class="chip">${escapeHtml(applicationStatus[item.status] || item.status)}</span><h3>${escapeHtml(item.title)}</h3><p class="muted">${escapeHtml(item.company || "公司未填写")} · 简历 ${escapeHtml(item.resume_version || "未标记")}</p></div>
        <div><div class="muted">下一步：${escapeHtml(item.next_action || "未填写")}</div><small class="muted">更新：${escapeHtml(item.updated_at || "")}</small></div>
        <button class="secondary" onclick="openApplicationEditor('${item.id}')">编辑进展</button>
      </article>
    `).join("")}</section>` : `<div class="empty">还没有投递记录。可从岗位机会加入，或手动添加。</div>`}`);
  $("#job-form").addEventListener("submit", submitJob);
}

async function renderPortfolio() {
  const portfolio = await api("/api/portfolio");
  state.portfolio = portfolio;
  const publicTaskCount = portfolio.tasks.filter(item => item.public_visible === 1).length;
  const publicProjectCount = portfolio.projects.filter(item => item.public_visible === 1).length;
  const publicCount = publicTaskCount + publicProjectCount;
  const publicUrl = portfolio.public_path
    ? `${location.origin}${portfolio.public_path}`
    : "";
  const shareActions = portfolio.public_token
    ? `<button class="secondary" onclick="copyPortfolioLink('${encodeURIComponent(publicUrl)}')">复制公开链接</button><button class="secondary" onclick="sharePortfolio(true)">更换链接</button><button class="secondary" onclick="revokePortfolio()">撤销公开</button>`
    : publicCount
      ? `<button class="primary" onclick="sharePortfolio(false)">生成公开链接</button>`
      : `<span class="chip orange">先标记至少一项公开</span>`;
  $("#main-content").innerHTML = `
    ${pageHead("EVIDENCE PORTFOLIO", "能力作品集", "只用已经通过门槛的任务和项目生成对外材料。", shareActions)}
    <section class="card dark portfolio-hero">
      <span class="chip orange">${escapeHtml(portfolio.target_city)} · ${escapeHtml(portfolio.target_role)}</span>
      <h1>${escapeHtml(portfolio.display_name)}</h1>
      <p class="lead">${portfolio.tasks.length} 项通过任务 · ${portfolio.projects.length} 个可展示项目</p>
      <p>已选择公开：${publicTaskCount} 项任务证据 · ${publicProjectCount} 个项目</p>
      ${publicUrl ? `<p><a href="${escapeHtml(publicUrl)}" target="_blank" rel="noreferrer">${escapeHtml(publicUrl)}</a></p>` : `<p>当前未公开。</p>`}
    </section>
    <div class="error-box" style="background:var(--orange-soft);color:#7a3d1e"><strong>公开前检查：</strong>逐项确认是否包含手机号、公司内部名称、客户名、真实员工信息或受保密约束的流程。默认私有不会自动对外展示。</div>
    <div class="section-head"><h2>能力证据</h2></div>
    ${portfolio.tasks.length ? `<section class="card">${portfolio.tasks.map(item => `
      <div class="portfolio-item">
        <div class="topline"><span class="chip">W${item.week}</span><button class="secondary" onclick="togglePortfolioItem('task', '${item.week}', ${item.public_visible === 1 ? "false" : "true"})">${item.public_visible === 1 ? "设为私有" : "允许公开"}</button></div>
        <h3>${escapeHtml(item.week_data.title)}</h3><p>${escapeHtml(item.evidence)}</p><div class="muted">${escapeHtml(item.reflection)}</div>
        <span class="chip ${item.public_visible === 1 ? "" : "orange"}">${item.public_visible === 1 ? "当前公开" : "当前私有"}</span>
      </div>
    `).join("")}</section>` : `<div class="empty">完成第一个任务后，证据会出现在这里。</div>`}
    <div class="section-head"><h2>项目</h2></div>
    ${portfolio.projects.length ? `<section class="project-grid">${portfolio.projects.map(item => `
      <article class="card">
        <div class="topline"><span class="chip ${item.public_visible === 1 ? "" : "orange"}">${item.public_visible === 1 ? "当前公开" : "当前私有"}</span><button class="secondary" onclick="togglePortfolioItem('project', '${item.id}', ${item.public_visible === 1 ? "false" : "true"})">${item.public_visible === 1 ? "设为私有" : "允许公开"}</button></div>
        <h3>${escapeHtml(item.name)}</h3><p>${escapeHtml(item.problem)}</p><div class="kv"><span>Demo</span><span>${linkOrDash(item.demo_url)}</span><span>代码</span><span>${linkOrDash(item.code_url)}</span></div>
      </article>
    `).join("")}</section>` : `<div class="empty">将项目状态设为 ready 后会进入作品集。</div>`}`;
}

async function togglePortfolioItem(kind, itemId, visible) {
  try {
    await api("/api/portfolio/visibility", {
      method: "PUT",
      body: JSON.stringify({ kind, item_id: String(itemId), visible }),
    });
    toast(visible ? "已加入公开作品集" : "已设为私有，公开链接不再显示");
    await renderPortfolio();
  } catch (error) {
    toast(error.message, true);
  }
}

function linkOrDash(url) {
  return url ? `<a href="${escapeHtml(url)}" target="_blank" rel="noreferrer">打开</a>` : "未填写";
}

async function renderContent() {
  const [content, aiHistory] = await Promise.all([
    api("/api/content"),
    api("/api/ai/history?limit=12"),
  ]);
  state.content = content;
  const sourceById = Object.fromEntries(content.sources.map(item => [item.id, item]));
  $("#main-content").innerHTML = `
    ${pageHead("CONTENT & SOURCES", "内容中心", "课程内容、来源和版本与用户证据分开管理。", `<span class="chip">产品 v${content.product_version}</span>`)}
    <section class="card accent" style="margin-bottom:20px">
      <span class="eyebrow">CREDENTIAL STATUS</span>
      <h2>${escapeHtml(content.credential_policy.title)}</h2>
      <p>${escapeHtml(content.credential_policy.summary)}</p>
      <div class="kv"><span>外部背书</span><span>无</span><span>证书 / 学分</span><span>不授予</span><span>就业保证</span><span>无</span></div>
      <ul>${content.credential_policy.not_claimed.map(item => `<li>${escapeHtml(item)}</li>`).join("")}</ul>
      <p class="muted">${escapeHtml(content.credential_policy.external_credentials)}</p>
    </section>
    <section class="card" style="margin-bottom:20px">
      <div class="section-head" style="margin:0 0 10px"><div><span class="eyebrow">CREDENTIAL ARCHITECTURE</span><h2>认证机构级体系对标</h2></div><span class="chip orange">对标，不等同认证</span></div>
      <p>产品按人员认证体系的常见结构拆分能力标准、证据、考核和治理，但当前没有独立考官、监考、双评、申诉、复认证或认证机构合作。</p>
      <div class="grid-2">
        <div>
          <h3>四级成熟度</h3>
          <div class="check-list">${content.credential_framework.levels.map(level => `<div><strong>${escapeHtml(level.name)}</strong> <span class="chip ${level.status === "active" ? "" : "orange"}">${level.status === "active" ? "已有" : "未实现"}</span><div class="muted">${escapeHtml(level.description)}</div><small>${escapeHtml(level.credential_value)}</small></div>`).join("")}</div>
        </div>
        <div>
          <h3>作品评估蓝本</h3>
          <p class="muted">${escapeHtml(content.assessment_rubric.notice)}</p>
          <div class="kv">${content.assessment_rubric.dimensions.map(item => `<span>${escapeHtml(item.name)}</span><span>${item.weight}%</span>`).join("")}</div>
          <p><strong>合格规则：</strong>${escapeHtml(content.assessment_rubric.completion_rule)}</p>
        </div>
      </div>
      <details style="margin-top:14px"><summary><strong>查看公开标准、机构与产品落实规则</strong></summary>
        <div class="source-list" style="margin-top:12px">${content.credential_framework.benchmarks.map(item => `
          <div class="source-row"><div><strong>${escapeHtml(item.dimension)}</strong><p>${escapeHtml(item.product_rule)}</p><div class="meta-row">${item.sources.map(id => sourceById[id] ? `<a class="chip" href="${escapeHtml(sourceById[id].url)}" target="_blank" rel="noreferrer">${escapeHtml(sourceById[id].name)}</a>` : "").join("")}</div></div></div>
        `).join("")}</div>
        <h3>正式认证还必须具备</h3>
        <ul>${content.credential_framework.formal_certification_requirements.map(item => `<li>${escapeHtml(item)}</li>`).join("")}</ul>
        <p class="muted">${escapeHtml(content.credential_framework.benchmark_notice)}</p>
      </details>
    </section>
    <section class="grid-2">
      <article class="card"><h2>内容版本</h2><div class="kv"><span>课程</span><span>v${escapeHtml(content.curriculum_version)}</span><span>复核日期</span><span>${escapeHtml(content.content_review_date)}</span><span>能力</span><span>${content.skills.length} 个维度</span><span>任务</span><span>24 周</span></div><p class="muted">内容更新不会修改已完成任务的历史评分。</p></article>
      <article class="card"><h2>AI 判断</h2><div class="kv"><span>供应商</span><span>${escapeHtml(state.aiStatus?.provider || "未配置")}</span><span>模型</span><span>${escapeHtml(state.aiStatus?.model || "规则降级")}</span><span>原则</span><span>结构化输出 + Schema 校验 + 失败降级</span></div><p class="muted">模型失败时不会伪装为模型结论，历史记录保留错误码。</p></article>
    </section>
    <div class="section-head"><h2>AI 评审迭代</h2><span class="muted">${aiHistory.length} 条最近记录</span></div>
    <section class="card source-list">${aiHistory.length ? aiHistory.map(run => `
      <div class="source-row">
        <div><span class="chip ${run.mode === "model" ? "" : "orange"}">${run.mode === "model" ? "模型" : "规则降级"}</span>
          <strong>${escapeHtml(run.run_kind)} · ${escapeHtml(run.subject_id)}</strong>
          <div class="muted">${escapeHtml(run.provider)} / ${escapeHtml(run.model)} · ${run.latency_ms}ms · ${escapeHtml(run.created_at)}</div>
        </div>
        <div>${run.output?.score ?? "—"}${run.error_code ? `<small class="muted">${escapeHtml(run.error_code)}</small>` : ""}</div>
      </div>
    `).join("") : `<div class="empty">还没有 AI 评审记录。</div>`}</section>
    <div class="section-head"><h2>课程与实例</h2><span class="muted">${content.resources.length} 项内容</span></div>
    <section class="project-grid">${content.resources.map(item => `
      <article class="card">
        <div class="topline"><span class="chip">${escapeHtml(item.kind)}</span><button class="secondary" onclick="openResource('${encodeURIComponent(item.id)}')">阅读</button></div>
        <h3>${escapeHtml(item.title)}</h3>
        <p class="muted">${escapeHtml(item.path)}</p>
      </article>
    `).join("")}</section>
    <div class="section-head"><h2>来源清单</h2><span class="muted">${content.sources.length} 项</span></div>
    <section class="card source-list">${content.sources.map(source => `
      <div class="source-row"><div><strong>${escapeHtml(source.name)}</strong><div class="muted">${escapeHtml(source.purpose)}</div></div><a href="${escapeHtml(source.url)}" target="_blank" rel="noreferrer">${escapeHtml(source.tier)}级</a></div>
    `).join("")}</section>`;
}

async function renderIntel(skillId = "") {
  clearTimeout(state.intelPoll);
  const query = new URLSearchParams({ limit: "24" });
  if (skillId) query.set("skill_id", skillId);
  const data = await api(`/api/intel?${query}`);
  state.intel = data;
  const items = data.items;
  const focusItems = items.filter(item => item.current_relevance > 0).slice(0, 5);
  const focusIds = new Set(focusItems.map(item => item.id));
  const otherItems = items.filter(item => !focusIds.has(item.id));
  const updateLabel = data.last_success_at
    ? `上次成功更新 ${shortDate(data.last_success_at)}`
    : "等待首次同步";
  const healthySources = data.sources.filter(item => item.ok).length;
  $("#main-content").innerHTML = `
    ${pageHead(
      "AUTOMATED INTELLIGENCE",
      "行业情报",
      "系统自动扫描固定官方来源，按你的能力维度归类，并说明它为什么值得关注。",
      `<button class="primary" id="refresh-intel">${data.refreshing ? "正在后台更新" : "立即更新"}</button>`,
    )}
    <section class="grid-2">
      <article class="card dark">
        <span class="chip orange">${data.refreshing ? "正在更新" : "缓存可用"}</span>
        <h2 style="margin:14px 0 8px">先把变化加工成判断，再给你看</h2>
        <p class="lead">不是让你每天自己刷新闻。系统负责抓取、去重、分类和关联能力；你只判断是否影响当前任务、项目或求职定位。</p>
        <div class="kv"><span>官方来源</span><span>${healthySources}/${data.sources.length} 个上次同步成功</span><span>已收录</span><span>${items.length} 条当前结果</span><span>更新时间</span><span>${escapeHtml(updateLabel)}</span></div>
      </article>
      <article class="card">
        <h3>筛选与状态</h3>
        <div class="field"><label>只看相关能力<select id="intel-skill-filter">
          <option value="">全部能力</option>
          ${Object.entries(SKILL_LABELS).map(([id, name]) => `<option value="${id}" ${skillId === id ? "selected" : ""}>${name}</option>`).join("")}
        </select></label></div>
        <div class="source-list">${data.sources.map(source => `
          <div class="source-row"><div><strong>${escapeHtml(source.name)}</strong><div class="muted">${source.ok === null ? "等待首次同步" : source.ok ? `${source.items} 条` : escapeHtml(source.error || "同步失败")}</div></div><span class="chip ${source.ok === false ? "orange" : ""}">${source.ok === null ? "待同步" : source.ok ? "已连接" : "失败"}</span></div>
        `).join("")}</div>
      </article>
    </section>
    <div class="section-head"><h2>先看与你第 ${data.current_task.week} 周最相关的变化</h2><span class="muted">${escapeHtml(data.current_task.title)}</span></div>
    ${focusItems.length ? `<section class="intel-grid">${focusItems.map(item => `
      <article class="card intel-card">
        <div class="topline"><span class="chip">${escapeHtml(item.source_name)}</span><span class="muted">${escapeHtml(shortDate(item.published_at))} · 匹配 ${item.current_relevance} 项本周能力</span></div>
        <h3>${escapeHtml(item.title)}</h3>
        <p>${escapeHtml(item.summary || "原文未提供摘要，请打开来源判断。")}</p>
        <div class="meta-row">${item.skill_ids.map(id => `<span class="chip">${escapeHtml(skillLabel(id))}</span>`).join("")}</div>
        <div class="intel-why"><strong>为什么与你有关</strong><p>${escapeHtml(item.why_relevant)}</p></div>
        <div class="cta-row"><a class="secondary inline-button" href="${escapeHtml(item.url)}" target="_blank" rel="noreferrer">打开官方原文</a></div>
      </article>
    `).join("")}</section>` : `<div class="empty">${data.refreshing ? "系统正在首次同步官方来源，几秒后会自动刷新。" : "当前没有与本周能力直接匹配的新变化。"}</div>`}
    ${otherItems.length ? `<details class="card" style="margin-top:20px"><summary><strong>其余值得扫一眼的 ${otherItems.length} 条变化</strong></summary>
      <div class="source-list" style="margin-top:12px">${otherItems.map(item => `
        <div class="source-row"><div><strong>${escapeHtml(item.title)}</strong><div class="muted">${escapeHtml(item.source_name)} · ${escapeHtml(shortDate(item.published_at))} · ${item.skill_ids.map(skillLabel).join("、")}</div></div><a href="${escapeHtml(item.url)}" target="_blank" rel="noreferrer">原文</a></div>
      `).join("")}</div>
    </details>` : ""}
    <section class="card" style="margin-top:20px">
      <h3>更新原则</h3>
      <div class="kv"><span>来源</span><span>固定官方 RSS / Atom，不抓取登录内容，不绕过访问控制</span><span>时效</span><span>每 6 小时检查一次，失败不会删除上次成功缓存</span><span>使用</span><span>只用于判断变化和形成实验，不把厂商宣传当结论</span></div>
    </section>`;
  $("#intel-skill-filter").onchange = event => renderIntel(event.target.value);
  $("#refresh-intel").onclick = refreshIndustryIntel;
  if (data.refreshing) {
    state.intelPoll = setTimeout(() => {
      if (state.route === "intel") renderIntel(skillId);
    }, 4500);
  }
}

async function refreshIndustryIntel() {
  const button = $("#refresh-intel");
  if (!button) return;
  button.disabled = true;
  button.textContent = "正在抓取官方来源…";
  try {
    const result = await api("/api/intel/refresh", { method: "POST", body: "{}" });
    toast(result.ok ? `已更新 ${result.inserted} 条行业情报` : "来源暂时不可用，已保留旧缓存", !result.ok);
    await renderIntel($("#intel-skill-filter")?.value || "");
  } catch (error) {
    button.disabled = false;
    button.textContent = "立即更新";
    toast(error.message, true);
  }
}

async function openResource(encodedId) {
  try {
    const resource = await api(`/api/resource?resource_id=${encodedId}`);
    const modal = document.createElement("div");
    modal.className = "modal-backdrop";
    modal.innerHTML = `<section class="modal"><div class="modal-head"><h2>${escapeHtml(resource.title)}</h2><button class="close">×</button></div><div class="resource-content">${resource.html}</div></section>`;
    $("#modal-root").append(modal);
    $(".close", modal).onclick = () => modal.remove();
  } catch (error) { toast(error.message, true); }
}

function openTask(week) {
  const task = state.curriculum?.weeks.find(item => item.week === week) || state.dashboard.task;
  let reviewId = null;
  const draft = task.progress || {};
  const isEditable = week === (state.curriculum?.current_week ?? state.dashboard?.week);
  const initialEvidence = draft.status === "passed" || draft.status === "reviewed"
    ? draft.evidence || draft.draft_evidence || ""
    : draft.draft_evidence || draft.evidence || "";
  const initialReflection = draft.status === "passed" || draft.status === "reviewed"
    ? draft.reflection || draft.draft_reflection || ""
    : draft.draft_reflection || draft.reflection || "";
  let draftTimer = null;
  let accumulatedSeconds = Number(draft.time_spent_seconds || 0);
  let lastTick = Date.now();
  let suppressDraftSave = false;
  let artifactIds = [];
  const modal = document.createElement("div");
  modal.className = "modal-backdrop";
  modal.innerHTML = `<section class="modal">
    <div class="modal-head"><div><span class="chip">第 ${week} 周</span><h2>${escapeHtml(task.title)}</h2></div><div class="cta-row" style="margin:0"><span class="chip ${isEditable ? "" : "orange"}">${isEditable ? "当前可编辑" : "历史记录只读"}</span><button class="close">×</button></div></div>
    <p class="muted">${escapeHtml(task.why)}</p>
    <div class="kv"><span>学习</span><span>${escapeHtml(task.learn.join(" · "))}</span><span>实操</span><span>${escapeHtml(task.practice)}</span><span>交付</span><span>${escapeHtml(task.evidence)}</span></div>
    <div id="task-briefing" style="margin-top:18px"><div class="empty">正在从教材、实例和行业来源中整理本周信息包…</div></div>
    <div id="task-guide"><div class="empty">正在准备分步执行指导…</div></div>
    <form id="task-form">
      <section class="card evidence-artifacts">
        <h3>可核验证据文件（必需）</h3>
        <p class="muted">上传实际文档、代码、SQL、测试记录或 JSON。系统保存 SHA-256 指纹，评审时不能再用纯文字声称完成。</p>
        ${isEditable ? `<div class="grid-2">
          <div class="field"><label>证据标题<input id="artifact-title" value="本周交付证据"></label></div>
          <div class="field"><label>选择文件<input id="artifact-file" type="file" accept=".md,.txt,.json,.csv,.py,.html,.sql"></label><div class="field-note">最大 2MB；文件保存在本机数据目录，不直接公开。</div></div>
        </div>
        <button type="button" class="secondary" id="upload-artifact">上传并校验文件</button>` : `<p class="muted">历史任务仅展示已提交附件。</p>`}
        <div id="artifact-list" class="source-list" style="margin-top:12px">正在载入证据附件…</div>
      </section>
      <div class="field"><label>证据说明（至少 60 字）<textarea name="evidence" ${isEditable ? "required" : "disabled"} minlength="60" placeholder="写出你实际完成的文档、代码、测试、结果和链接……"></textarea></label></div>
      <div class="field"><label>复盘（至少 20 字）<textarea name="reflection" ${isEditable ? "required" : "disabled"} minlength="20" style="min-height:90px" placeholder="哪里失败、为什么修改、下次怎么做……"></textarea></label></div>
      <h3>完成门槛</h3>
      <div class="check-list">${task.gate.map(item => `<label><input type="checkbox" value="${escapeHtml(item)}" ${isEditable ? "required" : "disabled"} ${parseJsonArray(draft.gate_checks).includes(item) ? "checked" : ""}><span>${escapeHtml(item)}</span></label>`).join("")}</div>
      <div id="task-review-result"></div>
      <div class="error-box hidden" id="task-error"></div>
      <div class="modal-actions">
        <small class="muted" id="draft-status">${isEditable ? "草稿自动保存" : "历史任务仅供查看"}</small>
        ${isEditable ? `<button type="button" class="secondary" id="clear-task-draft">清空草稿和本轮评审</button><button class="primary" type="submit" id="review-task-button">AI 评审证据</button>` : ""}
        <button type="button" class="secondary close-modal">关闭</button>
      </div>
    </form>
    <section class="card" id="task-tutor" style="margin-top:18px">
      <div class="section-head" style="margin:0 0 10px">
        <div><span class="eyebrow">LEARNING COACH</span><h3 style="margin:4px 0">卡住了？让教练给下一步提示</h3></div>
        <button type="button" class="secondary" id="clear-tutor-history">清空对话</button>
      </div>
      <p class="muted">它不会替你完成作业，而是根据当前草稿、任务和历史评审拆解下一步。</p>
      <div class="cta-row">
        <button type="button" class="secondary tutor-prompt">我不会做，第一步是什么？</button>
        <button type="button" class="secondary tutor-prompt">检查我现在最容易漏掉什么？</button>
        <button type="button" class="secondary tutor-prompt">给我一个更小的示例方向。</button>
      </div>
      <div id="tutor-messages" class="muted" style="margin-top:12px">正在载入对话…</div>
      <div class="field"><label>继续问教练<textarea id="tutor-question" style="min-height:80px" placeholder="例如：我选了五份 JD，但不知道如何证明自己真的有这项能力"></textarea></label></div>
      <button type="button" class="primary" id="ask-tutor">发送</button>
    </section>
  </section>`;
  $("#modal-root").append(modal);
  modal.dataset.stepProgress = draft.step_progress_json || "[]";
  $("#task-form textarea[name='evidence']", modal).value = initialEvidence;
  $("#task-form textarea[name='reflection']", modal).value = initialReflection;
  const closeModal = async () => {
    if (draftTimer) clearTimeout(draftTimer);
    if (isEditable && !suppressDraftSave) await saveDraft(false);
    modal.remove();
    if (state.route === "dashboard") await loadMe();
  };
  $(".close", modal).onclick = closeModal;
  $(".close-modal", modal).onclick = closeModal;
  loadTaskBriefing(week, modal);
  loadTaskGuide(week, modal, false, markDraftDirty);
  loadTutor(week, modal);
  const updateArtifactIds = ids => {
    artifactIds = ids;
    const reviewButton = $("#review-task-button", modal);
    if (reviewButton) reviewButton.disabled = ids.length === 0;
  };
  loadTaskArtifacts(week, modal, updateArtifactIds, isEditable);
  $$(".tutor-prompt", modal).forEach(button => {
    button.onclick = () => askTutor(week, modal, button.textContent);
  });
  $("#ask-tutor", modal).onclick = () => {
    const input = $("#tutor-question", modal);
    if (input.value.trim()) askTutor(week, modal, input.value.trim());
  };
  $$("#task-form textarea, #task-form input", modal).forEach(input => {
    input.addEventListener("input", () => {
      reviewId = null;
      $("#accept-review", modal)?.remove();
      markDraftDirty();
    });
  });
  function draftPayload() {
    const now = Date.now();
    const seconds = accumulatedSeconds + Math.round((now - lastTick) / 1000);
    return {
      evidence: $("#task-form textarea[name='evidence']", modal).value,
      reflection: $("#task-form textarea[name='reflection']", modal).value,
      step_progress: $$(".guide-step:checked", modal).map(input =>
        Number(input.dataset.stepIndex)
      ),
      time_spent_seconds: seconds,
    };
  }
  async function saveDraft(showStatus = true) {
    if (!isEditable) return;
    const payload = draftPayload();
    try {
      await api(`/api/tasks/${week}/draft`, { method: "PUT", body: JSON.stringify(payload) });
      accumulatedSeconds = payload.time_spent_seconds;
      lastTick = Date.now();
      state.curriculum = null;
      if (showStatus) $("#draft-status", modal).textContent = `已保存 · ${Math.round(accumulatedSeconds / 60)} 分钟`;
    } catch (error) {
      if (showStatus) $("#draft-status", modal).textContent = `保存失败：${error.message}`;
    }
  }
  function scheduleDraftSave() {
    if (draftTimer) clearTimeout(draftTimer);
    $("#draft-status", modal).textContent = "正在自动保存…";
    draftTimer = setTimeout(() => saveDraft(true), 900);
  }
  function markDraftDirty() {
    if (!isEditable) return;
    suppressDraftSave = false;
    scheduleDraftSave();
  }
  $("#clear-task-draft", modal)?.addEventListener("click", async () => {
    if (!confirm("清空当前草稿、步骤进度、门槛勾选和本轮评审结果？已通过的历史任务不会被清空。")) return;
    if (draftTimer) clearTimeout(draftTimer);
    const button = $("#clear-task-draft", modal);
    button.disabled = true;
    try {
      await api(`/api/tasks/${week}/draft`, { method: "DELETE" });
      suppressDraftSave = true;
      reviewId = null;
      accumulatedSeconds = 0;
      lastTick = Date.now();
      modal.dataset.stepProgress = "[]";
      $("#task-form textarea[name='evidence']", modal).value = "";
      $("#task-form textarea[name='reflection']", modal).value = "";
      $$("#task-form input[type='checkbox']", modal).forEach(input => { input.checked = false; });
      $$(".guide-step", modal).forEach(input => { input.checked = false; });
      $("#task-review-result", modal).innerHTML = "";
      $("#task-error", modal).classList.add("hidden");
      $("#draft-status", modal).textContent = "草稿和本轮评审已清空";
      state.curriculum = null;
      await loadTaskArtifacts(week, modal, updateArtifactIds, isEditable);
      toast("当前任务已重置到可重新开始状态");
    } catch (error) {
      toast(error.message, true);
    } finally {
      button.disabled = false;
    }
  });
  $("#clear-tutor-history", modal).onclick = () => clearTutorHistory(week, modal);
  $("#upload-artifact", modal)?.addEventListener("click", () =>
    uploadTaskArtifact(week, modal, updateArtifactIds)
  );
  $("#task-form", modal).addEventListener("submit", async event => {
    event.preventDefault();
    if (!artifactIds.length) {
      toast("请先上传至少一份可核验证据文件", true);
      return;
    }
    if (draftTimer) {
      clearTimeout(draftTimer);
      draftTimer = null;
    }
    const form = new FormData(event.target);
    const gate = $$('input[type="checkbox"]:checked', event.target).map(input => input.value);
    const resultBox = $("#task-review-result", modal);
    resultBox.innerHTML = `<div class="empty">模型正在依据任务目标和证据进行评审…</div>`;
    try {
      await saveDraft(false);
      const data = await api(`/api/tasks/${week}/review`, { method: "POST", body: JSON.stringify({ evidence: form.get("evidence"), reflection: form.get("reflection"), gate_checks: gate, artifact_ids: artifactIds }) });
      reviewId = data.review_id;
      renderTaskReview(resultBox, data, async () => {
        await api(`/api/tasks/${week}/submit`, { method: "POST", body: JSON.stringify({ review_id: reviewId }) });
        modal.remove();
        toast("证据已通过并解锁下一周");
        state.curriculum = null;
        await loadMe();
      });
    } catch (error) {
      resultBox.innerHTML = "";
      const box = $("#task-error", modal);
      box.textContent = error.message;
      box.classList.remove("hidden");
    }
  });
}

async function loadTaskBriefing(week, modal) {
  const target = $("#task-briefing", modal);
  try {
    const brief = await api(`/api/tasks/${week}/briefing`);
    if (!modal.isConnected) return;
    target.innerHTML = `
      <article class="card briefing-card">
        <div class="topline">
          <div><span class="eyebrow">INFORMATION FIRST</span><h3 style="margin:4px 0">本周信息包已经替你整理好</h3></div>
          <span class="chip">${brief.source_count} 份站内资料</span>
        </div>
        <p class="briefing-lead">${escapeHtml(brief.one_sentence)}</p>
        <div class="intel-why"><strong>与你当前状态的关系</strong><p>${escapeHtml(brief.personal_context)}</p></div>
        <section class="must-read"><h4>先读这三条</h4><ol>${brief.must_read.map(item => `<li>${escapeHtml(item)}</li>`).join("")}</ol></section>
        <details>
          <summary><strong>系统已经完成了什么</strong></summary>
          <ul>${brief.system_did.map(item => `<li>${escapeHtml(item)}</li>`).join("")}</ul>
        </details>
        <div class="knowledge-stack">
          ${brief.knowledge_cards.map((card, index) => `
            <details class="knowledge-card" ${index === 0 ? "open" : ""}>
              <summary><span class="chip">${index + 1}. ${escapeHtml(card.source_kind)}</span> <strong>${escapeHtml(card.title)}</strong> <small class="muted">${escapeHtml(card.source_title)}</small></summary>
              <ul>${card.takeaways.map(item => `<li>${escapeHtml(item)}</li>`).join("")}</ul>
              <details><summary>展开系统摘录</summary><div class="briefing-excerpt">${escapeHtml(card.excerpt)}</div></details>
              <div class="cta-row"><button type="button" class="secondary resource-link" data-resource-id="${encodeURIComponent(card.source_id)}">阅读完整章节</button><button type="button" class="secondary briefing-feedback" data-source-id="${encodeURIComponent(card.source_id)}" data-useful="true">这条有用</button><button type="button" class="secondary briefing-feedback" data-source-id="${encodeURIComponent(card.source_id)}" data-useful="false">与任务无关</button></div>
            </details>
          `).join("")}
        </div>
        ${brief.worked_example ? `<article class="card accent" style="margin-top:14px">
          <span class="eyebrow">WORKED EXAMPLE</span>
          <h3>${escapeHtml(brief.worked_example.title)}</h3>
          <div class="briefing-excerpt">${escapeHtml(brief.worked_example.excerpt)}</div>
          <button type="button" class="secondary resource-link" data-resource-id="${encodeURIComponent(brief.worked_example.source_id)}">打开完整实例</button>
        </article>` : ""}
        <div class="grid-2" style="margin-top:14px">
          <section><h4>任务验收规则</h4><ul>${brief.quality_rules.map(item => `<li>${escapeHtml(item)}</li>`).join("")}</ul></section>
          <section><h4>推荐阅读顺序</h4><div class="cta-row">${brief.recommended_resources.map((item, index) => `<button type="button" class="secondary resource-link" data-resource-id="${encodeURIComponent(item.id)}">${index + 1}. ${escapeHtml(item.title)}</button>`).join("")}</div></section>
        </div>
        <section style="margin-top:14px">
          <h4>与本周能力相关的最新情报</h4>
          ${brief.intel_items.length ? `<div class="source-list">${brief.intel_items.map(item => `<div class="source-row"><div><strong>${escapeHtml(item.title)}</strong><div class="muted">${escapeHtml(item.source_name)} · ${item.skill_ids.map(skillLabel).join("、")}</div></div><a href="${escapeHtml(item.url)}" target="_blank" rel="noreferrer">查看</a></div>`).join("")}</div>` : `<p class="muted">系统正在后台同步行业来源；上面的站内知识可以先开始。</p>`}
        </section>
        <div class="briefing-next"><strong>现在从这里开始：</strong>${escapeHtml(brief.first_action)}</div>
      </article>`;
    $$(".resource-link", target).forEach(button => {
      button.onclick = () => openResource(button.dataset.resourceId);
    });
    $$(".briefing-feedback", target).forEach(button => {
      button.onclick = () => recordBriefingFeedback(
        week,
        decodeURIComponent(button.dataset.sourceId),
        button.dataset.useful === "true",
      );
    });
  } catch (error) {
    if (modal.isConnected) {
      target.innerHTML = `<div class="error-box">信息包加载失败：${escapeHtml(error.message)}。你仍可使用下方分步指导。</div>`;
    }
  }
}

async function recordBriefingFeedback(week, sourceId, useful) {
  try {
    await api(`/api/tasks/${week}/briefing/feedback`, {
      method: "POST",
      body: JSON.stringify({
        source_id: sourceId,
        useful,
        reason: useful ? "资料与当前任务相关" : "用户标记与当前任务无关",
      }),
    });
    toast(useful ? "已记录，这类资料会获得更高排序" : "已记录，后续会降低这类资料权重");
  } catch (error) {
    toast(error.message, true);
  }
}

async function loadTutor(week, modal) {
  const box = $("#tutor-messages", modal);
  try {
    const history = await api(`/api/tasks/${week}/tutor`);
    renderTutorHistory(box, history);
  } catch (error) {
    box.innerHTML = `<div class="error-box">${escapeHtml(error.message)}</div>`;
  }
}

async function clearTutorHistory(week, modal) {
  if (!confirm(`清空第 ${week} 周的任务教练对话？这不会删除你的证据草稿或评审记录。`)) return;
  const box = $("#tutor-messages", modal);
  try {
    await api(`/api/tasks/${week}/tutor`, { method: "DELETE" });
    renderTutorHistory(box, []);
    toast("任务教练对话已清空");
  } catch (error) {
    toast(error.message, true);
  }
}

async function loadTaskArtifacts(week, modal, onLoaded = null, editable = false) {
  const box = $("#artifact-list", modal);
  if (!box) return;
  try {
    const artifacts = await api(`/api/tasks/${week}/artifacts`);
    box.innerHTML = artifacts.length
      ? artifacts.map(item => `<div class="source-row">
          <div><strong>${escapeHtml(item.title)}</strong>
            <div class="muted">${escapeHtml(item.original_name)} · ${(item.size_bytes / 1024).toFixed(1)} KB · SHA-256 ${escapeHtml(item.sha256.slice(0, 10))}…</div>
          </div>
          ${editable ? `<button type="button" class="secondary artifact-delete" data-artifact-id="${item.id}">删除</button>` : `<span class="chip">已保存</span>`}
        </div>`).join("")
      : `<div class="empty">还没有可核验附件。请上传真实产物后再评审。</div>`;
    onLoaded?.(artifacts.map(item => item.id));
    $$(".artifact-delete", box).forEach(button => {
      button.onclick = async () => {
        if (!confirm("删除这份证据附件？已有的评审结论将不能再次提交。")) return;
        try {
          await api(`/api/tasks/${week}/artifacts/${button.dataset.artifactId}`, { method: "DELETE" });
          $("#accept-review", modal)?.remove();
          toast("证据附件已删除");
          await loadTaskArtifacts(week, modal, onLoaded, editable);
        } catch (error) {
          toast(error.message, true);
        }
      };
    });
  } catch (error) {
    box.innerHTML = `<div class="error-box">${escapeHtml(error.message)}</div>`;
    onLoaded?.([]);
  }
}

async function uploadTaskArtifact(week, modal, onLoaded) {
  const input = $("#artifact-file", modal);
  const titleInput = $("#artifact-title", modal);
  const file = input?.files?.[0];
  if (!file) {
    toast("请选择要上传的证据文件", true);
    return;
  }
  if (file.size > 2_000_000) {
    toast("证据文件不能超过 2MB", true);
    return;
  }
  const button = $("#upload-artifact", modal);
  button.disabled = true;
  button.textContent = "正在计算哈希并保存…";
  try {
    const buffer = await file.arrayBuffer();
    const bytes = new Uint8Array(buffer);
    let binary = "";
    for (let offset = 0; offset < bytes.length; offset += 0x8000) {
      binary += String.fromCharCode(...bytes.subarray(offset, offset + 0x8000));
    }
    await api(`/api/tasks/${week}/artifacts`, {
      method: "POST",
      body: JSON.stringify({
        title: titleInput.value.trim() || file.name,
        filename: file.name,
        content_base64: btoa(binary),
      }),
    });
    input.value = "";
    toast("证据文件已保存并校验");
    await loadTaskArtifacts(week, modal, onLoaded, true);
  } catch (error) {
    toast(error.message, true);
  } finally {
    button.disabled = false;
    button.textContent = "上传并校验文件";
  }
}

function renderTutorHistory(box, history) {
  box.innerHTML = history.length
    ? history.map(item => `<div style="margin:8px 0"><strong>${item.role === "user" ? "我" : "教练"}：</strong>${escapeHtml(item.content)}</div>`).join("")
    : "还没有提问。先自己尝试 10 分钟，再把卡点具体描述出来。";
}

async function askTutor(week, modal, question) {
  const box = $("#tutor-messages", modal);
  const button = $("#ask-tutor", modal);
  button.disabled = true;
  box.innerHTML += `<div style="margin:8px 0"><strong>我：</strong>${escapeHtml(question)}</div><div class="empty">教练正在结合你的草稿和任务判断…</div>`;
  try {
    const data = await api(`/api/tasks/${week}/tutor`, {
      method: "POST",
      body: JSON.stringify({ question }),
    });
    box.innerHTML = `
      <div style="margin:8px 0"><strong>我：</strong>${escapeHtml(question)}</div>
      <div style="margin:8px 0"><strong>教练：</strong>${escapeHtml(data.reply.answer)}
        <div class="meta-row"><span class="chip ${data.runtime.mode === "model" ? "" : "orange"}">${data.runtime.mode === "model" ? "模型教练" : "规则提示"}</span><span class="chip">${escapeHtml(data.reply.hint_level)}</span></div>
        <div><strong>下一步：</strong>${escapeHtml(data.reply.next_action)}</div>
        <div><strong>反问：</strong>${escapeHtml(data.reply.follow_up_question)}</div>
        ${data.reply.safety_note ? `<small class="muted">${escapeHtml(data.reply.safety_note)}</small>` : ""}
      </div>`;
    $("#tutor-question", modal).value = "";
  } catch (error) {
    box.innerHTML = `<div class="error-box">${escapeHtml(error.message)}</div>`;
  } finally {
    button.disabled = false;
  }
}

async function loadTaskGuide(week, modal, refresh = false, onGuideChange = null) {
  const target = $("#task-guide", modal);
  target.innerHTML = `<div class="empty">正在结合你的能力、历史评审和内容库准备步骤…</div>`;
  try {
    const data = await api(`/api/tasks/${week}/guide`, {
      method: "POST",
      body: JSON.stringify({ refresh }),
    });
    const guide = data.guide;
    target.innerHTML = `
      <div class="card" style="margin-top:18px">
        <div class="topline">
          <span class="chip ${data.runtime.mode === "model" ? "" : "orange"}">${data.runtime.mode === "model" ? "个性化 AI 指导" : "基础结构化指导"}</span>
          <span class="muted">预计 ${guide.estimated_minutes} 分钟</span>
        </div>
        <h3>${escapeHtml(guide.goal)}</h3>
        <div class="check-list">${guide.steps.map((step, index) => `
          <label style="display:grid;grid-template-columns:22px 1fr;align-items:start">
            <input type="checkbox" class="guide-step" data-step-index="${index}">
            <span><strong>${index + 1}. ${escapeHtml(step.title)} · ${step.estimated_minutes} 分钟</strong>
              <span style="display:block">${escapeHtml(step.instruction)}</span>
              <small class="muted">产出：${escapeHtml(step.expected_output)}</small>
            </span>
          </label>
        `).join("")}</div>
        <div class="cta-row">
          <button type="button" class="primary" id="fill-evidence">把证据模板填入下方</button>
          <button type="button" class="secondary" id="refresh-guide">按当前情况重新规划</button>
        </div>
        ${guide.resource_ids?.length ? `<h4>相关学习资料</h4><div class="cta-row">${guide.resource_ids.map((id, index) => `<button type="button" class="secondary resource-link" data-resource-id="${encodeURIComponent(id)}">${escapeHtml(guide.resource_titles[index] || id)}</button>`).join("")}</div>` : ""}
        <details style="margin-top:10px"><summary>快速自测</summary><p>${escapeHtml(guide.quick_check_question)}</p><small class="muted">参考答案要点：${escapeHtml(guide.quick_check_answer_hint)}</small></details>
        <details style="margin-top:12px"><summary>查看示例证据（示例不可照抄）</summary><p>${escapeHtml(guide.example_excerpt)}</p></details>
        <details style="margin-top:8px"><summary>复盘问题</summary><ul>${guide.reflection_questions.map(item => `<li>${escapeHtml(item)}</li>`).join("")}</ul></details>
        <p class="muted">${escapeHtml(guide.coach_note)} ${data.runtime.error_code ? `· ${escapeHtml(data.runtime.error_code)}` : ""}</p>
      </div>`;
    $("#fill-evidence", target).onclick = () => {
      $("#task-form textarea[name='evidence']", modal).value = guide.evidence_template;
      $("#task-form textarea[name='reflection']", modal).focus();
      onGuideChange?.();
    };
    $("#refresh-guide", target).onclick = () =>
      loadTaskGuide(week, modal, true, onGuideChange);
    $$(".resource-link", target).forEach(button => {
      button.onclick = () => openResource(button.dataset.resourceId);
    });
    let completedSteps = [];
    try { completedSteps = JSON.parse(modal.dataset.stepProgress || "[]"); } catch {}
    $$(".guide-step", target).forEach((input, index) => {
      input.checked = completedSteps.includes(index);
      input.addEventListener("change", () => {
        modal.dataset.stepProgress = JSON.stringify(
          $$(".guide-step:checked", target).map(input => Number(input.dataset.stepIndex))
        );
        onGuideChange?.();
      });
    });
  } catch (error) {
    target.innerHTML = `<div class="error-box">${escapeHtml(error.message)}</div>`;
  }
}

function renderTaskReview(target, data, onAccept) {
  const review = data.review;
  const isPass = review.verdict === "pass";
  target.innerHTML = `
    <div class="card ${isPass ? "" : "accent"}" style="margin-top:18px">
      <div class="topline">
        <span class="chip ${data.runtime.mode === "model" ? "" : "orange"}">${data.runtime.mode === "model" ? "模型评审" : "规则降级评审"}</span>
        <strong>${review.score}/100</strong>
      </div>
      <h3>${isPass ? "通过，可确认提交" : "需要返工"}</h3>
      <p>${escapeHtml(review.coach_summary)}</p>
      ${data.runtime.mode !== "model" && isPass ? `<div class="error-box" style="background:var(--orange-soft);color:#7a3d1e">这是规则结构检查，不是 AI 真实性认证。提交前请自行确认链接或文件确实属于你的真实产物。</div>` : ""}
      <div class="kv"><span>证据质量</span><span>${escapeHtml(review.evidence_quality)}</span></div>
      <div class="check-list">${review.criteria.map(item => `
        <div><strong>${escapeHtml(item.criterion)} · ${item.score}</strong><div>${escapeHtml(item.evidence)}</div>${item.gap ? `<small class="muted">缺口：${escapeHtml(item.gap)}</small>` : ""}</div>
      `).join("")}</div>
      <h4>下一步修改</h4>
      <ul>${review.next_actions.map(item => `<li>${escapeHtml(item)}</li>`).join("")}</ul>
      ${review.risk_flags?.length ? `<div class="error-box">风险：${review.risk_flags.map(escapeHtml).join("；")}</div>` : ""}
      <p class="muted">${escapeHtml(data.runtime.provider)} / ${escapeHtml(data.runtime.model)} · ${data.runtime.latency_ms}ms ${data.runtime.error_code ? `· ${escapeHtml(data.runtime.error_code)}` : ""}</p>
      ${isPass ? `<button type="button" class="primary" id="accept-review">确认提交并解锁下一周</button>` : `<p class="muted">修改证据或补齐缺口后，再次点击“AI 评审证据”。每次结果都会保存为新版本。</p>`}
    </div>`;
  $("#accept-review", target)?.addEventListener("click", onAccept);
}

async function openOnboarding() {
  try {
    const diagnostic = await api("/api/diagnostic");
    const modal = document.createElement("div");
    modal.className = "modal-backdrop";
    modal.innerHTML = `<section class="modal">
      <div class="modal-head"><div><span class="eyebrow">SET YOUR DIRECTION</span><h2>先诊断，再生成路线</h2><p class="muted">${escapeHtml(diagnostic.instructions)}</p></div><button class="close">×</button></div>
      <form id="onboarding-form">
        <div class="grid-2">
          <div class="field"><label>目标岗位<select name="target_role"><option>企业 AI 应用产品经理</option><option>Agent 产品经理</option><option>数据产品经理</option><option>企业数字化产品经理</option><option>AI 解决方案产品经理</option></select></label></div>
          <div class="field"><label>目标城市<input name="target_city" value="成都" required></label></div>
          <div class="field"><label>目标薪资<input name="target_salary" value="18-25K"></label></div>
          <div class="field"><label>每周可投入小时<input name="weekly_hours" type="number" min="3" max="40" value="11" required></label></div>
          <div class="field"><label>学习节奏<select name="pace"><option value="standard">标准 24 周</option><option value="slow">慢速 36 周</option><option value="sprint">冲刺 16 周</option></select></label></div>
        </div>
        <div class="field"><label>你的行业或工作背景<input name="industry_background" placeholder="例如：能源、工程、财务、销售"></label></div>
        <h3>${escapeHtml(diagnostic.title)}</h3>
        <div class="diagnostic-list">${diagnostic.questions.map((question, index) => `
          <label class="diagnostic-item">
            <small class="muted">${index + 1} · ${escapeHtml(skillLabel(question.skill_id))}</small>
            <strong>${escapeHtml(question.question)}</strong>
            <select name="diagnostic_${question.id}" required>
              <option value="">请选择最接近的答案</option>
              ${question.options.map(option => `<option value="${option.score}">${escapeHtml(option.label)}</option>`).join("")}
            </select>
          </label>
        `).join("")}</div>
        <div class="modal-actions"><button type="button" class="secondary close-modal">稍后</button><button class="primary" type="submit">完成诊断并生成路径</button></div>
      </form>
    </section>`;
    $("#modal-root").append(modal);
    $(".close", modal).onclick = () => modal.remove();
    $(".close-modal", modal).onclick = () => modal.remove();
    $("#onboarding-form", modal).addEventListener("submit", async event => {
      event.preventDefault();
      const form = new FormData(event.target);
      const answers = {};
      diagnostic.questions.forEach(question => {
        answers[question.id] = Number(form.get(`diagnostic_${question.id}`));
      });
      try {
        await api("/api/profile/onboarding", { method: "PUT", body: JSON.stringify({
          target_role: form.get("target_role"), target_city: form.get("target_city"),
          target_salary: form.get("target_salary"), weekly_hours: Number(form.get("weekly_hours")),
          industry_background: form.get("industry_background"), pace: form.get("pace"),
          baseline: {}, diagnostic_answers: answers
        })});
        modal.remove();
        toast("诊断完成，个性化路径已生成");
        await loadMe();
      } catch (error) { toast(error.message, true); }
    });
  } catch (error) {
    toast(`诊断题加载失败：${error.message}`, true);
  }
}

async function createProject(templateId, name) {
  try {
    const project = await api("/api/projects", { method: "POST", body: JSON.stringify({ template_id: templateId, name }) });
    toast("项目已创建，请补充项目证据");
    await renderProjects();
    openProject(project.id);
  } catch (error) { toast(error.message, true); }
}

async function deleteProject(projectId) {
  const project = state.projects.find(item => item.id === projectId);
  if (!project || !confirm(`确认删除项目“${project.name}”？此操作会同时删除该项目的评审记录关联入口。`)) return;
  try {
    await api(`/api/projects/${projectId}`, { method: "DELETE" });
    toast("项目已删除");
    await renderProjects();
  } catch (error) { toast(error.message, true); }
}

function openProject(projectId) {
  const project = state.projects.find(item => item.id === projectId);
  if (!project) return;
  const template = state.templates.find(item => item.id === project.template_id);
  const savedChecks = parseJsonArray(project.gate_checks);
  const modal = document.createElement("div");
  modal.className = "modal-backdrop";
  modal.innerHTML = `<section class="modal"><div class="modal-head"><div><span class="chip">${escapeHtml(project.template_id)}</span><h2>${escapeHtml(project.name)}</h2></div><button class="close">×</button></div>
    <form id="project-form">
      <div class="field"><label>项目名称<input name="name" value="${escapeHtml(project.name)}" required minlength="2" maxlength="100"></label></div>
      <div class="field"><label>项目问题<textarea name="problem">${escapeHtml(project.problem)}</textarea></label></div>
      <div class="grid-2"><div class="field"><label>PRD 链接<input name="prd_url" value="${escapeHtml(project.prd_url)}"></label></div><div class="field"><label>代码链接<input name="code_url" value="${escapeHtml(project.code_url)}"></label></div><div class="field"><label>Demo 链接<input name="demo_url" value="${escapeHtml(project.demo_url)}"></label></div><div class="field"><label>状态<select name="status"><option value="draft" ${project.status === "draft" ? "selected" : ""}>草稿</option><option value="review" ${project.status !== "draft" ? "selected" : ""}>待 AI 评审 / 返工</option></select></label><div class="field-note">“可展示”只能由 AI 评审通过后自动变更。</div></div></div>
      <div class="field"><label>评测摘要<textarea name="eval_summary">${escapeHtml(project.eval_summary)}</textarea></label></div>
      <div class="field"><label>复盘<textarea name="retro">${escapeHtml(project.retro)}</textarea></label></div>
      <h3>项目门槛</h3>
      <div class="check-list">${(template?.gate || []).map(item => `<label><input type="checkbox" value="${escapeHtml(item)}" ${savedChecks.includes(item) ? "checked" : ""}><span>${escapeHtml(item)}</span></label>`).join("")}</div>
      <div id="project-review-result"></div>
      <div class="modal-actions"><button type="button" class="secondary close-modal">取消</button><button type="button" class="secondary" id="save-project">保存</button><button type="button" class="primary" id="review-project">保存并 AI 评审</button></div>
    </form></section>`;
  $("#modal-root").append(modal);
  $(".close", modal).onclick = () => modal.remove(); $(".close-modal", modal).onclick = () => modal.remove();
  $("#project-form", modal).addEventListener("submit", async event => {
    event.preventDefault(); const form = new FormData(event.target);
    const payload = Object.fromEntries(form);
    payload.gate_checks = $$('input[type="checkbox"]:checked', event.target).map(input => input.value);
    try { await api(`/api/projects/${projectId}`, { method: "PUT", body: JSON.stringify(payload) }); modal.remove(); toast("项目已保存"); await renderProjects(); }
    catch (error) { toast(error.message, true); }
  });
  const projectPayload = () => {
    const form = new FormData($("#project-form", modal));
    const payload = Object.fromEntries(form);
    payload.gate_checks = $$('input[type="checkbox"]:checked', modal).map(input => input.value);
    return payload;
  };
  $("#save-project", modal).onclick = async () => {
    try {
      await api(`/api/projects/${projectId}`, { method: "PUT", body: JSON.stringify(projectPayload()) });
      toast("项目已保存并等待评审"); await renderProjects(); modal.remove();
    } catch (error) { toast(error.message, true); }
  };
  $("#review-project", modal).onclick = async () => {
    const target = $("#project-review-result", modal);
    target.innerHTML = `<div class="empty">正在评审项目证据链…</div>`;
    try {
      await api(`/api/projects/${projectId}`, { method: "PUT", body: JSON.stringify(projectPayload()) });
      const data = await api(`/api/projects/${projectId}/review`, { method: "POST", body: "{}" });
      const review = data.review;
      target.innerHTML = `<div class="card ${review.verdict === "ready" ? "" : "accent"}" style="margin-top:16px">
        <div class="topline"><span class="chip ${data.runtime.mode === "model" ? "" : "orange"}">${data.runtime.mode === "model" ? "模型评审" : "规则降级"}</span><strong>${review.score}/100</strong></div>
        <h3>${review.verdict === "ready" ? "可进入作品集" : "仍需返工"}</h3>
        <p>${escapeHtml(review.coach_summary)}</p>
        <div class="kv"><span>问题</span><span>${review.problem_quality}/25</span><span>产品</span><span>${review.product_quality}/25</span><span>工程</span><span>${review.engineering_quality}/25</span><span>证据</span><span>${review.evidence_quality}/25</span></div>
        <ul>${review.next_actions.map(item => `<li>${escapeHtml(item)}</li>`).join("")}</ul>
        <p class="muted">${escapeHtml(data.runtime.provider)} / ${escapeHtml(data.runtime.model)} · ${data.runtime.latency_ms}ms</p>
      </div>`;
      await renderProjects();
    } catch (error) { target.innerHTML = `<div class="error-box">${escapeHtml(error.message)}</div>`; }
  };
}

async function submitJob(event) {
  event.preventDefault(); const form = new FormData(event.target);
  try {
    await api("/api/jobs", { method: "POST", body: JSON.stringify(Object.fromEntries(form)) });
    toast("岗位已导入并分析"); await renderJobs();
  } catch (error) { toast(error.message, true); }
}

async function openJob(jobId) {
  try {
    const job = await api(`/api/jobs/${jobId}`);
    const analysis = job.analysis || {};
    const runtime = analysis._runtime || {};
    const list = (items, empty = "未识别") => items?.length
      ? `<ul>${items.map(item => `<li>${escapeHtml(typeof item === "string" ? item : item.evidence || item.skill_id || JSON.stringify(item))}</li>`).join("")}</ul>`
      : `<p class="muted">${empty}</p>`;
    const backdrop = document.createElement("div");
    backdrop.className = "modal-backdrop";
    backdrop.innerHTML = `<section class="modal">
      <div class="modal-head"><div><span class="chip">${escapeHtml(job.source_kind)}</span><h2>${escapeHtml(job.title)}</h2><p class="muted">${escapeHtml(job.company || "公司未填写")}</p></div><button class="close">×</button></div>
      ${job.source_url ? `<p><a href="${escapeHtml(job.source_url)}" target="_blank" rel="noreferrer">原始链接</a></p>` : ""}
      <div class="meta-row">
        <span class="chip ${runtime.mode === "model" ? "" : "orange"}">${runtime.mode === "model" ? "模型分析" : "规则降级分析"}</span>
        <span class="chip">${escapeHtml(analysis.seniority || "职级未判断")}</span>
        <span class="chip">置信度 ${Number(analysis.confidence || 0).toFixed(2)}</span>
        <span class="chip">${escapeHtml(runtime.provider || "rules")}</span>
      </div>
      ${runtime.error_code ? `<div class="error-box">降级原因：${escapeHtml(runtime.error_code)}</div>` : ""}
      <div class="grid-2">
        <article class="card"><h3>岗位责任</h3>${list(analysis.responsibilities)}</article>
        <article class="card"><h3>能力映射</h3>${(analysis.skills || []).length ? `<div class="check-list">${analysis.skills.map(item => `<div><strong>${escapeHtml(item.skill_id)} · ${escapeHtml(item.importance)}</strong><div class="muted">${escapeHtml(item.evidence || "")}</div></div>`).join("")}</div>` : `<p class="muted">未识别</p>`}</article>
      </div>
      <div class="grid-2" style="margin-top:16px">
        <article class="card"><h3>显性要求</h3><p><strong>必须：</strong>${escapeHtml((analysis.must_have || []).join("、") || "未识别")}</p><p><strong>加分：</strong>${escapeHtml((analysis.nice_to_have || []).join("、") || "未识别")}</p><h3>隐含要求</h3>${list(analysis.hidden_requirements)}</article>
        <article class="card"><h3>当前差距</h3>${list(analysis.gaps)}<h3>面试追问</h3>${list(analysis.interview_questions)}</article>
      </div>
      <details style="margin-top:16px"><summary>查看分析依据与岗位原文</summary>
        <p>${escapeHtml(analysis.rationale || "暂无判断依据说明")}</p>
        <div style="white-space:pre-wrap">${escapeHtml(job.jd_text)}</div>
      </details>
      <div class="modal-actions"><button type="button" class="secondary close-modal">关闭</button><button type="button" class="primary" id="edit-job">编辑并重新分析</button></div>
    </section>`;
    $("#modal-root").append(backdrop);
    $(".close", backdrop).onclick = () => backdrop.remove();
    $(".close-modal", backdrop).onclick = () => backdrop.remove();
    $("#edit-job", backdrop).onclick = () => {
      backdrop.remove();
      openJobEditor(jobId);
    };
  } catch (error) { toast(error.message, true); }
}

async function openJobEditor(jobId) {
  try {
    const job = await api(`/api/jobs/${jobId}`);
    document.querySelectorAll(".modal-backdrop").forEach(item => item.remove());
    const backdrop = document.createElement("div");
    backdrop.className = "modal-backdrop";
    backdrop.innerHTML = `<section class="modal">
      <div class="modal-head"><div><span class="eyebrow">EDIT JOB</span><h2>编辑岗位</h2><p class="muted">保存后会重新提取能力要求，旧分析仍保留在 AI 运行历史中。</p></div><button class="close">×</button></div>
      <form id="job-edit-form">
        <div class="grid-2">
          <div class="field"><label>岗位名称<input name="title" value="${escapeHtml(job.title)}" required minlength="2"></label></div>
          <div class="field"><label>公司<input name="company" value="${escapeHtml(job.company)}"></label></div>
        </div>
        <div class="field"><label>公开网页 URL（可选）<input name="source_url" type="url" value="${escapeHtml(job.source_url)}"></label><div class="field-note">如果下面已有 JD 原文，系统直接重新分析原文；JD 为空时才抓取网页。</div></div>
        <div class="field"><label>JD 原文<textarea name="jd_text" minlength="50" required>${escapeHtml(job.jd_text)}</textarea></label></div>
        <div id="job-edit-error"></div>
        <div class="modal-actions"><button type="button" class="secondary close-modal">取消</button><button type="submit" class="primary">保存并重新分析</button></div>
      </form>
    </section>`;
    $("#modal-root").append(backdrop);
    $(".close", backdrop).onclick = () => backdrop.remove();
    $(".close-modal", backdrop).onclick = () => backdrop.remove();
    $("#job-edit-form", backdrop).addEventListener("submit", async event => {
      event.preventDefault();
      const form = new FormData(event.target);
      const submit = $('button[type="submit"]', event.target);
      submit.disabled = true;
      submit.textContent = "正在重新分析…";
      $("#job-edit-error", backdrop).innerHTML = "";
      try {
        await api(`/api/jobs/${jobId}`, {
          method: "PUT",
          body: JSON.stringify(Object.fromEntries(form)),
        });
        backdrop.remove();
        toast("岗位已更新并重新分析");
        await renderJobs();
      } catch (error) {
        $("#job-edit-error", backdrop).innerHTML = `<div class="error-box">${escapeHtml(error.message)}</div>`;
        submit.disabled = false;
        submit.textContent = "保存并重新分析";
      }
    });
  } catch (error) { toast(error.message, true); }
}

async function deleteJob(jobId) {
  const job = state.jobs.find(item => item.id === jobId);
  if (!job || !confirm(`确认删除岗位“${job.title}”？`)) return;
  try {
    await api(`/api/jobs/${jobId}`, { method: "DELETE" });
    toast("岗位已删除");
    await renderJobs();
  } catch (error) { toast(error.message, true); }
}

async function addJobToPipeline(jobId) {
  const job = state.jobs.find(item => item.id === jobId);
  if (!job) return;
  try {
    await api("/api/applications", {
      method: "POST",
      body: JSON.stringify({
        job_id: job.id,
        company: job.company,
        title: job.title,
        status: "saved",
        resume_version: "待指定",
      }),
    });
    toast("已加入投递看板");
    await renderJobs();
  } catch (error) { toast(error.message, true); }
}

function openApplicationEditor(applicationId = null) {
  const item = applicationId
    ? state.applications.find(application => application.id === applicationId)
    : null;
  const statuses = {
    saved: "已收藏",
    applied: "已投递",
    screening: "筛选中",
    interview: "面试中",
    offer: "Offer",
    rejected: "未通过",
    withdrawn: "已撤回",
  };
  const modal = document.createElement("div");
  modal.className = "modal-backdrop";
  modal.innerHTML = `<section class="modal">
    <div class="modal-head"><div><span class="eyebrow">APPLICATION PIPELINE</span><h2>${item ? "编辑投递进展" : "添加投递记录"}</h2><p class="muted">这是你自己的求职漏斗，不会自动向外部平台投递。</p></div><button class="close">×</button></div>
    <form id="application-form">
      <div class="grid-2">
        <div class="field"><label>岗位<input name="title" value="${escapeHtml(item?.title || "")}" required minlength="2"></label></div>
        <div class="field"><label>公司<input name="company" value="${escapeHtml(item?.company || "")}"></label></div>
        <div class="field"><label>状态<select name="status">${Object.entries(statuses).map(([value,label]) => `<option value="${value}" ${item?.status === value ? "selected" : ""}>${label}</option>`).join("")}</select></label></div>
        <div class="field"><label>简历版本<input name="resume_version" value="${escapeHtml(item?.resume_version || "")}" placeholder="例如 v1-AI产品"></label></div>
        <div class="field"><label>投递日期<input name="applied_at" type="date" value="${escapeHtml((item?.applied_at || "").slice(0, 10))}"></label></div>
        <div class="field"><label>下一步日期<input name="next_action_at" type="date" value="${escapeHtml((item?.next_action_at || "").slice(0, 10))}"></label></div>
      </div>
      <div class="field"><label>下一步<input name="next_action" value="${escapeHtml(item?.next_action || "")}" placeholder="例如：周三前跟进内推 / 准备案例题"></label></div>
      <div class="field"><label>备注与面试复盘<textarea name="notes">${escapeHtml(item?.notes || "")}</textarea></label></div>
      <div class="modal-actions">
        ${item ? `<button type="button" class="secondary" id="delete-application">删除记录</button>` : ""}
        <button type="button" class="secondary close-modal">取消</button>
        <button type="submit" class="primary">保存</button>
      </div>
    </form>
  </section>`;
  $("#modal-root").append(modal);
  $(".close", modal).onclick = () => modal.remove();
  $(".close-modal", modal).onclick = () => modal.remove();
  $("#application-form", modal).addEventListener("submit", async event => {
    event.preventDefault();
    const form = new FormData(event.target);
    const payload = Object.fromEntries(form);
    try {
      await api(item ? `/api/applications/${item.id}` : "/api/applications", {
        method: item ? "PUT" : "POST",
        body: JSON.stringify(payload),
      });
      modal.remove();
      toast(item ? "投递进展已更新" : "投递记录已添加");
      await renderJobs();
    } catch (error) { toast(error.message, true); }
  });
  $("#delete-application", modal)?.addEventListener("click", async () => {
    if (!confirm(`删除“${item.title}”的投递记录？`)) return;
    try {
      await api(`/api/applications/${item.id}`, { method: "DELETE" });
      modal.remove();
      toast("投递记录已删除");
      await renderJobs();
    } catch (error) { toast(error.message, true); }
  });
}

async function sharePortfolio(rotate = false) {
  try {
    const result = await api("/api/portfolio/share", { method: "POST", body: JSON.stringify({ rotate }) });
    const url = `${location.origin}${result.path}`;
    await navigator.clipboard.writeText(url).catch(() => {});
    toast(rotate ? "公开链接已更换" : "公开链接已生成");
    await renderPortfolio();
  } catch (error) { toast(error.message, true); }
}

async function copyPortfolioLink(encodedUrl) {
  const url = decodeURIComponent(encodedUrl);
  await navigator.clipboard.writeText(url).catch(() => {});
  window.open(url, "_blank", "noopener");
  toast("公开链接已复制");
}

async function revokePortfolio() {
  if (!confirm("撤销后，当前公开作品集链接会立即失效。继续？")) return;
  try {
    await api("/api/portfolio/share", { method: "DELETE" });
    toast("公开链接已撤销");
    await renderPortfolio();
  } catch (error) { toast(error.message, true); }
}

async function openMentor() {
  const prompts = {
    dashboard: ["今天为什么安排这个任务？", "我应该先补哪项能力？", "如何判断任务已经完成？"],
    path: ["任务为什么没有解锁？", "如何调整学习节奏？", "这一周和求职有什么关系？"],
    projects: ["项目应该从哪一步开始？", "AI 评审为什么没通过？", "作品集需要哪些证据？"],
    jobs: ["如何导入招聘网站 JD？", "岗位匹配结果怎么看？", "如何把岗位差距映射到学习任务？"],
    portfolio: ["作品集如何公开？", "哪些内容不能放进作品集？", "如何讲项目取舍？"],
    content: ["当前模型为什么降级？", "应该读哪个实例？", "怎样使用来源清单？"],
    intel: ["这条技术变化和当前任务有什么关系？", "怎样判断厂商发布是否值得学习？", "如何把情报转成一个小实验？"],
    "model-settings": ["Moonshot 怎么配置？", "OpenAI-compatible 需要填什么？", "测试连接失败怎么办？"],
  };
  const suggestions = prompts[state.route] || prompts.dashboard;
  const old = $("#mentor-backdrop");
  if (old) old.remove();
  const backdrop = document.createElement("div");
  backdrop.id = "mentor-backdrop";
  backdrop.className = "modal-backdrop";
  backdrop.style.zIndex = "60";
  backdrop.innerHTML = `<section class="modal">
    <div class="modal-head"><div><span class="eyebrow">ASK WHILE YOU LEARN</span><h2>站内问教练</h2><p class="muted">当前页面：${escapeHtml(state.route)}</p></div><button class="close">×</button></div>
    <div class="cta-row">${suggestions.map(item => `<button type="button" class="secondary mentor-suggestion">${escapeHtml(item)}</button>`).join("")}</div>
    <div id="mentor-chat"><div class="empty">正在载入历史…</div></div>
    <div class="field"><label>描述你卡住的地方<textarea id="mentor-question" style="min-height:90px" placeholder="告诉我：你想做什么、点了什么、看到了什么、期望是什么"></textarea></label></div>
    <div class="modal-actions"><button type="button" class="secondary" id="clear-mentor-history">清空对话历史</button><button type="button" class="secondary mentor-close">关闭</button><button type="button" class="primary" id="mentor-send">发送问题</button></div>
  </section>`;
  $("#modal-root").append(backdrop);
  $(".close", backdrop).onclick = () => backdrop.remove();
  $(".mentor-close", backdrop).onclick = () => backdrop.remove();
  $$(".mentor-suggestion", backdrop).forEach(button => {
    button.onclick = () => askMentor(button.textContent, backdrop);
  });
  $("#mentor-send", backdrop).onclick = () => {
    const input = $("#mentor-question", backdrop);
    if (input.value.trim()) askMentor(input.value.trim(), backdrop);
  };
  $("#clear-mentor-history", backdrop).onclick = async () => {
    if (!confirm("清空所有页面的站内教练对话历史？AI 运行审计记录不会被删除。")) return;
    try {
      await api("/api/mentor/history", { method: "DELETE" });
      renderMentorHistory($("#mentor-chat", backdrop), []);
      toast("站内教练对话已清空");
    } catch (error) {
      toast(error.message, true);
    }
  };
  try {
    const history = await api("/api/mentor/history?limit=20");
    renderMentorHistory($("#mentor-chat", backdrop), history);
  } catch (error) {
    $("#mentor-chat", backdrop).innerHTML = `<div class="error-box">${escapeHtml(error.message)}</div>`;
  }
}

function openAccountSettings() {
  const profile = state.me.profile;
  const backdrop = document.createElement("div");
  backdrop.className = "modal-backdrop";
  backdrop.innerHTML = `<section class="modal">
    <div class="modal-head"><div><span class="eyebrow">ACCOUNT</span><h2>账户与学习目标</h2><p class="muted">${escapeHtml(state.me.user.email)}</p></div><button class="close">×</button></div>
    <form id="profile-settings-form">
      <h3>学习目标</h3>
      <div class="grid-2">
        <div class="field"><label>显示名称<input name="display_name" value="${escapeHtml(state.me.user.display_name)}" required minlength="2"></label></div>
        <div class="field"><label>目标岗位<input name="target_role" value="${escapeHtml(profile.target_role)}" required></label></div>
        <div class="field"><label>目标城市<input name="target_city" value="${escapeHtml(profile.target_city)}" required></label></div>
        <div class="field"><label>目标薪资<input name="target_salary" value="${escapeHtml(profile.target_salary)}"></label></div>
        <div class="field"><label>每周投入小时<input name="weekly_hours" type="number" min="3" max="40" value="${profile.weekly_hours}" required></label></div>
        <div class="field"><label>节奏<select name="pace"><option value="standard" ${profile.pace === "standard" ? "selected" : ""}>标准</option><option value="slow" ${profile.pace === "slow" ? "selected" : ""}>慢速</option><option value="sprint" ${profile.pace === "sprint" ? "selected" : ""}>冲刺</option></select></label></div>
      </div>
      <div class="field"><label>行业或工作背景<input name="industry_background" value="${escapeHtml(profile.industry_background)}"></label></div>
      <button class="primary">保存学习目标</button>
    </form>
    <hr>
    <form id="password-form">
      <h3>修改密码</h3>
      <div class="grid-2"><div class="field"><label>当前密码<input name="current_password" type="password" required></label></div><div class="field"><label>新密码<input name="new_password" type="password" minlength="8" required></label></div></div>
      <button class="secondary">更新密码并退出其他设备</button>
    </form>
    <hr>
    <h3>我的数据</h3>
    <p class="muted">导出学习目标、任务证据、项目、岗位、对话和评审记录。模型 API Key 不会写入导出文件。</p>
    <a class="secondary inline-button" href="/api/account/export" download>导出全部数据（JSON）</a>
    <hr>
    <h3 style="color:var(--danger)">危险区域</h3>
    <form id="account-delete-form">
      <p class="muted">注销会永久删除当前账号及其任务、项目、岗位、作品集链接和对话。请先导出备份。</p>
      <div class="grid-2">
        <div class="field"><label>当前密码<input name="current_password" type="password" required></label></div>
        <div class="field"><label>输入“删除我的账号”<input name="confirmation" required></label></div>
      </div>
      <button class="danger">永久注销并删除数据</button>
    </form>
    <hr>
    <button type="button" class="secondary" id="account-logout">退出登录</button>
  </section>`;
  $("#modal-root").append(backdrop);
  $(".close", backdrop).onclick = () => backdrop.remove();
  $("#profile-settings-form", backdrop).addEventListener("submit", async event => {
    event.preventDefault();
    const form = new FormData(event.target);
    try {
      await api("/api/profile", { method: "PUT", body: JSON.stringify({
        display_name: form.get("display_name"),
        target_role: form.get("target_role"), target_city: form.get("target_city"),
        target_salary: form.get("target_salary"), weekly_hours: Number(form.get("weekly_hours")),
        industry_background: form.get("industry_background"), pace: form.get("pace")
      })});
      await loadMe();
      toast("学习目标已更新");
      backdrop.remove();
    } catch (error) { toast(error.message, true); }
  });
  $("#password-form", backdrop).addEventListener("submit", async event => {
    event.preventDefault();
    const form = new FormData(event.target);
    try {
      const result = await api("/api/auth/change-password", { method: "POST", body: JSON.stringify({
        current_password: form.get("current_password"), new_password: form.get("new_password")
      })});
      state.csrf = result.csrf;
      event.target.reset();
      toast("密码已更新，其他设备会话已失效");
    } catch (error) { toast(error.message, true); }
  });
  $("#account-delete-form", backdrop).addEventListener("submit", async event => {
    event.preventDefault();
    if (!confirm("这是不可撤销操作。确认永久删除账号和全部学习数据？")) return;
    const form = new FormData(event.target);
    try {
      await api("/api/account", { method: "DELETE", body: JSON.stringify({
        current_password: form.get("current_password"),
        confirmation: form.get("confirmation"),
      })});
      backdrop.remove();
      logoutLocal();
      toast("账号和全部学习数据已删除");
    } catch (error) { toast(error.message, true); }
  });
  $("#account-logout", backdrop).onclick = async () => {
    try { await api("/api/auth/logout", { method: "POST", body: "{}" }); logoutLocal(); backdrop.remove(); }
    catch (error) { toast(error.message, true); }
  };
}

function renderMentorHistory(target, history) {
  target.innerHTML = history.length
    ? history.map(item => `<div class="chat-message ${item.role}"><small class="muted">${escapeHtml(item.page || "")} · ${escapeHtml(item.created_at || "")}</small><div>${escapeHtml(item.content)}</div></div>`).join("")
    : `<div class="empty">把问题写具体：你在哪个页面、想完成什么、实际发生了什么。</div>`;
  target.scrollTop = target.scrollHeight;
}

async function askMentor(question, backdrop) {
  const chat = $("#mentor-chat", backdrop);
  const button = $("#mentor-send", backdrop);
  button.disabled = true;
  chat.insertAdjacentHTML("beforeend", `<div class="chat-message user">${escapeHtml(question)}</div><div class="empty" id="mentor-thinking">教练正在读取当前页面、任务和错误记录…</div>`);
  chat.scrollTop = chat.scrollHeight;
  try {
    const data = await api("/api/mentor/ask", {
      method: "POST",
      body: JSON.stringify({ question, page: state.route }),
    });
    $("#mentor-thinking", chat)?.remove();
    const reply = data.reply;
    chat.insertAdjacentHTML("beforeend", `<div class="chat-message assistant">
      <div class="meta-row"><span class="chip ${data.runtime.mode === "model" ? "" : "orange"}">${data.runtime.mode === "model" ? "模型回答" : "规则帮助"}</span><span class="chip">${escapeHtml(data.runtime.provider)} / ${escapeHtml(data.runtime.model)}</span></div>
      <p>${escapeHtml(reply.answer)}</p>
      <ol>${reply.steps.map(item => `<li>${escapeHtml(item)}</li>`).join("")}</ol>
      <p><strong>建议下一步：</strong>${escapeHtml(reply.suggested_next)}</p>
      <p><strong>继续追问：</strong>${escapeHtml(reply.follow_up_question)}</p>
      ${reply.limitations ? `<small class="muted">${escapeHtml(reply.limitations)}</small>` : ""}
    </div>`);
    $("#mentor-question", backdrop).value = "";
    chat.scrollTop = chat.scrollHeight;
  } catch (error) {
    $("#mentor-thinking", chat)?.remove();
    chat.insertAdjacentHTML("beforeend", `<div class="error-box">${escapeHtml(error.message)}</div>`);
  } finally {
    button.disabled = false;
  }
}

$("#login-form").addEventListener("submit", async event => {
  event.preventDefault();
  try {
    const data = await api("/api/auth/login", { method: "POST", body: JSON.stringify({ email: $("#login-email").value, password: $("#login-password").value }) });
    state.csrf = data.csrf; await loadMe();
  } catch (error) { toast(error.message, true); }
});

$("#register-form").addEventListener("submit", async event => {
  event.preventDefault();
  try {
    const data = await api("/api/auth/register", { method: "POST", body: JSON.stringify({ email: $("#register-email").value, password: $("#register-password").value, display_name: $("#register-name").value }) });
    state.csrf = data.csrf; await loadMe();
  } catch (error) { toast(error.message, true); }
});

$$("[data-auth-tab]").forEach(button => button.onclick = () => {
  $$("[data-auth-tab]").forEach(item => item.classList.toggle("active", item === button));
  $("#login-form").classList.toggle("hidden", button.dataset.authTab !== "login");
  $("#register-form").classList.toggle("hidden", button.dataset.authTab !== "register");
});
$$("#main-nav button").forEach(button => button.onclick = () => navigate(button.dataset.route));
$("#account-settings").onclick = openAccountSettings;
$("#global-help").onclick = openMentor;
loadMe();
