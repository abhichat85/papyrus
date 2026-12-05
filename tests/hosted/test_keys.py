"""API key format, hashing, display prefix and header parsing."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from papyrus.hosted import keys

KEY_RE = re.compile(r"^pap_live_[0-9A-Za-z]{43}$")
VECTORS = Path(__file__).with_name("key_vectors.json")

# The fixed inputs behind key_vectors.json: smallest value (all padding),
# largest value (no padding), and a leading zero byte.
VECTOR_INPUTS = [bytes(32), b"\xff" * 32, bytes(range(32))]


def test_new_key_format():
    key = keys.new_key()
    assert KEY_RE.match(key), key
    assert len(key) == 52


def test_new_keys_are_unique():
    made = {keys.new_key() for _ in range(1000)}
    assert len(made) == 1000
    assert all(KEY_RE.match(k) for k in made)


def test_key_from_bytes_pads_and_encodes():
    assert keys.key_from_bytes(bytes(32)) == "pap_live_" + "0" * 43
    assert keys.key_from_bytes(bytes(31) + b"\x3d") == "pap_live_" + "0" * 42 + "z"
    assert keys.key_from_bytes(bytes(31) + b"\x3e") == "pap_live_" + "0" * 41 + "10"
    assert KEY_RE.match(keys.key_from_bytes(b"\xff" * 32))
    with pytest.raises(ValueError):
        keys.key_from_bytes(bytes(16))


def test_hash_and_prefix():
    key = "pap_live_" + "0" * 43
    assert keys.hash_key(key) == hashlib.sha256(key.encode("utf-8")).hexdigest()
    assert keys.display_prefix(key) == "pap_live_0000"
    assert len(keys.display_prefix(keys.new_key())) == 13


def test_vectors_file_matches_the_fixed_inputs():
    vectors = json.loads(VECTORS.read_text())
    assert len(vectors) == 3
    for raw, vector in zip(VECTOR_INPUTS, vectors, strict=True):
        key = keys.key_from_bytes(raw)
        assert vector == {
            "bytes_hex": raw.hex(),
            "key": key,
            "sha256": keys.hash_key(key),
            "prefix": keys.display_prefix(key),
        }
        assert KEY_RE.match(vector["key"])
        assert vector["sha256"] == hashlib.sha256(vector["key"].encode()).hexdigest()
        assert vector["prefix"] == vector["key"][:13]


def test_read_key_bearer_first():
    assert (
        keys.read_key({"Authorization": "Bearer pap_live_a", "x-papyrus-key": "pap_live_b"}) == "pap_live_a"
    )


def test_read_key_header_fallback_and_case():
    assert keys.read_key({"X-Papyrus-Key": "pap_live_b"}) == "pap_live_b"
    assert keys.read_key({"authorization": "bearer  pap_live_a "}) == "pap_live_a"
    # A non-Bearer Authorization header does not hide x-papyrus-key.
    assert (
        keys.read_key({"Authorization": "Basic Zm9vOmJhcg==", "x-papyrus-key": "pap_live_b"}) == "pap_live_b"
    )
    assert keys.read_key({"Authorization": "Bearer ", "x-papyrus-key": "pap_live_b"}) == "pap_live_b"


def test_read_key_missing():
    assert keys.read_key({}) is None
    assert keys.read_key({"Authorization": "Basic Zm9vOmJhcg=="}) is None
    assert keys.read_key({"x-papyrus-key": "   "}) is None


def test_read_key_works_with_starlette_headers():
    starlette = pytest.importorskip("starlette.datastructures")
    headers = starlette.Headers(
        raw=[(b"x-papyrus-key", b"pap_live_b"), (b"authorization", b"Bearer pap_live_a")]
    )
    assert keys.read_key(headers) == "pap_live_a"


def test_import_does_not_load_a_database_driver():
    code = "import sys, papyrus.hosted; print('psycopg' in sys.modules)"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"
