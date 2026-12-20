# Greenhouse data notes

The [Greenhouse Jobs Scraper Actor](https://apify.com/benthepythondev/greenhouse-jobs-scraper) reads Greenhouse's public job-board API for each company token. It needs no Greenhouse account, API key, cookie or login. Boards are public and meant for indexing.

## Board API and token discovery

- Endpoint: `https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true`. The list response already includes job content, so the Actor does not make a second detail call per job in the current source.
- Board token: the slug in a company's Greenhouse careers URL, usually `boards.greenhouse.io/{token}`. Examples: `stripe`, `airbnb`, `cloudflare`, `coinbase`, `databricks`, `figma`, `notion`, `discord`, `uber`, `canva`, `vercel`, `reddit`.
- Some employers embed Greenhouse on their own domain and still use the token as their board slug; the apply URL in `job_url` then points to the company site.
- A token is lowercased and stripped to letters, digits, hyphens and underscores before the request. A board that answers 404, 403 or 429 is skipped.
- The Actor checks boards in input order, one request per board, with a 0.25 second pause between boards, and stops once `maxResults` rows are saved.

## What the Actor returns

- Base row fields: 14, covering identity, company, title, location, remote flag, employment type and source, departments, last update, apply URL, source and scrape time.
- Extra fields: `job_description` plus `remote_scope`, `is_hybrid`, `visa_sponsorship` and `timezone_requirement` when `includeDescription` or `remoteScope` is set. With `remoteScope` alone the four remote fields appear but `job_description` stays empty.
- `posted_date` is the board's `updated_at` value with the board's offset, not the first-posted date.
- `scraped_at` is naive UTC with no timezone suffix.
- `employment_type` follows board metadata, then title, then a description role phrase; it is `null` when none publish a type. Stripe rows returned `null` for both `employment_type` and `employmentTypeSource` on 2026-12-20.

## Filter semantics

| Filter | Reads | Rule |
| --- | --- | --- |
| `keywords` | `job_title` | Any keyword is a case-insensitive substring of the title. |
| `location` | `location` | Case-insensitive substring of the location string. |
| `remoteOnly` | `location` | Location string contains `remote`. |
| `remoteScope` | Location and description | Computed `remote_scope` matches the value. |

- `country:US` matches `country:US` and `country:US,CA`. `country` matches any `country:` scope. `region` matches any `region:` scope. `worldwide` and `unspecified` are exact matches.
- A job dropped by a filter is not saved and not charged. A filtered run that matches nothing saves one `no_results` sentinel row.
- With no filters and zero jobs on the requested boards, the Actor falls back to unfiltered Stripe rows. Always check `company_token` when targeting one employer.

## Remote eligibility rules

The four remote fields use plain keyword rules over location text and the cleaned description. No model is called.

- `remote_scope` starts from places named in the location field, such as `Remote (US)`, `Remote, EMEA` or `Worldwide`. A clear restriction sentence in the description, such as `must be based in`, `authorized to work in`, `open to candidates in` or `US only`, overrides the location. A worldwide phrase in the description fills an unknown scope. Anything else becomes `unspecified`.
- Recognised place names cover countries, US states, Canadian provinces, and macro-regions including EMEA, APAC, Americas, Europe, EU, LATAM, North America, Asia Pacific, Middle East and Africa. Place aliases include `USA`, `US`, `UK`, `EU`, `UAE`, `CET` and `EST`.
- `is_hybrid` is true for `hybrid` wording or phrases such as `2 days a week in the office`.
- `visa_sponsorship` is `no` for wording such as `cannot sponsor visas` or `sponsorship not available`, `yes` for `visa sponsorship is available` or `we will sponsor`, and `unspecified` otherwise. A refusal wins over a general offer.
- `timezone_requirement` returns the matched phrase such as `UTC+1 to UTC+3` or `overlap with 4 hours of CET`, else `null`.

## Monitoring recipe

1. Save an Apify Task per board group with the tokens you track and a small `maxResults`.
2. Run daily or weekly and store each dataset.
3. Join runs on `company_token` plus `job_id` and compare `job_title`, `location`, `employment_type`, `departments` and `posted_date`.
4. A `job_id` present in one run and missing in the next marks a closed or filled role. A changed `posted_date` marks an edited listing.
5. Cache `includeDescription` rows when you need eligibility filters so you do not pay for the same descriptions on every check. Rows are charged per saved job; filters that drop a job are free.

## Field limits by task

| Task | This Actor's rows | What to do |
| --- | --- | --- |
| Open roles by company and team | Good fit | Filter by `company_token`, `departments` and `job_title`. |
| Remote roles that accept your country | Good fit with `includeDescription` | Use `remoteScope: "country:US"` or `"worldwide"` and check `is_hybrid` and `visa_sponsorship`. |
| Hiring velocity tracking | Good fit | Schedule runs and count rows and new `job_id` values by company and department. |
| Job board aggregation | Good fit | Key rows on `company_token` and `job_id`, link with `job_url`, and refresh on a schedule. |
| Salary, seniority, applicant counts | Not included | Parse `job_description` text or use a source that publishes those fields. |
| Lever, Ashby, Workable, SmartRecruiters boards | Not included | Use a sibling ATS Actor such as [Lever Jobs Scraper](https://apify.com/benthepythondev/lever-jobs-scraper) or [ATS Jobs Aggregator](https://apify.com/benthepythondev/ats-jobs-aggregator). |
| Ten thousand roles in one run | Partial | `maxResults` caps at 5000; split boards into separate runs or tasks. |

## Use and limits

The Actor reads publicly available Greenhouse job listings. Respect Greenhouse's and each employer's terms, robots directives and applicable law when you use the data, and do not overload boards with oversized or overly frequent runs. Keep `maxResults` close to what the task needs.

## Pricing

The live Store record on 2026-12-20 showed pay per event effective since 2026-11-09T20:33:25Z: `$0.0019` per saved job on the Apify Free plan (`$1.90` per 1,000), with Bronze `$0.00171`, Silver `$0.001615` and Gold `$0.00152`; `apify-actor-start` is `$0.00005` on Free down to `$0.00004` on Gold per GB with a one-event minimum. The Live page shows `from $1.52 / 1,000 results`. Keep a `maxTotalChargeUsd` cap on every run.
