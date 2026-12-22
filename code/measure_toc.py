"""measure_toc.py - locate every report heading in a rendered PDF.

Used for a two-pass table of contents: the report is first exported without page
numbers, the headings are located here, and the document is rebuilt with the
real numbers.
"""
from __future__ import annotations

import json
import sys

import pymupdf

from build_report import HEADINGS


def normalise(text: str) -> str:
    return "".join(ch for ch in text.lower() if ch.isalnum())


def main(pdf_path: str, out_path: str) -> None:
    doc = pymupdf.open(pdf_path)
    pages = {}
    for _, title in HEADINGS:
        target = normalise(title)
        found = None
        for index in range(1, doc.page_count):        # skip the cover
            lines = doc[index].get_text().split("\n")
            if lines and normalise(lines[0]) == "contents":
                continue
            if any(normalise(line) == target for line in lines):
                found = index + 1
                break
        if found is None:
            print("not found:", title, file=sys.stderr)
        else:
            pages[title] = found
    with open(out_path, "w", encoding="utf-8") as handle:
        json.dump(pages, handle, ensure_ascii=False, indent=1)
    print(f"{len(pages)}/{len(HEADINGS)} headings located, {doc.page_count} pages")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
