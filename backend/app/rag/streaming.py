"""流式响应工具, 负责把数据包装成 SSE 文本事件."""

import json
from typing import Any


def to_sse_event(event: str, data: dict[str, Any]) -> str:
    """把事件名和数据编码成浏览器可消费的 SSE 格式."""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
