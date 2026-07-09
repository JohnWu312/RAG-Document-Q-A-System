# Backend

文档问答系统的后端服务, 提供文档管理、RAG 问答、流式回答、AI provider 配置和问答日志 API。

## 项目结构

```text
backend/
  app/
    main.py                 # FastAPI 应用工厂和路由注册
    api/                    # HTTP API 路由
    core/                   # 错误类型和基础配置
    schemas/                # Pydantic 请求/响应模型
    services/               # 业务服务层
    repositories/           # SQLite 持久化访问层
    rag/                    # 文档加载、切分、检索、provider、流式适配
  tests/                    # 单元测试和 API 流程测试
  pyproject.toml            # Python 依赖和项目配置
  uv.lock                   # uv 锁文件
```

更完整的结构说明和手动验证步骤见 [docs/backend-document-qa-core.md](../docs/backend-document-qa-core.md)。

## 本地启动

```bash
cd backend
uv run uvicorn app.main:create_app --factory --reload --host 127.0.0.1 --port 8000
```

默认使用 `fake` provider, 不需要真实 API key。服务数据会写入 `backend/.data/app.db`, 该目录不应提交。

Swagger 地址:

```text
http://127.0.0.1:8000/docs
```

## Provider 配置方式

用户填写:

- `provider_type`
- `model`
- `base_url`
- `api_key`

然后调用:

```bash
curl -X PUT http://127.0.0.1:8000/api/config/provider ^
  -H "Content-Type: application/json" ^
  -d "{\"provider_type\":\"openai\",\"model\":\"gpt-4o-mini\",\"base_url\":\"https://api.example.test/v1\",\"api_key\":\"your-real-key\"}"
```

后端处理规则:

- `provider_type / model / base_url / extra` 会保存到 SQLite, 方便后续回显。
- `api_key` 只保存在当前后端进程内存里, 不入库。
- `GET /api/config/provider` 不会返回 `api_key`, 只返回 `api_key_configured`。
- 后端重启后内存里的 `api_key` 会丢失, 前端需要重新弹出初始化窗口。

读取当前配置:

```bash
curl http://127.0.0.1:8000/api/config/provider
```

示例响应:

```json
{
  "provider_type": "openai",
  "model": "gpt-4o-mini",
  "base_url": "https://api.example.test/v1",
  "extra": {},
  "api_key_configured": true
}
```

## 支持的 provider

- `fake`: 本地测试 provider
- `openai`: OpenAI 或兼容 OpenAI Chat Completions 协议的服务
- `claude`: Anthropic Claude
- `ollama`: 本地 Ollama
- `local`: `ollama` 的兼容别名

`openai` 和 `claude` 初始化时必须传 `api_key`; `fake`、`ollama` 和 `local` 不需要。

## 聊天接口

初始化配置完成后, 聊天接口只需要传问题:

```bash
curl -X POST http://127.0.0.1:8000/api/chat ^
  -H "Content-Type: application/json" ^
  -d "{\"question\":\"RAG uses what?\"}"
```

接口响应会返回 `session_id`。如果要继续同一轮多轮对话, 后续请求必须把这个 `session_id` 带回去:

```bash
curl -X POST http://127.0.0.1:8000/api/chat ^
  -H "Content-Type: application/json" ^
  -d "{\"question\":\"我刚刚问了什么?\",\"session_id\":\"上一轮响应里的 session_id\"}"
```

如果不传 `session_id`, 后端会创建新会话, 这时模型看不到之前那轮聊天历史。没有检索到相关文档时, 后端不会写死答案, 而是把“未检索到相关文档”的状态放进 prompt, 由模型结合聊天历史决定如何回答。

流式回答:

```bash
curl -N -X POST http://127.0.0.1:8000/api/chat/stream ^
  -H "Content-Type: application/json" ^
  -d "{\"question\":\"Please answer in streaming mode\"}"
```

Ollama 初始化示例:

```bash
ollama pull llama3.1
```

```bash
curl -X PUT http://127.0.0.1:8000/api/config/provider ^
  -H "Content-Type: application/json" ^
  -d "{\"provider_type\":\"ollama\",\"model\":\"llama3.1\",\"base_url\":\"http://127.0.0.1:11434\"}"
```

## 测试

在仓库根目录运行:

```bash
uv run --directory backend pytest -q
```

当前测试覆盖:

- 文档上传、查询、删除
- 普通问答和 SSE 流式问答
- 多轮会话上下文
- provider 初始化配置
- API key 内存保存和不回显
- 日志记录和基础仓储
