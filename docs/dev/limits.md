# Papyrus Dev limits

Papyrus Dev's beta has one plan, Free. This page lists its limits, how pages
are counted, and what each limit answers when you reach it.

Paid plans with more pages are coming; to ask for more now, use the **Need
more?** form on the dashboard.

## The Free plan

| Limit | Free |
| --- | --- |
| Pages a month | 1,000 pages, reset on the 1st of each month (UTC) |
| File size | 10 MB per file |
| Pages per document | 50 pages per document |
| Requests | 10 requests a minute, for the whole account (all its keys together) |
| Keys | up to 5 active keys |

The request limit is applied by each API server on its own. The service can
run several servers at once, so 10 a minute is the target for an account on
any one server, not a hard ceiling across the whole service.

Every response format (`json`, `markdown`, `bundle`) and every `include=`
option is on the Free plan.

## What counts as a page

Only the endpoints that convert use pages: `/v1/convert`, `/v1/chunk` and
`/v1/compare`. They count:

- a PDF: its pages;
- a PowerPoint deck: its slides;
- anything else: one page per 500 words, rounded up, and at least 1 (a
  1,200-word Word document is 3 pages);
- a ZIP: the pages of everything in it, added up.

Each request is billed the smallest of its pages, 50, and the pages you have
left this month. With 4 pages left, a 7-page PDF still converts and bills 4;
the next conversion gets `402 quota_exceeded`.

The `X-Papyrus-Pages` response header carries the pages a request was billed,
and `/v1/inspect` estimates them before you convert (`billable_pages_estimate`;
it is null for a format without pages, such as Word or HTML, whose pages
depend on the words, and for a file that can't be opened):

```bash
curl -s -D - -o /dev/null -H "Authorization: Bearer $PAPYRUS_DEV_KEY" -F file=@report.pdf "$PAPYRUS_DEV_URL/v1/convert" | grep -i '^x-papyrus-pages'
curl -H "Authorization: Bearer $PAPYRUS_DEV_KEY" -F file=@report.pdf "$PAPYRUS_DEV_URL/v1/inspect"
```

A request that fails, with any 4xx or 5xx status, bills 0 pages.
`/v1/detect` and `/v1/inspect` bill 0 pages too, but count toward the 10
requests a minute. `GET /v1/formats` and `GET /health` need no key and count
toward nothing.

## Never cut short

Papyrus Dev never returns part of a document as if it were the whole.

- **Over 50 pages.** A PDF or PowerPoint deck with more than 50 pages is
  refused before converting, with `413` and the code `too_many_pages`. Inside
  a ZIP, its PDFs and decks are counted together: three 20-page PDFs (60
  pages) are refused. If a document turns out to be longer only while it is
  being converted, the result is discarded and the answer is the same `413
  too_many_pages`. Either way it bills 0 pages. Split the document and send
  the parts.
- **The time limit.** A PDF, or a ZIP, whose conversion runs past the
  service's time budget is stopped and answered with `504` and the code
  `timeout`, billed 0, rather than returned unfinished. Other formats are not
  checked against the budget while they convert: one that takes longer than
  the platform's 600-second request limit is cut off by the platform, which
  answers `504` with its own response, not the error shape. That request
  bills 0 too. Very long documents and heavy spreadsheets
  are the usual cause; send them in parts.

## Busy and slow uploads

At most 3 Free conversions run at once across the whole service. When all 3
are running, a conversion gets `429` with the code `busy` and the header
`Retry-After: 10`: wait 10 seconds and send it again.

A conversion's upload (`/v1/convert`, `/v1/chunk`, `/v1/compare`) must arrive
within 60 seconds; a slower one gets `400 bad_request` ("Upload too slow"). A
conversion waits for a free slot only once its whole file has arrived, so a
slow connection never holds a slot. `/v1/detect` and `/v1/inspect` take no
slot and have no upload deadline.

## Error codes

Every refusal uses the [error shape](../errors.md) and bills 0 pages.

| Status | Code | When | What to do |
| --- | --- | --- | --- |
| 400 | `bad_request` | A missing or invalid field, an empty upload, or a conversion's upload slower than 60 seconds. | Fix the request. |
| 401 | `unauthorized` | No key, or not a Papyrus Dev key. | Send a key: see [Keys](keys.md). |
| 401 | `key_revoked` | The key was revoked (it can keep working for up to 60 seconds first). | Use another key. |
| 402 | `quota_exceeded` | This month's 1,000 pages are used. | Wait for the 1st (UTC), or ask for more on the dashboard. |
| 413 | `file_too_large` | The file is over 10 MB. | Send a smaller file. |
| 413 | `too_many_pages` | The document is over 50 pages. | Split it. |
| 429 | `rate_limited` | More than 10 requests in a minute. | Wait the seconds in `Retry-After`. |
| 429 | `busy` | Every Free conversion slot is in use. | Wait 10 seconds (`Retry-After: 10`). |
| 504 | `timeout` | A PDF or ZIP conversion ran past the time budget. | Send the document in parts. |
| 500 | `internal` | Something failed on our side, including when a key or quota could not be checked. | Retry later; quote the `request_id`. |

The engine's own codes (`unsupported_format`, `parse_error`,
`limit_exceeded`) mean the same as in Papyrus Core: see
[Errors](../errors.md).

## Read next

- [Papyrus Dev keys](keys.md) — creating, sending and revoking keys.
- [Papyrus Dev API reference](api-reference.md) — every endpoint, field and response.
- [Errors](../errors.md) — every error code, with its status.
