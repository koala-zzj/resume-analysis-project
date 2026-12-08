"""Self-contained Chinese API console served at ``/`` and ``/docs``.

Swagger UI is English-only, so the project ships a small Chinese page instead:
service status, a submit form for the analyze endpoint, result links, and an
endpoint reference. It needs no CDN and works offline.
"""

from __future__ import annotations

from html import escape

from ..config import Settings

_TEMPLATE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>求职分析接口 · JobFit</title>
<style>
  :root {
    --bg: #f4f6fb; --card: #ffffff; --ink: #0f172a; --muted: #64748b;
    --line: #e2e8f0; --accent: #2563eb; --accent-dark: #1d4ed8;
    --ok: #047857; --warn: #b45309; --err: #b91c1c;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; background: var(--bg); color: var(--ink);
    font: 15px/1.65 "Segoe UI", "Microsoft YaHei", "PingFang SC", sans-serif;
  }
  .wrap { max-width: 1080px; margin: 0 auto; padding: 0 20px; }
  .hero {
    background: linear-gradient(135deg, #1e3a8a, #2563eb 55%, #0ea5e9);
    color: #fff; padding: 40px 0 34px;
  }
  .eyebrow { font-size: 12px; letter-spacing: .14em; text-transform: uppercase; opacity: .8; }
  h1 { margin: 6px 0 8px; font-size: 32px; line-height: 1.25; }
  .sub { margin: 0; max-width: 720px; opacity: .92; }
  .pills { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 18px; }
  .pill {
    background: rgba(255,255,255,.14); border: 1px solid rgba(255,255,255,.28);
    padding: 4px 10px; border-radius: 999px; font-size: 12.5px;
  }
  main { padding: 24px 0 40px; }
  .notice {
    background: #fff7ed; border: 1px solid #fed7aa; color: #9a3412;
    padding: 10px 14px; border-radius: 10px; margin-bottom: 16px; font-size: 13.5px;
  }
  .auth-card { margin-bottom: 18px; }
  .auth-row { display: flex; gap: 10px; }
  .auth-row input { flex: 1; margin-top: 0; }
  .auth-row button { white-space: nowrap; }
  .grid { display: grid; grid-template-columns: 1.35fr .65fr; gap: 18px; align-items: start; }
  .card {
    background: var(--card); border: 1px solid var(--line); border-radius: 14px;
    padding: 20px 22px; box-shadow: 0 8px 22px rgba(15,23,42,.04);
  }
  .card + .card { margin-top: 18px; }
  h2 { margin: 0 0 14px; font-size: 18px; }
  label { display: block; margin-bottom: 12px; font-size: 13.5px; color: #334155; }
  input, textarea {
    display: block; width: 100%; margin-top: 5px; padding: 9px 11px;
    border: 1px solid var(--line); border-radius: 9px; background: #fbfdff;
    font: inherit; color: var(--ink);
  }
  textarea { resize: vertical; }
  input:focus, textarea:focus { outline: 2px solid rgba(37,99,235,.25); border-color: var(--accent); }
  .split { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
  .actions { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; margin-top: 4px; }
  button {
    background: var(--accent); color: #fff; border: 0; border-radius: 9px;
    padding: 10px 20px; font: inherit; font-weight: 600; cursor: pointer;
  }
  button:hover { background: var(--accent-dark); }
  button:disabled { opacity: .6; cursor: wait; }
  button.ghost {
    background: #fff; color: var(--accent); border: 1px solid var(--accent);
    margin-top: 12px;
  }
  .hint { color: var(--muted); font-size: 12.5px; }
  .aside li { margin-bottom: 8px; }
  .muted { color: var(--muted); }
  .result-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
  .badge { padding: 3px 10px; border-radius: 999px; font-size: 12.5px; font-weight: 600; }
  .badge.ok { background: #d1fae5; color: var(--ok); }
  .badge.warn { background: #fef3c7; color: var(--warn); }
  .badge.err { background: #fee2e2; color: var(--err); }
  .score-line { font-size: 40px; font-weight: 700; color: var(--accent-dark); line-height: 1.1; margin-top: 10px; }
  .score-line small { font-size: 15px; color: var(--muted); font-weight: 500; margin-left: 4px; }
  .links { display: flex; gap: 12px; flex-wrap: wrap; margin-top: 6px; }
  .links a { color: var(--accent); text-decoration: none; font-weight: 600; }
  .links a:hover { text-decoration: underline; }
  .errors {
    margin: 12px 0 0; padding: 10px 12px; border-radius: 9px; background: #fef2f2;
    color: var(--err); white-space: pre-wrap; font: 12.5px/1.5 Consolas, monospace;
  }
  table { width: 100%; border-collapse: collapse; font-size: 13.5px; }
  th, td { text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--line); vertical-align: top; }
  th { color: var(--muted); font-weight: 600; background: #f8fafc; }
  code {
    background: #eef2ff; color: #1e40af; border-radius: 5px;
    padding: 1px 6px; font: 12.5px/1.5 Consolas, monospace;
  }
  footer { color: var(--muted); font-size: 12.5px; padding: 0 0 30px; }
  @media (max-width: 820px) {
    .grid, .split { grid-template-columns: 1fr; }
    h1 { font-size: 26px; }
  }
</style>
</head>
<body>
<header class="hero">
  <div class="wrap">
    <div class="eyebrow">求职助手 · 多智能体引擎</div>
    <h1>求职分析接口</h1>
    <p class="sub">上传简历、粘贴岗位描述，一次生成匹配评分、简历改写、面试提纲和质检报告。所有报告均为中文，可导出 Markdown 或 PDF。</p>
    <div class="pills">
      <span class="pill" id="pill-mode">模式：{{MODE_LABEL}}</span>
      <span class="pill" id="pill-llm">模型：{{LLM_LABEL}}</span>
      <span class="pill" id="pill-hitl">人工确认：—</span>
      <span class="pill" id="pill-rev">最多返工：—</span>
    </div>
  </div>
</header>

<main class="wrap">
  <div class="notice" id="demo-note"{{DEMO_ATTR}}>
    当前为离线演示站：使用内置示例数据，请勿上传真实简历；演示结果不代表真实评估。
  </div>

  <section class="card auth-card" id="auth-card" hidden>
    <h2>访问码</h2>
    <p class="muted">真实分析需要邀请码；每个访问码每天有额度。</p>
    <div class="auth-row">
      <input id="access-code" type="password" placeholder="输入访问码" autocomplete="off">
      <button id="save-code" type="button">保存</button>
    </div>
    <p id="auth-msg" class="muted"></p>
  </section>

  <div class="grid">
    <section class="card">
      <h2>快速分析</h2>
      <form id="analyze-form" action="{{API_PREFIX}}/analyze" method="post" enctype="multipart/form-data">
        <label>岗位描述
          <textarea name="jd_text" rows="6" placeholder="粘贴岗位职责、任职要求、技术栈…"></textarea>
        </label>
        <label>或岗位链接
          <input name="jd_url" type="url" placeholder="https://example.com/jobs/123">
        </label>
        <div class="split">
          <label>简历文件
            <input name="resume_file" type="file" accept=".pdf,.docx,.txt,.md">
          </label>
          <label>或粘贴简历文本
            <textarea name="resume_text" rows="5" placeholder="也可以直接粘贴简历文字…"></textarea>
          </label>
        </div>
        <div class="actions">
          <button id="submit-btn" type="submit">开始分析</button>
          <span class="hint">支持 PDF、Word（.docx）、txt、md；文件不超过 {{MAX_MB}} MB。</span>
        </div>
      </form>
    </section>

    <aside class="card aside">
      <h2>使用说明</h2>
      <ol>
        <li>填写岗位描述，或给出可公开访问的岗位链接。</li>
        <li>上传简历文件，或直接粘贴文本。</li>
        <li>点击“开始分析”，等待状态变为“已完成”。</li>
        <li>下载 PDF 或 Markdown，核对量化数据后再投递。</li>
      </ol>
      <p class="muted">离线模式使用内置示例数据，仅用于演示流程；真实模式会调用已配置的大模型。</p>
    </aside>
  </div>

  <section class="card" id="result" hidden>
    <div class="result-head">
      <h2>分析结果</h2>
      <span id="result-status" class="badge"></span>
    </div>
    <div class="score-line"><span id="result-score">—</span><small>/ 100</small></div>
    <p id="result-run" class="muted"></p>
    <div class="links" id="result-links"></div>
    <pre id="result-errors" class="errors" hidden></pre>
    <button id="approve-btn" class="ghost" type="button" hidden>确认并继续</button>
  </section>

  <section class="card">
    <h2>接口说明</h2>
    <table>
      <thead><tr><th>方法</th><th>路径</th><th>说明</th></tr></thead>
      <tbody>
        <tr><td><code>POST</code></td><td><code>{{API_PREFIX}}/analyze</code></td><td>提交岗位描述与简历，运行多智能体分析（表单上传）</td></tr>
        <tr><td><code>GET</code></td><td><code>{{API_PREFIX}}/runs</code></td><td>查看历史运行，支持 <code>limit</code> 参数</td></tr>
        <tr><td><code>GET</code></td><td><code>{{API_PREFIX}}/runs/{run_id}</code></td><td>查看单次运行的完整报告与执行轨迹</td></tr>
        <tr><td><code>POST</code></td><td><code>{{API_PREFIX}}/runs/{run_id}/approve</code></td><td>开启人工确认时，确认后继续执行</td></tr>
        <tr><td><code>GET</code></td><td><code>{{API_PREFIX}}/runs/{run_id}/markdown</code></td><td>在线查看 Markdown 报告</td></tr>
        <tr><td><code>GET</code></td><td><code>{{API_PREFIX}}/runs/{run_id}/export?fmt=md|pdf</code></td><td>导出 Markdown 或 PDF 报告</td></tr>
        <tr><td><code>GET</code></td><td><code>/health</code></td><td>健康检查：服务状态、模型配置、返工上限</td></tr>
      </tbody>
    </table>
  </section>
</main>

<footer class="wrap">
  由 JobFit 求职助手生成 · 量化数据均来自原始简历，请核对后再投递。
</footer>

<script>
  const API = "{{API_PREFIX}}";
  const STATUS = {
    completed: "已完成",
    needs_attention: "已交付（有遗留）",
    awaiting_approval: "等待确认",
    failed: "失败"
  };
  const $ = (id) => document.getElementById(id);
  let currentRunId = "";
  let accessCode = localStorage.getItem("jobfit_access_code") || "";
  let authRequired = false;

  function authHeaders() {
    return accessCode ? { "X-Access-Code": accessCode } : {};
  }

  async function loadAuth() {
    try {
      const response = await fetch(API + "/auth/status", { headers: authHeaders() });
      const status = await response.json();
      authRequired = Boolean(status.auth_required);
      $("auth-card").hidden = !authRequired;
      if (!authRequired) {
        return;
      }
      $("access-code").value = accessCode;
      $("auth-msg").textContent = status.valid
        ? "访问码有效，今日剩余 " + status.remaining + " 次"
        : "请输入访问码后开始分析";
    } catch (error) {
      // The demo does not require a code; leave the card hidden on failure.
    }
  }

  $("save-code").addEventListener("click", async () => {
    const code = $("access-code").value.trim();
    if (!code) {
      $("auth-msg").textContent = "请输入访问码";
      return;
    }
    try {
      const response = await fetch(API + "/auth/verify", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code: code })
      });
      const status = await response.json();
      if (!response.ok) {
        throw new Error(status.detail || "访问码无效");
      }
      accessCode = code;
      localStorage.setItem("jobfit_access_code", code);
      $("auth-msg").textContent = status.auth_required
        ? "访问码有效，今日剩余 " + status.remaining + " 次"
        : "当前为公开演示模式，无需访问码";
    } catch (error) {
      $("auth-msg").textContent = error.message;
    }
  });

  async function loadHealth() {
    try {
      const response = await fetch("/health");
      const health = await response.json();
      $("pill-mode").textContent = "模式：" + (health.offline ? "离线演示" : "真实模型");
      $("demo-note").hidden = !health.offline;
      $("pill-llm").textContent = "模型：" + (health.llm_configured ? "已配置" : "未配置");
      $("pill-hitl").textContent = "人工确认：" + (health.human_in_the_loop ? "开启" : "关闭");
      $("pill-rev").textContent = "最多返工：" + health.max_revisions + " 轮";
    } catch (error) {
      $("pill-mode").textContent = "服务状态：读取失败";
    }
  }

  function resultLink(runId, fmt, label) {
    return '<a href="#" data-run="' + encodeURIComponent(runId) +
      '" data-fmt="' + fmt + '">' + label + "</a>";
  }

  function bindDownloads() {
    document.querySelectorAll("#result-links a[data-run]").forEach((link) => {
      link.addEventListener("click", async (event) => {
        event.preventDefault();
        try {
          const response = await fetch(
            API + "/runs/" + link.dataset.run + "/export?fmt=" + link.dataset.fmt,
            { headers: authHeaders() }
          );
          if (!response.ok) {
            const body = await response.json().catch(() => ({}));
            throw new Error(body.detail || "下载失败");
          }
          const blob = await response.blob();
          const url = URL.createObjectURL(blob);
          const anchor = document.createElement("a");
          anchor.href = url;
          anchor.download = link.dataset.run + "." + link.dataset.fmt;
          document.body.appendChild(anchor);
          anchor.click();
          anchor.remove();
          URL.revokeObjectURL(url);
        } catch (error) {
          renderError(error.message);
        }
      });
    });
  }

  function render(data) {
    const report = data.report || {};
    const match = report.match || {};
    const status = data.status || "failed";
    $("result").hidden = false;
    $("result-status").textContent = STATUS[status] || status;
    $("result-status").className = "badge " +
      (status === "completed" ? "ok" : status === "failed" ? "err" : "warn");
    $("result-score").textContent = (match.match_score === undefined || match.match_score === null)
      ? "—" : match.match_score;
    $("result-run").textContent = data.run_id ? "运行编号：" + data.run_id : "";
    $("result-links").innerHTML = data.run_id
      ? resultLink(data.run_id, "pdf", "下载 PDF 报告") + resultLink(data.run_id, "md", "查看 Markdown")
      : "";
    bindDownloads();
    if (authRequired) {
      loadAuth();
    }
    const errors = data.errors || report.errors || [];
    $("result-errors").hidden = errors.length === 0;
    $("result-errors").textContent = errors.join("\\n");
    $("approve-btn").hidden = status !== "awaiting_approval";
    $("result").scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  function renderError(message) {
    $("result").hidden = false;
    $("result-status").textContent = "请求失败";
    $("result-status").className = "badge err";
    $("result-score").textContent = "—";
    $("result-run").textContent = "";
    $("result-links").innerHTML = "";
    $("approve-btn").hidden = true;
    $("result-errors").hidden = false;
    $("result-errors").textContent = message;
  }

  $("analyze-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const button = $("submit-btn");
    const data = new FormData(form);
    const file = form.querySelector('input[name="resume_file"]').files[0];
    if (!file) {
      data.delete("resume_file");
    }
    button.disabled = true;
    button.textContent = "分析中…";
    try {
      const response = await fetch(API + "/analyze", {
        method: "POST",
        headers: authHeaders(),
        body: data
      });
      const body = await response.json();
      if (!response.ok) {
        if (response.status === 401 || response.status === 403) {
          $("auth-card").hidden = false;
        }
        throw new Error(body.detail || "请求失败，请检查输入");
      }
      currentRunId = body.run_id || "";
      render(body);
    } catch (error) {
      renderError(error.message);
    } finally {
      button.disabled = false;
      button.textContent = "开始分析";
    }
  });

  $("approve-btn").addEventListener("click", async () => {
    if (!currentRunId) { return; }
    const button = $("approve-btn");
    button.disabled = true;
    button.textContent = "继续中…";
    try {
      const response = await fetch(API + "/runs/" + encodeURIComponent(currentRunId) + "/approve", {
        method: "POST",
        headers: authHeaders()
      });
      const body = await response.json();
      if (!response.ok) {
        throw new Error(body.detail || "确认失败");
      }
      render(body);
    } catch (error) {
      renderError(error.message);
    } finally {
      button.disabled = false;
      button.textContent = "确认并继续";
    }
  });

  loadAuth();
  loadHealth();
</script>
</body>
</html>
"""


def render_docs_html(settings: Settings) -> str:
    """Render the Chinese console with the current settings baked in."""
    max_mb = max(1, round(settings.max_pdf_bytes / (1024 * 1024)))
    prefix = settings.api_prefix.rstrip("/") or "/api/v1"
    return (
        _TEMPLATE.replace("{{APP_NAME}}", escape(settings.app_name))
        .replace("{{API_PREFIX}}", prefix)
        .replace("{{MAX_MB}}", str(max_mb))
        .replace("{{DEMO_ATTR}}", "" if settings.offline else " hidden")
        .replace("{{MODE_LABEL}}", "离线演示" if settings.offline else "读取中…")
        .replace(
            "{{LLM_LABEL}}",
            "未配置" if settings.offline else "读取中…",
        )
    )