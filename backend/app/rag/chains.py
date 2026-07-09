"""Prompt 组装工具, 负责把检索结果和历史消息拼成模型输入."""

from app.rag.vector_store import RetrievedChunk
from app.repositories.chat_sessions import ChatMessageRecord


def build_messages(
    question: str,
    chunks: list[RetrievedChunk],
    history: list[ChatMessageRecord],
) -> list[dict[str, str]]:
    """构造统一的聊天消息列表, 供不同 provider 直接消费."""
    context = "\n\n".join(chunk.content for chunk in chunks)
    messages = [
        {
            "role": "system",
            "content": (
                "Answer using retrieved document context and recent chat history. "
                "If context is insufficient, say so clearly. "
                "When no relevant document context was retrieved, use recent chat history if it answers the question; "
                "otherwise say that no relevant document context was found."
            ),
        }
    ]
    if context:
        messages.append({"role": "system", "content": f"Retrieved context:\n{context}"})
    else:
        messages.append(
            {
                "role": "system",
                "content": "No relevant document context was retrieved for this question.",
            }
        )
    for message in history:
        messages.append({"role": message.role, "content": message.content})
    messages.append({"role": "user", "content": question})
    return messages
