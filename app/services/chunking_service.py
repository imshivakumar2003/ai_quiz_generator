import uuid
from typing import List, Dict, Any


class ChunkingService:
    """Splits extracted document text into semantic chunks with rich metadata."""

    def __init__(self, chunk_size: int = 800, chunk_overlap: int = 150):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self._splitter = None
        self._splitter_tried = False

    def _get_splitter(self):
        if not self._splitter_tried:
            self._splitter_tried = True
            try:
                from langchain_text_splitters import RecursiveCharacterTextSplitter
                self._splitter = RecursiveCharacterTextSplitter(
                    chunk_size=self.chunk_size,
                    chunk_overlap=self.chunk_overlap,
                    length_function=len,
                    separators=["\n\n", "\n", ". ", "? ", "! ", " ", ""]
                )
            except Exception:
                self._splitter = None
        return self._splitter

    def chunk_document_pages(
        self,
        pages: List[Dict[str, Any]],
        document_id: str,
        filename: str,
    ) -> List[Dict[str, Any]]:
        """
        Takes extracted page dictionaries and splits them into smaller,
        overlapping chunks suitable for embedding and LLM context windows.

        Returns:
            List of chunk dicts:
            [{
                "id": "...",
                "document_id": "...",
                "filename": "...",
                "chunk_index": 0,
                "text": "...",
                "page": 1,
                "section": "...",
                "char_count": 500,
                "word_count": 80
            }]
        """
        all_chunks = []
        global_chunk_idx = 0

        for page_data in pages:
            page_text = page_data.get("text", "").strip()
            if not page_text:
                continue

            page_num = page_data.get("page", 1)
            section = page_data.get("section", f"Page {page_num}")

            split_texts = self._fallback_split_text(page_text)

            for text_chunk in split_texts:
                cleaned_chunk = text_chunk.strip()
                if len(cleaned_chunk) < 20:  # Skip trivial fragments
                    continue

                chunk_id = f"{document_id}_chunk_{global_chunk_idx}"
                all_chunks.append({
                    "id": chunk_id,
                    "document_id": document_id,
                    "filename": filename,
                    "chunk_index": global_chunk_idx,
                    "text": cleaned_chunk,
                    "page": page_num,
                    "section": section,
                    "char_count": len(cleaned_chunk),
                    "word_count": len(cleaned_chunk.split()),
                })
                global_chunk_idx += 1

        return all_chunks

    def _fallback_split_text(self, text: str) -> List[str]:
        """High-performance pure-Python recursive text splitter."""
        if not text:
            return []
        if len(text) <= self.chunk_size:
            return [text]

        chunks = []
        start = 0
        text_len = len(text)

        while start < text_len:
            end = min(start + self.chunk_size, text_len)
            if end < text_len:
                # Look for a natural break point (paragraph, sentence, or space)
                break_point = -1
                for sep in ["\n\n", "\n", ". ", "? ", "! ", " "]:
                    pos = text.rfind(sep, start, end)
                    if pos != -1 and pos > start + (self.chunk_size // 2):
                        break_point = pos + len(sep)
                        break
                if break_point != -1:
                    end = break_point

            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)

            if end >= text_len:
                break

            # Advance start with overlap, ensuring forward progress of at least (chunk_size // 4)
            new_start = end - self.chunk_overlap
            if new_start <= start:
                new_start = end
            start = new_start

        return chunks
