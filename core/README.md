# pdf-data-extractor

One API for PDF data extraction. Install **only** the engines a project needs.

## Installing: the default vs. choosing engines

Pip extras are additive (a base dependency is always installed), so this repo builds **two packages**:

| You run | You get |
|---|---|
| `pip install pdf-data-extractor` | core + **PyMuPDF** (the default) |
| `pip install "pdf-data-extractor-core[easyocr]"` | core + **only** EasyOCR (no PyMuPDF) |
| `pip install "pdf-data-extractor-core[tesseract,docling]"` | core + only those two |
| `pip install "pdf-data-extractor-core[all]"` | every engine |

| Extra | Good for | System requirement |
|---|---|---|
| `pymupdf`   | digital PDFs, fast, tables | - |
| `tesseract` | scanned pages, light OCR | Tesseract binary |
| `easyocr`   | scanned pages, many languages | PyTorch (pulled in) |
| `paddleocr` | high-accuracy OCR | PaddlePaddle (pulled in) |
| `ocrmypdf`  | searchable PDF + extract | Tesseract, Ghostscript |
| `docling`   | layout, tables, markdown | - |
| `mineru`    | complex layouts, formulas | - |

OCR extras render pages with the small `pypdfium2`, so they work without PyMuPDF.
If you don't name an engine in code, the first installed one is used (PyMuPDF preferred).

Private git install, e.g.:
`pip install "pdf-data-extractor-core[easyocr] @ git+https://github.com/you/pdf-data-extractor.git#subdirectory=core"`

## Usage

```python
from pdf_data_extractor import PDFExtractor

ex = PDFExtractor(
    engine="easyocr",                                   # optional; omit = first installed engine
    engine_options={"easyocr": {"languages": ["en", "hi"], "gpu": False},
                    "tesseract": {"lang": "eng"}},
    ocr_engine="easyocr",                               # used by extract_hybrid
)

res = ex.extract("a.pdf")                               # default engine
res = ex.extract("scan.pdf", engine="easyocr", pages=[1, 2])
print(res.text, res.markdown, res.tables, res.to_json())

# digital pages via pymupdf, only scanned/empty pages go to OCR
res = ex.extract_hybrid("mixed.pdf")

# first engine that yields enough text wins
res = ex.extract_with_fallback("x.pdf", ["pymupdf", "tesseract", "easyocr"])

# compare engines on one file
results = ex.extract_many("x.pdf", ["pymupdf", "docling"])
```

If an engine is not installed you get a clear message:
`Engine 'easyocr' is not installed. Install it with: pip install 'pdf-data-extractor-core[easyocr]'`

CLI: `pdx engines`, `pdx extract file.pdf -e docling -f markdown -o out.md`

## Result model

`ExtractionResult(source, engine, pages, metadata)` → `PageResult(number, text, blocks, tables, markdown, engine, ocr)`
→ `TextBlock(text, bbox, confidence)`, `Table(rows, bbox, html)`. Same shape for every engine, so projects never
depend on a specific library's output.

## Adding an engine

```python
from pdf_data_extractor import BaseEngine, register_engine

class MyEngine(BaseEngine):
    name = "my"; extra = "my"; requires = ("my_lib",)
    def extract(self, path, pages=None, **opts): ...   # import my_lib INSIDE here

register_engine("my", MyEngine)
```
Or ship it in another package via the `pdf_data_extractor.engines` entry-point group.

## Notes
* Heavy imports happen only inside engine methods, so importing the library stays cheap.
* Engine objects are cached per `PDFExtractor`; OCR models load once.
* PaddleOCR, Docling and MinerU have large and sometimes conflicting dependency trees. If they clash in
  one venv, install MinerU separately and set `engine_options={"mineru": {"command": "/other/venv/bin/mineru"}}`.
* Library APIs for PaddleOCR/Docling/MinerU change between versions; each engine is isolated in one file so fixes are local.
