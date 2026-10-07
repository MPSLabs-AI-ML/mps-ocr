from __future__ import annotations

class PDFExtractorError(Exception):
    """Base error for the library."""


class UnknownEngineError(PDFExtractorError):
    pass


class EngineNotInstalledError(PDFExtractorError):
    def __init__(self, engine: str, extra: str | None = None):
        hint = (
            f"pip install 'pdf-data-extractor-core[{extra}]'" if extra else "pip install pdf-data-extractor"
        )
        super().__init__(f"Engine '{engine}' is not installed. Install it with:  {hint}")
        self.engine = engine
        self.extra = extra


class ExtractionError(PDFExtractorError):
    pass
