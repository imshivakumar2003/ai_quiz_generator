import pytest
from app.services.chunking_service import ChunkingService


def test_chunking_strategy():
    service = ChunkingService(chunk_size=100, chunk_overlap=20)
    pages = [
        {
            "text": "Paragraph one contains introduction about operating systems. " * 3,
            "page": 1,
            "section": "Introduction",
        },
        {
            "text": "Paragraph two explains process scheduling and virtual memory management in modern kernels. " * 3,
            "page": 2,
            "section": "Scheduling",
        },
    ]

    chunks = service.chunk_document_pages(pages, document_id="doc-123", filename="os.pdf")
    assert len(chunks) >= 2
    for chunk in chunks:
        assert chunk["document_id"] == "doc-123"
        assert chunk["filename"] == "os.pdf"
        assert "text" in chunk
        assert len(chunk["text"]) > 0
        assert chunk["page"] in [1, 2]
        assert chunk["chunk_index"] >= 0
