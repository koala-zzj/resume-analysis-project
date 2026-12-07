"""Application service: input preparation, graph execution, persistence, HITL.

The graph itself knows nothing about PDFs, URLs, FastAPI or SQLite. This layer
owns that, which keeps ``build_graph`` trivially testable and lets the CLI and
the API share exactly the same behaviour.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from .config import Settings
from .demo import demo_script
from .export.markdown import report_to_markdown
from .export.pdf import report_to_pdf_bytes
from .graph import DEFAULT_RECURSION_LIMIT, build_graph, memory_checkpointer
from .llm import LLMClient, OpenAICompatibleLLM, ScriptedLLM
from .nodes.common import GraphDeps
from .report import build_report
from .schemas import FinalReport
from .state import new_state
from .storage import RunStore, SQLiteRunStore
from .tools.pdf import extract_pdf_text
from .tools.web import fetch_page_text

log = logging.getLogger(__name__)


@dataclass(slots=True)
class AnalyzeRequest:
    jd_text: str = ""
    jd_url: str = ""
    resume_text: str = ""
    resume_pdf: bytes | None = None
    run_id: str | None = None
    owner: str = ""


@dataclass(slots=True)
class AnalysisResult:
    run_id: str
    status: str
    report: FinalReport | None
    markdown: str
    errors: list[str] = field(default_factory=list)
    trace: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "status": self.status,
            "report": self.report.to_dict() if self.report else None,
            "markdown": self.markdown,
            "errors": self.errors,
            "trace": self.trace,
        }


def build_llm(settings: Settings) -> LLMClient:
    if settings.offline:
        return ScriptedLLM(demo_script())
    if not settings.has_llm_credentials:
        raise RuntimeError(
            "未配置 LLM_API_KEY / DEEPSEEK_API_KEY。"
            "请复制 .env.example 为 .env 并填写密钥，或设置 OFFLINE=true 运行离线演示。"
        )
    return OpenAICompatibleLLM(
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        model=settings.llm_model,
        temperature=settings.llm_temperature,
        timeout_s=settings.llm_timeout_s,
        max_repairs=settings.llm_max_repairs,
    )


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class JobAssistantService:
    def __init__(
        self,
        settings: Settings,
        *,
        llm: LLMClient | None = None,
        store: RunStore | None = None,
    ) -> None:
        settings.ensure_dirs()
        self.settings = settings
        self.llm = llm or build_llm(settings)
        self.store = store or SQLiteRunStore(settings.database_path)
        self.checkpointer = memory_checkpointer()
        self.graph = build_graph(
            GraphDeps(llm=self.llm, max_revisions=settings.max_revisions),
            checkpointer=self.checkpointer,
            human_in_the_loop=settings.human_in_the_loop,
        )

    # ------------------------------------------------------------------ #
    # helpers
    # ------------------------------------------------------------------ #
    def _config(self, run_id: str) -> dict[str, Any]:
        return {
            "configurable": {"thread_id": run_id},
            "recursion_limit": DEFAULT_RECURSION_LIMIT,
        }

    def _prepare(self, request: AnalyzeRequest) -> tuple[str, str]:
        jd_text = request.jd_text.strip()
        if not jd_text and request.jd_url.strip():
            jd_text = fetch_page_text(
                request.jd_url.strip(),
                max_bytes=self.settings.max_url_bytes,
            )
        if not jd_text:
            raise ValueError("必须提供 JD 文本或 JD 链接")

        resume_text = request.resume_text.strip()
        if not resume_text and request.resume_pdf:
            resume_text = extract_pdf_text(request.resume_pdf)
        if not resume_text:
            raise ValueError("必须提供简历 PDF 或简历文本")
        return jd_text, resume_text

    def _invoke(self, state: dict[str, Any], run_id: str) -> dict[str, Any]:
        try:
            return self.graph.invoke(state, self._config(run_id))
        except Exception as exc:  # noqa: BLE001 - graph failure becomes a result
            log.exception("graph invocation failed for %s", run_id)
            return {
                **state,
                "status": "failed",
                "errors": [f"graph: {type(exc).__name__}: {exc}"],
                "trace": list(state.get("trace") or []),
            }

    def _is_interrupted(self, run_id: str) -> bool:
        try:
            return bool(self.graph.get_state(self._config(run_id)).next)
        except Exception:  # pragma: no cover - checkpointer edge case
            return False

    def _assemble(self, run_id: str, result: dict[str, Any]) -> AnalysisResult:
        final_output = result.get("final_output")
        errors = [str(item) for item in (result.get("errors") or [])]
        trace = list(result.get("trace") or [])

        if final_output:
            report = FinalReport.model_validate(final_output)
            status = report.status
        elif self._is_interrupted(run_id):
            report = build_report(result, status="awaiting_approval")
            status = "awaiting_approval"
        else:
            report = build_report(result)
            status = report.status

        return AnalysisResult(
            run_id=run_id,
            status=status,
            report=report,
            markdown=report_to_markdown(report),
            errors=errors or report.errors,
            trace=trace,
        )

    def _persist(self, analysis: AnalysisResult, owner: str | None = None) -> None:
        existing = self.store.get(analysis.run_id)
        if owner is None:
            owner = str((existing or {}).get("owner") or "")
        self.store.save(
            {
                "run_id": analysis.run_id,
                "status": analysis.status,
                "job_title": analysis.report.job_title if analysis.report else "",
                "score": analysis.report.match_score if analysis.report else 0,
                "owner": owner,
                "created_at": os_created_at(existing),
                "payload": analysis.to_dict(),
            }
        )

    # ------------------------------------------------------------------ #
    # public API
    # ------------------------------------------------------------------ #
    def analyze(self, request: AnalyzeRequest) -> AnalysisResult:
        jd_text, resume_text = self._prepare(request)
        run_id = (request.run_id or "").strip() or f"run_{uuid.uuid4().hex[:12]}"

        state = new_state(
            run_id=run_id,
            job_description=jd_text,
            resume_text=resume_text,
            max_revisions=self.settings.max_revisions,
        )
        result = self._invoke(state, run_id)
        # A failed run must not wait for a human: resume straight to finalize so
        # the caller receives an error report instead of an approval prompt.
        if result.get("status") == "failed" and self._is_interrupted(run_id):
            result = self.graph.invoke(None, self._config(run_id)) or result

        analysis = self._assemble(run_id, result)
        self._persist(analysis, owner=request.owner)
        return analysis

    def approve(self, run_id: str, owner: str | None = None) -> AnalysisResult:
        """Resume an interrupted run after human approval."""
        record = self.store.get(run_id)
        if owner is not None and record is not None and record.get("owner") != owner:
            raise KeyError(f"找不到运行 {run_id}")
        try:
            snapshot = self.graph.get_state(self._config(run_id))
        except Exception as exc:  # pragma: no cover
            raise KeyError(f"找不到运行 {run_id}") from exc

        if not snapshot.values:
            raise KeyError(f"找不到运行 {run_id}")

        if not snapshot.next:
            if record:
                return self._result_from_record(record)
            raise ValueError(f"运行 {run_id} 不在等待确认状态")

        result = self.graph.invoke(None, self._config(run_id)) or dict(snapshot.values)
        analysis = self._assemble(run_id, result)
        self._persist(
            analysis, owner=str((record or {}).get("owner") or (owner or ""))
        )
        return analysis

    def get_run(self, run_id: str, owner: str | None = None) -> dict[str, Any] | None:
        record = self.store.get(run_id)
        if not record:
            return None
        if owner is not None and record.get("owner") != owner:
            return None
        payload = record.get("payload") or {}
        report = payload.get("report")
        if report:
            # Keep detail views consistent with the current renderer instead of
            # showing markdown produced by an older version.
            payload["markdown"] = report_to_markdown(FinalReport.model_validate(report))
        return record

    def list_runs(
        self, limit: int = 20, owner: str | None = None
    ) -> list[dict[str, Any]]:
        return self.store.list_runs(limit, owner=owner)

    def count_runs_today(self, owner: str) -> int:
        start = datetime.now(timezone.utc).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        return self.store.count_runs(owner, start.isoformat(timespec="seconds"))

    def remaining_quota(self, owner: str) -> int | None:
        if not self.settings.require_access_code:
            return None
        return max(0, self.settings.daily_quota - self.count_runs_today(owner))

    def export_markdown(self, run_id: str, owner: str | None = None) -> str:
        record = self.get_run(run_id, owner=owner)
        if not record:
            raise KeyError(f"找不到运行 {run_id}")
        payload = record.get("payload") or {}
        report = payload.get("report")
        if report:
            # Re-render instead of returning the stored markdown so label and
            # formatting fixes apply to runs produced by older versions.
            return report_to_markdown(FinalReport.model_validate(report))
        if payload.get("markdown"):
            return str(payload["markdown"])
        raise ValueError("该运行没有可导出的报告")

    def export_pdf(self, run_id: str, owner: str | None = None) -> bytes:
        record = self.get_run(run_id, owner=owner)
        if not record:
            raise KeyError(f"找不到运行 {run_id}")
        report = (record.get("payload") or {}).get("report")
        if not report:
            raise ValueError("该运行没有可导出的报告")
        return report_to_pdf_bytes(FinalReport.model_validate(report))

    # ------------------------------------------------------------------ #
    def _result_from_record(self, record: dict[str, Any]) -> AnalysisResult:
        payload = record.get("payload") or {}
        report = payload.get("report")
        report_obj = FinalReport.model_validate(report) if report else None
        return AnalysisResult(
            run_id=record["run_id"],
            status=record.get("status", "unknown"),
            report=report_obj,
            markdown=(
                report_to_markdown(report_obj)
                if report_obj
                else str(payload.get("markdown") or "")
            ),
            errors=list(payload.get("errors") or []),
            trace=list(payload.get("trace") or []),
        )

    def close(self) -> None:
        closer = getattr(self.llm, "close", None)
        if callable(closer):
            closer()
        self.store.close()


def os_created_at(existing: dict[str, Any] | None) -> str:
    if existing and existing.get("created_at"):
        return str(existing["created_at"])
    return _utc_now()