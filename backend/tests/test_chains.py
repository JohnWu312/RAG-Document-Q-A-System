"""Prompt 组装测试."""

from app.rag.chains import build_messages


def test_build_messages_tells_model_when_no_documents_are_retrieved():
    """没有检索结果时, prompt 应明确告诉模型不要假装有文档依据."""
    messages = build_messages(
        question="我刚刚问了什么",
        chunks=[],
        history=[],
    )

    assert any("No relevant document context was retrieved" in message["content"] for message in messages)
