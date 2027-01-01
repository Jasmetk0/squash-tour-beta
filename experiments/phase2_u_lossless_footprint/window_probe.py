"""Diagnostic only. How much redundancy does the 1 MiB column boundary strand?"""

import json
import sys
import zlib
from contextlib import closing
from pathlib import Path

import account
import capsule as c
import variants as v


def cost(raw, width):
    """Same 7 B header and 4 B per member as UC1. No writable format."""
    size = 7
    for pos in range(0, len(raw), width):
        block = raw[pos : pos + width]
        separated = v._separate(block)
        payload = separated if len(separated) < len(block) else block
        member = zlib.compress(payload, 6)
        decoded = v._inflate(member, len(block))
        if len(decoded) < len(block):
            decoded = v._restore(decoded, len(block), True)
        c.check(decoded == block, "window reconstruction")
        size += 4 + len(member)
    return size


def probe(path):
    digest = c.validate(path)
    totals = {n: 0 for n in (256, 1024, 4096)}
    slots = original = 0
    with closing(c.connect(path)) as db:
        for key in c.keys(db, "l5_blobs"):
            body = c.body(db, "l5_blobs", key)
            raw = account.decode(key, body)
            if raw.startswith(b'{"accepted":['):
                slots += 1
                original += len(body)
                for n in totals:
                    totals[n] += min(len(body), cost(raw, n * 1024) + 1)
    return {
        "source_sha256": digest,
        "slot_count": slots,
        "stock_slot_bytes": original,
        "slot_bytes_by_block_kib": totals,
    }


if __name__ == "__main__":
    print(json.dumps([probe(Path(p)) for p in sys.argv[1:]], indent=2))
