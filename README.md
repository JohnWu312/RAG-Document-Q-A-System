# RAG Chatbot

一个面向本地使用的文档问答系统。前端提供模型设置、文档管理、流式对话和单次问答调用详情；后端负责模型配置、文档切分与向量检索、多轮会话、问答日志和数据持久化。

## 功能概览

- 支持 OpenAI / OpenAI-compatible、Claude、Ollama 和本地 Ollama-compatible 问答模型。
- 独立配置 OpenAI-compatible Embedding 服务。
- 上传 `.txt`、`.md`、`.pdf`、`.docx` 文档并写入 Chroma 向量索引。
- 支持基于全部已就绪文档的 RAG 问答，也可在无文档时进行普通对话。
- 使用 SSE 实时显示模型输出，并复用会话上下文。
- 保存问答摘要和完整 trace，便于查看检索片段、模型输入和调用结果。

## 运行要求

- Node.js 20 或更高版本。
- pnpm 10 或兼容版本。
- Python 3.12 或更高版本。
- [uv](https://docs.astral.sh/uv/)。
- 可用的问答模型服务；如需文档检索，还需要支持 OpenAI-compatible `/embeddings` 的 Embedding 服务。

## 启动项目

以下命令均在仓库根目录执行。

### 1. 安装依赖

```powershell
uv sync --directory backend
pnpm.cmd --dir frontend install --frozen-lockfile
```

### 2. 启动后端

打开一个 PowerShell 窗口：

```powershell
uv run --directory backend uvicorn app.main:create_app --factory --reload --host 127.0.0.1 --port 8000
```

启动后可访问：

- API 地址：`http://127.0.0.1:8000`
- 健康检查：`http://127.0.0.1:8000/api/health`
- Swagger UI：`http://127.0.0.1:8000/docs`
- OpenAPI JSON：`http://127.0.0.1:8000/openapi.json`

### 3. 启动前端

再打开一个 PowerShell 窗口：

```powershell
pnpm.cmd --dir frontend dev
```

浏览器打开 `http://localhost:3000`。

前端默认请求 `http://127.0.0.1:8000`。如需修改后端地址，新建 `frontend/.env.local`：

```dotenv
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
```

修改环境变量后需要重启前端开发服务器。
## Docker 部署

确保已安装 Docker Desktop 并启动 Docker Engine，然后在仓库根目录执行：

```powershell
docker compose up --build -d
```

启动完成后访问：

- 前端：`http://localhost:3000`
- 后端健康检查：`http://localhost:8000/api/health`
- 后端 Swagger UI：`http://localhost:8000/docs`

前端运行在浏览器中，因此 `NEXT_PUBLIC_API_BASE_URL` 必须是浏览器可访问的后端地址。默认值为 `http://localhost:8000`。部署到远程服务器或使用反向代理时，在启动前设置该变量并重新构建前端镜像：

```powershell
$env:NEXT_PUBLIC_API_BASE_URL="https://api.example.com"
docker compose up --build -d
```


容器化运行的数据保存在 Docker 命名卷 `backend-data` 中，包括 SQLite 数据库与 Chroma 向量索引。查看服务状态与日志：

```powershell
docker compose ps
docker compose logs -f
```

停止服务但保留数据：

```powershell
docker compose down
```

若要连同全部本地数据一起删除，请确认无需保留历史记录后执行：

```powershell
docker compose down --volumes
```

## 首次使用

1. 打开右上角“模型设置”。
2. 在“问答模型”中选择服务类型，填写模型名称、Base URL 和 API Key。
3. 如果只需要普通聊天，可直接开始提问。
4. 如果需要文档检索，在“Embedding 模型”中填写模型名称、Base URL 和 API Key。保存时后端会验证配置并初始化内置示例文档。
5. 打开“文档管理”，上传 `.txt`、`.md`、`.pdf` 或 `.docx` 文件。文档上传后会自动提取文本、切分并建立向量索引；扫描版 PDF 需先经 OCR 生成可搜索文本。
6. 在主界面提问。存在可用文档且 Embedding 已验证时，系统会先检索文档，再把相关片段交给问答模型。
7. 回答完成后可查看本次调用详情，包括检索结果、实际模型消息、输出、耗时和错误信息。

## 模型配置说明

| 类型      | 用途                                 | API Key | Base URL                             |
| --------- | ------------------------------------ | ------- | ------------------------------------ |
| `openai`  | OpenAI 或 OpenAI-compatible 问答服务 | 必填    | 官方服务可留空，兼容服务按供应商填写 |
| `claude`  | Anthropic Claude 问答服务            | 必填    | 可选                                 |
| `ollama`  | 本地 Ollama                          | 不需要  | 必填，例如 `http://127.0.0.1:11434`  |
| `local`   | Ollama-compatible 本地服务           | 不需要  | 必填                                 |
| Embedding | 文档向量化与检索                     | 必填    | 必填，必须兼容 OpenAI `/embeddings`  |

API Key 只保存在当前后端进程的内存中，不会写入 SQLite、Chroma、接口响应或问答日志。后端重启后，需要重新提交问答模型和 Embedding 的 API Key。

## 数据目录

本地运行数据默认保存在：

```text
backend/.data/
  app.db       # SQLite：配置、文档、切片、会话、消息和问答日志
  chroma/      # Chroma：文档向量与检索元数据
```

升级或迁移前建议同时备份 `backend/.data/app.db` 和 `backend/.data/chroma/`。如更换 Embedding 模型，需要重新保存 Embedding 配置并重建文档索引。

## 常用验证命令

```powershell
uv run --directory backend pytest -q
uv run --directory backend ruff check --no-fix app tests
pnpm.cmd --dir frontend test
pnpm.cmd --dir frontend lint
pnpm.cmd --dir frontend build
```

自动化测试使用测试替身，不会验证真实外部模型账号、API Key 或本地 Ollama 模型是否可用。

## 常见问题

### 页面无法连接后端

确认后端正在监听 `127.0.0.1:8000`，并检查 `NEXT_PUBLIC_API_BASE_URL`。后端 CORS 默认只允许 `http://localhost:3000` 和 `http://127.0.0.1:3000`。

### 可以聊天，但无法上传文档

上传和重建索引要求 Embedding 配置在当前后端进程中处于已验证状态。后端重启后请重新保存 Embedding 配置。

保存 Embedding 时还会初始化 `docs/example/小米Mimo CodingPlan.md`。任一文件缺失都会导致初始化失败。

### 配置保存后页面仍提示缺少 API Key

云端问答模型和 Embedding 的 API Key 都只保存在内存中。确认后端没有重启，并重新提交完整配置。

### 更换 Embedding 后检索异常

在“文档管理”中执行“重建全部索引”。如果向量维度不兼容且 Chroma 已损坏，可在停止后端后备份并清理 `backend/.data/chroma/`，然后重新配置 Embedding 并重建索引。

## 文档

- [文档导航](docs/README.md)
- [技术架构](docs/technical-architecture.md)
- [后端接口文档](docs/backend-api.md)

## 安全边界

当前后端没有身份认证、用户隔离或访问控制。问答日志详情可能包含完整文档片段、问题、回答和最终模型消息，因此本项目默认只适合本机或可信网络环境。对外部署前必须增加认证、授权、HTTPS、日志保留与清理策略，并限制 CORS 来源。
