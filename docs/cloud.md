# Papyrus Cloud

Papyrus Cloud is the hosted converter: drop a file in the browser, or put the
address in front of a public document link. It runs the same engine as
Papyrus Core, so the Markdown is identical.

## Convert in the browser

There is nothing to install. Open <https://papyrus-web.vercel.app>, drop a
file, and copy the Markdown or download the package (Markdown, chunks, the
IR, a manifest and any images). Uploads are never stored.

## Convert a link

Put the Cloud address in front of any public document link:

```text
https://papyrus-web.vercel.app/https://arxiv.org/pdf/1706.03762
```

Add `?format=md` (or send `Accept: text/markdown`) for the bare Markdown, which
suits scripts and agents. Use `curl -L`, because the double slash is
normalised with a redirect:

```sh
curl -L "https://papyrus-web.vercel.app/https://arxiv.org/pdf/1706.03762?format=md"
```

The server fetches only public http(s) addresses on ports 80 and 443,
re-checks every redirect, and caps size and time. It caches each link's
conversion for 24 hours. Uploaded files never pass through that cache.

With `?format=md`, a failure answers with a status that says why: `404` when
nothing is at the link or the site does not exist, `429` with `Retry-After`
when you should wait, and `4xx`/`5xx` with a one-line reason otherwise.

## Limits

The hosted demo caps uploads at **4 MB** and converts the first **40 pages**
of a PDF, so every request answers inside its time window. Scanned pages need
local OCR: Cloud returns a clear warning rather than guessing. For bigger
files, or scans, run [Papyrus Core](quickstart.md) yourself; the limits there
are 50 MB and 2,000 pages.

## Which one do I use?

- A file or two, no setup: Papyrus Cloud.
- A pipeline, an agent, or files that must not leave your machine: Papyrus
  Core.
- Many files from code, with nothing to run: [Papyrus Dev](dev.md).

Privacy details are on the site's `/privacy` page and in
[Security](security.md).

## Read next

- [Choose your interface](interfaces.md) — when Papyrus Core or Papyrus Dev fits better.
- [Quickstart](quickstart.md) — run Papyrus Core yourself, with limits you set.
- [Security](security.md) — how uploads and links are handled.
