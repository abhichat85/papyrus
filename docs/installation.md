# Installation

Install Papyrus Core, add the extras you need, and check that it works.

One install gives you the `papyrus` command, the Python library and the MCP
server for agents. The HTTP server, OCR and the framework integrations are
extras you add when you need them.

## Requirements

| Requirement | Why |
| --- | --- |
| Python 3.11 or newer | The engine is tested on 3.11, 3.12 and 3.13. |
| pip or uv | To install the package. |
| Tesseract | Optional. Only for OCR of scanned pages and images. |
| Docker | Optional. Only to run the engine in a container. |

## Install

1. **Make a virtual environment**

   Optional, but it keeps Papyrus and its dependencies out of your system
   Python:

   ```sh
   python3 -m venv .venv && source .venv/bin/activate
   ```

2. **Install from GitHub**

   PyPI is not live yet, so install from source. This gets the CLI, the
   Python library and the MCP server:

   ```sh
   pip install "papyrus-engine @ git+https://github.com/abhichat85/papyrus"
   ```

   Once `papyrus-engine` is published, `pip install papyrus-engine` will do
   the same.

3. **Check it**

   ```bash
   papyrus --version
   ```

   It prints `papyrus` and the version number.

## Extras

Add extras in square brackets after the package name. Each one pulls in only
what that feature needs.

| Extra | Adds | Pulls in |
| --- | --- | --- |
| `[api]` | The HTTP server, `papyrus serve` | FastAPI, uvicorn, python-multipart |
| `[ocr]` | OCR for scanned pages and images (`--ocr`) | pytesseract, Pillow; also needs the Tesseract program |
| `[langchain]` | `PapyrusLoader` for LangChain | langchain-core |
| `[llamaindex]` | `PapyrusReader` for LlamaIndex | llama-index-core |
| `[dev]` | Tests and linting, to work on Papyrus itself | pytest, ruff, httpx and others |
| `[mcp]` | Nothing: the MCP server is part of the core install. Kept so older install lines still work. | |

To install several at once, list them with commas:

```sh
pip install "papyrus-engine[api,ocr] @ git+https://github.com/abhichat85/papyrus"
```

> **Note:** There is also a `[hosted]` extra. It is what the hosted Papyrus
> Dev service runs with, and you do not need it to run Papyrus yourself.

## Tesseract, for OCR

The `[ocr]` extra is the Python side; the text recognition itself is done by
the Tesseract program, which you install with your system's package manager:

```sh
brew install tesseract                 # macOS
sudo apt-get install tesseract-ocr     # Debian and Ubuntu
```

Then turn OCR on per conversion: `papyrus convert scan.pdf --ocr`. Without
Tesseract or the extra, OCR is skipped with a warning; the conversion itself
still succeeds. See [Formats](formats.md#scanned-pages-and-images).

## Docker

To run the HTTP server in a container instead, build the image from a clone
of the repository:

```sh
docker build -t papyrus-engine .
docker run --rm -p 8787:8787 papyrus-engine
```

The image has no OCR unless you add it. [Self-hosting with Docker](docker.md)
covers the compose file, the settings and OCR.

## Working on Papyrus

To change Papyrus itself, clone the repository and install it in editable mode
with the server and the test tools:

```sh
uv pip install -e ".[api,dev]"
```

[CONTRIBUTING.md](../CONTRIBUTING.md) has the rest.

## Read next

- [Quickstart](quickstart.md) — convert a file, a folder and a whole package.
- [Choose your interface](interfaces.md) — which way in fits your work.
- [Troubleshooting](troubleshooting.md) — what to do when the install or a conversion fails.
