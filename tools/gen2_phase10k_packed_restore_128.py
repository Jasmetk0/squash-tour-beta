"""Local read-only-input #2207 proof for pinned generated Phase 10K S2 W1 careers."""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import resource
import shutil
import sqlite3
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, replace
from hashlib import file_digest, sha256
from pathlib import Path
from tempfile import TemporaryDirectory

PRODUCT = "f1d8d0ddd93d78e94165dc10e550dd9e68b1b59d"
PRODUCT_TREE = "d2a2d54090145db6d7761c37c17cfebff315ff85"
ORIGIN = "bb9e9e8616efdab5903cd00ef8cfca2a3a6dd320"
OWNER = "a8342ebdf0dac2f6995e88d8529a8f95de7e8a61"
CODEC = {
    "phase7_blocks": "713c468509937919a44e8ea564f328473b45655b8380b3ca07e8ecb0c2784d55",
    "phase7_reference": "a2d1316cac246ddbcfe983a8f5e258eae5aa46839e3f0eba5912a69c8dac6fc8",
    "phase8_packs": "0de72233aa0f13d24f28b14dc319348c6a809188c8fe6dc5147568c046d4e81e",
}
@dataclass(frozen=True)
class Profile:
    origin: str
    input_sha: str
    size: int
    run: str
    branch: str
    head: str
    root: str
    players: int
    rallies: int
    retired: int
    outcomes_sha: str | None = None


PROFILES = {
    "generated-128-s2w1": Profile(
        ORIGIN, "1ec169ee68c1ca97e3891fc2d773e59f1279dcc327a427d445356e7efed99844", 20_127_744,
        "run-1cf3086ebad0543ee6671fda769ed4e9", "branch-1cf3086ebad0543ee6671fda769ed4e9",
        "gen2-saved-d0749d9aa4dd4cad96a877512f03b283",
        "869dcd796d8b8e5b9c7dbc6cc23da7d6cfdefa5958f20c26c7fe6e6043abf41d",
        128, 3388, 0,
    ),
    "generated-1000-s2w1": Profile(
        "6e09d5fe193e34dc48270f2d2aa3a7ad859d70e5",
        "f2d68bfd240b036f1162cedd655c4e50ab8440d9b7ff96ab4f2348aaf88d727f", 97_497_088,
        "run-2dc031eb6510e1dcfbf60e460c26f708", "branch-2dc031eb6510e1dcfbf60e460c26f708",
        "gen2-saved-58040fe6ffd74aefa633393edd165e14",
        "7f8cba35b7dff8422bbe4bea8ad7d95408c2da36cb263452ed56be386e74ffb4",
        1000, 3092, 8, "35663bedc56eb5eee0d68ba2adf3710a58c4aa25c2706450285f9c3a297824e2",
    ),
}


def git(path, *args):
    return subprocess.check_output(
        ["git", "--no-replace-objects", "-C", str(path), *args],
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1"}, timeout=30,
    )


def checksum(path):
    with path.open("rb") as binary:
        return file_digest(binary, "sha256").hexdigest()


def sqlite_scope(path):
    with contextlib.closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        if db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone()[0]:
            raise ValueError("Expected no Working Draft in the pinned synthetic source")
        return (
            db.execute("SELECT value FROM l5_meta WHERE key='run_id'").fetchone()[0],
            db.execute("SELECT branch_id, head_revision_id, head_root FROM l5_branches").fetchall(),
            db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone()[0],
        )


def event(name, **fields):
    print(json.dumps({"stage": name, **fields}, sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--product-checkout", type=Path, required=True)
    parser.add_argument("--owner-checkout", type=Path, required=True)
    parser.add_argument("--synthetic-checkpoint", type=Path, required=True)
    parser.add_argument("--profile", choices=PROFILES, default="generated-128-s2w1")
    parser.add_argument("--mode", choices=("input-only", "pack-only", "full"), default="full")
    args = parser.parse_args()
    profile = PROFILES[args.profile]
    product = args.product_checkout.resolve(strict=True)
    owner = args.owner_checkout.resolve(strict=True)
    source = args.synthetic_checkpoint.resolve(strict=True)
    if (git(product, "rev-parse", "HEAD").decode().strip() != PRODUCT
            or git(product, "rev-parse", "HEAD^{tree}").decode().strip() != PRODUCT_TREE
            or git(product, "status", "--porcelain", "--untracked-files=all")):
        parser.error("Use a clean detached exact f1d8 product checkout")
    if source.stat().st_size != profile.size or checksum(source) != profile.input_sha or any(
        os.path.lexists(str(source) + suffix) for suffix in ("-wal", "-shm", "-journal")
    ):
        parser.error("Only the immutable checksummed generated S2W1 checkpoint is authorized")
    owner_code = {name: git(owner, "show", f"{OWNER}:tools/{name}.py") for name in CODEC}
    if any(sha256(data).hexdigest() != CODEC[name] for name, data in owner_code.items()):
        parser.error("Owner codec file hash did not match the reviewed local sources")
    identity = (profile.run, [(profile.branch, profile.head, profile.root)], 134)
    if sqlite_scope(source) != identity:
        parser.error("Wrong sealed synthetic source Run, Branch or Saved head")
    event("input-verified", profile=args.profile, input_bytes=profile.size, input_sha256=profile.input_sha,
          product=PRODUCT, product_tree=PRODUCT_TREE, generation_harness=profile.origin,
          owner_codec=OWNER, published_codec_source_sha256=CODEC)
    if args.mode == "input-only":
        return

    sys.path[:0] = [str(product / "src"), str(product)]
    os.chdir(product)
    os.environ["PYTHONPATH"] = os.pathsep.join((str(product / "src"), str(product)))
    import tools
    from beta_engine.experiment_gen2.internal import configure_internal_runtime
    from tests.support.gen2_native import NativeCareer
    from tools import phase6_checkpoint as checkpoint
    from tools.phase6_checkpoint_verify import Scope

    start = time.monotonic()
    with TemporaryDirectory(prefix="gen2-packed-restore-") as work:
        temp = Path(work)
        staged = temp / "owner-codec"
        staged.mkdir(mode=0o700)
        for name, code in owner_code.items():
            (staged / f"{name}.py").write_bytes(code)
        tools.__path__.append(str(staged))
        from tools.phase7_blocks import LocalObjects

        from tools import phase8_packs as pack

        if any(Path(sys.modules[f"tools.{name}"].__file__).resolve().parent != staged for name in CODEC):
            raise RuntimeError("The reviewed owner codec was shadowed by another module")

        copy = temp / "source-copy.sqlite"
        shutil.copyfile(source, copy)
        copy.chmod(0o600)
        assert checksum(copy) == profile.input_sha
        run, pointers, revisions = sqlite_scope(copy)
        [(branch, head, root)] = pointers
        assert (run, pointers, revisions) == identity
        scope = Scope(run, branch, head, root, False)

        os.environ["SQUASH_GEN2_CPP_CANONICAL"] = "off"
        configure_internal_runtime()
        archive, vault, cache = (temp / name for name in ("archive", "vault", "cache"))
        vault.mkdir(mode=0o700)
        cache.mkdir(mode=0o700)
        tick = time.monotonic()
        event("export-start")
        receipt = checkpoint.create(copy, archive, scope)
        event("export", wall_s=round(time.monotonic() - tick, 3), manifest=receipt["manifest_sha256"])
        tick = time.monotonic()
        packed = pack.pack(archive, vault, receipt["manifest_sha256"])
        index = pack.load(LocalObjects(vault), packed["index"], packed["manifest"])
        assert index.manifest["engine"]["commit"] == PRODUCT
        assert index.manifest["verification"]["saved"]["revisions"] == 134
        event("pack", wall_s=round(time.monotonic() - tick, 3), measure=packed,
              observer_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        if args.mode == "pack-only":
            assert checksum(source) == profile.input_sha and sqlite_scope(copy) == identity
            event("pack-only-finished", full_replay_done=False)
            return

        reject = temp / "reject.sqlite"
        for wrong in (replace(scope, branch="other"), replace(scope, run="other")):
            try:
                pack.restore(index, cache, reject, asdict(wrong), source=LocalObjects(vault))
            except ValueError as exc:
                assert str(exc) == "Different checkpoint identity"
            else:
                raise AssertionError("Mismatched Run or Branch was accepted")
            assert not reject.exists() and not list(cache.iterdir())

        # Bind the negative fixture to a coherent manifest and index checksum.
        # A foreign commit must fail at the engine gate, not an earlier hash mismatch.
        with (vault / packed["index"]).open("rb") as raw:
            foreign = pack._decode(raw.read())
        foreign["recipe"]["manifest"]["engine"]["commit"] = profile.origin
        raw = pack._index_bytes(foreign["recipe"], index.packs, index.locations)
        wrong_index = pack.Index(raw, sha256(raw).hexdigest(), sha256(checkpoint._encode(
            foreign["recipe"]["manifest"]
        )).hexdigest())
        try:
            pack.restore(wrong_index, cache, reject, asdict(scope), source=LocalObjects(vault))
        except ValueError as exc:
            assert str(exc) == "Incompatible engine"
        else:
            raise AssertionError("Foreign engine stamp was accepted")
        assert not reject.exists() and not list(cache.iterdir())
        event("negative", wrong_owner_rejected=True, wrong_engine_rejected=True)

        target = temp / "recovered.sqlite"
        tick = time.monotonic()
        event("restore-start")
        result = pack.restore(index, cache, target, asdict(scope), source=LocalObjects(vault))
        assert result["replay"]["anchor"] == "not-used" and result["replay"]["steps"] == 133
        assert checksum(target) == checksum(archive / "career.sqlite")
        event("restore", wall_s=round(time.monotonic() - tick, 3), replay=result["replay"],
              archive_target_sha256=checksum(target))

        recovered = NativeCareer(target, {"run_id": run, "branch_id": branch})
        tick = time.monotonic()
        with recovered.serve() as tour:
            view = tour.view()
            assert view["saved_head_revision_id"] == head
            editions = view["edition_evidence"]
            assert len(editions) == 8
            matches = sum(len(row["matches"]) for row in editions.values())
            rallies = sum(m["rally_count"] for row in editions.values() for m in row["matches"])
            assert (matches, rallies) == (60, profile.rallies)
            awards = {(row["player_id"], eid): (row["qualification_points"], row["main_points"])
                      for eid, result in editions.items() for row in result["results"]}
            contributions = {(pid, row["edition_id"]): (row["qualification_points"], row["main_points"])
                             for pid, rows in view["contributions"].items() for row in rows}
            week = view["state"]["week"]
            assert (week["season_index"], week["week"]) == (1, 1)
            outcomes_sha = sha256(json.dumps(editions, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            if profile.outcomes_sha is not None:
                assert outcomes_sha == profile.outcomes_sha
                assert len(view["players"]) == profile.players
                assert sum(row["status"] == "retired" for row in view["players"]) == profile.retired
                assert awards == contributions and len(awards) == 68
            event("cold-open", wall_s=round(time.monotonic() - tick, 3), matches=matches,
                  rallies=rallies, editions=len(editions), awards=len(awards), week=week,
                  exact_signed_outcomes_sha256=outcomes_sha)
            if profile.outcomes_sha is not None:
                assert checksum(source) == profile.input_sha and sqlite_scope(copy) == identity
                event("cold-proof-finished", product=PRODUCT, owner_codec=OWNER, source_unchanged=True,
                      observer_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      total_wall_s=round(time.monotonic() - start, 3), continued_into_s2w2=False)
                return
            tick = time.monotonic()
            tour.step("transition", "transport-128-recovered-advance")
            continued = tour.save()
            assert continued["edition_evidence"] == editions
        with recovered.serve() as tour:
            reopened = tour.view()
            assert reopened["saved_head_revision_id"] == continued["saved_head_revision_id"] != head
            assert reopened["edition_evidence"] == editions
        assert sqlite_scope(target)[2] == 135
        assert sqlite_scope(copy) == (run, pointers, 134)
        assert checksum(source) == profile.input_sha
        event("continued", wall_s=round(time.monotonic() - tick, 3), week=reopened["state"]["week"],
              saved_head=reopened["saved_head_revision_id"], source_sha256=checksum(source),
              product=PRODUCT, owner_codec=OWNER, total_wall_s=round(time.monotonic() - start, 3))


if __name__ == "__main__":
    main()
