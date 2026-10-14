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


class CapabilityNotSupportedError(PDFExtractorError):
    def __init__(self, engine: str, capability: str, supported_by: list):
        hint = ", ".join(supported_by) if supported_by else "none registered"
        super().__init__(
            f"Engine '{engine}' does not support {capability}. Engines that do: {hint}"
        )
        self.engine, self.capability, self.supported_by = engine, capability, supported_by
