"""Format detection must not trust the filename."""

from __future__ import annotations

import pytest

from papyrus.detect import detect


def test_magic_bytes_beat_a_lying_extension(fixtures):
    """A PDF renamed to .docx is still a PDF."""
    data = (fixtures / "sample.pdf").read_bytes()
    result = detect("invoice.docx", data)
    assert result.format == "pdf"
    assert result.via == "magic"
    assert result.confidence == 1.0


def test_ooxml_containers_are_disambiguated_by_contents(fixtures):
    for name, expected in (("sample.docx", "docx"), ("sample.pptx", "pptx"), ("sample.xlsx", "xlsx")):
        data = (fixtures / name).read_bytes()
        # Strip the extension entirely — only the zip members can decide.
        assert detect("upload", data).format == expected


def test_plain_zip_is_not_mistaken_for_office(fixtures):
    assert detect("bundle.zip", (fixtures / "sample.zip").read_bytes()).format == "zip"


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("notes.md", "markdown"),
        ("data.csv", "csv"),
        ("data.tsv", "tsv"),
        ("app.py", "code"),
        ("Dockerfile", "code"),
        ("config.yaml", "code"),
        ("page.html", "html"),
        ("log.txt", "text"),
    ],
)
def test_text_formats_resolve_by_name(name, expected):
    assert detect(name, b"hello world\n").format == expected


def test_content_shape_rescues_an_unknown_extension():
    assert detect("payload.bin", b'{"a": 1}').format == "json"
    assert detect("payload.bin", b"<!DOCTYPE html><html>").format == "html"


def test_binary_is_recognised_as_binary():
    assert detect("mystery.dat", b"\x00\x01\x02\x03" * 40).format == "binary"


def test_legacy_office_is_identified_not_guessed():
    ole2 = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 100
    assert detect("old.doc", ole2).format == "ole2"


# Audio and video are not in 1.0: they are recognised so they can be refused,
# by their magic bytes first and their extension when the bytes say nothing.
AV_MAGIC = [
    ("song.bin", b"ID3\x04\x00\x00\x00\x00\x00\x00" + bytes(64), "audio", "audio/mpeg"),
    ("song.bin", b"\xff\xfb\x90\x64" + bytes(64), "audio", "audio/mpeg"),
    ("clip.bin", b"\xff\xf1\x50\x80\x02\x1f\xfc" + bytes(64), "audio", "audio/aac"),
    ("voice.bin", b"RIFF\x24\x00\x00\x00WAVEfmt " + bytes(64), "audio", "audio/wav"),
    ("track.bin", b"fLaC\x00\x00\x00\x22" + bytes(64), "audio", "audio/flac"),
    ("track.bin", b"OggS\x00\x02" + bytes(22) + b"\x01vorbis" + bytes(32), "audio", "audio/ogg"),
    ("memo.bin", b"OggS\x00\x02" + bytes(22) + b"OpusHead" + bytes(32), "audio", "audio/opus"),
    ("memo.bin", b"\x00\x00\x00\x20ftypM4A \x00\x00\x00\x00" + bytes(64), "audio", "audio/mp4"),
    ("movie.bin", b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00" + bytes(64), "video", "video/mp4"),
    ("movie.bin", b"\x00\x00\x00\x14ftypqt  \x00\x00\x00\x00" + bytes(64), "video", "video/quicktime"),
    (
        "movie.bin",
        b"\x1a\x45\xdf\xa3\x9f\x42\x86\x81\x01\x42\x82\x88matroska" + bytes(64),
        "video",
        "video/x-matroska",
    ),
    ("movie.bin", b"\x1a\x45\xdf\xa3\x9f\x42\x86\x81\x01\x42\x82\x84webm" + bytes(64), "video", "video/webm"),
    ("movie.bin", b"RIFF\x24\x00\x00\x00AVI LIST" + bytes(64), "video", "video/x-msvideo"),
]


@pytest.mark.parametrize(("name", "data", "fmt", "media"), AV_MAGIC)
def test_audio_and_video_are_recognised_by_their_bytes(name, data, fmt, media):
    result = detect(name, data)
    assert (result.format, result.media_type, result.via) == (fmt, media, "magic")


@pytest.mark.parametrize(
    ("ext", "fmt"),
    [(e, "audio") for e in (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus")]
    + [(e, "video") for e in (".mp4", ".mov", ".mkv", ".webm", ".avi")],
)
def test_audio_and_video_are_recognised_by_their_extension(ext, fmt):
    assert detect(f"file{ext}", b"no magic here at all").format == fmt


def test_a_utf16_text_file_is_not_mistaken_for_mp3():
    data = "﻿hello world".encode("utf-16-le")
    data = b"\xff\xfe" + data[2:] if not data.startswith(b"\xff\xfe") else data
    assert detect("notes.txt", data).format == "text"
