#!/usr/bin/env python3
"""Drop Pandoc's unused copy of the cover after the First Pair imprint pass."""
from pathlib import Path
import posixpath
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile


def compact(path):
    opf = "EPUB/content.opf"
    with ZipFile(path) as book:
        manifest = book.read(opf)
        images = [item for item in ET.fromstring(manifest).findall("{*}manifest/{*}item")
                  if item.get("media-type") == "image/png"]
        covers = [item for item in images if "cover-image" in item.get("properties", "").split()]
        if len(covers) != 1:
            raise ValueError("expected one cover in the manifest")
        cover = covers[0]
        pixels = book.read("EPUB/" + cover.get("href"))
        copies = [item for item in images if item is not cover and book.read("EPUB/" + item.get("href")) == pixels]
        if not copies:
            return
        copy, = copies
        # Restrict the edit to the unused generated PNG. Keep every other
        # identifier, path, byte of book text, and ordering decision intact.
        image = copy.get("href")
        if not re.fullmatch(r"media/file\d+\.png", image):
            raise ValueError(f"unexpected duplicate cover {image}")
        pattern = rb'<item\s[^>]*\bhref="' + re.escape(image.encode()) + rb'"[^>]*/>'
        updated, count = re.subn(pattern, b"", manifest)
        if count != 1 or copy.get("id").encode() in updated:
            raise ValueError("ambiguous cover reference")
        ET.fromstring(updated)
        for name in book.namelist():
            if name.endswith((".xhtml", ".css", ".ncx", ".svg")):
                if posixpath.basename(image).encode() in book.read(name):
                    raise ValueError(f"{name} still uses the second copy of the cover")
        with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            output = Path(tmp) / path.name
            with ZipFile(output, "w") as dest:
                for info in book.infolist():
                    if info.filename != "EPUB/" + image:
                        dest.writestr(info, updated if info.filename == opf else book.read(info))
            output.replace(path)
        print("EPUB uses a single copy of the cover.")


if __name__ == "__main__":
    compact(Path(sys.argv[1]))
