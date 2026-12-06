"""Helpers shared by the README and docs tests: reading fences out of Markdown."""

from __future__ import annotations

import re


def fenced(text: str, lang: str) -> list[str]:
    """The bodies of every ```lang fence, dedented.

    A fence may be indented, inside a list item (the docs' numbered steps), so
    a command in a step is checked like any other.
    """
    bodies = []
    for indent, body in re.findall(rf"^([ \t]*)```{lang}\n(.*?)^\1```", text, flags=re.S | re.M):
        lines = body.splitlines(keepends=True)
        bodies.append("".join(ln[len(indent) :] if ln.startswith(indent) else ln for ln in lines))
    return bodies


def bash_block_commands(text: str) -> list[str]:
    """Every command line in a ```bash fence, minus comments."""
    commands = []
    for body in fenced(text, "bash"):
        for line in body.splitlines():
            line = re.sub(r"\s+#.*$", "", line).strip()
            if line and not line.startswith("#"):
                commands.append(line)
    return commands
