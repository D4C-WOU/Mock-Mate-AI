from __future__ import annotations

import io
import re
from pathlib import Path

from fastapi import status
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.core.exceptions import AppException

PDF_MAGIC_HEADER = b"%PDF-"
ALLOWED_PDF_CONTENT_TYPES = frozenset(
    {
        "application/pdf",
        "application/x-pdf",
        "application/octet-stream",
    }
)
_UNSAFE_FILENAME_CHARS = re.compile(r"[^\w.\- ]+")


class FileValidationError(AppException):
    """Raised when an uploaded file fails size, extension, or magic-byte checks."""

    def __init__(
        self,
        detail: str,
        *,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        code: str = "invalid_file",
    ) -> None:
        super().__init__(detail, status_code=status_code, code=code)


def sanitize_filename(filename: str | None) -> str:
    """Strip directory components and unsafe characters from an uploaded filename."""
    raw = (filename or "resume.pdf").replace("\\", "/").split("/")[-1]
    raw = raw.replace("\x00", "").strip()
    cleaned = _UNSAFE_FILENAME_CHARS.sub("_", raw).strip(" .")
    if not cleaned:
        return "resume.pdf"
    if len(cleaned) > 255:
        stem = Path(cleaned).stem[:240]
        suffix = Path(cleaned).suffix[:15]
        cleaned = f"{stem}{suffix}"
    return cleaned


def validate_pdf_upload(
    *,
    filename: str | None,
    content_type: str | None,
    data: bytes,
    max_size_bytes: int,
) -> str:
    """Validate uploaded PDF metadata, size, and magic header.

    Returns the sanitized original filename.
    """
    if not data:
        raise FileValidationError(
            "Uploaded file is empty.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="empty_file",
        )

    if len(data) > max_size_bytes:
        limit_mb = max_size_bytes / (1024 * 1024)
        raise FileValidationError(
            f"Uploaded file exceeds the {limit_mb:.1f} MB limit.",
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            code="file_too_large",
        )

    safe_name = sanitize_filename(filename)
    normalized_type = (content_type or "").split(";")[0].strip().lower()
    has_pdf_extension = safe_name.lower().endswith(".pdf")
    if not has_pdf_extension or (
        normalized_type and normalized_type not in ALLOWED_PDF_CONTENT_TYPES
    ):
        raise FileValidationError(
            "Only PDF resume files are supported.",
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            code="unsupported_media_type",
        )

    if not data.startswith(PDF_MAGIC_HEADER):
        raise FileValidationError(
            "File content is not a valid PDF document.",
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            code="invalid_pdf_header",
        )

    return safe_name


def extract_text_from_pdf(data: bytes) -> tuple[str | None, str]:
    """Extract text from PDF bytes using pypdf.

    Returns ``(extracted_text, parse_status)`` where ``parse_status`` is one of
    ``"completed"``, ``"empty"``, or ``"failed"``.
    """
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            return None, "failed"

        pages: list[str] = []
        for page in reader.pages:
            text = (page.extract_text() or "").strip()
            if text:
                pages.append(text)
    except (PdfReadError, ValueError, TypeError, OSError):
        return None, "failed"

    combined = "\n\n".join(pages).strip()
    if not combined:
        return None, "empty"
    return combined, "completed"


class LocalFileStorage:
    """Stores uploaded binaries on local disk outside PostgreSQL."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def _resolve(self, storage_key: str) -> Path:
        candidate = (self.root / storage_key).resolve()
        if candidate == self.root or self.root not in candidate.parents:
            raise ValueError(f"Invalid storage key path traversal attempt: {storage_key!r}")
        return candidate

    def save_bytes(self, storage_key: str, data: bytes) -> Path:
        target = self._resolve(storage_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return target

    def read_bytes(self, storage_key: str) -> bytes:
        target = self._resolve(storage_key)
        return target.read_bytes()

    def delete(self, storage_key: str) -> None:
        target = self._resolve(storage_key)
        if target.exists():
            target.unlink()
