"""LangChain 文档加载适配层, 把原始上传内容转成 Document 对象."""

from io import BytesIO

from langchain_core.documents import Document

from app.core.errors import InvalidDocumentFormat


def load_document(filename: str, content: bytes) -> list[Document]:
    """解析上传文件为可分块的文本; PDF 按页保留来源信息."""

    suffix = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    metadata = {"source": filename, "filename": filename, "format": suffix}

    if suffix in {"txt", "md"}:
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise InvalidDocumentFormat("TXT and Markdown documents must be UTF-8 encoded") from exc
        return _documents_from_text(text, metadata)
    if suffix == "pdf":
        return _load_pdf(content, metadata)
    if suffix == "docx":
        return _load_docx(content, metadata)
    raise InvalidDocumentFormat("Unsupported document format")


def _documents_from_text(text: str, metadata: dict[str, str]) -> list[Document]:
    """返回Document类型列表, 同时拒绝没有可检索文本的文件, 避免建立空向量索引."""
    if not text.strip():
        raise InvalidDocumentFormat("Document does not contain extractable text")
    return [Document(page_content=text, metadata=metadata)]


def _load_pdf(content: bytes, metadata: dict[str, str]) -> list[Document]:
    """
    提取 PDF 中可选择的文本; 扫描件需先经 OCR 转成可搜索 PDF\n
    全图片扫描版 PDF 无文字图层，`extract_text` 会返回空字符串，函数会直接抛异常，需要提前 OCR 处理。
    """
    from pypdf import PdfReader

    try:
        # BytesIO(content): 把二进制字节流包装成 内存文件对象
        reader = PdfReader(BytesIO(content))
        documents = [
            Document(
                page_content=text,
                metadata={**metadata, "page": page_number},
            )
            # 分页遍历, 页码从 1 开始计数
            for page_number, page in enumerate(reader.pages, start=1)
            if (text := page.extract_text()).strip()
        ]
    except Exception as exc:
        raise InvalidDocumentFormat("PDF could not be read") from exc
    if not documents:
        raise InvalidDocumentFormat("PDF does not contain extractable text")
    return documents


def _load_docx(content: bytes, metadata: dict[str, str]) -> list[Document]:
    """提取 Word .docx 的段落和表格单元格文本."""
    from docx import Document as WordDocument

    try:
        # BytesIO(content): 把二进制字节流包装成 内存文件对象
        document = WordDocument(BytesIO(content))
        # 提取所有有效段落
        paragraphs = [paragraph.text.strip() for paragraph in document.paragraphs if paragraph.text.strip()]
        # 提取全部表格内容
        table_rows = [
            "\t".join(cell.text.strip() for cell in row.cells).strip()
            for table in document.tables
            for row in table.rows
        ]
        # 合并段落 + 表格文本
        text = "\n".join([*paragraphs, *(row for row in table_rows if row)])
    except Exception as exc:
        raise InvalidDocumentFormat("Word document could not be read") from exc
    return _documents_from_text(text, metadata)
