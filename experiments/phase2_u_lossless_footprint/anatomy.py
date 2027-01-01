"""Diagnostic counts over already validated X slots. No values are emitted."""

import json
import re
import sys
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

import account
import capsule as c

TOKEN = re.compile(rb'"(?:[^"\\]++|\\.)*"|[^"\[\]{}:,]++')
DIGEST = re.compile(rb'"[a-f0-9]{64}"')
LOGS = ("rally_log", "stamina_log", "timeline_log")


def lexemes(raw):
    for match in TOKEN.finditer(raw):
        token = match[0]
        if token.startswith(b'"'):
            if raw[match.end() : match.end() + 1] == b":":
                kind = "key"
            elif DIGEST.fullmatch(token):
                kind = "hex64"
            elif raw[max(0, match.start() - 5) : match.start()] == b'_id":':
                kind = "id"
            else:
                kind = "string"
        elif token in (b"true", b"false", b"null"):
            kind = "literal"
        else:
            kind = "decimal" if any(c in token for c in b".eE") else "integer"
        yield kind, token


def analyze(path):
    report = account.report(path)
    c.check(report["complete"], "requires validated X")
    logical = report["logical"]
    expected = next(row for row in logical["classes"] if row["name"] == "cp.slot")
    totals, counts, logs = Counter(), Counter(), Counter()
    seen = defaultdict(set)
    duplicates = Counter()
    weeks, seasons = set(), set()
    slots = []
    with closing(c.connect(path)) as db:
        for digest, packed in db.execute(
            "SELECT digest,body FROM l5_blobs ORDER BY rowid"
        ):
            raw = account.decode(digest, packed)
            if not raw.startswith(b'{"accepted":['):
                continue
            doc = json.loads(raw)
            c.check(account.stock.u_text(doc).encode() == raw, "lexical identity")
            week = doc["week"]
            weeks.add((week["season_index"], week["week"]))
            seasons.add(week["season_index"])
            for match in doc["accepted"]:
                for key in LOGS:
                    logs[key] += len(
                        account.stock.u_text(match["result"][key]).encode()
                    )
            local = defaultdict(set)
            for kind, token in lexemes(raw):
                totals[kind] += len(token)
                counts[kind] += 1
                if token in local[kind]:
                    duplicates["inside_slot"] += len(token)
                elif token in seen[kind]:
                    duplicates["first_in_slot_seen_earlier"] += len(token)
                else:
                    duplicates["first_in_sample"] += len(token)
                local[kind].add(token)
            for kind, values in local.items():
                seen[kind].update(values)
            slots.append(
                {
                    "matches": len(doc["accepted"]),
                    "stored": len(packed),
                    "raw": len(raw),
                }
            )
    size = expected["raw_bytes"]
    c.check(
        sum(r["raw"] for r in slots) == size
        and sum(r["stored"] for r in slots) == expected["stored_bytes"],
        "slot inventory",
    )
    c.check(sum(duplicates.values()) == sum(totals.values()) <= size, "lexical balance")
    totals["punctuation"] = size - sum(totals.values())
    logs["outside_log_values"] = size - sum(logs.values())
    return {
        "schema": "u.anatomy.v1",
        "source_sha256": report["main_sha256"],
        "weeks_with_slots": len(weeks),
        "seasons_with_slots": len(seasons),
        "slots": slots,
        "raw_bytes": size,
        "by_token_bytes": totals,
        "token_counts": counts,
        "unique_counts": {k: len(v) for k, v in seen.items()},
        "by_log_bytes": logs,
        "lexical_occurrences_bytes": duplicates,
    }


if __name__ == "__main__":
    print(json.dumps(analyze(Path(sys.argv[1])), indent=2))
