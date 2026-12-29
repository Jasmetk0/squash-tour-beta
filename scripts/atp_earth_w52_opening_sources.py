"""Recheck the original 2000 paired-count study in the private W52 reference scope."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess

from beta_engine.domain.run_packages import canonical_hash
from scripts import atp_earth_w52_pinned_review as pinned
from scripts import atp_earth_w52_slam_sources as slam

INDEX = "1551efbe9883d9b511ddb6b5d6868db662425e1d0d8394fa9d270efd1493840d"
STUDY = "9c2040fe3dd9f387c44026762d2c7376f41c64a8ba44791ef90daf587703f5e5"
EVIDENCE = "25841e408686aed1ab754c86997739cca7b576ad211ffa173cbc979f48228d69"
SCOPE = "d8b82c9d62beb512feb25bbde17139251c406d1ca609914cd3ac9a378ae8d6ff"
COMPONENTS = {
    "format": "50db727ecf21c65823de14f8a9ed01822b3b42a2b8ad09f12dd3e44f213fd929",
    "seeding": "8a52bedbe91057cddaca666c20da15a4068d8517a4f7a2a7cb03220851a86dd1",
}


def _profiles(roster):
    # The original index requires all 64 ordinary profiles in 2000 to
    # authenticate membership of the fourteen. Do not pull other years.
    names = []
    for row in roster:
        if row["year"] != 2000 or row["category"] in {"grand_slam", "atp_finals"}:
            continue
        match = re.fullmatch(r"atp_2000_([a-z0-9_]+)", row["id"])
        if not match:
            raise ValueError("Invalid 2000 research reference")
        names.append(match[1] + ".md")
    if len(names) != 64 or len(set(names)) != 64:
        raise ValueError("Incomplete 2000 research index")
    return {name: pinned._git_blob(slam.COMMITS[2000], slam.ROOT + "2000/profiles/" + name).decode("utf-8")
            for name in sorted(names)}


def _adapter(directory):
    # In 178ea2b41 the study is local to the CLI module. Retain the
    # exact definitions and replace only its top-level command dispatch
    # in a temporary copy. Verify the complete module before splitting.
    source = (directory / "sport_template_review.mjs").read_bytes()
    marker = b"const [mode, ...args] = process.argv.slice(2);"
    if sha256(source).hexdigest() != pinned.MODULES["sport_template_review"] or source.count(marker) != 1:
        raise ValueError("Unexpected opening review module")
    driver = Path(__file__).with_name("atp_earth_w52_opening_review.mjs")
    return pinned._write(directory, driver.name, source.partition(marker)[0] + driver.read_bytes())


def _summary(result):
    study, sources = result["study"], result["sources"]
    if result["index"] != INDEX or canonical_hash(study) != STUDY or canonical_hash(sources) != EVIDENCE:
        raise ValueError("Opening research differs from the original index, study or source evidence")
    scope = study["scope"]
    if scope["digest"] != SCOPE or canonical_hash(scope["payload"]) != SCOPE or sources["scope_sha256"] != SCOPE:
        raise ValueError("Unexpected opening research scope")
    parts = {p["payload"]["component"]: canonical_hash(p["payload"]) for p in study["artifacts"]}
    if parts != COMPONENTS or any(parts[p["payload"]["component"]] != p["digest"] for p in study["artifacts"]):
        raise ValueError("Unexpected opening component")
    return {
        "status": study["status"], "scope_sha256": SCOPE, "index_sha256": INDEX, "study_sha256": STUDY,
        "source_evidence_sha256": EVIDENCE, "artifact_digests": parts, "summary": sources["summary"],
        "complete_template_components": study["complete_template_components"],
        "external_gates": study["external_gates"], "queue": study["queue"],
        **{k: sources[k] for k in ("planned_qualification_credit", "nominal_admission_credit",
                                  "complete_award_tables", "complete_ranking_policies", "historical_edition_credit")},
    }


def verify(directory, report, rows, calendar, slams):
    roster = [{k: row[k] for k in ("id", "category", "year")} for row in rows]
    if (canonical_hash(roster) != report["roster_sha256"] or report["status"] != "BLOCKED"
            or report["runtime_result"] != "not-executed" or report["approved_bindings_supplied"] != 0
            or report["slam_source_check"]["report_sha256"] != slam.REPORT_SHA
            or report["independent_review"]["plan_sha256"] != pinned.PLAN_SHA):
        raise ValueError("Expected the pinned blocked W52 roster and Slam cohort")
    ids = {row["id"] for row in roster}
    context = {
        "roster": roster, "profiles": _profiles(roster),
        "calendar": {"entities": [e for e in calendar["entities"] if e["source_entity_id"] in ids]},
        "slams": {"inventory": [e for e in slams["inventory"] if e["occurrence_id"] in ids]},
    }
    adapter = _adapter(directory)
    result = subprocess.run(
        ["node", adapter.name], cwd=directory, input=json.dumps(context).encode("utf-8"), capture_output=True,
        env={k: v for k, v in os.environ.items() if k != "NODE_OPTIONS"},
    )
    if result.returncode:
        raise ValueError("Pinned 2000 opening study failed")
    return _summary(json.loads(result.stdout))
