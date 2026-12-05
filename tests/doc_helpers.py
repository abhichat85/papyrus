"""Helpers shared by the README and docs tests: reading fences out of Markdown."""

from __future__ import annotations

import re


def fenced(text: str, lang: str) -> list[str]:
    """The bodies of every ```lang fence."""
    return re.findall(rf"^```{lang}\n(.*?)^```", text, flags=re.S | re.M)


def bash_block_commands(text: str) -> list[str]:
    """Every command line in a ```bash fence, minus comments."""
    commands = []
    for body in fenced(text, "bash"):
        for line in body.splitlines():
            line = re.sub(r"\s+#.*$", "", line).strip()
            if line and not line.startswith("#"):
                commands.append(line)
    return commands
