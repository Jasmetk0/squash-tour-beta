# Gen II managed Run: postpone an Edition

This is an experimental managed Tour workflow. The Run must already exist.
The pre-creation calendar form can remember a plan in its browser tab only; it
has no Run or Branch on which to sign a Save.

1. Open a managed Tour Run and choose **Set up an Edition later**.
2. Enter a new synthetic identifier and a name; timing, geometry, seed,
   ranking points, slots and prize money can remain incomplete.
3. Review, confirm and then Save through the normal Working Draft workflow.
   Preview and opening the form do not create a Draft or publish an Edition.
4. After restarting, open **Internal Edition Drafts**. Attention distinguishes
   invalid data, missing required data, unresolved dependencies and optional
   unknowns; choose an operation to narrow the list. A repair opens the exact
   affected field on the corresponding Draft and still requires a new review.
5. The private Draft itself cannot be announced, draw or be simulated; it does
   not stop a different reviewed Edition from running. There is no new Draft
   store, unsigned sidecar, schedule authority, data migration, or relaxation
   of binding to an admitted source.

The actual browser smoke uses the already reviewed, single automatic Entry
Edition. It saves an unrelated incomplete Draft, shuts down the Managed Admin
process, opens the same SQLite database in a new process and saves a targeted
repair. The approved Edition then goes through W2 announcement, W4 Main Entry,
W5 Qualification Entry, W6 draw, six W7 matches and W8 ranking. A second cold
reopen performs no writes; the revised Draft is still private and unrelated to
the six verified matches. The final Saved revision is checked by anchor-free
independent replay. This does not grant authoring arbitrary sport rules,
historical packages, or Entry windows that the current Draft model cannot
express.
