import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.services.rag_pipeline import chunk_document


def test_chunk_document_basic():
    text = "\n\n".join([f"Paragraph {i} has enough words to test chunking." for i in range(20)])
    chunks = chunk_document(text, source_doc="test.md", chunk_size=200, overlap=50)
    assert len(chunks) >= 1
    for c in chunks:
        assert "source_doc" in c
        assert "chunk_text" in c
        assert c["source_doc"] == "test.md"


def test_chunk_document_small():
    text = "Short document."
    chunks = chunk_document(text, source_doc="small.md", chunk_size=400, overlap=50)
    assert len(chunks) == 1
    assert chunks[0]["chunk_text"] == "Short document."


def test_chunk_document_with_source():
    text = "Some policy content here."
    chunks = chunk_document(text, source_doc="pricing_policy.md", chunk_size=400, overlap=50)
    assert chunks[0]["source_doc"] == "pricing_policy.md"


def test_chunk_document_multiple_paragraphs():
    text = "First paragraph about pricing.\n\nSecond paragraph about refunds.\n\nThird paragraph about SLA."
    chunks = chunk_document(text, source_doc="test.md", chunk_size=50, overlap=20)
    assert len(chunks) >= 1
