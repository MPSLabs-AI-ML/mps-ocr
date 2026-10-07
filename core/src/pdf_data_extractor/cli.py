from __future__ import annotations

import argparse
import sys

from .extractor import PDFExtractor
from .registry import list_engines


def _pages(s):
    if not s:
        return None
    out = []
    for part in s.split(","):
        a, _, b = part.partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="pdx")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("engines", help="list engines and whether they are installed")
    ex = sub.add_parser("extract", help="extract a PDF")
    ex.add_argument("file")
    ex.add_argument("-e", "--engine", default=None, help="default: first installed")
    ex.add_argument("-p", "--pages", help="e.g. 1,3-5")
    ex.add_argument("-f", "--format", choices=["text", "markdown", "json"], default="text")
    ex.add_argument("-o", "--output")
    a = ap.parse_args(argv)

    if a.cmd == "engines":
        for name, ok in list_engines().items():
            print(f"{'✓' if ok else '✗'} {name}")
        return 0

    res = PDFExtractor().extract(a.file, engine=a.engine, pages=_pages(a.pages))
    out = {"text": res.text, "markdown": res.markdown, "json": res.to_json(indent=2)}[a.format]
    if a.output:
        open(a.output, "w", encoding="utf-8").write(out)
    else:
        sys.stdout.write(out + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
