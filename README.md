# kbase-agent

「张三还剩几天年假，能全部结转吗？」系统从示例业务库查询余额，从员工手册检索结转规则，在同一轮对话中给出答复。点击引用即可核对原文。

[31 秒操作录屏](kbase-agent/docs/demo.mp4) · [项目介绍 PDF](kbase-agent/docs/showcase.pdf) · [手机界面](kbase-agent/docs/screenshots/mobile.png) · [快速启动](#快速启动) · [开发与测试](kbase-agent/README.md)

![差旅报销历史问答，可点击员工手册与差旅管理办法两处引用](kbase-agent/docs/screenshots/web-chat.png)

截图与录屏中的问答来自[历史评测](kbase-agent/docs/eval-reports/final-2026-11-03.json)。录屏后半段演示[本地检索](kbase-agent/docs/screenshots/search.png)，全程未调用在线模型。

## 一次回答如何核对

- **查制度** · 在「资料检索」输入关键词，按资料范围筛选，打开文档查看上下文。此入口无需模型密钥。
- **查业务** · 对话服务按问题调用制度检索和业务查询工具，可同时核对规则与个人记录。
- **看依据** · 页面分开展示本轮检索结果和回答实际引用的文件，并标记无法核对的引用。可展开查看工具调用与耗时。

## 检索效果

在 159 篇文档中检索，56 道企业题各有指定来源。只有前 3 条结果包含该题的**全部目标文件**，才计为命中。

| 检索策略 | 命中题数 |
| --- | ---: |
| 仅向量检索 | 47 / 56 |
| 仅关键词检索（BM25） | 52 / 56 |
| 混合检索与范围筛选 | **55 / 56** |

混合策略还会为部分问题限定资料范围。以上是开发回归集的来源覆盖结果，不能据此推算回答准确率。[样本、未命中案例与复现步骤](kbase-agent/docs/corpus-regression.md)

## 系统架构

```mermaid
flowchart LR
    Web[网页] --> API[FastAPI]
    API -->|本地查原文| Local["BM25 关键词检索"]
    API -->|对话| Graph[LangGraph]
    Graph --> Tools[FastMCP]
    Tools --> Docs["混合检索"]
    Tools --> Data["示例业务库"]
    Graph --> DB[("SQLite 会话记录")]
```

- [检索管道](kbase-agent/app/retrieval/pipeline.py)融合向量和关键词排名，向量查询失败时尝试关键词检索。
- [会话存储](kbase-agent/app/store.py)支持重启后续聊。同一会话可按请求 ID 对历史写入去重，重复请求仍可能产生模型费用。

## 快速启动

可用 [Docker 部署](kbase-agent/README.md#docker)，或在仓库根目录打开 PowerShell，使用 Python 3.12 启动。首次建索引需联网下载嵌入模型。再次同步前先停止使用该索引的服务。

```powershell
Set-Location kbase-agent
if (!(Test-Path .\.venv\Scripts\python.exe)) { py -3.12 -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe scripts/index_docs.py --sync
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

打开[本地首页](http://127.0.0.1:8001)，进入「资料检索 → 内部资料」，搜索「年假」并点击文件名查看原文。也可切换至 Kubernetes 资料搜索 `Service`。

如需对话，在子目录中参考 [.env.example](kbase-agent/.env.example) 设置 `.env` 中的 `DEEPSEEK_API_KEY`，然后重启服务。问题、历史消息和工具结果可能发往外部模型，请使用示例数据。

## 更多资料

- [开发、部署与测试](kbase-agent/README.md) · [资料维护](kbase-agent/docs/operations.md) · [历史实验](kbase-agent/docs/experiments.md)
- [首页截图](kbase-agent/docs/screenshots/home.png) · [持续集成](.github/workflows/ci.yml) · [浏览器回归](kbase-agent/tests/browser.test.cjs)

代码使用 [MIT 许可证](LICENSE)。Kubernetes 资料按 CC BY 4.0 共享，原始链接与署名见[来源清单](kbase-agent/data/docs/_Kubernetes.md)。
