"""Chinese labels for machine-readable enums that appear in reports.

Technical proper nouns (Python, FastAPI, Kafka, Kubernetes, QPS, P95...) are
deliberately left untouched: translating them would make the report less
useful. This module only translates UI labels, enum values and a few English
abbreviations that leaked from prompts/LLM prose into the rendered report.
"""

from __future__ import annotations

import re

STATUS_LABELS = {
    "completed": "已完成",
    "needs_attention": "已交付（仍有未解决问题）",
    "awaiting_approval": "等待人工确认",
    "failed": "执行失败",
}

VERDICT_LABELS = {
    "pass": "通过",
    "revise": "需返工",
}

SEVERITY_LABELS = {
    "blocker": "阻塞",
    "warning": "提示",
}

CATEGORY_LABELS = {
    "missing_keyword": "关键词缺失",
    "fabrication": "疑似编造",
    "no_metric": "缺少量化",
    "ats_format": "筛选格式",
    "tone": "动词与语气",
    "consistency": "一致性",
    "other": "其他",
}

QUESTION_TYPE_LABELS = {
    "behavioral": "行为",
    "behavior": "行为",
    "technical": "技术",
    "role_fit": "岗位理解",
    "role understanding": "岗位理解",
    "reverse": "反问",
    "reverse_question": "反问",
}

_STAR_FIELD_LABELS = {
    "S 背景": "情境",
    "T 任务": "任务",
    "A 行动": "行动",
    "R 结果": "结果",
}


def status_label(value: str) -> str:
    return STATUS_LABELS.get(value, value)


def verdict_label(value: str) -> str:
    return VERDICT_LABELS.get(value, value)


def severity_label(value: str) -> str:
    return SEVERITY_LABELS.get(value, value)


def category_label(value: str) -> str:
    return CATEGORY_LABELS.get(value, humanize(value))


def question_type_label(value: str) -> str:
    return QUESTION_TYPE_LABELS.get(value.strip().lower(), value)


def humanize(text: str) -> str:
    """Translate leftover English UI words in prose; keep proper nouns intact."""
    if not text:
        return text
    text = re.sub(r"\bJD\s*要求", "岗位要求", text)
    text = re.sub(r"\bJD\b", "岗位要求", text)
    text = re.sub(r"\bblockers?\b", "阻塞项", text, flags=re.IGNORECASE)
    text = re.sub(r"\bwarnings?\b", "提示项", text, flags=re.IGNORECASE)
    text = re.sub(r"\bissues?\b", "问题", text, flags=re.IGNORECASE)
    text = re.sub(r"\bcover_letter\b", "求职信", text, flags=re.IGNORECASE)
    text = re.sub(r"\bkeywords_added\b", "新增关键词", text, flags=re.IGNORECASE)
    text = re.sub(r"\bkeywords\b", "关键词", text, flags=re.IGNORECASE)
    text = re.sub(r"\boptimized_bullets\b", "改写要点", text, flags=re.IGNORECASE)
    text = re.sub(r"\bsummary\b", "个人简介", text, flags=re.IGNORECASE)
    text = re.sub(r"\bbullet\s*(\d+)\b", r"第\1条", text, flags=re.IGNORECASE)
    text = re.sub(r"\bbullets?\b", "条目", text, flags=re.IGNORECASE)
    text = re.sub(r"\bSTAR\b", "回答提纲", text)
    text = re.sub(r"\bATS\b", "简历筛选系统", text)
    text = re.sub(r"\bMicroservices\b", "微服务", text, flags=re.IGNORECASE)
    # Collapse spaces left between Chinese characters by English replacements,
    # e.g. "匹配 岗位要求 的" -> "匹配岗位要求的".
    text = re.sub(r"(?<=[\u4e00-\u9fff])[ \t]+(?=[\u4e00-\u9fff])", "", text)
    return text