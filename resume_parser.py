"""
resume_parser.py
Handles extracting plain text from uploaded resume files (PDF or DOCX).
"""

import io
import pdfplumber
import fitz  # PyMuPDF
import docx
from PIL import Image

try:
    import pytesseract
    _OCR_AVAILABLE = True

    # Point pytesseract at the Tesseract executable on Windows if it's
    # not already on PATH. Adjust this path if you installed it elsewhere.
    import os
    _default_tesseract_path = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    if os.path.exists(_default_tesseract_path):
        pytesseract.pytesseract.tesseract_cmd = _default_tesseract_path
except ImportError:
    _OCR_AVAILABLE = False


def _extract_column_aware(file_bytes: bytes) -> str:
    """
    Extract text using PyMuPDF's text blocks, detecting multi-column
    layouts (e.g. sidebar + main content resume templates) and reading
    each column top-to-bottom separately, instead of jumbling them
    together left-to-right across the whole page width.
    """
    text_parts = []
    with fitz.open(stream=file_bytes, filetype="pdf") as pdf_doc:
        for page in pdf_doc:
            page_width = page.rect.width
            blocks = [b for b in page.get_text("blocks") if b[4].strip()]
            if not blocks:
                continue

            # Look for a big horizontal gap between block x0 positions —
            # that gap is the boundary between a sidebar and main content.
            xs = sorted(b[0] for b in blocks)
            split_x, max_gap = None, 0
            for i in range(1, len(xs)):
                gap = xs[i] - xs[i - 1]
                if gap > max_gap:
                    max_gap, split_x = gap, (xs[i] + xs[i - 1]) / 2

            # Only treat it as multi-column if the gap is a substantial
            # fraction of the page width — otherwise it's just normal
            # single-column text with minor indentation variance.
            if split_x is not None and max_gap > page_width * 0.15:
                left = sorted((b for b in blocks if b[0] < split_x), key=lambda b: b[1])
                right = sorted((b for b in blocks if b[0] >= split_x), key=lambda b: b[1])
                ordered = left + right
            else:
                ordered = sorted(blocks, key=lambda b: (b[1], b[0]))

            text_parts.append("\n".join(b[4].strip() for b in ordered))

    return "\n\n".join(text_parts).strip()


def _extract_via_ocr(file_bytes: bytes) -> str:
    """
    Last-resort fallback: render each page as an image and run OCR
    (Tesseract) on it. Used when a PDF has no real text layer at all —
    e.g. a resume that was flattened/exported as a picture.
    Requires the Tesseract OCR engine to be installed on the system
    (the pytesseract package alone is just a wrapper around it).
    """
    if not _OCR_AVAILABLE:
        raise RuntimeError(
            "OCR fallback needs the 'pytesseract' package, which isn't installed. "
            "Run: pip install pytesseract Pillow --break-system-packages"
        )

    text_parts = []
    with fitz.open(stream=file_bytes, filetype="pdf") as pdf_doc:
        for page in pdf_doc:
            # Render at 2x zoom for sharper OCR accuracy
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
            image = Image.open(io.BytesIO(pix.tobytes("png")))
            try:
                page_text = pytesseract.image_to_string(image)
            except pytesseract.TesseractNotFoundError:
                raise RuntimeError(
                    "The Tesseract OCR engine isn't installed on this machine "
                    "(pytesseract is just a Python wrapper around it). Install it from "
                    "https://github.com/UB-Mannheim/tesseract/wiki (Windows installer), "
                    "then make sure it's on PATH, or set "
                    "pytesseract.pytesseract.tesseract_cmd to its install path."
                )
            if page_text.strip():
                text_parts.append(page_text.strip())

    return "\n\n".join(text_parts).strip()


def extract_text_from_pdf(file_bytes: bytes) -> str:
    """
    Extract text from a PDF file given as raw bytes.
    Tries column-aware PyMuPDF extraction first (handles multi-column
    resume templates correctly), then falls back to pdfplumber for
    PDFs with unusual fonts/encodings, then finally OCR for PDFs that
    have no real text layer at all (scanned or flattened-to-image).
    """
    text = _extract_column_aware(file_bytes)
    if text:
        return text

    # Fallback 1: pdfplumber
    text_parts = []
    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
    text = "\n".join(text_parts).strip()
    if text:
        return text

    # Fallback 2: OCR
    return _extract_via_ocr(file_bytes)


def extract_text_from_docx(file_bytes: bytes) -> str:
    """Extract text from a DOCX file given as raw bytes."""
    document = docx.Document(io.BytesIO(file_bytes))
    paragraphs = [p.text for p in document.paragraphs if p.text.strip()]

    # Also pull text out of any tables in the document
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text.strip():
                    paragraphs.append(cell.text)

    return "\n".join(paragraphs).strip()


def extract_resume_text(uploaded_file) -> str:
    """
    Dispatch based on file extension. `uploaded_file` is a Streamlit
    UploadedFile object (has .name and .getvalue()).
    """
    filename = uploaded_file.name.lower()
    file_bytes = uploaded_file.getvalue()

    if filename.endswith(".pdf"):
        text = extract_text_from_pdf(file_bytes)
    elif filename.endswith(".docx"):
        text = extract_text_from_docx(file_bytes)
    else:
        raise ValueError("Unsupported file type. Please upload a PDF or DOCX resume.")

    if not text:
        raise ValueError(
            "No text could be extracted from this file, even after trying "
            "text extraction and OCR. The image quality may be too low, or "
            "the file may be corrupted. Try re-exporting your resume as PDF "
            "directly from Word/Google Docs/Canva ('Download as PDF'), or "
            "upload the .docx version instead."
        )

    return text
