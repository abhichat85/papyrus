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

__all__ = ["STATUSES", "Status", "status_descriptions", "support_matrix"]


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
