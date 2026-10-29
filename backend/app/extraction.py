import re
from io import BytesIO
from pypdf import PdfReader


class ExtractionError(Exception):
    pass


class UnsupportedType(ExtractionError):
    pass


def _clean(t: str) -> str:
    t = re.sub(r"-\n(?=[a-z])", "", t)
    t = re.sub(r"[ \t]+", " ", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def _paginate(text: str, size: int = 3000) -> list[dict]:
    pages, cur, n = [], [], 0
    for line in text.splitlines():
        if cur and n + len(line) > size:
            pages.append("\n".join(cur)); cur, n = [], 0
        cur.append(line); n += len(line) + 1
    if cur:
        pages.append("\n".join(cur))
    return [{"page": i, "text": _clean(t)} for i, t in enumerate(pages, 1) if t.strip()]


def _ocr(data: bytes, index: int) -> str:
    try:
        import pypdfium2, pytesseract
        img = pypdfium2.PdfDocument(data)[index].render(scale=2).to_pil()
        return pytesseract.image_to_string(img)
    except Exception:
        return ""


def _tables(data: bytes) -> dict[int, str]:
    try:
        import pdfplumber
        out = {}
        with pdfplumber.open(BytesIO(data)) as pdf:
            for i, pg in enumerate(pdf.pages, 1):
                rows = [" | ".join((c or "").strip() for c in r) for t in pg.extract_tables() for r in t]
                if rows:
                    out[i] = "Table:\n" + "\n".join(rows)
        return out
    except Exception:
        return {}


def _pdf(data: bytes) -> list[dict]:
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            raise ExtractionError("Encrypted PDFs are not supported.")
        pages = [{"page": i, "text": _clean(p.extract_text() or "")} for i, p in enumerate(reader.pages, 1)]
    except ExtractionError:
        raise
    except Exception:
        raise ExtractionError("This file could not be read as a PDF (it may be corrupted).")
    for p in pages:
        if len(p["text"]) < 20:  # no text layer: try OCR
            t = _clean(_ocr(data, p["page"] - 1))
            if t:
                p["text"], p["ocr"] = t, True
    for n, t in _tables(data).items():
        pages[n - 1]["text"] = (pages[n - 1]["text"] + "\n\n" + t).strip()
    return pages


def _docx(data: bytes) -> list[dict]:
    try:
        from docx import Document
        d = Document(BytesIO(data))
        lines = [p.text for p in d.paragraphs]
        lines += [" | ".join(c.text.strip() for c in r.cells) for t in d.tables for r in t.rows]
        return _paginate("\n".join(lines))
    except Exception:
        raise ExtractionError("This file could not be read as a Word document.")


def extract(data: bytes, filename: str) -> list[dict]:
    name = filename.lower()
    if data.startswith(b"%PDF"):
        pages = _pdf(data)
    elif data.startswith(b"PK") and name.endswith(".docx"):
        pages = _docx(data)
    elif name.endswith(".txt"):
        pages = _paginate(data.decode("utf-8", errors="replace"))
    else:
        raise UnsupportedType("Supported files: PDF, DOCX, TXT.")
    if sum(len(p["text"]) for p in pages) < 50:
        raise ExtractionError("No readable text found. For scanned PDFs, install OCR (see README).")
    return pages
