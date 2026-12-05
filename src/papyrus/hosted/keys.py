"""Papyrus Dev API keys.

A key is ``pap_live_`` followed by 32 random bytes written in base62
(``0-9A-Za-z``, most significant digit first), left-padded with ``0`` to
exactly 43 characters. Only :func:`hash_key` (sha256 hex of the UTF-8 key)
and :func:`display_prefix` (the first 13 characters) are ever stored.
``tests/hosted/key_vectors.json`` pins the encoding for the web side.
"""

from __future__ import annotations

import hashlib
import re
import secrets
from collections.abc import Mapping

PREFIX = "pap_live_"
ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
RANDOM_BYTES = 32
BODY_LENGTH = 43  # 62**43 > 2**256 > 62**42
DISPLAY_PREFIX_LENGTH = 13
HEADER = "x-papyrus-key"
_WELL_FORMED = re.compile(rf"{PREFIX}[0-9A-Za-z]{{{BODY_LENGTH}}}")


def key_from_bytes(raw: bytes) -> str:
    """The key for 32 given bytes. :func:`new_key` feeds it random ones."""
    if len(raw) != RANDOM_BYTES:
        raise ValueError(f"a key is made from {RANDOM_BYTES} bytes, not {len(raw)}")
    n = int.from_bytes(raw, "big")
    digits = []
    while n:
        n, rem = divmod(n, 62)
        digits.append(ALPHABET[rem])
    return PREFIX + "".join(reversed(digits)).rjust(BODY_LENGTH, "0")


def new_key() -> str:
    """A fresh key. Show it once; store only its hash and display prefix."""
    return key_from_bytes(secrets.token_bytes(RANDOM_BYTES))


def hash_key(key: str) -> str:
    """sha256 hex of the UTF-8 key: the only form of the key the database holds."""
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def display_prefix(key: str) -> str:
    """The first 13 characters (``pap_live_`` + 4), safe to show and to log."""
    return key[:DISPLAY_PREFIX_LENGTH]


def is_well_formed(key: str) -> bool:
    """``pap_live_`` + exactly 43 base62 characters. Anything else cannot be a
    key, so it is refused without a database lookup or a cache entry."""
    return _WELL_FORMED.fullmatch(key) is not None


def _header(headers: Mapping[str, str], name: str) -> str | None:
    value = headers.get(name)
    if value is not None:
        return value
    for k, v in headers.items():
        if k.lower() == name:
            return v
    return None


def read_key(headers: Mapping[str, str]) -> str | None:
    """The key from ``Authorization: Bearer <key>``, else from ``x-papyrus-key``.

    Header names are matched case-insensitively. A missing, empty or
    non-Bearer ``Authorization`` header falls through to ``x-papyrus-key``.
    """
    auth = _header(headers, "authorization")
    if auth:
        scheme, _, token = auth.strip().partition(" ")
        if scheme.lower() == "bearer" and token.strip():
            return token.strip()
    value = _header(headers, HEADER)
    if value and value.strip():
        return value.strip()
    return None
