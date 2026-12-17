"""MCP 工具服务：检索（知识库） + 业务库（HR 个人数据）。

运行方式（被 LangGraph agent 以 stdio 拉起）：python -m app.mcp.servers
单个工具通过 FastMCP 声明，天然支持跨语言/跨进程复用；进程内也可直接 import 调用。
"""

# 模块级注解一律惰性求值（PEP 563）。
# 为什么必须加：本模块有 `_pipeline: RetrievalPipeline | None = None`、
# `_records_cache: tuple[...] | None = None` 这类**模块级注解**，它们在导入期求值。
# 而测试会把 app.retrieval.pipeline.RetrievalPipeline monkeypatch 成 lambda，于是只要
# "首次导入 app.mcp.servers"发生在 patch 之后，就会抛：
#   TypeError: unsupported operand type(s) for |: 'function' and 'NoneType'
# 正常收集顺序下被别的用例掩盖（它们先导入了本模块），换个顺序/单跑一个文件就会红。
# 加上这个 future import 之后注解只是字符串，任何 patch 顺序都安全。
# （没有专门的回归用例守这一条：测试集里不存在针对该 patch 顺序的测试，
#  "全量测试在任意顺序下都过" 只是间接保证。改这里时请自己按 patch 顺序手动验一次。）
from __future__ import annotations

import json
import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from app.retrieval.pipeline import RetrievalPipeline

ROOT = Path(__file__).resolve().parents[2]
RECORDS_FILE = ROOT / "data" / "business" / "records.jsonl"

mcp = FastMCP("kbase-tools")
_pipeline: RetrievalPipeline | None = None
# records.jsonl 的解析缓存：文件小、但原先**每次调用都重读并重新 json.loads 一遍**，
# 而它在本进程生命周期内几乎不变（只有人手工编辑才会变）。缓存 kept 住 (mtime, size)，
# 文件被改过就自动失效——既能省掉每次调用的磁盘读，又不会让人改了数据却不生效。
_records_cache: tuple[tuple[float, int], list[dict]] | None = None

# 知识库只有"制度规则"；个人状态（年假剩余/报销进度等）在业务系统里。
# 这样 Agent 才需要"先查知识库拿规则 -> 再查业务库拿个人数据"两次工具调用。
DEFAULT_EMPLOYEE_RECORDS = [
    {
        "name": "张三",
        "annual_leave_total": 10,
        "annual_leave_remaining": 6,
        "overtime_balance_hours": 12,
        "latest_expense": {"date": "2026-08-12", "amount": 980, "status": "审批中"},
    },
    {
        "name": "李四",
        "annual_leave_total": 10,
        "annual_leave_remaining": 1,
        "overtime_balance_hours": 0,
        "latest_expense": {"date": "2026-08-20", "amount": 420, "status": "已打款"},
    },
    {
        "name": "王五",
        "annual_leave_total": 10,
        "annual_leave_remaining": 9,
        "overtime_balance_hours": 6,
        "latest_expense": None,
    },
]


def set_pipeline(pipeline: RetrievalPipeline) -> None:
    global _pipeline
    _pipeline = pipeline


def _ensure_records_file() -> None:
    if RECORDS_FILE.exists():
        return
    RECORDS_FILE.parent.mkdir(parents=True, exist_ok=True)
    RECORDS_FILE.write_text(
        "\n".join(
            json.dumps(record, ensure_ascii=False)
            for record in DEFAULT_EMPLOYEE_RECORDS
        )
        + "\n",
        encoding="utf-8",
    )


def _load_records() -> list[dict]:
    """读业务记录，按 (路径, mtime, size) 缓存。

    缓存键里**必须带路径**：单测会把 `RECORDS_FILE` 打到各自的 tmp_path，若只用 mtime+size，
    两个临时文件很容易撞上同一个键（新建文件大小相近），于是第二个用例会拿到上一个用例的缓存
    ——"改了数据却不生效"和"读到别人的数据"都属这一类。带上路径后，换文件必然换键。

    坏行不再让整把工具报错：某一行 JSON 写坏（手工编辑最常见）原先会让 `json.loads`
    抛异常、工具直接返回错误文本，用户看到的是"工具失败"而不是"第 N 行坏了"。
    现在跳过坏行并记明，其余记录照常可用。
    """
    global _records_cache
    path = Path(RECORDS_FILE)
    try:
        stat = path.stat()
    except OSError:
        return []
    key = (str(path.resolve()), stat.st_mtime, stat.st_size)
    if _records_cache is not None and _records_cache[0] == key:
        return _records_cache[1]

    try:
        # utf-8-sig：Windows 记事本保存的 "UTF-8 with BOM" 会在第一行 JSON 前留
        # \ufeff，导致首条记录被当成坏行跳过（用户看到的是"查无此人"）。
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        # 面向用户可编辑的数据文件：除了坏 JSON 行，还可能被存成 GBK/ANSI
        # （Windows 记事本默认编码就可能是 ANSI）。此前这里直接抛 UnicodeDecodeError，
        # 整个工具变成"工具失败"；现在按"读不到记录"处理，并说明文件与原因。
        print(
            f"[mcp] 无法以 UTF-8 读取 {path}：{type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        return []

    records: list[dict] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as exc:
            print(
                f"[mcp] {path.name} 第 {lineno} 行不是合法 JSON，已跳过：{exc}",
                file=sys.stderr,
            )
            continue
        if isinstance(item, dict):
            records.append(item)
        else:
            print(f"[mcp] {path.name} 第 {lineno} 行不是对象，已跳过", file=sys.stderr)
    _records_cache = (key, records)
    return records


@mcp.tool()
def retrieve_knowledge(question: str) -> str:
    """从企业知识库检索员工制度、产品 FAQ 和 Kubernetes 技术参考，返回带【来源：文件名】的片段。"""
    if _pipeline is None:
        return "错误：检索管道未初始化。"
    try:
        hits = _pipeline.retrieve(question, top_k=3)
    except Exception as exc:  # noqa: BLE001  # 工具契约：检索出错也返回可读错误文本，不向 MCP 传输层抛异常
        return f"错误：{exc}"
    if hits:
        from app.retrieval.keyword import tokenize
        terms = set(tokenize(question)) - {"什么", "怎么", "如何", "可以", "是否", "公司", "员工", "多少", "我们", "提供"}
        if terms and not any(terms.intersection(tokenize(h["content"] + " " + h["source"])) for h in hits):
            hits = []
    if not hits:
        return "知识库中未找到与问题相关的内容，请告知用户资料中暂无此信息。"
    parts = []
    for hit in hits:
        source = hit.get("source", "未知")
        parts.append(f"【来源：{source}】\n{hit['content']}")
    return "\n\n---\n\n".join(parts)


@mcp.tool()
def query_business_db(question: str) -> str:
    """查内部业务系统拿员工的个人状态数据：年假剩余天数、加班调休余额、最新报销单状态。
    只回答"个人数据"，不含制度规则（制度请调 retrieve_knowledge）。
    必须在问题里明确员工姓名；姓名缺失或有歧义时本工具会拒绝并说明原因，不会猜测默认员工。"""
    _ensure_records_file()
    records = _load_records()
    if not records:
        return "业务系统中暂无员工记录。"

    # 身份解析：只认"问题里出现的员工姓名"，且要求唯一。
    # 早期实现用 records[0] 兜底"没写姓名"的情况，会把张三的年假/报销金额当成提问人的数据返回
    # （静默错人）；多姓名时也只取列表里第一个命中，同样是静默错人。两者都改为显式拒绝。
    # 另注（演示边界）：本工具**没有鉴权**——它是把"问题文本"当身份来源，而非绑定会话用户，
    # 因此无法阻止用户询问他人数据。生产化应改为由会话层注入 user_id 并做行级过滤，
    # 该限制已在 README「已知取舍」写明，不对外宣称具备权限控制。
    # 按姓名去重（保序）：库里同一姓名出现两条记录属于**数据问题**，
    # 不该被判成"问题里有多个姓名"而拒绝回答（原先 len>1 直接拒绝，两张同名表 →
    # 用户永远问不到数据）。重复行本身交给数据侧去修。
    # 注意：匹配仍是**子串**匹配（`r["name"] in question`），所以"张伟明"会命中"张伟"——
    # 这个误伤风险已在 README「已知取舍」写明，生产化方向是实体抽取 + 唯一 ID。
    # name 也必须是字符串：records.jsonl 可被用户编辑，混进 {"name": 123}
    # 时 `123 in question` 会抛 TypeError，整把工具变成"工具失败"。
    matched_names = list(
        dict.fromkeys(
            r["name"]
            for r in records
            if isinstance(r.get("name"), str) and r["name"] and r["name"] in question
        )
    )
    if not matched_names:
        return (
            "无法确定员工身份：请在问题中明确员工姓名（例如“张三还剩几天年假”）。"
            "为避免返回他人数据，本工具不会猜测默认员工。"
        )
    if len(matched_names) > 1:
        return (
            f"问题中出现了多个员工姓名（{'、'.join(matched_names)}），身份不唯一，"
            "请一次只询问一位员工。"
        )
    # 与上面那行同一口径：这里也必须用 .get("name")——records.jsonl 是面向用户可编辑的数据文件，
    # 只要混进一条没有 name 键、且排在命中记录之前的行，直接下标就会 KeyError（工具直接报错）。
    matched = next(
        (
            r
            for r in records
            if isinstance(r.get("name"), str) and r.get("name") == matched_names[0]
        ),
        None,
    )
    if matched is None:  # 理论上 matched_names 已保证存在，防御性兜底
        return "业务系统中暂无可用的员工记录。"
    # 四个字段统一用 .get()。records.jsonl 是**面向用户可编辑的**数据文件，缺字段是常态
    # （手工加一行只写了姓名、从别处粘过来少了 latest_expense…）。原先只有 name 用了 .get()，
    # 缺其余键时工具直接 KeyError：用户看到的是"工具失败"，既不知道缺哪个字段，也无从修数据。
    # 现在取默认值 None，并把缺失字段显式说出来，由模型转告用户。
    fields = ("annual_leave_total", "annual_leave_remaining",
              "overtime_balance_hours", "latest_expense")
    payload: dict = {"employee": matched["name"]}
    payload.update({field: matched.get(field) for field in fields})
    missing = [field for field in fields if field not in matched]
    if missing:
        payload["note"] = (
            "该员工记录缺少字段：" + "、".join(missing)
            + "。请告知用户这几项数据缺失，不要猜测或推算。"
        )
    return json.dumps(payload, ensure_ascii=False)


if __name__ == "__main__":
    try:
        pipeline = RetrievalPipeline()
        pipeline.ensure_ready()
        set_pipeline(pipeline)
    except Exception as exc:  # noqa: BLE001
        # 这里**必须退出**，不能"照常起服务"。
        # 旧实现只往 stderr 打一行就 `mcp.run()`：父进程 create_runtime 只做工具表握手，
        # 看不到子进程里 `_pipeline is None`，于是 retrieve_knowledge 永远返回
        # "错误：检索管道未初始化。"，而 /api/health 依旧 ok、日志里只有一行 stderr。
        # 症状会被读成"知识库里没有这条"，而不是"工具根本没起来"——这是最难排查的一种。
        # 退出后父进程的 _spawn 会抛 ToolSessionUnavailable，用户看到的是
        # "工具暂时不可用"（真话），而不是一个伪造的空检索结果。
        print(
            f"[mcp] 检索索引初始化失败，本 server 无法提供 retrieve_knowledge：{exc}",
            file=sys.stderr,
        )
        sys.exit(1)
    mcp.run()  # 默认 stdio 传输：被 `python -m app.mcp.servers` 拉起
