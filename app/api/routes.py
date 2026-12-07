"""HTTP API.

Endpoints are thin: parse the upload, call the service in a worker thread
(the LLM client is synchronous), map domain errors to status codes. Business
logic stays in ``JobAssistantService``.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from pydantic import BaseModel, Field

from ..config import Settings
from ..llm import LLMError
from ..service import AnalyzeRequest, JobAssistantService
from ..tools.docx import DocxExtractionError, extract_docx_text
from ..tools.pdf import PDFExtractionError
from ..tools.web import FetchError

router = APIRouter()

_IMAGE_MAGIC = (
    b"\x89PNG\r\n\x1a\n",
    b"\xff\xd8\xff",
    b"GIF87a",
    b"GIF89a",
    b"BM",
)
_OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


def _decode_resume_text(data: bytes) -> str:
    """Decode txt/md uploads; reject binary blobs that are not text."""
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            text = data.decode(encoding)
        except UnicodeDecodeError:
            continue
        sample = text[:4096]
        if "\x00" in sample:
            continue
        controls = sum(
            1 for char in sample if ord(char) < 32 and char not in "\n\r\t"
        )
        if controls <= max(2, len(sample) // 100):
            return text
    raise ValueError(
        "无法识别简历文件：本接口支持 PDF、Word（.docx）、txt、md；"
        "图片或旧版 .doc 请先转换，或直接粘贴简历文本"
    )


# --------------------------------------------------------------------------- #
# Response models (also drive the OpenAPI docs)
# --------------------------------------------------------------------------- #
class AnalyzeResponse(BaseModel):
    run_id: str
    status: str
    report: dict | None = None
    markdown: str = ""
    errors: list[str] = Field(default_factory=list)
    trace: list[dict] = Field(default_factory=list)


class RunSummary(BaseModel):
    run_id: str
    status: str
    job_title: str | None = None
    score: int | None = None
    created_at: str | None = None
    updated_at: str | None = None


def get_service(request: Request) -> JobAssistantService:
    service = getattr(request.app.state, "service", None)
    if service is None:
        try:
            service = JobAssistantService(Settings.from_env())
        except Exception as exc:  # noqa: BLE001 - configuration surface
            raise HTTPException(status_code=503, detail=f"服务未就绪：{exc}") from exc
        request.app.state.service = service
    return service


# --------------------------------------------------------------------------- #
# Analysis
# --------------------------------------------------------------------------- #
@router.post(
    "/analyze",
    response_model=AnalyzeResponse,
    tags=["分析"],
    summary="提交岗位描述与简历并运行分析",
)
async def analyze(
    request: Request,
    jd_text: str = Form(default="", description="岗位描述原文"),
    jd_url: str = Form(default="", description="岗位描述网页链接，与原文二选一"),
    resume_text: str = Form(default="", description="简历文本，二选一"),
    resume_file: UploadFile | None = File(default=None, description="简历 PDF 或 txt/md"),
) -> AnalyzeResponse:
    service = get_service(request)

    pdf_bytes: bytes | None = None
    text_from_file = ""
    if resume_file is not None:
        data = await resume_file.read()
        if not data:
            raise HTTPException(status_code=400, detail="上传的简历文件为空")
        filename = (resume_file.filename or "").lower()
        if filename.endswith(".pdf") or data.startswith(b"%PDF"):
            if len(data) > service.settings.max_pdf_bytes:
                raise HTTPException(status_code=413, detail="PDF 超过大小限制")
            pdf_bytes = data
        elif data.startswith(b"PK\x03\x04"):
            try:
                text_from_file = extract_docx_text(data)
            except DocxExtractionError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
        elif data.startswith(_OLE_MAGIC):
            raise HTTPException(
                status_code=400,
                detail="旧版 .doc 不支持，请另存为 .docx 或 PDF",
            )
        elif data.startswith(_IMAGE_MAGIC):
            raise HTTPException(
                status_code=400,
                detail="不支持图片简历，请上传 PDF、Word（.docx）或直接粘贴文本",
            )
        else:
            try:
                text_from_file = _decode_resume_text(data)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not (resume_text.strip() or text_from_file.strip() or pdf_bytes):
        raise HTTPException(status_code=400, detail="请上传简历 PDF 或粘贴简历文本")

    payload = AnalyzeRequest(
        jd_text=jd_text,
        jd_url=jd_url,
        resume_text=resume_text or text_from_file,
        resume_pdf=pdf_bytes,
    )

    try:
        result = await run_in_threadpool(service.analyze, payload)
    except (ValueError, PDFExtractionError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FetchError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return AnalyzeResponse(**result.to_dict())


# --------------------------------------------------------------------------- #
# History
# --------------------------------------------------------------------------- #
@router.get("/runs", response_model=list[RunSummary], tags=["历史"], summary="查看历史运行")
def list_runs(
    request: Request,
    limit: int = Query(default=20, ge=1, le=100),
) -> list[RunSummary]:
    service = get_service(request)
    return [
        RunSummary(
            run_id=record["run_id"],
            status=record["status"],
            job_title=record.get("job_title"),
            score=record.get("score"),
            created_at=record.get("created_at"),
            updated_at=record.get("updated_at"),
        )
        for record in service.list_runs(limit)
    ]


@router.get("/runs/{run_id}", tags=["历史"], summary="查看单次运行详情")
def get_run(request: Request, run_id: str) -> dict:
    service = get_service(request)
    record = service.get_run(run_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"找不到运行 {run_id}")
    return record


@router.post(
    "/runs/{run_id}/approve",
    response_model=AnalyzeResponse,
    tags=["分析"],
    summary="人工确认后继续执行",
)
async def approve_run(request: Request, run_id: str) -> AnalyzeResponse:
    service = get_service(request)
    try:
        result = await run_in_threadpool(service.approve, run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return AnalyzeResponse(**result.to_dict())


# --------------------------------------------------------------------------- #
# Export
# --------------------------------------------------------------------------- #
@router.get("/runs/{run_id}/markdown", tags=["导出"], summary="查看 Markdown 报告")
def export_markdown(request: Request, run_id: str) -> Response:
    service = get_service(request)
    try:
        content = service.export_markdown(run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return Response(
        content=content,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'inline; filename="{run_id}.md"'},
    )


@router.get("/runs/{run_id}/export", tags=["导出"], summary="导出报告（Markdown 或 PDF）")
def export_report(
    request: Request,
    run_id: str,
    fmt: Literal["md", "pdf"] = Query(default="md", description="导出格式：md 或 pdf"),
) -> Response:
    service = get_service(request)
    try:
        if fmt == "pdf":
            data = service.export_pdf(run_id)
            return Response(
                content=data,
                media_type="application/pdf",
                headers={"Content-Disposition": f'attachment; filename="{run_id}.pdf"'},
            )
        content = service.export_markdown(run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return Response(
        content=content,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{run_id}.md"'},
    )