from __future__ import annotations

from ..base import BaseEngine
from ..models import ExtractionResult, PageResult, Table, TextBlock
from ..exceptions import ExtractionError
from ..utils import normalize_pages


def open_pdf(path, password=None):
    import pymupdf

    doc = pymupdf.open(str(path))
    if doc.needs_pass and not (password and doc.authenticate(password)):
        doc.close()
        raise ExtractionError('PDF is encrypted: missing or wrong password')
    return doc


class PyMuPDFEngine(BaseEngine):
    """Fast text-layer extraction. Installed by default. No OCR."""

    name = "pymupdf"
    extra = None
    requires = ("pymupdf",)

    def extract(self, path, pages=None, **opts) -> ExtractionResult:
        o = self._opts(opts)
        want_tables = o.get("tables", True)
        results = []
        with open_pdf(path, o.get("password")) as doc:
            for i in normalize_pages(pages, doc.page_count):
                page = doc[i]
                blocks = [
                    TextBlock(text=b[4].strip(), bbox=tuple(b[:4]))
                    for b in page.get_text("blocks", sort=True)
                    if b[6] == 0 and b[4].strip()
                ]
                tables = []
                if want_tables and hasattr(page, "find_tables"):
                    try:
                        for t in page.find_tables().tables:
                            rows = [[c or "" for c in r] for r in t.extract()]
                            tables.append(Table(rows=rows, bbox=tuple(t.bbox)))
                    except Exception:
                        pass
                results.append(
                    PageResult(number=i + 1, text=page.get_text("text", sort=True),
                               blocks=blocks, tables=tables, engine=self.name)
                )
            meta = {"page_count": doc.page_count}
            meta.update({k: v for k, v in (doc.metadata or {}).items() if v})
        return ExtractionResult(source=str(path), engine=self.name, pages=results, metadata=meta)
