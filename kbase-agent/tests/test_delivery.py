from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, ToolMessage

from app import store
from app.agent.graph import AgentRuntime
from app.config import settings
from app.main import app
from app.observability import Step, get_recorder
from app.retrieval.pipeline import RetrievalPipeline
from scripts.eval import run
from scripts.manage_docs import manage


class Store:
    def __init__(self):
        self.rows = {}

    def count_strict(self):
        return len(self.rows)

    def reset(self):
        self.rows.clear()

    def add(self, chunks):
        self.rows.update({c["chunk_id"]: c for c in chunks})

    def remove(self, ids):
        for cid in ids:
            del self.rows[cid]


@pytest.fixture()
def corpus(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "chroma_path", str(tmp_path / "index"))
    monkeypatch.setattr(store, "DB_PATH", str(tmp_path / "history.sqlite"))
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "A.md").write_text("报销需要原始票据。" * 80, encoding="utf8")
    (docs / "K8s-B.md").write_text("工作负载副本调度", encoding="utf8")
    pipeline = RetrievalPipeline(embedder=SimpleNamespace(embed=lambda texts: []), vector_store=Store())
    assert pipeline.sync(docs, "fixed", 100, 10)["mode"] == "full"
    return pipeline, docs


def test_sync_update_delete_and_duplicate(corpus, tmp_path):
    pipeline, docs = corpus
    assert pipeline.sync(docs, "fixed", 100, 10)["upserted"] == 0
    source = tmp_path / "A.md"
    source.write_text("更新票据", encoding="utf8")
    with pytest.raises(ValueError):
        manage(docs, "add", str(source))
    manage(docs, "update", str(source))
    assert "相同" in manage(docs, "add", str(source))
    report = pipeline.sync(docs, "fixed", 100, 10)
    assert report["reused"] == report["upserted"] == 1
    assert report["removed"] > 1
    manage(docs, "remove", "K8s-B.md")
    report = pipeline.sync(docs, "fixed", 100, 10)
    assert report["removed"] == 1 and report["total"] == 1
    assert list(pipeline.vector_store.rows.values()) == pipeline._load_chunks()
    source.write_text("额外资料", encoding="utf8")
    source = source.rename(tmp_path / "C.md")
    manage(docs, "add", str(source))
    assert pipeline.sync(docs, "fixed", 100, 10)["upserted"] == 1


def test_sync_preserves_index_on_parse_error(corpus):
    pipeline, docs = corpus
    previous = pipeline._load_chunks()
    (docs / "A.md").write_bytes(b"")
    with pytest.raises(ValueError):
        pipeline.sync(docs)
    assert pipeline._load_chunks() == previous


def test_knowledge_lookup(corpus):
    with TestClient(app) as client:
        data = client.get("/api/knowledge?scope=technical").json()
        assert list(data["files"]) == ["K8s-B.md"]
        data = client.get("/api/knowledge", params={"q": "报销"}).json()
        assert data["trace"][1]["count"] > 0
        assert all(c["source"] == "A.md" for c in data["chunks"])
        assert client.get("/api/knowledge?source=../.env").status_code == 404
        assert client.get("/api/knowledge?source=A.md").json()["chunks"]


def result(content):
    return AgentRuntime._result([
        ToolMessage(content=content, name="retrieve_knowledge", tool_call_id="1"),
        AIMessage(content="需要票据【来源：A.md】"),
    ])


def test_evidence_and_empty_results():
    assert result("【来源：A.md】\n保留原始票据")["evidence"] == [{"source":"A.md","text":"保留原始票据"}]
    assert "没有足够" in result("知识库中未找到与问题相关的内容")["answer"]
    assert "暂时不可用" in result("错误：服务中断")["answer"]


def test_stream_trace(corpus, monkeypatch):
    class Runtime:
        async def astream(self, messages, session_id):
            get_recorder().add(Step(node="tools", name="retrieve_knowledge", duration_ms=12,
                                    tool_args=[{"unused":"private-value"}]))
            yield {"tools": {"messages": []}}
            yield result("【来源：A.md】\n保留原始票据")

    with TestClient(app) as client:
        monkeypatch.setattr(app.state, "services_ok", True, raising=False)
        monkeypatch.setattr(app.state, "pipeline", object(), raising=False)
        monkeypatch.setattr(app.state, "runtime", Runtime(), raising=False)
        body = {"messages": [{"role":"user", "content":"报销？"}], "session_id":"trace"}
        stream = client.post("/api/chat/stream", json=body).text
        assert "event: done" in stream and '"duration_ms": 12' in stream and "保留原始票据" in stream
        assert "private-value" not in stream


def test_metrics():
    fake = SimpleNamespace(retrieve=lambda *a, **kw: [{"source":"B"}, {"source":"A"}])
    stats = run(pipeline=fake, cases=[{"id":1,"question":"问题","expected_source":"A"},
                                      {"id":2,"question":"无依据","should_refuse":True}], verbose=False)
    assert stats["mrr_at_k"] == 0.5
    assert stats["p95_ms"] >= stats["mean_ms"] >= 0


def test_vector_failure_uses_keywords():
    def unavailable(*a, **kw):
        raise RuntimeError("offline")
    pipeline = RetrievalPipeline(vector_store=SimpleNamespace(search=unavailable))
    pipeline.ensure_ready = lambda: None
    pipeline._prepare_keywords([dict(source=s, content=s, chunk_id=s) for s in ("报销票据", "旅游", "保险")])
    assert pipeline.retrieve("报销")[0]["source"] == "报销票据"
