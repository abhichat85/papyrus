# Errors

Every error code the HTTP API and Papyrus Dev return, with its HTTP status and
what it means.

Every non-2xx response from the API has one shape:

```json
{"error": "File exceeds the 10-byte limit.", "code": "file_too_large", "detail": null, "request_id": "3f2b..."}
```

`request_id` equals the `X-Request-Id` response header. Send your own
`X-Request-Id` (1-64 characters of `A-Za-z0-9._-`) to correlate a request
with your logs; anything else is replaced with a generated ID. Quote the ID
when reporting a problem. The server logs one line per request
(`method path status duration_ms request_id`) and never the file name or content.

| Code | HTTP | Meaning | Example `error` |
| --- | --- | --- | --- |
| `bad_request` | 400 | The request is malformed: a missing or invalid field (such as a `chunk_size` that is not a positive number), an empty upload. `detail` carries the field-level message. On Papyrus Dev, a conversion (`/v1/convert`, `/v1/chunk`, `/v1/compare`) whose upload takes longer than 60 seconds also gets it. | `Invalid request.` |
| `not_found` | 404 | No such route. A self-hosted engine with `PAPYRUS_API_KEY` set also answers this for `/docs`, `/redoc` and `/openapi.json`. | `Not Found` |
| `method_not_allowed` | 405 | The route exists but not for this method (a `GET` to `/v1/convert`, say). | `Method Not Allowed` |
| `unsupported_format` | 415 | No parser handles this file type. | `No parser for format 'doc'.` |
| `parse_error` | 422 | The file matched a parser but could not be read (corrupt or malformed). | `Could not read PDF: ...` |
| `file_too_large` | 413 | The upload exceeds the size limit. | `File exceeds the 10,000,000-byte limit.` |
| `too_many_pages` | 413 | The document has more pages than the plan allows per document. Papyrus Dev refuses it before converting (a ZIP counts its PDFs and decks together), or after, if the parser had to stop at the limit; either way it bills 0 pages. Papyrus Dev only. | `This document has 60 pages; the Free plan converts up to 50 pages per document. Nothing was billed.` |
| `limit_exceeded` | 422 | A resource guard tripped (archive size or members, cells, nesting depth). | `Archive expands past the size limit.` |
| `unauthorized` | 401 | A required API key is missing, malformed or unknown. | `Missing or wrong API key.` |
| `key_revoked` | 401 | The API key was revoked. Papyrus Dev only. | `This API key has been revoked.` |
| `rate_limited` | 429 | Too many requests; wait the seconds in the `Retry-After` header. | `Too many conversions — try again in 12 seconds.` |
| `quota_exceeded` | 402 | This month's pages are used up; the allowance resets on the 1st (UTC). Papyrus Dev only. | `This account has used its 1,000 pages for this period; the allowance resets on 2027-01-01 (UTC).` |
| `busy` | 429 | Every Free conversion slot is in use; retry after the `Retry-After` header (10 seconds). Papyrus Dev only. | `Every Free conversion slot is in use — try again in 10 seconds.` |
| `timeout` | 504 | The conversion ran past the time budget and was stopped rather than returned cut short; it bills 0 pages. Papyrus Dev only: a self-hosted engine with `PAPYRUS_MAX_SECONDS` returns what it read, with a warning. | `The conversion ran past the 540-second time budget. Nothing was billed.` |
| `internal` | 500 | A bug on our side. The message is generic; the details are in the server log under the `request_id`. The exception: a missing optional dependency returns 501 with this code and its own install hint. | `Internal error.` |

Papyrus Dev's limits, and which of these codes it sends when, are in
[Papyrus Dev limits](dev/limits.md).

The server logs one line per request to stderr. One response is not in the
error shape: a CORS preflight from a disallowed origin is answered by the CORS
layer with a plain-text `400 Disallowed CORS origin` (the API allows every
origin, so this only arises if the policy is narrowed).

## Read next

- [HTTP API](http-api.md) — the endpoints, their fields and the request ID.
- [Papyrus Dev limits](dev/limits.md) — which codes the hosted limits produce, and what to do.
- [Troubleshooting](troubleshooting.md) — the messages behind the common errors, and their fixes.
