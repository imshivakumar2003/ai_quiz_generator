import pytest
from pathlib import Path
from werkzeug.datastructures import FileStorage
from io import BytesIO
import docx
from app.services.document_service import DocumentService, DocumentProcessingError


def test_validate_file_extensions(tmp_path):
    svc = DocumentService(upload_folder=tmp_path, allowed_extensions={"pdf", "docx", "txt"}, max_size_bytes=1024*1024)

    # Valid TXT
    valid_fs = FileStorage(stream=BytesIO(b"content"), filename="sample.txt")
    ok, err = svc.validate_file(valid_fs)
    assert ok is True
    assert err == ""

    # Unsupported extension
    invalid_fs = FileStorage(stream=BytesIO(b"content"), filename="sample.exe")
    ok, err = svc.validate_file(invalid_fs)
    assert ok is False
    assert "Unsupported file type" in err

    # Missing filename
    empty_fs = FileStorage(stream=BytesIO(b""), filename="")
    ok, err = svc.validate_file(empty_fs)
    assert ok is False


def test_save_and_hash_file(tmp_path):
    svc = DocumentService(upload_folder=tmp_path, allowed_extensions={"txt"}, max_size_bytes=1024*1024)
    content = b"Hello world assessment content"
    fs = FileStorage(stream=BytesIO(content), filename="my document.txt")

    stored_name, orig_name, size, file_hash = svc.save_file(fs)

    assert orig_name == "my document.txt"
    assert size == len(content)
    assert len(file_hash) == 64
    assert (tmp_path / stored_name).exists()


def test_clean_text():
    raw = "This is  a  test   with\r\nline breaks and infor-\nmation.\n\n\n\nExtra lines."
    cleaned = DocumentService.clean_text(raw)
    assert "information." in cleaned
    assert "  " not in cleaned
    assert "\n\n\n" not in cleaned


def test_extract_txt(tmp_path):
    svc = DocumentService(upload_folder=tmp_path, allowed_extensions={"txt"}, max_size_bytes=1024*1024)
    txt_file = tmp_path / "notes.txt"
    txt_file.write_text("Kubernetes is an open-source container orchestration system for automating application deployment, scaling, and management.", encoding="utf-8")

    pages = svc.extract_text_and_metadata(txt_file, "txt")
    assert len(pages) > 0
    assert "Kubernetes" in pages[0]["text"]


def test_extract_docx(tmp_path):
    svc = DocumentService(upload_folder=tmp_path, allowed_extensions={"docx"}, max_size_bytes=1024*1024)
    docx_file = tmp_path / "test.docx"

    doc = docx.Document()
    doc.add_heading("Cloud Architecture", level=1)
    doc.add_paragraph("Microservices architecture arranges an application as a collection of loosely coupled services.")
    doc.save(str(docx_file))

    pages = svc.extract_text_and_metadata(docx_file, "docx")
    assert len(pages) > 0
    assert "Microservices" in pages[0]["text"]


def test_empty_document_raises_error(tmp_path):
    svc = DocumentService(upload_folder=tmp_path, allowed_extensions={"txt"}, max_size_bytes=1024*1024)
    empty_file = tmp_path / "empty.txt"
    empty_file.write_text("   \n\n", encoding="utf-8")

    with pytest.raises(DocumentProcessingError):
        svc.extract_text_and_metadata(empty_file, "txt")
