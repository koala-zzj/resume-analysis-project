"""Markdown rendering of a FinalReport (also used as the PDF source text)."""

from __future__ import annotations

from datetime import timedelta, timezone

from ..labels import (
    STATUS_LABELS,
    category_label,
    humanize,
    question_type_label,
    severity_label,
    verdict_label,
)
from ..schemas import FinalReport


def _cell(value: object) -> str:
    return str(value if value is not None else "").replace("|", "\\|").replace("\n", " ")


def _table(headers: list[str], rows: list[list[object]]) -> list[str]:
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    lines.extend("| " + " | ".join(_cell(cell) for cell in row) + " |" for row in rows)
    return lines


def _bar(score: int, width: int = 20) -> str:
    filled = max(0, min(width, round(score / 100 * width)))
    return "█" * filled + "░" * (width - filled)


def report_to_markdown(report: FinalReport) -> str:
    lines: list[str] = []
    title = report.job_title or "目标岗位"
    generated = report.generated_at.astimezone(timezone(timedelta(hours=8)))
    lines.append(f"# 求职分析报告 · {title}")
    lines.append("")
    lines.append(
        f"> 生成时间：{generated:%Y-%m-%d %H:%M} 北京时间 ｜ "
        f"运行编号：`{report.run_id}` ｜ 状态：{STATUS_LABELS.get(report.status, report.status)} ｜ "
        f"返工：{report.revision_count} 次"
    )
    if report.company:
        lines.append(f"> 目标公司：{report.company}")
    lines.append("")

    if report.errors:
        lines.append("## ⚠️ 执行异常")
        lines.extend(f"- {error}" for error in report.errors)
        lines.append("")

    # ---- match ---------------------------------------------------------- #
    lines.append("## 一、岗位匹配度")
    lines.append("")
    if report.match:
        match = report.match
        lines.append(f"`{_bar(match.match_score)}` **{match.match_score} / 100**")
        lines.append("")
        breakdown = match.score_breakdown
        lines.extend(
            _table(
                ["维度", "得分", "满分"],
                [
                    ["技能覆盖", breakdown.skill_coverage, 40],
                    ["经验相关度", breakdown.experience_relevance, 30],
                    ["项目佐证", breakdown.project_evidence, 20],
                    ["学历匹配", breakdown.education_fit, 10],
                ],
            )
        )
        lines.append("")
        if match.matched_skills:
            lines.append(f"**已匹配技能**：{'、'.join(humanize(item) for item in match.matched_skills)}")
        if match.partial_skills:
            lines.append(f"**部分匹配**：{'、'.join(humanize(item) for item in match.partial_skills)}")
        if match.missing_skills:
            lines.append(f"**缺失技能**：{'、'.join(humanize(item) for item in match.missing_skills)}")
        lines.append("")
        if match.gap_analysis:
            lines.append(f"**差距分析**：{humanize(match.gap_analysis)}")
            lines.append("")
        if match.recommendations:
            lines.append("**提升建议**")
            lines.extend(f"- {humanize(item)}" for item in match.recommendations)
            lines.append("")
    else:
        lines.append("_匹配结果缺失。_")
        lines.append("")

    # ---- optimization --------------------------------------------------- #
    lines.append("## 二、简历优化稿")
    lines.append("")
    if report.optimized:
        optimized = report.optimized
        if optimized.summary:
            lines.append("### 个人简介")
            lines.append("")
            lines.append(optimized.summary)
            lines.append("")

        if optimized.optimized_bullets:
            lines.append("### 经历描述改写")
            lines.append("")
            for index, bullet in enumerate(optimized.optimized_bullets, start=1):
                lines.append(f"**{index}.** {bullet.optimized}")
                if bullet.source:
                    lines.append("")
                    lines.append(f"  - 原始：{bullet.source}")
                if bullet.rationale:
                    lines.append(f"  - 理由：{humanize(bullet.rationale)}")
                if bullet.keywords_used:
                    lines.append(
                        f"  - 关键词：{'、'.join(humanize(item) for item in bullet.keywords_used)}"
                    )
                lines.append("")

        if optimized.cover_letter:
            lines.append("### 求职信")
            lines.append("")
            lines.append(optimized.cover_letter)
            lines.append("")

        if optimized.interview_questions:
            lines.append("## 三、面试准备（回答提纲）")
            lines.append("")
            for index, question in enumerate(optimized.interview_questions, start=1):
                lines.append(f"### {index}. {question.question}")
                meta = "｜".join(
                    part
                    for part in (
                        f"类型：{question_type_label(question.category)}"
                        if question.category
                        else "",
                        f"考察：{humanize(question.why_asked)}" if question.why_asked else "",
                    )
                    if part
                )
                if meta:
                    lines.append(f"_{meta}_")
                    lines.append("")
                star = question.star
                lines.append(f"- **情境**：{star.situation or '—'}")
                lines.append(f"- **任务**：{star.task or '—'}")
                lines.append(f"- **行动**：{star.action or '—'}")
                lines.append(f"- **结果**：{star.result or '—'}")
                if question.tips:
                    lines.append(f"- **提示**：{'；'.join(humanize(tip) for tip in question.tips)}")
                lines.append("")
    else:
        lines.append("_优化稿缺失。_")
        lines.append("")

    # ---- review --------------------------------------------------------- #
    lines.append("## 四、质检意见")
    lines.append("")
    if report.review:
        review = report.review
        lines.append(f"**结论**：{verdict_label(review.verdict)}（{review.score} 分）")
        lines.append("")
        if review.summary:
            lines.append(humanize(review.summary))
            lines.append("")
        if review.issues:
            lines.extend(
                _table(
                    ["级别", "类别", "问题", "建议"],
                    [
                        [
                            severity_label(issue.severity),
                            category_label(issue.category),
                            humanize(issue.detail),
                            humanize(issue.suggestion),
                        ]
                        for issue in review.issues
                    ],
                )
            )
            lines.append("")
    else:
        lines.append("_质检意见缺失。_")
        lines.append("")

    lines.append("---")
    lines.append("")
    lines.append("_由 JobFit Agent（LangGraph 多智能体）生成。量化数据均来自原始简历，请核对后再投递。_")
    return "\n".join(lines).strip() + "\n"