# Offline Fast CI Final regression: completeness is not classification

Candidate only, no owner refs or hosted execution. The change is based on
the already independently published local Fast CI partition proof
(152287ef0cd6e3d03facbd65099ae4bc1d4a3122). It does not change the
classification rules, standard focused frontend selector, or scheduling of
conservative diagnostic jobs. It keeps the distinction that a complete diff
can contain an unclassified path, and the Final gate cannot certify that
case. In particular a stable-only frontend result is not the full frontend
suite just because an unknown path triggered the frontend job.

The exact regression from the earlier proof branch used the non-Markdown
diagnostic evidence JSON. It yielded a *complete* changed-file list with
one unclassified file; all conservative jobs got triggered while changed
frontend selection still chose stable-only. A test-only leaf
43e3793b45956f17bf57f49c518e96f74f3e80fe reproduced the erroneously green
Final locally (7 passing and 1 intentional red). On the new exact source
f9863809af795c2583ec0907fb28dacd74d37e57 (tree
6777451b13e22c9c2f3bd267856ae47ed9d19fe5) all **280 local scope,
selector, receipt and gate tests passed in 33.18 s**. Provider-dependent
metadata remains mocked. No hosted check, protection or merge approval
result follows.

Exact path controls: documentation-only index remains the docs check,
core Q/Main fixture/restart files choose the four backend jobs, pilot web
files choose frontend, and its combined Python/browser/UI inputs choose
both. The current frontend selector chooses the two actual pilot test
files and the full frontend suite for that real web diff. Real Playwright
and Q/Main recovery are independent opt-in/local smoke evidence; passing
a PR gate cannot be represented as having executed them.
