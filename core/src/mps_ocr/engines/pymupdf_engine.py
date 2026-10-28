from __future__ import annotations

from pathlib import Path

from ..base import BaseEngine
from ..exceptions import ExtractionError
from ..interfaces import ImageExtractor, MetadataReader, TableExtractor, TextExtractor
from ..models import ExtractedImage, ExtractionResult, PageResult, Table, TextBlock
from ..utils import normalize_pages


def open_pdf(path, password=None):
    import pymupdf

    doc = pymupdf.open(str(path))
    if doc.needs_pass and not (password and doc.authenticate(password)):
        doc.close()
        raise ExtractionError("PDF is encrypted: missing or wrong password")
    return doc


def _tables(page, number: int, settings: dict) -> list:
    out = []
    if not hasattr(page, "find_tables"):
        return out
    try:
        for t in page.find_tables(**settings).tables:
            rows = [[c or "" for c in r] for r in t.extract()]
            out.append(Table(rows=rows, bbox=tuple(t.bbox), page=number))
    except Exception:
        pass
    return out


class PyMuPDFEngine(BaseEngine, TextExtractor, TableExtractor, ImageExtractor, MetadataReader):
    """PyMuPDF: fast text layer, table finder, embedded images, metadata. No OCR.

    Options: password, tables=True, table_settings={...} (passed to Page.find_tables,
    e.g. {"strategy": "text"}), min_image_size=0
    """

    name = "pymupdf"
    extra = "pymupdf"
    requires = ("pymupdf",)

    @property
    def native(self):
        import pymupdf

        return pymupdf

    # -- generic ---------------------------------------------------------
    def extract(self, path, pages=None, **opts) -> ExtractionResult:
        o = self._opts(opts)
        results = []
        with open_pdf(path, o.get("password")) as doc:
            for i in normalize_pages(pages, doc.page_count):
                page = doc[i]
                blocks = [
                    TextBlock(text=b[4].strip(), bbox=tuple(b[:4]))
                    for b in page.get_text("blocks", sort=True)
                    if b[6] == 0 and b[4].strip()
                ]
                tables = _tables(page, i + 1, o.get("table_settings", {})) if o.get("tables", True) else []
                results.append(PageResult(number=i + 1, text=page.get_text("text", sort=True),
                                          blocks=blocks, tables=tables, engine=self.name))
            meta = {"page_count": doc.page_count}
            meta.update({k: v for k, v in (doc.metadata or {}).items() if v})
        return ExtractionResult(source=str(path), engine=self.name, pages=results, metadata=meta)

    # -- TextExtractor -----------------------------------------------------
    def extract_text(self, path, pages=None, **opts) -> ExtractionResult:
        return self.extract(path, pages, **{**opts, "tables": False})

    # -- TableExtractor ----------------------------------------------------
    def extract_tables(self, path, pages=None, **opts) -> list:
        o = self._opts(opts)
        out = []
        with open_pdf(path, o.get("password")) as doc:
            for i in normalize_pages(pages, doc.page_count):
                out += _tables(doc[i], i + 1, o.get("table_settings", {}))
        return out

    # -- ImageExtractor ----------------------------------------------------
    def extract_images(self, path, pages=None, **opts) -> list:
        o = self._opts(opts)
        min_size = o.get("min_image_size", 0)
        out = []
        with open_pdf(path, o.get("password")) as doc:
            for i in normalize_pages(pages, doc.page_count):
                seen = set()
                for img in doc[i].get_images(full=True):
                    xref = img[0]
                    if xref in seen:
                        continue
                    seen.add(xref)
                    info = doc.extract_image(xref)
                    if not info or min(info["width"], info["height"]) < min_size:
                        continue
                    out.append(ExtractedImage(page=i + 1, data=info["image"], ext=info["ext"],
                                              width=info["width"], height=info["height"]))
        return out

    # -- MetadataReader ----------------------------------------------------
    def read_metadata(self, path, **opts) -> dict:
        o = self._opts(opts)
        with open_pdf(path, o.get("password")) as doc:
            return {"page_count": doc.page_count, "metadata": dict(doc.metadata or {}),
                    "toc": doc.get_toc(), "is_form_pdf": bool(doc.is_form_pdf)}
