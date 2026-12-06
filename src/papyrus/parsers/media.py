"""Audio and video: recognised and refused.

They are not in Papyrus 1.0 (see `formats.json`). Detection names them by
their magic bytes or extension so they fail with a clear next step instead
of being read as a binary file and dumped as stray characters.
"""

from __future__ import annotations

from papyrus.config import ConvertOptions
from papyrus.detect import Detection
from papyrus.errors import UnsupportedFormatError
from papyrus.ir import Document
from papyrus.parsers.base import BaseParser


class MediaParser(BaseParser):
    formats = ("audio", "video")
    label = "Audio and video (not in 1.0)"
    priority = 56

    def parse(self, data: bytes, filename: str, detection: Detection, options: ConvertOptions) -> Document:
        raise UnsupportedFormatError(
            f"Audio and video are not supported in Papyrus 1.0 ('{filename}' is {detection.media_type}). "
            "Transcribe it first (with Whisper, for example) and convert the transcript."
        )
