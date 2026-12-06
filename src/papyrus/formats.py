"""The format support matrix: what Papyrus 1.0 claims, as data.

`formats.json` is the single source for the claim. The site's /formats
page and the README table are built from it, and
`tests/test_formats_matrix.py` checks it against the parser registry and
the fixtures, so the claim can't drift from what is tested.
"""

from __future__ import annotations

import copy
import json
from functools import cache
from importlib import resources
from typing import Any, Literal

Status = Literal["supported", "local_only", "detected_only", "not_supported"]
STATUSES: tuple[str, ...] = ("supported", "local_only", "detected_only", "not_supported")

STATUS_LABELS: dict[str, str] = {
    "supported": "Supported",
    "local_only": "Local only, with OCR",
    "detected_only": "Detected, not converted",
    "not_supported": "Not in 1.0",
}

# Registry ids that are internal: the catch-all text parser also answers for
# these, and they are not formats anyone can rely on.
_INTERNAL = frozenset({"binary", "unknown"})

__all__ = [
    "STATUSES",
    "STATUS_LABELS",
    "Status",
    "listing",
    "plugin_formats",
    "status_descriptions",
    "support_matrix",
]


@cache
def _load() -> dict[str, Any]:
    text = resources.files("papyrus").joinpath("formats.json").read_text(encoding="utf-8")
    return json.loads(text)


def support_matrix() -> list[dict[str, Any]]:
    """One entry per format family, in display order.

    Each entry has `family`, `formats` (registry format ids), `status`,
    `extensions`, `media_types`, `limits`, `notes` and `fixtures` (paths
    relative to `tests/fixtures/`). The list is a fresh copy; callers may
    change it freely.
    """
    return copy.deepcopy(_load()["families"])


def status_descriptions() -> dict[str, str]:
    """What each status means, in words fit for a user."""
    return dict(_load()["statuses"])


def _refused() -> set[str]:
    return {
        fmt
        for e in _load()["families"]
        if e["status"] in ("detected_only", "not_supported")
        for fmt in e["formats"]
    }


def listing(registered: dict[str, str]) -> dict[str, Any]:
    """The format list every surface shows: `papyrus formats`, the MCP
    `list_supported_formats` tool and `GET /v1/formats`.

    `registered` is the registry's format id → parser label. The result has
    `formats` (the ids this install converts, with their labels: plugins
    included, refused and internal ids left out), `families` (the 1.0 matrix,
    each with a `status_label`, without the test fixtures) and `statuses`.
    """
    refused = _refused()
    formats = {f: label for f, label in registered.items() if f not in refused and f not in _INTERNAL}
    families = []
    for e in support_matrix():
        e.pop("fixtures", None)
        e["status_label"] = STATUS_LABELS[e["status"]]
        families.append(e)
    return {"formats": formats, "families": families, "statuses": status_descriptions()}


def plugin_formats(registered: dict[str, str]) -> dict[str, str]:
    """Registry formats the 1.0 matrix does not list: added by parser plugins."""
    listed = {f for e in _load()["families"] for f in e["formats"]} | _INTERNAL
    return {f: label for f, label in registered.items() if f not in listed}
