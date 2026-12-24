# Shared Gen II calendar Entry slot (source-neutral)

Stacked on the FAX W58 candidate #2284, but deliberately not another
FAX-specific lifecycle milestone or Package version. The FAX v0.3 Calendar
Package defines dates, categories and reviewed sport structures; the common
engine owns eligibility, simultaneous decisions, validation, application
identity and provenance. The W57/W58 FAX adapters are still bounded native
acceptance lanes; they are not a claim that arbitrary Package imports can
already play full seasons.

The new application module `native_entry_portfolio_slot.py` has no FAX
identifier, host or hard-coded week. It derives Main vs Qualification from
EditionEntryTiming on the actual Run clock, supports variable decision slot
counts, applies the existing common portfolio and native v87 validator,
retains original Main submission evidence when entering the Qualification
window, and resolves a new application only when it has a new origin. Loss of
eligibility in open unallocated fields uses an explicit opt-in rather than
overriding existing locks/confirmed fields. Source adapters continue to own
actual signed announcements and AI policies. Ranking/field, WC and Draw
remain separate sporting authorities.

Three paths now use these shared mechanisms: the existing located native
Entry Portfolio on its independently configured W52 Editions, the FAX
manual/automatic first slot, and FAX W58. Existing source and receipt
versions are unchanged; no Package data or decision calibration modified.
The generic W52 integration exercises simultaneous Main/Qualification and
then actual field and played matches. Pure timing coverage also exercises
both native calendars across a season boundary, arbitrary Edition IDs,
different slot counts, unpublished/future schedules, and distinct eligibility
states. Next adapt FAX W59 using the shared schedule/slot/origin APIs, not a
second copy of the sport mechanics. The newly factored engine is not an
assertion of full ATP/PSA playability or an arbitrary-installation gate.
