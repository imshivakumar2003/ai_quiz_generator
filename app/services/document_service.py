import os
import re
import hashlib
import uuid
from pathlib import Path
from typing import Tuple, List, Dict, Any
from werkzeug.utils import secure_filename
from werkzeug.datastructures import FileStorage


class DocumentProcessingError(Exception):
    """Custom exception raised when document extraction or validation fails."""
    pass


class DocumentService:
    """Handles secure file saving, text extraction, cleaning, and validation."""

    def __init__(self, upload_folder: Path, allowed_extensions: set, max_size_bytes: int):
        self.upload_folder = Path(upload_folder)
        self.allowed_extensions = {ext.lower().lstrip(".") for ext in allowed_extensions}
        self.max_size_bytes = max_size_bytes
        self.upload_folder.mkdir(parents=True, exist_ok=True)

    def validate_file(self, file: FileStorage) -> Tuple[bool, str]:
        """Validates file presence, filename, extension, and non-empty stream."""
        if not file or not file.filename:
            return False, "No file was selected for upload."

        filename = file.filename.strip()
        if "." not in filename:
            return False, "File must have a valid extension (e.g., .pdf, .docx, .txt)."

        ext = filename.rsplit(".", 1)[1].lower()
        if ext not in self.allowed_extensions:
            allowed_str = ", ".join(f".{e}" for e in sorted(self.allowed_extensions))
            return False, f"Unsupported file type '.{ext}'. Supported formats: {allowed_str}"

        return True, ""

    def save_file(self, file: FileStorage) -> Tuple[str, str, int, str]:
        """
        Saves uploaded file securely with a unique filename to prevent path traversal
        and overwrites, and calculates SHA256 hash.
        
        Returns:
            (stored_filename, original_filename, file_size_bytes, file_hash)
        """
        original_filename = secure_filename(file.filename) or f"document_{uuid.uuid4().hex[:8]}"
        ext = original_filename.rsplit(".", 1)[1].lower() if "." in original_filename else "txt"
        unique_prefix = uuid.uuid4().hex
        stored_filename = f"{unique_prefix}_{original_filename}"
        target_path = self.upload_folder / stored_filename

        # Read file contents and compute hash while saving
        hasher = hashlib.sha256()
        file_size = 0
        with open(target_path, "wb") as f:
            while chunk := file.stream.read(65536):
                file_size += len(chunk)
                if file_size > self.max_size_bytes:
                    target_path.unlink(missing_ok=True)
                    raise DocumentProcessingError(
                        f"File exceeds maximum allowed size of {self.max_size_bytes // (1024 * 1024)} MB."
                    )
                hasher.update(chunk)
                f.write(chunk)

        if file_size == 0:
            target_path.unlink(missing_ok=True)
            raise DocumentProcessingError("Uploaded file is empty (0 bytes).")

        return stored_filename, file.filename, file_size, hasher.hexdigest()

    def extract_text_and_metadata(self, file_path: Path, file_type: str) -> List[Dict[str, Any]]:
        """
        Extracts structured text with page/section metadata from supported formats.
        
        Returns a list of dicts:
            [{"text": "cleaned text", "page": 1, "section": "Heading"}]
        """
        file_type = file_type.lower().lstrip(".")
        if not file_path.exists():
            raise DocumentProcessingError(f"File not found on server: {file_path.name}")

        if file_type == "pdf":
            pages = self._extract_pdf(file_path)
        elif file_type in {"docx", "doc"}:
            pages = self._extract_docx(file_path)
        elif file_type == "txt":
            pages = self._extract_txt(file_path)
        else:
            raise DocumentProcessingError(f"Unsupported file format: {file_type}")

        # Validate that we actually extracted meaningful text
        total_text_length = sum(len(p.get("text", "").strip()) for p in pages)
        if total_text_length < 30:
            raise DocumentProcessingError(
                "Document contains insufficient readable text. "
                "If this is a scanned PDF/image, please ensure text is selectable/searchable."
            )

        return pages

    def _extract_pdf(self, file_path: Path) -> List[Dict[str, Any]]:
        """Extracts text page by page from PDF using pypdf."""
        pages = []
        try:
            from pypdf import PdfReader
            reader = PdfReader(str(file_path))
            for idx, page in enumerate(reader.pages):
                raw_text = page.extract_text() or ""
                cleaned = self.clean_text(raw_text)
                if cleaned:
                    pages.append({
                        "text": cleaned,
                        "page": idx + 1,
                        "section": f"Page {idx + 1}"
                    })
        except Exception as e:
            # Try fallback with pymupdf / fitz if available
            try:
                import fitz
                doc = fitz.open(str(file_path))
                for idx, page in enumerate(doc):
                    raw_text = page.get_text() or ""
                    cleaned = self.clean_text(raw_text)
                    if cleaned:
                        pages.append({
                            "text": cleaned,
                            "page": idx + 1,
                            "section": f"Page {idx + 1}"
                        })
            except Exception:
                raise DocumentProcessingError(f"Failed to extract text from PDF: {str(e)}")

        return pages

    def _extract_docx(self, file_path: Path) -> List[Dict[str, Any]]:
        """Extracts text preserving paragraphs and headings from DOCX using python-docx."""
        try:
            import docx
            doc = docx.Document(str(file_path))
            pages = []
            current_section = "Document Content"
            current_paragraphs = []
            page_estimate = 1
            words_in_current_page = 0

            for para in doc.paragraphs:
                text = para.text.strip()
                if not text:
                    continue

                if para.style and para.style.name and "heading" in para.style.name.lower():
                    current_section = text

                current_paragraphs.append(text)
                words_in_current_page += len(text.split())

                # Estimate page break around ~400 words
                if words_in_current_page >= 400:
                    cleaned = self.clean_text("\n\n".join(current_paragraphs))
                    if cleaned:
                        pages.append({
                            "text": cleaned,
                            "page": page_estimate,
                            "section": current_section
                        })
                    current_paragraphs = []
                    words_in_current_page = 0
                    page_estimate += 1

            if current_paragraphs:
                cleaned = self.clean_text("\n\n".join(current_paragraphs))
                if cleaned:
                    pages.append({
                        "text": cleaned,
                        "page": page_estimate,
                        "section": current_section
                    })

            # Also check tables in docx
            table_texts = []
            for table in doc.tables:
                for row in table.rows:
                    row_data = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if row_data:
                        table_texts.append(" | ".join(row_data))
            if table_texts:
                cleaned_table_text = self.clean_text("\n".join(table_texts))
                if cleaned_table_text:
                    pages.append({
                        "text": cleaned_table_text,
                        "page": page_estimate + 1,
                        "section": "Tables"
                    })

            return pages
        except Exception as e:
            raise DocumentProcessingError(f"Failed to extract text from DOCX: {str(e)}")

    def _extract_txt(self, file_path: Path) -> List[Dict[str, Any]]:
        """Extracts text from plain text files with robust multi-encoding fallbacks."""
        encodings = ["utf-8", "utf-8-sig", "latin-1", "cp1252", "iso-8859-1"]
        raw_text = None
        for enc in encodings:
            try:
                with open(file_path, "r", encoding=enc) as f:
                    raw_text = f.read()
                    break
            except (UnicodeDecodeError, LookupError):
                continue

        if raw_text is None:
            raise DocumentProcessingError("Could not decode plain text file with supported encodings.")

        cleaned = self.clean_text(raw_text)
        if not cleaned:
            return []

        # Split text into logical chunks/pages if very long
        paragraphs = cleaned.split("\n\n")
        pages = []
        page_num = 1
        current_chunk = []
        current_word_count = 0

        for para in paragraphs:
            current_chunk.append(para)
            current_word_count += len(para.split())
            if current_word_count >= 500:
                pages.append({
                    "text": "\n\n".join(current_chunk),
                    "page": page_num,
                    "section": f"Section {page_num}"
                })
                current_chunk = []
                current_word_count = 0
                page_num += 1

        if current_chunk:
            pages.append({
                "text": "\n\n".join(current_chunk),
                "page": page_num,
                "section": f"Section {page_num}"
            })

        return pages

    @staticmethod
    def clean_text(text: str) -> str:
        """
        Normalizes whitespace, removes common extraction artifacts,
        and preserves paragraph formatting.
        """
        if not text:
            return ""

        # Normalize line endings
        text = text.replace("\r\n", "\n").replace("\r", "\n")

        # Replace non-breaking spaces and other Unicode spaces with standard space
        text = re.sub(r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]", " ", text)

        # Fix hyphenated words broken across lines (e.g., "infor-\nmation" -> "information")
        text = re.sub(r"(\w+)-\n(\w+)", r"\1\2", text)

        # Collapse excessive inline spaces and tabs
        text = re.sub(r"[ \t]+", " ", text)

        # Collapse more than 2 consecutive newlines into 2
        text = re.sub(r"\n{3,}", "\n\n", text)

        # Strip lines
        lines = [line.strip() for line in text.split("\n")]
        text = "\n".join(lines).strip()

        return text
