#!/usr/bin/env python3
"""Run the Greenhouse Jobs Scraper Apify Actor from the command line.

Standard library only. Prints job rows as JSON. Use --dry-run to see the
exact request and charge cap without making a call. Local filters run after
the Actor returns rows and do not add cost.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

ACTOR = "benthepythondev~greenhouse-jobs-scraper"
API_BASE = "https://api.apify.com/v2"
# Live Store pricing on 2026-12-20: PAY_PER_EVENT since 2026-11-09 with the
# Apify Free plan at $0.0019 per saved job and $0.00005 per Actor Start event.
# Higher plans pay less per event; this cap stays safe on the Free plan.
# shortcut: fixed Free-plan rates, refresh when the live pricing record changes.
PRICE_PER_RESULT_USD = 0.0019
START_PRICE_USD = 0.00005
MAX_RESULTS_LIMIT = 5000
MAX_COMPANIES = 50
MAX_KEYWORDS = 50
COMPANY_TOKEN = re.compile(r"^[a-z0-9_-]+$")
SCOPE_PLACE = re.compile(r"^(country|region):([A-Za-z0-9_-]+(?:,[A-Za-z0-9_-]+)*)$", re.IGNORECASE)


def build_payload(args: argparse.Namespace) -> dict:
    companies = []
    for raw in args.companies or []:
        token = str(raw).strip().lower()
        if not token:
            continue
        if not COMPANY_TOKEN.match(token):
            raise ValueError(
                f"invalid company token {raw!r}; use the lowercase Greenhouse board "
                "slug such as 'stripe' (letters, digits, hyphen, underscore)"
            )
        if token not in companies:
            companies.append(token)
    if len(companies) > MAX_COMPANIES:
        raise ValueError(
            f"--company accepts at most {MAX_COMPANIES} tokens; the Actor input "
            "schema rejects longer lists"
        )

    keywords = []
    for raw in args.keywords or []:
        keyword = str(raw).strip()
        if not keyword:
            raise ValueError("--keyword must be non-empty")
        if keyword not in keywords:
            keywords.append(keyword)
    if len(keywords) > MAX_KEYWORDS:
        raise ValueError(
            f"--keyword accepts at most {MAX_KEYWORDS} values; the Actor input "
            "schema rejects longer lists"
        )

    if not 1 <= args.max_results <= MAX_RESULTS_LIMIT:
        raise ValueError(
            f"--max-results must be between 1 and {MAX_RESULTS_LIMIT}; the Actor "
            "input schema rejects values outside that range"
        )

    location = (args.location or "").strip()

    scope = (args.remote_scope or "").strip()
    if scope:
        lower = scope.lower()
        if lower in ("worldwide", "unspecified", "country", "region"):
            scope = lower
        else:
            match = SCOPE_PLACE.match(scope)
            if not match:
                raise ValueError(
                    "--remote-scope must be worldwide, unspecified, country, region, "
                    "country:US (or country:US,CA), or region:EMEA"
                )
            scope = match.group(1).lower() + ":" + match.group(2)

    return {
        "companies": companies,
        "keywords": keywords,
        "location": location,
        "remoteOnly": bool(args.remote_only),
        "maxResults": args.max_results,
        "includeDescription": bool(args.include_description),
        "remoteScope": scope,
    }


def cost_cap(payload: dict, max_charge_usd: float | None) -> float:
    if max_charge_usd is not None:
        if max_charge_usd <= 0:
            raise ValueError("--max-charge-usd must be greater than 0")
        return round(max_charge_usd, 5)
    estimate = payload["maxResults"] * PRICE_PER_RESULT_USD + START_PRICE_USD
    return round(max(START_PRICE_USD, estimate), 5)


def _text(value) -> str:
    if isinstance(value, list):
        return " ".join(str(item) for item in value)
    return str(value or "")


def local_filters(
    rows: list,
    contains: str = "",
    job_id: str = "",
    filter_company: str = "",
    location_contains: str = "",
    department_contains: str = "",
    employment_type: str = "",
    visa: str = "",
    hybrid: bool | None = None,
    exclude_no_results: bool = False,
    sort: str = "",
) -> list:
    needle = (contains or "").strip().lower()
    wanted_id = (job_id or "").strip()
    wanted_company = (filter_company or "").strip().lower()
    location_needle = (location_contains or "").strip().lower()
    department_needle = (department_contains or "").strip().lower()
    wanted_type = (employment_type or "").strip().lower()
    wanted_visa = (visa or "").strip().lower()

    kept = []
    for row in rows:
        if exclude_no_results and row.get("status") == "no_results":
            continue
        if wanted_id and str(row.get("job_id") or "") != wanted_id:
            continue
        if wanted_company and str(row.get("company_token") or "").lower() != wanted_company:
            continue
        if needle:
            haystack = " ".join(
                _text(row.get(key))
                for key in ("job_title", "company_name", "location", "departments")
            ).lower()
            if needle not in haystack:
                continue
        if location_needle and location_needle not in str(row.get("location") or "").lower():
            continue
        if department_needle:
            departments = row.get("departments") or []
            if not any(department_needle in str(item).lower() for item in departments):
                continue
        if wanted_type and str(row.get("employment_type") or "").lower() != wanted_type:
            continue
        if wanted_visa and str(row.get("visa_sponsorship") or "").lower() != wanted_visa:
            continue
        if hybrid is not None and row.get("is_hybrid") is not hybrid:
            continue
        kept.append(row)

    if sort == "title":
        kept.sort(key=lambda row: str(row.get("job_title") or "").lower())
    elif sort == "company":
        kept.sort(key=lambda row: (
            str(row.get("company_name") or "").lower(),
            str(row.get("job_title") or "").lower(),
        ))
    elif sort == "location":
        kept.sort(key=lambda row: str(row.get("location") or "").lower())
    elif sort in ("posted", "posted-desc"):
        dated = [row for row in kept if row.get("posted_date")]
        undated = [row for row in kept if not row.get("posted_date")]
        dated.sort(key=lambda row: str(row.get("posted_date")), reverse=sort == "posted-desc")
        kept = dated + undated
    return kept


def run_request(
    payload: dict,
    cap: float,
    timeout: int,
    token: str,
    base: str = API_BASE,
) -> list:
    query = urllib.parse.urlencode({"timeout": timeout, "maxTotalChargeUsd": cap})
    url = f"{base}/acts/{ACTOR}/run-sync-get-dataset-items?{query}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "greenhouse-jobs-scraper-skill/1.0",
            "X-IE-Probe": "1",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout + 30) as resp:
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:600]
        raise RuntimeError(f"Apify API HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Apify API request failed: {exc.reason}") from exc
    data = json.loads(body) if body.strip() else []
    if not isinstance(data, list):
        raise RuntimeError(f"unexpected Apify response: {body[:400]}")
    return data


def _split(values: list[str] | None) -> list[str]:
    out = []
    for value in values or []:
        out.extend(part.strip() for part in str(value).split(",") if part.strip())
    return out


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Run the Greenhouse Jobs Scraper Apify Actor and print JSON job rows.",
        epilog=(
            "Cost: the live Store pricing record on 2026-12-20 is PAY_PER_EVENT, "
            "$0.0019 per saved job on the Apify Free plan plus a $0.00005 Actor "
            "Start event. The default maxTotalChargeUsd cap uses maxResults * "
            "$0.0019 + $0.00005. Higher Apify plans pay less per event. A filtered "
            "run that matches nothing saves one no_results sentinel row."
        ),
    )
    p.add_argument("--company", action="append", default=[],
                   help="Greenhouse board token such as 'stripe'. Repeat or comma-separate for several boards. Omit to use the Actor's default, stripe.")
    p.add_argument("--keyword", action="append", default=[],
                   help="Filter jobs whose title contains this text. Repeat for several keywords.")
    p.add_argument("--location", default="",
                   help="Filter jobs whose location contains this text, e.g. 'remote' or 'New York'.")
    p.add_argument("--remote-only", action="store_true",
                   help="Keep only jobs whose location string contains 'remote'.")
    p.add_argument("--max-results", type=int, default=5,
                   help="Maximum job rows to request (1-5000, default 5).")
    p.add_argument("--include-description", action="store_true",
                   help="Include the full job description and the four remote eligibility fields.")
    p.add_argument("--remote-scope", default="",
                   help="Remote scope filter: worldwide, unspecified, country, region, country:US or region:EMEA.")
    p.add_argument("--contains", default="",
                   help="Local filter: keep rows whose title, company, location or departments contain this text.")
    p.add_argument("--job-id", default="",
                   help="Local filter: keep the row with this exact job_id.")
    p.add_argument("--filter-company", default="",
                   help="Local filter: keep rows whose company_token matches this exact token.")
    p.add_argument("--location-contains", default="",
                   help="Local filter: keep rows whose location contains this text.")
    p.add_argument("--department-contains", default="",
                   help="Local filter: keep rows with a department containing this text.")
    p.add_argument("--employment-type", default="",
                   choices=["", "Full-time", "Part-time", "Contract", "Internship", "Temporary"],
                   help="Local filter: keep rows with this employment_type value.")
    p.add_argument("--visa", default="",
                   choices=["", "yes", "no", "unspecified"],
                   help="Local filter: keep rows with this visa_sponsorship value (needs include-description or remote-scope).")
    p.add_argument("--hybrid", action="store_true",
                   help="Local filter: keep rows where is_hybrid is true.")
    p.add_argument("--no-hybrid", action="store_true",
                   help="Local filter: keep rows where is_hybrid is false.")
    p.add_argument("--exclude-no-results", action="store_true",
                   help="Local filter: drop the no_results sentinel row.")
    p.add_argument("--sort", default="", choices=["", "title", "company", "location", "posted", "posted-desc"],
                   help="Local sort order.")
    p.add_argument("--max-charge-usd", type=float,
                   help="Explicit maxTotalChargeUsd cap. Default is maxResults * $0.0019 + $0.00005.")
    p.add_argument("--timeout", type=int, default=300,
                   help="Apify run timeout in seconds (default 300).")
    p.add_argument("--token", default=None,
                   help="Apify API token. Defaults to the APIFY_TOKEN environment variable.")
    p.add_argument("--dry-run", action="store_true",
                   help="Print the request body and cost cap without calling Apify.")
    p.add_argument("--output", default=None,
                   help="Write the returned JSON rows to this file.")
    args = p.parse_args(argv)
    args.companies = _split(args.company)
    args.keywords = _split(args.keyword)
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    hybrid = True if args.hybrid else (False if args.no_hybrid else None)
    if args.hybrid and args.no_hybrid:
        print("error: --hybrid and --no-hybrid cannot both be set", file=sys.stderr)
        return 2
    try:
        payload = build_payload(args)
        cap = cost_cap(payload, args.max_charge_usd)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    estimate = round(payload["maxResults"] * PRICE_PER_RESULT_USD + START_PRICE_USD, 5)

    if args.dry_run:
        print(json.dumps({
            "dry_run": True,
            "actor": ACTOR,
            "body": payload,
            "max_total_charge_usd": cap,
            "estimated_cost_usd": estimate,
            "local_filters": {
                "contains": (args.contains or "").strip(),
                "job_id": (args.job_id or "").strip(),
                "filter_company": (args.filter_company or "").strip(),
                "location_contains": (args.location_contains or "").strip(),
                "department_contains": (args.department_contains or "").strip(),
                "employment_type": args.employment_type,
                "visa": args.visa,
                "hybrid": hybrid,
                "exclude_no_results": bool(args.exclude_no_results),
                "sort": args.sort,
            },
            "note": (
                "The live Store pricing record on 2026-12-20 is PAY_PER_EVENT: "
                "$0.0019 per saved job on the Apify Free plan plus a $0.00005 Actor "
                "Start event. Higher Apify plans pay less per event. The cap uses "
                "the Free-plan rate. A filtered run that matches nothing saves one "
                "no_results sentinel row. Local filters run after the paid Actor "
                "call and do not add cost."
            ),
        }, indent=2))
        return 0

    token = args.token or os.environ.get("APIFY_TOKEN")
    if not token:
        print("error: set APIFY_TOKEN or pass --token", file=sys.stderr)
        return 2
    try:
        rows = run_request(payload, cap, args.timeout, token)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    raw_count = len(rows)
    rows = local_filters(
        rows,
        contains=args.contains,
        job_id=args.job_id,
        filter_company=args.filter_company,
        location_contains=args.location_contains,
        department_contains=args.department_contains,
        employment_type=args.employment_type,
        visa=args.visa,
        hybrid=hybrid,
        exclude_no_results=args.exclude_no_results,
        sort=args.sort,
    )
    if raw_count == 0:
        print(
            "warning: the Actor returned 0 rows; a filtered run with no match "
            "normally returns one no_results sentinel row",
            file=sys.stderr,
        )
    text = json.dumps(rows, indent=2, ensure_ascii=False)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        print(f"wrote {len(rows)} rows to {args.output}", file=sys.stderr)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
