"""EPUB — a zipped set of XHTML chapters plus an OPF manifest.

Chapters are emitted in *spine* order (the reading order the author
declared), not zip order, and each chapter is run through the same HTML
walker the web parser uses.

An image inside the book is extracted as an asset and its link pointed at
that asset. One that is not kept (missing from the archive, a spacer under
`min_asset_bytes`, too large, not a raster image) gets no link at all: a link to
`../images/map.png` would point at a file that was never written.
"""

from __future__ import annotations

import zipfile
from io import BytesIO
from posixpath import basename, dirname, join, normpath
from typing import Any
from urllib.parse import unquote, urlsplit

from papyrus.config import ConvertOptions
from papyrus.detect import Detection
from papyrus.errors import ParseError
from papyrus.ir import Asset, Block, Document, heading, page_break
from papyrus.parsers.base import BaseParser
from papyrus.parsers.html import _walk
from papyrus.utils.deadline import expired, mark_stopped
from papyrus.utils.files import safe_name
from papyrus.utils.text import clean, decode
from papyrus.utils.zipguard import check_container


class EpubParser(BaseParser):
    formats = ("epub",)
    label = "EPUB"
    priority = 15

    def parse(self, data: bytes, filename: str, detection: Detection, options: ConvertOptions) -> Document:
        from bs4 import BeautifulSoup

        doc = self.new_document(data, filename, detection)
        try:
            archive = zipfile.ZipFile(BytesIO(data))
        except Exception as exc:
            raise ParseError(f"Could not open EPUB: {exc}") from exc

        with archive:
            check_container(archive, options.limits, "EPUB")
            opf_path = _find_opf(archive)
            if not opf_path:
                raise ParseError("EPUB has no OPF package document.")

            opf = BeautifulSoup(decode(archive.read(opf_path)), "xml")
            doc.metadata.update(_dublin_core(opf))
            if doc.metadata.get("title"):
                doc.title = doc.metadata["title"]

            base = dirname(opf_path)
            manifest = {
                item.get("id"): item.get("href")
                for item in opf.find_all("item")
                if item.get("id") and item.get("href")
            }
            spine = [
                manifest.get(ref.get("idref"))
                for ref in opf.find_all("itemref")
                if manifest.get(ref.get("idref"))
            ]
            if not spine:
                spine = [h for h in manifest.values() if h.lower().endswith((".xhtml", ".html"))]

            doc.metadata["chapters"] = len(spine)
            names = set(archive.namelist())
            images = _EpubImages(archive, doc, options)

            read = 0
            for index, href in enumerate(spine, 1):
                # Always read at least one chapter, so a budget that is
                # already spent still yields something to show.
                if read and expired():
                    doc.warn(
                        f"Converted the first {read} of {len(spine)} chapters; "
                        f"the time limit of {options.limits.max_seconds} s was reached."
                    )
                    mark_stopped()
                    break
                path = normpath(join(base, href.split("#")[0])) if base else href.split("#")[0]
                if path not in names:
                    continue
                try:
                    raw = archive.read(path)
                except Exception:
                    doc.warn(f"Could not read chapter '{href}'.")
                    continue
                read += 1

                soup = BeautifulSoup(decode(raw), "lxml")
                for tag in soup.find_all(["script", "style", "svg"]):
                    tag.decompose()
                body = soup.body or soup
                unkept = images.resolve(body, path)
                blocks = _walk(body, options)
                for block in blocks:
                    if block.type == "image":
                        images.finish(block, unkept)
                if not blocks:
                    continue

                doc.add(page_break(index))
                if blocks[0].type != "heading":
                    title = _chapter_title(soup) or f"Chapter {index}"
                    doc.add(heading(title, 2, page=index))
                doc.extend(blocks)

        if not doc.blocks:
            doc.warn("EPUB contained no readable chapters.")
        return doc


def _find_opf(archive: zipfile.ZipFile) -> str | None:
    try:
        from bs4 import BeautifulSoup

        container = BeautifulSoup(decode(archive.read("META-INF/container.xml")), "xml")
        rootfile = container.find("rootfile")
        if rootfile and rootfile.get("full-path"):
            return rootfile["full-path"]
    except Exception:
        pass
    for name in archive.namelist():
        if name.lower().endswith(".opf"):
            return name
    return None


def _dublin_core(opf) -> dict[str, str]:
    fields = ("title", "creator", "publisher", "language", "date", "description", "identifier")
    out: dict[str, str] = {}
    for field in fields:
        tag = opf.find(field)
        if tag and tag.get_text(strip=True):
            key = "author" if field == "creator" else field
            out[key] = clean(tag.get_text())
    return out


def _chapter_title(soup) -> str | None:
    for selector in ("h1", "h2", "title"):
        tag = soup.find(selector)
        if tag and tag.get_text(strip=True):
            return clean(tag.get_text())
    return None


# Elements whose content the HTML walker reads as inline text: an image in
# one becomes `![alt](src)` inside that text rather than an image block.
_INLINE_CONTEXT = {
    "p",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "li",
    "td",
    "th",
    "blockquote",
    "caption",
    "figcaption",
}


class _EpubImages:
    """Images the book carries, extracted once each, in reading order."""

    def __init__(self, archive: zipfile.ZipFile, doc: Document, options: ConvertOptions) -> None:
        self.archive = archive
        self.doc = doc
        self.options = options
        self.seen: dict[str, Asset | None] = {}  # archive path → asset, None if not kept
        self.kept: dict[str, str] = {}  # asset link → asset id
        self.read_bytes = 0

    def resolve(self, body: Any, chapter: str) -> set[str]:
        """Point each kept image at its asset; return the srcs left unkept.

        An image that is not kept and sits in running text is replaced by its
        alt text there. An image on its own becomes an image block with no
        `src`, which the renderer shows as a placeholder (see `finish`).
        """
        from bs4 import NavigableString

        for para in body.find_all("p"):
            # A paragraph holding nothing but pictures is a picture, not text.
            if para.find("img") is not None and not para.get_text(strip=True):
                para.unwrap()

        unkept: set[str] = set()
        for img in body.find_all("img"):
            src = (img.get("src") or "").strip()
            if not src or urlsplit(src).scheme:
                continue  # a web or data: image is a real link; the walker checks it
            asset = self._asset(normpath(join(dirname(chapter), unquote(urlsplit(src).path))))
            if asset is not None:
                link = f"{self.options.asset_dir}/{asset.filename}"
                img["src"] = link
                self.kept[link] = asset.asset_id
            elif any(parent.name in _INLINE_CONTEXT for parent in img.parents):
                alt = clean(img.get("alt") or "")
                if alt:
                    img.replace_with(NavigableString(alt))
                else:
                    img.decompose()
            else:
                unkept.add(src)
        return unkept

    def finish(self, block: Block, unkept: set[str]) -> None:
        src = block.metadata.get("src", "")
        if src in self.kept:
            block.metadata["asset_id"] = self.kept[src]
        elif src in unkept:
            block.metadata["src"] = ""

    def _asset(self, path: str) -> Asset | None:
        if path in self.seen:
            return self.seen[path]
        self.seen[path] = asset = self._extract(path)
        return asset

    def _extract(self, path: str) -> Asset | None:
        if self.options.images == "omit":
            return None
        limits = self.options.limits
        try:
            info = self.archive.getinfo(path)
        except KeyError:
            return None
        too_large = (
            info.file_size > limits.max_file_bytes
            or self.read_bytes + info.file_size > limits.max_archive_bytes
            or (
                info.file_size > 1024 * 1024
                and info.file_size > info.compress_size * limits.max_archive_ratio
            )
        )
        if too_large or info.file_size < limits.min_asset_bytes:
            return None
        if path.rsplit(".", 1)[-1].lower() not in _MEDIA_TYPES:
            return None  # an SVG can carry script, so only raster images are written out
        if len(self.doc.assets) >= limits.max_assets:
            message = f"Stopped after {limits.max_assets} images."
            if message not in self.doc.warnings:
                self.doc.warn(message)
            return None
        try:
            data = self.archive.read(info)
        except Exception:
            return None
        self.read_bytes += len(data)
        media_type = _MEDIA_TYPES[path.rsplit(".", 1)[-1].lower()]
        asset_id = f"img-{len(self.doc.assets) + 1:03d}"
        asset = Asset(asset_id, f"{asset_id}-{safe_name(basename(path), 'image')}", media_type, data)
        self.doc.assets.append(asset)
        return asset


_MEDIA_TYPES = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "gif": "image/gif",
    "webp": "image/webp",
    "bmp": "image/bmp",
    "avif": "image/avif",
}
