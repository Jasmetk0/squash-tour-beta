"""Insert diagnostic phase marks into a DISPOSABLE engine checkout.

Every anchor must identify exactly one statement in the named function; any
drift aborts. The marks only call save_phase_probe.mark (no application object
is passed or retained). Usage: patch_save_phases.py ENGINE_ROOT
"""
import ast
import sys
from pathlib import Path

REPO = "src/beta_engine/infrastructure/db/repositories.py"
ROUTER = "src/beta_engine/api/routers/admin_calendar_tour.py"

# (label, unique substring of the statement's first line, before|after)
REPOSITORY_MARKS = [
    ("repo.enter", "from beta_engine.application.native_fork_runtime_service import is_native_fork", "before"),
    ("tx.begin_immediate", 'session.execute(text("BEGIN IMMEDIATE"))', "after"),
    ("read.draft_and_saved_head", "draft, state = self._viewer_branch_working_draft_in_session(", "after"),
    ("read.old_actual_signature", "actual = actual_dependency_signature(session,", "after"),
    ("read.old_ancestry", "global_append_ancestors = tuple(own)", "after"),
    ("read.scope_exit", "run = session.get(RunContainerModel, run_id)", "before"),
    ("payload.copy_base", "payload = viewer_branch_saved_revision_payload(", "after"),
    ("capture.components", "capture_saved_simulation_slots(", "after"),
    ("capture.read_checkpoint", "checkpoint_read = read_checkpoint_for_save(", "after"),
    ("capture.decode_authenticated_tour", "authenticated_tour = decode_authenticated_tour(", "after"),
    ("capture.calendar_match", "captured_sources = capture_saved_calendar_match(", "after"),
    ("verify.proof_key_hash", "proof_key = (state.saved_head_revision_id, canonical_hash(payload))", "after"),
    ("verify.replay_done", "summary = viewer_branch_saved_revision_change_summary(", "before"),
    ("write.canonical_json", "canonical_payload_json = _to_json(payload)", "after"),
    ("write.content_hash", "content_hash = _saved_revision_content_hash_from_new_canonical_parts(", "after"),
    ("write.flush", "session.flush()", "after"),
    ("receipt.reload_row", "new_row = session.get(", "after"),
    ("receipt.decode", "verified_native_save_receipt = self._to_branch_saved_revision(", "after"),
    ("receipt.equal", "load_saved_ranking_component(", "before"),
    ("receipt.components", "load_saved_run_package_state(", "after"),
    ("staged.actual_dependency_signature", "staged = actual_dependency_signature(session, new_row, repository=self)", "after"),
    ("staged.snapshot_proofs", "staged_proofs = snapshot_proofs(session)", "after"),
    ("staged.assert_append", "assert_global_save_append(global_append_before, staged,", "after"),
    ("staged.verify_origins", "verify_saved_global_origins(self, session, verified_native_save_receipt,", "after"),
    ("staged.verify_terminal", "verify_saved_terminal_results(self, session, verified_native_save_receipt)", "after"),
    ("staged.verify_closure", "verify_saved_native_closure(self, session, verified_native_save_receipt)", "after"),
    ("install.head", "installed = install_verified_global_save_head(", "after"),
    ("install.assert_installed", "eligible = assert_global_save_append(global_append_before, installed,", "after"),
    ("install.scope_exit", "verified_native_save_signature = _saved_revision_validation_signature(new_row)", "before"),
    ("draft_receipt.expire_all", "session.expire_all()", "after"),
    ("draft_receipt.read", "verified_native_save_draft = self._viewer_branch_working_draft_in_session(", "after"),
    ("tx.commit_close", "with self._session_factory.begin() as session:", "after"),
    ("post.remember_validated", "self._remember_validated_revision(", "after"),
    ("post.remember_append", "remember_committed_global_append(self, *committed_global_append,", "after"),
    ("post.remember_sources", "remember_committed_global_sources(", "after"),
    ("post.retain_origin", "retain_origin_projection_values(self, origin_value_projections)", "after"),
    ("post.audit_read", "audit = self.get_branch_revision_audit_event(audit_event_id=audit_event_id)", "after"),
]
ORIGINS = "src/beta_engine/infrastructure/db/calendar_global_slot_origins.py"
ORIGIN_MARKS = [
    ("origins.enter", "physical = session.get(BranchSavedRevisionModel, revision.revision_id)", "before"),
    ("origins.actual_dependency_signature", "actual_dependency_signature(session, physical, repository=repository)", "after"),
    ("origins.signature_and_text_sha", "value_key = (physical.run_id", "after"),
    ("origins.replayed_global_tour_value", "state = replayed_global_tour_value(", "after"),
    ("origins.seed.canonical_json", "same_value = canonical_json(revision.payload) == physical.payload_json", "after"),
    ("origins.seed.remember", "if same_value:", "after"),
    ("origins.state_ready", "reachable = set()", "before"),
    ("origins.reachable_and_parent_kind", "sources_to_verify = (", "after"),
    ("origins.validate_parent", "for source_id in sources_to_verify:", "after"),
    ("origins.prefix_ready", "verify_tour_origins(session, state, _reachable_revision_ids=reachable,", "before"),
    ("origins.verify_tour_origins", "verify_tour_origins(session, state, _reachable_revision_ids=reachable,", "after"),
    ("origins.retain_value", "values[signature] = (state.fingerprint, state)", "after"),
    ("origins.final_seed", "if _reuse_actual_payload:", "after"),
]
TOUR = "src/beta_engine/infrastructure/db/calendar_tour.py"
VTO_MARKS = [
    ("vto.enter", "if state is None:", "before"),
    ("vto.reachable", "from beta_engine.infrastructure.db.native_canonical_draw_origin import verify_canonical_draw_origins", "before"),
    ("vto.canonical_draw", "verify_canonical_draw_origins(session, state, reachable)", "after"),
    ("vto.expected_receipts", "expected_receipts = [receipt.model_dump(mode='json') for receipt in state.receipts]", "after"),
    ("vto.previous_payload", "previous_payload, _ = _origin_inputs(previous_row, _origin_cache, _decode_tour=False)", "after"),
    ("vto.receipt_origin_inputs", "payload, origin = _origin_inputs(row, _origin_cache, _decode_tour=index == 0)", "after"),
    ("vto.receipts_done", "for index, receipt in enumerate(state.receipts[start:], start=start - root_count):", "after"),
    ("vto.played_origin", "run_calendar, frozen = _played_origin_authority(row, _origin_cache, authority.edition.edition_id)", "after"),
]
PLAYED_MARKS = [
    ("played.memo_key", "compact_key = (_COMPACT_PLAYED_ORIGIN_TAG, *key)", "after"),
    ("played.origin_inputs", "origin_payload, _ = _origin_inputs(row, cache, _decode_tour=False)", "after"),
    ("played.frozen", "frozen = CalendarEditionAuthority.model_validate_json(json.dumps(edition)) if edition else None", "after"),
]
DRAW = "src/beta_engine/infrastructure/db/native_canonical_draw_origin.py"
DRAW_MARKS = [
    ("draw.decode", "payload = json.loads(row.payload_json)", "after"),
    ("draw.content_hash", "decoded[row.revision_id] = payload", "after"),
    ("draw.plan_checked", "if plan != binding.plan(authority.draw):", "after"),
]
ROUTER_MARKS = [
    ("router.after_service", "result = service.save_calendar_tour(", "after"),
    ("router.continuity", "continuity = saved_inspection_value_fingerprint(", "after"),
    ("router.return", 'return {', "before"),
]


def insert(path, function_name, marks, *, begin=None):
    source = path.read_text(encoding="utf-8")
    lines = source.splitlines(keepends=True)
    tree = ast.parse(source)
    function, = [node for node in ast.walk(tree)
                 if isinstance(node, ast.FunctionDef) and node.name == function_name]
    statements = [node for node in ast.walk(function) if isinstance(node, ast.stmt) and node is not function]
    inserts = []
    for label, needle, where in marks:
        found = [node for node in statements if needle in lines[node.lineno - 1]]
        if len(found) != 1:
            raise SystemExit(f"anchor {label!r} matched {len(found)} statements")
        node, = found
        indent = " " * node.col_offset
        text = f"{indent}__import__('save_phase_probe').mark({label!r})\n"
        position = node.lineno - 1 if where == "before" else node.end_lineno
        # At one position, the end of an inner block precedes the next outer statement.
        inserts.append((position, 0 if where == "after" else 1, text))
    if begin is not None:
        first = function.body[0]
        inserts.append((first.lineno - 1, 1, " " * first.col_offset + begin + "\n"))
    blocks = {}
    for position, order, text in sorted(inserts, key=lambda item: item[:2]):
        blocks.setdefault(position, []).append(text)
    for position in sorted(blocks, reverse=True):
        lines[position:position] = blocks[position]
    changed = "".join(lines)
    compile(changed, str(path), "exec")
    path.write_text(changed, encoding="utf-8")
    return len(inserts)


def main(root):
    root = Path(root)
    count = insert(root / REPO, "save_viewer_branch_selection_atomically", REPOSITORY_MARKS)
    count += insert(root / ORIGINS, "verify_saved_global_origins", ORIGIN_MARKS)
    count += insert(root / TOUR, "verify_tour_origins", VTO_MARKS)
    count += insert(root / TOUR, "_played_origin_authority", PLAYED_MARKS)
    count += insert(root / DRAW, "verify_canonical_draw_origins", DRAW_MARKS)
    count += insert(root / ROUTER, "save", ROUTER_MARKS,
                    begin="__import__('save_phase_probe').begin('tour-save')")
    print(f"inserted {count} diagnostic marks")


if __name__ == "__main__":
    main(sys.argv[1])
