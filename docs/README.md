# 项目文档

| 文档 | 适合读者 | 内容 |
| --- | --- | --- |
| [项目 README](../README.md) | 使用者、部署人员 | 安装、启动、首次使用、数据备份和常见问题 |
| [技术架构](technical-architecture.md) | 开发者、维护者 | 系统分层、关键流程、数据存储、安全边界和扩展点 |
| [后端接口文档](backend-api.md) | 前端开发者、API 使用者 | 全部 REST/SSE 接口、字段、示例和错误约定 |
| [Backend README](../backend/README.md) | 后端开发者 | 后端启动和验证命令 |
| [Frontend README](../frontend/README.md) | 前端开发者 | 前端启动、环境变量和验证命令 |

后端运行时还会自动提供 Swagger UI：`http://127.0.0.1:8000/docs`。本目录中的接口文档用于版本控制和维护设计说明，Swagger 用于查看当前进程生成的 OpenAPI 定义。
