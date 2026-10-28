from __future__ import annotations

from ..base import BaseEngine
from ..interfaces import OCRExtractor
from ..models import ExtractionResult, PageResult, TextBlock
from ..utils import normalize_pages, pdfium_doc, poly_to_box, render_image, scale_box


class EasyOCREngine(BaseEngine, OCRExtractor):
    """EasyOCR.

    Options: languages=['en'], gpu=False, dpi=200, paragraph=False,
             reader_kwargs={...}    -> easyocr.Reader(...)   (model_storage_directory, quantize, ...)
             readtext_kwargs={...}  -> Reader.readtext(...)  (decoder, contrast_ths, width_ths, ...)
    """

    name = "easyocr"
    extra = "easyocr"
    requires = ("easyocr", "pypdfium2")
    is_ocr = True

    def __init__(self, **options):
        super().__init__(**options)
        self._readers: dict = {}

    def _reader(self, languages, gpu):
        key = (tuple(languages), bool(gpu))
        if key not in self._readers:  # model load is slow: once per language set
            import easyocr

            self._readers[key] = easyocr.Reader(list(languages), gpu=gpu, **self.options.get("reader_kwargs", {}))
        return self._readers[key]

    @property
    def native(self):
        return self._reader(self.options.get("languages", ["en"]), self.options.get("gpu", False))

    def extract(self, path, pages=None, **opts) -> ExtractionResult:
        import numpy as np

        o = self._opts(opts)
        dpi = o.get("dpi", 200)
        reader = self._reader(o.get("languages", ["en"]), o.get("gpu", False))
        results = []
        with pdfium_doc(path, o.get("password")) as doc:
            for i in normalize_pages(pages, len(doc)):
                raw = reader.readtext(np.asarray(render_image(doc, i, dpi)),
                                      paragraph=o.get("paragraph", False), **o.get("readtext_kwargs", {}))
                blocks = []
                for item in raw:
                    conf = float(item[2]) if len(item) > 2 else None
                    blocks.append(TextBlock(item[1], scale_box(poly_to_box(item[0]), dpi), conf))
                results.append(PageResult(number=i + 1, text="\n".join(b.text for b in blocks),
                                          blocks=blocks, engine=self.name, ocr=True))
        return ExtractionResult(source=str(path), engine=self.name, pages=results)

    def ocr(self, path, pages=None, languages=None, **opts):
        if languages:
            opts["languages"] = list(languages)
        return self.extract(path, pages, **opts)
