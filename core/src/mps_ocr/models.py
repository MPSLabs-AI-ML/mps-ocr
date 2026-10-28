"""Engine-independent result objects. Every engine returns these."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Optional, Tuple

BBox = Tuple[float, float, float, float]  # (x0, y0, x1, y1) in PDF points


@dataclass
class TextBlock:
    text: str
    bbox: Optional[BBox] = None
    confidence: Optional[float] = None  # 0..1, OCR engines only


@dataclass
class Table:
    rows: list = field(default_factory=list)  # list[list[str]]
    bbox: Optional[BBox] = None
    html: Optional[str] = None  # some engines (mineru) only give HTML
    page: Optional[int] = None  # 1-based


@dataclass
class LayoutElement:
    """One detected region. `kind` is the engine's own label (e.g. 'section_header',
    'text', 'table', 'picture', 'formula', 'heading'); bbox units are engine-specific."""

    page: int
    kind: str
    text: str = ""
    bbox: Optional[BBox] = None
    level: Optional[int] = None


@dataclass
class ExtractedImage:
    page: int
    data: bytes
    ext: str
    width: int = 0
    height: int = 0

    def save(self, path) -> None:
        with open(path, "wb") as f:
            f.write(self.data)


@dataclass
class PageResult:
    number: int  # 1-based
    text: str = ""
    blocks: list = field(default_factory=list)
    tables: list = field(default_factory=list)
    markdown: Optional[str] = None
    engine: str = ""
    ocr: bool = False


@dataclass
class ExtractionResult:
    source: str
    engine: str
    pages: list = field(default_factory=list)
    metadata: dict = field(default_factory=dict)

    @property
    def text(self) -> str:
        return "\n\n".join(p.text for p in self.pages)

    @property
    def markdown(self) -> str:
        return "\n\n".join(p.markdown if p.markdown is not None else p.text for p in self.pages)

    @property
    def tables(self) -> list:
        return [t for p in self.pages for t in p.tables]

    def page(self, number: int) -> PageResult:
        for p in self.pages:
            if p.number == number:
                return p
        raise KeyError(f"page {number} not in result")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self, **kw) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, **kw)
