"""独立评测技术文档的来源与证据短语。只读已有索引，不发起生成请求。"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.retrieval.pipeline import RetrievalPipeline


def load_cases() -> list[dict]:
    path = ROOT / "eval" / "technical.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def evaluate(pipeline, cases: list[dict], top_k: int = 3) -> dict:
    missed_sources = []
    missed_evidence = []
    for case in cases:
        hits = pipeline.retrieve(case["question"], top_k=top_k)
        matching = [h for h in hits if h["source"] == case["expected_source"]]
        if not matching:
            missed_sources.append(case["id"])
        if not any(case["evidence"].casefold() in h["content"].casefold() for h in matching):
            missed_evidence.append(case["id"])
    return {
        "top_k": top_k,
        "cases": len(cases),
        "source_hits": len(cases) - len(missed_sources),
        "evidence_hits": len(cases) - len(missed_evidence),
        "missed_sources": missed_sources,
        "missed_evidence": missed_evidence,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top-k", type=int, default=3)
    parser.add_argument("--min-rate", type=float, default=0)
    args = parser.parse_args()
    if args.top_k <= 0 or not 0 <= args.min_rate <= 1:
        parser.error("top-k 需为正整数，min-rate 范围为 0 至 1")
    result = evaluate(RetrievalPipeline(), load_cases(), args.top_k)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result["cases"] or result["evidence_hits"] < result["cases"] * args.min_rate:
        sys.exit(1)
