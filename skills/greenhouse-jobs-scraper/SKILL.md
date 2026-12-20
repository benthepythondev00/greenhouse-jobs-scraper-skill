---
name: greenhouse-jobs-scraper
description: Find open tech jobs on Greenhouse job boards through the Greenhouse Jobs Scraper Apify Actor and return structured rows with job ID, title, company, board token, location, remote flag, employment type, departments, posted date, apply URL and optional description plus remote eligibility fields. Use for Greenhouse ATS jobs, tech hiring leads, job board datasets, recruiter and talent intelligence, remote job filtering, hiring velocity tracking and career page research.
license: MIT
---

# Greenhouse Jobs Scraper

## What this skill does

Greenhouse Jobs Scraper reads any company's public Greenhouse job board through the [Greenhouse Jobs Scraper Apify Actor](https://apify.com/benthepythondev/greenhouse-jobs-scraper) and returns one flat row per open job: the job ID, title, company name and board token, location, remote flag, employment type and its source, departments, last-updated date, apply URL, source label and scrape timestamp. With `includeDescription` it also returns the full description and four remote eligibility fields: `remote_scope`, `is_hybrid`, `visa_sponsorship` and `timezone_requirement`.

The Actor calls Greenhouse's public board API at `https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true`. No Greenhouse account, API key or login is needed. Greenhouse boards are public and meant for indexing.

Use it when a task asks for open roles at Stripe, Airbnb, Coinbase, Cloudflare, Figma, Notion, Databricks and thousands of other Greenhouse employers, or for hiring data filtered by title keyword, location, remote-only roles or remote eligibility. The Actor handles no other ATS (Lever, Ashby, Workable and others have separate Actors).

## Output fields

The base row has 14 fields. Four more appear only when `includeDescription` or `remoteScope` is set.

| Field | Type | Meaning | Example |
| --- | --- | --- | --- |
| `job_id` | string | Greenhouse job ID as a string | `8144196` |
| `job_title` | string | Role title from the board | `AI Engineer` |
| `company_name` | string | Company display name, or the board token title-cased when the board omits one | `Stripe` |
| `company_token` | string | Lowercase Greenhouse board slug used in the input | `stripe` |
| `job_description` | string | Full HTML-stripped description when `includeDescription` is true, otherwise `""` | `About Stripe Stripe is a financial...` |
| `location` | string | Location string as the board lists it | `Seattle, WA; San Francisco, CA; New York City, NY` |
| `remote_flag` | boolean | True when `location` contains the word `remote` (case-insensitive) | `false` |
| `employment_type` | string or null | `Full-time`, `Part-time`, `Contract`, `Internship`, `Temporary`, or the board label; `null` when no source publishes it | `null` |
| `employmentTypeSource` | string or null | `metadata`, `title`, `description` or `null` | `null` |
| `departments` | array of strings | Department or team names from the board | `["8215 Identity - Eng"]` |
| `posted_date` | string or null | Board `updated_at` timestamp with the board's offset; last update, not first post | `2026-12-15T17:31:45-05:00` |
| `job_url` | string | Apply URL from the board's `absolute_url`, often the company career site | `https://stripe.com/jobs/search?gh_jid=8144196` |
| `source` | string | Fixed value `Greenhouse` | `Greenhouse` |
| `scraped_at` | string | Naive UTC scrape timestamp from the Actor host | `2026-12-20T00:09:52.661432` |
| `remote_scope` | string | Added with `includeDescription` or `remoteScope`: `worldwide`, `unspecified`, `country:US` or `region:EMEA` | `country:US` |
| `is_hybrid` | boolean | Added with `includeDescription` or `remoteScope`: names a hybrid model or office days | `false` |
| `visa_sponsorship` | string | Added with `includeDescription` or `remoteScope`: `yes`, `no` or `unspecified` | `unspecified` |
| `timezone_requirement` | string or null | Added with `includeDescription` or `remoteScope`: the timezone phrase or `null` | `null` |

Full parsing rules and the no-results sentinel are in [references/output-fields.md](references/output-fields.md).

## Setup

1. Get an Apify API token from [Apify Console](https://console.apify.com/account/integrations) and export it as `APIFY_TOKEN`.
2. Install this skill:

```bash
npx skills add benthepythondev00/greenhouse-jobs-scraper-skill --skill greenhouse-jobs-scraper -y
```

3. Or connect to the Actor directly through the Apify MCP server:

`https://mcp.apify.com/?tools=benthepythondev/greenhouse-jobs-scraper`

## Cost rule

Pricing was checked against the live Store record on 2026-12-20. The Actor is pay per event, effective since 2026-11-09T20:33:25Z: `$0.0019` per saved job on the Apify Free plan (`$1.90` per 1,000) plus `$0.00005` per Actor Start event at the default 512 MB memory. Higher plans pay less per event: Bronze `$0.00171`, Silver `$0.001615`, Gold `$0.00152` per job, and `$0.000045` to `$0.00004` per start. The live page shows `from $1.52 / 1,000 results`.

State the estimated cost before the first run and keep a `maxTotalChargeUsd` cap. The bundled CLI defaults the cap to `maxResults * $0.0019 + $0.00005`: `$0.00575` for 3 rows, `$0.00955` for 5 rows, `$0.01905` for 10 rows, `$0.19005` for 100 rows and `$1.90005` for 1,000 rows.

## Verified limits and traps

Checked against live run outputs on build 1.0.20 and the live Store record on 2026-12-20:

1. **Empty `companies` runs Stripe only, not the 40+ catalog.** The README says an empty list uses a built-in 40+ company list, but the input schema default is `["stripe"]` and the source falls back to `["stripe"]`. Pass each board token you want.
2. **A filtered run with zero matches saves one sentinel row.** A live run with `keywords: ["zzzzqqqnoresult998877"]` returned one row: `{"status":"no_results","message":"The run finished and found no results for this input."}`. Filter with `--exclude-no-results` or check `status` before using rows.
3. **No filters plus zero jobs falls back to unfiltered Stripe.** A live run with an unknown board token and no filters returned a Stripe Account Executive row. If you target one board, check `company_token` on every row.
4. **`includeDescription` controls both the description and remote fields.** Without it, `job_description` is `""` and the four remote fields are absent. With it, a live Stripe run returned a 4,854-character description plus `remote_scope: "country:US"`, `is_hybrid: false`, `visa_sponsorship: "unspecified"` and `timezone_requirement: null`. Setting `remoteScope` alone adds the four fields but still leaves `job_description` empty.
5. **`keywords`, `location` and `remoteOnly` are simple local checks.** `keywords` matches any substring in `job_title`, `location` matches a substring in `location`, and `remoteOnly` only checks whether `location` contains `remote`. A job with a remote description but a city in the location field stays out of `remoteOnly`.
6. **`remoteScope` reads location plus description with keyword rules.** It uses no model. Filter values are `worldwide`, `unspecified`, `country`, `region`, or one place such as `country:US` or `region:EMEA`. A place list is comma-separated, for example `country:US,CA`. A phrase the rules do not recognise becomes `unspecified`.
7. **`maxResults` is 1 to 5000, `companies` and `keywords` hold up to 50 entries.** Schema default is 5 (prefill 3); the source falls back to 10 when `maxResults` is missing or 0 and clamps values to 1 through 5000. The Actor checks boards in order and stops once `maxResults` rows are saved.
8. **`employment_type` is null when the board does not publish it.** The source checks board metadata first, then the title, then role phrases near the start of the description; `employmentTypeSource` records which one matched. Stripe rows returned `null` for both fields on 2026-12-20.
9. **`posted_date` is updated time, not first posted time.** It comes from the board's `updated_at` with the board's timezone offset. `scraped_at` is naive UTC from the Actor host with no `Z` suffix.
10. **`job_url` is the board's own apply URL.** Stripe rows returned `https://stripe.com/jobs/search?gh_jid=<id>`, not `https://boards.greenhouse.io/stripe/jobs/<id>`. Key rows on `company_token` plus `job_id`.
11. **The live API host differs from the README FAQ.** The source calls `https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true`; the README FAQ names `api.greenhouse.io`. Board tokens are lowercased and stripped to letters, digits, hyphens and underscores; a 404, 403 or 429 board is skipped with a log line and is not a failed run.
12. **Every page is one company list call with `content=true`.** `includeDescription` does not make a second API call per job in the current source; the description text already arrives in the list response. `remote_scope` place rules cover countries, US states, Canadian provinces and macro-regions such as EMEA, APAC, Americas, Europe, EU and LATAM.

## Quick start with the bundled script

The script uses only the Python standard library.

```bash
export APIFY_TOKEN=...
python3 skills/greenhouse-jobs-scraper/scripts/query_greenhouse_jobs.py \
  --company stripe --keyword engineer --max-results 3
```

Preview the request and charge cap without spending:

```bash
python3 skills/greenhouse-jobs-scraper/scripts/query_greenhouse_jobs.py \
  --company stripe --keyword engineer --max-results 3 --dry-run
```

Include descriptions and keep only US-remote roles, then filter locally:

```bash
python3 skills/greenhouse-jobs-scraper/scripts/query_greenhouse_jobs.py \
  --company stripe --company airbnb --max-results 20 \
  --include-description --remote-scope country:US \
  --visa unspecified --sort posted-desc
```

Useful flags: `--company`, `--keyword`, `--location`, `--remote-only`, `--max-results` (1 to 5000, default 5), `--include-description`, `--remote-scope`, `--contains`, `--job-id`, `--filter-company`, `--location-contains`, `--department-contains`, `--employment-type`, `--visa`, `--hybrid`, `--no-hybrid`, `--exclude-no-results`, `--sort` (`title`, `company`, `location`, `posted`, `posted-desc`), `--max-charge-usd`, `--timeout`, `--output`, `--token`. Run `--help` for the full list. Local filters inspect rows the Actor returned and never change the board request.

## Actor inputs

The Actor reads seven optional keys (see [references/actor-inputs.md](references/actor-inputs.md)):

| Key | Type | Default | Notes |
| --- | --- | --- | --- |
| `companies` | array of strings | `["stripe"]` | Up to 50 Greenhouse board tokens. Empty or omitted falls back to `stripe`. |
| `keywords` | array of strings | `[]` | Up to 50 title substrings; a job matches when any keyword appears in its title. |
| `location` | string | `""` | Location substring filter, case-insensitive. |
| `remoteOnly` | boolean | `false` | Keeps jobs whose location string contains `remote`. |
| `maxResults` | integer | `5` | Schema default 5, prefill 3; source fallback 10 when missing or 0; clamped to 1 to 5000. |
| `includeDescription` | boolean | `false` | Includes `job_description` and adds the four remote eligibility fields. |
| `remoteScope` | string | `""` | Keeps only jobs whose computed `remote_scope` matches the value. Adds the four remote fields. |

Direct synchronous API example:

```bash
curl -sS -X POST \
  "https://api.apify.com/v2/acts/benthepythondev~greenhouse-jobs-scraper/run-sync-get-dataset-items?timeout=300&maxTotalChargeUsd=0.00575" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"companies":["stripe"],"keywords":["engineer"],"maxResults":3}'
```

`maxTotalChargeUsd` goes in the URL query string, never in the JSON body. See [references/greenhouse-data-notes.md](references/greenhouse-data-notes.md) for board tokens, filter behavior, remote rules, monitoring and field limits.

## Workflow

1. Find each employer's board token in its careers URL, usually the slug in `boards.greenhouse.io/{token}`. Confirm the board answers by running a small `maxResults` first.
2. State the cost estimate and keep the `maxTotalChargeUsd` cap.
3. Choose filters that match the question: title keywords, location, `remoteOnly`, or `includeDescription` with `remoteScope`. Remember that `remoteOnly` reads only the location field.
4. Check returned rows for `status: "no_results"` and for unexpected companies from the Stripe fallback. Use `--exclude-no-results` and `--filter-company` in the bundled CLI.
5. Key rows on `company_token` plus `job_id`. Use `posted_date` as last-update time and `job_url` as the apply link.
6. For monitoring, save an Apify Task per board group and compare runs by `job_id` on `job_title`, `location`, `employment_type`, `departments` and `posted_date`. For full descriptions or remote eligibility on many jobs, set `includeDescription: true` once and cache the rows.

## References

- [references/actor-inputs.md](references/actor-inputs.md): input keys, defaults, limits, request mapping, filter behavior, errors and live checks.
- [references/output-fields.md](references/output-fields.md): all 18 fields with type, source, parsing, null handling, sentinel row and sample rows.
- [references/greenhouse-data-notes.md](references/greenhouse-data-notes.md): board token discovery, API endpoint, remote eligibility rules, employment type rules, monitoring recipe and data limits.
- [examples/input-stripe-engineer.json](examples/input-stripe-engineer.json): runnable Actor input.
- [examples/real-sample-output.json](examples/real-sample-output.json): three rows returned by a live Actor run on 2026-12-20.

## Attribution

Built by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Live Actor, pricing and input schema: [Greenhouse Jobs Scraper on Apify](https://apify.com/benthepythondev/greenhouse-jobs-scraper). Related Apify Actors checked live on 2026-12-20: [ATS Jobs Aggregator](https://apify.com/benthepythondev/ats-jobs-aggregator), [Lever Jobs Scraper](https://apify.com/benthepythondev/lever-jobs-scraper), [Remote Jobs Aggregator](https://apify.com/benthepythondev/remote-jobs-aggregator), [Comeet Jobs Scraper](https://apify.com/benthepythondev/comeet-jobs-scraper), [Wellfound Jobs Scraper](https://apify.com/benthepythondev/wellfound-jobs-scraper).
