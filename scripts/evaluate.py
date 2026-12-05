"""Batch evaluation harness for a labelled JD/resume test set.

Case file format (JSON list):

    [
      {
        "id": "case-01",
        "jd": "samples/sample_jd.txt",
        "resume": "samples/sample_resume.md",
        "gold_skills": ["Python", "FastAPI", "Redis"],
        "human_score": 75
      }
    ]

Metrics reported:
* skill recall   – share of gold skills the matcher also found
* score MAE      – mean absolute error against a human-labelled score
* rework rate    – share of runs that needed at least one rewrite
* latency        – wall-clock per run (LLM included)
* status counts  – completed / needs_attention / failed

Usage:
    python scripts/evaluate.py --offline
    python scripts/evaluate.py --cases samples/eval_set.json --out exports/eval
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
import time
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import Settings  # noqa: E402
from app.service import AnalyzeRequest, JobAssistantService  # noqa: E402


def _norm(skill: str) -> str:
    return "".join(str(skill).lower().split())


def skill_recall(predicted: list[str], gold: list[str]) -> float:
    if not gold:
        return 1.0
    predicted_norm = {_norm(skill) for skill in predicted}
    hits = sum(1 for skill in gold if _norm(skill) in predicted_norm)
    return hits / len(gold)


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Batch-evaluate JobFit Agent")
    parser.add_argument("--cases", default=str(ROOT / "samples" / "eval_set.json"))
    parser.add_argument("--out", default=str(ROOT / "exports" / "eval"))
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--max-revisions", type=int, default=None)
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    cases = json.loads(Path(args.cases).read_text(encoding="utf-8"))
    if args.limit:
        cases = cases[: args.limit]

    overrides: dict = {}
    if args.offline:
        overrides["offline"] = True
    if args.max_revisions is not None:
        overrides["max_revisions"] = args.max_revisions
    settings = replace(Settings.from_env(), **overrides) if overrides else Settings.from_env()

    service = JobAssistantService(settings)
    rows: list[dict] = []

    try:
        for case in cases:
            request = AnalyzeRequest(
                jd_text=_read(ROOT / case["jd"]),
                resume_text=_read(ROOT / case["resume"]),
            )
            started = time.perf_counter()
            result = service.analyze(request)
            elapsed = time.perf_counter() - started

            predicted = result.report.match.matched_skills if result.report and result.report.match else []
            score = result.report.match.match_score if result.report and result.report.match else 0
            recall = skill_recall(predicted, case.get("gold_skills", []))
            row = {
                "id": case["id"],
                "status": result.status,
                "score": score,
                "human_score": case.get("human_score"),
                "skill_recall": round(recall, 3),
                "revisions": result.report.revision_count if result.report else 0,
                "seconds": round(elapsed, 1),
                "run_id": result.run_id,
            }
            rows.append(row)
            print(
                f"{row['id']}: status={row['status']} score={score} "
                f"recall={row['skill_recall']} revisions={row['revisions']} {row['seconds']}s"
            )
    finally:
        service.close()

    labelled = [row for row in rows if isinstance(row["human_score"], (int, float))]
    summary = {
        "cases": len(rows),
        "completed": sum(1 for row in rows if row["status"] == "completed"),
        "needs_attention": sum(1 for row in rows if row["status"] == "needs_attention"),
        "failed": sum(1 for row in rows if row["status"] == "failed"),
        "mean_skill_recall": round(statistics.mean(row["skill_recall"] for row in rows), 3) if rows else 0,
        "score_mae": (
            round(
                statistics.mean(abs(row["score"] - row["human_score"]) for row in labelled),
                2,
            )
            if labelled
            else None
        ),
        "rework_rate": (
            round(sum(1 for row in rows if row["revisions"] > 0) / len(rows), 3) if rows else 0
        ),
        "mean_seconds": round(statistics.mean(row["seconds"] for row in rows), 1) if rows else 0,
    }

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "results.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()) if rows else ["id"])
        writer.writeheader()
        writer.writerows(rows)

    lines = ["# 评测报告", "", "| 指标 | 值 |", "| --- | --- |"]
    lines += [f"| {key} | {value} |" for key, value in summary.items()]
    lines += [
        "",
        "| case | status | score | human | recall | revisions | seconds |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    lines += [
        f"| {row['id']} | {row['status']} | {row['score']} | {row['human_score']} | "
        f"{row['skill_recall']} | {row['revisions']} | {row['seconds']} |"
        for row in rows
    ]
    report = "\n".join(lines) + "\n"
    (out_dir / "summary.md").write_text(report, encoding="utf-8")

    print("\n" + report)
    print(f"written: {out_dir / 'results.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())