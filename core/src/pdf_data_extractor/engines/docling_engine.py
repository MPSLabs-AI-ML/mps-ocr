from __future__ import annotations

from collections import defaultdict

from ..base import BaseEngine
from ..models import ExtractionResult, PageResult, Table, TextBlock


class DoclingEngine(BaseEngine):
    """Layout-aware conversion with Docling (tables, headings, markdown).

    Options: converter_kwargs={...} passed to DocumentConverter().
    """

    name = "docling"
    extra = "docling"
    requires = ("docling",)
    is_ocr = True  # Docling runs OCR internally when needed

    def __init__(self, **options):
        super().__init__(**options)
        self._converter = None

    def extract(self, path, pages=None, **opts) -> ExtractionResult:
        o = self._opts(opts)
        if self._converter is None:
            from docling.document_converter import DocumentConverter

            self._converter = DocumentConverter(**o.get("converter_kwargs", {}))
        doc = self._converter.convert(str(path)).document

        texts, tables = defaultdict(list), defaultdict(list)
        for item in doc.texts:
            if item.prov and item.text.strip():
                bb = item.prov[0].bbox
                box = (bb.l, bb.t, bb.r, bb.b) if bb else None
                texts[item.prov[0].page_no].append(TextBlock(item.text, box))
        for t in doc.tables:
            if not t.prov:
                continue
            rows = []
            try:
                try:
                    df = t.export_to_dataframe(doc=doc)
                except TypeError:
                    df = t.export_to_dataframe()
                rows = [list(map(str, df.columns))] + df.astype(str).values.tolist()
            except Exception:
                pass
            tables[t.prov[0].page_no].append(Table(rows=rows))

        wanted = set(pages) if pages is not None else None
        results = []
        for n in sorted(doc.pages.keys()):
            if wanted is not None and n not in wanted:
                continue
            try:
                md = doc.export_to_markdown(page_no=n)
            except TypeError:
                md = None
            blocks = texts.get(n, [])
            results.append(
                PageResult(number=n, text="\n".join(b.text for b in blocks), blocks=blocks,
                           tables=tables.get(n, []), markdown=md, engine=self.name)
            )
        return ExtractionResult(source=str(path), engine=self.name, pages=results,
                                metadata={"page_count": len(doc.pages)})
