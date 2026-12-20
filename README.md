# Greenhouse Jobs Scraper: Agent Skill (SKILL.md) for coding agents

Greenhouse Jobs Scraper is an Apify Actor that reads companies' public Greenhouse job boards and returns one structured row per open job with job ID, title, company name, board token, location, remote flag, employment type, departments, last-updated date, apply URL and optional full description plus remote eligibility fields. This repository packages the Actor as a portable agent skill (`skills/greenhouse-jobs-scraper/SKILL.md`) so Claude Code, Cursor, Codex, Gemini CLI and other agents that load Agent Skills can pull tech hiring data for job boards, recruiting research, talent intelligence and remote job filtering without writing Greenhouse client code.

The skill teaches an agent when to use the Actor, which input keys it reads, which values are valid, what a run costs today, what has been verified on the live build, how to spot the no-results sentinel and Stripe fallback rows, and how to filter returned rows locally. The bundled Python script uses only the standard library, prints JSON rows, filters by company, text, job ID, location, department, employment type, visa sponsorship and hybrid flag, sorts the rows and can write them to a file.

## Install

```bash
npx skills add benthepythondev00/greenhouse-jobs-scraper-skill --skill greenhouse-jobs-scraper -y
```

Requires an Apify API token in `APIFY_TOKEN` for live runs. A dry run needs no token.

## Quick start

```bash
export APIFY_TOKEN=...
python3 skills/greenhouse-jobs-scraper/scripts/query_greenhouse_jobs.py \
  --company stripe --keyword engineer --max-results 3
```

Preview the exact request and charge cap without spending:

```bash
python3 skills/greenhouse-jobs-scraper/scripts/query_greenhouse_jobs.py \
  --company stripe --keyword engineer --max-results 3 --dry-run
```

Include descriptions and keep only US-remote roles:

```bash
python3 skills/greenhouse-jobs-scraper/scripts/query_greenhouse_jobs.py \
  --company stripe --max-results 10 \
  --include-description --remote-scope country:US --exclude-no-results
```

Pricing checked on the live Store record on 2026-12-20 is pay per event since 2026-11-09T20:33:25Z: `$0.0019` per saved job on the Apify Free plan (`$1.90` per 1,000) plus `$0.00005` per Actor Start event at 512 MB. Higher plans pay less per event. The bundled CLI caps `maxTotalChargeUsd` at `maxResults * $0.0019 + $0.00005`, so 3 rows cap at `$0.00575` and 10 rows at `$0.01905`. State the estimated cost before the first run and keep the cap.

## What does a live run return?

A live run on 2026-12-20 with `{"companies":["stripe"],"keywords":["engineer"],"maxResults":3}` returned three rows on build 1.0.20 in about four seconds, each with 14 base fields: `job_id`, `job_title`, `company_name`, `company_token`, `job_description`, `location`, `remote_flag`, `employment_type`, `employmentTypeSource`, `departments`, `posted_date`, `job_url`, `source` and `scraped_at`.

With `includeDescription: true` and `remoteScope: "country:US"`, two Stripe rows added a full description plus four fields: `remote_scope`, `is_hybrid`, `visa_sponsorship` and `timezone_requirement`.

What a run does and does not include:

- **Included:** every open job on each requested Greenhouse board with metadata fields, plus full description and remote eligibility fields when `includeDescription` is true (or the four remote fields alone when `remoteScope` is set).
- **Not included:** salary fields, first-posted date, applicant counts, seniority labels or any ATS other than Greenhouse. `posted_date` is the board's `updated_at` value.
- **No-results sentinel:** a filtered run that matches nothing saves one row `{"status":"no_results","message":"The run finished and found no results for this input."}` instead of an empty dataset. Filter it out or check `status`.
- **Stripe fallback:** when no filter is set and the requested boards return zero jobs (for example an unknown board token), the Actor falls back to unfiltered Stripe and saves up to `maxResults` Stripe jobs. Check `company_token` on every row.
- **Empty `companies`:** the schema default is `["stripe"]`, so omitting `companies` checks Stripe only, not the 40+ company catalog named in the Actor README.
- **Remote rules:** `remoteOnly` only checks whether the location string contains `remote`. `remoteScope` and the four remote fields use keyword rules over location and description, with no model, and return `unspecified` for text the rules do not recognise.
- **API host:** the Actor reads `https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true`, not the `api.greenhouse.io` host named in the README FAQ.

## What is inside

| File | Contents |
| --- | --- |
| [skills/greenhouse-jobs-scraper/SKILL.md](skills/greenhouse-jobs-scraper/SKILL.md) | Skill instructions with YAML frontmatter (`name`, `description`, `license: MIT`), output fields, setup, cost rule, verified limits and traps, inputs, workflow and attribution. |
| [skills/greenhouse-jobs-scraper/scripts/query_greenhouse_jobs.py](skills/greenhouse-jobs-scraper/scripts/query_greenhouse_jobs.py) | Standard-library CLI: validates board tokens, keywords, `maxResults` and `remoteScope`, estimates cost, enforces a charge cap, calls the Apify REST API, applies local filters and sorting, and prints or saves JSON rows. |
| [skills/greenhouse-jobs-scraper/references/actor-inputs.md](skills/greenhouse-jobs-scraper/references/actor-inputs.md) | Actor input keys, defaults, limits, request mapping, filter behavior, retries, fallback and verified live checks. |
| [skills/greenhouse-jobs-scraper/references/output-fields.md](skills/greenhouse-jobs-scraper/references/output-fields.md) | Every output field with type, source, parsing and null rules, the no-results sentinel and sample rows. |
| [skills/greenhouse-jobs-scraper/references/greenhouse-data-notes.md](skills/greenhouse-jobs-scraper/references/greenhouse-data-notes.md) | Board token discovery, API endpoint, remote eligibility rules, employment type rules, monitoring recipe and field limits. |
| [skills/greenhouse-jobs-scraper/examples/real-sample-output.json](skills/greenhouse-jobs-scraper/examples/real-sample-output.json) | Three rows returned by a live Actor run on 2026-12-20. |
| [skills/greenhouse-jobs-scraper/examples/input-stripe-engineer.json](skills/greenhouse-jobs-scraper/examples/input-stripe-engineer.json) | Runnable Actor input. |
| [scripts/generate_snapshot.py](scripts/generate_snapshot.py) | Refreshes `data/actor.json` from the public Apify Store API, uses the currently effective pricing record and fails on drift with `--check`. |
| [tests/test_skill.py](tests/test_skill.py) | Offline checks for frontmatter, prose hygiene, documented traps, script validation, exact cost caps, local filters, sorting, dry-run CLI, snapshot contract, sample rows and prohibited links. |

## Verify locally

```bash
python3 -m unittest discover -s tests -v
python3 scripts/generate_snapshot.py --check
```

The test suite is offline. `generate_snapshot.py --check` calls the public Apify Store API and confirms the committed metadata still matches the live Actor record, including the effective pricing model and event prices.

## Data source and limits

The Actor calls Greenhouse's public job-board JSON API for each company token. Listings are public and need no credentials. Behaviors worth knowing before you rely on a result:

- `companies` defaults to `["stripe"]`; up to 50 tokens are allowed per run. `keywords` accepts up to 50 title substrings.
- `maxResults` accepts 1 to 5000; the schema default is 5 (prefill 3) and the source falls back to 10 when the key is missing or 0.
- `includeDescription` adds `job_description` and the four remote eligibility fields. Without it `job_description` is `""` and those four fields are absent.
- A filtered run with zero matches saves one `no_results` sentinel row, not an empty dataset.
- An unfiltered run that finds zero jobs falls back to unfiltered Stripe rows.
- `employment_type` stays `null` when the board publishes no type, as Stripe rows did on 2026-12-20.
- `job_url` comes from the board's `absolute_url` and often points to the company's own careers site.
- Live pricing on 2026-12-20 was pay per event since 2026-11-09: `$0.0019` per saved job on the Apify Free plan plus `$0.00005` per Actor Start event.

## Attribution and live product

Built and maintained by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Run the Actor, read live pricing, or connect it through Apify MCP:

- Actor page: https://apify.com/benthepythondev/greenhouse-jobs-scraper
- MCP endpoint: https://mcp.apify.com/?tools=benthepythondev/greenhouse-jobs-scraper
- Apify Console API tokens: https://console.apify.com/account/integrations
- Related Apify Actors: [ATS Jobs Aggregator](https://apify.com/benthepythondev/ats-jobs-aggregator), [Lever Jobs Scraper](https://apify.com/benthepythondev/lever-jobs-scraper), [Remote Jobs Aggregator](https://apify.com/benthepythondev/remote-jobs-aggregator), [Comeet Jobs Scraper](https://apify.com/benthepythondev/comeet-jobs-scraper), [Wellfound Jobs Scraper](https://apify.com/benthepythondev/wellfound-jobs-scraper)
