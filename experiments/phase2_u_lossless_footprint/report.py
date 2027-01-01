"""Generate one self-contained offline report from the reviewed aggregate files."""

import json
from pathlib import Path

HERE = Path(__file__).parent
FILES = (
    "fax",
    "w52",
    "w61",
    "proof52",
    "proof61",
    "anatomy52",
    "anatomy61",
    "scale",
    "native",
    "python",
    "query",
    "fast",
    "fastquery",
    "hybrid",
    "encoder",
    "sharing52",
    "sharing61",
    "pages52",
    "pages61",
    "wide52",
    "wide61",
    "hybrid52",
    "hybrid61",
    "links52",
    "links61",
)


def render(folder):
    data = {n: json.loads((folder / f"{n}.json").read_text()) for n in FILES}
    for w in ("52", "61"):
        stock = data["w" + w]
        if not stock["complete"] or not stock["unchanged"]:
            raise ValueError("incomplete accounting")
        for key in (
            "proof" + w,
            "anatomy" + w,
            "sharing" + w,
            "links" + w,
            "wide" + w,
            "hybrid" + w,
        ):
            if data[key]["source_sha256"] != stock["main_sha256"]:
                raise ValueError("mixed fixture")
        controls = [
            r
            for label in ("proof", "wide", "hybrid")
            for r in data[label + w]["controls"]
        ]
        for row in controls:
            pages = data["pages" + w][row["mode"]]
            if pages["sha256"] != row["sha256"] or pages["file"] != row["bytes"]:
                raise ValueError("mixed page inventory")
    for key in (
        "scale",
        "native",
        "python",
        "query",
        "fast",
        "fastquery",
        "hybrid",
        "encoder",
    ):
        w = "52" if key in ("query", "fastquery", "encoder") else "61"
        result = data[key]
        if (
            result.get("source_sha256", result.get("sha256"))
            != data["w" + w]["main_sha256"]
        ):
            raise ValueError("mixed series")
    safe = json.dumps(
        data, ensure_ascii=True, separators=(",", ":"), allow_nan=False
    ).replace("<", "\\u003c")
    return (HERE / "report.template").read_text().replace("/*DATA*/", safe)


if __name__ == "__main__":
    print(render(HERE / "evidence"), end="")
