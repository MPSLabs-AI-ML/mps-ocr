from __future__ import annotations

from pathlib import Path
from typing import Iterable, Optional

from .base import BaseEngine
from .exceptions import ExtractionError
from .models import ExtractionResult
from .registry import default_engine_name, get_engine_class


class PDFExtractor:
    """Facade used by your projects.

    extractor = PDFExtractor(engine="pymupdf",
                             engine_options={"easyocr": {"languages": ["en"]}})

    Engine instances are cached, so heavy OCR models load once per extractor.
    """

    def __init__(
        self,
        engine: Optional[str] = None,
        engine_options: Optional[dict] = None,
        ocr_engine: Optional[str] = None,
        min_chars_per_page: int = 20,
    ):
        self.default_engine = engine
        self.engine_options = engine_options or {}
        self.ocr_engine = ocr_engine
        self.min_chars_per_page = min_chars_per_page
        self._cache: dict = {}

    # -- engines ---------------------------------------------------------
    def get_engine(self, name: str) -> BaseEngine:
        key = name.lower()
        if key not in self._cache:
            cls = get_engine_class(key)
            cls.ensure_available()
            self._cache[key] = cls(**self.engine_options.get(key, {}))
        return self._cache[key]

    # -- single engine ---------------------------------------------------
    def extract(self, path, engine: Optional[str] = None, pages=None, **opts) -> ExtractionResult:
        path = Path(path)
        if not path.is_file():
            raise FileNotFoundError(path)
        return self.get_engine(engine or self.default_engine or default_engine_name()).extract(path, pages=pages, **opts)

    # -- several engines on the same file (compare / benchmark) ----------
    def extract_many(self, path, engines: Iterable, pages=None, on_error: str = "raise") -> dict:
        out = {}
        for name in engines:
            try:
                out[name] = self.extract(path, engine=name, pages=pages)
            except Exception:
                if on_error == "raise":
                    raise
        return out

    # -- try engines in order until one gives enough text ----------------
    def extract_with_fallback(self, path, engines: Iterable, pages=None) -> ExtractionResult:
        errors = {}
        for name in engines:
            try:
                res = self.extract(path, engine=name, pages=pages)
            except Exception as e:  # engine missing / crashed -> next one
                errors[name] = repr(e)
                continue
            avg = sum(len(p.text.strip()) for p in res.pages) / max(len(res.pages), 1)
            if avg >= self.min_chars_per_page:
                res.metadata["fallback_errors"] = errors
                return res
            errors[name] = "too little text"
        raise ExtractionError(f"All engines failed: {errors}")

    # -- text layer first, OCR only for pages that need it ---------------
    def extract_hybrid(
        self, path, text_engine: Optional[str] = None, ocr_engine: Optional[str] = None, pages=None
    ) -> ExtractionResult:
        ocr_engine = ocr_engine or self.ocr_engine
        if not ocr_engine:
            raise ValueError("Pass ocr_engine=... (or set it in PDFExtractor(...))")
        text_engine = text_engine or self.default_engine or default_engine_name()

        base = self.extract(path, engine=text_engine, pages=pages)
        weak = [p.number for p in base.pages if len(p.text.strip()) < self.min_chars_per_page]
        if not weak:
            return base

        ocr = self.extract(path, engine=ocr_engine, pages=weak)
        replacements = {p.number: p for p in ocr.pages}
        base.pages = [replacements.get(p.number, p) for p in base.pages]
        base.engine = f"{text_engine}+{ocr_engine}"
        base.metadata["ocr_pages"] = weak
        return base


_default: Optional[PDFExtractor] = None


def extract(path, engine: Optional[str] = None, pages=None, **opts) -> ExtractionResult:
    """Shortcut: pdf_data_extractor.extract('a.pdf', engine='easyocr')"""
    global _default
    if _default is None:
        _default = PDFExtractor()
    return _default.extract(path, engine=engine, pages=pages, **opts)
