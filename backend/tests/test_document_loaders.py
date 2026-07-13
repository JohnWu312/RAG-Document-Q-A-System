"""PDF 和 Word 文本提取测试."""

from io import BytesIO

import pytest
from docx import Document as WordDocument
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.core.errors import InvalidDocumentFormat
from app.rag.loaders import load_document


def _pdf_with_text(text: str) -> bytes:
    """构造包含可选择文本的最小 PDF, 不依赖额外的测试工具."""
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})}
    )
    content_stream = DecodedStreamObject()
    content_stream.set_data(f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode())
    page[NameObject("/Contents")] = writer._add_object(content_stream)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def _docx_with_content() -> bytes:
    """构造同时包含段落和表格的 .docx 文档."""
    document = WordDocument()
    document.add_paragraph("Word paragraph for retrieval")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Key"
    table.cell(0, 1).text = "Word table value"
    output = BytesIO()
    document.save(output)
    return output.getvalue()


def test_load_pdf_extracts_text_and_page_metadata():
    documents = load_document("guide.pdf", _pdf_with_text("PDF retrieval content"))

    assert [document.page_content for document in documents] == ["PDF retrieval content"]
    assert documents[0].metadata["page"] == 1
    assert documents[0].metadata["format"] == "pdf"


def test_load_docx_extracts_paragraphs_and_table_cells():
    documents = load_document("guide.docx", _docx_with_content())

    assert len(documents) == 1
    assert "Word paragraph for retrieval" in documents[0].page_content
    assert "Key\tWord table value" in documents[0].page_content
    assert documents[0].metadata["format"] == "docx"


def test_load_pdf_without_extractable_text_is_rejected():
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    output = BytesIO()
    writer.write(output)

    with pytest.raises(InvalidDocumentFormat, match="extractable text"):
        load_document("scanned.pdf", output.getvalue())
