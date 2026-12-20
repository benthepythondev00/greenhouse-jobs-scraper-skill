# Actor inputs

The [Greenhouse Jobs Scraper Actor](https://apify.com/benthepythondev/greenhouse-jobs-scraper) reads seven optional input keys. Missing keys use the input schema defaults or the source fallbacks documented below, verified against live runs on build 1.0.20 on 2026-12-20.

| Key | Type | Default | Limit or behavior |
| --- | --- | --- | --- |
| `companies` | array of strings | `["stripe"]` | Up to 50 Greenhouse board tokens. Each token is lowercased and stripped to letters, digits, hyphens and underscores. Empty or omitted falls back to `["stripe"]`, not the 40+ catalog named in the Actor README. |
| `keywords` | array of strings | `[]` | Up to 50 title substrings. A job matches when any keyword appears in `job_title`, case-insensitive. Empty keeps all titles. |
| `location` | string | `""` | Case-insensitive substring match against the row `location`. Empty keeps all locations. |
| `remoteOnly` | boolean | `false` | Keeps jobs whose `location` string contains `remote`, case-insensitive. |
| `maxResults` | integer | `5` | Schema default 5, prefill 3. The source falls back to 10 when the key is missing or 0 and clamps the value to 1 through 5000. |
| `includeDescription` | boolean | `false` | When true, saves the full HTML-stripped `job_description` and adds the four remote eligibility fields. When false, `job_description` is `""` and the four fields are absent. |
| `remoteScope` | string | `""` | Keeps only jobs whose computed `remote_scope` matches: `worldwide`, `unspecified`, `country`, `region`, or one place such as `country:US`, `country:US,CA` or `region:EMEA`. Setting it adds the four remote fields even when `includeDescription` is false. |

## Request mapping

- Board URL: `https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true`. The Actor uses this host, not the `api.greenhouse.io` host named in the README FAQ.
- Boards are checked in the order of `companies`. A 0.25 second pause runs between boards. The loop stops once `maxResults` rows are saved.
- A board that answers 404, 403 or 429 is skipped with a log line and does not fail the run. Network errors retry up to three times with exponential backoff, then the board is skipped with a warning.
- Filters run after each board list is fetched. A job dropped by `keywords`, `location`, `remoteOnly` or `remoteScope` is not saved and not charged.
- `remoteScope` needs location and description text, so the Actor computes the four remote fields for every job on a board before matching.
- Duplicate board tokens are processed as passed; the input schema allows up to 50 entries.
- Supported keys only: unknown input keys are ignored.

## Filter behavior

- `keywords`: matches the title only, never the company or description. Any keyword may match. `["senior", "staff"]` keeps titles containing either word.
- `location`: substring match against the board location string, such as `remote`, `New York` or `San Francisco`.
- `remoteOnly`: checks for the substring `remote` in the location only. A role with a city location and a remote description does not pass. Use `includeDescription` with `remoteScope` for description-based eligibility.
- `remoteScope`: exact match for `worldwide` and `unspecified`, prefix match for `country` and `region`, or a comma-separated place match such as `country:US` against `country:US,CA`. Place comparison is case-insensitive.

## No-match behavior and fallback

- **Filtered run with zero matches:** the Actor saves one sentinel row `{"status":"no_results","message":"The run finished and found no results for this input."}` and finishes SUCCEEDED. Verified live on 2026-12-20 with `{"companies":["stripe"],"keywords":["zzzzqqqnoresult998877"],"maxResults":2}`, which returned exactly that row.
- **Unfiltered run with zero jobs:** when none of `keywords`, `location`, `remoteOnly` or `remoteScope` is set and no jobs were matched, the Actor falls back to the `stripe` board with no filters and saves up to `maxResults` Stripe rows. Verified live on 2026-12-20: `{"companies":["zzzz-no-such-board-xyz"],"maxResults":1}` returned a Stripe Account Executive row.
- **No jobs pushed at all:** an environment hook saves the same `no_results` sentinel row instead of ending with an empty dataset.

## Verified live checks (2026-12-20, build 1.0.20)

- `{"companies":["stripe"],"keywords":["engineer"],"maxResults":3}` returned HTTP 201 and 3 rows in about 4 seconds: `AI Engineer`, `Android BSP Engineer` and `Android Engineer, Identity`. Every row had 14 base fields and `job_description: ""`.
- `{"companies":["stripe"],"maxResults":2,"includeDescription":true,"remoteScope":"country:US"}` returned HTTP 201 in about 5 seconds with 2 rows, each with an HTML-stripped description (`4,854` and about `4,000` characters) and `remote_scope: "country:US"`, `is_hybrid: false`, `visa_sponsorship: "unspecified"`, `timezone_requirement: null`.
- `{"companies":["stripe"],"keywords":["zzzzqqqnoresult998877"],"maxResults":2}` returned HTTP 201 and the single `no_results` sentinel row.
- `{"companies":["zzzz-no-such-board-xyz"],"maxResults":1}` returned HTTP 201 and one Stripe row, confirming the unfiltered Stripe fallback.
- Run times for these small inputs were 2.9 to 5.3 seconds.

## Errors and empty results

- Input schema violations are rejected before the Actor runs: `maxResults` outside 1 to 5000, `companies` or `keywords` longer than 50 entries, wrong field types.
- A bad board token is not an error. It logs `HTTP 404, skip` or `No public jobs board for <token>` and the run finishes SUCCEEDED.
- Check rows for `status: "no_results"` before treating a run as data. Check `company_token` when an unfiltered run targeted specific boards.

## Pricing note

On 2026-12-20 the live Store record showed pay per event effective since 2026-11-09T20:33:25Z: `apify-default-dataset-item` at `$0.0019` on the Apify Free plan (`$0.00171` Bronze, `$0.001615` Silver, `$0.00152` Gold) and `apify-actor-start` at `$0.00005` on Free (`$0.000045` Bronze, `$0.0000425` Silver, `$0.00004` Gold) per GB with a one-event minimum. The bundled CLI caps `maxTotalChargeUsd` at `maxResults * $0.0019 + $0.00005`.
