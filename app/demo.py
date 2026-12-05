"""Deterministic fixtures for OFFLINE mode, demos and tests.

They mirror ``samples/sample_jd.txt`` and ``samples/sample_resume.md`` and are
intentionally imperfect: the first optimized draft drops Redis and invents a
"QPS +300%" metric, so the offline run exercises the full reviewer -> rewrite
loop and proves that the rule engine catches fabrication.
"""

from __future__ import annotations

from typing import Any

JD_FIXTURE: dict[str, Any] = {
    "job_title": "高级后端工程师（Python 方向）",
    "company": "某互联网公司",
    "seniority": "高级",
    "required_skills": [
        "Python",
        "FastAPI",
        "PostgreSQL",
        "Redis",
        "Kafka",
        "Docker",
        "Kubernetes",
    ],
    "preferred_skills": ["Django", "高并发", "SQL 调优"],
    "responsibilities": [
        "负责核心交易系统的服务端设计与开发",
        "基于 Python / FastAPI 构建微服务，支撑高并发请求",
        "使用 PostgreSQL、Redis 完成数据建模与性能优化",
        "参与 Kafka 消息链路建设，推动服务异步化",
        "参与 Kubernetes 容器化部署与线上故障排查",
    ],
    "keywords": [
        "Python",
        "FastAPI",
        "PostgreSQL",
        "Redis",
        "Kafka",
        "微服务",
        "Docker",
        "Kubernetes",
        "高并发",
        "SQL 调优",
    ],
    "years_experience": 3,
}

RESUME_FIXTURE: dict[str, Any] = {
    "name": "张明",
    "email": "zhangming@example.com",
    "phone": "138-0000-0000",
    "summary": "3 年后端开发经验，主要使用 Python / FastAPI 构建电商核心链路。",
    "education": [
        {
            "school": "某大学",
            "degree": "本科",
            "major": "计算机科学与技术",
            "start": "2017.09",
            "end": "2021.06",
            "highlights": [],
        }
    ],
    "experiences": [
        {
            "company": "杭州某电商科技有限公司",
            "title": "后端开发工程师",
            "start": "2021.07",
            "end": "2024.06",
            "responsibilities": [
                "订单服务的设计与开发",
                "商品详情多级缓存设计",
                "单体应用微服务化拆分与容器化",
            ],
            "achievements": [
                "基于 FastAPI + PostgreSQL 支撑日均 200 万次调用",
                "商品详情接口 P95 延迟从 480ms 降至 120ms",
                "拆分为 3 个微服务，发布效率提升约 40%",
            ],
            "tech_stack": ["Python", "FastAPI", "PostgreSQL", "Redis", "Docker"],
        }
    ],
    "projects": [
        {
            "name": "订单履约平台",
            "role": "核心开发",
            "description": "订单状态流转与超时处理平台",
            "highlights": [
                "设计订单状态机与幂等方案，线上投诉下降 60%",
                "使用 Python 异步任务处理超时订单，日均处理 8 万单",
            ],
            "tech_stack": ["Python", "FastAPI", "PostgreSQL"],
        }
    ],
    "skills": [
        "Python",
        "FastAPI",
        "Django",
        "PostgreSQL",
        "Redis",
        "Docker",
        "Git",
        "Linux",
    ],
    "certifications": [],
}

MATCH_FIXTURE: dict[str, Any] = {
    "match_score": 74,
    "matched_skills": ["Python", "FastAPI", "PostgreSQL", "Redis", "Docker", "微服务"],
    "missing_skills": ["Kafka", "Kubernetes"],
    "partial_skills": ["高并发", "SQL 调优"],
    "gap_analysis": (
        "JD 要求 Kafka 消息链路与 Kubernetes 容器化经验，简历只体现了 Docker "
        "与单体拆分；高并发只停留在描述层面，缺少 QPS/并发量指标；"
        "SQL 调优没有单独的项目佐证。"
    ),
    "score_breakdown": {
        "skill_coverage": 30,
        "experience_relevance": 21,
        "project_evidence": 15,
        "education_fit": 8,
    },
    "recommendations": [
        "补充一段 Kafka 或消息队列相关的项目经历（哪怕是个人项目）",
        "把 Docker 部署升级为 Kubernetes 实践，或说明集群规模",
        "为高并发场景补充 QPS、并发数、数据量等指标",
    ],
}

OPTIMIZED_V1: dict[str, Any] = {
    "summary": (
        "3 年后端开发经验，熟练使用 Python、FastAPI、PostgreSQL 与 Docker，"
        "具备高并发交易系统开发经验。"
    ),
    "optimized_bullets": [
        {
            "source": "负责订单服务的设计与开发，基于 FastAPI + PostgreSQL 支撑日均 200 万次调用",
            "optimized": (
                "主导订单服务重构，基于 FastAPI + PostgreSQL 支撑日均 200 万次调用，"
                "接口 QPS 提升 300%。"
            ),
            "rationale": "突出性能成果，匹配 JD 的高并发要求",
            "keywords_used": ["FastAPI", "PostgreSQL", "高并发"],
        },
        {
            "source": "使用 Redis 设计多级缓存，将商品详情接口 P95 延迟从 480ms 降至 120ms",
            "optimized": "设计多级缓存体系，将商品详情接口 P95 延迟从 480ms 降至 120ms。",
            "rationale": "量化性能优化结果",
            "keywords_used": ["高并发"],
        },
        {
            "source": "参与服务拆分，将单体应用拆分为 3 个微服务，发布效率提升约 40%",
            "optimized": "参与单体应用微服务化拆分，交付 3 个微服务，发布效率提升约 40%。",
            "rationale": "匹配 JD 的微服务架构要求",
            "keywords_used": ["微服务"],
        },
        {
            "source": "使用 Docker 完成服务容器化，编写部署脚本，缩短上线时间",
            "optimized": "基于 Docker 完成服务容器化，编写标准化部署脚本，缩短上线时间。",
            "rationale": "匹配 JD 的容器化要求",
            "keywords_used": ["Docker"],
        },
    ],
    "cover_letter": (
        "尊敬的招聘团队：我是一名有 3 年经验的后端工程师，长期负责电商订单链路的"
        "设计与优化，熟悉 Python、FastAPI 与 PostgreSQL。希望能把在高并发场景下的"
        "工程经验带到贵司的交易系统建设中。"
    ),
    "interview_questions": [
        {
            "question": "请介绍一次你主导的接口性能优化。",
            "category": "技术",
            "why_asked": "验证性能优化方法论与数据意识",
            "star": {
                "situation": "商品详情接口 P95 延迟偏高",
                "task": "在不扩容的前提下降低延迟",
                "action": "引入 Redis 多级缓存，重构热点数据读取路径",
                "result": "P95 从 480ms 降至 120ms",
            },
            "tips": ["讲清缓存一致性方案", "说明压测方法"],
        }
    ],
    "keywords_added": ["FastAPI", "PostgreSQL", "微服务", "Docker"],
}

OPTIMIZED_V2: dict[str, Any] = {
    "summary": (
        "3 年后端开发经验，熟练使用 Python、FastAPI、PostgreSQL、Redis 与 Docker，"
        "主导过电商订单链路的性能优化与微服务拆分。"
    ),
    "optimized_bullets": [
        {
            "source": "负责订单服务的设计与开发，基于 FastAPI + PostgreSQL 支撑日均 200 万次调用",
            "optimized": (
                "主导订单服务重构，基于 FastAPI + PostgreSQL 支撑日均 200 万次调用，"
                "保障大促期间核心链路稳定。"
            ),
            "rationale": "保留真实调用量，去掉无依据的 QPS 数字",
            "keywords_used": ["FastAPI", "PostgreSQL", "高并发"],
        },
        {
            "source": "使用 Redis 设计多级缓存，将商品详情接口 P95 延迟从 480ms 降至 120ms",
            "optimized": (
                "使用 Redis 设计多级缓存，将商品详情接口 P95 延迟从 480ms 降至 120ms，"
                "显著降低数据库压力。"
            ),
            "rationale": "补回被遗漏的 Redis 关键词，并保留真实指标",
            "keywords_used": ["Redis", "高并发"],
        },
        {
            "source": "参与服务拆分，将单体应用拆分为 3 个微服务，发布效率提升约 40%",
            "optimized": "参与单体应用微服务化拆分，交付 3 个微服务，发布效率提升约 40%。",
            "rationale": "匹配 JD 的微服务架构要求",
            "keywords_used": ["微服务"],
        },
        {
            "source": "使用 Docker 完成服务容器化，编写部署脚本，缩短上线时间",
            "optimized": (
                "基于 Docker 完成服务容器化与标准化部署脚本建设，"
                "将上线流程从人工操作转为可重复发布。"
            ),
            "rationale": "匹配 JD 的容器化要求，用流程影响替代虚构数字",
            "keywords_used": ["Docker"],
        },
    ],
    "cover_letter": (
        "尊敬的招聘团队：我是一名有 3 年经验的后端工程师，长期负责电商订单链路。"
        "我曾用 Redis 多级缓存把商品详情接口 P95 延迟从 480ms 降到 120ms，"
        "也参与过单体应用的微服务化拆分。贵司交易系统的高并发场景与我的经历高度契合，"
        "期待进一步交流。"
    ),
    "interview_questions": [
        {
            "question": "请介绍一次你主导的接口性能优化。",
            "category": "技术",
            "why_asked": "验证性能优化方法论与数据意识",
            "star": {
                "situation": "商品详情接口 P95 延迟偏高，数据库压力大",
                "task": "在不扩容的前提下降低延迟",
                "action": "引入 Redis 多级缓存，设计缓存失效与一致性方案",
                "result": "P95 从 480ms 降至 120ms",
            },
            "tips": ["讲清缓存一致性方案", "说明压测与监控方法"],
        },
        {
            "question": "你如何设计订单服务的幂等？",
            "category": "技术",
            "why_asked": "考察交易系统的核心风险意识",
            "star": {
                "situation": "重复下单导致线上投诉",
                "task": "保证同一请求只落一次单",
                "action": "设计订单状态机 + 唯一键 + 幂等表",
                "result": "线上投诉下降 60%",
            },
            "tips": ["提到幂等键的选择", "说明失败重试边界"],
        },
        {
            "question": "为什么想加入我们，对这个岗位有什么理解？",
            "category": "岗位理解",
            "why_asked": "考察动机与岗位认知",
            "star": {
                "situation": "希望深入交易与高并发领域",
                "task": "寻找业务复杂度更高的平台",
                "action": "对比岗位 JD 与自身经历，补强 Kafka 与 K8s",
                "result": "待补充真实数据",
            },
            "tips": ["结合 JD 中的交易系统与云原生方向"],
        },
    ],
    "keywords_added": ["Redis", "FastAPI", "PostgreSQL", "微服务", "Docker", "高并发"],
}

REVIEW_V1: dict[str, Any] = {
    "verdict": "revise",
    "score": 62,
    "issues": [
        {
            "severity": "blocker",
            "category": "missing_keyword",
            "detail": "简历中明确有 Redis 多级缓存经历，但优化稿没有出现 Redis。",
            "suggestion": "在商品详情缓存 bullet 中补回 Redis，并保留 480ms→120ms。",
        },
        {
            "severity": "blocker",
            "category": "fabrication",
            "detail": "“接口 QPS 提升 300%”在原始简历中没有任何依据。",
            "suggestion": "删除 300%，改用简历中已有的日均 200 万次调用。",
        },
    ],
    "summary": "存在关键词遗漏与无依据指标，需返工后再交付。",
}

REVIEW_V2: dict[str, Any] = {
    "verdict": "pass",
    "score": 88,
    "issues": [
        {
            "severity": "warning",
            "category": "consistency",
            "detail": "Docker bullet 只描述了流程改善，缺少可量化结果。",
            "suggestion": "如有发布耗时数据可补充，没有则保持现状。",
        }
    ],
    "summary": "关键事实可追溯，Redis 已补回，可以交付；Kafka/K8s 属于能力缺口而非写作问题。",
}


def demo_script() -> dict[str, Any]:
    """Wire the fixtures into the node order an offline run will follow."""
    return {
        "JDProfile": JD_FIXTURE,
        "ResumeProfile": RESUME_FIXTURE,
        "MatchResult": MATCH_FIXTURE,
        "OptimizedResume": [OPTIMIZED_V1, OPTIMIZED_V2],
        "ReviewFeedback": [REVIEW_V1, REVIEW_V2],
    }