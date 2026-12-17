import contextlib
import json
import logging
import os
import re
from pathlib import Path

from app.config import settings
from app.retrieval.chunker import DEFAULT_CHUNK_SIZE, DEFAULT_OVERLAP, split_documents
from app.retrieval.embedder import Embedder
from app.retrieval.hybrid import Reranker, hybrid_search, select_passages
from app.retrieval.keyword import BM25Index
from app.retrieval.loader import load_documents
from app.retrieval.vector_store import VectorStore

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DOCS_DIR = ROOT / "data" / "docs"


# 有明确组织归属的提问优先使用内部资料，技术名词与混合问题仍在全库检索。
_ORGANIZATION = re.compile(r"公司|贵司|本单位|内部制度|你们(?:的)?(?:系统|平台|服务|产品)|我们(?:的)?(?:系统|平台|产品)")
_CLUSTER = re.compile(
    r"kubernetes|k8s|kubelet|kubectl|pod|deployment|replicaset|daemonset|"
    r"statefulset|configmap|storageclass|ingress|集群|容器|编排|调度器|命名空间|持久卷",
    re.I,
)


class RetrievalPipeline:
    """装配 loader -> chunker -> vector_store(+BM25 sidecar)。

    index() 建索引；检索 = 向量 + BM25 RRF 合并，RERANK_ENABLED=true 时再重排。
    BM25 需要全文，因此建索引时额外落一份 chunks.jsonl sidecar，供后端起进程懒加载，
    避免每次启动都要把整库取出来重算。
    """

    def __init__(
        self,
        embedder: Embedder | None = None,
        vector_store: VectorStore | None = None,
    ):
        self.embedder = embedder or Embedder()
        self.vector_store = vector_store or VectorStore(self.embedder)
        self.reranker = Reranker() if settings.rerank_enabled else None
        self._bm25: BM25Index | None = None
        self._internal: BM25Index | None = None
        self._internal_sources: list[str] = []
        self._ready = False
        # 当前内存索引对应的 sidecar 指纹（mtime_ns + size）。
        # 服务是长驻进程、MCP 子进程也是长驻的：运行期间外部重建索引后，
        # 若不检查这个指纹，进程会一直用启动时读进来的旧 BM25 / 旧 collection。
        self._index_sig: tuple[int, int] | None = None

    def _prepare_keywords(self, chunks: list[dict]) -> None:
        self._bm25 = BM25Index(chunks)
        internal = [c for c in chunks if not c["source"].startswith("K8s-")]
        if 0 < len(internal) < len(chunks):
            self._internal = BM25Index(internal)
            self._internal_sources = sorted({c["source"] for c in internal})
        else:
            self._internal = None
            self._internal_sources = []

    # ---- 索引存取 -------------------------------------------------------
    @staticmethod
    def _sidecar_path() -> Path:
        return Path(settings.chroma_path) / "chunks.jsonl"

    @classmethod
    def _sidecar_signature(cls) -> tuple[int, int] | None:
        try:
            st = cls._sidecar_path().stat()
            return (st.st_mtime_ns, st.st_size)
        except OSError:
            return None

    def _load_chunks(self) -> list[dict] | None:
        """读 sidecar 解析成分块列表；**任何解析失败都返回 None**（视为"没有可用索引"）。

        为什么要吞异常而不是往上抛：`is_indexed()` 是"服务要不要自动重建索引"的唯一判据。
        如果 sidecar 被截断（index_docs.py 中途 Ctrl-C 就是这种情况）却在这里直接抛
        JSONDecodeError，is_indexed() 会一路 True → ensure_ready() 一路炸 → 服务对每个请求
        都回 503，而且**永远不会触发自动重建**，只能人工介入。这与本模块承诺的
        "索引不存在会自动建"正好相反（实测复现：sidecar 末行截断 → JSONDecodeError 常驻）。
        所以这里的口径是：读不出来 = 没有 = 让上层去重建。
        sidecar 现在也是原子发布的（见 index()），正常路径不会再产生半截文件。
        """
        try:
            raw = self._sidecar_path().read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None
        chunks: list[dict] = []
        seen_ids: set[str] = set()
        for line in raw.splitlines():
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                return None
            # 合法 JSON 不等于合法分块：缺 content/source 会让 BM25Index 在 ensure_ready
            # 里抛 KeyError，而 is_indexed() 仍为 True —— 服务对每个请求 503 且不自愈。
            if not isinstance(item, dict):
                return None
            content = item.get("content")
            source = item.get("source")
            chunk_id = item.get("chunk_id")
            if not isinstance(content, str) or not content:
                return None
            if not isinstance(source, str) or not source:
                return None
            if not isinstance(chunk_id, str) or not chunk_id:
                return None
            if chunk_id in seen_ids:
                return None
            seen_ids.add(chunk_id)
            chunks.append(item)
        return chunks or None

    def is_indexed(self) -> bool:
        """是否已有可用索引（sidecar 可读且向量数 == 分块数）。

        **读向量数用 `count_strict()`（读失败上抛），不用宽松的 `count()`**：
        `is_indexed()` 的 False 会触发 `index()`，而 `index()` 会先 unlink sidecar、
        再 reset collection。Chroma 瞬时读不出来（另一个进程持锁、卷抖动）被当成
        "索引不存在"，就从一个可恢复的读失败升级成**索引被删**，服务只能从零重建。
        所以"文件读不出来"仍然返回 False（那条路径已经区分得很清楚，见 _load_chunks），
        但"向量库读不出来"必须上抛，由上层按"暂时不可用"处理。

        `count_strict` 用 getattr 兜底是为了兼容测试替身（FakeStore 只有 count()）。
        """
        try:
            chunks = self._load_chunks()
        except Exception:  # noqa: BLE001  # sidecar 损坏等价于"没有索引"，交给上层自动重建
            return False
        if chunks is None:
            return False
        # 数量必须一致：只查 count>0 时，"旧 sidecar + reset 后只写入一半向量"
        # 会被误判为可用，向量路与 BM25 路从此各查各的。
        strict = getattr(self.vector_store, "count_strict", None)
        count = strict() if callable(strict) else self.vector_store.count()
        return count == len(chunks)

    def ensure_ready(self, auto_index: bool = False) -> None:
        """懒加载已有索引；auto_index=True 时若缺失则自动建索引（首次含模型下载）。"""
        if self._ready:
            # 外部重建索引（另一个进程写了新的 chunks.jsonl）后，内存里的 BM25 与
            # Chroma collection 句柄都可能已经过期。sidecar 指纹变化即视为"索引换代"，
            # 丢弃缓存后按下面的正常流程重新加载。
            if self._sidecar_signature() == self._index_sig:
                return
            self._ready = False
            self._bm25 = None
            invalidate = getattr(self.vector_store, "invalidate_cache", None)
            if callable(invalidate):
                invalidate()
        chunks = self._load_chunks()
        if chunks:
            count = self.vector_store.count()
            if count <= 0:
                raise RuntimeError(
                    "索引不一致：分块清单存在但向量库为空。请重跑 python scripts/index_docs.py"
                )
            if count != len(chunks):
                if auto_index:
                    self.index()
                    return
                raise RuntimeError(
                    f"索引不一致：分块清单 {len(chunks)} 条，向量库 {count} 条。"
                    "请重跑 python scripts/index_docs.py"
                )
            self._prepare_keywords(chunks)
            self._index_sig = self._sidecar_signature()
            self._ready = True
            return
        if auto_index:
            self.index()
            return
        raise RuntimeError(
            "索引不存在：请先运行 python scripts/index_docs.py（或让服务自动建索引）"
        )

    @staticmethod
    def _model_id() -> str:
        name = settings.fastembed_model if settings.embed_backend == "fastembed" else settings.embedding_model
        return f"{settings.embed_backend}:{name}"

    def sync(self, source_dir=None, method="recursive", chunk_size=DEFAULT_CHUNK_SIZE,
             overlap=DEFAULT_OVERLAP) -> dict:
        """保留未变分块的向量。只在停止服务后由一个写进程执行。"""
        directory = source_dir or DEFAULT_DOCS_DIR
        documents = load_documents(directory, strict=True)
        chunks = split_documents(documents, methods=(method,), chunk_size=chunk_size, overlap=overlap)
        if not chunks:
            raise ValueError("空语料不能覆盖现有索引")
        path = self._sidecar_path()
        marker = path.with_name("embedding.txt")
        previous = self._load_chunks()
        if (not previous or not marker.exists() or marker.read_text(encoding="utf8") != self._model_id()
                or self.vector_store.count_strict() != len(previous)):
            total = self.index(directory, method, chunk_size, overlap)
            return {"mode": "full", "total": total, "upserted": total}
        old = {row["chunk_id"]: row for row in previous}
        changed = [row for row in chunks if row != old.get(row["chunk_id"])]
        removed = sorted(old.keys() - {row["chunk_id"] for row in chunks})
        report = {"mode": "incremental", "total": len(chunks), "upserted": len(changed),
                  "removed": len(removed), "reused": len(chunks) - len(changed)}
        if not changed and not removed:
            return report
        if changed:
            self.embedder.embed([changed[0]["content"]])
        tmp = path.with_suffix(".jsonl.tmp")
        self._ready = False
        try:
            tmp.write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in chunks), encoding="utf8")
            # 写入中断时不保留过期清单，下次同步会走全量恢复。
            path.unlink()
            if changed:
                self.vector_store.add(changed)
            if removed:
                self.vector_store.remove(removed)
            if self.vector_store.count_strict() != len(chunks):
                raise RuntimeError("向量数不匹配，请重新建索引")
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
        return report

    def index(
        self,
        source_dir: str | Path | None = None,
        method: str = "recursive",
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        overlap: int = DEFAULT_OVERLAP,
    ) -> int:
        """全量重建索引，返回分块数。

        注意这里是**全量**语义：每次都把 source_dir 下所有文档重新解析、切分、入库，
        因此必须先清空 collection——否则换切分法（chunk_id 前缀变了）或同名文档变短
        （idx 数量变少）时，旧向量覆盖不到、会永久残留，导致"向量路召回旧切片、
        BM25 只有新切片"的两路口径不一致（详见 VectorStore.reset 的说明）。

        `chunk_size` / `overlap` 是**建索引时**的参数：chunk_id 里带 method 但不带它们，
        换值必须整库重建——本方法正是"先 reset 再全量写入"，所以调它即可，不需要手工删目录。
        """
        source_dir = source_dir or DEFAULT_DOCS_DIR
        documents = load_documents(source_dir)
        chunks = split_documents(
            documents,
            methods=(method,),
            chunk_size=chunk_size,
            overlap=overlap,
        )
        if not chunks:
            # 明确的报错，而不是把空列表塞给 BM25Index——rank_bm25 对空语料会除零，
            # 抛出来的 ZeroDivisionError 完全看不出是"语料是空的"。
            raise RuntimeError(
                f"切分结果为空（文档 {len(documents)} 篇）：检查 data/docs 下文档是否有内容"
            )
        # 重建期间先把内存态判为不可用：否则 reset/add 失败后 _ready 仍是 True、
        # _bm25 还指着旧分块，后续 retrieve() 会绕过 ensure_ready() 继续用旧 BM25
        # 配新向量（两路口径不一致，而且没人会去修）。
        self._ready = False
        self._bm25 = None

        # 破坏性操作（reset）之前，先把 embedding 模型加载起来——首次运行会下载模型，需要网络。
        #
        # 为什么必须前置：模型加载原本发生在 add() 里，而 add() 在 reset() **之后**。
        # 于是模型加载/下载失败时（离线、fastembed 缓存被清理、代理没开）向量库已经被清空，
        # 而 sidecar 还是旧的 → is_indexed()（sidecar 可读 + count>0）为 False，
        # ensure_ready() 立刻抛"索引不一致：分块清单存在但向量库为空"，
        # **服务对每个请求都失败且不会自愈**（自动重建只在"读不到 sidecar"时才触发，
        # 而 sidecar 完好）。已实测复现：清掉模型缓存后 index_docs.py 一跑，
        # 旧索引被清空、sidecar 留着 40 行，随后 eval.py 与 /api/chat 全部失败。
        #
        # 前置之后失败发生在任何破坏之前：旧索引原封不动，恢复网络重跑即可。
        # 用 getattr 探测而不是直接调 self.embedder.embed：单测会用哨兵对象顶替 embedder
        # 来单独验证"reset 先于 add"的顺序，那条路径不该被模型加载绊住。
        _warm_up = getattr(self.embedder, "embed", None)
        if callable(_warm_up):
            _warm_up([chunks[0]["content"]])
        sidecar = self._sidecar_path()
        sidecar.parent.mkdir(parents=True, exist_ok=True)
        # 先落临时文件再原子替换：直接把 json 一行行写进 chunks.jsonl 的话，
        # 中途中断（Ctrl-C、磁盘满、进程被杀）会留下**半截文件**——那正是上面
        # _load_chunks 要兜的损坏态。os.replace 在同一文件系统内是原子的：
        # 要么看到旧文件、要么看到完整的新文件，不存在"读了一半"的中间态。
        tmp = sidecar.with_suffix(".jsonl.tmp")
        invalidated = False
        try:
            tmp.write_text(
                "\n".join(json.dumps(c, ensure_ascii=False) for c in chunks),
                encoding="utf-8",
            )
            # 在破坏 collection 之前先撤掉旧 sidecar：此后任何一步失败（reset/add/
            # replace，含进程被杀）都会让 is_indexed() 为 False，从而自动重建；
            # 旧 collection 反正马上要被 reset，留着旧 sidecar 只会制造错配。
            with contextlib.suppress(FileNotFoundError):
                sidecar.unlink()
            invalidated = True
            self.vector_store.reset()
            self.vector_store.add(chunks)
            sidecar.with_name("embedding.txt").write_text(self._model_id(), encoding="utf8")
            os.replace(tmp, sidecar)   # 向量写成功之后才发布 sidecar
        except BaseException:
            # 清理临时文件；若已经撤掉旧 sidecar，确保失败后盘上不会留下"旧清单 + 新向量"。
            with contextlib.suppress(OSError):
                tmp.unlink()
            if invalidated:
                with contextlib.suppress(OSError):
                    sidecar.unlink()
            raise
        self._prepare_keywords(chunks)
        self._index_sig = self._sidecar_signature()
        self._ready = True
        print(
            f"[index] {len(documents)} 篇文档 -> {len(chunks)} 个分块 "
            f"({method}, chunk_size={chunk_size}, overlap={overlap}), 已写入 {sidecar}"
        )
        return len(chunks)

    # ---- 检索 -----------------------------------------------------------
    def retrieve(self, query: str, top_k: int = 3, route: str = "hybrid") -> list[dict]:
        """检索入口。

        route 是给**消融实验**用的（scripts/eval.py --route），单路始终在全库运行：
          - "hybrid"（默认）：向量 + BM25 默认各粗召回至少 10 条 → 分块与来源 RRF 融合 → 取 top_k，
            企业归属明确的非集群问题优先检索内部资料，开了 RERANK_ENABLED 时再重排；
          - "vector" / "bm25"：只走单路（不粗召回、不融合）——这是 README「检索路消融」表里
            "仅向量 0.875 / 仅 BM25 0.964"的口径。
        """
        self.ensure_ready()
        # top_k 必须是正整数。负数不是"不限制"：`merged[:top_k]` 会变成
        # "去掉最后 |top_k| 条"，在 60 条金标上能刷出 100% 命中率的假结果
        # （实测 `eval.py --top-k -1` 三条路都是 1.0000）；0 则永远命中 0 条。
        if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k <= 0:
            raise ValueError(f"top_k 必须是正整数，收到 {top_k!r}")
        if route == "vector":
            return self.vector_store.search(query, top_k=top_k)
        if route == "bm25":
            return self._bm25.search(query, top_k=top_k)
        if route != "hybrid":
            raise ValueError(f"未知 route={route!r}，可选 hybrid / vector / bm25")
        # 小窗口使用同一候选池，否则仅增大展示条数也会改变两路交集和前三名。
        k = max(10, top_k * 3 if self.reranker is not None else top_k)
        internal = self._internal and _ORGANIZATION.search(query) and not _CLUSTER.search(query)
        keywords = self._internal if internal else self._bm25
        try:
            if internal:
                vector_hits = self.vector_store.search(query, top_k=k, sources=self._internal_sources)
            else:
                vector_hits = self.vector_store.search(query, top_k=k)
        except Exception:
            logging.getLogger(__name__).warning("向量检索失败，回退关键词检索", exc_info=True)
            return [h for h in keywords.search(query, top_k=k) if h.get("score", 0) > 0][:top_k]
        keyword_hits = keywords.search(query, top_k=k)
        merged = hybrid_search(vector_hits, keyword_hits)
        if self.reranker is not None:
            try:
                return self.reranker.rerank(query, merged, top_k=top_k)
            except Exception:
                logging.getLogger(__name__).warning("重排失败，保留融合结果", exc_info=True)
        return select_passages(merged, keyword_hits, top_k)
