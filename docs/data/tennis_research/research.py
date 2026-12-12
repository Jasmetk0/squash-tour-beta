#!/usr/bin/env python3
"""Deterministic views for the real-tennis evidence register (stdlib only)."""
import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
REGISTER = "REAL_TENNIS_TOURNAMENT_REGISTER.md"
INVENTORY = "REAL_TENNIS_TOURNAMENT_INVENTORY_1990_2026.md"
ARCHIVED_STATE = "baseline/state.json"
# Pinned migration inputs. Check the original bytes even when live views grow.
SNAPSHOT_SHA256 = {
    REGISTER: "755957902871b368474d2d9687ff5b6c54286a026c2c125c4ad38db436fa48cd",
    INVENTORY: "2a39f272f58cf73d3fa2c0bcb667cbfc103871e2ad8132bc1871dce2d9ce6527",
    ARCHIVED_STATE: "af8db38ea1137723524b9e9dc5995875b7cdba40d73d87124de311d85edba8ec",
}
DONE, OPEN, TODO = "HOTOVO", "ROZPRACOVÁNO", "NEZAHÁJENO"
STATUSES = (DONE, OPEN, TODO, "NEKONÁNO", "BUDOUCÍ", "PŘEDBĚŽNÉ")
PREFIX = "<!-- tennis-profile "
KEY = re.compile(r"(?:19|20)\d{2}/[a-z0-9_][a-z0-9_-]*\Z")
MARKER = re.compile(r"@@STATUS:([^@]+)@@")
LINK = re.compile(r"\]\(([^)\s]+)\)")
ROW = re.compile(r"^\| (.+) \|$")
SEASON_ROW = re.compile(r"^\| \x60([^\x60]+)\x60 \| (.*?) \| (.*?) \| (.*?) \| (.*?) \| (.*?) \|$")
BODY_STATUS = re.compile(r"^\*\*(?:Stav(?::\*\*\s+|:\s+))?(HOTOVO|ROZPRACOVÁNO)\b", re.M)
def require(condition, message):
    if not condition:
        raise ValueError(message)

def read(path):
    # No universal-newline conversion: the original UTF-8 bytes matter.
    return path.read_bytes().decode("utf-8")

def load(path):
    return json.loads(read(path))

def slug(text):
    return "".join(c for c in text.lower()
                   if unicodedata.category(c)[0] in "LN" or c.isspace() or c in "_-").replace(" ", "-")

def cells(row):
    require(row.startswith("|") and row.endswith("|") and "\n" not in row,
            "invalid table row")
    return [x.strip() for x in row[1:-1].split("|")]

def blob_hash(text):
    data = text.encode("utf-8")
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()

def dump(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2) + "\n"


def inventory_title(label, year):
    label = label.removesuffix(" [alias]").removesuffix(f" (one-year {year} licence)")
    return label.removesuffix(f" {year}")


class Research:
    def __init__(self, root=ROOT):
        self.root = Path(root)
        self.layout = load(self.root / "register-layout.json")
        self.inventory_layout = load(self.root / "inventory-layout.json")
        self.evidence = load(self.root / "migration-evidence.json")
        legacy = load(self.root / "baseline/profile-exceptions.json")
        self.legacy_titles = legacy["unlinked_titles"]
        self.legacy_no_status = legacy["missing_body_status"]
        self.legacy_summary_status = legacy["summary_status"]
        self.profiles = {}
        self.open = {}
        self.rows = {}
        self.season_counts = {}
        self.anchors = set()
        self._load_profiles()
        self._load_inventory()
        self._validate_layout()
        self._load_future_inventory()
        self._load_open()

    def _load_profiles(self):
        for path in sorted(self.root.glob("seasons/*/profiles/*.md")):
            key = path.parent.parent.name + "/" + path.stem
            require(KEY.fullmatch(key), f"invalid stable key: {key}")
            require(key not in self.profiles, f"duplicate profile: {key}")
            head, sep, body = read(path).partition("\n")
            require(sep and head.startswith(PREFIX) and head.endswith(" -->"), f"metadata: {key}")
            meta = json.loads(head[len(PREFIX):-4])
            require(set(meta) == {"anchor", "coverage", "summary"}, f"metadata fields: {key}")
            anchor = meta["anchor"]
            heading = body.split("\n", 1)[0]
            year = key.split("/")[0]
            require(heading.startswith("## ") and heading.endswith(" " + year)
                    and slug(heading[3:]) == anchor, f"heading/anchor: {key}")
            require(anchor not in self.anchors, f"duplicate anchor: {anchor}")
            self.anchors.add(anchor)
            require(not re.search(r"^## ", body[1:], re.M), f"multiple profiles in {key}")
            row = cells(meta["coverage"])
            title = heading[3:-(len(year) + 1)]
            require(len(row) == 12 and row[0] == year and row[1] == f"[{title}](#{anchor})",
                    f"coverage row: {key}")
            gates = row[2:11]
            require(all(g in ("✓", "✓*", "?") for g in gates), f"unknown gate: {key}")
            require(row[11] == "HOTOVO (nominální rozsah)"
                    or re.fullmatch(r"ROZPRACOVÁNO(?: \(.+\))?", row[11]),
                    f"invalid profile status: {key}")
            status = row[11].split(" ", 1)[0]
            require((status == DONE) == ("?" not in gates), f"gate/status mismatch: {key}")
            body_statuses = BODY_STATUS.findall(body)
            require(body_statuses == [status] or (not body_statuses and self.legacy_no_status.get(key) == status),
                    f"body/metadata status mismatch: {key}")
            if meta["summary"] is not None:
                summary = cells(meta["summary"])
                require(len(summary) == 6 and summary[0] == f"[{year}](#{anchor})",
                        f"summary row: {key}")
                summary_status = re.match(r"(HOTOVO|ROZPRACOVÁNO)\b", summary[-1])
                require((summary_status and summary_status[1] == status)
                        or (status == DONE and self.legacy_summary_status.get(key) == summary[-1]),
                        f"summary/metadata status mismatch: {key}")
            self.profiles[key] = dict(meta, body=body, status=status, title=title)

    def _load_inventory(self):
        for year in range(1990, 2027):
            y = str(year)
            path = self.root / "seasons" / y / "inventory.md"
            require(path.is_file(), f"missing inventory: {y}")
            stats = dict(atp=0, gs=0, done=0, open=0, unstarted=0, cancelled=0, next=[], open_ids=[])
            for line in read(path).splitlines():
                m = SEASON_ROW.fullmatch(line)
                if not m:
                    require(not MARKER.search(line), f"unparsed inventory marker: {y}: {line}")
                    continue
                ident, label, city, category, dates, status = m.groups()
                key = y + "/" + ident
                require(KEY.fullmatch(key) and key not in self.rows, f"duplicate/invalid inventory ID: {key}")
                profile = self.profiles.get(key)
                if status == f"@@STATUS:{ident}@@":
                    status = profile["status"] if profile else TODO
                    if category == "Grand Slam":
                        stats["gs"] += 1
                    else:
                        stats["atp"] += 1
                    field = {DONE:"done", OPEN:"open", TODO:"unstarted"}[status]
                    stats[field] += 1
                    if status == TODO:
                        stats["next"].append(ident)
                    elif status == OPEN:
                        stats["open_ids"].append(ident)
                else:
                    require(status in STATUSES[3:], f"static or invalid historical status: {key}")
                    require(profile is None, f"profile outside historical queue: {key}")
                    if status == "NEKONÁNO":
                        stats["cancelled"] += 1
                anchor = re.search(r"\(" + re.escape(REGISTER) + r"#([^)]+)\)", label)
                if anchor:
                    require(profile is not None and anchor[1] == profile["anchor"],
                            f"broken inventory profile link: {key}")
                elif profile:
                    expected = self.legacy_titles.get(key, inventory_title(label, y))
                    require(profile["title"] == expected, f"profile title differs from inventory identity: {key}")
                self.rows[key] = dict(status=status, label=label, category=category, anchor=anchor[1] if anchor else None)
            self.season_counts[y] = stats
        require(set(self.profiles) <= set(self.rows), "profile without inventory ID")
        require(sum(x["done"] + x["open"] for x in self.season_counts.values()) == len(self.profiles),
                "profile/inventory count mismatch")

    def _validate_layout(self):
        old = [x["profile"] for x in self.layout["layout"] if "profile" in x]
        require(len(old) == len(set(old)) == self.layout["baseline_profiles"], "baseline layout duplicates")
        require(set(old) <= set(self.profiles), "missing baseline profile")
        exceptions = set(self.legacy_titles) | set(self.legacy_no_status) | set(self.legacy_summary_status)
        require(exceptions <= set(old),
                "profile exceptions require a baseline edition")
        require(set(self.layout["coverage"]) == set(old)
                and len(self.layout["coverage"]) == len(old), "coverage layout mismatch")
        summary = self.layout["summary"]
        require(len(summary) == len(set(summary)) and set(summary) <= set(old), "summary layout mismatch")
        require(all(self.profiles[k]["summary"] is not None for k in summary), "missing baseline summary")
        require(len(self.inventory_layout) == len(set(self.inventory_layout)), "duplicate inventory layout path")
        season_paths = {f"seasons/{year}/inventory.md" for year in range(1990, 2031)}
        require(season_paths <= set(self.inventory_layout), "missing seasonal inventory layout")
        self.new = sorted(set(self.profiles) - set(old))

    def _load_future_inventory(self):
        # The 2026 future row is part of the six-column seasonal inventory.
        # Later announced editions have a different, preserved table shape.
        self.future_keys = {k for k, row in self.rows.items() if row["status"] in ("BUDOUCÍ", "PŘEDBĚŽNÉ")}
        self.future_counts = {label:sum(row["status"] == label for row in self.rows.values())
                              for label in ("BUDOUCÍ", "PŘEDBĚŽNÉ")}
        for year in range(2027, 2031):
            path = self.root / "seasons" / str(year) / "inventory.md"
            for line in read(path).splitlines():
                if not re.search(r"\| (BUDOUCÍ|PŘEDBĚŽNÉ) \|$", line):
                    continue
                row = cells(line)
                if year == 2027:
                    require(len(row) == 5, f"future inventory shape: {year}")
                    ident = row[0]
                else:
                    require(len(row) == 5 and row[0] == str(year), f"future inventory year: {year}")
                    ident = row[1]
                require(re.fullmatch(r"\x60[a-z0-9_][a-z0-9_-]*\x60", ident),
                        f"future inventory ID: {ident}")
                key = str(year) + "/" + ident[1:-1]
                require(key not in self.future_keys, f"duplicate future inventory ID: {key}")
                self.future_keys.add(key)
                self.future_counts[row[-1]] += 1
        horizon = read(self.root / "baseline/future-horizon-and-history.md")
        for line in horizon.splitlines():
            if not re.search(r"\| (BUDOUCÍ|PŘEDBĚŽNÉ) \|$", line):
                continue
            row = cells(line)
            require(len(row) == 5 and row[-1] == "PŘEDBĚŽNÉ",
                    "conditional horizon row shape")
            ident = re.fullmatch(r"\x60([a-z0-9_][a-z0-9_-]*)\x60 \(referenční klíč\)", row[1])
            require(ident, "conditional horizon reference")
            key = row[0] + "/" + ident[1]
            require(key not in self.future_keys, f"duplicate future reference: {key}")
            self.future_keys.add(key)
            self.future_counts[row[-1]] += 1

    def _load_open(self):
        for path in sorted(self.root.glob("seasons/*/open/*.json")):
            key = path.parent.parent.name + "/" + path.stem
            require(key in self.profiles and key not in self.open, f"orphan/duplicate open items: {key}")
            chunks = load(path)
            require(isinstance(chunks, list) and all(isinstance(s, str) for s in chunks),
                    f"open item schema: {key}")
            self.open[key] = chunks
        for key in self.new:
            require(key in self.open, f"new profile must provide open-item file (empty array allowed): {key}")
            if self.profiles[key]["status"] == OPEN:
                require(any(s.strip() for s in self.open[key]), f"open profile without open item: {key}")

    def state(self):
        s = dict(schema=1, baseline_commit=self.evidence["baseline_commit"], profiles=len(self.profiles),
                 done=0, open=0, unstarted=0, seasons={})
        for year, stats in self.season_counts.items():
            for field in ("done", "open", "unstarted"):
                s[field] += stats[field]
            s["seasons"][year] = {k:stats[k] for k in ("done", "open", "unstarted")}
            s["seasons"][year]["next"] = stats["next"][:3]
        return s

    def queue(self, year):
        require(year in self.season_counts, f"not a historical season: {year}")
        stats = self.season_counts[year]
        return dict(year=year, done=stats["done"], open=stats["open_ids"], unstarted=stats["next"])

    def render_register(self):
        cov = "\n".join(self.profiles[k]["coverage"] for k in self.layout["coverage"] + self.new)
        summary_keys = self.layout["summary"] + sorted(k for k in self.profiles
                         if k not in self.layout["summary"] and self.profiles[k]["summary"] is not None)
        summ = "\n".join(self.profiles[k]["summary"] for k in summary_keys)
        out = []
        for x in self.layout["layout"]:
            if "file" in x:
                text = read(self.root / x["file"]).replace("@@COVERAGE@@", cov).replace("@@SUMMARY@@", summ)
                out.append(text)
            elif "profile" in x:
                out.append(self.profiles[x["profile"]]["body"])
            elif x == {"new_profiles": True}:
                for k in self.new:
                    body = self.profiles[k]["body"]
                    require(body.endswith("\n\n"), f"new profile must end in blank line: {k}")
                    out.append(body)
            else:
                raise ValueError(f"unknown layout entry: {x}")
        used = set()
        for x in load(self.root / "open-layout.json"):
            if "literal" in x:
                out.append(x["literal"])
            else:
                key, index = x["profile"], x["index"]
                require((key,index) not in used and key in self.open and 0 <= index < len(self.open[key]),
                        f"invalid open item reference: {key}/{index}")
                used.add((key,index))
                out.append(self.open[key][index])
        extra = [s for k, chunks in sorted(self.open.items()) for i,s in enumerate(chunks) if (k,i) not in used]
        if extra:
            out.extend(["\n\n", "\n\n".join(s.rstrip("\n") for s in extra), "\n"])
        result = "".join(out)
        s = self.state()
        if (s["profiles"], s["done"], s["open"]) != (self.layout["baseline_profiles"], self.layout["baseline_done"], self.layout["baseline_open"]):
            first, sep, rest = result.partition("\n\n")
            result = first + sep + (
                f"**Generovaný aktuální stav: {s['profiles']} profilů; {s['done']} HOTOVO; "
                f"{s['open']} ROZPRACOVÁNO.** Následující původní stavový odstavec a historické audity "
                "jsou zachované záznamy provenience, nikoli živá fronta. Viz generovaný state.json.\n\n"
            ) + rest
        return result

    def render_inventory(self):
        lines = []
        for y, t in self.season_counts.items():
            n = t["atp"] + t["gs"]
            lines.append(f"| {y} | {t['atp']} | {t['gs']} | {n} | {t['done']} | {t['open']} | "
                         f"{t['unstarted']} | {t['open']+t['unstarted']} | {t['cancelled']} |")
        s = self.state()
        totals = {k:sum(t[k] for t in self.season_counts.values()) for k in ("atp","gs","done","open","unstarted","cancelled")}
        n = totals["atp"]+totals["gs"]
        total_line = "| **Celkem** | " + " | ".join(f"**{v}**" for v in
            (totals["atp"],totals["gs"],n,s["done"],s["open"],s["unstarted"],s["open"]+s["unstarted"],totals["cancelled"])) + " |"
        out = []
        for name in self.inventory_layout:
            part = read(self.root / name)
            if name == "baseline/inventory-intro.md":
                part = part.replace("@@SEASON_TOTALS@@", "\n".join(lines))
                part = re.sub(r"^\| \*\*Celkem\*\* \|.*$", lambda _:total_line, part, count=1, flags=re.M)
                part = re.sub(r"(\d+) HOTOVO, (\d+) ROZPRACOVÁNO, (\d+) NEZAHÁJENO; zbývá (\d+) historických profilů\.",
                              f"{s['done']} HOTOVO, {s['open']} ROZPRACOVÁNO, {s['unstarted']} NEZAHÁJENO; zbývá {s['open']+s['unstarted']} historických profilů.", part, count=1)
            if name.startswith("seasons/"):
                year = name.split("/")[1]
                def replace_row(m):
                    ident = m[1]
                    key = year + "/" + ident
                    info = self.rows[key]
                    line = m[0].replace(f"@@STATUS:{ident}@@", info["status"])
                    if key in self.new and not info["anchor"]:
                        label = info["label"]
                        line = line.replace(" | " + label + " | ", f" | [{label}]({REGISTER}#{self.profiles[key]['anchor']}) | ", 1)
                    return line
                if year in self.season_counts:
                    part = re.sub(r"^\| \x60([^\x60]+)\x60 \| .*@@STATUS:[^@]+@@ \|$", replace_row, part, flags=re.M)
            out.append(part)
        return "".join(out)

    def validate(self):
        self.check_snapshots()
        reg, inv = self.render_register(), self.render_inventory()
        require("@@COVERAGE@@" not in reg and "@@SUMMARY@@" not in reg
                and "@@SEASON_TOTALS@@" not in inv and not MARKER.search(inv), "unresolved template marker")
        headings = {slug(m[1]) for m in re.finditer(r"^#{1,6} (.+)$", reg, re.M)}
        for text in (reg, inv):
            for m in LINK.finditer(text):
                dest = m[1]
                if dest.startswith("#"):
                    require(dest[1:] in headings, f"broken register anchor: {dest}")
                elif dest.startswith(REGISTER + "#"):
                    require(dest.split("#",1)[1] in self.anchors, f"broken inventory anchor: {dest}")
                elif dest.startswith(("http:", "https:")):
                    parsed = urlsplit(dest)
                    require(parsed.scheme in ("http","https") and bool(parsed.netloc), f"malformed source URL: {dest}")
        # Historical inventory statuses are generated exclusively from profile coverage.
        status_rows = re.findall(r"\| (" + "|".join(STATUSES) + r") \|$", inv, re.M)
        s = self.state()
        for label, field in ((DONE,"done"),(OPEN,"open"),(TODO,"unstarted")):
            require(status_rows.count(label) == s[field], f"rendered inventory count: {label}")
        for label, count in self.future_counts.items():
            require(status_rows.count(label) == count, f"future inventory count: {label}")
        cancelled = sum(t["cancelled"] for t in self.season_counts.values())
        require(status_rows.count("NEKONÁNO") == cancelled, "cancelled inventory count")
        # Guard the preserved census/provenance summary against accidental calendar changes.
        historical = s["done"] + s["open"] + s["unstarted"]
        atp = sum(t["atp"] for t in self.season_counts.values())
        gs = sum(t["gs"] for t in self.season_counts.values())
        intro = read(self.root / "baseline/inventory-intro.md")
        require(f"{historical} historických edic k rešerši podle dosavadního soupisu ({atp} ATP + {gs} Grand Slamů" in intro,
                "historical census summary must be reconciled in a separate calendar audit")
        require(f"{self.future_counts['BUDOUCÍ']} identifikovaných budoucích edic:" in intro,
                "future census summary mismatch")
        require(f"{self.future_counts['PŘEDBĚŽNÉ']} předběžné záznamy" in intro,
                "conditional census summary mismatch")
        require(f"{cancelled} známých nekonaných edic" in intro and
                f"Celkem {len(status_rows)} řádků:" in intro, "inventory total summary mismatch")
        return reg, inv

    def check_snapshots(self):
        require(not (self.root / "state.json").exists(), "tracked state belongs in baseline/state.json")
        for name, expected in SNAPSHOT_SHA256.items():
            base = self.root if name == ARCHIVED_STATE else self.root.parent
            require(hashlib.sha256((base / name).read_bytes()).hexdigest() == expected,
                    f"archival snapshot changed: {name}")

    def check_baseline(self):
        reg, inv = self.validate()
        blobs = self.evidence["source_blobs"]
        require(blob_hash(reg) == blobs["register"], "baseline register Git blob differs")
        require(blob_hash(inv) == blobs["inventory"], "baseline inventory Git blob differs")
        require(reg.encode("utf-8") == (self.root.parent / REGISTER).read_bytes(), "register bytes differ")
        require(inv.encode("utf-8") == (self.root.parent / INVENTORY).read_bytes(), "inventory bytes differ")
        require(self.state() == load(self.root / ARCHIVED_STATE), "baseline state differs")
        require((len(reg.encode("utf-8")), len(inv.encode("utf-8"))) ==
                (self.evidence["register_bytes"], self.evidence["inventory_bytes"]), "baseline byte counts differ")
        return {"register_blob":blob_hash(reg),"inventory_blob":blob_hash(inv),"profiles":len(self.profiles),"exact":True}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate")
    sub.add_parser("check-baseline")
    state = sub.add_parser("state")
    queue = sub.add_parser("queue")
    queue.add_argument("year")
    render = sub.add_parser("render")
    render.add_argument("--output-dir", type=Path, required=True)
    render.add_argument("--source-commit", help="Git commit of a clean source checkout")
    args = parser.parse_args()
    try:
        research = Research(args.root)
        if args.command == "check-baseline":
            print(dump(research.check_baseline()), end="")
        elif args.command == "state":
            print(dump(research.state()), end="")
        elif args.command == "queue":
            print(dump(research.queue(args.year)), end="")
        else:
            reg, inv = research.validate()
            if args.command == "render":
                state = research.state()
                if args.source_commit is not None:
                    require(re.fullmatch(r"[0-9a-f]{40}", args.source_commit), "invalid source commit")
                    state["source_commit"] = args.source_commit
                output = args.output_dir.resolve()
                source = research.root.resolve()
                require(output != source.parent and not output.is_relative_to(source),
                        "render output must be outside the research sources")
                output.mkdir(parents=True, exist_ok=True)
                for name, value in ((REGISTER,reg),(INVENTORY,inv),("state.json",dump(state))):
                    destination = output / name
                    require(not destination.is_symlink(), f"render output is a symlink: {destination}")
                    destination.write_bytes(value.encode("utf-8"))
            print(dump({"profiles":len(research.profiles),"register_bytes":len(reg.encode("utf-8")),
                        "inventory_bytes":len(inv.encode("utf-8")),"valid":True}), end="")
    except (ValueError, KeyError, OSError, TypeError) as exc:
        print(f"validation failed: {exc}", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
