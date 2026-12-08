# 项目进度快照

更新时间：2026-12-08 12:20（UTC+8）

## 当前状态

- 项目位置：`C:\Users\35525\Documents\deepseek-harness\default-workspace\job-assistant`
- 代码已完成并通过 **41 个离线测试**
- 离线端到端演示已验证：匹配度 74/100、返工 1 轮、PDF 正常
- **真实模型闭环已打通**：DeepSeek 余额可用，真实分析 `run_cb111ded3d57` 返回 67/100、返工 1 轮、质检通过、5 页 PDF
- **GitHub 仓库已推送**：https://github.com/koala-zzj/resume-analysis-project
- **临时公网演示**：localhost.run 隧道（域名会轮换，以 SSH 输出为准；当前示例
  https://a0d3bd46d56615.app.lhr.life）
  - 离线模式、无密钥、无访问码、每 IP 每小时 20 次
  - 隧道进程停止即失效；Render 在当前网络不可达，持久部署建议 Zeabur/Railway
- 持久公网部署仍待 GitHub/Render 或 VPS 账号（配置已就绪）

## 运行中的服务

| 地址 | 模式 | 访问控制 | 数据 |
| --- | --- | --- | --- |
| https://a0d3bd46d56615.app.lhr.life（会轮换，以 SSH 输出为准） | 公网 + 离线 | 无访问码，20 次/IP/小时 | 本机 `data/demo.sqlite3` |
| http://127.0.0.1:8000 | 真实模型 | 当前无访问码，仅限本机 | `data/runs.sqlite3` |
| http://127.0.0.1:8001 | 离线 + 邀请码 | `demo-code-123` / `demo-code-456`，每码每天 2 次 | `data/demo_auth.sqlite3` |
| http://127.0.0.1:8002 | 离线演示（隧道源站） | 无访问码，20 次/IP/小时 | `data/demo.sqlite3` |

8000 在设置 `ACCESS_CODES` 之前**不要映射到公网**。公网隧道停止后，重新执行：

```powershell
ssh -T -R 80:localhost:8002 nokey@localhost.run
```

会得到一个新的 `*.lhr.life` 地址。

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
- 中文控制台带访问码输入框、剩余额度显示、带鉴权的 PDF/Markdown 下载
- SQLite 自动迁移 `owner` 字段，旧数据库无需重建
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

## 公网部署（下一步）

已准备 `Dockerfile`、`docker-compose.demo.yml`、`render.yaml`、`.github/workflows/ci.yml`。

推荐流程：

1. GitHub 新建空仓库，`git remote add origin ...` 后 `git push -u origin main`；
2. Render → New → Blueprint → 选择仓库，按 `render.yaml` 创建离线演示；
3. 真实分析另建服务，配置 `OFFLINE=false`、`LLM_API_KEY`、`ACCESS_CODES`、`DAILY_QUOTA`、`CORS_ORIGINS`。

本地容器方式：

```powershell
docker compose -f docker-compose.demo.yml up --build
# http://127.0.0.1:8080
```

## 版本管理

最新检查点：`8788887 feat: open-source deploy assets and invite-code access control`

`.env`、`.venv/`、`exports/`、`data/*.sqlite3` 均在 `.gitignore` 中，密钥不会进入提交。

```powershell
git log --oneline
git status --short
```

## 已知限制

- 公网演示站是 localhost.run 临时隧道，域名会轮换；持久部署仍需 GitHub/Render 或 VPS 账号
- 真实分析单次约 45-60 秒，会消耗 DeepSeek 额度（每次约 5 次结构化调用）
- 质检仍会有少量噪声：可能出现“一致，无矛盾”这类非问题告警，以及弱动词/无量化提示
- Streamlit UI 依赖未安装（`pip install -e ".[ui]"` 后可用）
- 内存检查点只适合单进程；多实例需要换持久化 checkpointer
- 网页抓取只做基础 SSRF 防护，生产环境应加 DNS 固定/出网代理