# RAG Chatbot 技术架构

## 1. 文档目标

本文描述当前仓库中 RAG Chatbot 的实际实现，供开发、维护、部署和故障排查使用。接口字段与调用示例见[后端接口文档](backend-api.md)，安装和使用步骤见[项目 README](../README.md)。

## 2. 系统概览

系统采用浏览器前端、FastAPI 后端和本地双存储的结构：

```mermaid
flowchart LR
    U[浏览器用户] -->|HTTP / SSE| F[Next.js 前端]
    F -->|REST / SSE| B[FastAPI 后端]
    B --> S[(SQLite app.db)]
    B --> V[(Chroma 向量库)]
    B --> C[聊天模型服务]
    B --> E[Embedding 服务]
```

| 层次     | 技术                                         | 主要职责                                            |
| -------- | -------------------------------------------- | --------------------------------------------------- |
| 前端     | Next.js 16、React 19、TypeScript、Ant Design | 配置模型、管理文档、显示流式回答、查看 QA trace     |
| API      | FastAPI、Pydantic                            | HTTP/SSE 协议、请求校验、响应序列化、业务错误映射   |
| 业务服务 | Python service classes                       | 配置、文档生命周期、问答编排和日志记录              |
| RAG 适配 | LangChain、Chroma                            | 文档加载、切分、向量写入、相似度检索、模型适配      |
| 业务存储 | SQLite                                       | 文档和切片事实数据、会话、消息、非敏感配置、QA 日志 |
| 向量存储 | Chroma                                       | 文档切片向量和检索元数据                            |

当前实现定位为单机、单后端进程、可信环境应用。系统没有身份认证、租户隔离或分布式锁。

## 3. 目录与模块职责

```text
rag-chatbot/
  frontend/
    app/                         # Next.js App Router 入口和全局样式
    src/api/                     # 后端 REST/SSE 客户端
    src/hooks/                   # 配置、文档和聊天状态编排
    src/components/              # 设置、文档管理、聊天与日志详情 UI
    src/types/api.ts             # 前端使用的 API 类型
  backend/
    app/main.py                  # FastAPI 工厂、依赖装配、CORS、异常处理
    app/api/                     # 路由层
    app/schemas/                 # Pydantic 请求/响应模型
    app/services/                # 配置、文档、聊天业务规则
    app/repositories/            # SQLite 数据访问
    app/rag/                     # 加载、切分、检索、模型和 SSE 适配
    tests/                       # 后端单元与接口测试
  docs/                          # 用户、架构和接口文档
```

### 3.1 前端边界

- `src/api/client.ts` 统一配置 API Base URL、JSON/Form 请求和错误归一化。
- `src/api/sse.ts` 与 `src/api/chat.ts` 负责解析 SSE 文本流，并要求流最终出现 `done` 或 `error` 事件。
- `use-provider-config.ts` 和 `use-embedding-config.ts` 维护两套独立配置状态。
- `use-documents.ts` 负责列表、上传、删除和全量重建。
- `use-chat-stream.ts` 保存当前页面内的消息、`session_id`、流状态和最近一次 `log_id`。
- `chat-workspace.tsx` 组合所有能力，并根据问答模型、Embedding 和文档状态控制可用性。

前端不保存 API Key。配置表单提交成功后，后端仅返回 `api_key_configured`，不会回显密钥。

### 3.2 后端分层

后端按“路由 → 服务 → 仓储/RAG 适配”组织：

```mermaid
flowchart TD
    R[api 路由] --> P[Pydantic schemas]
    R --> SV[services]
    SV --> RP[repositories]
    SV --> RG[rag adapters]
    RP --> DB[(SQLite)]
    RG --> CH[(Chroma)]
    RG --> EXT[外部模型服务]
```

- 路由层只处理 HTTP 参数、响应模型和 `app.state` 中的服务获取。
- 服务层承载校验、事务边界之外的补偿逻辑、状态转换和调用编排。
- 仓储层封装 SQLite 表与领域记录之间的转换。
- RAG 层隔离 LangChain、Chroma 和不同聊天模型 SDK 的差异。
- `app/main.py` 在启动时创建数据库、仓储、服务和向量存储，并挂载到 `app.state`。

## 4. 核心流程

### 4.1 问答模型配置

1. 前端读取 `GET /api/config/provider`。
2. 用户提交 provider 类型、模型、Base URL、API Key 和可选 `extra`。
3. `ConfigService` 校验 provider：
   - `openai`、`claude` 必须提供 API Key。
   - `ollama`、`local` 必须提供 Base URL，不要求 API Key。
4. 非敏感字段写入 SQLite `provider_configs`。
5. API Key 只写入 `ConfigService._runtime_api_key`，即当前 Python 进程内存。
6. 聊天时 `ProviderFactory` 按配置创建 LangChain 模型适配器。

后端重启后，SQLite 中的模型和 URL 仍存在，但内存 API Key 消失。云端 provider 会回到“尚未就绪”状态，必须重新提交配置。

### 4.2 Embedding 配置与默认文档初始化

Embedding 配置与问答模型完全独立：

1. `PUT /api/config/embedding` 校验模型、Base URL 和 API Key 均非空。
2. 模型与 Base URL 写入 SQLite `embedding_configs`，API Key 写入进程内存。
3. 配置暂时标记为已验证。
4. 路由立即调用 `DocumentService.initialize_default_documents()`。
5. 后端读取 `docs/example/小米Mimo CodingPlan.md`，上传或重建其向量索引。
6. 任一步失败都会撤销 `verified` 状态并返回错误；全部成功后配置才可用于后续上传和重建。

这里没有单独的“探测请求”。对默认文档执行真实向量写入就是连通性和兼容性验证。

### 4.3 文档上传与索引

```mermaid
sequenceDiagram
    participant UI as 前端
    participant API as Documents API
    participant DS as DocumentService
    participant SQL as SQLite
    participant VS as Chroma

    UI->>API: POST /api/documents (file)
    API->>DS: upload(filename, bytes)
    DS->>DS: 校验扩展名/非空/Embedding 状态
    DS->>DS: UTF-8 解码并按 800/100 切片
    DS->>SQL: 创建 document 和 chunks
    DS->>VS: 写入向量与 metadata
    alt 索引成功
        DS-->>UI: DocumentRead(parse_status=ready)
    else 索引失败
        DS->>SQL: 标记 index_error
        DS->>VS: 尝试清理本次向量
        DS->>SQL: 清理成功时删除本次 SQLite 数据
        DS-->>UI: provider_invocation_error
    end
```

当前后端接受 `.txt`、`.md`、`.pdf` 和 `.docx`。文本和 Markdown 必须是 UTF-8；PDF 提取可搜索文本并按页保留来源信息，Word 提取段落和表格文本。没有可提取文本的文件（例如未 OCR 的扫描版 PDF）会被拒绝。切片默认大小为 800 字符，重叠 100 字符。

SQLite 是文档正文切片的事实来源。重建索引从 SQLite chunks 重新生成向量，不依赖原始上传文件仍然存在。

### 4.4 索引替换、删除与补偿

Chroma 中每次写入使用新的 vector ID，同时 metadata 保留稳定的 SQLite `chunk_id`、`document_id`、文件名和切片序号。

单文档重建采用“先写新版本，再删旧版本”：

1. 查询该文档旧 vector IDs。
2. 写入一套完整的新 vector IDs。
3. 新版本成功后删除旧 IDs。
4. 新版本写入或旧版本删除失败时，撤销本次新 IDs，保留原可检索版本。

删除采用补偿流程：先把文档状态标记为 `delete_error`，再删除 Chroma 向量和 SQLite 文档；中途失败时尝试从删除前的 SQLite chunks 恢复向量与原状态。

同一个 `document_id` 的上传后半程、删除和重建在单进程内共享可重入锁，不同文档可以并行。该锁不跨进程，因此当前架构不适合直接启动多个后端 worker 对同一数据目录写入。

### 4.5 RAG 问答

```mermaid
sequenceDiagram
    participant UI as 前端
    participant CS as ChatService
    participant SQL as SQLite
    participant CH as Chroma
    participant LLM as Chat Provider

    UI->>CS: question, session_id?, document_ids?
    CS->>SQL: 复用或创建会话，读取最近 8 条消息
    CS->>CH: 相似度检索，最多 4 个切片
    CH-->>CS: chunks + relevance scores
    CS->>CS: 构造系统、历史、上下文和用户消息
    CS->>SQL: 保存用户消息
    CS->>LLM: invoke 或 stream
    LLM-->>CS: 完整回答或增量内容
    CS->>SQL: 保存助手消息和 QA trace
    CS-->>UI: JSON 或 SSE
```

`document_ids` 的语义：

- 省略或为 `null`：检索全部可用文档。
- 非空数组：只检索指定文档。
- 空数组：明确跳过文档检索。

没有 Embedding 客户端、没有文档或未命中切片时，检索结果为空；只要问答模型已就绪，系统仍会构造“无文档上下文”的消息并调用模型完成普通聊天。

### 4.6 SSE 流式协议

流式接口按顺序发送以下事件：

- `citation`：每个命中文档切片一条。
- `delta`：模型输出增量，可能出现多条。
- `done`：成功终止事件，包含 `session_id` 和 `log_id`。
- `error`：失败终止事件，包含安全错误文案和 `log_id`。

前端把 `done` 和 `error` 都视为终止事件。如果连接结束但没有收到任一终止事件，前端主动报错，避免界面永久停留在 streaming 状态。

### 4.7 QA 日志与 trace

每次普通或流式问答都会写入 `qa_logs`：

- 摘要：问题、回答、引用、provider、模型、耗时和错误。
- trace：检索查询、完整命中切片、实际模型 messages、模型输出、provider/model、耗时和错误。

列表接口不读取或返回 trace；详情接口才返回完整 trace。API Key 不进入响应或 trace，provider 和检索异常会先归一化为稳定错误文案。

trace 仍然包含敏感业务数据，例如完整文档片段、问题、回答和 prompt。它不是普通运行日志，必须按业务数据保护。

## 5. 数据模型与持久化

SQLite 默认位于 `backend/.data/app.db`，包含：

| 表                  | 内容                                           |
| ------------------- | ---------------------------------------------- |
| `documents`         | 文件名、格式、大小、哈希、解析状态、软删除时间 |
| `document_chunks`   | 文档切片正文和元数据                           |
| `chat_sessions`     | 会话 ID、标题和时间                            |
| `chat_messages`     | 会话中的 user/assistant 消息                   |
| `provider_configs`  | 当前问答 provider 的非敏感配置                 |
| `embedding_configs` | 当前 Embedding 模型和 Base URL                 |
| `qa_logs`           | 问答摘要、引用、错误和 trace JSON              |

Chroma 默认位于 `backend/.data/chroma/`，集合名为 `document_chunks`。SQLite chunks 可以用于重建 Chroma，因此备份时 SQLite 优先级最高；为了快速恢复和保留当前索引状态，建议两者一起备份。

## 6. 错误处理

领域异常继承 `ApiError`，由 FastAPI 统一转换为：

```json
{
  "code": "invalid_embedding_config",
  "message": "未配置向量模型",
  "details": {}
}
```

主要错误类别包括无效文档、文档不存在、无效问答配置、无效 Embedding 配置、外部模型/索引调用失败和日志不存在。Pydantic/FastAPI 自身的请求校验错误仍使用 FastAPI 标准 `detail` 结构。

## 7. 安全边界

当前已有的安全措施：

- 问答和 Embedding API Key 不持久化、不回显。
- QA 错误响应与 trace 会移除当前问答 API Key，并避免保存底层连接详情。
- 前端以纯文本展示模型和文档内容，不执行其中的 HTML。
- CORS 只允许本机 3000 端口的两个来源。

当前未提供：

- 身份认证和授权。
- 用户/租户数据隔离。
- HTTPS、限流、防滥用和 CSRF 设计。
- QA 日志保留期、自动清理和导出审计。
- 分布式锁、多 worker 写入协调和远程共享存储。

因此只建议绑定 `127.0.0.1` 或部署在受控可信网络中。

## 8. 测试策略

后端测试覆盖路由、Pydantic schema、仓储、文档补偿、Chroma 检索过滤、provider 适配、普通/流式问答、日志和完整文档问答流程。外部模型通过确定性替身隔离。

前端已配置 Vitest、Testing Library 和 jsdom，Lint 使用 ESLint，生产构建使用 Next.js build。当前工作区的前端测试文件已被移除，因此 `pnpm.cmd --dir frontend test` 会报告没有找到测试文件；后续恢复测试时应优先覆盖状态 hooks、API/SSE 处理和主要页面交互。

完整验证命令见[项目 README](../README.md#常用验证命令)。

## 9. 部署与扩展注意事项

- `app/main.py` 的默认数据目录固定为 `backend/.data`；`app/core/settings.py` 中的环境配置对象当前没有接入应用工厂。
- CORS 来源在 `app/main.py` 中固定为本机 3000 端口，部署到其他域名时必须调整。
- 当前单进程锁只保证一个 Python 进程内同文档操作串行化。多 worker 或多实例部署前需要引入跨进程锁和共享存储设计。
- 新增聊天 provider 时，应实现内部 `invoke`/`stream` 最小协议，并在配置校验、前端类型和设置表单中同步增加类型。
- 新增文档格式时，应同时更新后端白名单、loader、前端文件选择器、接口文档和测试。
- 更换向量库时，应保留 `index_chunks`、`delete_document`、`retrieve` 和文档锁语义，避免业务服务直接依赖供应商 SDK。
