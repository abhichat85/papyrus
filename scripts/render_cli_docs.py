"""Render docs/cli.md from the CLI's own definition.

The CLI is the single source for the flags it has. This script reads each
command's parameters (names, flags, defaults, help text) from the command
object Typer builds and writes plain Markdown tables, so the page cannot
drift from the code. It captures no terminal output, which makes it
independent of the terminal, its width, colours and the Typer/Rich release.

    python scripts/render_cli_docs.py          # rewrite docs/cli.md
    python scripts/render_cli_docs.py --check  # exit 1, with a diff, if it is stale
"""

from __future__ import annotations

import difflib
import inspect
import re
import sys
import typing
from pathlib import Path
from typing import Any

DOC = Path(__file__).resolve().parent.parent / "docs" / "cli.md"

INTRO = """# CLI reference

Every `papyrus` command, argument and option, with its default.

This page is generated from the `papyrus` command definitions by
`scripts/render_cli_docs.py`; CI fails if it is out of date. For task-led
examples, start with the [quickstart](quickstart.md). Every command also
accepts `--help`.

Output names follow the input: `papyrus convert report.pdf -o out/` writes
`out/report.md`. A second file with the same stem is written as
`report-pdf.md`, then `report-2.md`.
"""


OUTRO = """## Read next

- [Quickstart](quickstart.md) — the commands in order, on a real file.
- [Configuration](configuration.md) — the environment variables behind the limits.
- [Output package](output.md) — what `-o out/` writes, and how files are named.
"""


def _cell(text: object) -> str:
    text = re.sub(r"(<!--.*?-->)", r"`\1`", str(text))
    return text.replace("|", "\\|").replace("\n", " ").strip()


def _type_name(annotation: Any) -> str:
    """`str`, `int`, `path`, `bool`, or `list of path`, from the function's annotation."""
    if typing.get_origin(annotation) is typing.Annotated:
        annotation = typing.get_args(annotation)[0]
    args = [a for a in typing.get_args(annotation) if a is not type(None)]
    if typing.get_origin(annotation) is list and args:
        return f"list of {_type_name(args[0])}"
    if args:  # `Path | None`
        return _type_name(args[0])
    name = getattr(annotation, "__name__", str(annotation))
    return {"Path": "path"}.get(name, name)


def _default(param: Any) -> str:
    if param.required:
        return "required"
    default = param.default
    if default is None:
        return ""
    if isinstance(default, bool):
        return "on" if default else "off"
    return f"`{default}`"


def _flags(param: Any) -> str:
    if param.param_type_name == "argument":
        return f"`{param.name}`"
    flags = [*param.opts, *param.secondary_opts]
    return ", ".join(f"`{f}`" for f in flags)


def _usage(name: str, command: Any) -> str:
    """`papyrus NAME [OPTIONS] ARG...`, built from the command's own arguments."""
    parts = [f"papyrus {name}", "[OPTIONS]"]
    for param in command.params:
        if param.param_type_name == "argument":
            label = param.name.upper()
            if param.nargs != 1:
                label += "..."
            parts.append(label if param.required else f"[{label}]")
    return " ".join(parts)


def _command(name: str, command: Any, callback: Any) -> str:
    hints = typing.get_type_hints(callback, include_extras=True) if callback else {}
    help_text = inspect.cleandoc(command.help or "")
    if not help_text:
        raise SystemExit(f"papyrus {name} has no help text")
    rows = ["| Argument or option | Type | Default | What it does |", "| --- | --- | --- | --- |"]
    for param in command.params:
        if param.name not in hints:
            raise SystemExit(f"papyrus {name}: no type annotation for {param.name}")
        type_name = _type_name(hints[param.name])
        if type_name == "bool":
            type_name = "flag"
        rows.append(f"| {_flags(param)} | {type_name} | {_default(param)} | {_cell(param.help or '')} |")
    if not command.params:
        rows = ["No arguments or options."]
    body = f"## papyrus {name}\n\n{help_text}\n\n"
    body += f"```text\n{_usage(name, command)}"
    body += "\n```\n\n" + "\n".join(rows) + "\n"
    return body


def render() -> str:
    from typer.main import get_command

    from papyrus.cli import app

    group = get_command(app)
    callbacks = {
        (info.name or info.callback.__name__.replace("_", "-")): info.callback
        for info in app.registered_commands
    }
    parts = [INTRO]
    top = ["| Option | What it does |", "| --- | --- |"]
    for param in group.params:
        if param.param_type_name == "option":
            top.append(f"| {_flags(param)} | {_cell(param.help or '')} |")
    top.append("| `--help` | Show help and exit. |")
    parts.append(
        "## papyrus\n\n"
        f"{inspect.cleandoc(group.help or '')}\n\n"
        "```text\npapyrus [OPTIONS] COMMAND [ARGS]...\n```\n\n" + "\n".join(top) + "\n\n"
        "| Command | What it does |\n| --- | --- |\n"
        + "\n".join(f"| `{n}` | {_cell(group.commands[n].help or '')} |" for n in sorted(group.commands))
        + "\n"
    )
    for name in sorted(group.commands):
        parts.append(_command(name, group.commands[name], callbacks.get(name)))
    parts.append(OUTRO)
    return "\n".join(parts)


def main(argv: list[str]) -> int:
    text = render()
    if "--check" in argv:
        current = DOC.read_text(encoding="utf-8") if DOC.exists() else ""
        if current != text:
            diff = difflib.unified_diff(
                current.splitlines(), text.splitlines(), "docs/cli.md", "generated", lineterm=""
            )
            print("\n".join(diff))
            print("docs/cli.md is stale: run scripts/render_cli_docs.py")
            return 1
        return 0
    DOC.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
