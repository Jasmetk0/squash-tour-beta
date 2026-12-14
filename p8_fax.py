"""Temporary synthetic FAX diagnostic. Run only on a disposable runner without credentials."""
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

from tools.phase5_fax_inputs import read, PRIVATE, snapshot
from tools.phase6_reference import _cli
from tools import phase8_packs as pack
from tools.phase7_blocks import LocalObjects

if not __debug__:
    raise RuntimeError("Enable verification")


def clock():
    rows = [resource.getrusage(k) for k in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)]
    return [time.monotonic(), *(p.ru_utime+p.ru_stime for p in rows),
            sum(p.ru_inblock for p in rows), sum(p.ru_oublock for p in rows)]


def delta(start):
    return [round(a-b, 5) for a,b in zip(clock(), start)]


def process(*args, mode="off"):
    print("P8STAGE", *args, flush=True)
    subprocess.run([sys.executable, "-u", "-m", *args], stdout=subprocess.DEVNULL,
                   env=dict(os.environ, SQUASH_GEN2_CPP_CANONICAL=mode), check=True)


def seal(label, source, native):
    spec = read("inputs")
    assert spec["sha"] == os.environ["GITHUB_SHA"] and spec["size"] == 1000
    ref = json.loads(Path("docs/diagnostics/gen2_phase6/reference.json").read_bytes())
    if native:
        rows = snapshot()
        lineage = [[r["id"], r["payload_sha256"]] for r in rows]
        assert len(rows) == {"prestart": 5, "draw": 14}[label]
        assert lineage == ref["native_revisions"][:len(rows)]
    else:
        rows = read("seal")["history"]
        lineage = [[r["id"], r["root"], len(r["commands"])] for r in rows]
        assert lineage == ref["ledger"][:len(rows)]
    head, root = lineage[-1][:2]
    archive = PRIVATE / ("archive-" + label)
    receipt = _cli("create", PRIVATE / source, archive, "--run", spec["run"], "--branch", spec["branch"],
                   "--saved-head", head, "--root", root, *(["--native"] if native else []))
    return archive, receipt["manifest_sha256"]


def measure(pair, labels, position, previous, native):
    label = labels[position]
    archive, pin = pair
    identity = json.loads((archive / "manifest.json").read_bytes())["scope"]
    results = {}
    for mib in (1, 4, 8, 16):
        store = PRIVATE / (labels[0] + str(mib))
        store.mkdir(exist_ok=True, mode=0o700)
        start = clock()
        receipt = pack.pack(archive, store, pin, previous=previous.get(mib), cap=mib*pack.MIB)
        elapsed = delta(start)
        pins = receipt["index"], pin
        previous[mib] = pins
        index = pack.load(LocalObjects(store), *pins)
        assert pack.pack(archive, store, pin, previous=pins, cap=mib*pack.MIB)["new_bytes"] == 0
        target = PRIVATE / ("restored-" + label + ("" if mib == 4 else str(mib)) + ".db")
        start = clock()
        if mib == 4:
            report = pack.restore(index, store, target, identity)
            assert report["saved_head"] == identity["saved_head"] and report["root"] == identity["root"]
            if not native:
                assert report["replay"]["anchor"] == "not-used"
        else:
            pack.populate(index, LocalObjects(store))
            pack.v1._assemble(target, pack.Reader(LocalObjects(store), index), index.manifest["database"],
                              json.loads(index.recipe)["blocks"])
        elapsed_read = delta(start)
        assert pack.cp._sha(target) == index.manifest["database"]["sha256"]
        result = {k:v for k,v in receipt.items() if isinstance(v,int)}
        result.update(label=label, cap=mib, write=elapsed, read=elapsed_read, full=mib==4, exact=True,
                      repeated=0, physical=sum(p.stat().st_size for p in store.iterdir()),
                      allocated=sum(p.stat().st_blocks * 512 for p in store.iterdir()),
                      count=len(list(store.iterdir())), peak_kib=[resource.getrusage(k).ru_maxrss for k in (resource.RUSAGE_SELF,resource.RUSAGE_CHILDREN)])
        print("P8PACK",json.dumps(result, separators=(",",":")),flush=True)
        results[mib] = target
    return results[4]


def bench(pair, label):
    subprocess.run([sys.executable, "-u", "-m", "tools.phase8_bench", *(a / "career.sqlite" for a,_ in pair),
                    "--label", label], check=True)


def main():
    os.umask(0o077)
    for stage in ("create", "restart", "history", "check"):
        process("tools.phase5_fax_inputs", stage)
    previous = {}
    native = ("prestart", "draw")
    a = seal("prestart","fresh.db",True)
    measure(a,native,0,previous,True)
    for stage in ("validate","draw"):
        process("tools.phase5_fax_inputs",stage)
    b = seal("draw","pair.db",True)
    measure(b,native,1,previous,True)
    for stage in ("native","joint","play","verify"):
        process("tools.phase5_fax_inputs",stage)
    process("tools.phase5_fax_chain","migrate")
    previous = {}
    labels = ("W2-open", "W5")
    c = seal(labels[0],"phase5.db",False)
    first = measure(c,labels,0,previous,False)
    (PRIVATE / "current-restore").write_text(labels[0])
    for n in ("2","5"):
        process("tools.phase5_fax_chain",n,mode="verify")
    e = seal(labels[1],first.name,False)
    measure(e,labels,1,previous,False)
    bench([a,b],"native")
    bench([c,e],"l5")
    subprocess.run([sys.executable, "-u", "-m", "tools.phase8_payload", c[0] / "career.sqlite",
                    e[0] / "career.sqlite", "--label", "l5"], check=True)


if __name__ == "__main__":
    main()
