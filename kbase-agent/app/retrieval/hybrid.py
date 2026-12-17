from app.config import settings


class Reranker:
    """bge-reranker（opt-in，依赖 torch）。仅在 RERANK_ENABLED=true 时实例化。

    OOP 角度：这是真正的"类"——model 是一次性懒加载的重量级资源，实例持有它避免
    每次重排都重建模型（对象即状态；若用模块函数就只能靠全局单例，反而不如类干净）。
    Reranker 与 vector/keyword 检索解耦：pipeline 侧先 hybrid_search() 粗召回，
    再（可选）rerank 精排，是"粗召回->精排序"两段式。
    """

    def __init__(self, model_name: str = settings.rerank_model):
        self.model_name = model_name
        self.model = None

    def _ensure_model(self) -> None:
        if self.model is None:
            try:
                from FlagEmbedding import FlagReranker
            except ImportError as exc:
                raise RuntimeError(
                    "rerank 需要 FlagEmbedding（torch）。先 pip install -e \".[embed]\""
                ) from exc
            self.model = FlagReranker(self.model_name, use_fp16=False)

    def rerank(self, query: str, candidates: list[dict], top_k: int = 3) -> list[dict]:
        """对候选按与 query 的相关性重排，返回重新排序后的 top_k 条。"""
        # 先判空再加载模型：0 命中时没有东西可重排，不应该为此加载几 GB 的
        # FlagReranker；更不该在未安装可选依赖时把"本来能返回空结果"变成工具报错。
        if not candidates:
            return []
        self._ensure_model()
        pairs = [[query, c["content"]] for c in candidates]
        scores = self.model.compute_score(pairs)
        if hasattr(scores, "tolist"):  # numpy
            scores = scores.tolist()
        # FlagReranker 对**单条** pair 常直接返回 float，而不是 list；此时 float 没有
        # tolist()，直接 zip(candidates, scores) 会抛 "float is not iterable"。
        # 候选只剩 1 条时（top_k=1、或粗召回只命中一段）这是必然路径，于是"打开 rerank
        # 反而更容易 500"——与它要解决问题的方向正好相反。
        if isinstance(scores, (int, float)):
            scores = [float(scores)]
        # strict=True：reranker 返回的分数必须与候选一一对应。静默截断会让
        # "候选 5 条、分数 3 条"变成只重排前 3 条，而且没有任何报错。
        ranked = sorted(
            zip(candidates, scores, strict=True), key=lambda pair: pair[1], reverse=True
        )[:top_k]
        return [
            {**candidate, "score": round(float(score), 4)} for candidate, score in ranked
        ]


def hybrid_search(vector_hits: list[dict], keyword_hits: list[dict]) -> list[dict]:
    """向量 + BM25 结果按 chunk_id 合并去重，用 RRF（倒数排名融合）打分。

    输入两侧都应带 chunk_id / content / source；输出按 rrf_score 降序并去重（同一 chunk_id
    若两路都命中会各贡献一份 rrf_score 叠加，因此自然靠前——这是 RRF 想要的效果）。

    RRF 公式：score = Σ 1/(k + rank)，k 取常数 60。
    相比"两路 score 加权平均"的优势：
      - 不需要调两路分数如何归一化（向量 cosine 与 BM25 得分量纲完全不同，无法直接相加加权）；
      - 只看"排序位置"不看绝对分，对顺序噪声鲁棒；同一段在两路都排得靠前 => 分最高。
    局限：RRF 会丢失"分数大小"信息（满分 top1A + 半score top3B 可能打平），本项目用它
    做"查得全"的粗召回，语义精度后续交给可选 rerank。
    """
    merged: dict[str, dict] = {}
    for hits in (vector_hits, keyword_hits):
        for rank, hit in enumerate(hits, start=1):
            cid = hit.get("chunk_id")
            if not cid:
                continue
            record = merged.setdefault(
                cid,
                {
                    "chunk_id": cid,
                    "content": hit.get("content", ""),
                    "source": hit.get("source", ""),
                    "rrf_score": 0.0,
                },
            )
            record["rrf_score"] += 1.0 / (60 + rank)
    # 长文档两路可能命中同一篇的不同段落。每路只取该文档的最高排名，
    # 只将来源共识用于该文档的最佳段落，避免按文档长度重复加分。
    source_scores: dict[str, float] = {}
    for hits in (vector_hits, keyword_hits):
        seen = set()
        for rank, hit in enumerate(hits, start=1):
            source = hit.get("source")
            if source and hit.get("chunk_id") and source not in seen:
                seen.add(source)
                source_scores[source] = source_scores.get(source, 0.0) + 1.0 / (60 + rank)
    ranked = sorted(merged.values(), key=lambda item: item["rrf_score"], reverse=True)
    for item in ranked:
        consensus = source_scores.pop(item["source"], 0.0)
        # 两路命中同一段的证据强于仅命中同一篇。异段只计一半增量。
        if consensus > item["rrf_score"]:
            item["rrf_score"] += (consensus - item["rrf_score"]) / 2
    return sorted(ranked, key=lambda item: item["rrf_score"], reverse=True)


def select_passages(ranked: list[dict], keywords: list[dict], top_k: int) -> list[dict]:
    """前三段全来自同一文件时，优先展示另一个有关键词匹配的来源。"""
    if top_k < 3 or len(ranked) < 4 or len({item["source"] for item in ranked[:3]}) != 1:
        return ranked[:top_k]
    for hit in keywords:
        if hit["source"] == ranked[0]["source"] or hit.get("score", 0) <= 0:
            continue
        idx = next((i for i, r in enumerate(ranked) if r["chunk_id"] == hit["chunk_id"]), None)
        if idx is not None:
            # 将新来源插到第三位，原第三位后移。先确定顺序，最后截取。
            result = ranked.copy()
            result.insert(2, result.pop(idx))
            return result[:top_k]
    return ranked[:top_k]
