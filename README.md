# JobFit Agent · 求职助手多智能体（LangGraph）

输入一份简历（PDF / 文本）和一份目标岗位 JD（文本 / 链接），输出：

- 岗位匹配度评分（0–100，四维加权）
- 匹配技能 / 缺失技能 / 差距分析
- 改写后的简历 bullet + 个人简介 + 求职信
- 高频面试题 + STAR 回答提纲
- 可导出的 Markdown / PDF 报告

核心是一个 **Supervisor 模式的 LangGraph 状态图**：主管节点决定下一个专职 Agent，子 Agent 把结构化结果写回共享状态，质检不通过时带着修改意见回到写作 Agent，最多返工 2 轮，超限强制交付并标记 `needs_attention`。

---

## 1. 架构

```mermaid
flowchart TD
    U[输入: 简历 PDF/文本 + JD 文本/链接] --> S[Supervisor 主管节点]
    S -->|缺 JD 画像| J[parse_jd]
    S -->|缺简历画像| R[parse_resume]
    S -->|缺评分| M[match]
    S -->|缺优化稿| O[optimize]
    S -->|待审核| V[review]
    S -->|通过 / 超限| F[finalize]
    J & R & M & O & V --> S
    F --> E[Markdown / PDF / SQLite / API]
```

| 节点 | 职责 | 输出（Pydantic） |
|---|---|---|
| `parse_jd` | 提取必备/加分技能、职责、ATS 关键词 | `JDProfile` |
| `parse_resume` | 抽取教育、经历、项目、技能 | `ResumeProfile` |
| `match` | 四维评分 + 技能对照 + 差距 | `MatchResult` |
| `optimize` | 改写 bullet、求职信、面试 STAR | `OptimizedResume` |
| `review` | 规则引擎 + LLM 语义质检，输出 pass/revise | `ReviewFeedback` |
| `finalize` | 冻结为最终报告 | `FinalReport` |

主管节点的路由是**确定性纯函数**（`app/nodes/supervisor.py:decide_next`），而不是让 LLM 自由规划：这个任务的依赖顺序是固定的，LLM 规划只会增加延迟、成本和不确定性。确定性路由还让 `tests/test_routing.py` 可以不开图、不调模型就覆盖全部状态迁移。

### 返工循环如何收敛

`optimize` 每次写入新稿时会把 `review_feedback` 置空，因此主管不会把旧结论套在新稿上：

```
optimize(v1) → review(revise) → optimize(v2, 清空审核) → review(pass) → finalize
```

`revision_count` 只在“带着上一轮审核意见重写”时 +1，达到 `MAX_REVISIONS` 后主管强制路由到 `finalize`，报告状态为 `needs_attention`，避免无限循环。

---

## 2. 目录结构

```text
job-assistant/
├── app/
│   ├── main.py                  # FastAPI app factory + /health
│   ├── cli.py                   # python -m app.cli demo|analyze|serve
│   ├── service.py               # 输入准备、图执行、持久化、人工确认
│   ├── graph.py                 # StateGraph 装配与编译（含 interrupt）
│   ├── state.py                 # AgentState（trace/errors 用 reducer 追加）
│   ├── schemas.py               # 所有 Agent 的 Pydantic 契约
│   ├── prompts.py               # 5 组 system prompt + user prompt 构造
│   ├── llm.py                   # OpenAI 兼容客户端 + JSON 修复循环 + 离线桩
│   ├── report.py                # 从 state 组装 FinalReport
│   ├── config.py                # 环境变量配置
│   ├── demo.py                  # 离线固定响应（故意留了一个夸大指标）
│   ├── api/routes.py            # /analyze /runs /export /approve
│   ├── nodes/
│   │   ├── supervisor.py        # 路由决策（纯函数）
│   │   ├── parse_jd.py
│   │   ├── parse_resume.py
│   │   ├── match.py
│   │   ├── optimize.py
│   │   ├── review.py
│   │   ├── finalize.py
│   │   └── common.py            # GraphDeps + 统一 trace/错误边界
│   ├── review/rules.py          # 关键词覆盖、编造数字、量化、ATS 规则
│   ├── tools/pdf.py             # pdfplumber 文本抽取
│   ├── tools/web.py             # JD 网页抓取（含 SSRF 防护）
│   ├── storage/sqlite.py        # 运行历史
│   └── export/                  # Markdown / ReportLab PDF
├── tests/                       # 41 个离线测试，无需 API key
├── samples/                     # 示例 JD / 简历
├── scripts/                     # 生成示例 PDF、批量评测
├── streamlit_app.py             # 可选 Web UI
├── pyproject.toml
└── .env.example
```

---

## 3. 快速开始

要求 Python 3.11+（开发验证于 3.13）。

```powershell
cd job-assistant
py -3.13 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
copy .env.example .env
# 编辑 .env，填入 LLM_API_KEY
```

### 3.1 不花钱先跑通全流程

```powershell
.\.venv\Scripts\python -m app.cli demo
```

使用 `app/demo.py` 的固定响应，完整经过 supervisor 调度、质检、返工、定稿，并在 `exports/` 下生成 `.md` / `.json` / `.pdf`。离线样例的第一版优化稿故意漏掉 Redis 并编造“QPS 提升 300%”，用来验证规则引擎的拦截能力。

### 3.2 真实分析

```powershell
.\.venv\Scripts\python -m app.cli analyze `
  --jd samples\sample_jd.txt `
  --resume samples\sample_resume.md
```

也可以 `--jd-url https://...` 抓取网页 JD；`--resume` 支持 `.pdf`、`.docx`、`.txt`、`.md`。

### 3.3 启动 API

```powershell
.\.venv\Scripts\python -m app.cli serve --port 8000
# 打开 http://127.0.0.1:8000/ ：中文控制台，可直接填表分析
# http://127.0.0.1:8000/docs 为同一页面
```

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/v1/analyze `
  -F "jd_text=高级后端工程师，要求 Python、FastAPI、Redis..." `
  -F "resume_file=@samples\sample_resume.pdf"
```

接口：

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/v1/analyze` | multipart：`jd_text` / `jd_url` / `resume_text` / `resume_file`（PDF、docx、txt、md） |
| GET | `/api/v1/runs` | 历史列表 |
| GET | `/api/v1/runs/{id}` | 单次运行详情（含 trace） |
| POST | `/api/v1/runs/{id}/approve` | 人工确认后继续（HITL） |
| GET | `/api/v1/runs/{id}/markdown` | 在线查看 Markdown |
| GET | `/api/v1/runs/{id}/export?fmt=pdf` | 下载 PDF |

### 3.4 可选 Web UI

```powershell
.\.venv\Scripts\python -m pip install -e ".[ui]"
.\.venv\Scripts\streamlit run streamlit_app.py
```

### 3.5 人工确认（Human-in-the-loop）

`.env` 中设置 `HUMAN_IN_THE_LOOP=true` 后，图会在 `finalize` 前中断：

```text
POST /analyze        -> status=awaiting_approval，返回预览稿
POST /runs/{id}/approve -> 继续 finalize，status=completed
```

实现方式是 `graph.compile(interrupt_before=["finalize"], checkpointer=MemorySaver())`。checkpoint 在内存中，进程重启后未确认的草稿会丢失；生产环境可换成 `langgraph-checkpoint-sqlite`。

---

## 4. 关键设计

### 4.1 结构化输出：JSON Mode + 校验 + 修复

不依赖特定厂商的 function calling。`llm.structured()` 把 Pydantic 的 JSON Schema 注入 system prompt，解析失败时把校验错误回喂给模型重试（默认 2 次），仍失败才抛 `LLMError`。任何 OpenAI 兼容网关（DeepSeek / 通义 / Moonshot / vLLM）都能用。

`ScriptedLLM` 实现同一协议，因此图、服务、API 的测试全部离线可跑。

### 4.2 质检是“规则 + LLM”混合，而不是纯 LLM

`app/review/rules.py` 负责机械可验证的部分：

| 检查 | 级别 | 说明 |
|---|---|---|
| 简历有依据的 JD 关键词被漏掉 | blocker | 可修复的表达问题，必须返工 |
| 出现简历中不存在的数字 | blocker | 编造指标，逐条比对数字集合 |
| 优化稿出现简历无依据的技能 | warning | 提示核实，不直接打回 |
| 简历本身缺少的 JD 要求 | warning | 能力缺口，不应靠写作掩盖 |
| bullet 无量化 / 弱动词开头 / 过长 / 第一人称 | warning | ATS 与可读性建议 |

LLM 只补充规则未覆盖的类别（语气、事实一致性等），避免同一问题在报告里出现两次，也避免模型幻觉出一个“缺失关键词”把正确的稿子打回。

### 4.3 防编造：数字白名单

改写 prompt 明确禁止新增数字；规则层再做一次兜底：抽取优化稿中的数字 token，与“简历原文 + 结构化经历”的数字集合比对，差集即视为编造。示例中 `300%` 会被直接拦截。

### 4.4 评分可复现

LLM 只给四个子分（40/30/20/10），总分在 `MatchResult` 的 validator 里重新求和并 clamp。模型算术错误不会污染最终分数，`tests/test_schemas.py` 覆盖了这一点。

### 4.5 工具层的两个安全点

- **SSRF**：`fetch_page_text` 只允许公网 http(s)，每一跳重定向都重新校验 DNS 解析结果，阻断 `127.0.0.1` / 内网 / 元数据地址。
- **PDF**：校验 `%PDF` 魔数，限制页数与文件大小；扫描件无文本层时返回明确错误，而不是把空字符串喂给模型。

### 4.6 trace 与可观测

每个节点通过 `guarded()` 统一写入 `trace`：节点名、状态、耗时、摘要。`GET /runs/{id}` 可直接看到完整链路，用于定位“哪一步慢 / 哪一步失败”。接入 LangSmith 只需在 `build_graph` 外层加 callback，不影响现有结构。

### 4.7 报告全中文

状态、质检类别/级别、面试提纲字段等机器枚举统一在 `app/labels.py` 映射为中文（如 `missing_keyword` → 关键词缺失、`blocker` → 阻塞）；LLM 散文里漏出的 `JD`、`blocker`、`bullet` 等词也会在渲染层清洗。Python、FastAPI、Kafka、QPS、P95 等技术专有名词保留原文，避免把检索关键词翻译坏。导出接口会按当前渲染器重新渲染历史运行，旧报告也能立即用上中文标签。

---

## 5. 配置

| 环境变量 | 默认值 | 说明 |
|---|---|---|
| `LLM_API_KEY` | 空 | 也兼容 `DEEPSEEK_API_KEY` |
| `LLM_BASE_URL` | `https://api.deepseek.com/v1` | 任意 OpenAI 兼容地址 |
| `LLM_MODEL` | `deepseek-chat` | |
| `LLM_MAX_REPAIRS` | 2 | JSON 校验失败后的修复轮数 |
| `MAX_REVISIONS` | 2 | 最大返工轮数 |
| `HUMAN_IN_THE_LOOP` | false | finalize 前暂停 |
| `OFFLINE` | false | 使用固定响应，无需 key |
| `DATABASE_PATH` | `data/runs.sqlite3` | |
| `EXPORT_DIR` | `exports` | |
| `ACCESS_CODES` | 空 | 逗号分隔的邀请码；为空表示不启用鉴权 |
| `DAILY_QUOTA` | 5 | 每个访问码每天的运行次数 |
| `DEMO_RATE_LIMIT` | 0 | 离线演示每 IP 每小时请求数；0 表示关闭 |
| `MAX_REQUEST_BYTES` | 15 MB | 请求体大小上限 |
| `CORS_ORIGINS` | `*` | 逗号分隔，生产环境应收紧 |

---

## 6. 测试

```powershell
.\.venv\Scripts\python -m pytest
```

覆盖：

- 路由状态机（含返工上限、失败收尾）
- 规则引擎（关键词遗漏、编造数字、缺口降级为 warning）
- 图级离线端到端（节点顺序、返工 1 次、强制交付）
- 服务层（持久化、Markdown/PDF 导出、HITL 恢复）
- API（multipart、历史、导出、错误码）
- 工具（PDF 抽取、HTML 清洗、SSRF 拦截）

> PDF 测试依赖 ReportLab + pdfplumber 生成并回读，验证的是“文本可抽取”而非中文排版效果。

---

## 7. 评测方法（用于简历量化）

准备 10–20 份真实 JD + 简历，人工标注：应匹配技能、合理分数区间。用 `scripts/evaluate.py` 批量运行并统计：

- **技能召回率**：`|predicted ∩ gold| / |gold|`
- **分数 MAE**：`mean(|predicted_score - human_score|)`
- **返工率**：`revision_count > 0` 的样本占比
- **平均耗时 / token**：来自 `trace` 与 `Usage`
- **基线对比**：单 Prompt 一次性生成 vs 多 Agent，比较人工采纳率与编造率

这说明多 Agent 的价值不在“更热闹”，而在**可拦截的失败模式**：遗漏关键词、编造指标、无量化。

---

## 8. 已知限制

- 扫描版 PDF 需要 OCR，当前直接报错。
- JD 链接只处理静态 HTML；SPA 页面建议粘贴文本。
- MemorySaver 不支持跨进程恢复，生产需持久化 checkpointer。
- 中文分词式关键词匹配对同义词的覆盖依赖 JD 解析阶段补充 `keywords`；规则层不做语义扩展。
- 面试题质量依赖模型与简历信息密度，STAR 中无数据时会明确标注“待补充真实数据”。

## 9. 后续可扩展

- 多版本简历对比（同一 JD 生成 3 版，人工选优）
- 按公司/岗位族维护关键词词典
- 接入 LangSmith / OpenTelemetry
- 面试模拟：根据 STAR 提纲追问
- 异步任务队列（长任务 + 进度推送）

---

## 10. 可直接写进简历的描述

> **求职助手多智能体系统（LangGraph）**  
> 基于 LangGraph Supervisor 模式实现 5 个专职 Agent（JD 解析、简历抽取、匹配评估、内容改写、质量审核），通过共享状态、确定性条件路由与最多 2 轮自审返工完成端到端求职分析。
>
> - 用 Pydantic 约束各 Agent 结构化输出，设计 JSON Mode + 校验修复循环，兼容 DeepSeek/通义等 OpenAI 协议网关
> - 质检采用规则引擎 + LLM 混合：数字白名单拦截编造指标，关键词覆盖检查拦截证据遗漏，返工率与匹配准确率可量化
> - 工程化：FastAPI + SQLite 运行历史、ReportLab 中文 PDF 导出、SSRF 防护的 JD 抓取、Human-in-the-loop 确认节点、离线固定响应测试
> - 41 个无需 API key 的测试覆盖路由、规则、图执行、LLM 客户端、API 与导出
> - 技术栈：Python、LangGraph、Pydantic、FastAPI、SQLite、ReportLab、DeepSeek API

---

## 11. 开源与公开部署

代码以 MIT 协议开源，见 [LICENSE](LICENSE) 与 [SECURITY.md](SECURITY.md)。

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/koala-zzj/resume-analysis-project)

### 11.1 公开演示（OFFLINE=true，无密钥）

本地一条命令：

```powershell
docker compose -f docker-compose.demo.yml up --build
# http://127.0.0.1:8080
```

云端：仓库推到 GitHub 后，在 Render 用 `render.yaml` 创建 Blueprint。演示实例只设置
`OFFLINE=true`、`DEMO_RATE_LIMIT`，**不要配置 LLM_API_KEY**。Render 免费实例没有持久磁盘，
运行历史会在重启后丢失；演示数据本身就是示例，可以接受。

没有云账号时，可以用临时隧道快速演示（域名会轮换，进程停止即失效）：

```powershell
.\.venv\Scripts\python -m app.cli serve --port 8002
ssh -T -R 80:localhost:8002 nokey@localhost.run
```

终端会输出一个 `https://*.lhr.life` 地址。仅适合临时演示，不要用它承载真实简历或真实模型。

如果 `render.com` 在当前网络不可达，可以改用 Zeabur 或 Railway（两者都能直接识别 Dockerfile）：

- Zeabur：GitHub 登录 → 新建项目 → Deploy from GitHub → 选仓库 → 变量
  `OFFLINE=true`、`DEMO_RATE_LIMIT=20`；
- Railway：New Project → Deploy from GitHub repo → 变量同上 → Generate Domain。

都不需要配置 `LLM_API_KEY`，部署的是纯离线演示。

### 11.2 真实分析（邀请码 + 每日配额）

```ini
OFFLINE=false
LLM_API_KEY=sk-...
ACCESS_CODES=随机长码1,随机长码2
DAILY_QUOTA=5
CORS_ORIGINS=https://your-domain.example
```

页面会自动出现“访问码”输入框；每个码每天最多 N 次，运行记录按码隔离。对外开放前仍需
HTTPS、反向代理、隐私政策和数据删除机制。

### 11.3 开源前检查

- [x] `LICENSE` 已添加（MIT）
- [x] `.env`、`data/`、`exports/` 未提交
- [x] 示例数据为虚构
- [ ] 密钥已轮换（如果曾出现在截图/日志）
- [x] CI 配置已添加（`.github/workflows/ci.yml`）