"""One local synthetic compatibility check; no network or private career inputs."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from contextlib import closing
from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

PRODUCT = frozenset(("5557c044356805d5bb09458eee068b54d0812e3c", "309dab9b7b67ac919abb2b2b5137bc547b6faddd"))
PRODUCT_TREE = "8c3791792f77061dcc2581f0bd89623ed597f22b"
OWNER = "a8342ebdf0dac2f6995e88d8529a8f95de7e8a61"
CODEC = ("phase7_blocks", "phase7_reference", "phase8_packs")


def git(path, *args):
    return subprocess.check_output(
        ["git", "-C", str(path), *args],
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1"}, timeout=30,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--product-checkout", type=Path, required=True)
    parser.add_argument("--owner-checkout", type=Path, required=True,
                        help="local object store containing exact #2207 commit and its three codec blobs")
    args = parser.parse_args()
    product = args.product_checkout.resolve(strict=True)
    product_head = git(product, "rev-parse", "HEAD").decode().strip()
    if (product_head not in PRODUCT
            or git(product, "rev-parse", "HEAD^{tree}").decode().strip() != PRODUCT_TREE):
        parser.error("Use a checkout at the exact Phase 10K product checkpoint (309dab9b or its original mirror)")
    if git(product, "status", "--porcelain", "--untracked-files=all"):
        parser.error("Product checkout must be clean")
    owner = args.owner_checkout.resolve(strict=True)
    # Materialize only unmodified, exact owner codec files (no copied runtime).
    owner_code = {name: git(owner, "show", f"{OWNER}:tools/{name}.py") for name in CODEC}
    # All runtime, fixture, subprocess and archive-engine reads come from PRODUCT.
    sys.path[:0] = [str(product / "src"), str(product)]
    os.chdir(product)
    os.environ["PYTHONPATH"] = os.pathsep.join((str(product / "src"), str(product)))
    import tools
    from beta_engine.experiment_gen2.internal import configure_internal_runtime
    from tests.support.gen2_native import NativeScenario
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
        career = NativeScenario().create(temp / "original.sqlite")
        with career.serve() as tour:
            tour.step("transition", "transport-real-advance")
            signed = tour.save()
        with closing(career.sqlite()) as db:
            head, root = db.execute("SELECT head_revision_id, head_root FROM l5_branches").fetchone()
        assert head == signed["saved_head_revision_id"]
        scope = Scope(career.run, career.source, head, root, False)
        os.environ["SQUASH_GEN2_CPP_CANONICAL"] = "off"
        configure_internal_runtime()
        archive, vault, cache = (temp / name for name in ("archive", "vault", "cache"))
        vault.mkdir(mode=0o700)
        cache.mkdir(mode=0o700)
        receipt = checkpoint.create(career.database, archive, scope)
        packed = pack.pack(archive, vault, receipt["manifest_sha256"])
        index = pack.load(LocalObjects(vault), packed["index"], packed["manifest"])
        assert index.manifest["engine"]["commit"] == product_head
        reject = temp / "reject.sqlite"
        try:
            pack.restore(index, cache, reject, asdict(replace(scope, branch="other")), source=LocalObjects(vault))
        except ValueError as exc:
            assert str(exc) == "Different checkpoint identity"
        else:
            raise AssertionError("Mismatched owner was accepted")
        assert not reject.exists() and not list(cache.iterdir())

        target = temp / "recovered.sqlite"
        result = pack.restore(index, cache, target, asdict(scope), source=LocalObjects(vault))
        assert result["replay"]["anchor"] == "not-used" and result["replay"]["steps"] == 1
        assert sha256(target.read_bytes()).hexdigest() == sha256((archive / "career.sqlite").read_bytes()).hexdigest()
        recovered = replace(career, database=target)
        with recovered.serve() as tour:
            assert tour.view()["saved_head_revision_id"] == head
            tour.step("transition", "transport-recovered-advance")
            continued = tour.save()
        with recovered.serve() as tour:
            assert tour.view()["saved_head_revision_id"] == continued["saved_head_revision_id"] != head
        with closing(career.sqlite()) as db:
            assert db.execute("SELECT head_revision_id FROM l5_branches").fetchone() == (head,)
        print(json.dumps({
            "product": product_head,
            "owner_codec": OWNER,
            "archive_bytes": packed["database_bytes"],
            "transport_bytes": packed["transport_bytes"],
            "blocks": packed["blocks"],
            "packs": packed["packs"],
            "replayed_revisions": result["replay"]["steps"],
            "wrong_branch_rejected_before_cache_population": True,
            "reopen_and_continue": True,
            "elapsed_s": round(time.monotonic() - start, 3),
        }))


if __name__ == "__main__":
    main()
