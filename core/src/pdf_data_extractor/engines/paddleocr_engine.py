from __future__ import annotations

from ..base import BaseEngine
from ..interfaces import OCRExtractor
from ..models import ExtractionResult, PageResult, TextBlock
from ..utils import normalize_pages, pdfium_doc, poly_to_box, render_image, scale_box


class PaddleOCREngine(BaseEngine, OCRExtractor):
    """PaddleOCR (supports 3.x `.predict()` and 2.x `.ocr()`).

    One language per PaddleOCR instance, so `languages` uses its first entry.
    Options: lang='en', dpi=200,
             paddle_kwargs={...}   -> PaddleOCR(...)  (use_doc_orientation_classify, ocr_version, device, ...)
             predict_kwargs={...}  -> .predict(...)   (text_det_thresh, text_rec_score_thresh, ...)
    """

    name = "paddleocr"
    extra = "paddleocr"
    requires = ("paddleocr", "pypdfium2")
    is_ocr = True

    def __init__(self, **options):
        super().__init__(**options)
        self._instances: dict = {}

    def _get(self, lang):
        if lang not in self._instances:
            from paddleocr import PaddleOCR

            self._instances[lang] = PaddleOCR(lang=lang, **self.options.get("paddle_kwargs", {}))
        return self._instances[lang]

    @property
    def native(self):
        return self._get(self.options.get("lang", "en"))

    @staticmethod
    def _parse(raw, dpi):
        blocks = []
        for r in raw or []:
            if isinstance(r, dict) or hasattr(r, "keys"):  # PaddleOCR 3.x
                polys = r.get("rec_polys", None)
                if polys is None:
                    polys = r.get("dt_polys", [])
                for t, s, p in zip(r.get("rec_texts", []), r.get("rec_scores", []), polys):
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
        engine = self._get(o.get("lang", "en"))
        results = []
        with pdfium_doc(path, o.get("password")) as doc:
            for i in normalize_pages(pages, len(doc)):
                img = np.asarray(render_image(doc, i, dpi))[:, :, ::-1].copy()  # RGB -> BGR
                raw = (engine.predict(img, **o.get("predict_kwargs", {}))
                       if hasattr(engine, "predict") else engine.ocr(img, cls=True))
                blocks = self._parse(raw, dpi)
                results.append(PageResult(number=i + 1, text="\n".join(b.text for b in blocks),
                                          blocks=blocks, engine=self.name, ocr=True))
        return ExtractionResult(source=str(path), engine=self.name, pages=results)

    def ocr(self, path, pages=None, languages=None, **opts):
        if languages:
            opts["lang"] = languages[0]
        return self.extract(path, pages, **opts)
