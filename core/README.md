# pdf-data-extractor-core

One library for PDF data extraction. Each OCR/extraction library is wrapped behind **capability
interfaces**, so projects ask for *what they need* and every library is used through its own native features.

## Install (uv)

| Command | You get |
|---|---|
| `uv add pdf-data-extractor` | core + **all engines** (default) |
| `uv add "pdf-data-extractor-core[easyocr]"` | core + only EasyOCR |
| `uv add "pdf-data-extractor-core[pymupdf,docling]"` | core + only those two |

From a git repo: `uv add "pdf-data-extractor-core[easyocr] @ git+https://github.com/you/pdf-data-extractor#subdirectory=core"`
(`pip install` works the same way.) Extras: `pymupdf tesseract easyocr paddleocr ocrmypdf docling mineru all`.
`tesseract` and `ocrmypdf` also need the Tesseract binary (and Ghostscript) installed on the machine.

## Capability interfaces

Different libraries do different things, so there is no one-size-fits-all `extract()`. Engines implement
only the interfaces they genuinely support:

| Interface | Method | pymupdf | tesseract | easyocr | paddleocr | ocrmypdf | docling | mineru |
|---|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| `TextExtractor` | `extract_text` | ✓ | | | | | ✓ | ✓ |
| `OCRExtractor` | `ocr` | | ✓ | ✓ | ✓ | ✓ | | |
| `TableExtractor` | `extract_tables` | ✓ | | | | | ✓ | ✓ |
| `MarkdownConverter` | `to_markdown` | | | | | | ✓ | ✓ |
| `LayoutAnalyzer` | `analyze_layout` | | | | | | ✓ | ✓ |
| `SearchablePDFMaker` | `make_searchable_pdf` | | | | | ✓ | | |
| `ImageExtractor` | `extract_images` | ✓ | | | | | | |
| `MetadataReader` | `read_metadata` | ✓ | | | | | | |

```python
from pdf_data_extractor import PDFExtractor, TableExtractor

ex = PDFExtractor(engine_options={
    "easyocr":   {"languages": ["en", "hi"], "readtext_kwargs": {"contrast_ths": 0.2}},
    "tesseract": {"lang": "eng", "psm": 6},
    "pymupdf":   {"table_settings": {"strategy": "text"}},
})

ex.extract_text("a.pdf", engine="pymupdf")
ex.ocr("scan.pdf", engine="easyocr", languages=["en"])
ex.extract_tables("a.pdf", engine="pymupdf")        # or "docling" / "mineru"
ex.to_markdown("a.pdf")                              # no engine: best installed one that can
ex.analyze_layout("a.pdf", engine="docling")
ex.make_searchable_pdf("scan.pdf", "out.pdf", engine="ocrmypdf", languages=["eng"])
ex.extract_images("a.pdf")[0].save("img.png")

tables = ex.use(TableExtractor, "docling")           # typed interface access
```

* **Engine given** -> strict: `CapabilityNotSupportedError` tells you which engines can do it.
* **Engine omitted** -> the default engine if it supports the capability, else the best installed one that does.
* `engines_supporting(TableExtractor)` / `describe_engines()` show what is installed and what it can do.

### Using the library's full power

* **Per-engine options** are passed through to the real library call
  (`readtext_kwargs`, `paddle_kwargs`, `predict_kwargs`, `ocrmypdf_kwargs`, `converter_kwargs`, `table_settings`, ...).
* **`ex.native("easyocr")`** returns the underlying object (`easyocr.Reader`, `PaddleOCR`, `DocumentConverter`,
  the `pymupdf` / `pytesseract` / `ocrmypdf` module) for anything the interfaces don't cover.
* OCR `languages` use the engine's own codes (tesseract `eng`, easyocr `en`); PaddleOCR uses the first entry.

### Mixing engines

```python
ex.extract_hybrid("mixed.pdf", text_engine="pymupdf", ocr_engine="easyocr")   # OCR only empty pages
ex.extract_with_fallback("x.pdf", ["pymupdf", "tesseract", "easyocr"])
ex.extract_many("x.pdf", ["pymupdf", "docling"])
```

All engines return the same models (`ExtractionResult` -> `PageResult` -> `TextBlock` / `Table`, plus
`LayoutElement`, `ExtractedImage`), so project code never depends on a specific library's output.

## Adding an engine

```python
from pdf_data_extractor import BaseEngine, OCRExtractor, register_engine

class MyEngine(BaseEngine, OCRExtractor):          # inherit only what it really supports
    name = "my"; extra = "my"; requires = ("my_lib",)
    def extract(self, path, pages=None, **opts): ...
    def ocr(self, path, pages=None, languages=None, **opts): ...   # import my_lib INSIDE methods
register_engine("my", MyEngine)                    # or entry-point group "pdf_data_extractor.engines"
```

## Development (uv)

```bash
uv sync                          # Python 3.13 (.python-version) + dev tools, no engines
uv sync --extra pymupdf          # add the engines you want to work on
uv sync --all-extras             # everything (large)
uv run pytest
uv run pdx engines               # engines, install status, capabilities
uv lock                          # commit uv.lock
uv build && uv publish
```

If `uv lock` reports conflicting extras, declare them under `[tool.uv] conflicts` in `pyproject.toml`
(example included, commented out).

## Python 3.13 notes

Developed against 3.13. From the projects' own docs: PaddlePaddle ships cp313 wheels, Docling supports 3.13
(2.18+), MinerU supports 3.10-3.13 (not 3.13 on Windows). I haven't verified EasyOCR or OCRmyPDF on 3.13 myself.
MinerU runs via its CLI in a subprocess, so it can live in a separate environment (`{"mineru": {"command": "..."}}`).
