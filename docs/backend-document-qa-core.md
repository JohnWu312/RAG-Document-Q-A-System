# 后端文档问答核心说明

本文档面向项目开发和交付阅读, 说明 `backend/` 的结构、运行方式、测试方式和 provider 配置约定。

## 能力范围

- 上传 TXT 和 Markdown 文档
- 解析文档并保存元数据与文本 chunks
- 基于文档 chunks 检索上下文并生成回答
- 支持普通问答和 SSE 流式问答
- 支持多轮会话上下文
- 支持 provider 初始化配置读取和更新
- 聊天请求只需要传问题, 模型配置由后端当前 active provider 提供
- 记录问答日志, 包括问题、回答、引用片段和 provider 信息

## 项目结构

```text
backend/
  app/
    main.py
    api/
      documents.py          # /api/documents 上传、列表、详情、删除
      chat.py               # /api/chat 普通问答和 /api/chat/stream 流式问答
      config.py             # /api/config/provider provider 初始化配置
      logs.py               # /api/logs/qa 问答日志
    core/
      errors.py             # 业务异常和 HTTP 错误映射
      settings.py           # 基础设置
    schemas/
      documents.py          # 文档请求/响应模型
      chat.py               # 聊天请求/响应和 citation 模型
      config.py             # provider 配置模型
      logs.py               # 日志响应模型
    services/
      document_service.py   # 文档校验、解析、切分、索引
      chat_service.py       # 检索、上下文组装、provider 调用、日志记录
      config_service.py     # provider 配置读写、校验和内存态 API key 管理
    repositories/
      database.py           # SQLite 初始化和连接管理
      documents.py          # 文档和 chunks 持久化
      chat_sessions.py      # 会话和消息持久化
      provider_config.py    # provider 非敏感配置持久化
      qa_logs.py            # 问答日志持久化
    rag/
      loaders.py            # TXT/Markdown 加载
      splitter.py           # 文本切分
      vector_store.py       # 本地轻量检索
      chains.py             # prompt/messages 组装
      providers.py          # fake, OpenAI-compatible, Claude, Ollama provider adapter
      streaming.py          # SSE 事件格式化
  tests/
```

## 启动方式

```bash
cd backend
uv run uvicorn app.main:create_app --factory --reload --host 127.0.0.1 --port 8000
```

默认数据库文件:

```text
backend/.data/app.db
```

API 文档:

```text
http://127.0.0.1:8000/docs
```

## 自动化测试

在仓库根目录运行:

```bash
uv run --directory backend pytest -q
```

当前测试重点:

- 文档上传、查询、删除
- 普通问答和流式问答
- 多轮会话上下文
- provider 初始化配置
- API key 内存保存和不回显
- 仓储层和日志记录

## 手动验证 API

以下命令在另一个终端运行。

### 1. 健康检查

```bash
curl http://127.0.0.1:8000/api/health
```

期望返回:

```json
{"status":"ok"}
```

### 2. 初始化 Provider

OpenAI-compatible:

```bash
curl -X PUT http://127.0.0.1:8000/api/config/provider ^
  -H "Content-Type: application/json" ^
  -d "{\"provider_type\":\"openai\",\"model\":\"gpt-4o-mini\",\"base_url\":\"https://api.example.test/v1\",\"api_key\":\"your-real-key\"}"
```

Claude:

```bash
curl -X PUT http://127.0.0.1:8000/api/config/provider ^
  -H "Content-Type: application/json" ^
  -d "{\"provider_type\":\"claude\",\"model\":\"claude-sonnet-4-5\",\"api_key\":\"your-real-key\"}"
```

Ollama:

```bash
ollama pull llama3.1
```

```bash
curl -X PUT http://127.0.0.1:8000/api/config/provider ^
  -H "Content-Type: application/json" ^
  -d "{\"provider_type\":\"ollama\",\"model\":\"llama3.1\",\"base_url\":\"http://127.0.0.1:11434\"}"
```

### 3. 查看当前 Provider

```bash
curl http://127.0.0.1:8000/api/config/provider
```

响应不会包含 `api_key`, 只会通过 `api_key_configured` 告诉前端当前进程是否已有 key。

### 4. 上传 Markdown 文档

```bash
curl -X POST http://127.0.0.1:8000/api/documents ^
  -F "file=@README.md;type=text/markdown"
```

### 5. 查看文档列表

```bash
curl http://127.0.0.1:8000/api/documents
```

返回里的 `items[0].id` 可用于后续查询或删除。

### 6. 普通问答

```bash
curl -X POST http://127.0.0.1:8000/api/chat ^
  -H "Content-Type: application/json" ^
  -d "{\"question\":\"这份文档讲了什么?\"}"
```

响应中的 `session_id` 是多轮对话标识。继续同一会话时, 后续请求需要带回这个值:

```bash
curl -X POST http://127.0.0.1:8000/api/chat ^
  -H "Content-Type: application/json" ^
  -d "{\"question\":\"我刚刚问了什么?\",\"session_id\":\"上一轮响应里的 session_id\"}"
```

如果不传 `session_id`, 后端会创建新会话。没有检索到相关文档时, 后端会把“未检索到相关文档”写入 prompt, 让模型结合聊天历史回答或明确说明文档上下文不足。

### 7. 流式问答

```bash
curl -N -X POST http://127.0.0.1:8000/api/chat/stream ^
  -H "Content-Type: application/json" ^
  -d "{\"question\":\"请流式回答文档内容\"}"
```

期望看到 SSE 文本事件:

```text
event: delta
event: done
```

## Provider 配置约定

当前支持以下 provider 类型:

- `fake`: 默认测试 provider, 不需要真实 API key
- `openai`: OpenAI 或兼容 OpenAI 协议的服务
- `claude`: Anthropic Claude
- `ollama`: 本地 Ollama 服务
- `local`: `ollama` 的兼容别名

配置接口:

```text
PUT /api/config/provider
GET /api/config/provider
```

`PUT /api/config/provider` 接收:

- `provider_type`
- `model`
- `base_url`
- `extra`
- `api_key`

持久化规则:

- `provider_type / model / base_url / extra` 会入库
- `api_key` 只保存在当前后端进程内存里
- `api_key` 不会出现在 `GET /api/config/provider` 响应里
- 后端重启后需要重新配置真实 API key

## 设计说明

这个版本采用“初始化配置一次, 聊天只传问题”的流程:

- 前端进入应用时调用 `GET /api/config/provider`
- 如果没有配置或 `api_key_configured=false`, 前端弹出初始化窗口
- 用户填写模型、URL 和 API key
- 前端调用 `PUT /api/config/provider`
- 后续聊天请求只发 `question / session_id / document_ids`

这样可以避免每次聊天都传 provider 信息, 同时也不把 API key 落库。代价是后端重启后需要重新输入 key, 这是当前项目更清晰的安全边界。
