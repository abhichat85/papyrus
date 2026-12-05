# Papyrus Dev keys

Every conversion on Papyrus Dev is made with an API key. You get access and
make keys on the dashboard of the Papyrus website (`/dashboard`).

## Getting access

Papyrus Dev is in private beta. Sign in with GitHub (the only sign-in during
the beta) and, if you have no invite yet, fill in the **Request access** form
on the dashboard with roughly how many pages a month you expect. We reply by
email.

Invites are matched on your GitHub account's verified primary email. If your
GitHub account has none, the dashboard says so: verify your primary email on
GitHub, then sign out and back in.

## Creating a key

On the dashboard, under **API keys**, give the key a name (up to 60
characters, such as "laptop" or "staging") and create it. You can have up to
5 active keys.

A key looks like `pap_live_` followed by 43 letters and digits. The dashboard
shows it **once**, right after you create it: copy it then. Papyrus keeps only
a one-way hash of the key and its first 13 characters, so nobody can show it
to you again; the keys table lists each key by those first characters.

Treat a key like a password. Keep it on your server or in your CI secrets,
read it from an environment variable, and never put it in code that runs in a
browser.

## Sending a key

Send the key on every `POST /v1/*` request, in either header:

```bash
curl -H "Authorization: Bearer $PAPYRUS_DEV_KEY" -F file=@report.pdf "$PAPYRUS_DEV_URL/v1/detect"
curl -H "x-papyrus-key: $PAPYRUS_DEV_KEY" -F file=@report.pdf "$PAPYRUS_DEV_URL/v1/detect"
```

`GET /v1/formats` and `GET /health` need no key.

A request with no key, or with something that is not a Papyrus Dev key, gets
`401` with the code `unauthorized`:

```json
{"error": "Missing API key.", "code": "unauthorized", "detail": null, "request_id": "3f2b..."}
```

## Revoking a key

Choose **Revoke** next to the key on the dashboard. Revocation takes effect
within 60 seconds: each server remembers a key it has checked for up to a
minute, so a revoked key can keep working for that long. After that, every
request with it gets `401` with the code `key_revoked`.

To replace a key without downtime, create the new one, deploy it, then revoke
the old one. Deleting your account (at the bottom of the dashboard) deletes
all your keys at once; as with revoking, a deleted key can keep working for up
to 60 seconds.

See [Limits](limits.md) for what a key may do on the Free plan, and
[Errors](../errors.md) for every error code.

## Read next

- [Papyrus Dev limits](limits.md) — the Free plan, and what each limit answers.
- [Papyrus Dev API reference](api-reference.md) — every endpoint, field and response.
- [Errors](../errors.md) — every error code, with its status.
