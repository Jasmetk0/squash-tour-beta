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
)


def render(folder):
    data = {n: json.loads((folder / f"{n}.json").read_text()) for n in FILES}
    for w in ("52", "61"):
        stock = data["w" + w]
        if not stock["complete"] or not stock["unchanged"]:
            raise ValueError("incomplete accounting")
        for key in ("proof" + w, "anatomy" + w):
            if data[key]["source_sha256"] != stock["main_sha256"]:
                raise ValueError("mixed fixture")
    for key in ("scale", "native", "python", "query"):
        w = "52" if key == "query" else "61"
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
    print(render(HERE / "evidence"))
