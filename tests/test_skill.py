"""Offline tests for the Greenhouse Jobs Scraper agent skill package."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "greenhouse-jobs-scraper"
SKILL_MD = SKILL_DIR / "SKILL.md"
SCRIPT = SKILL_DIR / "scripts" / "query_greenhouse_jobs.py"
ACTOR_URL = "https://apify.com/benthepythondev/greenhouse-jobs-scraper"
MCP_URL = "https://mcp.apify.com/?tools=benthepythondev/greenhouse-jobs-scraper"
BASE_FIELDS = {
    "job_id", "job_title", "company_name", "company_token", "job_description",
    "location", "remote_flag", "employment_type", "employmentTypeSource",
    "departments", "posted_date", "job_url", "source", "scraped_at",
}
REMOTE_FIELDS = {"remote_scope", "is_hybrid", "visa_sponsorship", "timezone_requirement"}
PROHIBITED = (
    "github.io", "checkout.stripe.com", "buy.stripe.com", "gumroad.com",
    "rapidapi.com", "paypal.com", "api.market", "whop.com",
)

sys.path.insert(0, str(SKILL_DIR / "scripts"))
sys.path.insert(0, str(ROOT / "scripts"))
import query_greenhouse_jobs as q  # noqa: E402
import generate_snapshot as gs  # noqa: E402


class FrontmatterTests(unittest.TestCase):
    def setUp(self):
        self.text = SKILL_MD.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", self.text, re.S)
        self.assertIsNotNone(m, "SKILL.md must start with YAML frontmatter")
        self.meta = {}
        for line in m.group(1).splitlines():
            key, _, value = line.partition(":")
            self.meta[key.strip()] = value.strip()
        self.body = m.group(2)

    def test_name_format(self):
        self.assertEqual(self.meta.get("name"), "greenhouse-jobs-scraper")
        self.assertRegex(self.meta["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertLessEqual(len(self.meta["name"]), 64)

    def test_description(self):
        desc = self.meta.get("description", "")
        self.assertTrue(20 <= len(desc) <= 1024, len(desc))
        for word in ("Greenhouse", "jobs", "remote", "description", "Apify"):
            self.assertIn(word, desc)

    def test_license(self):
        self.assertEqual(self.meta.get("license"), "MIT")
        self.assertIn("MIT License", (ROOT / "LICENSE").read_text(encoding="utf-8"))

    def test_progressive_disclosure(self):
        self.assertLess(len(self.text.splitlines()), 220)
        self.assertIn("references/actor-inputs.md", self.body)
        self.assertIn("references/output-fields.md", self.body)
        self.assertIn("references/greenhouse-data-notes.md", self.body)
        self.assertIn("examples/real-sample-output.json", self.body)
        self.assertIn("examples/input-stripe-engineer.json", self.body)

    def test_public_prose_hygiene(self):
        for path in [
            SKILL_MD,
            ROOT / "README.md",
            ROOT / "llms.txt",
            SKILL_DIR / "references" / "actor-inputs.md",
            SKILL_DIR / "references" / "output-fields.md",
            SKILL_DIR / "references" / "greenhouse-data-notes.md",
        ]:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", text, f"em dash in {path.name}")
            self.assertNotIn("\u2013", text, f"en dash in {path.name}")
            low = text.lower()
            for bad in PROHIBITED:
                self.assertNotIn(bad, low, f"{bad} in {path.name}")

    def test_attribution_and_cost(self):
        self.assertIn(ACTOR_URL, self.text)
        self.assertIn(MCP_URL, self.text)
        self.assertIn("0.0019", self.text)
        self.assertIn("maxTotalChargeUsd", self.text)
        self.assertIn("2026-12-20", self.text)
        self.assertIn("maxResults", self.text)
        self.assertIn("companies", self.text)
        self.assertIn("includeDescription", self.text)
        self.assertIn("remoteScope", self.text)

    def test_documented_input_traps(self):
        refs = (SKILL_DIR / "references" / "actor-inputs.md").read_text(encoding="utf-8")
        notes = (SKILL_DIR / "references" / "greenhouse-data-notes.md").read_text(encoding="utf-8")
        out = (SKILL_DIR / "references" / "output-fields.md").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for text in (self.body, refs, readme):
            self.assertIn("maxResults", text)
            self.assertIn("companies", text)
            self.assertIn("no_results", text)
        self.assertIn("zzzzqqqnoresult998877", refs)
        self.assertIn("zzzz-no-such-board-xyz", refs)
        self.assertIn("boards-api.greenhouse.io", refs)
        self.assertIn("api.greenhouse.io", refs)
        self.assertIn("404", refs)
        self.assertIn("includeDescription", refs)
        self.assertIn("remoteScope", refs)
        self.assertIn("5000", refs)
        self.assertIn("country:US", refs)
        self.assertIn("Stripe", notes)
        self.assertIn("updated_at", out)
        self.assertIn("no_results", out)
        self.assertIn("null", out)
        self.assertIn("absolute_url", out)
        self.assertIn("boards.greenhouse.io", notes)

    def test_output_field_table_covers_all_fields(self):
        out = (SKILL_DIR / "references" / "output-fields.md").read_text(encoding="utf-8")
        skill = self.body
        for field in BASE_FIELDS | REMOTE_FIELDS:
            self.assertIn(f"`{field}`", out, field)
            self.assertIn(f"`{field}`", skill, field)


class ScriptTests(unittest.TestCase):
    def args(self, **over):
        base = dict(
            companies=["stripe"], keywords=["engineer"], location="",
            remote_only=False, max_results=3, include_description=False,
            remote_scope="", contains="", job_id="", filter_company="",
            location_contains="", department_contains="", employment_type="",
            visa="", hybrid=False, no_hybrid=False, exclude_no_results=False,
            sort="", max_charge_usd=None, timeout=300, token=None,
            dry_run=True, output=None,
        )
        base.update(over)
        return argparse.Namespace(**base)

    def test_payload_and_validation(self):
        self.assertEqual(q.build_payload(self.args()), {
            "companies": ["stripe"],
            "keywords": ["engineer"],
            "location": "",
            "remoteOnly": False,
            "maxResults": 3,
            "includeDescription": False,
            "remoteScope": "",
        })
        self.assertEqual(q.build_payload(self.args(
            companies=["  Stripe ", "AIRBNB", "stripe"],
            keywords=["  senior ", "engineer", "senior"],
            location="  remote  ",
            remote_only=True,
            max_results=5000,
            include_description=True,
            remote_scope="COUNTRY:US,CA",
        )), {
            "companies": ["stripe", "airbnb"],
            "keywords": ["senior", "engineer"],
            "location": "remote",
            "remoteOnly": True,
            "maxResults": 5000,
            "includeDescription": True,
            "remoteScope": "country:US,CA",
        })
        self.assertEqual(q.build_payload(self.args(
            companies=[], keywords=[], max_results=1, remote_scope="region:EMEA",
        ))["remoteScope"], "region:EMEA")
        for bad in (
            dict(companies=["bad token"]),
            dict(companies=[f"c{i}" for i in range(51)]),
            dict(keywords=["   "]),
            dict(keywords=[f"k{i}" for i in range(51)]),
            dict(max_results=0),
            dict(max_results=5001),
            dict(remote_scope="planet:mars"),
            dict(remote_scope="country:"),
        ):
            with self.assertRaises(ValueError, msg=str(bad)):
                q.build_payload(self.args(**bad))

    def test_cost_cap(self):
        self.assertEqual(q.cost_cap({"maxResults": 1}, None), 0.00195)
        self.assertEqual(q.cost_cap({"maxResults": 3}, None), 0.00575)
        self.assertEqual(q.cost_cap({"maxResults": 5}, None), 0.00955)
        self.assertEqual(q.cost_cap({"maxResults": 10}, None), 0.01905)
        self.assertEqual(q.cost_cap({"maxResults": 100}, None), 0.19005)
        self.assertEqual(q.cost_cap({"maxResults": 1000}, None), 1.90005)
        self.assertEqual(q.cost_cap({"maxResults": 10}, 0.05), 0.05)
        with self.assertRaises(ValueError):
            q.cost_cap({"maxResults": 10}, 0)
        with self.assertRaises(ValueError):
            q.cost_cap({"maxResults": 10}, -1)

    def test_dry_run_cli(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--company", "stripe", "--keyword", "engineer",
             "--max-results", "5", "--dry-run"],
            capture_output=True, text=True, check=True,
        )
        out = json.loads(proc.stdout)
        self.assertTrue(out["dry_run"])
        self.assertEqual(out["body"], {
            "companies": ["stripe"],
            "keywords": ["engineer"],
            "location": "",
            "remoteOnly": False,
            "maxResults": 5,
            "includeDescription": False,
            "remoteScope": "",
        })
        self.assertEqual(out["max_total_charge_usd"], 0.00955)
        self.assertEqual(out["estimated_cost_usd"], 0.00955)
        self.assertNotIn("APIFY_TOKEN=", proc.stdout)
        self.assertNotIn("Bearer apif", proc.stdout)
        self.assertIn("0.0019", out["note"])

        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--company", "stripe,airbnb",
             "--keyword", "senior", "--keyword", "engineer", "--location", "remote",
             "--remote-only", "--max-results", "3", "--include-description",
             "--remote-scope", "country:US", "--contains", "engineer",
             "--job-id", "8144196", "--filter-company", "stripe",
             "--location-contains", "remote", "--department-contains", "Eng",
             "--employment-type", "Full-time", "--visa", "unspecified",
             "--no-hybrid", "--exclude-no-results", "--sort", "posted", "--dry-run"],
            capture_output=True, text=True, check=True,
        )
        out = json.loads(proc.stdout)
        self.assertEqual(out["body"], {
            "companies": ["stripe", "airbnb"],
            "keywords": ["senior", "engineer"],
            "location": "remote",
            "remoteOnly": True,
            "maxResults": 3,
            "includeDescription": True,
            "remoteScope": "country:US",
        })
        self.assertEqual(out["max_total_charge_usd"], 0.00575)
        self.assertEqual(out["local_filters"], {
            "contains": "engineer",
            "job_id": "8144196",
            "filter_company": "stripe",
            "location_contains": "remote",
            "department_contains": "Eng",
            "employment_type": "Full-time",
            "visa": "unspecified",
            "hybrid": False,
            "exclude_no_results": True,
            "sort": "posted",
        })

    def test_invalid_options_cli(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--company", "stripe",
             "--max-results", "5001", "--dry-run"],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("between 1 and 5000", proc.stderr)

        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--company", "stripe",
             "--remote-scope", "planet:mars", "--dry-run"],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("remote-scope", proc.stderr)

        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--company", "bad token", "--dry-run"],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("invalid company token", proc.stderr)

        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--company", "stripe",
             "--hybrid", "--no-hybrid", "--dry-run"],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("--hybrid", proc.stderr)

    def test_missing_token_exits_2(self):
        env = {k: v for k, v in os.environ.items() if k != "APIFY_TOKEN"}
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--company", "stripe", "--max-results", "1"],
            capture_output=True, text=True, env=env,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("APIFY_TOKEN", proc.stderr)

    def test_local_filters(self):
        rows = [
            {"job_id": "1", "job_title": "Senior Engineer", "company_name": "Stripe",
             "company_token": "stripe", "location": "Remote (US)",
             "departments": ["Eng", "Payments"], "employment_type": "Full-time",
             "visa_sponsorship": "yes", "is_hybrid": False,
             "posted_date": "2026-12-15T10:00:00-05:00"},
            {"job_id": "2", "job_title": "Product Manager", "company_name": "Airbnb",
             "company_token": "airbnb", "location": "San Francisco, CA",
             "departments": ["Product"], "employment_type": None,
             "visa_sponsorship": "no", "is_hybrid": True,
             "posted_date": "2026-12-14T10:00:00-05:00"},
            {"job_id": "3", "job_title": "Contract Designer", "company_name": "Stripe",
             "company_token": "stripe", "location": "London",
             "departments": [], "employment_type": "Contract",
             "posted_date": None},
            {"status": "no_results",
             "message": "The run finished and found no results for this input."},
        ]
        ids = lambda result: [r.get("job_id") for r in result]
        self.assertEqual(ids(q.local_filters(rows, contains="stripe")), ["1", "3"])
        self.assertEqual(ids(q.local_filters(rows, job_id="2")), ["2"])
        self.assertEqual(ids(q.local_filters(rows, filter_company="airbnb")), ["2"])
        self.assertEqual(ids(q.local_filters(rows, location_contains="REMOTE")), ["1"])
        self.assertEqual(ids(q.local_filters(rows, department_contains="eng")), ["1"])
        self.assertEqual(ids(q.local_filters(rows, employment_type="Full-time")), ["1"])
        self.assertEqual(ids(q.local_filters(rows, visa="no")), ["2"])
        self.assertEqual(ids(q.local_filters(rows, hybrid=True)), ["2"])
        self.assertEqual(ids(q.local_filters(rows, hybrid=False)), ["1"])
        self.assertEqual(ids(q.local_filters(rows, exclude_no_results=True)), ["1", "2", "3"])
        self.assertEqual(ids(q.local_filters(rows, exclude_no_results=True, sort="title")), ["3", "2", "1"])
        self.assertEqual(ids(q.local_filters(rows, exclude_no_results=True, sort="company")), ["2", "3", "1"])
        self.assertEqual(ids(q.local_filters(rows, exclude_no_results=True, sort="location")), ["3", "1", "2"])
        self.assertEqual(ids(q.local_filters(rows, exclude_no_results=True, sort="posted")), ["2", "1", "3"])
        self.assertEqual(ids(q.local_filters(rows, exclude_no_results=True, sort="posted-desc")), ["1", "2", "3"])
        self.assertEqual(q.local_filters(rows, contains="no-such-text"), [])


class BundleTests(unittest.TestCase):
    def test_snapshot_contract(self):
        snap = json.loads((ROOT / "data" / "actor.json").read_text(encoding="utf-8"))
        self.assertEqual(snap["actor"], "benthepythondev/greenhouse-jobs-scraper")
        self.assertEqual(snap["store_url"], ACTOR_URL)
        self.assertEqual(snap["actor_id"], "HN8pSRqEKoUIcWVcS")
        self.assertEqual(snap["name"], "greenhouse-jobs-scraper")
        self.assertEqual(snap["mcp_url"], MCP_URL)
        self.assertEqual(snap["pricing_model"], "PAY_PER_EVENT")
        self.assertEqual(
            [event["price_usd"] for event in snap["pricing_events"]],
            [5e-05, 0.0019],
        )
        self.assertTrue(snap["pricing_effective_since"].startswith("2026-11-09"))
        self.assertIn("Greenhouse Jobs Scraper", snap["title"])
        self.assertIn("JOBS", snap["categories"])

    def test_effective_pricing_picks_latest_started_entry(self):
        infos = [
            {"pricingModel": "PRICE_PER_DATASET_ITEM", "pricePerUnitUsd": 0.001,
             "startedAt": "2026-01-10T15:00:36.893Z"},
            {"pricingModel": "PAY_PER_EVENT", "startedAt": "2026-02-08T12:51:30.562Z",
             "pricingPerEvent": {"actorChargeEvents": {
                 "apify-default-dataset-item": {"eventPriceUsd": 0.003},
             }}},
            {"pricingModel": "PAY_PER_EVENT", "startedAt": "2026-11-09T20:33:25.000Z",
             "pricingPerEvent": {"actorChargeEvents": {
                 "apify-default-dataset-item": {"eventTieredPricingUsd": {
                     "FREE": {"tieredEventPriceUsd": 0.0019},
                     "GOLD": {"tieredEventPriceUsd": 0.00152}}},
                 "apify-actor-start": {"eventTieredPricingUsd": {
                     "FREE": {"tieredEventPriceUsd": 0.00005}}},
             }}},
            {"pricingModel": "PAY_PER_EVENT", "startedAt": "2099-01-01T00:00:00.000Z",
             "pricingPerEvent": {"actorChargeEvents": {
                 "apify-default-dataset-item": {"eventPriceUsd": 0.5}}}},
        ]
        info = gs.effective_pricing_info(infos)
        self.assertEqual(info["startedAt"], "2026-11-09T20:33:25.000Z")
        self.assertEqual(gs.event_price(
            info["pricingPerEvent"]["actorChargeEvents"]["apify-default-dataset-item"]
        ), 0.0019)
        self.assertIsNone(gs.effective_pricing_info([]))

    def test_sample_output(self):
        rows = json.loads(
            (SKILL_DIR / "examples" / "real-sample-output.json").read_text(encoding="utf-8")
        )
        self.assertEqual(len(rows), 3)
        for row in rows:
            self.assertEqual(set(row), BASE_FIELDS)
            self.assertTrue(set(row).isdisjoint(REMOTE_FIELDS))
            self.assertEqual(row["company_token"], "stripe")
            self.assertEqual(row["company_name"], "Stripe")
            self.assertEqual(row["source"], "Greenhouse")
            self.assertEqual(row["job_description"], "")
            self.assertFalse(row["remote_flag"])
            self.assertTrue(row["job_url"].startswith("https://stripe.com/jobs/search?gh_jid="))
            self.assertTrue(row["posted_date"].endswith("-05:00"))
            self.assertFalse(row["scraped_at"].endswith(("Z", "+00:00")))
        self.assertEqual(rows[0]["job_id"], "8144196")
        self.assertEqual(rows[0]["job_title"], "AI Engineer")
        self.assertEqual(rows[0]["location"], "Chicago")
        self.assertIsNone(rows[0]["employment_type"])
        self.assertIsNone(rows[0]["employmentTypeSource"])
        self.assertEqual(rows[0]["departments"], ["1155 SA Transformation"])

    def test_input_example(self):
        inp = json.loads(
            (SKILL_DIR / "examples" / "input-stripe-engineer.json").read_text(encoding="utf-8")
        )
        self.assertEqual(inp, {
            "companies": ["stripe"],
            "keywords": ["engineer"],
            "maxResults": 3,
        })

    def test_docs_install_and_links(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        for text in (readme, llms):
            self.assertIn(
                "npx skills add benthepythondev00/greenhouse-jobs-scraper-skill", text
            )
            self.assertIn(ACTOR_URL, text)
            self.assertIn(MCP_URL, text)

    def test_no_prohibited_links_in_bundle(self):
        for path in ROOT.rglob("*"):
            if not path.is_file() or "tests" in path.parts or path.suffix == ".pyc":
                continue
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
            for needle in PROHIBITED:
                self.assertNotIn(needle, text, f"{needle} in {path.relative_to(ROOT)}")


if __name__ == "__main__":
    unittest.main()
