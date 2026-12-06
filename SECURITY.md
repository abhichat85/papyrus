# Security policy

## Supported versions

Security fixes land in the latest minor release. Older minors are not
patched; upgrade to the current one.

| Version | Supported |
| --- | --- |
| Latest minor (1.x) | Yes |
| Anything older | No |

## Reporting a vulnerability

Report it privately through GitHub's private vulnerability reporting:

**https://github.com/abhichat85/papyrus/security/advisories/new**

Please do not open a public issue, pull request or discussion for a
vulnerability. A public report puts everyone running Papyrus at risk before a
fix exists.

A useful report has the affected version (`papyrus --version`), the interface
(CLI, Python, HTTP, MCP or Docker), steps to reproduce, and the impact you
expect. If the trigger is a file, describe how to build it, or attach it to the
private advisory. Never post it publicly.

We aim to acknowledge a report within three working days, and to tell you what
we plan to do within ten. We will credit you in the advisory unless you ask us
not to.

## What is in scope

Papyrus treats every input file as hostile, so these are the areas we most want
to hear about:

- **Parsers.** A crafted file that crashes the process, hangs it, exhausts
  memory, or reads or writes outside a temporary directory. Conversion never
  executes input. The only external program is Tesseract, when the optional OCR
  extra is installed and enabled, and it is called with file paths Papyrus
  controls.
- **Output.** Active HTML or a script URL that survives into the Markdown
  (see [HTML in the Markdown](docs/output.md#html-in-the-markdown)). Papyrus
  neutralises it as defence in depth; a consumer that renders the Markdown
  as HTML should still sanitise it.
- **Limits.** A way around the ceilings in `Limits` (file size, archive
  expansion and member count, page count, table cells, nesting depth, time
  budget) so that a small input does disproportionate work.
- **The link trick's URL fetch.** The hosted converter can fetch a document from
  a URL. Server-side request forgery, redirects to private or link-local
  addresses, and size or time limits that can be bypassed are all in scope.
- **The HTTP server and MCP server.** Authentication and rate-limit bypass,
  filename handling, and leaking file names or contents into logs. Uploads are
  never stored.

## What is out of scope

- Wrong or ugly Markdown from a valid file. That is a bug, not a vulnerability;
  use the bug report form.
- Denial of service that needs a legitimately huge input on a deployment you
  have configured without limits.
- Vulnerabilities in third-party dependencies with no demonstrated path through
  Papyrus. Report those upstream.
