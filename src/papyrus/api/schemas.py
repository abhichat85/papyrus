"""Request and response models for the HTTP API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ConvertResponse(BaseModel):
    markdown: str = Field(description="The converted document.")
    title: str | None = None
    format: str
    detected_via: str
    filename: str
    sha256: str
    word_count: int
    block_count: int
    assets: list[dict[str, Any]] = []
    warnings: list[str] = []
    duration_ms: int


class ChunkModel(BaseModel):
    id: str
    index: int
    text: str
    heading_path: list[str]
    pages: list[int]
    char_count: int
    token_estimate: int
    source: dict[str, Any]


class ChunkResponse(BaseModel):
    filename: str
    format: str
    title: str | None = None
    chunk_count: int
    total_tokens: int
    chunks: list[ChunkModel]
    warnings: list[str] = []
    duration_ms: int


class CompareResponse(BaseModel):
    filename: str
    format: str
    title: str | None = None
    baseline: str = Field(description="What a one-line text extraction returns.")
    markdown: str = Field(description="What Papyrus returns.")
    recovered: dict[str, int]
    headline: str
    warnings: list[str] = []
    duration_ms: int


class DetectResponse(BaseModel):
    filename: str
    format: str
    media_type: str
    extension: str
    confidence: float
    detected_via: str
    size_bytes: int
    supported: bool
    handled_by: str | None = None


class InspectResponse(DetectResponse):
    pages: int | None = Field(
        default=None, description="Page or slide count; null when not paged or unreadable."
    )
    billable_pages_estimate: int | None = Field(
        default=None,
        description=(
            "Pages a conversion would be billed for, each document stopped at the page or "
            "slide limit; null when not paged."
        ),
    )


class FormatFamily(BaseModel):
    """One row of the 1.0 format matrix (src/papyrus/formats.json)."""

    family: str
    status: str
    status_label: str
    formats: list[str]
    extensions: list[str]
    media_types: list[str]
    limits: str
    notes: str


class FormatsResponse(BaseModel):
    # The format ids this engine converts, with the parser that reads each.
    # Formats it recognises only to refuse (legacy Office, audio, video) are
    # in `families`, not here.
    count: int
    formats: dict[str, str]
    max_file_bytes: int
    version: str
    # Added in 1.0: the support matrix, as `papyrus formats` shows it.
    families: list[FormatFamily] = []
    statuses: dict[str, str] = {}


# Every `code` an error response may carry (spec E6; docs/errors.md).
ERROR_CODES = frozenset(
    {
        "bad_request",
        "not_found",
        "method_not_allowed",
        "unsupported_format",
        "parse_error",
        "file_too_large",
        "too_many_pages",
        "limit_exceeded",
        "unauthorized",
        "key_revoked",
        "rate_limited",
        "quota_exceeded",
        "busy",
        "timeout",
        "internal",
    }
)


class ErrorResponse(BaseModel):
    error: str
    code: str
    detail: str | None = None
    request_id: str


ResponseFormat = Literal["json", "markdown", "bundle"]
