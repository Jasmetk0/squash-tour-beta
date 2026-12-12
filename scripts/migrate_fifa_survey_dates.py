"""One-time, reproducible FIFA Earth survey migration from d5388bc6.

Read a separate research tree, write only the affected inputs to a fresh
directory. Build the portable package with build_earth_sport_package.py.
The historical game trajectories are inputs, never refitted here.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from beta_engine.application.earth_package_builder import (
    EARTH_COUNTRY_CODE_ALIASES,
    load_earth_research_bundle,
)
from scripts.audit_fifa_history import REPORT_YEARS

BIG_COUNT = "fifa-big-count-2006"
PRO_REPORT = "fifa-professional-2023"
SURVEYS = {BIG_COUNT: 2006, PRO_REPORT: 2023}
# Only two inline histories lose their sole sources. Preserve the same
# institutional context as in 2005, without borrowing a successor's survey.
INSTITUTIONS = {
    "CZE": ("uefa-czechia-history", "fifa-structural-uefa-czechia-history-v1#cze-association-roots-1901"),
    "SVK": ("sfz-history-1938", "fifa-structural-sfz-history-1938-v1#svk-association-1938"),
}
NOTES = (
    "Low-confidence retrospective estimate for 2006. Big Count figures enter annual evidence in 2007. The retained context does not measure this rating.",
    "Low-confidence retrospective estimate for 2023. The FIFA professional report enters annual evidence in 2024. The retained context does not measure this rating.",
    "Low-confidence retrospective estimate for 2006. The earlier project baseline is the only context. Big Count figures enter annual evidence in 2007.",
    "Low-confidence retrospective estimate for 2006. Association history provides institutional context only. Big Count figures enter annual evidence in 2007.",
)

# The legacy files repeat the model's timing notes in individual years.
# Only these phrases change. In particular, keep Serbia's 2006 transition,
# the 2023 FAM statutes and the separate Malaysian infrastructure dates.
HISTORY_EDITS = (
    ("Professional 2023 non-null fields enter only from 2023",
     "published Professional 2023 fields are eligible from 2024"),
    ("from 2023 onward",
     "from 2024 onward"),
    ("only from 2023",
     "only from 2024"),
    ("is used from 2023,",
     "is used from 2024,"),
    ("from 2023, the very large",
     "from 2024, the very large"),
    ("from 2006 onward mixed-sex",
     "from 2007 onward mixed-sex"),
    ("until 2006 registration/club evidence",
     "until publication of 2006 registration and club data in 2007"),
    ("label 'Swaziland' is used only from 2006",
     "label 'Swaziland' is used only from 2007"),
    ("never backcast before their observation years",
     "eligible from 2007, 2024 and 2026 respectively"),
    ("the 2026 high-performance complex are used only from their observation years",
     "the 2026 high-performance complex enter in 2007, 2024 and 2026 respectively"),
    ("2022 grassroots accreditation and 2023 professional depth enter only from their observation years",
     "2022 grassroots accreditation and 2023 professional depth enter in 2007, 2022 and 2024 respectively"),
    ("are used only from their observation years",
     "are eligible from 2007 and 2024 respectively"),
    ("enter only from their observation years",
     "enter in 2007 and 2024 respectively"),
    ("used only from their actual years",
     "eligible from the 2007 and 2024 report years"),
    ("time-gated from its observation year",
     "time-gated from the respective report years"),
)
RULE_EDITS = (
    ("are used only from their observation years",
     "are eligible from 2007 and 2024 respectively"),
    ("are strictly gated to their observation years",
     "are eligible from 2007 and 2024 respectively"),
    ("FIFA Big Count enters from 2006.",
     "FIFA Big Count 2006 enters from 2007."),
    ("Big Count enters from 2006.",
     "Big Count 2006 enters from 2007."),
    ("Big Count from 2006",
     "Big Count 2006 from 2007"),
    ("Big Count to 2006.",
     "Big Count 2006 to 2007."),
    ("from 2006",
     "from 2007"),
    ("gated to 2006",
     "gated to 2007"),
    ("from 2023",
     "from 2024"),
    ("gated to 2023",
     "gated to 2024"),
)


def _edit(text, changes):
    for old, new in changes:
        text = text.replace(old, new)
    return text


def _model_rules(model, sources):
    key = next(k for k in ("evidence_rules", "principles", "limitations") if k in model)
    rules = []
    for line in model[key]:
        if line == "FAM statutes and FIFA Professional 2023 evidence are gated to 2023+.":
            line = "FAM statutes apply from 2023. FIFA Professional 2023 evidence enters from 2024."
        elif "Big Count" in line or "Professional" in line:
            line = _edit(line, RULE_EDITS)
        rules.append(line)
    model[key] = rules
    model["annual_report_years"] = {
        source: REPORT_YEARS[source] for source in SURVEYS if source in sources
    }


def _withhold(code, name, rating, source, published):
    """Apply a publication boundary, rejecting unintended loss of evidence."""
    ids = rating["observation_ids"]
    withheld = [key for key in ids if key.startswith(source + "-")]
    if not withheld or source not in rating["source_ids"]:
        raise ValueError(f"{code}: inconsistent survey references")
    if withheld != [key for key in published["observation_ids"] if key.startswith(source + "-")]:
        raise ValueError(f"{code}: survey fields differ across report boundary")
    keep = [key for key in ids if key not in withheld]
    sources = [item for item in rating["source_ids"] if item != source]
    note = 1 if source == PRO_REPORT else 0
    if not keep:
        if (
            code not in INSTITUTIONS or name not in {"squash_popularity", "squash_access"}
            or source != BIG_COUNT or sources
        ):
            raise ValueError(f"{code}: missing reviewed fallback for {name}")
        institution, key = INSTITUTIONS[code]
        sources, keep, note = [institution], [key], 3
    elif source == BIG_COUNT and all("baseline" in key for key in keep):
        note = 2
    rating.update(
        observation_ids=keep, source_ids=sources, confidence="low", rationale=NOTES[note]
    )
    return len(withheld)


def migrate_history(code, history):
    """Edit a raw country record. Preserve the original precision and field order."""
    counts = {}
    years = history["years"]
    for source, year in SURVEYS.items():
        published = years[str(REPORT_YEARS[source])]["ratings"]
        for name, rating in years[str(year)]["ratings"].items():
            if source not in rating["source_ids"]:
                continue
            removed = _withhold(code, name, rating, source, published[name])
            counts[source] = counts.get(source, 0) + removed
    if counts:
        for entry in years.values():
            entry["territory_mapping_note"] = _edit(entry["territory_mapping_note"], HISTORY_EDITS)
            for rating in entry["ratings"].values():
                rating["rationale"] = _edit(rating["rationale"], HISTORY_EDITS)
    return counts


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def migrate(root: Path, output: Path) -> None:
    catalog = Path("fifa_earth.json")
    bundle = load_earth_research_bundle(root / catalog)
    inline = _load(root / catalog)
    files = {}
    affected = {}
    totals = dict.fromkeys(SURVEYS, 0)
    aliases = {code: stored for stored, code in EARTH_COUNTRY_CODE_ALIASES.items()}
    for code, history in sorted(bundle.research.countries.items()):
        if not any(
            source in rating.source_ids
            for source, year in SURVEYS.items()
            for rating in history.years[year].ratings.values()
        ):
            continue
        rel = Path("countries/fifa_earth") / f"{code}.json"
        data = inline["countries"].get(code)
        if data is None:
            if not (root / rel).is_file() and code in aliases:
                rel = rel.with_name(f"{aliases[code]}.json")
            data = files[rel] = _load(root / rel)
        counts = migrate_history(code, data)
        model_id = data["years"]["2006"]["ratings"]["squash_access"]["calibration_model_id"]
        affected.setdefault(model_id, set()).update(counts)
        for source, count in counts.items():
            totals[source] += count
    files[catalog] = inline
    if totals != {BIG_COUNT: 737, PRO_REPORT: 310} or len(affected) != 127 or len(files) != 131:
        raise ValueError("Expected the d5388bc6 FIFA research checkpoint")
    for path in sorted((root / "calibration").glob("*.json")):
        model = _load(path)
        key = model.get("model_id") or model.get("calibration_model_id")
        if key in affected:
            _model_rules(model, affected.pop(key))
            files[path.relative_to(root)] = model
    if affected:
        raise ValueError(f"Missing calibration models: {sorted(affected)}")
    output.mkdir(parents=True, exist_ok=False)
    for rel, data in files.items():
        path = output / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--research", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    migrate(args.research, args.output)
