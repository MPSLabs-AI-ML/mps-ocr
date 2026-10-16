from __future__ import annotations

from pathlib import Path
from typing import Iterable, Optional, Type, TypeVar

from .base import BaseEngine
from .exceptions import CapabilityNotSupportedError, ExtractionError
from .interfaces import (
    ImageExtractor, LayoutAnalyzer, MarkdownConverter, MetadataReader, OCRExtractor,
    SearchablePDFMaker, TableExtractor, TextExtractor,
)
from .models import ExtractionResult
from .registry import default_engine_name, engines_supporting, get_engine_class

C = TypeVar("C")


class PDFExtractor:
    """Facade used by your projects.

        ex = PDFExtractor(engine_options={"easyocr": {"languages": ["en"]}})
        ex.ocr("scan.pdf", engine="easyocr")
        ex.extract_tables("a.pdf", engine="pymupdf")
        ex.to_markdown("a.pdf")              # picks an installed engine that can
        ex.use(TableExtractor, "docling")    # typed access to the interface

    Engine instances are cached, so OCR models load once per extractor.
    """

    def __init__(self, engine: Optional[str] = None, engine_options: Optional[dict] = None,
                 ocr_engine: Optional[str] = None, min_chars_per_page: int = 20):
        self.default_engine = engine
        self.engine_options = engine_options or {}
        self.ocr_engine = ocr_engine
        self.min_chars_per_page = min_chars_per_page
        self._cache: dict = {}

    # ---- engines ------------------------------------------------------
    def get_engine(self, name: str) -> BaseEngine:
        key = name.lower()
        if key not in self._cache:
            cls = get_engine_class(key)
            cls.ensure_available()
            self._cache[key] = cls(**self.engine_options.get(key, {}))
        return self._cache[key]

    def native(self, name: str):
        """Escape hatch: the library object behind an engine (easyocr.Reader, PaddleOCR, ...)."""
        return self.get_engine(name).native

    def use(self, capability: Type[C], engine: Optional[str] = None) -> C:
        """Return an engine as `capability`.

        * engine given   -> strict: that engine must support it.
        * engine omitted -> the default engine if it supports it, otherwise the best
                            installed engine that does.
        """
        if engine:
            if not issubclass(get_engine_class(engine), capability):
                raise CapabilityNotSupportedError(
                    engine, capability.__name__, engines_supporting(capability, installed_only=False))
            return self.get_engine(engine)  # type: ignore[return-value]
        if self.default_engine and issubclass(get_engine_class(self.default_engine), capability):
            return self.get_engine(self.default_engine)  # type: ignore[return-value]
        candidates = engines_supporting(capability)
        if not candidates:
            raise CapabilityNotSupportedError(
                self.default_engine or "(any installed engine)", capability.__name__,
                engines_supporting(capability, installed_only=False))
        return self.get_engine(candidates[0])  # type: ignore[return-value]

    @staticmethod
    def _check(path) -> Path:
        p = Path(path)
        if not p.is_file():
            raise FileNotFoundError(p)
        return p

    # ---- capability shortcuts -----------------------------------------
    def extract_text(self, path, engine=None, pages=None, **opts):
        return self.use(TextExtractor, engine).extract_text(self._check(path), pages, **opts)

    def ocr(self, path, engine=None, pages=None, languages=None, **opts):
        return self.use(OCRExtractor, engine).ocr(self._check(path), pages, languages, **opts)

    def extract_tables(self, path, engine=None, pages=None, **opts):
        return self.use(TableExtractor, engine).extract_tables(self._check(path), pages, **opts)

    def to_markdown(self, path, engine=None, pages=None, **opts):
        return self.use(MarkdownConverter, engine).to_markdown(self._check(path), pages, **opts)

    def analyze_layout(self, path, engine=None, pages=None, **opts):
        return self.use(LayoutAnalyzer, engine).analyze_layout(self._check(path), pages, **opts)

    def make_searchable_pdf(self, src, dst, engine=None, languages=None, pages=None, **opts):
        return self.use(SearchablePDFMaker, engine).make_searchable_pdf(
            self._check(src), dst, languages, pages, **opts)

    def extract_images(self, path, engine=None, pages=None, **opts):
        return self.use(ImageExtractor, engine).extract_images(self._check(path), pages, **opts)

    def read_metadata(self, path, engine=None, **opts):
        return self.use(MetadataReader, engine).read_metadata(self._check(path), **opts)

    # ---- generic extraction (any engine) --------------------------------
    def extract(self, path, engine: Optional[str] = None, pages=None, **opts) -> ExtractionResult:
        name = engine or self.default_engine or default_engine_name()
        return self.get_engine(name).extract(self._check(path), pages=pages, **opts)

    def extract_many(self, path, engines: Iterable, pages=None, on_error: str = "raise") -> dict:
        out = {}
        for name in engines:
            try:
                out[name] = self.extract(path, engine=name, pages=pages)
            except Exception:
                if on_error == "raise":
                    raise
        return out

    def extract_with_fallback(self, path, engines: Iterable, pages=None) -> ExtractionResult:
        errors = {}
        for name in engines:
            try:
                res = self.extract(path, engine=name, pages=pages)
            except Exception as e:
                errors[name] = repr(e)
                continue
            avg = sum(len(p.text.strip()) for p in res.pages) / max(len(res.pages), 1)
            if avg >= self.min_chars_per_page:
                res.metadata["fallback_errors"] = errors
                return res
            errors[name] = "too little text"
        raise ExtractionError(f"All engines failed: {errors}")

    def extract_hybrid(self, path, text_engine: Optional[str] = None,
                       ocr_engine: Optional[str] = None, pages=None) -> ExtractionResult:
        """Text layer first; only pages with (almost) no text go to OCR."""
        ocr_engine = ocr_engine or self.ocr_engine
        if not ocr_engine:
            raise ValueError("Pass ocr_engine=... (or set it in PDFExtractor(...))")
        text_engine = text_engine or self.default_engine or default_engine_name()
        base = self.extract(path, engine=text_engine, pages=pages)
        weak = [p.number for p in base.pages if len(p.text.strip()) < self.min_chars_per_page]
        if not weak:
            return base
        ocr = self.ocr(path, engine=ocr_engine, pages=weak)
        repl = {p.number: p for p in ocr.pages}
        base.pages = [repl.get(p.number, p) for p in base.pages]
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
