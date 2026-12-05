# Docker

Run Papyrus Core in a container: the engine API on port 8787, and the web
converter on 3473. Nothing leaves the machine.

## Run everything

From a clone of the repository:

```sh
docker compose up
```

The engine is at `http://localhost:8787` (see the [HTTP API](http-api.md)) and
the web app at `http://localhost:3473`. The compose file runs the engine with
a read-only root filesystem, a `tmpfs` for `/tmp` and `no-new-privileges`, and
sets the file ceiling to 50 MB (the default) with `PAPYRUS_MAX_FILE_BYTES`.

## Just the engine

```sh
docker build -t papyrus-engine .
docker run --rm -p 8787:8787 papyrus-engine
```

The image is multi-stage, runs as a non-root user and writes nothing to disk;
conversion happens in memory. It listens on `$PORT` (default 8787) and runs
`$WEB_CONCURRENCY` worker processes (default 1). Conversion is CPU-bound and
handles one document at a time per process, so set `WEB_CONCURRENCY` to the
number of vCPUs.

## Settings

| Variable | Effect |
| --- | --- |
| `PORT` | Port the engine listens on. |
| `WEB_CONCURRENCY` | Worker processes. |
| `PAPYRUS_MAX_FILE_BYTES` | Largest upload (default 50 MB). |
| `PAPYRUS_MAX_PDF_PAGES` | Most pages in a PDF (default 2,000). |
| `PAPYRUS_MAX_SECONDS` | Wall-clock budget per conversion; 0 means none. |
| `PAPYRUS_API_KEY` | If set, every `POST` to `/v1/*` needs it in `x-papyrus-key`. |
| `PAPYRUS_RATE_LIMIT_PER_MINUTE` | Requests per visitor per minute; 0 means off. |

Every variable is described, with the rest of the limits, in
[Configuration](configuration.md).

## OCR in the image

The image has no OCR. To add it:

1. **Install Tesseract in the image**

   Uncomment the `tesseract-ocr` lines in the `Dockerfile`.

2. **Add the OCR extra**

   Add `ocr` to the extras on the `Dockerfile`'s `pip install` line, so
   `".[api,hosted]"` becomes `".[api,hosted,ocr]"`.

3. **Rebuild and convert with OCR**

   Build the image again, then send `ocr=true` as a form field. See
   [Security](security.md) for the limits.

To host the engine on Google Cloud Run, `deploy/cloudrun.sh` deploys it from
the same Dockerfile and explains each setting.

## Read next

- [HTTP API](http-api.md) — the endpoints the container serves.
- [Configuration](configuration.md) — every limit and guard you can set on the container.
- [Security](security.md) — what the engine does with hostile files, and how to expose it safely.
