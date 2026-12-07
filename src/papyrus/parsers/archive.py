"""ZIP archives — converted member by member, recursively.

This is where "universal" gets tested: an archive is untrusted input that
expands. Every guard in `Limits` applies here — member count, uncompressed
total, compression ratio (the zip-bomb signal), path traversal, and
recursion depth.
"""

from __future__ import annotations

import zipfile
from contextvars import ContextVar
from io import BytesIO
from typing import Any

from papyrus.config import ConvertOptions
from papyrus.detect import Detection, detect
from papyrus.errors import LimitExceededError, PapyrusError, ParseError
from papyrus.ir import Asset, Document, heading, key_values, paragraph, rule
from papyrus.parsers.base import BaseParser
from papyrus.utils.deadline import expired, mark_stopped
from papyrus.utils.files import human_bytes
from papyrus.utils.text import title_from_filename

_IGNORE_PREFIXES = ("__MACOSX/", ".git/", "node_modules/", ".venv/")
_IGNORE_NAMES = (".DS_Store", "Thumbs.db", ".gitignore")

# How many archives enclose the one being parsed. A nested archive is
# parsed through the registry like any other member, so the depth travels
# in a context variable rather than through the parser signature.
_DEPTH: ContextVar[int] = ContextVar("papyrus_archive_depth", default=0)

# Bytes inflated so far by this archive and every archive inside it. The
# up-front check sees only one archive's own total, so without a shared
# tally each nested archive could inflate a full `max_archive_bytes` of
# its own. The outermost archive opens the tally; nested ones add to it.
_INFLATED: ContextVar[list[int] | None] = ContextVar("papyrus_archive_inflated", default=None)


class ArchiveParser(BaseParser):
    formats = ("zip",)
    label = "ZIP archive"
    priority = 70

    def parse(self, data: bytes, filename: str, detection: Detection, options: ConvertOptions) -> Document:
        doc = self.new_document(data, filename, detection)
        doc.title = title_from_filename(filename)

        try:
            archive = zipfile.ZipFile(BytesIO(data))
        except Exception as exc:
            raise ParseError(f"Could not open archive: {exc}") from exc

        limits = options.limits
        depth = _DEPTH.get()
        if depth >= limits.max_recursion_depth:
            raise LimitExceededError(f"Archive nesting deeper than {limits.max_recursion_depth}.")

        inflated = _INFLATED.get()
        token = None
        if inflated is None:
            inflated = [0]
            token = _INFLATED.set(inflated)
        try:
            return self._parse_members(archive, doc, options, depth, inflated)
        finally:
            if token is not None:
                _INFLATED.reset(token)

    def _parse_members(
        self,
        archive: zipfile.ZipFile,
        doc: Document,
        options: ConvertOptions,
        depth: int,
        inflated: list[int],
    ) -> Document:
        limits = options.limits
        with archive:
            members = [m for m in archive.infolist() if _wanted(m)]
            total_uncompressed = sum(m.file_size for m in members)
            compressed = sum(m.compress_size for m in members) or 1

            if total_uncompressed > limits.max_archive_bytes:
                raise LimitExceededError(
                    f"Archive expands to {human_bytes(total_uncompressed)}, over the "
                    f"{human_bytes(limits.max_archive_bytes)} ceiling."
                )
            if total_uncompressed / compressed > limits.max_archive_ratio:
                raise LimitExceededError(
                    f"Compression ratio {total_uncompressed // compressed}:1 exceeds the "
                    f"{limits.max_archive_ratio}:1 limit — refusing a likely zip bomb."
                )
            if len(members) > limits.max_archive_members:
                doc.warn(
                    f"Archive has {len(members)} files; converting the first {limits.max_archive_members}."
                )
                members = members[: limits.max_archive_members]

            doc.add(
                key_values(
                    {
                        "Files": str(len(members)),
                        "Uncompressed": human_bytes(total_uncompressed),
                    }
                )
            )
            doc.metadata["members"] = len(members)

            from papyrus.registry import default_registry

            registry = default_registry()
            converted = 0
            truncated = False
            # Per-document counts, flattened through nested archives, so the
            # archive's pages and billable pages add up across every level.
            counts: list[dict[str, Any]] = []

            for index, member in enumerate(members):
                if index and expired():
                    doc.warn(
                        f"Converted the first {index} of {len(members)} files; "
                        f"the time limit of {limits.max_seconds} s was reached."
                    )
                    mark_stopped()
                    break
                name = member.filename
                # A member is a file: it gets the same ceiling as an upload.
                # Measured before this guard, a 3.4 MB archive (random
                # padding keeps its overall ratio low) inflated one 190 MB
                # text member and peaked at 2.5 GB of memory converting it.
                if member.file_size > limits.max_file_bytes:
                    doc.add(rule())
                    doc.add(heading(name, 2, member=name))
                    message = (
                        f"expands to {human_bytes(member.file_size)}, over the "
                        f"{human_bytes(limits.max_file_bytes)} per-file limit"
                    )
                    doc.add(paragraph(f"*Skipped: {message}.*"))
                    doc.warn(f"'{name}': {message}.")
                    continue
                if inflated[0] + member.file_size > limits.max_archive_bytes:
                    doc.warn(
                        f"Converted the first {index} of {len(members)} files; together they reach the "
                        f"{human_bytes(limits.max_archive_bytes)} expansion ceiling."
                    )
                    break
                inflated[0] += member.file_size
                try:
                    payload = archive.read(member)
                except Exception as exc:
                    doc.warn(f"Could not read '{name}': {exc}")
                    continue

                doc.add(rule())
                doc.add(heading(name, 2, member=name))

                child_detection = detect(name, payload)
                unread = child_detection.format in ("binary", "audio", "video")
                if unread or (child_detection.format == "image" and not options.ocr):
                    doc.add(
                        paragraph(
                            f"*Binary member — {child_detection.media_type}, "
                            f"{human_bytes(len(payload))}. Not converted.*"
                        )
                    )
                    continue
                token = _DEPTH.set(depth + 1)
                try:
                    parser = registry.get(child_detection)
                    child = parser.parse(payload, name, child_detection, options)
                except PapyrusError as exc:
                    doc.add(paragraph(f"*Skipped: {exc}*"))
                    doc.warn(f"'{name}': {exc}")
                    continue
                except Exception as exc:
                    doc.add(paragraph(f"*Skipped: unexpected error — {exc}*"))
                    doc.warn(f"'{name}': {exc}")
                    continue
                finally:
                    _DEPTH.reset(token)

                converted += 1
                if child.metadata.get("truncated"):
                    truncated = True
                counts.extend(_member_counts(child, name))
                doc.extend(_demote(child, name, by=2))
                for warning in child.warnings:
                    doc.warn(f"'{name}': {warning}")
                doc.assets.extend(_rename_assets(child.assets, len(doc.assets)))

            doc.metadata["converted"] = converted
            if truncated:
                doc.metadata["truncated"] = True
            doc.metadata["pages"] = sum(c["pages"] or 0 for c in counts)
            doc.metadata["slides"] = sum(c["slides"] or 0 for c in counts)
            doc.metadata["member_counts"] = counts
            if not converted:
                doc.warn("No archive member could be converted.")
        return doc


def _escapes(name: str) -> bool:
    """Would this member name point outside the archive on any platform?

    Windows reads `\\` as a separator, so `..\\..\\win.ini` and
    `a/..\\..\\b` climb just like `../..`. A drive letter (`C:`), a UNC or
    rooted path, and a NUL (which truncates the name in C) are refused too.
    Papyrus never writes members to disk, but the names reach the output
    and any tool that extracts by them.
    """
    if "\x00" in name:
        return True
    normalised = name.replace("\\", "/")
    if normalised.startswith("/") or (len(normalised) >= 2 and normalised[1] == ":"):
        return True
    return ".." in normalised.split("/")


def _wanted(member: zipfile.ZipInfo) -> bool:
    """The archive parser's member filter; `pages.py` counts with the same one."""
    name = member.filename
    if member.is_dir():
        return False
    if _escapes(name):
        return False  # path traversal
    if any(name.startswith(p) for p in _IGNORE_PREFIXES):
        return False
    return name.rsplit("/", 1)[-1] not in _IGNORE_NAMES


def _member_counts(child: Document, name: str) -> list[dict[str, Any]]:
    """One entry per converted document; a nested archive contributes its own
    entries, named by their path through it."""
    nested = child.metadata.get("member_counts")
    if isinstance(nested, list):
        return [{**entry, "name": f"{name}/{entry['name']}"} for entry in nested]

    def count(key: str) -> int | None:
        value = child.metadata.get(key)
        return value if isinstance(value, int) and not isinstance(value, bool) else None

    return [{"name": name, "pages": count("pages"), "slides": count("slides"), "words": child.word_count}]


def _demote(child: Document, member: str, by: int) -> list:
    """Push a member's headings below the archive's own heading for it.

    The member's filename is already a heading, so a title derived from
    that same filename is dropped rather than repeated.
    """
    blocks = []
    derived = title_from_filename(member)
    if child.title and child.title != derived and not child.metadata.get("passthrough"):
        blocks.append(heading(child.title, min(6, 1 + by)))
    for block in child.blocks:
        if block.type == "heading" and block.level is not None:
            block.level = min(6, block.level + by)
        elif block.type == "raw":
            block.content = _demote_markdown(str(block.content), by)
        blocks.append(block)
    return blocks


def _demote_markdown(text: str, by: int) -> str:
    """Add `by` levels to every ATX heading outside a fenced code block."""
    out: list[str] = []
    in_fence = False
    for line in text.split("\n"):
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
        elif not in_fence and stripped.startswith("#"):
            hashes = len(stripped) - len(stripped.lstrip("#"))
            if 1 <= hashes <= 6 and stripped[hashes : hashes + 1] in (" ", ""):
                line = "#" * min(6, hashes + by) + stripped[hashes:]
        out.append(line)
    return "\n".join(out)


def _rename_assets(assets: list[Asset], offset: int) -> list[Asset]:
    out: list[Asset] = []
    for index, asset in enumerate(assets, offset + 1):
        asset_id = f"img-{index:03d}"
        out.append(Asset(asset_id, f"{asset_id}-{asset.filename}", asset.media_type, asset.data))
    return out
