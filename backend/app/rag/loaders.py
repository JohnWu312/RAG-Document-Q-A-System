"""LangChain 文档加载适配层, 把原始上传内容转成 Document 对象."""

from langchain_core.documents import Document


def load_document(filename: str, content: bytes) -> list[Document]:
    """把单个文本文件包装成 LangChain 的标准文档结构."""

    suffix = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    # 仅能处理纯文本类文件: txt, md
    text = content.decode("utf-8")
    metadata = {"source": filename, "filename": filename, "format": suffix}
    return [Document(page_content=text, metadata=metadata)]
