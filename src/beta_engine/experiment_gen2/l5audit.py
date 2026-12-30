"""Gen II-L5 deferred audit pieces (K-20 for L5): re-derive stored facts from bytes.

Each check streams closed segments one at a time (bounded memory, O(H) time)
and compares a fact that the warm path trusts with its re-derivation:

* ``audit_checkpoint``: the K-24 checkpoint fingerprint of a revision, i.e. the
  production ``canonical_hash`` of the complete checkpoint (closed + window
  events), and the stored SHA-256 state at the closed boundary.

* ``replay_audit``: K-20 for L5. From the migration base (whose source was
  opened with the complete production verification), every later revision's
  stored step requests are executed again by the production services, and the
  rebuilt revision must equal the stored one exactly: every component manifest,
  the closed-history summary (all segment roots, the K-24 state, summary facts),
  the steps and both fingerprints. Memory stays the window; time is O(H)
  (the whole simulation runs again, matches included).

* audit anchor (K-26): a successful replay records ``(revision, root, code
  manifest)`` for its branch. The next replay starts there and re-executes only
  the revisions written after it (O(new), not O(H)). An anchor is ignored as
  STALE when the code/dependency manifest changed (``validator_manifest``) or
  its revision is no longer on the branch lineage (the branch was rewound or
  replaced); the replay then starts at the migration base again. The anchor has
  no key: it is as trustworthy as write access to the store file (see the
  Phase 8 report, K-26), which is why it only shortens a replay and never
  replaces the production verification of the migration base.

A failed check names the revision; nothing is repaired or re-signed.
"""

from __future__ import annotations

import hashlib
import json

from beta_engine.experiment_gen2.l2 import CP_KEY
from beta_engine.experiment_gen2.l5hash import CheckpointHash, checkpoint_suffix
from beta_engine.experiment_gen2.l5store import (
    EMPTY_SCHEMA,
    FAX_SETUP_SCHEMA,
    ClosedSeq,
)
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def _canon(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def audit_checkpoint(store, run_id, revision_id, root):
    header = store.read_header(run_id, revision_id, root)
    summary = store.get_json(header["summary"])
    manifest = store.get_json(header["components"][CP_KEY])
    frame = manifest["frame"]
    part = manifest["seqs"]["cp.events"]
    data = summary["closed"]["cp.events"]
    seq = ClosedSeq("cp.events", data["base"], data["pages"], data["tail"])
    if (part["base"] != seq.base or part["closed_root"] != seq.root
            or part["count"] != seq.base + len(part["window"])):
        raise G2IntegrityError(f"{revision_id}: checkpoint window differs from closed history")

    state = hashlib.sha256(b'{"branch_id":' + _canon(frame["branch_id"]) + b',"competition_root":')
    state.update(store.get_utf8_bytes(manifest["root_cp"]))
    state.update(b',"events":[')
    count = 0

    def extend(digests):
        # A segment/window can hold many complete rally logs. Keep a few
        # inflated events at a time and hash every occurrence in Saved order.
        nonlocal count
        for _, raw in store.iter_utf8_bytes(digests):
            if count:
                state.update(b",")
            state.update(raw)
            count += 1

    def closed_events():
        # Check every segment before any of its events is read.
        start = 0
        for segment_digest in seq.segments(store):
            segment = store.get_json(segment_digest)
            seq._check_segment(segment)
            if segment["start"] != start:
                raise G2IntegrityError(f"{revision_id}: closed events are not contiguous")
            start += len(segment["elements"])
            yield from segment["elements"]

    extend(closed_events())
    if count != seq.base:
        raise G2IntegrityError(f"{revision_id}: closed events do not add up to their base")
    suffix = checkpoint_suffix(type("F", (), frame))
    saved = CheckpointHash.from_json(summary["cp_hash"], None)
    boundary = state.copy()
    boundary.update(suffix)
    if saved.closed != count or saved.base.copy().update(suffix).hexdigest() != boundary.hexdigest():
        raise G2IntegrityError(f"{revision_id}: stored checkpoint hash state differs from the closed events")
    extend(part["window"])
    actual = state.copy()
    actual.update(suffix)
    if actual.hexdigest() != header["checkpoint_fingerprint"]:
        raise G2IntegrityError(f"{revision_id}: checkpoint fingerprint differs from its complete events")
    return {"revision_id": revision_id, "events": count, "fingerprint": header["checkpoint_fingerprint"]}


def lineage(store, run_id, branch_id):
    """Authenticated migration-to-HEAD chain, including genuine fork boundaries."""
    return [(rid, root) for rid, root, _ in reversed(
        store.authenticated_lineage(run_id, branch_id))]


ANCHOR_FORMAT = "g2.l5.audit_anchor.v1"


def _anchor_key(run_id, branch_id):
    return f"audit_anchor:{run_id}:{branch_id}"


def read_anchor(store, run_id, branch_id, chain=None):
    """The usable anchor as an index into ``chain``, or (None, reason)."""
    from beta_engine.experiment_gen2.attest import validator_manifest

    row = store.db.execute("SELECT value FROM l5_meta WHERE key=?", (_anchor_key(run_id, branch_id),)).fetchone()
    if row is None:
        return None, "none"
    anchor = json.loads(row[0])
    if anchor.get("format") != ANCHOR_FORMAT:
        return None, "foreign"
    if anchor.get("manifest") != validator_manifest():
        return None, "stale-code"
    chain = chain if chain is not None else lineage(store, run_id, branch_id)
    position = (anchor.get("revision_id"), anchor.get("root"))
    if position not in chain:
        return None, "stale-lineage"
    if store.read_header(run_id, *position).get("payload_schema_version") == FAX_SETUP_SCHEMA:
        return None, "unsupported-fax-setup"
    return chain.index(position), "ok"


def write_anchor(store, run_id, branch_id, revision_id, root, steps):
    from beta_engine.experiment_gen2.attest import validator_manifest

    if store.read_header(run_id, revision_id, root).get("payload_schema_version") == FAX_SETUP_SCHEMA:
        raise ValueError("Native FAX setup and W1 pilot forbid audit anchors")
    value = json.dumps({"format": ANCHOR_FORMAT, "revision_id": revision_id, "root": root,
                        "manifest": validator_manifest(), "replayed_steps": steps}, sort_keys=True)
    store.db.execute("INSERT OR REPLACE INTO l5_meta VALUES (?, ?)", (_anchor_key(run_id, branch_id), value))


def verification_status(store, run_id, branch_id, head):
    """``audited`` when the K-26 anchor is HEAD; else how many revisions are unverified."""
    chain = lineage(store, run_id, branch_id)
    index, reason = read_anchor(store, run_id, branch_id, chain)
    if index is None:
        return {"status": "unverified", "anchor": reason, "unverified_revisions": len(chain) - 1}
    pending = len(chain) - 1 - index
    if chain[-1] != tuple(head):
        return {"status": "unverified", "anchor": "head-moved", "unverified_revisions": pending}
    return {"status": "audited" if not pending else "unverified", "anchor": reason,
            "unverified_revisions": pending}


def _pre_anchor_targets(bound, start):
    """Keep only pre-anchor roots referenced by a later Restore on this exact lineage."""
    if not start:
        return ()
    # bound runs newest to oldest, while start indexes the reversed chain.
    cut = len(bound) - 1 - start
    targets = set()
    for i in range(cut):
        header = bound[i][2]
        if header.get("kind") == "branch_restore_saved_revision":
            change = header.get("change_summary")
            target = change.get("target_saved_revision_id") if isinstance(change, dict) else None
            if isinstance(target, str):
                targets.add(target)
    if not targets:
        return ()
    return tuple(row[:2] for row in bound[cut + 1:] if row[0] in targets)


def replay_audit(store, run_id, branch_id, *, until=None, progress=None, from_anchor=False, anchor=False,
                 workers=1):
    """Re-execute stored steps; ``from_anchor`` resumes at a usable K-26 anchor, ``anchor`` records one.

    ``workers`` above one replays consecutive segments of the same chain in
    child processes, see ``replay_segments``. Every step and every revision is
    still executed and compared exactly once.
    """
    bound = store.authenticated_lineage(run_id, branch_id)
    if bound[-1][2].get("payload_schema_version") == FAX_SETUP_SCHEMA:
        from beta_engine.experiment_gen2.fax_neutral_setup import audit_setup

        if until is not None or progress is not None or from_anchor or anchor:
            raise ValueError("Native FAX setup requires complete anchor-free replay")
        return audit_setup(store, run_id, branch_id)

    # A long career has tens of thousands of revisions: keep their identities only.
    chain = [(rid, root) for rid, root, _ in reversed(bound)]
    start, reason = read_anchor(store, run_id, branch_id, chain) if from_anchor else (None, "not-used")
    prior = _pre_anchor_targets(bound, start)
    del bound
    chain = chain[start or 0:]
    base = store.read_header(run_id, *chain[0])
    if base.get("payload_schema_version") == EMPTY_SCHEMA:
        from beta_engine.experiment_gen2.native_empty import audit_manual

        if until is not None or progress is not None or from_anchor or anchor:
            raise ValueError("Manual exhibition audit requires complete anchor-free replay")
        return audit_manual(store, run_id, branch_id)
    sporting = base.get("sporting_branch_id") or base["branch_id"]
    if until is not None:
        chain = chain[:max(until, 1)]
    if workers > 1:
        from beta_engine.experiment_gen2.replay_segments import replay_in_segments

        steps = replay_in_segments(store, run_id, sporting, branch_id, chain, workers=workers,
                                   progress=progress, prior=prior)
    else:
        steps = replay_range(store, run_id, sporting, branch_id, chain, 0, len(chain) - 1,
                             progress=progress, prior=prior)
    if anchor and until is None:
        write_anchor(store, run_id, branch_id, *chain[-1], steps)
    return {"revisions": len(chain) - 1, "steps": steps, "head": chain[-1][0] if until is None else None,
            "started_at": chain[0][0], "anchor": reason}


def _check_restore(store, run_id, rid, header, seen):
    change = header.get("change_summary")
    target_id = change.get("target_saved_revision_id") if isinstance(change, dict) else None
    if not isinstance(target_id, str) or target_id not in seen:
        raise G2IntegrityError(f"Restore {rid} does not reproduce an audited ancestor")
    target = store.read_header(run_id, target_id, seen[target_id])
    same = ("top", "components", "summary", "tour_fingerprint", "checkpoint_fingerprint")
    if (header.get("steps") != [] or change.get("previous_head_revision_id") != header["parent_revision_id"]
            or any(k not in header or k not in target or header[k] != target[k] for k in same)):
        raise G2IntegrityError(f"Restore {rid} does not reproduce an audited ancestor")


def replay_range(store, run_id, sporting, pointer, chain, first, last, *, progress=None, prior=()):
    """Load the stored revision ``chain[first]`` and re-execute everything up to ``chain[last]``.

    The states up to ``first`` must be proven by the caller: it is the replayed
    base, or another call ends exactly there. Only Restore targets on the
    authenticated prefix preceding a resumed anchor may appear in prior.
    """
    from beta_engine.experiment_gen2 import closing_rule, k27, native_finals_admission
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    rt = L5Runtime(store, run_id, sporting, pointer=pointer)
    rt._replay = rt._settles_matches = True
    # The one-process Replay reaches a later state by execution and never verifies
    # its archive again on the way. Neither does a segment starting there.
    rt._replay_continues = first > 0
    rt._load_head(semantic=False, head=chain[first])
    rt._replay_continues = False
    steps = 0
    seen = dict(prior)
    seen.update(chain[:first + 1])
    for count in range(first + 1, last + 1):
        rid, root = chain[count]
        header = store.read_header(run_id, rid, root)
        if header.get("kind") == "branch_restore_saved_revision":
            _check_restore(store, run_id, rid, header, seen)
            if "k27" in rt.summary:
                k27.audit_history(rt)  # the following Restore may drop this prefix
            rt._load_head(semantic=False, head=(rid, root))
            seen[rid] = root
            if progress:
                progress(count, rid)
            continue
        if rt.k27_enabled:
            # A run can opt in after prior L5 weeks. Select only the requested
            # policy. replay_check still re-derives and compares every byte.
            policy = store.get_json(header["summary"])["closing_policy"]
            rt._activate_k27 = policy in closing_rule.K27_POLICIES
            if "k27" in rt.summary and not rt._activate_k27:
                raise G2IntegrityError("K-27 downgrade without Restore")
        for digest in header["steps"]:
            request = store.get_json(digest)
            rt.replayed_admission = native_finals_admission.replayed(store, header, request)
            rt.execute(request, journal=False)
            if request.get("command", {}).get("action") in {"transition", "season-transition"}:
                rt.settle_matches(unused=True)
            steps += 1
        rt.replay_check(header, root)
        seen[rid] = root
        if progress:
            progress(count, rid)
    if last == len(chain) - 1 and "k27" in rt.summary:
        k27.audit_history(rt)
    rt.settle_matches()
    rt.close()
    return steps


def _check_fax_pilot_blobs(store, header, *, publication=False):
    """Read every reachable physical blob; a matching metadata digest alone is insufficient."""
    from beta_engine.experiment_gen2.l2 import HEALTH_KEY, LIFECYCLE_KEY, TOUR_KEY

    for digest in header["top"].values():
        if digest is not None:
            store.get_blob(digest)
    summary = store.get_json(header["summary"])
    for name, item in summary["closed"].items():
        if not (item["base"] or item["pages"] or item["tail"]):
            continue
        if not publication:
            raise G2IntegrityError("Experimental W1 cannot gain closed history")
        closed = ClosedSeq(name, item["base"], item["pages"], item["tail"])
        closed.load(store)
        for digest in closed.element_digests(store):
            store.get_blob(digest)
    for name, digest in header["components"].items():
        if name not in (TOUR_KEY, CP_KEY, LIFECYCLE_KEY, HEALTH_KEY):
            store.get_blob(digest)
            continue
        manifest = store.get_json(digest)
        for key in ("root_cp", "root_tour"):
            if key in manifest:
                store.get_blob(manifest[key])
        for part in manifest["seqs"].values():
            if part["base"] and not publication:
                raise G2IntegrityError("Experimental W1 cannot gain a closed window")
            for item in part["window"]:
                store.get_blob(item)


def _open_verified_fax_w1_pilot(
    store, run_id, branch_id, expected_head, *, completion=False, publication=False, four=False,
    four_completion=False, four_publication=False, four_w2_first_play=False,
    four_w2_completion=False, four_w3_publication=False, four_w3_completion=False,
):
    """Replay the actual current pointer from its stage-nine authority, without an anchor."""
    from beta_engine.experiment_gen2.fax_neutral_setup import (
        _audit_setup_prefix,
        _require_pinned_head,
    )
    from beta_engine.experiment_gen2.l5store import (
        FAX_FOUR_W1_COMPLETION_SAVE,
        FAX_FOUR_W1_PILOT_SAVE,
        FAX_FOUR_W2_COMPLETION_SAVE,
        FAX_FOUR_W2_FIRST_PLAY_SAVE,
        FAX_FOUR_W2_PUBLICATION_SAVE,
        FAX_FOUR_W3_COMPLETION_SAVE,
        FAX_FOUR_W3_PUBLICATION_SAVE,
        FAX_FOUR_W3_RESTORE_SAVE,
        FAX_FOUR_W3_RESUME_SAVE,
        FAX_FOUR_W3_MAX_SEQUENCE,
        FAX_SETUP_FOUR_OPENING_FRAME,
        FAX_SETUP_OPENING_FRAME,
        FAX_W1_COMPLETION_MAX_SEQUENCE,
        FAX_W1_COMPLETION_SAVE,
        FAX_W1_PILOT_SAVE,
        FAX_W2_PUBLICATION_SAVE,
    )
    from beta_engine.experiment_gen2.ledger import G2ConflictError
    from beta_engine.experiment_gen2.runtime_l5 import (
        TOUR_SUMMARY,
        FaxW1CompletionRuntime,
        FaxW1PilotRuntime,
        FaxW2PublicationRuntime,
    )

    if (
        (four and (completion or publication))
        or (four_completion and not four)
        or (four_publication and not four_completion)
        or (four_w2_first_play and not four_publication)
        or (four_w2_completion and not four_w2_first_play)
        or (four_w3_publication and not four_w2_completion)
        or (four_w3_completion and not four_w3_publication)
    ):
        raise G2IntegrityError("Mixed experimental FAX run modes are not supported")

    restore_at = None

    def required_kind(sequence):
        if four_w3_completion and restore_at is not None and sequence >= restore_at:
            return FAX_FOUR_W3_RESTORE_SAVE if sequence == restore_at else FAX_FOUR_W3_RESUME_SAVE
        if four:
            if four_w3_completion and sequence > 33:
                return FAX_FOUR_W3_COMPLETION_SAVE
            if four_w3_publication and sequence == 33:
                return FAX_FOUR_W3_PUBLICATION_SAVE
            if four_w2_completion and sequence > 25:
                return FAX_FOUR_W2_COMPLETION_SAVE
            if four_w2_first_play and sequence in (24, 25):
                return FAX_FOUR_W2_FIRST_PLAY_SAVE
            if four_publication and sequence == 23:
                return FAX_FOUR_W2_PUBLICATION_SAVE
            return FAX_FOUR_W1_COMPLETION_SAVE if four_completion and sequence > 13 else FAX_FOUR_W1_PILOT_SAVE
        if publication and sequence == 22:
            return FAX_W2_PUBLICATION_SAVE
        return FAX_W1_PILOT_SAVE if sequence <= 12 else FAX_W1_COMPLETION_SAVE

    _require_pinned_head(expected_head)
    if store.db.in_transaction:
        raise G2IntegrityError("Experimental W1 requires its own coherent read snapshot")
    store.assert_same_file()
    store.db.execute("BEGIN")
    rt = None
    try:
        chain = store.authenticated_lineage(run_id, branch_id, expected_head=expected_head)
        if four:
            from beta_engine.experiment_gen2.fax_four_w1_completion import FINAL_SEQUENCE
            from beta_engine.experiment_gen2.fax_four_w1_pilot_policy import FIRST_SLOT_SEQUENCE

            if four_w2_completion:
                from beta_engine.experiment_gen2.fax_four_w2_completion import (
                    FINAL_SEQUENCE as W2_FINAL_SEQUENCE,
                )

                if four_w3_completion:
                    from beta_engine.experiment_gen2.fax_four_w3_completion import (
                        FINAL_SEQUENCE as W3_FINAL_SEQUENCE,
                    )

                    permitted = W2_FINAL_SEQUENCE + 1 <= len(chain) <= FAX_FOUR_W3_MAX_SEQUENCE
                    restores = [index for index, (_, _, row) in enumerate(reversed(chain), 1)
                                if row["kind"] == FAX_FOUR_W3_RESTORE_SAVE]
                    if len(restores) > 1:
                        raise G2IntegrityError("Duplicate reviewed W3 Restore")
                    restore_at = restores[0] if restores else None
                    if ((restore_at is None and len(chain) > W3_FINAL_SEQUENCE)
                            or (restore_at is not None and
                                len(chain) - restore_at > W3_FINAL_SEQUENCE - 33)):
                        raise G2IntegrityError("Reviewed W3 resume exceeds its exact sporting scope")
                elif four_w3_publication:
                    permitted = len(chain) in (W2_FINAL_SEQUENCE, W2_FINAL_SEQUENCE + 1)
                else:
                    permitted = 25 <= len(chain) <= W2_FINAL_SEQUENCE
            elif four_w2_first_play:
                permitted = len(chain) in (23, 24, 25)
            elif four_publication:
                permitted = len(chain) in (FINAL_SEQUENCE, FINAL_SEQUENCE + 1)
            elif four_completion:
                permitted = FIRST_SLOT_SEQUENCE <= len(chain) <= FINAL_SEQUENCE
            else:
                permitted = 9 <= len(chain) <= FIRST_SLOT_SEQUENCE
        elif publication:
            permitted = len(chain) in (21, 22)
        elif completion:
            permitted = 12 <= len(chain) <= FAX_W1_COMPLETION_MAX_SEQUENCE
        else:
            permitted = 9 <= len(chain) <= 12
        opening_kind = FAX_SETUP_FOUR_OPENING_FRAME if four else FAX_SETUP_OPENING_FRAME
        if (
            not permitted
            or chain[-9][2]["kind"] != opening_kind
            or any(h["kind"] != required_kind(h["sequence"]) for _, _, h in chain[:-9])
        ):
            if publication:
                raise G2IntegrityError("Experimental publication requires the exact completed W1 lineage")
            raise G2IntegrityError("Experimental W1 requires an authenticated stage-nine opening and bounded Saves")
        if store.db.execute("SELECT 1 FROM l5_drafts WHERE branch_id=? LIMIT 1", (branch_id,)).fetchone():
            raise G2ConflictError("Experimental W1 refuses a Working Draft tail")
        _audit_setup_prefix(store, run_id, branch_id, chain[-9:])
        runtime_type = (
            FaxW2PublicationRuntime if publication else
            FaxW1CompletionRuntime if completion else FaxW1PilotRuntime
        )
        if four:
            from beta_engine.experiment_gen2.fax_four_w1_first_play import FaxFourW1PilotRuntime

            if four_w3_completion:
                from beta_engine.experiment_gen2.fax_four_w3_continue import (
                    FaxFourW3CompletionRuntime,
                )

                runtime_type = FaxFourW3CompletionRuntime
            elif four_w3_publication:
                from beta_engine.experiment_gen2.fax_four_w3_publish_runtime import (
                    FaxFourW3PublicationRuntime,
                )

                runtime_type = FaxFourW3PublicationRuntime
            elif four_w2_completion:
                from beta_engine.experiment_gen2.fax_four_w2_continue import FaxFourW2CompletionRuntime

                runtime_type = FaxFourW2CompletionRuntime
            elif four_w2_first_play:
                from beta_engine.experiment_gen2.fax_four_w2_first_play import FaxFourW2FirstSlotRuntime

                runtime_type = FaxFourW2FirstSlotRuntime
            elif four_publication:
                from beta_engine.experiment_gen2.fax_four_w2_publish_runtime import FaxFourW2PublicationRuntime

                runtime_type = FaxFourW2PublicationRuntime
            elif four_completion:
                from beta_engine.experiment_gen2.fax_four_w1_continue import FaxFourW1CompletionRuntime

                runtime_type = FaxFourW1CompletionRuntime
            else:
                runtime_type = FaxFourW1PilotRuntime
        rt = runtime_type(store, run_id, branch_id)
        if four:
            # One actually authenticated newest-first chain in the current
            # read snapshot. The selector may only examine the suffix rooted
            # at each re-executed historical cursor-zero head.
            rt._four_w1_replay_chain = tuple(chain)
            if four_w2_first_play:
                rt._four_w2_replay_chain = rt._four_w1_replay_chain
        if (publication or four_publication) and not rt.k27_enabled:
            raise G2IntegrityError("Experimental publication requires the configured K-27 L5 profile")
        rt._native_writer = None
        rt._replay = True
        rt._bind_opening(chain[-9])
        w3_publication = None
        w3_abandoned_commands = []
        for rid, root, header in reversed(chain[:-9]):
            if header["kind"] == FAX_FOUR_W3_RESTORE_SAVE:
                from beta_engine.experiment_gen2.fax_four_w3_restore import (
                    apply_verified_restore, restore_header,
                )

                if w3_publication is None or header != restore_header(
                    (rt.head_id, rt.head_root, rt.header), w3_publication, rid,
                ):
                    raise G2IntegrityError("W3 Restore did not copy the independently replayed publication")
                apply_verified_restore(
                    rt, rid, root, header, w3_publication, w3_abandoned_commands,
                )
                audit_checkpoint(store, run_id, rid, root)
                continue
            (step,) = header["steps"]
            rt.execute(store.get_json(step), journal=False)
            rt._require_single_pilot_step()
            kind = required_kind(header["sequence"])
            if header != {
                **rt.header,
                "kind": kind,
                "revision_id": rid,
                "sequence": rt.header["sequence"] + 1,
                "parent_revision_id": rt.head_id,
                "parent_root": rt.head_root,
                "change_summary": {"kind": kind, "summary": TOUR_SUMMARY,
                                   "tour_fingerprint": rt.tour_fingerprint},
                "components": header["components"],
                "summary": header["summary"],
                "steps": [step],
                "tour_fingerprint": rt.tour_fingerprint,
                "checkpoint_fingerprint": rt.cp_fp,
            }:
                raise G2IntegrityError("Experimental W1 Saved header differs from the computed revision")
            rt.replay_check(header, root)
            if kind == FAX_FOUR_W3_PUBLICATION_SAVE:
                w3_publication = (rid, root, header)
            if kind == FAX_FOUR_W3_COMPLETION_SAVE:
                w3_abandoned_commands.append(store.get_json(step)["command"]["command_id"])
            has_sporting_closure = kind in (
                FAX_W2_PUBLICATION_SAVE, FAX_FOUR_W2_PUBLICATION_SAVE,
                FAX_FOUR_W2_FIRST_PLAY_SAVE, FAX_FOUR_W2_COMPLETION_SAVE,
                FAX_FOUR_W3_PUBLICATION_SAVE, FAX_FOUR_W3_COMPLETION_SAVE, FAX_FOUR_W3_RESUME_SAVE,
            )
            _check_fax_pilot_blobs(store, header, publication=has_sporting_closure)
            audit_checkpoint(store, run_id, rid, root)
            if has_sporting_closure:
                from beta_engine.experiment_gen2 import k27

                k27.audit_history(rt)
        if four_completion and rt.header["sequence"] == FINAL_SEQUENCE:
            from beta_engine.experiment_gen2.fax_four_w1_completion import require_complete_four_w1

            require_complete_four_w1(rt, frozen=rt._frozen_four_w2_edition)
        if four_publication and rt.header["sequence"] == FINAL_SEQUENCE + 1:
            from beta_engine.experiment_gen2.fax_four_w2_publication import require_published_four_w2

            require_published_four_w2(rt, frozen=rt._frozen_four_w2_edition)
        if four_w2_completion and rt.header["sequence"] == W2_FINAL_SEQUENCE:
            from beta_engine.experiment_gen2.fax_four_w2_completion import require_complete_four_w2

            require_complete_four_w2(rt, frozen=rt._frozen_four_w2_completion)
        if four_w3_publication and rt.header["sequence"] == W2_FINAL_SEQUENCE + 1:
            from beta_engine.experiment_gen2.fax_four_w3_publication import (
                require_published_four_w3,
            )

            require_published_four_w3(rt, frozen=rt._frozen_four_w2_completion)
        if four_w3_completion:
            from beta_engine.experiment_gen2.fax_four_w3_completion import (
                logical_w3_sequence, require_complete_four_w3,
            )

            if logical_w3_sequence(rt) == W3_FINAL_SEQUENCE:
                require_complete_four_w3(rt, frozen=rt._frozen_four_w3_completion)
        if publication and rt.header["sequence"] == 21:
            from beta_engine.experiment_gen2.fax_w2_publication import (
                _require_terminal_pair,
            )

            _require_terminal_pair(rt)
        store.db.execute("ROLLBACK")  # End the read snapshot; no ledger writes.
        rt._replay = False
        if four:
            del rt._four_w1_replay_chain
        if four_w2_first_play:
            del rt._four_w2_replay_chain
        rt._check_head()  # A writer may have moved the pointer after the snapshot.
        rt._reject_existing_pilot_draft()
        return rt
    except BaseException:
        if store.db.in_transaction:
            store.db.execute("ROLLBACK")
        if rt is not None:
            rt.close()
        raise


def audit_fax_w1_pilot(store, run_id, branch_id, *, expected_head):
    """Dedicated, complete read-only replay; does not create or accept an anchor."""
    return _audit_fax_w1(store, run_id, branch_id, expected_head, completion=False)


def audit_fax_four_w1_first_slot(store, run_id, branch_id, *, expected_head):
    """Independently replay only the reviewed four-Edition W1 first slot."""
    rt = _open_verified_fax_w1_pilot(store, run_id, branch_id, expected_head, four=True)
    try:
        return {
            "started_at": rt._fax_review_heads[0][0],
            "head": rt.head_id,
            "root": rt.head_root,
            "setup_revisions": 9,
            "steps": rt.header["sequence"] - 9,
            "anchor": "not-used",
        }
    finally:
        rt.close()


def audit_fax_four_w1_completion(store, run_id, branch_id, *, expected_head):
    """Independently replay the exact four-Edition W1, stopping before W2."""
    rt = _open_verified_fax_w1_pilot(
        store, run_id, branch_id, expected_head, four=True, four_completion=True,
    )
    try:
        return {
            "started_at": rt._fax_review_heads[0][0],
            "head": rt.head_id,
            "root": rt.head_root,
            "setup_revisions": 9,
            "steps": rt.header["sequence"] - 9,
            "anchor": "not-used",
        }
    finally:
        rt.close()


def audit_fax_four_w2_publication(store, run_id, branch_id, *, expected_head):
    """Independently replay four-Edition W1 and its single genuine W2 publication."""
    rt = _open_verified_fax_w1_pilot(
        store, run_id, branch_id, expected_head,
        four=True, four_completion=True, four_publication=True,
    )
    try:
        return {
            "started_at": rt._fax_review_heads[0][0],
            "head": rt.head_id,
            "root": rt.head_root,
            "setup_revisions": 9,
            "steps": rt.header["sequence"] - 9,
            "anchor": "not-used",
        }
    finally:
        rt.close()


def audit_fax_four_w2_first_slot(store, run_id, branch_id, *, expected_head):
    """Independently replay exact four-Edition W2 Draw and first actual slot."""
    rt = _open_verified_fax_w1_pilot(
        store, run_id, branch_id, expected_head, four=True,
        four_completion=True, four_publication=True, four_w2_first_play=True,
    )
    try:
        return {
            "started_at": rt._fax_review_heads[0][0],
            "head": rt.head_id,
            "root": rt.head_root,
            "setup_revisions": 9,
            "steps": rt.header["sequence"] - 9,
            "anchor": "not-used",
        }
    finally:
        rt.close()


def audit_fax_four_w2_completion(store, run_id, branch_id, *, expected_head):
    """Independently replay exact four-Edition W2 through WT003 confirmation."""
    rt = _open_verified_fax_w1_pilot(
        store, run_id, branch_id, expected_head, four=True,
        four_completion=True, four_publication=True, four_w2_first_play=True,
        four_w2_completion=True,
    )
    try:
        return {
            "started_at": rt._fax_review_heads[0][0],
            "head": rt.head_id,
            "root": rt.head_root,
            "setup_revisions": 9,
            "steps": rt.header["sequence"] - 9,
            "anchor": "not-used",
        }
    finally:
        rt.close()


def audit_fax_four_w3_publication(store, run_id, branch_id, *, expected_head):
    """Independently replay exact four-Edition W2 and its stock W3 publication."""
    rt = _open_verified_fax_w1_pilot(
        store, run_id, branch_id, expected_head, four=True,
        four_completion=True, four_publication=True, four_w2_first_play=True,
        four_w2_completion=True, four_w3_publication=True,
    )
    try:
        return {
            "started_at": rt._fax_review_heads[0][0],
            "head": rt.head_id,
            "root": rt.head_root,
            "setup_revisions": 9,
            "steps": rt.header["sequence"] - 9,
            "anchor": "not-used",
        }
    finally:
        rt.close()


def audit_fax_four_w3_completion(store, run_id, branch_id, *, expected_head):
    """Independently replay exact four-Edition FAX through the WT004 result."""
    rt = _open_verified_fax_w1_pilot(
        store, run_id, branch_id, expected_head, four=True,
        four_completion=True, four_publication=True, four_w2_first_play=True,
        four_w2_completion=True, four_w3_publication=True, four_w3_completion=True,
    )
    try:
        restored = getattr(rt, "_w3_restore_sequence", None)
        proof = {
            "started_at": rt._fax_review_heads[0][0],
            "head": rt.head_id,
            "root": rt.head_root,
            "setup_revisions": 9,
            "steps": rt.header["sequence"] - 9 - int(restored is not None),
            "anchor": "not-used",
        }
        if restored is not None:
            proof["restore_revisions"] = 1
        return proof
    finally:
        rt.close()


def audit_fax_w1_completion(store, run_id, branch_id, *, expected_head):
    """Independently replay the original pilot and all explicitly saved W1 completion steps."""
    return _audit_fax_w1(store, run_id, branch_id, expected_head, completion=True)


def audit_fax_w2_publication(store, run_id, branch_id, *, expected_head):
    """Complete dedicated replay including the optional single terminal W2 Save."""
    return _audit_fax_w1(store, run_id, branch_id, expected_head, completion=True, publication=True)


def _audit_fax_w1(store, run_id, branch_id, expected_head, *, completion, publication=False):
    rt = _open_verified_fax_w1_pilot(
        store, run_id, branch_id, expected_head, completion=completion, publication=publication,
    )
    try:
        return {
            "started_at": rt._fax_review_heads[0][0],
            "head": rt.head_id,
            "root": rt.head_root,
            "setup_revisions": 9,
            "steps": rt.header["sequence"] - 9,
            "anchor": "not-used",
        }
    finally:
        rt.close()
