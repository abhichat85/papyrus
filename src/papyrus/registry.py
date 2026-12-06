"""Parser registry.

Adding a format is: write a parser, list it here. Nothing else in the
engine changes.
"""

from __future__ import annotations

import warnings
from collections.abc import Callable
from functools import lru_cache
from importlib.metadata import entry_points

from papyrus.detect import Detection
from papyrus.errors import UnsupportedFormatError
from papyrus.parsers.base import BaseParser

_SUPPORTS_WARNED: set[type] = set()


def _warn_supports_once(parser: BaseParser, exc: Exception) -> None:
    kind = type(parser)
    if kind in _SUPPORTS_WARNED:
        return
    _SUPPORTS_WARNED.add(kind)
    warnings.warn(
        f"papyrus: parser {kind.__name__} raised {type(exc).__name__} in supports(); skipping it",
        stacklevel=3,
    )


class ParserRegistry:
    def __init__(self, parsers: list[BaseParser] | None = None) -> None:
        self._parsers: list[BaseParser] = []
        for parser in parsers or []:
            self.register(parser)

    def register(self, parser: BaseParser) -> None:
        self._parsers.append(parser)
        self._parsers.sort(key=lambda p: p.priority)

    @property
    def parsers(self) -> list[BaseParser]:
        return list(self._parsers)

    def get(self, detection: Detection) -> BaseParser:
        for parser in self._parsers:
            try:
                if parser.supports(detection):
                    return parser
            except Exception as exc:  # one bad plugin must not break resolution for every file
                _warn_supports_once(parser, exc)
        raise UnsupportedFormatError(
            f"No parser for '{detection.format}' "
            f"(detected via {detection.via}, extension '{detection.extension or 'none'}')"
        )

    def supported_formats(self) -> dict[str, str]:
        """format id → parser label, for `papyrus formats` and GET /v1/formats."""
        out: dict[str, str] = {}
        for parser in reversed(self._parsers):
            for fmt in parser.formats:
                out[fmt] = parser.label or parser.__class__.__name__
        return dict(sorted(out.items()))


PLUGIN_GROUP = "papyrus.parsers"
# Plugins resolve after every built-in (the highest is 70) and before TextParser (900).
_PLUGIN_PRIORITY_RANGE = (100, 899)


@lru_cache(maxsize=1)
def _discover_plugin_factories() -> tuple[tuple[str, Callable[[], BaseParser]], ...]:
    """Scan the entry-point group once per process; warn once per broken plugin.

    Archives build a registry per nested level, so discovery must not repeat.
    Each factory is trial-constructed here to validate it; registries still get
    fresh instances from `load_plugin_parsers`.
    """
    found: list[tuple[str, Callable[[], BaseParser]]] = []
    try:
        eps = list(entry_points(group=PLUGIN_GROUP))
    except Exception as exc:  # a broken environment must not take the engine down
        warnings.warn(f"papyrus: could not read parser plugins: {type(exc).__name__}", stacklevel=3)
        return ()
    for ep in eps:
        try:
            factory = ep.load()
            trial = factory()
            if not isinstance(trial, BaseParser):
                raise TypeError("not a BaseParser")
            if not isinstance(trial.priority, int):
                raise TypeError("priority is not an int")
        except Exception as exc:
            warnings.warn(f"papyrus: skipped parser plugin {ep.name}: {type(exc).__name__}", stacklevel=3)
            continue
        found.append((ep.name, factory))
    return tuple(found)


def load_plugin_parsers() -> list[BaseParser]:
    """Fresh parser instances from the `papyrus.parsers` entry-point group.

    Each entry point loads to a BaseParser subclass or a zero-argument factory.
    One that fails to import, construct, or isn't a BaseParser is skipped with
    a warning (once per process); it never stops the built-ins from loading.
    Reset discovery with `_discover_plugin_factories.cache_clear()` (tests).
    """
    out: list[BaseParser] = []
    low, high = _PLUGIN_PRIORITY_RANGE
    for _name, factory in _discover_plugin_factories():
        try:
            parser = factory()
        except Exception:  # validated at discovery; stay quiet if it flakes later
            continue
        try:
            parser.priority = min(max(parser.priority, low), high)
        except Exception:  # validated at discovery; stay quiet if it flakes later
            continue
        out.append(parser)
    return out


def default_registry() -> ParserRegistry:
    """Every parser Papyrus ships with, in resolution order.

    Plugin parsers from other packages go after every built-in and before
    `TextParser`, which stays last because it accepts everything.
    """
    from papyrus.parsers.archive import ArchiveParser
    from papyrus.parsers.data import CSVParser, JSONLParser, JSONParser
    from papyrus.parsers.email import EmailParser
    from papyrus.parsers.epub import EpubParser
    from papyrus.parsers.html import HTMLParser, XMLParser
    from papyrus.parsers.image import ImageParser
    from papyrus.parsers.legacy import LegacyOfficeParser, RTFParser
    from papyrus.parsers.media import MediaParser
    from papyrus.parsers.notebook import NotebookParser
    from papyrus.parsers.office import DocxParser, PptxParser, XlsxParser
    from papyrus.parsers.pdf import PDFParser
    from papyrus.parsers.text import CodeParser, MarkdownParser, TextParser

    builtins: list[BaseParser] = [
        PDFParser(),
        DocxParser(),
        PptxParser(),
        XlsxParser(),
        EpubParser(),
        NotebookParser(),
        EmailParser(),
        HTMLParser(),
        XMLParser(),
        JSONParser(),
        JSONLParser(),
        CSVParser(),
        MarkdownParser(),
        CodeParser(),
        RTFParser(),
        LegacyOfficeParser(),
        MediaParser(),
        ImageParser(),
        ArchiveParser(),
    ]
    return ParserRegistry([*builtins, *load_plugin_parsers(), TextParser()])  # TextParser last: catch-all
