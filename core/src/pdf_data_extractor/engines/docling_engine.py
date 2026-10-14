from __future__ import annotations

import os
from collections import defaultdict

from ..base import BaseEngine
from ..interfaces import LayoutAnalyzer, MarkdownConverter, TableExtractor, TextExtractor
from ..models import ExtractionResult, LayoutElement, PageResult, Table, TextBlock


def _box(prov):
    try:
        bb = prov[0].bbox
        return (bb.l, bb.t, bb.r, bb.b)  # raw Docling coordinates (see bb.coord_origin)
    except Exception:
        return None


class DoclingEngine(BaseEngine, TextExtractor, TableExtractor, MarkdownConverter, LayoutAnalyzer):
    """Docling: layout-aware conversion (reading order, headings, tables, markdown).

    Options: converter_kwargs={...} -> DocumentConverter(...)
             (e.g. format_options with custom PdfPipelineOptions: OCR engine, table mode, ...)
    A conversion is cached per file, so calling tables + markdown + layout converts once.
    """

    name = "docling"
    extra = "docling"
    requires = ("docling",)
    is_ocr = True  # Docling runs OCR internally when needed

    def __init__(self, **options):
        super().__init__(**options)
        self._converter = None
        self._cached = None  # ((abspath, mtime), DoclingDocument)

    @property
    def native(self):
        return self._get_converter()

    def _get_converter(self):
        if self._converter is None:
            from docling.document_converter import DocumentConverter

            self._converter = DocumentConverter(**self.options.get("converter_kwargs", {}))
        return self._converter

    def _document(self, path):
        key = (os.path.abspath(str(path)), os.path.getmtime(path))
        if not self._cached or self._cached[0] != key:
            self._cached = (key, self._get_converter().convert(str(path)).document)
        return self._cached[1]

    @staticmethod
    def _wanted(pages):
        return None if pages is None else set([pages] if isinstance(pages, int) else pages)

    # -- generic / TextExtractor -----------------------------------------
    def extract(self, path, pages=None, **opts) -> ExtractionResult:
        doc = self._document(path)
        wanted = self._wanted(pages)
        texts = defaultdict(list)
        for item in doc.texts:
            if item.prov and item.text.strip():
                texts[item.prov[0].page_no].append(TextBlock(item.text, _box(item.prov)))
        tables = defaultdict(list)
        for t in self._tables(doc):
            tables[t.page].append(t)
        results = []
        for n in sorted(doc.pages.keys()):
            if wanted is not None and n not in wanted:
                continue
            try:
                md = doc.export_to_markdown(page_no=n)
            except TypeError:
                md = None
            blocks = texts.get(n, [])
            results.append(PageResult(number=n, text="\n".join(b.text for b in blocks), blocks=blocks,
                                      tables=tables.get(n, []), markdown=md, engine=self.name))
        return ExtractionResult(str(path), self.name, results, {"page_count": len(doc.pages)})

    def extract_text(self, path, pages=None, **opts) -> ExtractionResult:
        return self.extract(path, pages, **opts)

    # -- TableExtractor ----------------------------------------------------
    def _tables(self, doc) -> list:
        out = []
        for t in doc.tables:
            if not t.prov:
                continue
            rows, html = [], None
            try:
                try:
                    df = t.export_to_dataframe(doc=doc)
                except TypeError:
                    df = t.export_to_dataframe()
                rows = [list(map(str, df.columns))] + df.astype(str).values.tolist()
            except Exception:
                pass
            try:
                html = t.export_to_html(doc=doc)
            except Exception:
                pass
            out.append(Table(rows=rows, bbox=_box(t.prov), html=html, page=t.prov[0].page_no))
        return out

    def extract_tables(self, path, pages=None, **opts) -> list:
        wanted = self._wanted(pages)
        return [t for t in self._tables(self._document(path)) if wanted is None or t.page in wanted]

    # -- MarkdownConverter -------------------------------------------------
    def to_markdown(self, path, pages=None, **opts) -> str:
        doc = self._document(path)
        if pages is None:
            return doc.export_to_markdown()
        return "\n\n".join(doc.export_to_markdown(page_no=n) for n in sorted(self._wanted(pages)))

    # -- LayoutAnalyzer ----------------------------------------------------
    def analyze_layout(self, path, pages=None, **opts) -> list:
        wanted = self._wanted(pages)
        out = []
        for item, level in self._document(path).iterate_items():  # reading order
            prov = getattr(item, "prov", None)
            if not prov:
                continue
            page = prov[0].page_no
            if wanted is not None and page not in wanted:
                continue
            label = getattr(item, "label", None)
            out.append(LayoutElement(page=page, kind=str(getattr(label, "value", label)),
                                     text=getattr(item, "text", "") or "", bbox=_box(prov), level=level))
        return out
