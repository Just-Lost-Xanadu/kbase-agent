from pathlib import Path

import chromadb

from app.config import settings
from app.retrieval.embedder import Embedder


class VectorStore:
    """Chroma 持久化向量库（开发用；生产可切 Milvus / ES，README 已注明换 collection 层即可）。

    它封装了"对 embedding 结果的存取"，对外只暴露 count/search/add 三个动作——上层的
    RetrievalPipeline 不关心底层是 Chroma 还是别的库，切后端对上层透明（"持久化存储"被隔离成
    一个可替换的组件，而不是散落在各函数里，这是把它做成类而非模块函数的核心理由）。

    懒加载设计：_client/_collection 延迟到首次访问才初始化（chromadb.PersistentClient 会启动
    本地系统），避免 import 阶段就拉起 Chroma——冷启动只在真正需要向量库时才发生。
    embedder 由 __init__ 注入（依赖注入），便于单测时换一个假 embedder。
    """

    def __init__(self, embedder: Embedder):
        self.embedder = embedder
        self._client = None
        self._collection = None

    @property
    def client(self) -> chromadb.ClientAPI:
        if self._client is None:
            path = Path(settings.chroma_path)
            path.mkdir(parents=True, exist_ok=True)
            self._client = chromadb.PersistentClient(path=str(path))
        return self._client

    def _ensure_collection(self) -> None:
        if self._collection is None:
            self._collection = self.client.get_or_create_collection(
                name=settings.collection_name,
                metadata={"hnsw:space": "cosine"},
            )

    def invalidate_cache(self) -> None:
        """丢弃当前 collection 句柄（不删数据），下次访问重新 get_or_create。

        服务运行期间外部重建索引（index_docs.py / eval.py --sweep-chunk-size）时，
        旧句柄可能指向已被删除的 collection；上层检测到 sidecar 变化后调用这里，
        让检索重新拿到新 collection，而不是继续查旧向量。
        """
        self._collection = None

    def reset(self) -> None:
        """删掉整个 collection（全量重建索引前调用）。

        为什么必须有：chunk_id 是 `source#method#idx`，**带了 method 但不带 chunk_size/overlap**。
        于是两种常见改动会留下覆盖不到的旧向量：
          1. 换切分法（recursive → fixed）：id 前缀不同，upsert 覆盖不到 → 新旧切片长期共存；
          2. 同名文档被替换成更短的版本：新 idx 数量变少 → 尾部旧切片残留。
        后果不只是"多占空间"：向量路会召回旧切片，而 BM25 的 sidecar（chunks.jsonl）是整份
        覆盖写的、只有新切片 —— **两路检索口径不一致，RRF 融合的是两个不同的候选池**，
        用 `recursive`/`fixed` 做对比实验得到的结论直接失效。
        （已实测：先 recursive 再 fixed，向量库 23 条而 sidecar 13 条，库内 method 分布为
        {'recursive': 10, 'fixed': 13}。）

        为什么先判存在、而不是 `delete_collection` 后再 `except Exception: pass`：
        吞掉所有异常只在"collection 本来就不存在"时是等价的；文件被占用/权限/磁盘错误
        同样会抛异常，被吞掉之后 `self._collection = None` 会让随后的 add() 重新
        `get_or_create_collection` 拿到**同一个旧 collection** 去 upsert —— 上面那段
        "旧切片永久残留、两路口径不一致"就会以"日志显示成功"的方式静默发生。
        所以这里只把"不存在"当成功，其余异常照常上抛（失败要能看见）。
        """
        if self._collection_exists():
            self.client.delete_collection(name=settings.collection_name)
        self._collection = None

    def _collection_exists(self) -> bool:
        """collection 是否已存在。列举本身失败属于真实故障，直接上抛，不能当成"不存在"。"""
        return any(
            collection.name == settings.collection_name
            for collection in self.client.list_collections()
        )

    def count(self) -> int:
        """当前 collection 的向量条数；读不出来按 0 处理。

        这个宽松语义只留给"不区分失败与为空也无所谓"的调用方。真正需要区分的场合
        （`is_indexed()` 决定要不要**删掉 sidecar 重建索引**）请用 `count_strict()`：
        Chroma 抖动被读成 0 时，宽松版会让服务误以为索引不存在，进而 unlink sidecar +
        reset collection —— 一次瞬时故障就升级成索引丢失。
        """
        try:
            return self.count_strict()
        except Exception:  # noqa: BLE001
            return 0

    def count_strict(self) -> int:
        """向量条数；读不出来就抛异常（不吞）。

        与 `count()` 分开而不是加个参数：`count()` 的宽松语义是给测试替身与旧调用方的，
        而"读失败必须上抛"这条要能被 `is_indexed()` 明确地选到。
        """
        self._ensure_collection()
        return self._collection.count()

    def add(self, chunks: list[dict]) -> None:
        """把分块连同 metadata（source / chunk_id / method）写入向量库。

        用 upsert（按 chunk_id 幂等覆盖）：重复建索引 / 增量新增不会因
        id 冲突报错（Chroma add 对已存在 id 会抛错）。
        """
        self._ensure_collection()
        # 限制单批向量和文档的内存占用，同时遵守 Chroma 的写入上限。
        batch_size = min(32, self.client.get_max_batch_size())
        for offset in range(0, len(chunks), batch_size):
            batch = chunks[offset:offset + batch_size]
            documents = [c["content"] for c in batch]
            self._collection.upsert(
                ids=[c["chunk_id"] for c in batch],
                documents=documents,
                embeddings=self.embedder.embed(documents),
                metadatas=[
                    {key: c[key] for key in ("source", "chunk_id", "method")}
                    for c in batch
                ],
            )

    def remove(self, ids: list[str]) -> None:
        self._ensure_collection()
        size = min(500, self.client.get_max_batch_size())
        for start in range(0, len(ids), size):
            self._collection.delete(ids=ids[start:start + size])

    def search(self, query: str, top_k: int = 5, *, sources: list[str] | None = None) -> list[dict]:
        """query -> dense 检索，返回 [{'content','source','chunk_id','distance'}]。"""
        self._ensure_collection()
        query_vec = self.embedder.embed_query(query)
        result = self._collection.query(
            query_embeddings=[query_vec],
            n_results=top_k,
            where={"source": {"$in": sources}} if sources else None,
            include=["documents", "metadatas", "distances"],
        )
        hits: list[dict] = []
        if result["ids"]:
            for i in range(len(result["ids"][0])):
                meta = result["metadatas"][0][i] or {}
                hits.append(
                    {
                        "content": result["documents"][0][i],
                        "source": meta.get("source", ""),
                        "chunk_id": meta.get("chunk_id", ""),
                        "distance": float(result["distances"][0][i]),
                    }
                )
        return hits
