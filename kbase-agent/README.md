# kbase-agent 开发与测试

[项目首页](../README.md) · [Windows 快速启动](../README.md#快速启动) · [资料维护](docs/operations.md) · [当前检索结果](docs/corpus-regression.md)

以下命令默认在含 `pyproject.toml` 的项目子目录运行。Windows 本地示例使用 8001 端口，Docker 使用 8000 端口。网页由 FastAPI 直接提供，无需前端构建。

## 环境与部署

Windows 的 `requirements.lock` 含平台专用包。Linux 可用 `pip install -e ".[dev]"`，或按 Dockerfile 过滤 Windows 依赖。

Windows 可按[首页命令](../README.md#快速启动)手动建库。需要初始化对话服务时，也可使用 [start.ps1](start.ps1)（默认端口 8000）。模型默认缓存在 `data/fastembed_cache`。

### Docker

首次创建 `.env` 时参考 [.env.example](.env.example)，填写独立的 `APP_AUTH_USER` 和 `APP_AUTH_PASS`，替换演示凭据。如只测试本地检索，可将 `DEEPSEEK_API_KEY` 留空。

```powershell
docker compose up -d --build
docker compose ps
```

首次启动会下载模型并建立索引。打开[容器首页](http://localhost:8000)，数据保存在 `docker-data`。本地直接启动时，两个鉴权变量同时留空会关闭鉴权，只设置一项会拒绝启动。健康检查公开，Basic Auth 不隔离不同用户的数据，外部访问应配置 TLS 与访问控制。

## 接口与代码

| 接口 | 用途 | 实现 |
| --- | --- | --- |
| `GET /api/knowledge` | 按范围、关键词或文件名查找原文 | [knowledge.py](app/api/knowledge.py) |
| `POST /api/chat`、`POST /api/chat/stream` | 一次返回答复或按节点推送进展与结果 | [chat.py](app/api/chat.py) |
| `GET /api/sessions`、`GET /api/runs` | 回看会话和运行记录 | [store.py](app/store.py) |

[健康检查](http://127.0.0.1:8001/api/health)只验证服务存活。调用对话接口时，使用 `messages` 传入本轮新消息，续聊时复用 `session_id`，避免重复拼接历史。

| 返回字段 | 核对内容 |
| --- | --- |
| `sources` | 回答正文标注的来源 |
| `retrieved_sources` | 本轮检索实际返回的文件 |
| `unverified_sources` | 无法从本轮结果核对的引用 |
| `tool_calls` | 本轮实际调用工具的次数 |

### 会话切换与写入

桌面侧栏和手机菜单共用会话列表，手机顶部的「＋」可直接新建对话。切换时取消旧的历史读取，回写前再次核对请求对象，避免较慢的响应覆盖当前会话。不同会话的流式结果各自更新，切回尚在生成的会话后会在完成时重新读取历史。

指定 `session_id` 时，可附带 `request_id` 去重历史写入。问题行登记幂等键，回答行与问题在同一事务提交。重复请求只保留一轮历史，模型调用与计费仍可能重复。旧库中已缺失的回答不会自动恢复。

## 运行测试

在本目录激活虚拟环境。Windows PowerShell 可运行 `.\.venv\Scripts\Activate.ps1`。后两项需要本地索引与模型权重。

```powershell
python -m pytest -q
python scripts/eval.py --sweep-k
python scripts/eval_technical.py
```

[持续集成](../.github/workflows/ci.yml)默认运行单元测试和本地检索检查。端到端和多轮检查会使用外部服务，需单独配置密钥并手动启用 `live_tests`。

[浏览器回归](tests/browser.test.cjs) 用模拟接口检查历史请求乱序、后续发送目标、手机抽屉与新建对话。页面本身无需前端构建。可在仓库根目录使用 Node.js 22 单独运行。

```sh
npm install --no-save --no-package-lock playwright@1.66.0
npx playwright install chromium
node --test kbase-agent/tests/browser.test.cjs
```

## 深入阅读

- [接口与实现细节](docs/implementation.md) · 目录结构、来源字段示例、工具调用、容器配置与限制
- [实验记录](docs/experiments.md) · 历史数据集、参数对照和结果解读
- [历史评测报告](docs/eval-reports/) · [许可证](../LICENSE)
