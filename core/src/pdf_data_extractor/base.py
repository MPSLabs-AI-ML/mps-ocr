from __future__ import annotations

from abc import ABC, abstractmethod
from importlib.util import find_spec
from pathlib import Path
from typing import ClassVar, Optional

from .exceptions import EngineNotInstalledError
from .models import ExtractionResult


class BaseEngine(ABC):
    """Contract every engine implements.

    Rules for engine authors:
      * Never import the heavy library at module level - import inside methods.
      * Declare `requires` (top-level import names) so availability can be
        checked without importing anything.
    """

    name: ClassVar[str]
    extra: ClassVar[Optional[str]] = None  # pip extra that installs this engine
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

    def _opts(self, overrides: dict) -> dict:
        return {**self.options, **overrides}

    @abstractmethod
    def extract(self, path: str | Path, pages=None, **opts) -> ExtractionResult:
        """`pages`: None for all, or iterable of 1-based page numbers."""
