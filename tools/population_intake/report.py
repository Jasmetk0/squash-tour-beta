"""Render one JSON experiment from stdin as a self-contained offline report."""

import json
import sys
from pathlib import Path


def render(data):
    if data.get("schema") != "population_intake.study.v1":
        raise ValueError("Expected population_intake.study.v1")
    template = Path(__file__).with_name("report.html").read_text(encoding="utf-8")
    # JSON is a non-executable script data block. Prevent even a literal closing tag.
    # Preserve the full signed 63-bit seed when displayed in a browser.
    data = {**data, "generation": {**data["generation"], "seed": str(data["generation"]["seed"])}}
    payload = json.dumps(data, ensure_ascii=True, sort_keys=True, allow_nan=False).replace("<", r"\u003c")
    return template.replace("{{study}}", payload)


if __name__ == "__main__":
    print(render(json.load(sys.stdin)))
