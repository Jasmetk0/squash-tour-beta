"""Temporary offline transport diagnostic. Synthetic FAX only, no artifact uploads."""
import json
import os
from pathlib import Path
import resource
import runpy
import subprocess
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch

from tests.experiment_gen2.test_phase8_drive_recovery import _Peer, _client, _item
from tools import phase8_catalog as catalog
from tools import phase8_drive as drive
from tools import phase8_inventory as inventory
from tools import phase8_budget as budget
from tools import phase8_packs as packs
from tools.phase5_fax_inputs import PRIVATE, read

if not __debug__:
    raise RuntimeError("Enable verification")

runner = runpy.run_path(str(Path(__file__).with_name("p8_fax.py")))
seal, process, clock, delta = [runner[k] for k in ("seal", "process", "clock", "delta")]
state = PRIVATE / "trust"
store = PRIVATE / "objects"
work = PRIVATE / "work"
server = PRIVATE / "offline-peer"


def install(peer):
    drive.Drive._exchange = peer.exchange
    drive.time = SimpleNamespace(sleep=lambda _: None)


def read_only(label):
    peer = _Peer()
    for path in server.iterdir():
        data = path.read_bytes()
        peer.objects[path.name] = data
        peer.items[path.name] = dict(_item(path.name, "refs", len(data)), sha256Checksum=packs.v1.digest(data))
    install(peer)
    client = _client()
    pin = catalog.trusted(state, "refs")
    cache = PRIVATE / ("cold-" + label)
    cache.mkdir(mode=0o700)
    target = PRIVATE / ("restored-" + label + ".db")
    start = clock()
    recovered = catalog.recover(client, pin, label, cache, target)
    elapsed = delta(start)
    assert recovered["replay"] is None
    assert peer.calls["POST"] == peer.calls["PUT"] == 0
    assert len(set(peer.media)) == len(peer.media)
    assert peer.media[0] == pin["id"]
    print("P8COLD", json.dumps(dict(label=label, cost=elapsed, cold_objects=len(peer.media),
          media_bytes=sum(len(peer.objects[k]) for k in peer.media), gets=peer.calls["GET"],
          db=target.stat().st_size, read_only=True, network=False)), flush=True)


class Paused(Exception):
    pass


def run(peer, label, path, parent, previous):
    archive, manifest = seal(label, path, True)
    start = clock()
    receipt = packs.pack(archive, store, manifest, previous=previous)
    pack_cost = delta(start)
    prior = dict(peer.objects)
    prior_calls = peer.calls.copy()

    inject_outage = parent is None

    def publish(*, dry_run=False):
        remote = _client(True)
        def collect():
            peer.block_final = bool(inject_outage and peer.objects and len(peer.objects) == peer.calls["reserved"])
            return inventory.collect(remote, {"project": "other"}, kinds={"refs": "pack"},
                coverage=dict.fromkeys(budget.SCOPES, True), reserved_bytes=0, staging_bytes=0)
        return catalog.publish(remote, state, parent, label, store, receipt, collect, work, dry_run=dry_run)

    candidate, estimate = publish(dry_run=True)
    assert candidate is None and peer.objects == prior and peer.calls["POST"] == prior_calls["POST"]
    # The dry run made one quota observation. Delay the fault until
    # every reserved object including the catalog has been uploaded.
    start = clock()
    put = drive.Drive.put

    def stop_after_file(client, data, *, file_id):
        put(client, data, file_id=file_id)
        raise Paused()

    try:
        if parent:
            with patch.object(drive.Drive, "put", stop_after_file):
                publish()
        else:
            publish()
    except (Paused, ConnectionError) as fault:
        assert isinstance(fault, Paused if parent else ConnectionError)
    else:
        raise AssertionError("Expected interruption")
    assert catalog.trusted(state, "refs") == parent
    assert all(peer.objects[k] == data for k, data in prior.items())
    reserved = peer.calls["reserved"]
    staged = sum(len(v) for k,v in peer.objects.items() if k not in prior)
    if parent:
        assert len(peer.objects) == len(prior)+1
    else:
        assert peer.calls["probe"] == 1 and len(peer.objects) == reserved
    break_cost = delta(start)
    inject_outage = False
    start = clock()
    pin, report = publish()
    resume_cost = delta(start)
    assert peer.calls["reserved"] == peer.calls["POST"] == reserved == len(peer.objects)
    assert peer.calls["PUT"] == reserved+1 and peer.calls["probe"] == 1
    assert pin == catalog.trusted(state, "refs")
    assert report["resumed_bytes"] == staged
    assert report["verified_physical_bytes"] == sum(map(len, peer.objects.values()))
    actual = report["verified_physical_bytes"] - sum(map(len, prior.values()))
    assert report["delta_bytes"] + staged == actual <= estimate["delta_bytes"]
    assert all(peer.objects[k] == data for k, data in prior.items())
    for key in peer.objects.keys() - prior.keys():
        with (server / key).open("xb") as out:
            out.write(peer.objects[key])
    subprocess.run([sys.executable, "-P", "-u", __file__, label], check=True)
    target = PRIVATE / ("restored-" + label + ".db")
    assert packs.cp._sha(target) == packs.cp._sha(archive / packs.cp.DATABASE)
    measured = dict(label=label, players=1000, exact=True, network=False, catalog_included=True,
        saved_revisions=5 if not parent else 14, bytes=report["verified_physical_bytes"],
        db=receipt["database_bytes"], transfer=actual, resumed=staged, retry_bytes=report["delta_bytes"],
        bound=estimate["delta_bytes"], physical_objects=len(peer.objects), reused=receipt["reused_block_bytes"],
        packs=receipt["packs"], cost_pack=pack_cost, cost_interrupted=break_cost, cost_retry=resume_cost,
        requests=dict(peer.calls-prior_calls), maxrss_kib=[resource.getrusage(k).ru_maxrss for k in
        (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)])
    print("P8FAXRETRY",json.dumps(measured),flush=True)
    return pin, (receipt["index"], receipt["manifest"])


def main():
    for stage in ("create", "restart", "history", "check"):
        process("tools.phase5_fax_inputs", stage)
    for folder in (server, work, store):
        folder.mkdir(mode=0o700)
    catalog.initialize(state, "refs")
    peer = _Peer()
    install(peer)
    parent, prior = run(peer, "prestart", "fresh.db", None, None)
    assert (PRIVATE / "restored-prestart.db").exists()
    for stage in ("validate", "draw"):
        process("tools.phase5_fax_inputs", stage)
    assert len(read("validate")["receipts"]["validated"]["saved"]) == 7
    assert len(read("draw")["revisions"]) == 14
    run(peer, "draw", "pair.db", parent, prior)
    print("P8COMPLETE", "2 cold processes, 7 saved validations, draw and health, 14 revisions", flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) == 1:
        main()
    else:
        read_only(sys.argv[1])
