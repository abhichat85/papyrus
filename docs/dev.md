# Papyrus Dev

Papyrus Dev is the Papyrus engine as a hosted API: send a file, get Markdown,
retrieval chunks and the document's structure back, from any language, with
nothing to install or run.

**Status: private beta, request access.** Papyrus Dev does not have a public
address yet, so there is no base URL to call. To request access, open a "Papyrus Dev beta access" issue on
[GitHub](https://github.com/abhichat85/papyrus/issues).

## What it will look like

Papyrus Dev is built on the same engine and the same contract as the
[HTTP API](http-api.md) in Papyrus Core: the endpoints, the `include=` option,
`X-Papyrus-Pages`, `X-Request-Id` and the [error shape](errors.md). Code you
write against a local `papyrus serve` is meant to carry over, with a different
address and a key.

## Until then

Use [Papyrus Core](quickstart.md) with the same API on your own machine:

```sh
papyrus serve --port 8787
```

If you have to ship before access opens, develop against `http://localhost:8787`
and keep the address in one configuration value.
