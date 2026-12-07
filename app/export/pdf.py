"""PDF rendering with ReportLab.

Chinese text needs a real CJK font: we register a Windows/macOS/Linux system
font when available and fall back to ReportLab's built-in STSong-Light CID font.
"""

from __future__ import annotations

import io
import os
from datetime import timedelta, timezone
from functools import lru_cache
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from ..labels import (
    STATUS_LABELS,
    category_label,
    humanize,
    severity_label,
    verdict_label,
)
from ..schemas import FinalReport

FONT_CANDIDATES: list[tuple[str, int | None]] = [
    (r"C:\Windows\Fonts\msyh.ttc", 0),
    (r"C:\Windows\Fonts\msyhbd.ttc", 0),
    (r"C:\Windows\Fonts\simhei.ttf", None),
    (r"C:\Windows\Fonts\simsun.ttc", 0),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 0),
    ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", 0),
    ("/System/Library/Fonts/PingFang.ttc", 0),
]

ACCENT = colors.HexColor("#1F4E79")
MUTED = colors.HexColor("#6B7280")
LIGHT = colors.HexColor("#EEF2F7")


@lru_cache(maxsize=1)
def _font_name() -> str:
    for path, index in FONT_CANDIDATES:
        if not os.path.exists(path):
            continue
        try:
            kwargs = {"subfontIndex": index} if path.lower().endswith(".ttc") else {}
            pdfmetrics.registerFont(TTFont("JobFitCJK", path, **kwargs))
            return "JobFitCJK"
        except Exception:  # pragma: no cover - depends on host fonts
            continue
    try:
        pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
        return "STSong-Light"
    except Exception:  # pragma: no cover
        return "Helvetica"


def _styles(font: str) -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "JobFitTitle",
            parent=base["Title"],
            fontName=font,
            fontSize=20,
            leading=26,
            textColor=ACCENT,
            spaceAfter=4,
        ),
        "h1": ParagraphStyle(
            "JobFitH1",
            parent=base["Heading1"],
            fontName=font,
            fontSize=13,
            leading=18,
            textColor=ACCENT,
            spaceBefore=12,
            spaceAfter=6,
        ),
        "h2": ParagraphStyle(
            "JobFitH2",
            parent=base["Heading2"],
            fontName=font,
            fontSize=11,
            leading=15,
            spaceBefore=8,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "JobFitBody",
            parent=base["BodyText"],
            fontName=font,
            fontSize=9.5,
            leading=15,
            spaceAfter=3,
        ),
        "meta": ParagraphStyle(
            "JobFitMeta",
            parent=base["BodyText"],
            fontName=font,
            fontSize=8.5,
            leading=12,
            textColor=MUTED,
        ),
        "cell": ParagraphStyle(
            "JobFitCell",
            parent=base["BodyText"],
            fontName=font,
            fontSize=8.5,
            leading=12,
        ),
    }


def _p(text: object, style: ParagraphStyle) -> Paragraph:
    raw = str(text if text is not None else "")
    return Paragraph(escape(raw).replace("\n", "<br/>"), style)


def _table(rows: list[list[object]], widths: list[float], style: ParagraphStyle, font: str) -> Table:
    data = [[_p(cell, style) for cell in row] for row in rows]
    table = Table(data, colWidths=widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
                ("TEXTCOLOR", (0, 0), (-1, 0), ACCENT),
                ("FONTNAME", (0, 0), (-1, -1), font),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table


def _footer(canvas, doc, font: str) -> None:
    canvas.saveState()
    canvas.setFont(font, 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(18 * mm, 10 * mm, "JobFit Agent · LangGraph 多智能体生成")
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"第 {doc.page} 页")
    canvas.restoreState()


def report_to_pdf_bytes(report: FinalReport) -> bytes:
    font = _font_name()
    styles = _styles(font)
    content_width = A4[0] - 36 * mm

    story: list[object] = []
    title = report.job_title or "目标岗位"
    generated = report.generated_at.astimezone(timezone(timedelta(hours=8)))
    story.append(_p(f"求职分析报告 · {title}", styles["title"]))
    meta = (
        f"生成时间：{generated:%Y-%m-%d %H:%M} 北京时间　｜　运行编号：{report.run_id}　｜　"
        f"状态：{STATUS_LABELS.get(report.status, report.status)}　｜　返工：{report.revision_count} 次"
    )
    if report.company:
        meta += f"　｜　目标公司：{report.company}"
    story.append(_p(meta, styles["meta"]))
    story.append(Spacer(1, 8))

    if report.errors:
        story.append(_p("执行异常", styles["h1"]))
        for error in report.errors:
            story.append(_p(f"• {error}", styles["body"]))

    # match
    story.append(_p("一、岗位匹配度", styles["h1"]))
    if report.match:
        match = report.match
        story.append(_p(f"匹配度：{match.match_score} / 100", styles["h2"]))
        breakdown = match.score_breakdown
        story.append(
            _table(
                [
                    ["维度", "得分", "满分"],
                    ["技能覆盖", breakdown.skill_coverage, 40],
                    ["经验相关度", breakdown.experience_relevance, 30],
                    ["项目佐证", breakdown.project_evidence, 20],
                    ["学历匹配", breakdown.education_fit, 10],
                ],
                [content_width * 0.5, content_width * 0.25, content_width * 0.25],
                styles["cell"],
                font,
            )
        )
        story.append(Spacer(1, 5))
        if match.matched_skills:
            story.append(
                _p(
                    f"已匹配技能：{'、'.join(humanize(item) for item in match.matched_skills)}",
                    styles["body"],
                )
            )
        if match.partial_skills:
            story.append(
                _p(
                    f"部分匹配：{'、'.join(humanize(item) for item in match.partial_skills)}",
                    styles["body"],
                )
            )
        if match.missing_skills:
            story.append(
                _p(
                    f"缺失技能：{'、'.join(humanize(item) for item in match.missing_skills)}",
                    styles["body"],
                )
            )
        if match.gap_analysis:
            story.append(Spacer(1, 3))
            story.append(_p(f"差距分析：{humanize(match.gap_analysis)}", styles["body"]))
        if match.recommendations:
            story.append(_p("提升建议：", styles["body"]))
            for item in match.recommendations:
                story.append(_p(f"• {humanize(item)}", styles["body"]))
    else:
        story.append(_p("匹配结果缺失。", styles["body"]))

    # optimization
    story.append(_p("二、简历优化稿", styles["h1"]))
    if report.optimized:
        optimized = report.optimized
        if optimized.summary:
            story.append(_p("个人简介", styles["h2"]))
            story.append(_p(optimized.summary, styles["body"]))
        if optimized.optimized_bullets:
            story.append(_p("经历描述改写", styles["h2"]))
            for index, bullet in enumerate(optimized.optimized_bullets, start=1):
                story.append(_p(f"{index}. {bullet.optimized}", styles["body"]))
                if bullet.source:
                    story.append(_p(f"　　原始：{bullet.source}", styles["meta"]))
                if bullet.rationale:
                    story.append(_p(f"　　理由：{humanize(bullet.rationale)}", styles["meta"]))
                story.append(Spacer(1, 3))
        if optimized.cover_letter:
            story.append(_p("求职信", styles["h2"]))
            story.append(_p(optimized.cover_letter, styles["body"]))
    else:
        story.append(_p("优化稿缺失。", styles["body"]))

    # interview
    if report.optimized and report.optimized.interview_questions:
        story.append(_p("三、面试准备（回答提纲）", styles["h1"]))
        for index, question in enumerate(report.optimized.interview_questions, start=1):
            story.append(_p(f"{index}. {question.question}", styles["h2"]))
            star = question.star
            for label, value in (
                ("情境", star.situation),
                ("任务", star.task),
                ("行动", star.action),
                ("结果", star.result),
            ):
                story.append(_p(f"{label}：{value or '—'}", styles["body"]))
            if question.tips:
                story.append(
                    _p(
                        f"提示：{'；'.join(humanize(tip) for tip in question.tips)}",
                        styles["meta"],
                    )
                )
            story.append(Spacer(1, 4))

    # review
    story.append(_p("四、质检意见", styles["h1"]))
    if report.review:
        review = report.review
        story.append(
            _p(f"结论：{verdict_label(review.verdict)}（{review.score} 分）", styles["body"])
        )
        if review.summary:
            story.append(_p(humanize(review.summary), styles["body"]))
        if review.issues:
            rows: list[list[object]] = [["级别", "类别", "问题", "建议"]]
            rows.extend(
                [
                    severity_label(issue.severity),
                    category_label(issue.category),
                    humanize(issue.detail),
                    humanize(issue.suggestion),
                ]
                for issue in review.issues
            )
            story.append(
                _table(
                    rows,
                    [content_width * 0.1, content_width * 0.16, content_width * 0.4, content_width * 0.34],
                    styles["cell"],
                    font,
                )
            )
    else:
        story.append(_p("质检意见缺失。", styles["body"]))

    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title=f"求职分析报告 - {title}",
        author="JobFit Agent",
    )
    document.build(
        story,
        onFirstPage=lambda canvas, doc: _footer(canvas, doc, font),
        onLaterPages=lambda canvas, doc: _footer(canvas, doc, font),
    )
    return buffer.getvalue()


def report_to_pdf(report: FinalReport, path: str) -> str:
    data = report_to_pdf_bytes(report)
    with open(path, "wb") as handle:
        handle.write(data)
    return path