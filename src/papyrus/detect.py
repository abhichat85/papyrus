"""Format detection.

A filename is a hint, never evidence. Papyrus sniffs magic bytes first and
only falls back to the extension when the content is ambiguous (which is
the normal case for text formats). OOXML and EPUB are all ZIP containers,
so those are disambiguated by looking at the member names.
"""

from __future__ import annotations

import zipfile
from dataclasses import dataclass
from io import BytesIO
from pathlib import PurePosixPath

# ── format id → (media type, extensions) ─────────────────────────────
FORMATS: dict[str, tuple[str, tuple[str, ...]]] = {
    "pdf": ("application/pdf", (".pdf",)),
    "docx": (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        (".docx", ".docm"),
    ),
    "pptx": (
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        (".pptx", ".pptm"),
    ),
    "xlsx": (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        (".xlsx", ".xlsm"),
    ),
    "epub": ("application/epub+zip", (".epub",)),
    "zip": ("application/zip", (".zip",)),
    "html": ("text/html", (".html", ".htm", ".xhtml")),
    "xml": ("application/xml", (".xml", ".rss", ".atom", ".svg")),
    "json": ("application/json", (".json",)),
    "jsonl": ("application/x-ndjson", (".jsonl", ".ndjson")),
    "csv": ("text/csv", (".csv",)),
    "tsv": ("text/tab-separated-values", (".tsv", ".tab")),
    "ipynb": ("application/x-ipynb+json", (".ipynb",)),
    "eml": ("message/rfc822", (".eml",)),
    "rtf": ("application/rtf", (".rtf",)),
    "markdown": ("text/markdown", (".md", ".markdown", ".mdx")),
    "image": (
        "image/*",
        (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp"),
    ),
    # Not in 1.0: recognised (by magic first, then extension) only so they
    # can be refused with a clear error instead of read as stray characters.
    "audio": ("audio/*", (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus")),
    "video": ("video/*", (".mp4", ".mov", ".mkv", ".webm", ".avi")),
    "code": ("text/plain", ()),  # extensions come from CODE_LANGS
    "text": ("text/plain", (".txt", ".text", ".log", ".rst", ".srt", ".vtt")),
}

# extension → fenced-code language label
CODE_LANGS: dict[str, str] = {
    ".py": "python",
    ".pyi": "python",
    ".js": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".jsx": "jsx",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".go": "go",
    ".rs": "rust",
    ".rb": "ruby",
    ".php": "php",
    ".java": "java",
    ".kt": "kotlin",
    ".swift": "swift",
    ".c": "c",
    ".h": "c",
    ".cc": "cpp",
    ".cpp": "cpp",
    ".hpp": "cpp",
    ".cs": "csharp",
    ".sh": "bash",
    ".bash": "bash",
    ".zsh": "bash",
    ".fish": "fish",
    ".ps1": "powershell",
    ".sql": "sql",
    ".r": "r",
    ".jl": "julia",
    ".lua": "lua",
    ".pl": "perl",
    ".scala": "scala",
    ".dart": "dart",
    ".ex": "elixir",
    ".exs": "elixir",
    ".erl": "erlang",
    ".hs": "haskell",
    ".clj": "clojure",
    ".vim": "vim",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".toml": "toml",
    ".ini": "ini",
    ".cfg": "ini",
    ".env": "dotenv",
    ".dockerfile": "dockerfile",
    ".tf": "hcl",
    ".hcl": "hcl",
    ".graphql": "graphql",
    ".gql": "graphql",
    ".proto": "protobuf",
    ".css": "css",
    ".scss": "scss",
    ".less": "less",
    ".vue": "vue",
    ".svelte": "svelte",
    ".make": "makefile",
    ".gradle": "groovy",
}

IMAGE_MEDIA: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
    ".webp": "image/webp",
}

AV_MEDIA: dict[str, str] = {
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".aac": "audio/aac",
    ".flac": "audio/flac",
    ".ogg": "audio/ogg",
    ".opus": "audio/opus",
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
    ".mkv": "video/x-matroska",
    ".webm": "video/webm",
    ".avi": "video/x-msvideo",
}

# Filenames with no extension that we still recognise as code/config
BARE_FILENAMES: dict[str, str] = {
    "dockerfile": "dockerfile",
    "makefile": "makefile",
    "justfile": "just",
    "procfile": "yaml",
    "gemfile": "ruby",
    "rakefile": "ruby",
    "brewfile": "ruby",
    "cmakelists.txt": "cmake",
}


@dataclass
class Detection:
    format: str
    media_type: str
    extension: str
    lang: str = ""
    confidence: float = 0.5
    via: str = "extension"

    @property
    def is_text(self) -> bool:
        return self.format in {"text", "code", "markdown", "csv", "tsv", "json", "jsonl", "xml", "html"}


def detect(filename: str, data: bytes) -> Detection:
    """Identify a file from its bytes, using the name only to break ties."""
    ext = _ext(filename)
    magic = _by_magic(data, ext)
    if magic is not None:
        return magic
    return _by_name(filename, ext, data)


# ── magic-byte layer ─────────────────────────────────────────────────


def _by_magic(data: bytes, ext: str) -> Detection | None:
    head = data[:16]

    if head.startswith(b"%PDF-"):
        return Detection("pdf", FORMATS["pdf"][0], ".pdf", confidence=1.0, via="magic")
    if head.startswith(b"{\\rtf"):
        return Detection("rtf", FORMATS["rtf"][0], ".rtf", confidence=1.0, via="magic")

    for sig, extension in (
        (b"\x89PNG\r\n\x1a\n", ".png"),
        (b"\xff\xd8\xff", ".jpg"),
        (b"GIF87a", ".gif"),
        (b"GIF89a", ".gif"),
        (b"BM", ".bmp"),
    ):
        if head.startswith(sig):
            return Detection("image", IMAGE_MEDIA[extension], extension, confidence=1.0, via="magic")
    if head[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return Detection("image", "image/webp", ".webp", confidence=1.0, via="magic")
    if head[:4] in (b"II*\x00", b"MM\x00*"):
        return Detection("image", "image/tiff", ".tiff", confidence=1.0, via="magic")

    av = _sniff_av(data)
    if av is not None:
        return av

    # Legacy OLE2 (.doc/.xls/.ppt) — recognised so we can fail with a
    # useful message rather than a mystery.
    if head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return Detection("ole2", "application/x-ole-storage", ext or ".doc", confidence=1.0, via="magic")

    if head.startswith(b"PK\x03\x04") or head.startswith(b"PK\x05\x06"):
        return _sniff_zip(data, ext)

    return None


# MPEG audio frame sync for Layer III (MPEG-1, 2 and 2.5, with and without
# CRC) and AAC ADTS. Listed rather than masked, so a UTF-16 byte-order mark
# (FF FE) is never read as an MP3.
_MPEG_SYNC = frozenset({0xFB, 0xFA, 0xF3, 0xF2, 0xE3, 0xE2})
_ADTS_SYNC = frozenset({0xF1, 0xF9})
# ISO base media brands that are pictures, not audio or video.
_STILL_BRANDS = (b"heic", b"heix", b"heim", b"heis", b"mif1", b"msf1", b"avif", b"avis")


def _av(ext: str, media: str) -> Detection:
    fmt = "audio" if media.startswith("audio/") else "video"
    return Detection(fmt, media, ext, confidence=0.95, via="magic")


def _sniff_av(data: bytes) -> Detection | None:
    """Audio and video containers, so they are refused rather than misread."""
    head = data[:64]
    if head.startswith(b"ID3"):
        return _av(".mp3", "audio/mpeg")
    if len(head) >= 3 and head[0] == 0xFF and (head[2] >> 4) != 0x0F:
        if head[1] in _MPEG_SYNC:
            return _av(".mp3", "audio/mpeg")
        if head[1] in _ADTS_SYNC:
            return _av(".aac", "audio/aac")
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return _av(".wav", "audio/wav")
    if head[:4] == b"RIFF" and head[8:12] == b"AVI ":
        return _av(".avi", "video/x-msvideo")
    if head.startswith(b"fLaC"):
        return _av(".flac", "audio/flac")
    if head.startswith(b"OggS"):
        if b"OpusHead" in head:
            return _av(".opus", "audio/opus")
        return _av(".ogg", "audio/ogg")
    if head[4:8] == b"ftyp":
        brand = head[8:12]
        if brand in _STILL_BRANDS:
            return None
        if brand in (b"M4A ", b"M4B ", b"M4P "):
            return _av(".m4a", "audio/mp4")
        if brand == b"qt  ":
            return _av(".mov", "video/quicktime")
        return _av(".mp4", "video/mp4")
    if head.startswith(b"\x1a\x45\xdf\xa3"):  # EBML: Matroska or WebM
        if b"webm" in head:
            return _av(".webm", "video/webm")
        return _av(".mkv", "video/x-matroska")
    return None


def _sniff_zip(data: bytes, ext: str) -> Detection:
    """OOXML, EPUB and plain ZIP all start with PK. Look inside to decide."""
    try:
        with zipfile.ZipFile(BytesIO(data)) as zf:
            names = set(zf.namelist()[:400])
    except Exception:
        return Detection("zip", FORMATS["zip"][0], ".zip", confidence=0.4, via="magic")

    if "word/document.xml" in names:
        return Detection("docx", FORMATS["docx"][0], ".docx", confidence=1.0, via="magic")
    if any(n.startswith("ppt/slides/") for n in names) or "ppt/presentation.xml" in names:
        return Detection("pptx", FORMATS["pptx"][0], ".pptx", confidence=1.0, via="magic")
    if "xl/workbook.xml" in names:
        return Detection("xlsx", FORMATS["xlsx"][0], ".xlsx", confidence=1.0, via="magic")
    if "mimetype" in names or any(n.endswith(".opf") for n in names):
        return Detection("epub", FORMATS["epub"][0], ".epub", confidence=0.95, via="magic")
    return Detection("zip", FORMATS["zip"][0], ".zip", confidence=0.9, via="magic")


# ── name + content-shape layer ───────────────────────────────────────


def _by_name(filename: str, ext: str, data: bytes) -> Detection:
    base = PurePosixPath(filename).name.lower()

    if ext in CODE_LANGS:
        return Detection("code", "text/plain", ext, lang=CODE_LANGS[ext], confidence=0.9)
    if base in BARE_FILENAMES:
        return Detection("code", "text/plain", ext or "", lang=BARE_FILENAMES[base], confidence=0.9)

    for fmt, (media, exts) in FORMATS.items():
        if ext and ext in exts:
            lang = CODE_LANGS.get(ext, "")
            media = IMAGE_MEDIA.get(ext) or AV_MEDIA.get(ext) or media
            return Detection(fmt, media, ext, lang=lang, confidence=0.85)

    # Unknown extension: guess from the content shape.
    sample = data[:4096]
    if b"\x00" in sample:
        return Detection("binary", "application/octet-stream", ext, confidence=0.3)

    stripped = sample.lstrip()
    if stripped[:1] in (b"{", b"["):
        return Detection("json", FORMATS["json"][0], ext or ".json", confidence=0.5, via="content")
    lowered = stripped[:512].lower()
    if lowered.startswith(b"<!doctype html") or lowered.startswith(b"<html"):
        return Detection("html", FORMATS["html"][0], ext or ".html", confidence=0.8, via="content")
    if stripped.startswith(b"<?xml"):
        return Detection("xml", FORMATS["xml"][0], ext or ".xml", confidence=0.7, via="content")

    return Detection("text", "text/plain", ext, confidence=0.3, via="fallback")


def _ext(filename: str) -> str:
    suffix = PurePosixPath(filename).suffix.lower()
    return suffix if suffix else ""
