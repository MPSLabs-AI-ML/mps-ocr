from __future__ import annotations

from contextlib import contextmanager

from .exceptions import ExtractionError


def normalize_pages(pages, total: int) -> list:
    """1-based page numbers (or None = all) -> sorted 0-based indices."""
    if pages is None:
        return list(range(total))
    if isinstance(pages, int):
        pages = [pages]
    out = set()
    for p in pages:
        if not 1 <= p <= total:
            raise ValueError(f"Page {p} out of range (document has {total} pages)")
        out.add(p - 1)
    return sorted(out)


@contextmanager
def pdfium_doc(path, password=None):
    """Open a PDF with pypdfium2 (used for rendering/reading by OCR engines)."""
    import pypdfium2 as pdfium

    try:
        doc = pdfium.PdfDocument(str(path), password=password)
    except Exception as e:
        raise ExtractionError(f"Cannot open PDF (encrypted, wrong password or corrupt): {e}") from e
    try:
        yield doc
    finally:
        doc.close()


def render_image(doc, index: int, dpi: int = 200):
    """Render page `index` to an RGB PIL image."""
    return doc[index].render(scale=dpi / 72.0).to_pil().convert("RGB")


def scale_box(box, dpi: int):
    """Pixel box (x0,y0,x1,y1) at `dpi` -> PDF points."""
    k = 72.0 / dpi
    return tuple(float(v) * k for v in box)


def poly_to_box(poly):
    xs = [float(p[0]) for p in poly]
    ys = [float(p[1]) for p in poly]
    return (min(xs), min(ys), max(xs), max(ys))
