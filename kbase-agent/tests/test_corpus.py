from pathlib import Path
from types import SimpleNamespace

from app.retrieval.hybrid import hybrid_search, select_passages
from app.retrieval.pipeline import RetrievalPipeline
from app.retrieval.vector_store import VectorStore
from scripts.eval_technical import load_cases


def test_technical_evidence_exists():
    docs = Path(__file__).resolve().parents[1] / "data" / "docs"
    cases = load_cases()
    assert cases and len({c["id"] for c in cases}) == len(cases)
    for case in cases:
        text = (docs / case["expected_source"]).read_text(encoding="utf-8")
        assert case["evidence"] and case["evidence"] in text


def test_vector_batches_respect_store_limit():
    writes = []
    store = VectorStore(SimpleNamespace(embed=lambda texts: [[1.0]] * len(texts)))
    store._client = SimpleNamespace(get_max_batch_size=lambda: 2)
    store._collection = SimpleNamespace(upsert=lambda **kwargs: writes.append(kwargs["ids"]))
    store.add([dict(chunk_id=str(i), source="a", method="fixed", content="x") for i in range(5)])
    assert writes == [["0", "1"], ["2", "3"], ["4"]]


def test_source_consensus_and_diversity():
    def hit(source, idx):
        return {"chunk_id": f"{source}#{idx}", "source": source, "score": 1}

    ranked = hybrid_search([hit("a", 1), hit("b", 1)], [hit("c", 1), hit("b", 2)])
    assert ranked[0]["source"] == "b"
    ranked = [hit("a", i) for i in range(3)] + [hit("b", 1)]
    assert select_passages(ranked, [hit("b", 1)], 3) == [ranked[0], ranked[1], ranked[3]]
    assert select_passages(ranked, [], 3) == ranked[:3]
    full = select_passages(ranked, [hit("b", 1)], 4)
    assert full == [ranked[0], ranked[1], ranked[3], ranked[2]]
    assert select_passages(ranked, [hit("b", 1)], 3) == full[:3]


def test_organization_and_mixed_queries():
    calls = []

    def search(query, top_k, sources=None):
        calls.append(sources)
        return []

    pipeline = RetrievalPipeline(vector_store=SimpleNamespace(search=search))
    pipeline.ensure_ready = lambda: None
    pipeline._prepare_keywords([
        dict(chunk_id="1", source="产品.md", content="公司产品服务"),
        dict(chunk_id="2", source="K8s-logging.md", content="容器日志"),
    ])
    pipeline.retrieve("贵司产品的日志会保留多久？")
    pipeline.retrieve("公司 Kubernetes 集群如何处理容器日志？")
    assert calls == [["产品.md"], None]


def test_small_windows_reuse_candidate_depth():
    depths = []

    def search(query, top_k):
        depths.append(top_k)
        return []

    pipeline = RetrievalPipeline(vector_store=SimpleNamespace(search=search))
    pipeline.ensure_ready = lambda: None
    pipeline.reranker = None
    pipeline._prepare_keywords([dict(chunk_id="1", source="手册", content="公休")])
    for size in (1, 3, 5, 10):
        pipeline.retrieve("公休", size)
    assert depths == [10, 10, 10, 10]
