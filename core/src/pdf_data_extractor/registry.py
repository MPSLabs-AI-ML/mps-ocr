"""Lazy engine registry. Nothing heavy is imported until an engine is used."""
from __future__ import annotations

import importlib
from importlib import metadata
from typing import Type, Union

from .base import BaseEngine
from .exceptions import PDFExtractorError, UnknownEngineError

_BUILTIN = {
    "pymupdf": "pdf_data_extractor.engines.pymupdf_engine:PyMuPDFEngine",
    "tesseract": "pdf_data_extractor.engines.tesseract_engine:TesseractEngine",
    "easyocr": "pdf_data_extractor.engines.easyocr_engine:EasyOCREngine",
    "paddleocr": "pdf_data_extractor.engines.paddleocr_engine:PaddleOCREngine",
    "ocrmypdf": "pdf_data_extractor.engines.ocrmypdf_engine:OCRmyPDFEngine",
    "docling": "pdf_data_extractor.engines.docling_engine:DoclingEngine",
    "mineru": "pdf_data_extractor.engines.mineru_engine:MinerUEngine",
}
_CUSTOM: dict = {}
_GROUP = "pdf_data_extractor.engines"


def _load(spec: Union[str, Type[BaseEngine]]) -> Type[BaseEngine]:
    if not isinstance(spec, str):
        return spec
    module, _, cls = spec.partition(":")
    return getattr(importlib.import_module(module), cls)


def _entry_points() -> dict:
    try:
        eps = metadata.entry_points()
        group = eps.select(group=_GROUP) if hasattr(eps, "select") else eps.get(_GROUP, [])
        return {ep.name.lower(): ep.value for ep in group}
    except Exception:
        return {}


def register_engine(name: str, engine: Union[str, Type[BaseEngine]]) -> None:
    """Register a custom engine class or 'module:Class' string."""
    _CUSTOM[name.lower()] = engine


def get_engine_class(name: str) -> Type[BaseEngine]:
    key = name.lower()
    for source in (_CUSTOM, _BUILTIN, _entry_points()):
        if key in source:
            return _load(source[key])
    raise UnknownEngineError(f"Unknown engine '{name}'. Known: {', '.join(sorted(known_engines()))}")


def known_engines() -> list:
    return sorted({*_BUILTIN, *_CUSTOM, *_entry_points()})


def list_engines() -> dict:
    """{engine_name: installed?}"""
    return {n: get_engine_class(n).is_available() for n in known_engines()}


_PREFERENCE = ["pymupdf", "docling", "mineru", "tesseract", "easyocr", "paddleocr", "ocrmypdf"]


def default_engine_name() -> str:
    """First installed engine (PyMuPDF preferred). Used when no engine is named."""
    names = _PREFERENCE + [n for n in known_engines() if n not in _PREFERENCE]
    for n in names:
        if get_engine_class(n).is_available():
            return n
    raise PDFExtractorError(
        "No extraction engine is installed. Install all engines with "
        "'pip install pdf-data-extractor' or pick some with "
        "'pip install pdf-data-extractor-core[easyocr]'."
    )


def engines_supporting(capability, installed_only: bool = True) -> list:
    """Engine names implementing `capability`, best first."""
    out = []
    for n in known_engines():
        cls = get_engine_class(n)
        if issubclass(cls, capability) and (cls.is_available() or not installed_only):
            out.append(n)
    return sorted(out, key=lambda n: _PREFERENCE.index(n) if n in _PREFERENCE else 99)


def describe_engines() -> dict:
    return {
        n: {"installed": c.is_available(), "capabilities": [x.__name__ for x in c.capabilities()]}
        for n in known_engines()
        for c in [get_engine_class(n)]
    }
