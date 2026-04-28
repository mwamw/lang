# OfferGraph

OfferGraph 是一个基于 LangGraph 的求职智能体。它能帮助您将候选人资料和一组职位描述转化为结构化的申请工作流：包含职位标准化、匹配度评分、基于证据的简历生成、招聘小组考评、面试问题生成以及运行历史存储。

本 README 专为希望在本地安装、配置和运行该项目的最终用户编写。

**核心功能**

- 从命令行运行完整的示例工作流
- 从纯文本或 URL 导入职位描述
- 启动本地 API 和可视化仪表盘
- 在 SQLite 中存储并复盘历史运行记录
- 快速评估示例数据集

**环境要求**

- Python `3.10+`
- 正常工作的 `pip`
- 推荐使用：`conda`
- 一个真实的兼容 OpenAI 格式的 LLM 接口

OfferGraph 默认配置为使用真实的大语言模型 (LLM)。它会自动读取项目根目录下的 `.env` 文件，并期望在其中找到有效的模型凭证。

**安装指南**

1. 克隆仓库并进入目录。

```bash
git clone <your-repo-url>
cd lang
```

2. 创建或激活您的 Python 环境。

使用 conda：

```bash
conda create -n lang python=3.10 -y
conda activate lang
```

如果您已经有 `lang` 环境，只需激活它即可：

```bash
conda activate lang
```

3. 安装项目。

```bash
python -m pip install -e ".[dev]"
```

**LLM (大语言模型) 配置**

OfferGraph 会自动从项目根目录加载 `.env`。请在仓库根目录下创建一个 `.env` 文件，并在其中填入您兼容 OpenAI 格式的配置。

示例：

```env
OPENAI_API_KEY="your-api-key"
OPENAI_BASE_URL="https://api.your-provider.com/v1"
OFFERGRAPH_MODEL="qwen3.5-9b"
OFFERGRAPH_LLM_TIMEOUT_SECONDS="90"
OFFERGRAPH_LLM_MAX_RETRIES="1"
```

注意事项：

- 当您使用的提供商提供的是兼容 OpenAI 的 API 而不是原生 OpenAI 时，`OPENAI_BASE_URL` 是必填项。
- `OFFERGRAPH_MODEL` 必须与您的 API 接口实际支持的模型名称相匹配。
- 本项目现在需要一个真实的大语言模型才能正常使用。启发式 (Heuristic) 模式目前仅保留用于测试。

如果您不确定您的接口支持哪些模型名称，请在运行应用前，使用简单的测试脚本或在您的提供商控制面板中进行查看。

**快速开始**

运行示例工作流：

```bash
offergraph demo --approve-all
```

该命令将：

- 从 `samples/profile.json` 加载示例个人资料
- 从 `samples/jobs.json` 加载示例职位
- 运行 LangGraph 工作流
- 打印数据包总览表格
- 将运行记录保存到 SQLite

列出最近的运行记录：

```bash
offergraph runs
```

运行附带的评估程序：

```bash
offergraph evaluate
```

**启动 API 和仪表盘**

运行：

```bash
uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
```

然后在浏览器中打开：

- 仪表盘 (Dashboard): `http://127.0.0.1:8000/`
- API 文档: `http://127.0.0.1:8000/docs`
- 健康检查: `http://127.0.0.1:8000/health`

仪表盘由 FastAPI 提供服务，并与命令行工具 (CLI) 使用相同的工作流后端。点击页面中的运行按钮后，前端会通过 `POST /runs/stream` 实时接收 Agent 节点进度，并在执行台时间线中展示每一步，而不是只等待最终结果。

**命令行 (CLI) 使用说明**

可用命令：

```bash
offergraph --help
```

1. 运行示例或自定义工作流

```bash
offergraph demo --approve-all
offergraph demo --profile samples/profile.json --jobs samples/jobs.json
offergraph demo --no-save
```

关键选项：

- `--profile`: 候选人资料 JSON 文件的路径
- `--jobs`: 职位列表 JSON 文件的路径
- `--approve-all`: 将所有生成的数据包标记为已批准
- `--save / --no-save`: 将运行结果保存到 SQLite 或跳过持久化

2. 显示最近的运行记录

```bash
offergraph runs
offergraph runs --limit 20
```

3. 评估数据集

```bash
offergraph evaluate
offergraph evaluate --profile samples/profile.json --jobs samples/jobs.json
```

4. 导入职位

从纯文本导入：

```bash
offergraph import-job --text "Senior AI engineer role requiring Python, LangGraph, RAG, evals" --company "Acme" --title "AI Engineer"
```

从 URL 导入：

```bash
offergraph import-job --url "https://example.com/job-posting" --company "Acme" --title "AI Engineer"
```

这将打印出一个规范化的 `JobPosting` JSON 对象，您可以将其添加到您自己的职位文件中。

**API 使用说明**

重要的 API 端点：

- `GET /health`
- `GET /samples`
- `POST /runs`
- `GET /runs`
- `GET /runs/{run_id}`

示例：获取附带的示例负载数据

```bash
curl http://127.0.0.1:8000/samples
```

示例：创建一个运行任务

```bash
curl -X POST http://127.0.0.1:8000/runs \
  -H "Content-Type: application/json" \
  -d @request.json
```

`request.json` 示例：

```json
{
  "profile": {
    "name": "Alex Chen",
    "target_roles": ["AI Engineer"],
    "location": "Shanghai / Remote",
    "years_experience": 4.5,
    "headline": "Backend and AI engineer with production experience in Python services, RAG systems, and agent workflows",
    "skills": [],
    "projects": [],
    "evidence": [],
    "constraints": []
  },
  "jobs": [],
  "approve_all": true
}
```

在实际使用中，建议将 `/samples` 的返回结果作为模板，并逐步替换其中的字段。

**输入文件格式**

OfferGraph 包含了可运行的示例文件：

- 个人资料示例: `samples/profile.json`
- 职位示例: `samples/jobs.json`

个人资料文件应包含：

- 基本身份信息和目标职位 (basic identity and target roles)
- 技能 (skills)
- 项目经验 (projects)
- 证据项 (evidence items)
- 可选的约束条件 (optional constraints)

职位文件应包含一个或多个职位条目，每个包含：

- `id`
- `company` (公司)
- `title` (职位名称)
- `description` (职位描述)
- `requirements` (任职要求)
- 可选的 `nice_to_have` (加分项)
- 可选的 `source_url` (来源链接)

如果您想获得最优结果，请保持您的证据列表具体详实。生成的简历要点旨在与证据 ID 挂钩，而不是凭空捏造没有依据的说法。

**数据存储**

默认情况下，运行历史记录存储在以下位置的 SQLite 数据库中：

```text
data/offergraph.sqlite3
```

每个保存的运行记录包含：

- candidate name (候选人姓名)
- job count (职位数量)
- packet count (数据包数量)
- top score (最高评分)
- raw payload JSON (原始的负载 JSON 数据)

这正是支撑 `offergraph runs` 命令以及 API 中展示的运行记录的数据源。

**典型工作流**

1. 配置 `.env` 文件，填入可用的 API Key、Base URL 以及有效的模型名称。
2. 运行 `offergraph demo --approve-all` 以确认整个链路可端到端正常运行。
3. 用您自己的文件替换 `samples/profile.json` 和 `samples/jobs.json`，或者使用 `--profile` 和 `--jobs` 参数传入自定义的路径。
4. 启动 API 并通过仪表盘查看分析结果。
5. 使用 `offergraph runs` 来回顾历史执行记录。

**常见问题排查**

`OPENAI_API_KEY is required`

- 系统未找到 `.env` 文件，或者文件中未定义 `OPENAI_API_KEY`。
- 请确认该文件位于仓库根目录下，且变量名称准确无误。

`The model ... does not exist`

- 您的 `OFFERGRAPH_MODEL` 值与 API 接口实际提供的模型不匹配。
- 请检查提供商的模型列表并更新 `.env`。

`Connection error` 或 `ReadTimeout`

- 您的 API 接口可能无法建立连接、受到限流，或者响应速度太慢超出了配置的超时时间。
- 验证 `OPENAI_BASE_URL` 的正确性。
- 如果您的模型响应较慢，请在代码中增加超时时间（或通过 `OFFERGRAPH_LLM_TIMEOUT_SECONDS` 配置，如有）。

`offergraph: command not found`

- 可编辑模式安装 (editable install) 可能未成功完成。
- 请重新运行：

```bash
python -m pip install -e ".[dev]"
```

仪表盘可以加载，但未显示任何运行记录

- 请先通过 `offergraph demo --approve-all` 或 HTTP `POST /runs` 请求运行一次工作流。
- 确认 `data/offergraph.sqlite3` 数据库文件是否存在。

**开发说明**

本项目包含了自动化测试。为了避免消耗真实的 LLM token 并保证测试的稳定性，测试执行会故意使用启发式 (Heuristic) 模式。

运行测试：

```bash
pytest -q
```

**项目结构**

```text
apps/api/          FastAPI 应用
apps/web/          静态Web仪表盘
offergraph/        核心逻辑包
samples/           示例资料和职位
tests/             自动化测试用例
data/              SQLite 数据库及本地运行数据
```

**开源协议**

在对外发布或分享本项目之前，请在此处添加您偏好的开源协议（License）。
