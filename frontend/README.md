# Frontend

RAG Chatbot 的 Next.js 前端，提供模型设置、文档管理、SSE 流式聊天和 QA trace 查看。

## 启动

先启动后端，再在仓库根目录执行：

```powershell
pnpm.cmd --dir frontend install --frozen-lockfile
pnpm.cmd --dir frontend dev
```

浏览器打开 `http://localhost:3000`。

如后端不在默认地址，新建 `frontend/.env.local`：

```dotenv
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
```

## 验证

```powershell
pnpm.cmd --dir frontend test
pnpm.cmd --dir frontend lint
pnpm.cmd --dir frontend build
```

## 相关文档

- [项目使用说明](../README.md)
- [技术架构](../docs/technical-architecture.md)
- [后端接口文档](../docs/backend-api.md)
