"""文本切分适配层, 统一隐藏 LangChain splitter 的使用细节."""

from langchain_core.documents import Document

try:
    from langchain_text_splitters import RecursiveCharacterTextSplitter
except ImportError:  # pragma: no cover - dependency compatibility fallback
    RecursiveCharacterTextSplitter = None


def split_documents(documents: list[Document]) -> list[Document]:
    """优先使用 LangChain splitter, 不可用时退回原文档列表."""
    if RecursiveCharacterTextSplitter is None:
        return documents

    splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
    return splitter.split_documents(documents)
