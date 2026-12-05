"""Decode the unchanged Saved HEAD once per native Tour Execute transaction.

``CalendarTourService.execute`` authenticates the complete context twice inside
ONE ``BEGIN IMMEDIATE`` transaction: before the write (to prepare the command)
and after it (``_verify_installed``, which independently re-reads the coupled
live rows just written). Both contexts strictly decoded the same Saved HEAD
sources: the original match evidence, the v13 population checkpoint and the
v5 Tour. A command never writes a Saved Revision, so at the 1,000-player late
season scale this was the same ~200 MB checkpoint, the same canonical bytes and
the same fingerprint decoded twice per Execute (about 17-20 s each).

Trust boundary
--------------
Trusted: the private frozen strict models that the pre-write context of this
SAME transaction decoded from the Saved HEAD it had just physically
authenticated. ``calendar_tour_appended_slot_verification`` already relies on
exactly these values for a proven ``next-slot`` increment. Nothing comes from
another request, a repository cache, a retained proof or the writer.

Still run on every post-write context, unchanged:

* the production lineage gate (``CalendarStandaloneMatchService._context``)
  re-reads Run, Branch, Saved HEAD and Working Draft, re-hashes the actual
  Saved rows and returns its authenticated state;
* the fresh strict read of every live row (checkpoint, Tour, match evidence,
  lifecycle, Health, Entry), the complete native live replay against the
  Saved prefix, Tour origin verification and lifecycle/Entry coupling.

A reuse requires that this post-write lineage gate returned the identical
Saved HEAD and clean Working Draft in the identical SQLAlchemy transaction:
the same Run/Branch, HEAD id, revision sequence and parent, content hash and
algorithm, the declared checkpoint and Tour fingerprints, and the same draft
id/version/base/status. Anything else (another transaction, a moved or
rewritten HEAD, a changed draft, a legacy schema, a fork, Full Simulation's
own ``_verify_installed`` calls without a carrier) decodes exactly as before.
The carrier is a plain dict owned by one ``execute`` call; it is never stored
on the repository and disappears with the request, so a rollback, a retry
after a lost response or a restart always starts with a fresh decode.
"""

from beta_engine.domain.tournaments.calendar_global_slots import _prime_private_fingerprint

_CHECKPOINT_SCHEMA = "calendar_sporting_checkpoint.v13"
_TOUR_SCHEMA = "calendar_tour_authority.v5"
_KEYS = (
    ("calendar_player_sporting_checkpoint", _CHECKPOINT_SCHEMA),
    ("calendar_tour_authority", _TOUR_SCHEMA),
)


def _declared_fingerprints(payload):
    content = payload.get("content")
    if not isinstance(content, dict):
        return None
    out = []
    for key, schema in _KEYS:
        component = content.get(key)
        if (not isinstance(component, dict) or not isinstance(component.get("state"), dict)
                or component["state"].get("schema_version") != schema
                or type(component.get("fingerprint")) is not str):
            return None
        out.append(component["fingerprint"])
    return tuple(out)


def _binding(session, revision):
    """The authenticated Saved HEAD/draft identity, or None if not reusable."""
    saved = revision.saved_revision
    draft = revision.working_draft
    declared = _declared_fingerprints(saved.payload)
    if declared is None or draft.status != "clean" or draft.change_count:
        return None
    if (revision.saved_head_revision_id != saved.revision_id
            or (saved.run_id, saved.branch_id) != (revision.run_id, revision.branch_id)
            or (draft.run_id, draft.branch_id) != (revision.run_id, revision.branch_id)
            or draft.base_revision_id != saved.revision_id):
        return None
    return (
        revision.run_id, revision.branch_id, saved.revision_id, saved.sequence,
        saved.parent_revision_id, saved.content_hash_algorithm, saved.content_hash,
        declared, draft.draft_id, draft.draft_version, draft.base_revision_id,
    )


def _valid_value(value, run_id, branch_id, declared):
    if not isinstance(value, tuple) or len(value) != 3:
        return False
    _, checkpoint, tour = value
    return (getattr(checkpoint, "schema_version", None) == _CHECKPOINT_SCHEMA
            and getattr(tour, "schema_version", None) == _TOUR_SCHEMA
            and (checkpoint.run_id, checkpoint.branch_id) == (run_id, branch_id)
            and (tour.run_id, tour.branch_id) == (run_id, branch_id)
            and tour.checkpoint_fingerprint == declared[0])


def remember_saved_sources(carrier, session, revision, value):
    """Record the pre-write decode of THIS transaction's authenticated Saved HEAD."""
    if carrier is None or carrier:
        # Only the first (pre-write) context of an Execute records a value.
        return
    binding = _binding(session, revision)
    if binding is None or not _valid_value(value, revision.run_id, revision.branch_id, binding[7]):
        return
    carrier["transaction"] = session.get_transaction()
    carrier["binding"] = binding
    carrier["value"] = value


def rebind_saved_sources(carrier, session):
    """Move a confirmed Preview's carrier to the Execute transaction that took it.

    Only ``CalendarTourService.execute`` calls this, for a carrier it has just
    taken from ``preview_confirmation_reuse``: the commit proof established
    that this writer transaction sees exactly the committed database the
    Preview's pre-write context authenticated and decoded. That is the same
    guarantee "the same transaction" gave the pre-write decode. The post-write
    lineage gate still re-authenticates the HEAD and must return the identical
    binding before ``reusable_saved_sources`` hands the value out.
    """
    if carrier and "value" in carrier:
        carrier["transaction"] = session.get_transaction()


def reusable_saved_sources(carrier, session, revision):
    """The recorded decode for this identical re-authenticated HEAD, else None."""
    if not carrier or "value" not in carrier:
        return None
    transaction = session.get_transaction()
    if transaction is None or carrier["transaction"] is not transaction:
        return None
    binding = _binding(session, revision)
    if binding is None or binding != carrier["binding"]:
        return None
    value = carrier["value"]
    # Bind the declared fingerprints of THIS authenticated payload into the
    # current private projection scope, exactly as decoded_global_tour_source
    # does after its own strict decode checked them against these values.
    for item, (key, schema) in zip(value[1:], _KEYS):
        if getattr(item, "schema_version", None) == schema:
            _prime_private_fingerprint(item, revision.saved_revision.payload["content"][key]["fingerprint"])
    return value
