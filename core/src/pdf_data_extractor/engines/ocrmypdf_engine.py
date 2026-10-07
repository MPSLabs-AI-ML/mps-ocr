from __future__ import annotations

import os
import tempfile

from ..base import BaseEngine
from ..models import ExtractionResult, PageResult, TextBlock
from ..utils import normalize_pages, pdfium_doc


class OCRmyPDFEngine(BaseEngine):
    """Adds a text layer with OCRmyPDF, then reads the text back with pypdfium2.

    Needs Tesseract (+ Ghostscript) installed on the system.
    Options: language='eng', force_ocr=False, deskew=False, rotate_pages=False,
             output_path=None (keep the searchable PDF), jobs=None
    """

    name = "ocrmypdf"
    extra = "ocrmypdf"
    requires = ("ocrmypdf", "pypdfium2")
    is_ocr = True

    def extract(self, path, pages=None, **opts) -> ExtractionResult:
        import ocrmypdf

        o = self._opts(opts)
        kwargs = dict(
            language=o.get("language", "eng"),
            deskew=o.get("deskew", False),
            rotate_pages=o.get("rotate_pages", False),
            progress_bar=False,
        )
        if o.get("force_ocr"):
            kwargs["force_ocr"] = True
        else:
            kwargs["skip_text"] = True  # leave pages that already have text alone
        if o.get("jobs"):
            kwargs["jobs"] = o["jobs"]
        if pages is not None:
            kwargs["pages"] = ",".join(str(p) for p in ([pages] if isinstance(pages, int) else pages))

        results = []
        with tempfile.TemporaryDirectory() as tmp:
            out = o.get("output_path") or os.path.join(tmp, "ocr.pdf")
            ocrmypdf.ocr(str(path), out, **kwargs)
            with pdfium_doc(out, o.get("password")) as doc:
                for i in normalize_pages(pages, len(doc)):
                    text = doc[i].get_textpage().get_text_range()
                    results.append(
                        PageResult(number=i + 1, text=text, blocks=[TextBlock(text)] if text.strip() else [],
                                   engine=self.name, ocr=True)
                    )
        return ExtractionResult(source=str(path), engine=self.name, pages=results)
