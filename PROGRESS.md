# 项目进度快照

更新时间：2026-12-07 11:40（UTC+8）

## 当前状态

- 项目位置：`C:\Users\35525\Documents\deepseek-harness\default-workspace\job-assistant`
- 代码已完成并通过 **41 个离线测试**
- 离线端到端演示已验证：匹配度 74/100、返工 1 轮、PDF 正常
- **真实模型闭环已打通**：DeepSeek 余额 ¥10，最近一次真实分析 `run_cb111ded3d57` 返回 67/100、返工 1 轮、质检通过、5 页 PDF
- API 服务运行在 http://127.0.0.1:8000（真实模式，`offline=false`）

## 已完成

| 模块 | 说明 |
| --- | --- |
| LangGraph 状态图 | Supervisor + 5 个 Worker，条件路由，最多 2 轮返工 |
| 数据契约 | Pydantic v2：JD、简历、匹配、优化稿、质检、最终报告 |
| LLM 客户端 | OpenAI 兼容、JSON Mode、结构校验修复循环、离线 ScriptedLLM |
| 质检规则 | 关键词遗漏、编造数字、无量化、弱动词、ATS 格式 |
| 工具 | PDF 解析、URL 抓取（SSRF 防护） |
| 存储/导出 | SQLite、Markdown、中文 PDF（ReportLab） |
| 接口/入口 | FastAPI、CLI、可选 Streamlit |
| 测试 | 路由、规则、图执行、LLM HTTP 客户端、API、导出 |

其他已完成项：

- 根路径 `/` 直接打开中文控制台，`/docs` 同页；不再跳转 Swagger
- 中文控制台内置“快速分析”表单，可直接上传简历、填 JD、下载 PDF
- 简历支持 PDF / docx / txt / md；图片和旧版 .doc 会返回明确中文提示
- 已加 MIT LICENSE、SECURITY、Dockerfile、Render Blueprint、GitHub Actions CI
- 真实分析支持邀请码 `ACCESS_CODES` + 每日 `DAILY_QUOTA`，运行按访问码隔离
- 离线公开演示支持 `DEMO_RATE_LIMIT` 每 IP 限流，默认无密钥
- 失败任务不会卡在人工确认，自动 finalize
- `.env` 支持 UTF-8 / GBK 编码（记事本保存也能读）
- `scripts/set_key.py`：隐藏输入写入 key
- `scripts/check_balance.py`：打印生效 key 指纹并查询余额
- 技能列表跨 `matched/partial/missing` 去重，优先级 `missing > partial > matched`
- 报告状态、质检类别、严重度、面试提纲字段全部中文；技术专有名词保留
- 导出/详情接口按当前渲染器重渲染历史运行，旧报告也能用上中文标签
- 示例文件：`samples/sample_jd.txt`、`samples/sample_resume.md`、`samples/sample_resume.pdf`
- 离线示例报告：`exports/run_a1cac3b46273.md/.json/.pdf`
- 真实示例报告：`exports/run_cb111ded3d57.md/.pdf`、`exports/run_7c542044a829.md/.pdf`

## 真实模型与余额

当前 key 尾号 `c8ff`，DeepSeek 余额 ¥10，真实调用正常。更换 key / 服务商时：

```powershell
# 覆盖 .env 里的 key（隐藏输入）
.\.venv\Scripts\python scripts\set_key.py

# 查看生效 key（只显示指纹）和余额
.\.venv\Scripts\python scripts\check_balance.py
```

换其他 OpenAI 兼容服务时改 `.env`：

```ini
LLM_API_KEY=...
LLM_BASE_URL=...
LLM_MODEL=...
OFFLINE=false
```

## 继续开发时的命令

```powershell
cd C:\Users\35525\Documents\deepseek-harness\default-workspace\job-assistant

# 重启 API（真实模式）
.\.venv\Scripts\python -m app.cli serve --host 127.0.0.1 --port 8000

# 跑测试
.\.venv\Scripts\python -m pytest

# 命令行分析
.\.venv\Scripts\python -m app.cli analyze --jd samples\sample_jd.txt --resume samples\sample_resume.pdf

# 离线演示（不消耗额度）
.\.venv\Scripts\python -m app.cli demo --offline
```

健康检查应为：

```json
{"status":"ok","offline":false,"llm_configured":true,...}
```

## 版本管理

已在项目内初始化 Git 仓库，检查点用 `git log --oneline` 查看。

`.env`、`.venv/`、`exports/`、SQLite 数据库均在 `.gitignore` 中，密钥不会进入提交。

```powershell
git log --oneline
git status --short
```

## 已知限制

- 真实分析单次约 45-60 秒，会消耗 DeepSeek 额度（每次约 5 次结构化调用）
- 质检仍会有少量噪声：可能出现“一致，无矛盾”这类非问题告警，以及弱动词/无量化提示
- Streamlit UI 依赖未安装（`pip install -e ".[ui]"` 后可用）
- 内存检查点只适合单进程；多实例需要换持久化 checkpointer
- 网页抓取只做基础 SSRF 防护，生产环境应加 DNS 固定/出网代理