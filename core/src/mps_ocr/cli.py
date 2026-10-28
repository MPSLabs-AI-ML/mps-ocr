from __future__ import annotations

import argparse
import sys

from .extractor import PDFExtractor
from .registry import describe_engines


def _pages(s):
    if not s:
        return None
    out = []
    for part in s.split(","):
        a, _, b = part.partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


def _emit(text, output):
    if output:
        with open(output, "w", encoding="utf-8") as f:
            f.write(text)
    else:
        sys.stdout.write(text + "\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="mps-ocr")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("engines", help="list engines, install status and capabilities")

    def common(p, fmt=False):
        p.add_argument("file")
        p.add_argument("-e", "--engine", default=None, help="default: first installed engine that can")
        p.add_argument("-p", "--pages", help="e.g. 1,3-5")
        p.add_argument("-o", "--output")
        if fmt:
            p.add_argument("-f", "--format", choices=["text", "markdown", "json"], default="text")

    common(sub.add_parser("extract", help="generic extraction"), fmt=True)
    common(sub.add_parser("ocr", help="OCR engines"), fmt=True)
    common(sub.add_parser("markdown", help="convert to markdown"))
    common(sub.add_parser("tables", help="extract tables (json)"))
    sp = sub.add_parser("searchable", help="make a searchable PDF")
    sp.add_argument("src"); sp.add_argument("dst")
    sp.add_argument("-e", "--engine", default=None)
    sp.add_argument("-l", "--languages", nargs="+")
    a = ap.parse_args(argv)

    if a.cmd == "engines":
        for name, info in describe_engines().items():
            mark = "\u2713" if info["installed"] else "\u2717"
            print(f"{mark} {name:10} {', '.join(info['capabilities'])}")
        return 0

    ex = PDFExtractor()
    if a.cmd == "searchable":
        print(ex.make_searchable_pdf(a.src, a.dst, engine=a.engine, languages=a.languages))
        return 0
    pages = _pages(a.pages)
    if a.cmd == "markdown":
        _emit(ex.to_markdown(a.file, engine=a.engine, pages=pages), a.output)
    elif a.cmd == "tables":
        import json
        from dataclasses import asdict
        _emit(json.dumps([asdict(t) for t in ex.extract_tables(a.file, engine=a.engine, pages=pages)],
                         ensure_ascii=False, indent=2), a.output)
    else:
        res = (ex.ocr if a.cmd == "ocr" else ex.extract)(a.file, engine=a.engine, pages=pages)
        _emit({"text": res.text, "markdown": res.markdown, "json": res.to_json(indent=2)}[a.format], a.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
