from __future__ import annotations

from ..base import BaseEngine
from ..models import ExtractionResult, PageResult, TextBlock
from ..utils import normalize_pages, pdfium_doc, poly_to_box, render_image, scale_box


class EasyOCREngine(BaseEngine):
    """OCR via EasyOCR. Options: languages=['en'], gpu=False, dpi=200."""

    name = "easyocr"
    extra = "easyocr"
    requires = ("easyocr", "pypdfium2")
    is_ocr = True

    def __init__(self, **options):
        super().__init__(**options)
        self._reader = None

    def _get_reader(self, o):
        if self._reader is None:  # model load is slow: do it once
            import easyocr

            self._reader = easyocr.Reader(o.get("languages", ["en"]), gpu=o.get("gpu", False))
        return self._reader

    def extract(self, path, pages=None, **opts) -> ExtractionResult:
        import numpy as np

        o = self._opts(opts)
        dpi = o.get("dpi", 200)
        reader = self._get_reader(o)
        results = []
        with pdfium_doc(path, o.get("password")) as doc:
            for i in normalize_pages(pages, len(doc)):
                raw = reader.readtext(np.asarray(render_image(doc, i, dpi)), paragraph=o.get("paragraph", False))
                blocks = []
                for item in raw:
                    box, text = item[0], item[1]
                    conf = float(item[2]) if len(item) > 2 else None
                    blocks.append(TextBlock(text, scale_box(poly_to_box(box), dpi), conf))
                results.append(
                    PageResult(number=i + 1, text="\n".join(b.text for b in blocks),
                               blocks=blocks, engine=self.name, ocr=True)
                )
        return ExtractionResult(source=str(path), engine=self.name, pages=results)
