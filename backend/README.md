# Backend

RAG Chatbot 的 FastAPI 后端，负责模型配置、文档切分与索引、问答、会话和 QA 日志。

## 启动

在仓库根目录执行：

```powershell
uv sync --directory backend
uv run --directory backend uvicorn app.main:create_app --factory --reload --host 127.0.0.1 --port 8000
```

- 服务地址：`http://127.0.0.1:8000`
- Swagger UI：`http://127.0.0.1:8000/docs`
- 健康检查：`GET /api/health`

## 验证

```powershell
uv run --directory backend pytest -q
uv run --directory backend ruff check --no-fix app tests
```

## 相关文档

- [项目使用说明](../README.md)
- [技术架构](../docs/technical-architecture.md)
- [后端接口文档](../docs/backend-api.md)

运行数据保存在 `backend/.data/`。API Key 只保存在当前后端进程内存中，进程重启后需要重新提交。
