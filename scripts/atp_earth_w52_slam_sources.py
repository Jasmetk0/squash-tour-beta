"""Replay only the eight pinned Slam source checks from the historical handoff."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess

from beta_engine.domain.run_packages import canonical_hash
from scripts import atp_earth_w52_pinned_review as pinned

ROOT = "docs/data/tennis_research/seasons/"
COMMITS = {
    2000: "f56c1dad800d3c44c1d0e5926d5cc6423f5db3a3",
    2001: "a3451f35f7435c7a8166ef2416a33bd9d57bf327",
}
SERIES = ("australian_open", "roland_garros", "wimbledon", "us_open")
REPORT_SHA = "a428be78b13c11e8a5100e695068c10052585d982c5b6bb977cdc22ea803ae2d"
SCOPE_SHA = "e6edb813b002dee2b0e91a7ca9f80c918cc21f7f90c4a16ec0a27238022d1719"


def _inputs(report, rows):
    # The independent preflight has already authenticated all 138 identities
    # and the blocked planner input. Reuse just the fields the module reads.
    roster = [{k: row[k] for k in ("id", "category", "year")} for row in rows]
    if (canonical_hash(roster) != report["roster_sha256"] or report["status"] != "BLOCKED"
            or report["runtime_result"] != "not-executed" or report["approved_bindings_supplied"] != 0):
        raise ValueError("Partial research requires the blocked 2000–01 reference roster")
    for row in roster:
        row.update(main_slot_plan="unresolved", sporting_schedule="not-approved")
    # Keep the original slamTierStudy order. This reviews the recorded split,
    # including the change within 2001. It is not a seeding policy.
    sources, tiers = {}, {16: [], 32: []}
    for year, commit in COMMITS.items():
        for name in SERIES:
            stem = "grand_slam_" + name
            profile, opened = f"{year}/profiles/{stem}.md", f"{year}/open/{stem}.json"
            for path in (profile, opened):
                blob = pinned._git_blob(commit, ROOT + path)
                sources[path] = blob.replace(b"\r\n", b"\n").decode("utf-8")
            group = 32 if year == 2001 and name in ("wimbledon", "us_open") else 16
            tiers[group].append({"id": f"atp_{year}_{stem}", "profile_commit": commit, "profile_path": ROOT + profile})
    context = {
        "status": "REVIEW_ONLY",
        "w52_reference_review": {"scenario": {
            "schema": "atp-w52-reference-plan.v1", "source_years": list(COMMITS), "rows": roster,
            "roster_sha256": report["roster_sha256"], "status": report["status"], "runtime_result": report["runtime_result"],
        }},
        "slam_tier_study": {
            "schema": "slam-tier-study.v1", "status": "REVIEW_ONLY",
            "common": {"main": 128, "sections": 16, "section_size": 8, "qualification_seeds": 32},
            "groups": [{"main_seeds": n, "profiles": profiles} for n, profiles in tiers.items()],
        },
    }
    return {"context": context, "sources": sources}


def _summary(raw):
    # Authenticate the entire original report, including every annotation,
    # unresolved gate, cohort and authority flag, before emitting any part.
    if sha256(raw).hexdigest() != REPORT_SHA:
        raise ValueError("Grand Slam partial source report differs from the original handoff")
    data = json.loads(raw)
    if data["scope_sha256"] != SCOPE_SHA or canonical_hash(data["scope"]) != SCOPE_SHA:
        raise ValueError("Unexpected partial source scope")
    hashes = {}
    for packet in data["artifacts"]:
        digest = sha256(packet["canonical_json"].encode("utf-8")).hexdigest()
        if digest != packet["content_sha256"] or packet["status"] != "RESEARCH_ONLY":
            raise ValueError("Invalid partial source artifact")
        hashes[packet["id"]] = digest
    return {**{k: data[k] for k in (
        "status", "scope_sha256", "summary", "complete_components", "rights_and_owner_status",
        "complete_template_component_credit", "historical_edition_credit", "planned_run_slot_credit",
    )}, "report_sha256": REPORT_SHA, "source_files": 16, "artifact_digests": hashes}


def verify(directory, report, rows):
    adapter = Path(__file__).with_name("atp_earth_w52_slam_review.mjs")
    pinned._write(directory, adapter.name, adapter.read_bytes())
    private = json.dumps(_inputs(report, rows)).encode("utf-8")
    result = subprocess.run(
        ["node", adapter.name], cwd=directory, input=private, capture_output=True,
        env={k: v for k, v in os.environ.items() if k != "NODE_OPTIONS"},
    )
    if result.returncode:
        raise ValueError("Grand Slam partial source check failed")
    return _summary(result.stdout)
