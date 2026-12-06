"""PDF text extraction using PyMuPDF."""

import pymupdf


class PDFExtractionError(Exception):
    """Raised when an uploaded PDF cannot be parsed safely."""


def extract_text_from_pdf_bytes(pdf_bytes: bytes, max_chars: int = 30000) -> tuple[str, int]:
    """Extract readable text from PDF bytes using PyMuPDF.

    Returns (extracted_text, page_count).
    """
    if not pdf_bytes:
        raise PDFExtractionError("Uploaded PDF file is empty.")

    try:
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    except Exception as exc:
        raise PDFExtractionError(f"Invalid or corrupted PDF file: {exc}") from exc

    try:
        if doc.is_encrypted:
            raise PDFExtractionError(
                "Uploaded PDF is password-protected/encrypted and cannot be extracted."
            )

        page_count = len(doc)
        if page_count == 0:
            raise PDFExtractionError("Uploaded PDF has zero pages.")

        pages_text: list[str] = []
        total_len = 0
        for page_index in range(page_count):
            page = doc[page_index]
            text = (page.get_text("text") or "").strip()
            if text:
                pages_text.append(text)
                total_len += len(text)
            if total_len >= max_chars:
                break

        combined = "\n\n".join(pages_text).strip()
        if len(combined) > max_chars:
            combined = combined[:max_chars]

        if not combined:
            raise PDFExtractionError(
                "No selectable text found in PDF (it may be a scanned image PDF). "
                "Try uploading it as a screenshot/image instead."
            )

        return combined, page_count
    finally:
        doc.close()
