# Phase 10D: “Nastavit později” review boundary

This maps existing product decisions to an acceptance plan. It does not add a
generic object, change a workflow, or adopt policy not decided in the Master.

| Scope | Decided behavior | Review proof for a future implementation |
| --- | --- | --- |
| [§3.3: Run creation](../../SQUASH_ENGINE_MASTER_VISION.md#33-vytvo%C5%99en%C3%AD-a-zah%C3%A1jen%C3%AD-runu) | A Run can be empty, with a unique displayed name as the only mandatory manual input. It gets an atomic first Saved revision and clean Working Draft: no invented Packages, roster or calendar events. No global Setup/Start gate. | An empty Run remains usable. A valid manual match with two actual players remains available when unrelated tournament data is missing. |
| [§§13.8–13.9: Edition lifecycle and announcement](../../SQUASH_ENGINE_MASTER_VISION.md#138-lifecycle-tournament-edition) | An incomplete internal Edition Draft can be saved with explicit missing fields. Scheduling, entry, draw and simulation require the prerequisites for that operation. A Ranked Edition needs all relevant Q/Main points before announcement, public exposure, player entry decisions or simulation. No public or used Edition silently returns to Draft. | Persist and reopen an incomplete Draft; the named operations refuse and explain the missing fields; another valid operation still succeeds. The Draft does not appear in Viewer or player AI. A valid correction through the normal workflow clears the relevant block, not earlier audit records. |
| [§§4.8–4.9: Package composition](../../SQUASH_ENGINE_MASTER_VISION.md#48-m%C4%9Bkk%C3%A9-z%C3%A1vislosti-a-ne%C3%BApln%C3%A9-skladby) | Keep **Not included**, **Unresolved** and **Invalid** distinct. Preserve unresolved source Package/entity identities; only matching compatible identity may be proposed for automatic mapping. Preview shows the change. Never create placeholders for omitted components or overwrite unrelated content. | Missing dependency can remain orange in storage. Dependent operation is red with cause, impact and repair link; invalid logical Packages cannot be forced through the import. |
| [§25.4: Run validity](../../SQUASH_ENGINE_MASTER_VISION.md#254-automatick%C3%A1-validita-runu) and [§25.6: Notification Center](../../SQUASH_ENGINE_MASTER_VISION.md#256-world-event-log-a-notification-center) | Derive validity from current state, including after edit, import, restore and before operation. An optional missing prize-money field is Unknown, not zero or a sporting blocker. Admin attention items reference their source validation; acknowledgement must not resolve the actual problem or publish it to Viewer. | Notifications are merely a view of current findings; repeating warnings group without hiding separate critical items. Marking read leaves the same red refusal until data is corrected. |

The focused safe increment is an Admin-only saved Edition Draft with existing
validated state/lifecycle and operation-scoped prerequisite findings, not a
second history system or a Dot/calendar reminder. Exact cross-object field
classification and form/preview/Save UX (PAQ-010, PAQ-122), full dependency
matrix and notification taxonomy/retention are still open or deferred. Do not
allow a generic "later" value to bypass a published/locked state, substitute
for a mandatory sporting field, or get into deterministic replay as invented
values. The latest coordinator review uses this same boundary.

Today the stock
[`SeasonEventLifecycleService._status_for_event`](../../src/beta_engine/application/season_event_lifecycle_service.py)
already reports missing ranked point stages, and the stock
[`SeasonCalendarService.update_edition_ranking`](../../src/beta_engine/application/season_calendar_service.py)
has a pre-competition edit path. They do not prove the Gen II flow. The native
[`ConfiguredNativeQMainSpec`](../../src/beta_engine/experiment_gen2/native_qmain.py)
is an immutable complete sporting input bound to native Saved creation; its
validation must not be relaxed just to permit incomplete forms. A future draft
editor must use the existing lifecycle and persistence decisions, then
explicitly validate and promote its complete input before it becomes such an
execution binding.
