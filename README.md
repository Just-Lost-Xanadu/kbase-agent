# kbase-agent

把制度条款和个人业务记录放进同一轮对话。以年假为例，结转条件来自制度文件，员工余额来自独立的示例数据。页面可展开工具调用、耗时和证据片段，也可单独搜索原文。

[运行与开发](kbase-agent/README.md) · [资料维护](kbase-agent/docs/operations.md) · [31 秒录屏](kbase-agent/docs/demo.mp4) · [项目介绍 PDF](kbase-agent/docs/showcase.pdf) · [检索回归](kbase-agent/docs/corpus-regression.md)

![Kbase 白绿首页与历史会话](kbase-agent/docs/screenshots/home.png)

[带来源的历史回答](kbase-agent/docs/screenshots/web-chat.png) · [本地原文检索](kbase-agent/docs/screenshots/search.png) · [手机会话列表](kbase-agent/docs/screenshots/mobile.png)

录屏前半段回放 [2026-11-03 评测](kbase-agent/docs/eval-reports/final-2026-11-03.json) 中的历史回答，后半段在本地索引中检索年假和 Kubernetes Service。演示使用独立 SQLite 库，未调用在线模型。

## 本地启动

从仓库根目录进入含 `pyproject.toml` 的子目录。以下命令使用 Windows PowerShell 和 Python 3.12。首次建库会下载本地嵌入模型，已有索引时会尝试复用未变化的分块。请先停止读写该索引的服务。

```powershell
Set-Location kbase-agent
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe scripts/index_docs.py --sync
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

打开[首页](http://127.0.0.1:8001)，在「资料检索」选择内部资料，搜索「年假」，点击文件名查看上下文。也可以切换到 Kubernetes，搜索 `Service`。这条路径只读取本地分块清单并使用 BM25，无需对话密钥。服务探针见 [health](http://127.0.0.1:8001/api/health)。

要发起对话，先在子目录将 `.env.example` 复制为 `.env`，已有配置时直接编辑。设置 `DEEPSEEK_API_KEY` 后重启服务。对话可能将问题、历史消息与工具结果发送给所配置的模型服务。仅用示例数据测试。

Docker 部署可在相同子目录运行 `docker compose up -d --build`，默认使用 8000 端口，数据保存在 `docker-data`。请事先在 `.env` 中设置 `APP_AUTH_USER` 和 `APP_AUTH_PASS`，替换演示凭据。本机直接启动时，两项同时留空即关闭鉴权，只设置一项会拒绝启动。健康检查公开。Basic Auth 不提供用户间数据隔离，外部访问应配置 TLS 与访问控制。

## 一次请求经过哪些模块

```mermaid
flowchart LR
    Web --> API[FastAPI]
    API -->|资料检索| Snapshot[分块清单与 BM25]
    API -->|对话| Graph[LangGraph]
    Graph <-->|stdio| Tools[FastMCP]
    Tools --> Hybrid[向量与 BM25 融合检索]
    Tools --> Business[示例业务记录]
    Graph --> Store[SQLite 会话与运行记录]
```

| 接口 | 用途 | 实现 |
| --- | --- | --- |
| `GET /api/knowledge` | 按范围、关键词或文件名查找原文 | [knowledge.py](kbase-agent/app/api/knowledge.py) |
| `POST /api/chat`、`POST /api/chat/stream` | 一次返回答复或按节点推送进展与结果 | [chat.py](kbase-agent/app/api/chat.py) |
| `GET /api/sessions`、`GET /api/runs` | 回看会话和运行记录 | [store.py](kbase-agent/app/store.py) |

[检索管道](kbase-agent/app/retrieval/pipeline.py)将文档切分后写入 Chroma，并保存分块清单。混合检索用 RRF 合并两路排名。向量查询失败时尝试关键词检索，重排失败时保留融合顺序。[工作流](kbase-agent/app/agent/graph.py)区分本轮检索命中的文件、回答标注的文件与无法核对的引用。文件名匹配无法证明每句话都有原文支持。

### 会话切换与写入

桌面侧栏和手机菜单共用会话列表，手机顶部的「＋」可直接新建对话。切换时取消旧的历史读取，回写前再次核对请求对象，避免较慢的响应覆盖当前会话。不同会话的流式结果各自更新，切回尚在生成的会话后会在完成时重新读取历史。

指定 `session_id` 时，可附带 `request_id` 去重历史写入。问题行登记幂等键，回答行与问题在同一事务提交。重复请求只保留一轮历史，模型调用与计费仍可能重复。旧库中已缺失的回答不会自动恢复。

## 评测与复现

仓库包含 39 篇示例资料和 120 篇 [Kubernetes 中文技术参考](kbase-agent/data/docs/_Kubernetes.md)，共 327,181 个字符，默认递归切分为 548 块。下表来自[已记录的扩容回归](kbase-agent/docs/corpus-regression.md)。60 道企业题中，56 道有目标文件，要求所有目标文件均出现在前三条结果中。其余 4 道单独检查拒答。

| 检索方式 | 39 篇基线 | 159 篇混合库 |
| --- | ---: | ---: |
| 向量 | 49/56 | 47/56 |
| BM25 | 54/56 | 52/56 |
| 混合 | 55/56 | 55/56 |

单独的 24 道技术题中，混合检索命中目标文件 24 次，命中目标文件内指定短语 23 次。检索指标只描述候选来源的覆盖情况。以往的回答与引用检查见[历史报告](kbase-agent/docs/eval-reports/)。

在子目录中激活虚拟环境后执行以下命令。后两项需要本地索引与模型权重。

```powershell
python -m pytest -q
python scripts/eval.py --sweep-k
python scripts/eval_technical.py
```

[持续集成](.github/workflows/ci.yml)默认运行单元测试和本地检索检查。端到端和多轮检查会使用外部服务，需单独配置密钥并手动启用 `live_tests`。

[浏览器回归](kbase-agent/tests/browser.test.cjs) 用模拟接口检查历史请求乱序、后续发送目标、手机抽屉与新建对话。页面本身无需前端构建。可在仓库根目录使用 Node.js 22 单独运行。

```sh
npm install --no-save --no-package-lock playwright@1.66.0
npx playwright install chromium
node --test kbase-agent/tests/browser.test.cjs
```

## 许可

代码使用 [MIT 许可证](LICENSE)。Kubernetes 资料按 CC BY 4.0 共享，原始链接与署名见[来源清单](kbase-agent/data/docs/_Kubernetes.md)。
