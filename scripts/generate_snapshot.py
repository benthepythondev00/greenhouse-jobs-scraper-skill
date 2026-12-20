#!/usr/bin/env python3
"""Fetch the public Apify Store metadata and write or check data/actor.json."""
from __future__ import annotations

import argparse
import json
import pathlib
import urllib.request
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "actor.json"
API_URL = "https://api.apify.com/v2/acts/benthepythondev~greenhouse-jobs-scraper"
ACTOR_URL = "https://apify.com/benthepythondev/greenhouse-jobs-scraper"


def event_price(ev: dict):
    if ev.get("eventPriceUsd") is not None:
        return ev["eventPriceUsd"]
    tiers = ev.get("eventTieredPricingUsd") or {}
    for plan in ("FREE", "BRONZE", "SILVER", "GOLD", "PLATINUM", "DIAMOND"):
        if plan in tiers:
            return tiers[plan].get("tieredEventPriceUsd")
    return None


def parse_ts(value: str | None):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def effective_pricing_info(pricing_infos: list[dict]) -> dict | None:
    infos = [info for info in pricing_infos if info.get("pricingModel")]
    if not infos:
        return None
    now = datetime.now(timezone.utc)
    effective = []
    for info in infos:
        started = parse_ts(info.get("startedAt"))
        if started is None or started <= now:
            effective.append(info)
    pool = effective or infos
    return max(pool, key=lambda info: info.get("startedAt") or info.get("createdAt") or "")


def fetch_actor() -> dict:
    req = urllib.request.Request(
        API_URL,
        headers={
            "User-Agent": "greenhouse-jobs-scraper-skill/1.0",
            "X-IE-Probe": "1",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)["data"]

    info = effective_pricing_info(data.get("pricingInfos") or [])
    pricing_model = info.get("pricingModel") if info else None
    events: dict[str, dict] = {}
    if info and pricing_model == "PAY_PER_EVENT":
        charge_events = (info.get("pricingPerEvent") or {}).get("actorChargeEvents") or {}
        for name, ev in charge_events.items():
            price = event_price(ev)
            if price is not None:
                events[name] = {
                    "event": name,
                    "price_usd": price,
                    "title": ev.get("eventTitle"),
                }
    pricing_events = [events[name] for name in sorted(events)]

    return {
        "actor": "benthepythondev/greenhouse-jobs-scraper",
        "actor_id": data.get("id"),
        "name": data.get("name"),
        "title": data.get("title"),
        "description": data.get("description"),
        "categories": data.get("categories") or [],
        "store_url": ACTOR_URL,
        "markdown_url": ACTOR_URL + ".md",
        "mcp_url": "https://mcp.apify.com/?tools=benthepythondev/greenhouse-jobs-scraper",
        "pricing_model": pricing_model,
        "pricing_effective_since": info.get("startedAt") if info else None,
        "pricing_events": pricing_events,
        "stats": {
            "total_runs": (data.get("stats") or {}).get("totalRuns"),
            "total_users": (data.get("stats") or {}).get("totalUsers"),
        },
        "generated_from": API_URL,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    snapshot = fetch_actor()
    text = json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if not OUT.is_file():
            print("missing data/actor.json")
            return 1
        current = json.loads(OUT.read_text(encoding="utf-8"))
        for key in (
            "actor",
            "actor_id",
            "name",
            "title",
            "description",
            "categories",
            "store_url",
            "markdown_url",
            "mcp_url",
            "pricing_model",
            "pricing_effective_since",
            "pricing_events",
        ):
            if current.get(key) != snapshot[key]:
                print(
                    f"drift in {key}: committed={current.get(key)!r} live={snapshot[key]!r}"
                )
                return 1
        print(
            f"ok: {snapshot['title']} matches the committed snapshot "
            f"({snapshot['actor_id']}, pricing {snapshot['pricing_model']})"
        )
        return 0
    if args.write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(text, encoding="utf-8")
        print(f"wrote {OUT}")
        return 0
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
