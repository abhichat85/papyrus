# Papyrus Dev

Papyrus Dev is the Papyrus engine as a hosted API: send a file, get Markdown,
retrieval chunks and the document's structure back, from any language, with
nothing to install or run.

> **Note:** Papyrus Dev is in private beta, request access. To request access,
> open Papyrus Dev on the Papyrus website, choose **Request beta access** and
> sign in with GitHub; the dashboard's form sends us your request. Once you
> are invited, you create keys on the same dashboard. Papyrus Dev has no
> public address yet, so these docs show no base URL: the address comes with
> your invite.

## Your first call

1. **Keep the address and a key in two variables**

   Every example in these docs reads them from there:

   ```sh
   export PAPYRUS_DEV_URL="<the address in your invite>"
   read -rs PAPYRUS_DEV_KEY && export PAPYRUS_DEV_KEY   # paste a key from the dashboard; not echoed or kept in history
   ```

2. **Convert a file**

   ```bash
   curl -H "Authorization: Bearer $PAPYRUS_DEV_KEY" -F file=@report.pdf "$PAPYRUS_DEV_URL/v1/convert"
   ```

   The answer is JSON with the Markdown, the title, the format, the word
   count and any warnings, exactly as from a local `papyrus serve`.

## The same contract as Papyrus Core

Papyrus Dev runs the same engine and the same API as the
[HTTP API](http-api.md) in Papyrus Core: the endpoints, the `include=` option,
`X-Papyrus-Pages`, `X-Request-Id` and the [error shape](errors.md). Code you
write against a local `papyrus serve` carries over with a different address
and a key.

- [Keys](dev/keys.md): getting access, creating and revoking keys, sending one.
- [Limits](dev/limits.md): the Free plan, what counts as a page, and the errors
  the limits produce.
- [API reference](dev/api-reference.md): every endpoint, field and response.

## Before your invite

Use [Papyrus Core](quickstart.md) with the same API on your own machine:

```sh
papyrus serve --port 8787
```

Develop against `http://localhost:8787` and keep the address in one
configuration value; switching to Papyrus Dev is then a new address and a key.

## Read next

- [Papyrus Dev keys](dev/keys.md) — getting access, and creating, sending and revoking keys.
- [Papyrus Dev limits](dev/limits.md) — the Free plan, what counts as a page, and what each limit answers.
- [Papyrus Dev API reference](dev/api-reference.md) — every endpoint, field and response.
