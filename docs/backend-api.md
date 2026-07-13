# 后端接口文档

## 1. 基本信息

- 默认 Base URL：`http://127.0.0.1:8000`
- API 前缀：`/api`
- Swagger UI：`http://127.0.0.1:8000/docs`
- OpenAPI JSON：`http://127.0.0.1:8000/openapi.json`
- JSON 编码：UTF-8
- 时间字段：ISO 8601 字符串，例如 `2026-07-13T10:30:00+00:00`
- 身份认证：当前版本无认证

除文件上传和 SSE 外，请求与响应均使用 `application/json`。

## 2. 接口总览

| 方法     | 路径                                   | 说明                            |
| -------- | -------------------------------------- | ------------------------------- |
| `GET`    | `/api/health`                          | 健康检查                        |
| `GET`    | `/api/config/provider`                 | 读取问答模型配置                |
| `PUT`    | `/api/config/provider`                 | 保存问答模型配置                |
| `GET`    | `/api/config/embedding`                | 读取 Embedding 配置             |
| `PUT`    | `/api/config/embedding`                | 保存 Embedding 并初始化默认文档 |
| `POST`   | `/api/documents`                       | 上传文档并建立索引              |
| `POST`   | `/api/documents/initialize-defaults`   | 初始化内置示例文档              |
| `GET`    | `/api/documents`                       | 获取文档列表                    |
| `POST`   | `/api/documents/rebuild`               | 重建全部文档索引                |
| `POST`   | `/api/documents/{document_id}/rebuild` | 重建单个文档索引                |
| `GET`    | `/api/documents/{document_id}`         | 获取文档与切片详情              |
| `DELETE` | `/api/documents/{document_id}`         | 删除文档与向量                  |
| `POST`   | `/api/chat`                            | 普通问答                        |
| `POST`   | `/api/chat/stream`                     | SSE 流式问答                    |
| `GET`    | `/api/logs/qa`                         | 获取 QA 日志摘要列表            |
| `GET`    | `/api/logs/qa/{log_id}`                | 获取 QA 日志与完整 trace        |

## 3. 通用约定

### 3.1 业务错误

后端业务异常统一返回：

```json
{
  "code": "invalid_embedding_config",
  "message": "未配置向量模型",
  "details": {}
}
```

| HTTP 状态码 | `code`                      | 场景                                          |
| ----------- | --------------------------- | --------------------------------------------- |
| `400`       | `invalid_document_format`   | 文件扩展名不支持、内容为空或无法按 UTF-8 解析 |
| `404`       | `document_not_found`        | 文档不存在或已删除                            |
| `404`       | `qa_log_not_found`          | QA 日志不存在                                 |
| `422`       | `invalid_provider_config`   | 问答模型配置缺失或不合法                      |
| `422`       | `invalid_embedding_config`  | Embedding 配置缺失、未验证或存储不可用        |
| `502`       | `provider_invocation_error` | 模型、Embedding、向量索引或检索调用失败       |

Pydantic/FastAPI 参数校验错误也使用 `422`，但响应是 FastAPI 标准格式：

```json
{
  "detail": [
    {
      "type": "missing",
      "loc": ["body", "question"],
      "msg": "Field required",
      "input": {}
    }
  ]
}
```

### 3.2 API Key

- 问答模型和 Embedding API Key 只保存在当前后端进程内存中。
- GET 接口和日志不会返回 API Key 明文。
- 后端重启后，`api_key_configured` 和 Embedding `verified` 会恢复为 `false`。
- 更新云端问答配置或 Embedding 配置时，必须重新提交完整 API Key。

### 3.3 `document_ids` 语义

聊天请求中的 `document_ids` 有三种含义：

| 值                 | 行为                             |
| ------------------ | -------------------------------- |
| 字段省略或 `null`  | 检索全部可用文档                 |
| `[]`               | 明确跳过文档检索，只进行普通聊天 |
| `["id-1", "id-2"]` | 只在指定文档中检索               |

## 4. 健康检查

### `GET /api/health`

用于确认 FastAPI 进程已启动。

成功响应 `200`：

```json
{
  "status": "ok"
}
```

PowerShell 示例：

```powershell
curl.exe http://127.0.0.1:8000/api/health
```

## 5. 问答模型配置

### ProviderConfigRead

| 字段                 | 类型             | 说明                                     |
| -------------------- | ---------------- | ---------------------------------------- |
| `provider_type`      | `string`         | `openai`、`claude`、`ollama` 或 `local`  |
| `model`              | `string`         | 模型名称                                 |
| `base_url`           | `string \| null` | 服务地址                                 |
| `extra`              | `object`         | 透传给 LangChain 模型构造器的附加参数    |
| `api_key_configured` | `boolean`        | 当前进程是否持有 API Key，不代表返回密钥 |

### `GET /api/config/provider`

读取当前激活的问答模型配置。

成功响应 `200`：

```json
{
  "provider_type": "openai",
  "model": "gpt-4o-mini",
  "base_url": "https://api.openai.com/v1",
  "extra": {},
  "api_key_configured": true
}
```

如果从未保存配置，返回 `422 invalid_provider_config`。

### `PUT /api/config/provider`

保存并激活问答模型配置。

请求字段：

| 字段            | 类型             | 必填     | 说明                                       |
| --------------- | ---------------- | -------- | ------------------------------------------ |
| `provider_type` | `string`         | 是       | 支持 `openai`、`claude`、`ollama`、`local` |
| `model`         | `string`         | 是       | 去除首尾空格后不能为空                     |
| `base_url`      | `string \| null` | 否       | `ollama`、`local` 必填                     |
| `api_key`       | `string \| null` | 条件必填 | `openai`、`claude` 必填                    |
| `extra`         | `object`         | 否       | 默认 `{}`，键值透传给模型 SDK              |

OpenAI-compatible 请求示例：

```json
{
  "provider_type": "openai",
  "model": "gpt-4o-mini",
  "base_url": "https://api.openai.com/v1",
  "api_key": "<YOUR_CHAT_API_KEY>",
  "extra": {}
}
```

Ollama 请求示例：

```json
{
  "provider_type": "ollama",
  "model": "llama3.1",
  "base_url": "http://127.0.0.1:11434",
  "api_key": null,
  "extra": {}
}
```

成功响应 `200`，结构为 `ProviderConfigRead`。响应不会包含 `api_key`。

常见失败：

- `422 invalid_provider_config`：不支持的 provider、模型为空、云端 provider 缺少 Key、本地 provider 缺少 Base URL。

## 6. Embedding 配置

### EmbeddingConfigRead

| 字段                 | 类型      | 说明                               |
| -------------------- | --------- | ---------------------------------- |
| `model`              | `string`  | Embedding 模型名称                 |
| `base_url`           | `string`  | OpenAI-compatible 服务地址         |
| `api_key_configured` | `boolean` | 当前进程是否持有 Embedding API Key |
| `verified`           | `boolean` | 当前进程是否已完成默认文档索引验证 |

### `GET /api/config/embedding`

读取当前 Embedding 配置状态。

从未配置时仍返回 `200`：

```json
{
  "model": "",
  "base_url": "",
  "api_key_configured": false,
  "verified": false
}
```

已配置且当前进程已验证时：

```json
{
  "model": "embedding-3",
  "base_url": "https://open.bigmodel.cn/api/paas/v4/",
  "api_key_configured": true,
  "verified": true
}
```

### `PUT /api/config/embedding`

保存 Embedding 配置，并立即为内置示例文档建立或重建索引。服务必须兼容 OpenAI `/embeddings`。

请求字段：

| 字段       | 类型     | 必填 | 说明                   |
| ---------- | -------- | ---- | ---------------------- |
| `model`    | `string` | 是   | 去除首尾空格后不能为空 |
| `base_url` | `string` | 是   | 去除首尾空格后不能为空 |
| `api_key`  | `string` | 是   | 只保存在当前进程内存中 |

请求示例：

```json
{
  "model": "embedding-3",
  "base_url": "https://open.bigmodel.cn/api/paas/v4/",
  "api_key": "<YOUR_EMBEDDING_API_KEY>"
}
```

成功响应 `200`，结构为 `EmbeddingConfigRead`，且 `verified=true`。

副作用：

- 保存模型和 Base URL 到 SQLite。
- 保存 API Key 到进程内存。
- 读取 `docs/example/小米Mimo CodingPlan.md`。
- 新文档执行上传和索引，已存在且内容哈希一致的文档执行重建。

如果默认文件读取或实际向量写入失败，接口返回错误并把 `verified` 撤销为 `false`。

常见失败：

- `422 invalid_embedding_config`：模型、Base URL 或 API Key 为空。
- `502 provider_invocation_error`：默认文档不可用、Embedding 请求失败或向量索引失败。

## 7. 文档管理

### DocumentRead

| 字段           | 类型      | 说明                                           |
| -------------- | --------- | ---------------------------------------------- |
| `id`           | `string`  | UUID 文档 ID                                   |
| `filename`     | `string`  | 原文件名                                       |
| `format`       | `string`  | `txt` 或 `md`                                  |
| `size_bytes`   | `integer` | 原始字节数                                     |
| `parse_status` | `string`  | 常见值：`ready`、`index_error`、`delete_error` |
| `created_at`   | `string`  | ISO 8601 时间                                  |

### DocumentChunkRead

| 字段          | 类型      | 说明                |
| ------------- | --------- | ------------------- |
| `id`          | `string`  | SQLite chunk ID     |
| `document_id` | `string`  | 所属文档 ID         |
| `chunk_index` | `integer` | 从 0 开始的切片序号 |
| `content`     | `string`  | 完整切片正文        |

### `POST /api/documents`

上传单个文档并完成 UTF-8 解码、切分、SQLite 写入和 Chroma 索引。

- Content-Type：`multipart/form-data`
- 表单字段：`file`
- 支持扩展名：`.txt`、`.md`、`.pdf`、`.docx`
- PDF 会提取可搜索文本并按页写入来源信息；扫描件需先经 OCR。`.docx` 会提取段落和表格文本；旧版二进制 `.doc` 暂不支持。
- 内容：必须为非空 UTF-8 文本
- 前置条件：Embedding 在当前进程中已验证

PowerShell 示例：

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/documents `
  -F "file=@README.md;type=text/markdown"
```

成功响应 `200`，结构为 `DocumentRead`：

```json
{
  "id": "8c839539-6e65-4a96-991d-3a6b827b0475",
  "filename": "README.md",
  "format": "md",
  "size_bytes": 4280,
  "parse_status": "ready",
  "created_at": "2026-07-13T10:30:00+00:00"
}
```

常见失败：

- `400 invalid_document_format`：扩展名不支持、内容为空或不是 UTF-8。
- `422 invalid_embedding_config`：Embedding 未验证。
- `502 provider_invocation_error`：向量索引失败。

### `POST /api/documents/initialize-defaults`

显式初始化仓库内置示例文档。`PUT /api/config/embedding` 已自动执行同一流程；本接口适合重新触发初始化。

请求体：无。

成功响应 `200`：

```json
{
  "items": [
    {
      "id": "document-id",
      "filename": "example.md",
      "format": "md",
      "size_bytes": 1024,
      "parse_status": "ready",
      "created_at": "2026-07-13T10:30:00+00:00"
    }
  ]
}
```

常见失败：`422 invalid_embedding_config`、`502 provider_invocation_error`。

### `GET /api/documents`

返回所有未删除文档的列表。

成功响应 `200`：

```json
{
  "items": [
    {
      "id": "document-id",
      "filename": "guide.md",
      "format": "md",
      "size_bytes": 2048,
      "parse_status": "ready",
      "created_at": "2026-07-13T10:30:00+00:00"
    }
  ]
}
```

读取列表不要求 Embedding 已验证。

### `GET /api/documents/{document_id}`

返回文档元数据和 SQLite 中的完整 chunks。

成功响应 `200`：

```json
{
  "id": "document-id",
  "filename": "guide.md",
  "format": "md",
  "size_bytes": 2048,
  "parse_status": "ready",
  "created_at": "2026-07-13T10:30:00+00:00",
  "chunks": [
    {
      "id": "chunk-id",
      "document_id": "document-id",
      "chunk_index": 0,
      "content": "第一段切片正文"
    }
  ]
}
```

失败：`404 document_not_found`。

### `DELETE /api/documents/{document_id}`

删除 Chroma 中该文档的全部向量，并在 SQLite 中软删除文档及其 chunks。删除过程包含失败补偿。

成功响应 `200`：

```json
{
  "status": "deleted"
}
```

读取和删除不要求 Embedding 已验证。

常见失败：

- `404 document_not_found`
- `502 provider_invocation_error`

### `POST /api/documents/{document_id}/rebuild`

使用 SQLite 中现有 chunks 和当前 Embedding 配置替换单个文档的向量。原始上传文件不是重建依赖。

请求体：无。

成功响应 `200`：

```json
{
  "document_id": "document-id",
  "status": "rebuilt"
}
```

成功后 `index_error` 或 `delete_error` 状态会收敛回 `ready`。

常见失败：`404 document_not_found`、`422 invalid_embedding_config`、`502 provider_invocation_error`。

### `POST /api/documents/rebuild`

逐个重建全部未删除文档。单个文档失败不会中断其余文档。

请求体：无。

成功响应 `200`：

```json
{
  "succeeded_document_ids": ["document-id-1"],
  "failed_documents": {
    "document-id-2": "Document rebuild failed"
  }
}
```

即使部分文档失败，HTTP 状态仍为 `200`；调用方必须检查 `failed_documents`。如果调用前 Embedding 未验证，则整个请求返回 `422 invalid_embedding_config`。

## 8. 普通问答

### ChatRequest

| 字段           | 类型               | 必填 | 说明                                                 |
| -------------- | ------------------ | ---- | ---------------------------------------------------- |
| `question`     | `string`           | 是   | 最少 1 个字符；仅空格会通过 schema，但模型行为不保证 |
| `session_id`   | `string \| null`   | 否   | 已存在时复用会话；未知 ID 会创建新会话               |
| `document_ids` | `string[] \| null` | 否   | 检索范围，语义见通用约定                             |

### Citation

| 字段          | 类型             | 说明                   |
| ------------- | ---------------- | ---------------------- |
| `document_id` | `string`         | 文档 ID                |
| `filename`    | `string`         | 文件名                 |
| `chunk_id`    | `string`         | SQLite chunk ID        |
| `snippet`     | `string`         | 切片前 200 个字符      |
| `score`       | `number \| null` | Chroma relevance score |

### `POST /api/chat`

执行完整问答，并在一个 JSON 响应中返回答案。

请求示例：

```json
{
  "question": "这份文档的主要结论是什么？",
  "session_id": null,
  "document_ids": ["document-id"]
}
```

成功响应 `200`：

```json
{
  "answer": "文档的主要结论是……",
  "session_id": "session-id",
  "citations": [
    {
      "document_id": "document-id",
      "filename": "guide.md",
      "chunk_id": "chunk-id",
      "snippet": "相关文档片段……",
      "score": 0.91
    }
  ],
  "log_id": "qa-log-id"
}
```

后续请求带回 `session_id` 可复用最近 8 条历史消息。

常见失败：

- `422 invalid_provider_config`：问答配置缺失、API Key 缺失或 provider 不可用。
- `502 provider_invocation_error`：检索、消息构造或模型调用失败。
- `422` FastAPI 校验错误：问题字段缺失或空字符串。

失败调用也会尽量写入 QA 日志和安全 trace。

## 9. SSE 流式问答

### `POST /api/chat/stream`

请求体与 `POST /api/chat` 相同，响应 Content-Type 为 `text/event-stream`。

PowerShell 示例：

```powershell
curl.exe -N -X POST http://127.0.0.1:8000/api/chat/stream `
  -H "Content-Type: application/json" `
  -d '{"question":"请总结文档","document_ids":null}'
```

每个事件格式：

```text
event: <event-name>
data: <JSON>

```

### `citation`

每个命中切片发送一次，在模型输出前出现：

```text
event: citation
data: {"document_id":"document-id","filename":"guide.md","chunk_id":"chunk-id","snippet":"相关片段","score":0.91}
```

### `delta`

模型输出增量，可能发送多次：

```text
event: delta
data: {"content":"文档"}
```

### `done`

成功终止事件，只发送一次：

```text
event: done
data: {"session_id":"session-id","log_id":"qa-log-id"}
```

### `error`

失败终止事件，只发送一次：

```text
event: error
data: {"message":"Document retrieval failed","log_id":"qa-log-id"}
```

SSE 生成阶段的业务错误通过 `error` 事件表达，HTTP 响应通常已经是 `200`。客户端不能只依赖 HTTP 状态码，必须等待 `done` 或 `error`。连接在两者都未出现时结束，应视为异常中断。

## 10. QA 日志

### QALogRead

| 字段            | 类型              | 说明               |
| --------------- | ----------------- | ------------------ |
| `id`            | `string`          | 日志 ID            |
| `session_id`    | `string`          | 会话 ID            |
| `question`      | `string`          | 用户问题           |
| `answer`        | `string \| null`  | 完整或部分模型输出 |
| `citations`     | `Citation[]`      | 引用摘要           |
| `provider_type` | `string \| null`  | 实际 provider      |
| `model`         | `string \| null`  | 实际模型           |
| `latency_ms`    | `integer \| null` | 总耗时毫秒数       |
| `created_at`    | `string`          | ISO 8601 时间      |
| `error`         | `string \| null`  | 归一化错误文案     |

### `GET /api/logs/qa`

返回 QA 日志摘要，不读取或返回完整 trace。

成功响应 `200`：

```json
{
  "items": [
    {
      "id": "qa-log-id",
      "session_id": "session-id",
      "question": "请总结文档",
      "answer": "文档主要介绍……",
      "citations": [],
      "provider_type": "openai",
      "model": "gpt-4o-mini",
      "latency_ms": 1260,
      "created_at": "2026-07-13T10:30:00+00:00",
      "error": null
    }
  ]
}
```

### `GET /api/logs/qa/{log_id}`

返回摘要字段和完整 `trace`。

`trace` 结构：

```json
{
  "retrieval_query": "请总结文档",
  "retrieved_chunks": [
    {
      "chunk_id": "chunk-id",
      "document_id": "document-id",
      "filename": "guide.md",
      "content": "完整切片正文",
      "score": 0.91
    }
  ],
  "messages": [
    { "role": "system", "content": "系统提示词" },
    { "role": "user", "content": "请总结文档" }
  ],
  "model_output": "文档主要介绍……",
  "provider": {
    "type": "openai",
    "model": "gpt-4o-mini"
  },
  "latency_ms": 1260,
  "error": null
}
```

成功响应 `200`。日志不存在时返回 `404 qa_log_not_found`。

安全提示：列表已包含问题、回答和引用摘要；详情还包含完整检索正文和最终模型消息。当前接口无认证，只能在可信环境开放。

## 11. CORS 与部署约束

后端默认允许以下浏览器来源：

- `http://localhost:3000`
- `http://127.0.0.1:3000`

允许携带凭据，并允许所有方法和请求头。部署到其他域名时，需要在 `backend/app/main.py` 中调整 CORS 白名单，并在前端设置 `NEXT_PUBLIC_API_BASE_URL`。

当前 API 没有分页、认证、速率限制或租户隔离。QA 日志接口尤其不应直接暴露到公网。
