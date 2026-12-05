# Errors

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
| `bad_request` | 400 | The request is malformed: a missing or invalid field, an empty upload. `detail` carries the field-level message. An unknown route returns 404 (a wrong method 405) with the same code. | `Invalid request.` |
| `unsupported_format` | 415 | No parser handles this file type. | `No parser for format 'doc'.` |
| `parse_error` | 422 | The file matched a parser but could not be read (corrupt or malformed). | `Could not read PDF: ...` |
| `file_too_large` | 413 | The upload exceeds the size limit. | `File exceeds the 10,000,000-byte limit.` |
| `too_many_pages` | 413 | The document exceeds the page limit. Hosted API only (stage 3). | `Document has 900 pages; the limit is 500.` |
| `limit_exceeded` | 422 | A resource guard tripped (archive size or members, cells, nesting depth). | `Archive expands past the size limit.` |
| `unauthorized` | 401 | A required API key is missing or wrong. | `Missing or wrong API key.` |
| `key_revoked` | 401 | The API key was revoked. Hosted API only (stage 3). | `This API key has been revoked.` |
| `rate_limited` | 429 | Too many requests; see the `Retry-After` header. | `Too many conversions — try again in 12 seconds.` |
| `quota_exceeded` | 429 | The plan's page quota is used up. Hosted API only (stage 3). | `Monthly page quota exceeded.` |
| `busy` | 503 | The service is at capacity; retry shortly. Hosted API only (stage 3). | `All workers are busy.` |
| `timeout` | 504 | The conversion ran past the time budget. Hosted API only (stage 3). | `Conversion timed out.` |
| `internal` | 500 | A bug on our side. The message is generic; the details are in the server log under the `request_id`. The exception: a missing optional dependency returns 501 with this code and its own install hint. | `Internal error.` |

The server logs one line per request to stderr. One response is not in the
error shape: a CORS preflight from a disallowed origin is answered by the CORS
layer with a plain-text `400 Disallowed CORS origin` (the API allows every
origin, so this only arises if the policy is narrowed).
