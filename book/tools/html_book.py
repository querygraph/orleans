#!/usr/bin/env python3
"""Give the two HTML title pages the book's panorama and a compact outline."""
import base64
import html
from pathlib import Path
import re


BOOK = Path(__file__).resolve().parents[1]


def dress(dist):
    banner = BOOK.parent / "docs/blog/orleans/assets/orleans-headboard-waterfront.png"
    encoded = base64.b64encode(banner.read_bytes()).decode("ascii")
    raw = (dist / "VERSION.md").read_text(encoding="utf-8")
    edition = html.escape(re.search(r"^version_stamp: (.*)$", raw, re.M)[1])
    for path in (dist / "orleans.html", dist / "orleans-chapters/index.html"):
        page = path.read_text(encoding="utf-8")
        title = '<header id="title-block-header">'
        nav = '<nav id="TOC" role="doc-toc">'
        if page.count(title) != 1 or page.count(nav) != 1:
            raise ValueError(f"unexpected title or navigation in {path.name}")
        if 'id="show-sections"' in page:
            continue
        page = page.replace(title, f'''{title}
<img class="panorama" src="data:image/png;base64,{encoded}"
 alt="A pelican against the evening sun over the New Orleans riverfront.">
<p class="imprint-line">First Pair Press <span>·</span> {edition}</p>''')
        page = page.replace(nav, f'''{nav}
<div class="outline-title">Contents</div>
<input id="show-sections" type="checkbox" autocomplete="off">
<label for="show-sections">Show section headings</label>''')
        path.write_text(page, encoding="utf-8")


if __name__ == "__main__":
    dress(BOOK / "dist")
