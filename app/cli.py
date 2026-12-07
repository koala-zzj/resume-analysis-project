"""Command line interface.

Examples
--------
    # 不需要 API key，跑通完整多智能体流程（含一次返工）
    python -m app.cli demo

    # 真实调用 DeepSeek
    python -m app.cli analyze --jd samples/sample_jd.txt --resume samples/sample_resume.pdf

    # 启动 API
    python -m app.cli serve --port 8000
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

from .config import PROJECT_ROOT, Settings
from .service import AnalyzeRequest, JobAssistantService
from .tools.docx import extract_docx_text


def _read_text(path: Path) -> str:
    data = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="ignore")


def _build_settings(args: argparse.Namespace) -> Settings:
    settings = Settings.from_env()
    overrides: dict = {}
    if getattr(args, "offline", False):
        overrides["offline"] = True
    if getattr(args, "max_revisions", None) is not None:
        overrides["max_revisions"] = args.max_revisions
    if getattr(args, "out", None):
        overrides["export_dir"] = Path(args.out)
    return replace(settings, **overrides) if overrides else settings


def _save_exports(service: JobAssistantService, result, export_dir: Path) -> list[Path]:
    export_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []

    md_path = export_dir / f"{result.run_id}.md"
    md_path.write_text(result.markdown, encoding="utf-8")
    saved.append(md_path)

    json_path = export_dir / f"{result.run_id}.json"
    json_path.write_text(
        json.dumps(result.to_dict(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    saved.append(json_path)

    if result.report is not None and result.report.match:
        try:
            pdf_bytes = service.export_pdf(result.run_id)
            pdf_path = export_dir / f"{result.run_id}.pdf"
            pdf_path.write_bytes(pdf_bytes)
            saved.append(pdf_path)
        except Exception as exc:  # pragma: no cover - font/disk dependent
            print(f"[warn] PDF 导出失败：{exc}", file=sys.stderr)

    return saved


def _cmd_analyze(args: argparse.Namespace) -> int:
    settings = _build_settings(args)
    service = JobAssistantService(settings)

    try:
        jd_text = _read_text(Path(args.jd)) if args.jd else ""
        resume_path = Path(args.resume)
        if not resume_path.exists():
            print(f"[error] 简历文件不存在：{resume_path}", file=sys.stderr)
            return 2

        pdf_bytes: bytes | None = None
        resume_text = ""
        if resume_path.suffix.lower() == ".pdf":
            pdf_bytes = resume_path.read_bytes()
        elif resume_path.suffix.lower() == ".docx":
            resume_text = extract_docx_text(resume_path.read_bytes())
        else:
            resume_text = _read_text(resume_path)

        result = service.analyze(
            AnalyzeRequest(
                jd_text=jd_text,
                jd_url=args.jd_url or "",
                resume_text=resume_text,
                resume_pdf=pdf_bytes,
            )
        )
    except Exception as exc:  # noqa: BLE001 - CLI boundary
        print(f"[error] {type(exc).__name__}: {exc}", file=sys.stderr)
        service.close()
        return 1

    if args.json:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(result.markdown)

    saved = _save_exports(service, result, settings.export_dir)
    print("\n已保存：", file=sys.stderr)
    for path in saved:
        print(f"  - {path}", file=sys.stderr)
    if result.status == "awaiting_approval":
        print(
            f"\n运行 {result.run_id} 正在等待人工确认；"
            f"调用 POST /api/v1/runs/{result.run_id}/approve 继续。",
            file=sys.stderr,
        )

    service.close()
    return 0 if result.status != "failed" else 1


def _cmd_demo(args: argparse.Namespace) -> int:
    args.jd = str(PROJECT_ROOT / "samples" / "sample_jd.txt")
    args.resume = str(PROJECT_ROOT / "samples" / "sample_resume.md")
    args.jd_url = ""
    args.offline = True
    args.json = getattr(args, "json", False)
    print("离线演示：使用固定 LLM 响应，完整走一遍 supervisor 调度与质检返工。\n")
    return _cmd_analyze(args)


def _cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        log_level=args.log_level,
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="jobfit",
        description="JobFit Agent：LangGraph 多智能体求职助手",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    analyze = sub.add_parser("analyze", help="分析一份简历与 JD")
    analyze.add_argument("--jd", help="JD 文本文件路径")
    analyze.add_argument("--jd-url", help="JD 网页链接（与 --jd 二选一）")
    analyze.add_argument("--resume", required=True, help="简历 PDF / docx / txt / md 路径")
    analyze.add_argument("--out", help="导出目录，默认 exports/")
    analyze.add_argument("--offline", action="store_true", help="使用固定响应，不调用 LLM")
    analyze.add_argument("--max-revisions", type=int, help="最大返工轮数，默认 2")
    analyze.add_argument("--json", action="store_true", help="输出完整 JSON")
    analyze.set_defaults(func=_cmd_analyze)

    demo = sub.add_parser("demo", help="离线跑通示例（无需 API key）")
    demo.add_argument("--out", help="导出目录")
    demo.add_argument("--json", action="store_true", help="输出完整 JSON")
    demo.set_defaults(func=_cmd_demo)

    serve = sub.add_parser("serve", help="启动 FastAPI 服务")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--reload", action="store_true")
    serve.add_argument("--log-level", default="info")
    serve.set_defaults(func=_cmd_serve)

    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:  # pragma: no cover - non-standard streams
            pass

    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())