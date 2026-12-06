# Papyrus Dev private beta: the founder's checklist

Everything here is prepared and **not run**. Each step needs your go: it
creates an account, a secret, a database, a deploy, an alert or a budget.
Do them in order. Project `papyrus-engine`, region `us-central1`, web project
`papyrus-web`.

## 1. Create the database

In the Vercel dashboard, open `papyrus-web`, then Storage, Create Database,
Neon (Marketplace). Connect it to Production. This gives the site a
`DATABASE_URL`. For step 2, copy Neon's **direct (non-pooled)** connection
string (in Neon's Connect dialog, with connection pooling off; its host has no
`-pooler` in it), without pasting it anywhere shared. The API holds its Free
conversion slots with session advisory locks, and a pooler (PgBouncer in
transaction mode) hands a session's connection to other clients, which breaks
them.

## 2. Store the connection string for the API

```bash
read -rs DATABASE_URL && export DATABASE_URL   # paste the Neon string; nothing is echoed or kept in history
gcloud config set project papyrus-engine
printf '%s' "$DATABASE_URL" | gcloud secrets create papyrus-database-url --data-file=-
NUMBER="$(gcloud projects describe papyrus-engine --format='value(projectNumber)')"
gcloud secrets add-iam-policy-binding papyrus-database-url \
  --member="serviceAccount:${NUMBER}-compute@developer.gserviceaccount.com" \
  --role=roles/secretmanager.secretAccessor
```

`DATABASE_URL` stays exported in this shell for the helpers in steps 3 and 6;
never echo it, and close the shell when done. To rotate later, `gcloud secrets versions add papyrus-database-url
--data-file=-` and redeploy.

## 3. Create the tables

```bash
python scripts/migrate.py
```

It reads the `DATABASE_URL` exported in step 2 (run `read -rs DATABASE_URL && export DATABASE_URL` again in a new shell). Run it once from a checkout with `pip install -e ".[hosted]"`. It is safe to
run again.

## 4. Create the GitHub OAuth app

GitHub, Settings, Developer settings, OAuth Apps, New:

- Homepage URL: `https://papyrus-web.vercel.app`
- Authorization callback URL: `https://papyrus-web.vercel.app/api/auth/callback/github`

Make it an **OAuth App** (client ID starts with `Ov23`). If you made a
**GitHub App** instead (client ID starts with `Iv23`), it ignores OAuth
scopes: give it Account permissions → Email addresses → Read-only, or every
sign-in lands on "No verified email" because GitHub refuses `/user/emails`.
After changing the permission, sign out and back in to approve it.

Then on `papyrus-web` (Production) set `AUTH_GITHUB_ID`, `AUTH_GITHUB_SECRET`
and a generated `AUTH_SECRET`. Vercel needs nothing else; on any other host,
also set `AUTH_TRUST_HOST=true`, or Auth.js refuses the host it is served from:

```bash
cd web
vercel env add AUTH_GITHUB_ID production
vercel env add AUTH_GITHUB_SECRET production
openssl rand -base64 32 | tr -d '\n' | vercel env add AUTH_SECRET production
```

## 5. Deploy the API and the site

```bash
PROJECT=papyrus-engine ./deploy/cloudrun-api.sh
```

The script keeps Cloud Run's default CPU throttling (CPU only while a
request is being handled): the API records each call's usage, and prunes
old usage records, before it sends the response, so `--no-cpu-throttling`
is not required.

Keep the printed address for step 6 and step 8. **Do not change
`PAPYRUS_API_URL` on `papyrus-web`**: it must keep pointing at
`papyrus-engine`, because the public converter sends every upload there, and
`papyrus-api` would refuse them all without a Papyrus Dev key. The dashboard
needs no API address. Then redeploy the site with `scripts/deploy_site.sh`
(stage 3a), or `make samples && vercel deploy --prod`.

## 6. Invite yourself and test

```bash
python scripts/invite.py <your email>
```

Sign in on the site with GitHub, create a key on the dashboard, then:

```bash
export PAPYRUS_API_URL=<the run.app address>
read -rs PAPYRUS_TEST_KEY && export PAPYRUS_TEST_KEY   # paste the new key; not stored in history
scripts/smoke_api.sh
```

`python scripts/dev_stats.py` (with `DATABASE_URL` exported) shows sign-ups, keys and pages
used so far.

## 7. Alerts and a budget

Save the first policy below as `alert-engine.json` and the second as
`alert-api.json`, then create both. Add
`--notification-channels=CHANNEL_ID` (from `gcloud alpha monitoring channels
list`) so the alert reaches you.

`papyrus-engine`, 5xx ratio above 1% over 15 minutes (save as `alert-engine.json`):

```json
{
  "displayName": "papyrus-engine: 5xx ratio > 1% over 15 min",
  "combiner": "OR",
  "conditions": [
    {
      "displayName": "papyrus-engine 5xx ratio > 1%",
      "conditionThreshold": {
        "filter": "metric.type=\"run.googleapis.com/request_count\" AND resource.type=\"cloud_run_revision\" AND resource.labels.service_name=\"papyrus-engine\" AND metric.labels.response_code_class=\"5xx\"",
        "denominatorFilter": "metric.type=\"run.googleapis.com/request_count\" AND resource.type=\"cloud_run_revision\" AND resource.labels.service_name=\"papyrus-engine\"",
        "aggregations": [
          {
            "alignmentPeriod": "300s",
            "perSeriesAligner": "ALIGN_RATE",
            "crossSeriesReducer": "REDUCE_SUM"
          }
        ],
        "denominatorAggregations": [
          {
            "alignmentPeriod": "300s",
            "perSeriesAligner": "ALIGN_RATE",
            "crossSeriesReducer": "REDUCE_SUM"
          }
        ],
        "comparison": "COMPARISON_GT",
        "thresholdValue": 0.01,
        "duration": "900s",
        "trigger": {
          "count": 1
        }
      }
    }
  ],
  "documentation": {
    "content": "More than 1% of papyrus-engine requests returned 5xx for 15 minutes. Check Cloud Run logs for the service.",
    "mimeType": "text/markdown"
  }
}
```

`papyrus-api`, the same rule (save as `alert-api.json`):

```json
{
  "displayName": "papyrus-api: 5xx ratio > 1% over 15 min",
  "combiner": "OR",
  "conditions": [
    {
      "displayName": "papyrus-api 5xx ratio > 1%",
      "conditionThreshold": {
        "filter": "metric.type=\"run.googleapis.com/request_count\" AND resource.type=\"cloud_run_revision\" AND resource.labels.service_name=\"papyrus-api\" AND metric.labels.response_code_class=\"5xx\"",
        "denominatorFilter": "metric.type=\"run.googleapis.com/request_count\" AND resource.type=\"cloud_run_revision\" AND resource.labels.service_name=\"papyrus-api\"",
        "aggregations": [
          {
            "alignmentPeriod": "300s",
            "perSeriesAligner": "ALIGN_RATE",
            "crossSeriesReducer": "REDUCE_SUM"
          }
        ],
        "denominatorAggregations": [
          {
            "alignmentPeriod": "300s",
            "perSeriesAligner": "ALIGN_RATE",
            "crossSeriesReducer": "REDUCE_SUM"
          }
        ],
        "comparison": "COMPARISON_GT",
        "thresholdValue": 0.01,
        "duration": "900s",
        "trigger": {
          "count": 1
        }
      }
    }
  ],
  "documentation": {
    "content": "More than 1% of papyrus-api requests returned 5xx for 15 minutes. Check Cloud Run logs for the service.",
    "mimeType": "text/markdown"
  }
}
```

```bash
gcloud alpha monitoring policies create --policy-from-file=alert-engine.json
gcloud alpha monitoring policies create --policy-from-file=alert-api.json
```

Budget alert on the project. Replace `AMOUNT` with your monthly figure in US
dollars, and find the billing account with `gcloud billing accounts list`:

```bash
gcloud billing budgets create \
  --billing-account=BILLING_ACCOUNT_ID \
  --display-name="papyrus-engine monthly" \
  --filter-projects=projects/papyrus-engine \
  --budget-amount=AMOUNTUSD \
  --threshold-rule=percent=0.5 \
  --threshold-rule=percent=0.9 \
  --threshold-rule=percent=1.0
```

## 8. Invite the first developers

Read the requests with `psql "$DATABASE_URL" -c "select id, email, monthly_pages, note, created_at from access_requests order by id"`,
then for each one you accept:

```bash
python scripts/invite.py --request <id>
```

It invites the GitHub email of the account that sent the request, the one
invites are matched to, not the reply-to address typed into the form; reply
to that address. For someone who has not signed in yet, `python scripts/invite.py <email>` with the
email of their GitHub account. Send the run.app address to them
privately. It never goes into public copy: the site says "private beta,
request access" and shows no base URL.
