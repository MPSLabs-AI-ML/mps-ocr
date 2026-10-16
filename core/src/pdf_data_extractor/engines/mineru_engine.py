from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from collections import defaultdict
from importlib.util import find_spec
from pathlib import Path

from ..base import BaseEngine
from ..exceptions import ExtractionError
from ..interfaces import LayoutAnalyzer, MarkdownConverter, TableExtractor, TextExtractor
from ..models import ExtractionResult, LayoutElement, PageResult, Table, TextBlock


class MinerUEngine(BaseEngine, TextExtractor, TableExtractor, MarkdownConverter, LayoutAnalyzer):
    """MinerU, driven through its CLI (`mineru`) in a subprocess.

    The subprocess keeps its huge dependency tree isolated: install MinerU in a separate
    venv/image and point `command` at it. Parsing is cached per file.
    Options: command='mineru', backend='pipeline', method='auto', lang=None, extra_args=[...]
    """

    name = "mineru"
    extra = "mineru"
    requires = ("mineru",)
    is_ocr = True

    def __init__(self, **options):
        super().__init__(**options)
        self._cached = None

    @classmethod
    def is_available(cls) -> bool:
        return find_spec("mineru") is not None or shutil.which("mineru") is not None

    @property
    def native(self):
        return self.options.get("command", "mineru")  # CLI command (MinerU has no stable in-process API)

    def _parse(self, path):
        o = self.options
        key = (os.path.abspath(str(path)), os.path.getmtime(path))
        if self._cached and self._cached[0] == key:
            return self._cached[1]
        cmd = o.get("command", "mineru")
        args = [cmd, "-p", str(path), "-b", o.get("backend", "pipeline"), "-m", o.get("method", "auto")]
        if o.get("lang"):
            args += ["-l", o["lang"]]
        args += list(o.get("extra_args", []))
        with tempfile.TemporaryDirectory() as tmp:
            try:
                subprocess.run(args + ["-o", tmp], check=True, capture_output=True, text=True)
            except FileNotFoundError as e:
                raise ExtractionError(f"MinerU command '{cmd}' not found") from e
            except subprocess.CalledProcessError as e:
                raise ExtractionError(f"MinerU failed:\n{e.stderr[-2000:]}") from e
            root = Path(tmp)
            mds = sorted(root.rglob("*.md"))
            cls_ = sorted(root.rglob("*_content_list.json"))
            full_md = mds[0].read_text(encoding="utf-8") if mds else ""
            items = json.loads(cls_[0].read_text(encoding="utf-8")) if cls_ else []
        self._cached = (key, (full_md, items))
        return full_md, items

    @staticmethod
    def _wanted(pages):
        return None if pages is None else set([pages] if isinstance(pages, int) else pages)

    @staticmethod
    def _item_md(it) -> str:
        if it.get("type") == "table":
            return it.get("table_body") or ""
        lvl = int(it.get("text_level") or 0)
        return ("#" * lvl + " " if lvl else "") + (it.get("text") or "")

    # -- generic / TextExtractor ------------------------------------------
    def extract(self, path, pages=None, **opts) -> ExtractionResult:
        full_md, items = self._parse(path)
        if not items:
            return ExtractionResult(str(path), self.name,
                                    [PageResult(1, full_md, markdown=full_md, engine=self.name, ocr=True)],
                                    {"note": "no content_list.json found"})
        blocks, tables, md = defaultdict(list), defaultdict(list), defaultdict(list)
        for it in items:
            n = int(it.get("page_idx", 0)) + 1
            if it.get("type") == "table":
                tables[n].append(Table(html=it.get("table_body"), page=n))
            elif it.get("text"):
                blocks[n].append(TextBlock(it["text"]))
            md[n].append(self._item_md(it))
        wanted = self._wanted(pages)
        results = [
            PageResult(number=n, text="\n".join(b.text for b in blocks.get(n, [])),
                       blocks=blocks.get(n, []), tables=tables.get(n, []),
                       markdown="\n\n".join(md[n]), engine=self.name, ocr=True)
            for n in sorted({*blocks, *tables, *md}) if wanted is None or n in wanted
        ]
        return ExtractionResult(str(path), self.name, results, {"markdown": full_md})

    def extract_text(self, path, pages=None, **opts) -> ExtractionResult:
        return self.extract(path, pages, **opts)

    # -- TableExtractor ----------------------------------------------------
    def extract_tables(self, path, pages=None, **opts) -> list:
        wanted = self._wanted(pages)
        out = []
        for it in self._parse(path)[1]:
            n = int(it.get("page_idx", 0)) + 1
            if it.get("type") == "table" and (wanted is None or n in wanted):
                out.append(Table(html=it.get("table_body"), page=n))
        return out

    # -- MarkdownConverter -------------------------------------------------
    def to_markdown(self, path, pages=None, **opts) -> str:
        full_md, items = self._parse(path)
        if pages is None or not items:
            return full_md
        wanted = self._wanted(pages)
        return "\n\n".join(self._item_md(it) for it in items if int(it.get("page_idx", 0)) + 1 in wanted)

    # -- LayoutAnalyzer ----------------------------------------------------
    def analyze_layout(self, path, pages=None, **opts) -> list:
        wanted = self._wanted(pages)
        out = []
        for it in self._parse(path)[1]:
            n = int(it.get("page_idx", 0)) + 1
            if wanted is not None and n not in wanted:
                continue
            lvl = it.get("text_level")
            kind = "heading" if lvl else it.get("type", "text")
            out.append(LayoutElement(page=n, kind=kind,
                                     text=it.get("text") or it.get("table_body") or "", level=lvl))
        return out
