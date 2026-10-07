from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from collections import defaultdict
from importlib.util import find_spec
from pathlib import Path

from ..base import BaseEngine
from ..exceptions import ExtractionError
from ..models import ExtractionResult, PageResult, Table, TextBlock


class MinerUEngine(BaseEngine):
    """MinerU, run through its CLI (`mineru`) in a subprocess.

    Running as a subprocess keeps its huge dependency tree isolated, so you can
    even install MinerU in a *separate* venv and point `command` at it.
    Options: command='mineru', backend='pipeline', method='auto', lang=None,
             extra_args=[...]
    """

    name = "mineru"
    extra = "mineru"
    requires = ("mineru",)
    is_ocr = True

    @classmethod
    def is_available(cls) -> bool:
        return find_spec("mineru") is not None or shutil.which("mineru") is not None

    def extract(self, path, pages=None, **opts) -> ExtractionResult:
        o = self._opts(opts)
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
            md_files = sorted(root.rglob("*.md"))
            full_md = md_files[0].read_text(encoding="utf-8") if md_files else ""
            cl_files = sorted(root.rglob("*_content_list.json"))
            items = json.loads(cl_files[0].read_text(encoding="utf-8")) if cl_files else []

        if not items:  # no structured output: return everything as one page
            return ExtractionResult(str(path), self.name,
                                    [PageResult(1, full_md, markdown=full_md, engine=self.name, ocr=True)],
                                    {"note": "no content_list.json found"})

        blocks, tables, md = defaultdict(list), defaultdict(list), defaultdict(list)
        for it in items:
            n = int(it.get("page_idx", 0)) + 1
            if it.get("type") == "table":
                html = it.get("table_body")
                tables[n].append(Table(html=html))
                md[n].append(html or "")
            elif it.get("text"):
                blocks[n].append(TextBlock(it["text"]))
                lvl = int(it.get("text_level") or 0)
                md[n].append(("#" * lvl + " " if lvl else "") + it["text"])

        wanted = set(pages) if pages is not None else None
        results = [
            PageResult(number=n, text="\n".join(b.text for b in blocks.get(n, [])),
                       blocks=blocks.get(n, []), tables=tables.get(n, []),
                       markdown="\n\n".join(md[n]), engine=self.name, ocr=True)
            for n in sorted({*blocks, *tables})
            if wanted is None or n in wanted
        ]
        return ExtractionResult(str(path), self.name, results, {"markdown": full_md})
