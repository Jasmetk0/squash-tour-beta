"""What does one stored match consist of, and how well do its logs compress?

Plays one real slot through the managed Admin and reads it back from the Saved career.
The zstd rows appear only if the optional `zstandard` package is installed.
"""

import json
import lzma
import sqlite3
import tempfile
import time
import zlib
from contextlib import closing
from pathlib import Path

from recovery_after_engine_change import _save, play, serve_managed


def saved_slots():
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder) / "careers"
        url, _ = play(root, 1)
        with serve_managed(root) as (client, _, _server):
            _save(client, url)
        with closing(sqlite3.connect(next(root.glob("runs/*/career.sqlite")))) as db:
            bodies = [body for (body,) in db.execute("SELECT body FROM l5_blobs")]
    return [(zlib.decompress(body), len(body)) for body in bodies if zlib.decompress(body).startswith(b'{"accepted":')]


def main():
    text, stored = saved_slots()[0]
    matches = json.loads(text)["accepted"]
    print(f"{len(matches)} matches in the slot; per match {len(text) // len(matches)} B raw, {stored // len(matches)} B stored")
    codecs = {"zlib 9": lambda data: zlib.compress(data, 9), "xz 6": lambda data: lzma.compress(data, preset=6)}
    try:
        import zstandard
    except ImportError:
        pass
    else:
        codecs.update({f"zstd {level}": zstandard.ZstdCompressor(level=level).compress for level in (3, 19)})
    for name, compress in codecs.items():
        begin = time.perf_counter()
        size = len(compress(text))
        print(f"  {name:7} {size // len(matches):6} B, {1000 * (time.perf_counter() - begin) / len(matches):.0f} ms per match")
    result = matches[0]["result"]
    for name in ("rally_log", "stamina_log", "timeline_log"):
        print(f"  {name}: {len(json.dumps(result[name]))} B raw")
    core = json.dumps({key: value for key, value in result.items() if not key.endswith("_log")})
    print("  result without logs:", len(zlib.compress(core.encode())), "B compressed;",
          len(result["rally_log"]["events"]), "rallies")


if __name__ == "__main__":
    main()
