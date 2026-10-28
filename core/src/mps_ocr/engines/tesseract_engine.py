from __future__ import annotations

from ..base import BaseEngine
from ..exceptions import ExtractionError
from ..interfaces import OCRExtractor
from ..models import ExtractionResult, PageResult, TextBlock
from ..utils import normalize_pages, pdfium_doc, render_image, scale_box


class TesseractEngine(BaseEngine, OCRExtractor):
    """OCR via pytesseract. Needs the Tesseract binary on the system.

    Options: lang='eng' ('eng+hin' for several), dpi=300, psm=<int>, oem=<int>,
    config='...' (raw tesseract flags), tesseract_cmd='/path/to/tesseract'
    """

    name = "tesseract"
    extra = "tesseract"
    requires = ("pytesseract", "PIL", "pypdfium2")
    is_ocr = True

    def extract(self, path, pages=None, **opts) -> ExtractionResult:
        import pytesseract

        o = self._opts(opts)
        dpi, lang, config = o.get("dpi", 300), o.get("lang", "eng"), o.get("config", "")
        if o.get("oem") is not None:
            config = f"--oem {o['oem']} {config}"
        if o.get("psm") is not None:
            config = f"--psm {o['psm']} {config}"
        if o.get("tesseract_cmd"):
            pytesseract.pytesseract.tesseract_cmd = o["tesseract_cmd"]
        try:
            pytesseract.get_tesseract_version()
        except Exception as e:
            raise ExtractionError(
                "Tesseract binary not found. Install it (apt install tesseract-ocr / "
                "brew install tesseract) or pass tesseract_cmd=..."
            ) from e

        results = []
        with pdfium_doc(path, o.get("password")) as doc:
            for i in normalize_pages(pages, len(doc)):
                img = render_image(doc, i, dpi)
                d = pytesseract.image_to_data(
                    img, lang=lang, config=config, output_type=pytesseract.Output.DICT
                )
                lines: dict = {}
                for j, word in enumerate(d["text"]):
                    conf = float(d["conf"][j])
                    if not word.strip() or conf < 0:
                        continue
                    key = (d["block_num"][j], d["par_num"][j], d["line_num"][j])
                    x0, y0 = d["left"][j], d["top"][j]
                    x1, y1 = x0 + d["width"][j], y0 + d["height"][j]
                    ln = lines.setdefault(key, {"w": [], "c": [], "b": [x0, y0, x1, y1]})
                    ln["w"].append(word)
                    ln["c"].append(conf / 100)
                    b = ln["b"]
                    ln["b"] = [min(b[0], x0), min(b[1], y0), max(b[2], x1), max(b[3], y1)]
                blocks = [
                    TextBlock(" ".join(l["w"]), scale_box(l["b"], dpi), sum(l["c"]) / len(l["c"]))
                    for l in lines.values()
                ]
                results.append(
                    PageResult(number=i + 1, text="\n".join(b.text for b in blocks),
                               blocks=blocks, engine=self.name, ocr=True)
                )
        return ExtractionResult(source=str(path), engine=self.name, pages=results)

    @property
    def native(self):
        import pytesseract

        return pytesseract

    def ocr(self, path, pages=None, languages=None, **opts):
        if languages:
            opts["lang"] = "+".join(languages)
        return self.extract(path, pages, **opts)
