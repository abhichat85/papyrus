"""Parsers from other packages, via the `papyrus.parsers` entry-point group."""

from __future__ import annotations

import pytest

from papyrus import registry
from papyrus.parsers.base import BaseParser
from papyrus.parsers.pdf import PDFParser
from papyrus.parsers.text import TextParser
from papyrus.registry import default_registry, load_plugin_parsers


class ToyParser(BaseParser):
    formats = ("toy",)
    label = "Toy"

    def parse(self, data, filename, detection, options):  # pragma: no cover - never run
        raise NotImplementedError


class EagerParser(ToyParser):
    priority = 1  # tries to jump ahead of the built-ins


class FakeEP:
    def __init__(self, name, target=None, raises=None):
        self.name, self._target, self._raises = name, target, raises

    def load(self):
        if self._raises:
            raise self._raises("boom")
        return self._target


@pytest.fixture(autouse=True)
def _fresh_discovery():
    registry._discover_plugin_factories.cache_clear()
    yield
    registry._discover_plugin_factories.cache_clear()


def _patch(monkeypatch, *eps):
    monkeypatch.setattr(registry, "entry_points", lambda group: list(eps), raising=False)


def test_plugin_parser_is_registered_before_the_catch_all(monkeypatch):
    _patch(monkeypatch, FakeEP("toy", ToyParser))
    parsers = default_registry().parsers
    assert isinstance(parsers[-1], TextParser) and isinstance(parsers[-2], ToyParser)


def test_a_factory_works_too(monkeypatch):
    _patch(monkeypatch, FakeEP("toy", lambda: ToyParser()))
    assert any(isinstance(p, ToyParser) for p in default_registry().parsers)


def test_a_plugin_cannot_jump_ahead_of_the_built_ins(monkeypatch):
    _patch(monkeypatch, FakeEP("eager", EagerParser))
    parsers = default_registry().parsers
    kinds = [type(p) for p in parsers]
    assert kinds.index(EagerParser) > kinds.index(PDFParser)
    assert kinds[-1] is TextParser


def test_a_broken_plugin_is_skipped_with_a_warning(monkeypatch):
    _patch(monkeypatch, FakeEP("bad", raises=ImportError))
    with pytest.warns(UserWarning, match="skipped parser plugin bad"):
        assert default_registry().parsers  # built-ins intact


def test_a_plugin_that_is_not_a_parser_is_skipped(monkeypatch):
    _patch(monkeypatch, FakeEP("odd", dict), FakeEP("toy", ToyParser))
    with pytest.warns(UserWarning, match="skipped parser plugin odd"):
        loaded = load_plugin_parsers()
    assert [type(p) for p in loaded] == [ToyParser]


def test_no_plugins_leaves_the_built_ins_unchanged(monkeypatch):
    _patch(monkeypatch)
    assert isinstance(default_registry().parsers[-1], TextParser)
    assert load_plugin_parsers() == []


def test_discovery_runs_once_and_a_broken_plugin_warns_once(monkeypatch):
    scans = []

    def fake_entry_points(group):
        scans.append(group)
        return [FakeEP("bad", raises=ImportError), FakeEP("toy", ToyParser)]

    monkeypatch.setattr(registry, "entry_points", fake_entry_points, raising=False)
    with pytest.warns(UserWarning, match="skipped parser plugin bad") as record:
        first = default_registry()
        second = default_registry()
    assert len(scans) == 1
    assert len([w for w in record if "skipped parser plugin" in str(w.message)]) == 1
    toy1 = next(p for p in first.parsers if isinstance(p, ToyParser))
    toy2 = next(p for p in second.parsers if isinstance(p, ToyParser))
    assert toy1 is not toy2  # fresh instance per registry


def test_entry_points_itself_failing_degrades_to_no_plugins(monkeypatch):
    def boom(group):
        raise RuntimeError("metadata broken")

    monkeypatch.setattr(registry, "entry_points", boom, raising=False)
    with pytest.warns(UserWarning, match="could not read parser plugins"):
        parsers = default_registry().parsers
    assert isinstance(parsers[-1], TextParser) and any(isinstance(p, PDFParser) for p in parsers)


class StringPriorityParser(ToyParser):
    priority = "high"  # type: ignore[assignment]


class ExplodingSupportsParser(ToyParser):
    def supports(self, detection):
        raise RuntimeError("bad plugin")


def test_a_plugin_with_a_non_int_priority_is_skipped_with_a_warning(monkeypatch):
    _patch(monkeypatch, FakeEP("odd", StringPriorityParser), FakeEP("toy", ToyParser))
    with pytest.warns(UserWarning, match="skipped parser plugin odd"):
        parsers = default_registry().parsers
    kinds = [type(p) for p in parsers]
    assert StringPriorityParser not in kinds and ToyParser in kinds


def test_a_plugin_whose_supports_raises_is_skipped_once(monkeypatch):
    from papyrus.detect import Detection

    registry._SUPPORTS_WARNED.clear()
    _patch(monkeypatch, FakeEP("boom", ExplodingSupportsParser))
    reg = default_registry()
    detection = Detection(format="text", media_type="text/plain", extension="txt", via="test")
    with pytest.warns(UserWarning, match="ExplodingSupportsParser raised RuntimeError") as record:
        assert isinstance(reg.get(detection), TextParser)
        assert isinstance(reg.get(detection), TextParser)
    assert len([w for w in record if "supports()" in str(w.message)]) == 1
