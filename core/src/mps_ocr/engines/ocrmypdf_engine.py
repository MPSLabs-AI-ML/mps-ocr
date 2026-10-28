from __future__ import annotations

import os
import tempfile
from pathlib import Path

from ..base import BaseEngine
from ..interfaces import OCRExtractor, SearchablePDFMaker
from ..models import ExtractionResult, PageResult, TextBlock
from ..utils import normalize_pages, pdfium_doc


class OCRmyPDFEngine(BaseEngine, OCRExtractor, SearchablePDFMaker):
    """OCRmyPDF: produces a searchable PDF (and can read the text back).

    Needs Tesseract + Ghostscript on the system.
    Options: language=['eng'], force_ocr=False, deskew=False, rotate_pages=False, jobs=None,
             ocrmypdf_kwargs={...}  -> ocrmypdf.ocr(...)  (optimize, output_type, clean,
                                       remove_background, pdf_renderer, ...)
    """

    name = "ocrmypdf"
    extra = "ocrmypdf"
    requires = ("ocrmypdf", "pypdfium2")
    is_ocr = True

    @property
    def native(self):
        import ocrmypdf

        return ocrmypdf

    def _kwargs(self, o: dict, pages) -> dict:
        kw = dict(language=o.get("language", "eng"), deskew=o.get("deskew", False),
                  rotate_pages=o.get("rotate_pages", False), progress_bar=False)
        if o.get("force_ocr"):
            kw["force_ocr"] = True
        else:
            kw["skip_text"] = True  # leave pages that already have text alone
        if o.get("jobs"):
            kw["jobs"] = o["jobs"]
        if pages is not None:
            kw["pages"] = ",".join(str(p) for p in ([pages] if isinstance(pages, int) else pages))
        kw.update(o.get("ocrmypdf_kwargs", {}))
        return kw

    # -- SearchablePDFMaker ------------------------------------------------
    def make_searchable_pdf(self, src, dst, languages=None, pages=None, **opts) -> Path:
        import ocrmypdf

        o = self._opts(opts)
        if languages:
            o["language"] = list(languages)
        ocrmypdf.ocr(str(src), str(dst), **self._kwargs(o, pages))
        return Path(dst)

    # -- generic / OCRExtractor -------------------------------------------
    def extract(self, path, pages=None, **opts) -> ExtractionResult:
        o = self._opts(opts)
        results = []
        with tempfile.TemporaryDirectory() as tmp:
            out = o.get("output_path") or os.path.join(tmp, "ocr.pdf")
            self.make_searchable_pdf(path, out, pages=pages, **opts)
            with pdfium_doc(out, o.get("password")) as doc:
                for i in normalize_pages(pages, len(doc)):
                    text = doc[i].get_textpage().get_text_range()
                    results.append(PageResult(number=i + 1, text=text,
                                              blocks=[TextBlock(text)] if text.strip() else [],
                                              engine=self.name, ocr=True))
        return ExtractionResult(source=str(path), engine=self.name, pages=results)

    def ocr(self, path, pages=None, languages=None, **opts):
        if languages:
            opts["language"] = list(languages)
        return self.extract(path, pages, **opts)
