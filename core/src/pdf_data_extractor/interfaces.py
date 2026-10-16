"""Capability interfaces.

Every OCR/extraction library is good at different things, so there is no single
"extract" contract that fits all of them. Instead each engine implements the
interfaces it can really support, using the library's own native calls:

    pymupdf   TextExtractor, TableExtractor, ImageExtractor, MetadataReader
    tesseract OCRExtractor
    easyocr   OCRExtractor
    paddleocr OCRExtractor
    ocrmypdf  OCRExtractor, SearchablePDFMaker
    docling   TextExtractor, TableExtractor, MarkdownConverter, LayoutAnalyzer
    mineru    TextExtractor, TableExtractor, MarkdownConverter, LayoutAnalyzer

Callers ask for a *capability*, not a library:
    extractor.use(TableExtractor).extract_tables("a.pdf")
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional, Sequence

from .models import ExtractedImage, ExtractionResult, LayoutElement, Table


class Capability(ABC):
    """Marker base class; every capability interface derives from it."""


class TextExtractor(Capability):
    """Read text that already exists in the PDF (or that the engine recovers itself)."""

    @abstractmethod
    def extract_text(self, path, pages: Optional[Sequence[int]] = None, **opts) -> ExtractionResult: ...


class OCRExtractor(Capability):
    """Recognise text from page images.

    `languages` uses the engine's OWN language codes
    (tesseract: ['eng','hin'], easyocr: ['en','hi'], paddleocr: ['en'] - first one used).
    """

    @abstractmethod
    def ocr(self, path, pages: Optional[Sequence[int]] = None,
            languages: Optional[Sequence[str]] = None, **opts) -> ExtractionResult: ...


class TableExtractor(Capability):
    @abstractmethod
    def extract_tables(self, path, pages: Optional[Sequence[int]] = None, **opts) -> list[Table]: ...


class MarkdownConverter(Capability):
    @abstractmethod
    def to_markdown(self, path, pages: Optional[Sequence[int]] = None, **opts) -> str: ...


class LayoutAnalyzer(Capability):
    @abstractmethod
    def analyze_layout(self, path, pages: Optional[Sequence[int]] = None, **opts) -> list[LayoutElement]: ...


class SearchablePDFMaker(Capability):
    """Write a new PDF that has an invisible text layer."""

    @abstractmethod
    def make_searchable_pdf(self, src, dst, languages: Optional[Sequence[str]] = None,
                            pages: Optional[Sequence[int]] = None, **opts) -> Path: ...


class ImageExtractor(Capability):
    @abstractmethod
    def extract_images(self, path, pages: Optional[Sequence[int]] = None, **opts) -> list[ExtractedImage]: ...


class MetadataReader(Capability):
    @abstractmethod
    def read_metadata(self, path, **opts) -> dict: ...
