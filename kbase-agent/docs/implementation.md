# kbase-agent 实现与排查

[开发指南](../README.md) · [来源维护](operations.md) · [实验记录](experiments.md)

文件路径与命令均以含 `pyproject.toml` 的项目子目录为基准。历史耗时仅反映当时的本地环境。

## 目录结构

```
app/
  config.py            # 环境配置（DeepSeek 主，OpenAI 兼容层模型无关）
  auth.py              # 最小鉴权：HTTP Basic（只设一个变量会拒绝启动）
  main.py              # FastAPI 入口（懒加载资源）
  services.py          # 检索管道 + Agent runtime 懒加载与进程内缓存
  store.py             # 会话/消息记录 + run_traces 观测表（读历史/观测接口数据源）
  observability.py     # 轻量 trace：节点耗时/token/成本（contextvars，不侵入 LangGraph state）
  api/
    knowledge.py       # 本地关键词检索与来源查看
    chat.py            # 请求/响应模型(内联) + POST /chat（同步）+ POST /chat/stream（SSE 节点级流式）
  retrieval/
    loader.py          # 文档解析 md/txt/docx/xlsx/pdf（文本层抽取，_ 前缀忽略）
    chunker.py         # fixed vs recursive 切分
    embedder.py        # 默认 FastEmbed(ONNX 免 torch)，可切 bge-m3
    vector_store.py    # Chroma（开发；生产可换 Milvus/ES）
    keyword.py         # BM25 关键词索引（纯 Python）
    hybrid.py          # 向量 + BM25 走 RRF 合并 + 可选 rerank
    pipeline.py        # 装配入口：index / sync / retrieve / 懒加载
  agent/
    graph.py           # AgentState(内联) + LangGraph StateGraph + LLM 工厂(make_llm) + SqliteSaver(checkpoint) + 护栏 + MCP 接线
  mcp/
    servers.py         # FastMCP：retrieve_knowledge / query_business_db（HR 个人数据）
  guardrails.py        # 轮次/超时/工具输出截断/重复调用检测
  data/
    docs/                # 知识库语料：120 篇 Kubernetes 资料和 39 篇合成企业制度/FAQ（含 docx/xlsx/pdf 三种格式样例），统一分块入库（_ 前缀忽略）
    business/            # 业务系统个人数据（首次调用自动生成示例）
    checkpoints.sqlite   # 会话 checkpoint + 消息记录（自动生成；.gitignore 已忽略 *.sqlite）
eval/                  # 60 条评测集（含多跳/冲突/应拒答）+ 指标（评测脚本在 scripts/eval.py、scripts/eval_e2e.py）
scripts/               # manage_docs.py / index_docs.py / eval.py / eval_e2e.py / demo_agent.py
static/                # 单文件演示前端（index.html，无构建，打开即聊）
tests/                 # 解析、检索、工具调用、会话与接口回归测试
start.bat / start.ps1  # Windows 一键启动（建 venv → 装依赖 → 建索引 → 起服务）
requirements.lock      # 已验证可跑的依赖组合（langgraph 1.2.x / langchain-core 1.6.x，Python 3.12）
Dockerfile             # 运行镜像；首次启动自动建索引，索引/模型/会话放 /app/state 卷
docker-compose.yml     # 一条命令起服务 + healthcheck + 最小鉴权
docker/entrypoint.sh   # 容器入口：缺索引时先建索引，再起 uvicorn
docs/
  eval-reports/        # 评测报告（baseline.json 基线 + fullrun-verify.json 复核，可被 --compare 引用）
  screenshots/         # 演示截图
```

## 索引与评测命令

以下命令按需单独运行。重建前先停止使用索引的服务，重算历史报告前请备份。端到端与多轮评测会调用外部服务。

```bash
python scripts/index_docs.py                     # 建索引（首次会下载 ~几十MB ONNX embedding）
python scripts/eval.py                           # 跑 60 条检索层评测（命中率/引用准确率，离线零成本）
python scripts/eval.py --route vector            # 消融：只跑向量路
python scripts/eval.py --route bm25              # 消融：只跑 BM25 路
python scripts/eval.py --sweep-k                 # 消融：扫 top_k=1,2,3,5 × 三路
python scripts/eval.py --sweep-chunk-size        # 消融：扫 chunk_size=300,400,800,1600 × 三路
python scripts/index_docs.py --chunk-size 400    # 换切分粒度（建索引参数，会整库重建）
python scripts/index_docs.py --method fixed      # 换切分法（recursive <-> fixed）
python scripts/eval_e2e.py --reanalyze --tag corpus-v2   # 离线重算并覆盖指定报告，先备份
python scripts/eval_e2e.py --reanalyze --all     # 批量重算（会就地改写全部报告，先备份）
python scripts/demo_agent.py "张三还剩几天年假？"  # 命令行跑一遍完整 Agent
python scripts/eval_e2e.py --limit 5     # 端到端回归（真实调 API，判回答/引用/成本）
python scripts/eval_multi_turn.py        # 多轮 / 工具边界冒烟（不并入 60 条分母）
```

> 建索引、检索评测和离线报告重算无需对话服务密钥。报告重算会覆盖指定文件。对话、端到端评测和多轮测试会调用外部服务。
>
> 推送与合并请求触发[持续集成](../../.github/workflows/ci.yml)，检查单元测试、建库、企业题检索指标和技术题段落命中率。若要测试真实对话，在仓库配置 `DEEPSEEK_API_KEY` 后手动运行工作流并勾选 `live_tests`。

## 对话接口与来源字段

API：
- `GET /api/health`：存活探针，**不依赖 key / 索引**——503 排查时先打它，能区分"服务没起来"和"Agent 引擎没就绪"。
- `POST /api/chat`：同步返回 `{answer, sources, retrieved_sources, tool_calls, unverified_sources}`。
- `POST /api/chat/stream`：SSE 逐步下发节点增量，`done` 事件带最终答案、两个来源字段、
  `tool_calls` 与 `unverified_sources`。
- `GET /api/sessions` / `GET /api/sessions/{session_id}/messages`：读会话列表与历史消息（给前端"历史会话"用）。
  历史消息除 `sources` 外还返回 `retrieved_sources` / `tool_calls` / `unverified_sources`，
  刷新页面后"查无此据""本轮未检索"仍按实时响应的同一套口径渲染（旧消息没有这些列时为 `null`/`[]`）。
- `GET /api/runs` / `GET /api/runs/{id}`：运行 trace（耗时/token/成本/错误 + 节点级 steps）。
  detail 还带 `sources` / `retrieved_sources` / `unverified_sources` / `tool_calls`——与 `/api/chat`
  同一套引用口径；`unverified_sources` 为 `null` 表示该行是尚未采集此字段的旧数据，不是"查过且为空"。
- 请求体：`{messages:[{role,content}], session_id?, request_id?}`。**同一 session 请只追加最新一条消息**（LangGraph 按 thread 自动拼历史，避免重复）。
- **会话持久化**：Agent checkpoint（AsyncSqliteSaver）与消息记录共用 `data/checkpoints.sqlite`（WAL），**服务重启可续聊、历史可读**。

> **两个来源字段是两个不同的问题，不要混用**（实测差值不是个例，而是常态）：
> - `sources` = **答案正文里真实标注的【来源：X】**，即"答案引用了哪些来源"；
> - `retrieved_sources` = **本轮工具返回过的来源**（top_k 命中），即"检索到了什么"。
>
> 复核 `/api/runs` 里带来源的 trace：**检索口径 ≥ 答案引用口径，没有一条更少**——本地库
> 2026-09-23 快照实测 13 条新口径 trace 中 **6 条 `retrieved_sources` 多于答案实际引用、7 条相等、
> 0 条更少**（例：`retrieved_sources=['员工手册_示例.md','入职转正与离职制度_示例.md']`，而正文只标了
> `【来源：员工手册_示例.md】`）；改口径之前也复核过同向结论（当时 9 条 trace、9 条都多 1 条）。
> 本版本之前 `sources` 走的是"检索口径"，前端却把它渲染成
> "来源："标签——等于每一轮都替答案多声明一篇引用。对一个主打"引用溯源"的项目这是硬伤，
> 所以把 `sources` 改成引用口径、检索口径另起名字返回，信息不丢、语义不再混淆。
> 前端也据此分两行渲染：**"引用：X"** 与弱化的 **"本轮命中未引用：Y"**。
>
> **历史行的口径提示**：`retrieved_sources` 是后加的列，**`GET /api/runs/{id}` 里
> `retrieved_sources` 为 `null` 的行是旧数据**——那一行的 `sources` 存的是**检索口径**（当时的字段
> 语义），不是引用口径。按 `retrieved_sources` 是否为空即可区分两种口径，不要拿旧行的 `sources`
> 当"答案引用了什么"用。

> **`tool_calls`：给上面两个字段消歧的第三个字段**（本轮实际执行的工具调用次数）。
> 多轮续聊时模型可能**直接凭上下文作答、一次工具都不调**——实测存在：同一 session 第一轮问过
> 年假，第二轮问"再重复一遍刚才的答案"，模型直接复述，`steps` 里只有 `agent`、没有 `tools`。
> 此时 `retrieved_sources` 为空，**但答案正文仍写着【来源：员工手册_示例.md】**——那是历史轮次
> 留下的引用，本轮并没有检索。只给两个列表时，消费方分不清：
>
> | 情形 | `retrieved_sources` | `tool_calls` | 含义 |
> |---|---|---|---|
> | 检索了、也命中了 | 非空 | ≥1 | 正常 |
> | 检索了、但没命中 | 空 | ≥1 | 召回问题（该说"资料中没有"） |
> | **本轮根本没检索** | 空 | **0** | 答案里的【来源：】来自历史轮次，**本轮没有证据** |
>
> 前端据此在"引用：X"下再加一行弱化提示：**"本轮未检索，以上引用来自之前的对话"**——
> 对一个主打"引用溯源"的项目，"这条引用有没有本轮的检索证据"是首先要讲清楚的一点。

> **`unverified_sources`：查无此据的引用**（答案标了【来源：X】，但本轮检索并没有返回过 X）。
> 这一条来自**实测到的缺陷**：一次问"张三还剩几天年假？"的对话里，
> 两次工具调用**都成功**（`retrieve_knowledge` 23ms、`query_business_db` 24ms，trace 里 `ok=True`、
> 无 error），`retrieved_sources` 里也确实有《员工手册》——但模型在答案里写的引用是：
>
> ```
> 【来源：业务系统个人数据查询结果（知识库检索失败,无制度文件可引用）】
> ```
>
> 括号里那句话描述的是**一件没有发生过的事**（知识库检索并没有失败）。而修复前
> `_parse_citations` 只是照抄模型写的字，于是这个"假来源"被当成正常引用返回给前端。
> 对一个把"引用溯源"当核心卖点的项目，这比"引用多了/少了"严重得多：它把一次正常检索
> 说成了失败，还把这句话冒充成了来源名。
>
> 现在的口径：**引用必须出现在本轮工具真正返回过的来源里**，否则进 `unverified_sources`。
> - 基准用"本轮检索到的文件集合"而不是"语料文件全集"：检索跑在 MCP 子进程里，文件名在 API 层
>   不可见，要拿全集就得再开一次 IO；而"本轮有没有检索到它"本来就是这两个字段要回答的问题。
>   这个判据也更严——即便语料里真有《员工手册》，若本轮没检索到，那条引用同样**没有本轮证据**。
> - **查无此据的条目仍留在 `sources` 里**，不替模型删改："答案写了什么"这个事实要留住，
>   消费方按 `unverified_sources` 就能看出哪些引用站不住。前端用红色单独一行标出
>   **"⚠ 查无此据：X（本轮检索未返回该来源）"**。
> - **三态口径，别混成一种**：① 本轮没调检索、或检索工具故障（`错误：` / 超时 / 会话不可用）
>   → 不做判定，该字段为空；② 检索成功但 **0 命中** → 此时所有引用都**没有本轮证据**，
>   全部进 `unverified_sources`（这是旧实现的漏洞：把"检索了但没命中"当成"没检索"放过了）；
>   ③ 检索成功且有命中 → 逐条比对。工具业务错误现在也会把 trace 的 `ok` 标成 `False`，
>   不再伪装成一次成功调用。
> - 它同样**不测**"引用得对不对"：一条引用能被验证，只说明"本轮确实检索到了这篇"，
>   不说明"答案对该篇的转述是准确的"。所以它是一个**可验证性**字段，不是"引用准确率"。

例如，提问「张三还剩几天年假，能全部结转吗？」时，系统可用 `retrieve_knowledge` 查制度，用 `query_business_db` 查询张三的示例记录。若未指明员工，系统会先说明制度并请用户补充姓名。

## Agent 决策流程

```mermaid
flowchart TD
    A[用户输入] --> B[LangGraph agent 节点]
    B --> C{"是否需要工具？"}
    C -- 是 --> D[调用 MCP 工具<br/>retrieve_knowledge 查规则 / query_business_db 查个人数据]
    D --> E{有答案且不再需工具?}
    E -- 否 --> B
    E -- 是 --> F[生成回答 + 引用来源]
    C -- 否 --> F
    F --> G[SSE 节点级流式返回前端]
    B -. 护栏 .-> H[max_steps 提示 / recursion_limit /<br/>单步超时 / 输出截断 / 重复调用检测]
    H -. 提示层 max_steps 收敛 .-> F
    H -. 框架层 recursion_limit 触发 .-> I["中止本轮并返回错误（HTTP 502）"]
```

## 设计要点

- **框架**：LangGraph 有状态图、SQLite 断点续聊（AsyncSqliteSaver + WAL，重启不丢会话；高并发生产可换 Postgres）；选 LangGraph 而非预制 Agent 函数，是为了拿到显式状态、checkpoint 与精细护栏。
- **MCP**：工具经 `langchain-mcp-adapters` 以真 MCP（stdio 子进程）接入，不是手写 function calling 的装饰——工具与编排解耦，天然可跨语言复用。**一个 runtime 常驻一个 stdio 会话**（`MultiServerMCPClient.session()` + `load_mcp_tools(session)`），而不是每次调用新起子进程：实测同一台机器上 `retrieve_knowledge` 单次 **3782→12ms**（首次 683ms 付子进程内冷加载），两把工具并发 **17ms**。会话失效（子进程被 OOM/杀掉）时按**传输层异常**判定并重建，一次调用内只重试一次；工具业务报错绝不触发重建。
- **一批工具调用并发执行 + 整轮复用同一个 MCP 会话**：模型在一次 assistant 消息里给出多个 `tool_call`（例如"先查制度规则 + 再查个人数据"），本就表示它们互不依赖；`tools_node` 用 `asyncio.gather` 并发跑，而不是 `for … await` 串行相加。并发化最容易顺手拆掉的护栏是"批内重复调用判重"（串行实现里第二个相同调用会被第一个刚写进 history 的 key 拦下），所以现在是**先整批派单判重、再并发执行、最后按模型给的原序组装消息与 trace**——`tests/test_units.py::test_tools_node_runs_batch_concurrently_and_still_dedupes` 把这三件事一起锁住。
  - **口径校正（重要）**：客户端用 `asyncio.gather` 并发**派单**，但 `app/mcp/servers.py`
    里的两把工具是同步函数，FastMCP 1.x 会直接在 MCP 子进程的事件循环里调用它们——
    因此**同一 server 内的实际执行仍是串行**。`17ms` 只能说明两次调用都很短，不能证明
    两个工具在并行干活。`8127ms → 4663ms` 是历史上"每次调用新起一个 stdio 子进程"时的
    测量（那时并发确实让两个子进程同时启动）；改成常驻会话后，延迟收益主要来自
    "不再重复付解释器启动 + 依赖导入"，而不是工具执行并行。若以后确需工具级并行，
    应把工具改成 `async def` 并用 `asyncio.to_thread` 承载同步检索。
  - 并发只解决"多个调用之间"，不解决"每次调用都要新起子进程"。真正的延迟大头是后者：`get_tools()` 返回的工具**无会话**，它的 `ainvoke` 内部会 `create_session` 新起一个 stdio 子进程、握手、调用、关掉——于是每次工具调用都要重付"解释器启动 + `import chromadb/onnxruntime`（约 3.0s）+ 子进程内冷加载 BM25/Chroma（约 0.68s）"。改成**常驻会话**后实测：`retrieve_knowledge` 首次 683ms、之后 **11~12ms**，两把工具并发 **17ms**。这把"每轮 1~2 次工具调用"从约 3.7~7.5s 压到约 15~700ms，端到端 p50 因此由约 6.6s 降到约 2s。
  - 常驻会话自带的失败面（子进程死掉）也一并处理：只在**传输层异常**（`anyio.ClosedResourceError` / `BrokenResourceError` / `EndOfStream`，及 SDK 换异常类型时的等价文本）时把当前代会话判死并重建，单次调用内重试一次；工具业务报错（检索异常、业务库没这个人）**不会**触发重建——否则一次正常报错会被放大成一次子进程重启。回归测试：`test_tool_session_reuses_one_session_for_many_calls` / `test_tool_session_rebuilds_only_on_transport_failure` / `test_tools_node_self_heals_when_session_dies` / `test_tools_node_does_not_rebuild_session_on_business_error`。
- **RAG**：混合检索（向量 + BM25 做 RRF）做粗召回 + 可选重排 + 引用溯源；**语料 39 篇 / 40 分块，检索层有真实区分度**（仅向量 0.875、仅 BM25 0.964、RRF 0.982），坏例能说清差在哪一条、为什么差。
- **工程化**：SSE 节点级流式、护栏（死循环/超时/上下文截断/重复调用）、懒加载与多轮状态管理。
- **效果与成本**：60 条金标两层 Harness（含多跳/冲突/应拒答三类难例；`--tag` 落报告、`--compare` 回归 diff、`--reanalyze` 离线重算指标）；最近一轮基线（`final-2026-11-03`，2026-11-03，39 篇语料）实测：检索层 `topk_hit_rate` 0.9821、端到端引用覆盖 56/56、应拒答 4/4、延迟 p50 **2.5s** / p95 **3.4s**、总成本 **¥0.4114**（单条 ≈ ¥0.0069）；另有 4 条多轮/工具边界冒烟 4/4（不并入 60 条分母）。`/api/runs` 有节点级 trace 可逐条归因，`steps` 里现在带 `tool_calls`/`tool_args`（能直接看出这一步调了哪把工具、传了什么参数）。
  常驻 MCP 会话上线后（本机实测，同一份语料、同样问法）：**单次 `tools` 步由约 3.9s 降到 13~16ms**，端到端 **p50 由约 6.6s 降到约 2s**（同一批问法改动前 4413~6188ms → 改动后 1790~2421ms；首轮另含约 13s 的索引/嵌入冷加载，那是进程级一次性成本）。**剩下的延迟大头已经变成 LLM 往返**（agent 步 480~1660ms × 2~3 次），不再是工具调用，说明优化打在了瓶颈上。

## 容器化部署

`Dockerfile` + `docker-compose.yml` 提供**单副本、带最小鉴权**的运行方式：

- **基础镜像与依赖**：`python:3.12-slim` + `requirements.lock`；lock 里的 `pywin32` / `win32_setctime`
  是 Windows-only，构建时显式过滤，其余版本仍锁定。
- **状态放卷**：embedding 模型、Chroma 索引、SQLite checkpoint 都映射到 `/app/state`（宿主机 `./docker-data`）。
  首次启动缺索引时由 `docker/entrypoint.sh` 自动建索引并下载模型；之后重启是秒级。
- **有状态 → 单副本**：checkpoint 仍是 SQLite 文件，所以只支持单副本 + 卷；横向扩要先把 checkpointer
  换成 Postgres，否则多副本各写各的会话。
- **健康检查**：打 `/api/health`，该探针不依赖 API key 与索引，适合做 liveness。
- **最小鉴权**：`app/auth.py` 用纯 ASGI 实现 HTTP Basic，`/api/health` 公开、其余路径要认证；
  `APP_AUTH_USER` / `APP_AUTH_PASS` 只设一个会拒绝启动。**这只是演示/内网级**：
  没有用户表、角色、审计、限流；裸 HTTP 下 Basic 头可解码，公网必须加 TLS。
- **MCP 子进程环境**：MCP SDK 的 stdio 客户端默认只继承 `PATH/HOME/SHELL` 等少量变量，
  **不会**继承 `CHROMA_PATH` 等自定义变量；因此 `app/agent/graph.py` 显式传 `env=os.environ`。
  不传时本地有 `.env` 兜底看不出来，容器里会表现为“父进程检索正常、工具却永远说索引不存在”。
- **密钥**：`.env` 不进镜像（`.dockerignore` 已排除），运行时由 compose 注入。

**容器化解决不了什么**：多租户/RBAC、限流、多副本调度、结构化日志与指标导出、CI/CD 与回滚——
上述能力不在当前单副本部署的支持范围内。

## 已知取舍 / 改进方向

- **没有加 CORS 中间件**：演示前端由本服务在 `/` 同源提供，同源请求不需要 CORS；
  服务现在有 HTTP Basic 鉴权（`/api/health` 除外），但**没有跨源授权模型**——
  一旦开 `allow_origins=["*"]`，仍需同时补鉴权、收紧来源并上 TLS，否则历史对话与运行 trace 会暴露。
- 开发用 Chroma，生产切 Milvus / Elasticsearch（换 collection 层即可）。
- 默认 FastEmbed（ONNX，零 torch）；要更准可 `EMBED_BACKEND=flagembedding` 上 bge-m3，或 `RERANK_ENABLED=true` 加重排——均需 `pip install -e ".[embed]"`。**换 embedding 后删除 `data/chroma/` 重建索引**。
- 切分实现 fixed vs recursive 对比；语义 / 父子分块列为改进方向。
  命令已经具备（`python scripts/index_docs.py --method fixed` 重建 + `python scripts/eval.py --sweep-k`），
  对照结果见「fixed vs recursive」表：**差别只在 k≤2，k≥3 完全一致**——全语料只有 3 篇文档
  长于 fixed 的滑窗步长 650（块数变化），另有《员工手册》切分边界不同；其余 35 篇产出逐字相同的分块。
  这个统计效力弱到**不足以支撑"我做了分块调优"这类结论**，要做有意义的对照得先把语料换成真实量级。
  （`chunk_size` 不受此限制，扫描结果见 chunk_size 表。）
- DeepSeek 默认，`.env` 两行即可切 GLM / Qwen。
- **防死循环是三道，不在同一层**（与"上下文层护栏"不属于同一类）：① prompt 第 6 条 `max_steps`（提示层，让模型自己收敛）② `MAX_RECURSION` / `recursion_limit`（框架层，模型不听话时由框架掐停）③ 重复工具调用判重（逻辑层）。另有两道**不属于防死循环**的护栏：工具输出截断（防上下文爆炸）与单步超时（防单次调用卡死）。
- 解析层支持 `.md/.txt/.docx/.xlsx/.pdf`（统一抽成纯文本/表格文本）；扫描件/图片类 PDF 无文本层，需 OCR，列为扩展。**`scripts/index_docs.py --sync` 支持增量更新，省略 --sync 时全量重建**。全量模式会重新解析全部文档、**先清空 collection 再写入**，所以替换文档、增删文档、甚至换切分法都直接重跑它即可，不需要手工删 `data/chroma/`。
  （为什么必须先清空：`chunk_id = source#method#idx` 带 method 但**不带 chunk_size/overlap**，换切分法时旧 id 覆盖不到会永久残留 → 向量路召回旧切片、而 BM25 的 sidecar 只有新切片，两路口径不一致。这是实测复现过的缺陷，已有回归测试锁住“先 reset 再 add”的顺序。换 embedding 模型仍需重建，理由同前。）
  另：**embedding 模型在 reset 之前就先加载**。模型加载原本发生在 `add()` 里、也就是 `reset()` **之后**，于是加载失败（离线 / 代理没开 / 模型缓存被清）时向量库已经被清空、而 sidecar 还在 → `is_indexed()` 为假而自动重建又只认“读不到 sidecar”，服务对每个请求都报“索引不一致：分块清单存在但向量库为空”且不会自愈（已实测复现）。前置之后失败发生在任何破坏之前，旧索引原封不动、恢复网络重跑即可。
- 会话 checkpoint 落 SQLite（`data/checkpoints.sqlite`，WAL）：Agent 状态与消息记录分离（checkpoint 表 vs conversations/messages + run_traces）；重启不丢、同一 session 续聊。多进程/高并发生产换 Postgres 并加按用户区分与消息分库。成本估算为估算值（单价见 `.env` 的 `LLM_PRICE_*`）。
- **个人数据工具的“身份”仍没有鉴权（安全边界）**：服务层现在有 HTTP Basic 共享账号，
  但 `query_business_db` 的身份仍来自"问题文本里出现的姓名"，而不是会话绑定的用户——登录后仍可以问别人
  （例如"李四还剩几天年假"）而拿到其年假余额与报销金额。已修的是**静默错人**：姓名缺失时不再默认返回第一条记录（旧实现会拿张三的数据当提问人的），姓名有歧义时直接拒绝。
  配合 `SYSTEM_PROMPT` 第 5 条，未指名员工时仍会**先 `retrieve_knowledge` 取制度规则并据此说明、再请用户补充姓名**——实测问「我今年还剩几天年假？」，回答会先给出年假与结转规则（带【来源】引用），再说明"需要你的姓名才能查个人剩余天数"，**既没有丢掉该答的制度部分，也不会静默用他人数据**。
  **同名去重与"子串匹配"的边界**：`matched_names` 现在按姓名去重，所以库里同一姓名有两条记录时不会再被误判成"问题里有多个姓名"而拒绝（重复行属于数据问题，交给数据侧修）；但身份匹配仍是**子串匹配**（`r["name"] in question`），因此存在误伤——问题里出现"张伟明"会命中员工"张伟"。生产化方向是实体抽取 + 唯一 ID，而不是子串包含。
  生产化方向：由会话层注入 `user_id` 并做行级过滤，而不是相信模型传进来的文本。**不对外宣称具备权限控制。**
- 检索内容直接进 prompt，未做"不可信数据"隔离，因此 prompt 注入属于未防护面（列为方向）。
- **同一 session 的并发请求已按 `thread_id` 串行**（`runtime._thread_lock`）：LangGraph 的 checkpoint 是"读快照 → 跑图 → 写回"，同 thread 并发会让后写覆盖先写、消息静默丢失；现在把"读 checkpoint → 跑图 → 取最终状态"整段放进同一把 per-thread 锁，不同 session 仍完全并发。边界仍在单进程内：多副本部署时这把锁不跨进程，需要换 Postgres checkpointer 并按 session 串行/入队。一次性 thread（无 `session_id`，thread_id 是刚生成的 `oneshot-<uuid>`）用完即把锁从字典里摘掉——旧实现只加不删，每个匿名请求都留下一个永不释放的 `asyncio.Lock`。
- **会话记录表的写入是幂等的、顺序是确定的**：`messages` 上有 `uq_messages_turn (conversation_id, turn_seq, role)` 与 `uq_messages_request (conversation_id, request_id)` 两个唯一索引。只有问题行登记 `request_id`，冲突时跳过整轮，写入成功后在同一事务中追加回答。
  - `turn_seq` 在**请求到达时**取号（毫秒时间戳，且严格大于上次分配）：同一 session 的两个请求串行跑图、写库却在锁外，后发起的那轮完全可能先 INSERT；历史接口按 `turn_seq`（NULL 退回 `id`）排，才不会被写库顺序颠倒。
  - `request_id` 是可选的客户端幂等键：带上它，超时重试/前端重发就不会在历史里堆出两轮一模一样的问答。
- **关停顺序**：先 cancel 并 await 懒初始化 task，再 `runtime.aclose()`。旧实现只关 runtime——若关停瞬间初始化正在跑，它会在 runtime 关闭之后把新 runtime 写回 `app.state`，拉起的 MCP 子进程与 sqlite 连接再没人关（日志里还会有一条 `Task was destroyed but it is pending!`）。
- **`session_id` 必须是"非空或省略"，不能传空字符串**（`max_length=128`）：空串在真值判断里为假，旧实现会静默把这一轮当成一次性会话——checkpoint 落 `oneshot-*` 后被回收、会话记录也不写，用户看到答案正常返回、刷新后历史全空，服务端一条错误都没有。现在直接 422。
- **MCP 子进程的索引初始化失败会退出，而不是"起一个查不到东西的服务"**：旧实现在 `__main__` 里 `except Exception` 只把错误 print 到 stderr，然后照常 `mcp.run()`；父进程只做工具表握手，看不到子进程里的 `_pipeline is None`，于是 `retrieve_knowledge` 永远返回"检索管道未初始化"、而 `/api/health` 依旧是 ok。现在 `sys.exit(1)`，父进程的 `_spawn` 会抛 `ToolSessionUnavailable`（用户看到"工具暂时不可用"，而不是"知识库没有这个答案"）。
- **`is_indexed()` 用严格计数，不吞向量库读异常**：它的 False 会触发 `index()`，而 `index()` 先 unlink sidecar 再 reset collection。Chroma 瞬时读不出来（另一个进程持锁、卷抖动）若被当成"索引不存在"，就从一个可恢复的读失败升级成**索引被删**。现在向量条数读失败直接上抛（sidecar 读不出来仍返回 False，那条路径的语义是清楚的）。
- **耗时统计用 `time.monotonic()`**：`now_ms()` 原先用 `time.time()`，NTP 回拨/校时会让 `duration_ms` 变成负数、`started_at` 非单调。绝对时间由数据库里 `started_at` 的 `datetime('now')` 负责，内存里只算差值。
- 多轮对话历史目前全量进上下文（checkpoint 保存全量消息）；超长会话建议后续加历史压缩/裁剪（如 summarize 节点或 max_turns 截断），列为方向。
- 架构边界明确：当前是**单 Agent + MCP 工具层**；多 Agent 编排 / Skills / 工具失败重试与降级 / prompt 注入防护 / 鉴权限流 都**未实现**，只作为后续方向，不写进"已完成"能力。

## 常见问题

- **Anaconda 下 onnxruntime 报 `DLL load failed`**：是 Anaconda 自带旧版 VC 运行库（vcruntime140/msvcp140≈14.29）盖过了系统新版。执行 `conda update -n base -c conda-forge -y vs2015_runtime` 一次即可（torch/bge 同理会遇到）。
- 首次跑 `scripts/index_docs.py` 会从 HuggingFace 下载 embedding 模型（几十 MB）；**换 embedding 模型后必须重建索引**（重跑 `index_docs.py` 即可，它会先清空 collection）。
- **模型权重缓存早期版本默认落在 `%TEMP%\fastembed_cache`，会被系统或清理工具删掉**（实测遇到过一次：索引完好、模型没了，之后必须重新联网下载，离线环境直接跑不起来）。现在默认写进项目内的 `data/fastembed_cache/`（已 gitignore），可用 `FASTEMBED_CACHE_DIR` 覆盖。**换机器时把该目录一起带走，就能完全离线重建索引。**
> - **"每个 MCP 工具调用都会新起一个 stdio 子进程"是本项目历史上的第一个性能瓶颈，已经解决**。
>   下面这段是**历史**：不要照它去"改进程内直连"（那会放弃核心卖点，而且现在的瓶颈根本不在这里）。
>   无会话工具（`MultiServerMCPClient.get_tools()`）的 `ainvoke` 内部会 `create_session` 新起子进程，
>   每次调用都要重付"解释器启动 + `import chromadb/onnxruntime`（约 3.0s）+ 子进程内冷加载（约 0.68s）"：
>   实测 `retrieve_knowledge` 单次 3782/3643/3676ms、`query_business_db` 2887ms。
>   两步修完：① 同一批工具调用并发执行（8127ms → 4663ms）；② **一个 runtime 复用同一个常驻 stdio 会话**
>   （`session()` + `load_mcp_tools(session)`），实测 **683ms（首次，付子进程内冷加载）/ 11~12ms（之后）**、
>   两把工具并发 17ms，端到端 p50 约 6.6s → 约 2s；且**完全不破坏"真 MCP"**（走的仍是标准 JSON-RPC
>   over stdio，只是不再一次一进程）。
>   **解决之后的当前瓶颈是 LLM 往返**（`agent` 步 480~1660ms × 2~3 次），不是工具调用；仍未做的只有
>   "会话跨进程/跨副本共享"（当前每个 runtime 一个子进程，单副本单进程部署下正合适）。
>   进程内直连仍然是一个**取舍选项**（更快，但放弃协议边界），不是"待实施的提速手段"。

- 索引的 sidecar（`data/chroma/chunks.jsonl`）是**原子发布**的（写 `.tmp` 再 `os.replace`），且 `is_indexed()` 会把"读不出来的 sidecar"判为"没有索引"从而触发自动重建。改之前，`index_docs.py` 中途 Ctrl-C 留下的半截文件会让 `is_indexed()` 一直为真、`ensure_ready()` 一直抛 `JSONDecodeError`，服务对每个请求都回 503 且**永不自动恢复**（已实测复现）。
