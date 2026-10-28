from __future__ import annotations

from abc import ABC, abstractmethod
from importlib.util import find_spec
from pathlib import Path
from typing import Any, ClassVar, Optional

from .exceptions import EngineNotInstalledError
from .interfaces import Capability
from .models import ExtractionResult


class BaseEngine(ABC):
    """Common plumbing for every engine. Engines ALSO inherit the capability
    interfaces (interfaces.py) they genuinely support.

    Rules for engine authors:
      * Import the heavy library inside methods, never at module level.
      * Declare `requires` (top-level import names) for availability checks.
      * Use the library's own features inside each capability method, and expose
        the underlying object through `native` for anything the interfaces don't cover.
    """

    name: ClassVar[str]
    extra: ClassVar[Optional[str]] = None
    requires: ClassVar[tuple] = ()
    is_ocr: ClassVar[bool] = False

    def __init__(self, **options):
        self.options = options

    @classmethod
    def is_available(cls) -> bool:
        return all(find_spec(m) is not None for m in cls.requires)

    @classmethod
    def ensure_available(cls) -> None:
        if not cls.is_available():
            raise EngineNotInstalledError(cls.name, cls.extra)

    @classmethod
    def capabilities(cls) -> list:
        return [c for c in Capability.__subclasses__() if issubclass(cls, c)]

    @property
    def native(self) -> Any:
        """The underlying library object (Reader, PaddleOCR, DocumentConverter, module...)."""
        return None

    def _opts(self, overrides: dict) -> dict:
        return {**self.options, **overrides}

    @abstractmethod
    def extract(self, path: str | Path, pages=None, **opts) -> ExtractionResult:
        """Generic 'give me a full ExtractionResult' entry point (used by fallback/hybrid)."""
