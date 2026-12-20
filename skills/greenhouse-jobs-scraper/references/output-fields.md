# Output fields

Every matching job becomes one JSON object in the default dataset. The base row has 14 fields. Four remote eligibility fields are added only when `includeDescription` or `remoteScope` is set. The fields and rules below come from live runs on build 1.0.20 on 2026-12-20.

| Field | Type | Source in API or code | Notes |
| --- | --- | --- | --- |
| `job_id` | string | Greenhouse `id` | Converted to a string, e.g. `8144196`. Stable key for the job on that board. |
| `job_title` | string | Greenhouse `title` | Role title as written; trailing spaces are kept when the board sends them. Falls back to `Unknown` when missing. |
| `company_name` | string | API `company_name`, else title-cased board token | Usually the title-cased token, e.g. `stripe` becomes `Stripe`. |
| `company_token` | string | Input board token | Lowercase slug after stripping characters outside letters, digits, hyphen and underscore. |
| `job_description` | string | Greenhouse `content` | HTML tags removed, HTML entities unescaped, whitespace collapsed. Empty string `""` unless `includeDescription` is true. |
| `location` | string | Greenhouse `location.name` | Board location text, e.g. `Chicago` or `Seattle, WA; San Francisco, CA; New York City, NY`. Falls back to `Unknown`. |
| `remote_flag` | boolean | `location` lowercased contains `remote` | True when the location string itself names remote. It does not read the description. |
| `employment_type` | string or null | Board metadata, then title, then description phrase | `Full-time`, `Part-time`, `Contract`, `Internship`, `Temporary`, or the board label. `null` when no source states a type (Stripe rows returned `null`). |
| `employmentTypeSource` | string or null | Which rule matched | `metadata`, `title`, `description` or `null`. |
| `departments` | array of strings | Greenhouse `departments[].name` | Team or department names, e.g. `["8215 Identity - Eng"]`. Empty list when none. |
| `posted_date` | string or null | Greenhouse `updated_at` | ISO 8601 with the board's offset, e.g. `2026-12-15T17:31:45-05:00`. Last update time, not first post time. |
| `job_url` | string | Greenhouse `absolute_url`, else `https://boards.greenhouse.io/{token}/jobs/{id}` | Often the company's own careers URL, e.g. `https://stripe.com/jobs/search?gh_jid=8144196`. |
| `source` | string | Fixed label | Always `Greenhouse`. |
| `scraped_at` | string | Actor clock | Naive UTC timestamp from `datetime.utcnow().isoformat()`, with no `Z` or offset, e.g. `2026-12-20T00:09:52.661432`. |
| `remote_scope` | string | Keyword rules over location and description | Added with `includeDescription` or `remoteScope`. `worldwide`, `unspecified`, `country:US`, `country:US,CA`, `region:EMEA` and similar. |
| `is_hybrid` | boolean | Hybrid phrase or office-days rule | Added with `includeDescription` or `remoteScope`. |
| `visa_sponsorship` | string | Visa phrase rules over location and description | Added with `includeDescription` or `remoteScope`. `yes`, `no` or `unspecified`. |
| `timezone_requirement` | string or null | Timezone phrase rule | Added with `includeDescription` or `remoteScope`. The matched phrase, e.g. `UTC+1 to UTC+3`, or `null`. |

## Parsing and cleaning rules

- **Description:** HTML tags become spaces, entities are unescaped, repeated whitespace collapses. Only saved when `includeDescription` is true; otherwise the value is `""` but the cleaned text still feeds `employment_type`, `remote_scope`, `is_hybrid`, `visa_sponsorship` and `timezone_requirement`.
- **Employment type:** board metadata entries whose name matches `employment`, `job type` or `commitment` win first. Next comes a keyword in the title (`intern`, `contract`, `part-time`, `temporary` or `fixed-term`, `full-time`, `regular` or `permanent`). Last is a role phrase near the start of the description such as `full-time role`; bare words like `contract renewals` do not count. Unknown gives `(None, None)`.
- **Departments:** list of names from the board. Empty when the board sends none.
- **Location:** the board's `location.name`; empty or missing becomes `Unknown`.
- **Job URL:** the board's `absolute_url` when present; otherwise built from the token and job ID.
- **Remote fields:** computed only when `includeDescription` or `remoteScope` is truthy. `remote_flag` stays independent and always appears on the base row.

## Remote eligibility field rules

- `remote_scope`: a country, region, US state or Canadian province named in the location sets a restricted scope; a worldwide word in the location sets `worldwide`. A clear employer sentence in the description (`must be based in`, `authorized to work in`, `open to candidates in`, `US only`) overrides the location. Otherwise `unspecified`. Place lists become `country:US,CA` or `region:EMEA`; region aliases include EMEA, APAC, Americas, Europe, EU and LATAM.
- `is_hybrid`: true when location or description says `hybrid` or names days per week in an office, such as `2 days a week in the office`.
- `visa_sponsorship`: `no` when the text says the employer cannot or will not sponsor, `yes` when it offers sponsorship, otherwise `unspecified`. A refusal wins over a general offer.
- `timezone_requirement`: the matched timezone phrase such as `UTC+1 to UTC+3` or `overlap 4 hours of CET`, else `null`.
- These are plain keyword rules with no model. Read the description before relying on a borderline value.

## No-results sentinel row

A filtered run that matches no jobs saves one row instead of an empty dataset:

```json
{
  "status": "no_results",
  "message": "The run finished and found no results for this input."
}
```

Check `row.get("status") == "no_results"` or use `--exclude-no-results` in the bundled CLI. The row has none of the job fields.

## What the Actor does not return

The Actor reads Greenhouse board metadata and optional description text. It does not return:

- salary ranges, compensation currency or pay period
- first-posted date (only `updated_at`)
- applicant counts, seniority level or years of experience
- hiring manager, recruiter or company website
- jobs from other ATS platforms such as Lever, Ashby, Workable, SmartRecruiters or Comeet

For salary or first-posted data, parse the description or use another Apify Actor. For roles across boards, combine this Actor with [Remote Jobs Aggregator](https://apify.com/benthepythondev/remote-jobs-aggregator) or [ATS Jobs Aggregator](https://apify.com/benthepythondev/ats-jobs-aggregator).

## Sample rows

[../examples/real-sample-output.json](../examples/real-sample-output.json) contains three rows returned by a live run on 2026-12-20 with input `{"companies":["stripe"],"keywords":["engineer"],"maxResults":3}`:

1. `8144196`: `AI Engineer`, Stripe, `Chicago`, posted `2026-12-15T17:31:45-05:00`, apply URL `https://stripe.com/jobs/search?gh_jid=8144196`.
2. `8239006`: `Android BSP Engineer`, Stripe, `Taipei, Taiwan`, posted `2026-12-15T17:30:24-05:00`.
3. `8311069`: `Android Engineer, Identity `, Stripe, `Seattle, WA; San Francisco, CA; New York City, NY`, posted `2026-12-15T17:31:49-05:00`.

A second live run with `includeDescription: true` and `remoteScope: "country:US"` returned rows whose extra fields looked like `"remote_scope": "country:US"`, `"is_hybrid": false`, `"visa_sponsorship": "unspecified"`, `"timezone_requirement": null`, with full descriptions of about 4,000 to 4,900 characters. Job lists change daily, so treat these rows as a dated sample of the shape, not a live quote.
