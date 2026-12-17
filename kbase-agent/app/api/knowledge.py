"""读取本地索引快照，提供无需模型的原文检索。"""
from collections import Counter
from time import perf_counter
from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from app.retrieval.keyword import BM25Index, tokenize
from app.retrieval.pipeline import RetrievalPipeline

router = APIRouter(tags=["knowledge"])


@router.get("/knowledge")
def knowledge(q: str = Query("", max_length=200),
              scope: Literal["all", "internal", "technical"] = "all",
              source: str | None = None):
    start = perf_counter()
    chunks = RetrievalPipeline()._load_chunks()
    if chunks is None:
        raise HTTPException(503, "暂无可用索引，请先同步资料")
    if scope != "all":
        chunks = [c for c in chunks if c["source"].startswith("K8s-") == (scope == "technical")]
    counts = Counter(c["source"] for c in chunks)
    if source is not None:
        if source not in counts:
            raise HTTPException(404, "该文件不在当前索引中")
        chunks = [c for c in chunks if c["source"] == source]
    read_ms = (perf_counter() - start) * 1000
    query = q.strip()
    if query and chunks:
        tokens = set(tokenize(query))
        ranked = BM25Index(chunks).search(query, top_k=len(chunks))
        chunks = [row for row in ranked if tokens.intersection(tokenize(row["content"]))][:10]
    elif not source:
        chunks = []
    return {
        "files": counts, "chunks": chunks,
        "trace": [
            {"name": "读取索引与筛选范围", "duration_ms": round(read_ms, 2), "count": len(counts)},
            {"name": "BM25 检索" if query else "读取原文片段",
             "duration_ms": round((perf_counter() - start) * 1000 - read_ms, 2), "count": len(chunks)},
        ],
    }
