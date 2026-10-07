from __future__ import annotations

from ..base import BaseEngine
from ..models import ExtractionResult, PageResult, TextBlock
from ..utils import normalize_pages, pdfium_doc, poly_to_box, render_image, scale_box


class PaddleOCREngine(BaseEngine):
    """OCR via PaddleOCR (supports both 2.x `.ocr()` and 3.x `.predict()`).

    Options: lang='en', dpi=200, paddle_kwargs={...} passed to PaddleOCR().
    """

    name = "paddleocr"
    extra = "paddleocr"
    requires = ("paddleocr", "pypdfium2")
    is_ocr = True

    def __init__(self, **options):
        super().__init__(**options)
        self._ocr = None

    def _get_ocr(self, o):
        if self._ocr is None:
            from paddleocr import PaddleOCR

            self._ocr = PaddleOCR(lang=o.get("lang", "en"), **o.get("paddle_kwargs", {}))
        return self._ocr

    @staticmethod
    def _parse(raw, dpi):
        blocks = []
        for r in raw or []:
            if isinstance(r, dict) or hasattr(r, "keys"):  # PaddleOCR 3.x
                texts = r.get("rec_texts", [])
                scores = r.get("rec_scores", [])
                polys = r.get("rec_polys", None)
                if polys is None:
                    polys = r.get("dt_polys", [])
                for t, s, p in zip(texts, scores, polys):
                    blocks.append(TextBlock(t, scale_box(poly_to_box(p), dpi), float(s)))
            else:  # PaddleOCR 2.x: [[box, (text, score)], ...]
                for line in r or []:
                    box, (t, s) = line
                    blocks.append(TextBlock(t, scale_box(poly_to_box(box), dpi), float(s)))
        return blocks

    def extract(self, path, pages=None, **opts) -> ExtractionResult:
        import numpy as np

        o = self._opts(opts)
        dpi = o.get("dpi", 200)
        ocr = self._get_ocr(o)
        results = []
        with pdfium_doc(path, o.get("password")) as doc:
            for i in normalize_pages(pages, len(doc)):
                img = np.asarray(render_image(doc, i, dpi))[:, :, ::-1].copy()  # RGB -> BGR
                raw = ocr.predict(img) if hasattr(ocr, "predict") else ocr.ocr(img, cls=True)
                blocks = self._parse(raw, dpi)
                results.append(
                    PageResult(number=i + 1, text="\n".join(b.text for b in blocks),
                               blocks=blocks, engine=self.name, ocr=True)
                )
        return ExtractionResult(source=str(path), engine=self.name, pages=results)
