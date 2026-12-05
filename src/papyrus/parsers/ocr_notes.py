"""Shared OCR wording, so every parser says the same thing to every reader.

The text is read in four places: the CLI, the MCP tools, a self-hosted
`papyrus serve`, and the hosted services. The hosted services cannot run
OCR, so each message says where OCR does run.
"""

from __future__ import annotations

RUN_LOCALLY = (
    "Run locally with OCR (Papyrus Core: CLI `--ocr`, MCP `ocr=true`, "
    "or `ocr` on your own `papyrus serve`); the hosted services do not run OCR."
)

UNAVAILABLE = (
    "OCR needs `papyrus-engine[ocr]` and the Tesseract program, and runs only "
    "in Papyrus Core on your machine, not on Papyrus Cloud or Papyrus Dev."
)


def tesseract_missing(exc: BaseException) -> bool:
    """True when `exc` means the Tesseract program is not installed."""
    return type(exc).__name__ == "TesseractNotFoundError"
