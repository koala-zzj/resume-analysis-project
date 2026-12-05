"""Optional Streamlit UI.

    streamlit run streamlit_app.py
"""

from __future__ import annotations

from dataclasses import replace

import streamlit as st

from app.config import Settings
from app.service import AnalyzeRequest, JobAssistantService

st.set_page_config(page_title="JobFit Agent", page_icon="🎯", layout="wide")


@st.cache_resource(show_spinner=False)
def get_service(offline: bool, max_revisions: int) -> JobAssistantService:
    settings = replace(
        Settings.from_env(),
        offline=offline,
        max_revisions=max_revisions,
    )
    return JobAssistantService(settings)


@st.cache_data(show_spinner=False)
def sample_text(name: str) -> str:
    from pathlib import Path

    return (Path(__file__).parent / "samples" / name).read_text(encoding="utf-8")


st.title("🎯 JobFit Agent")
st.caption("LangGraph 多智能体：JD 解析 → 简历抽取 → 匹配评分 → 改写 → 质检返工")

with st.sidebar:
    st.header("运行设置")
    offline = st.toggle(
        "离线演示（固定响应）",
        value=Settings.from_env().offline,
        help="无需 API key，用固定样例跑通全流程",
    )
    max_revisions = st.slider("最大返工轮数", 0, 3, 2)
    st.divider()
    st.markdown(
        "**真实调用前**：复制 `.env.example` 为 `.env` 并填写 `LLM_API_KEY`，"
        "或设置环境变量 `OFFLINE=true` 先体验流程。"
    )

jd_tab, resume_tab = st.tabs(["① 岗位 JD", "② 简历"])
with jd_tab:
    jd_url = st.text_input("JD 链接（可选）", placeholder="https://...")
    jd_text = st.text_area(
        "或直接粘贴 JD 文本",
        height=260,
        value=sample_text("sample_jd.txt") if st.toggle("填入示例 JD", value=True) else "",
    )
with resume_tab:
    uploaded = st.file_uploader("上传简历 PDF / txt / md", type=["pdf", "txt", "md"])
    resume_text = st.text_area(
        "或直接粘贴简历文本",
        height=260,
        value=(
            sample_text("sample_resume.md")
            if st.toggle("填入示例简历", value=True)
            else ""
        ),
    )

if st.button("开始分析", type="primary", use_container_width=True):
    if not (jd_text.strip() or jd_url.strip()):
        st.error("请提供 JD 文本或链接")
    elif not (resume_text.strip() or uploaded):
        st.error("请上传简历或粘贴简历文本")
    else:
        service = get_service(offline, max_revisions)
        pdf_bytes = None
        text_from_file = ""
        if uploaded is not None:
            data = uploaded.read()
            if uploaded.name.lower().endswith(".pdf") or data.startswith(b"%PDF"):
                pdf_bytes = data
                resume_text = ""
            else:
                text_from_file = data.decode("utf-8", errors="ignore")
        try:
            with st.spinner("多智能体协作中……"):
                result = service.analyze(
                    AnalyzeRequest(
                        jd_text=jd_text,
                        jd_url=jd_url,
                        resume_text=resume_text or text_from_file,
                        resume_pdf=pdf_bytes,
                    )
                )
            st.session_state["result"] = result
        except Exception as exc:  # noqa: BLE001 - UI boundary
            st.error(f"{type(exc).__name__}: {exc}")

result = st.session_state.get("result")
if result is None:
    st.stop()

report = result.report
status_label = {
    "completed": "✅ 已完成",
    "needs_attention": "⚠️ 已交付，仍有未解决问题",
    "awaiting_approval": "⏸️ 等待人工确认",
    "failed": "❌ 执行失败",
}.get(result.status, result.status)

st.divider()
top = st.columns([2, 1, 1, 1])
top[0].subheader(f"{report.job_title if report else '分析结果'}")
top[1].metric("状态", status_label)
top[2].metric("匹配度", f"{report.match.match_score if report and report.match else 0} / 100")
top[3].metric("返工次数", str(report.revision_count if report else 0))

if report and report.match:
    st.progress(report.match.match_score / 100)
    cols = st.columns(3)
    cols[0].success("已匹配：" + ("、".join(report.match.matched_skills) or "—"))
    cols[1].warning("部分匹配：" + ("、".join(report.match.partial_skills) or "—"))
    cols[2].error("缺失：" + ("、".join(report.match.missing_skills) or "—"))
    if report.match.gap_analysis:
        st.info(report.match.gap_analysis)

if result.errors:
    with st.expander("执行异常", expanded=True):
        for error in result.errors:
            st.code(error)

tabs = st.tabs(["📄 完整报告", "✍️ 优化稿", "💬 面试准备", "🔍 质检意见", "🧭 Trace"])

with tabs[0]:
    st.markdown(result.markdown)
with tabs[1]:
    if report and report.optimized:
        st.markdown(f"**个人简介**\n\n{report.optimized.summary}")
        for index, bullet in enumerate(report.optimized.optimized_bullets, start=1):
            with st.expander(f"{index}. {bullet.optimized}"):
                st.caption(f"原始：{bullet.source or '—'}")
                st.caption(f"理由：{bullet.rationale or '—'}")
        if report.optimized.cover_letter:
            st.text_area("求职信", report.optimized.cover_letter, height=180)
    else:
        st.info("暂无优化稿")
with tabs[2]:
    if report and report.optimized:
        for index, question in enumerate(report.optimized.interview_questions, start=1):
            with st.expander(f"{index}. {question.question}"):
                st.caption(f"类型：{question.category}｜考察：{question.why_asked}")
                star = question.star
                st.markdown(
                    f"- **S**：{star.situation}\n- **T**：{star.task}\n"
                    f"- **A**：{star.action}\n- **R**：{star.result}"
                )
                for tip in question.tips:
                    st.caption(f"💡 {tip}")
    else:
        st.info("暂无面试题")
with tabs[3]:
    if report and report.review:
        st.markdown(f"**{report.review.verdict}** · {report.review.score} 分")
        st.write(report.review.summary)
        if report.review.issues:
            st.dataframe(
                [
                    {
                        "级别": "阻塞" if issue.severity == "blocker" else "提示",
                        "类别": issue.category,
                        "问题": issue.detail,
                        "建议": issue.suggestion,
                    }
                    for issue in report.review.issues
                ],
                use_container_width=True,
            )
    else:
        st.info("暂无质检意见")
with tabs[4]:
    st.dataframe(result.trace, use_container_width=True)

st.divider()
downloads = st.columns(2)
downloads[0].download_button(
    "下载 Markdown",
    result.markdown,
    file_name=f"{result.run_id}.md",
    mime="text/markdown",
    use_container_width=True,
)
if result.report is not None and result.report.match:
    try:
        service = get_service(offline, max_revisions)
        downloads[1].download_button(
            "下载 PDF",
            service.export_pdf(result.run_id),
            file_name=f"{result.run_id}.pdf",
            mime="application/pdf",
            use_container_width=True,
        )
    except Exception as exc:  # noqa: BLE001
        downloads[1].button("PDF 不可用", disabled=True, help=str(exc), use_container_width=True)