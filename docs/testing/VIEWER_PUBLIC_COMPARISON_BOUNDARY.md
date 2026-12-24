# Viewer comparison: unresolved Public source contract

This is a product handoff, not a change to the Viewer or an exception to CI.
The pinned baseline is [the Test Suite 2.2 candidate](https://github.com/Jasmetk0/squash-tour-beta/commit/c2bd04aa3060d1448b42970ea63da565394fe70d).

Master §2.2 requires read-only behavior without invented data. §2.5 makes
hidden true OVR and detailed ability values unavailable in the default Viewer;
the precise reveal levels are open, not permission to display internal fields.
§7.2 restricts canonical Viewer history to the saved Viewer Branch.

* `ViewerMatchPredictorPage.tsx` uses legacy `listRunPlayers` and
  `getRunPlayerDetail` with the active SimulationRun. The discovery sample is
  not authoritative evidence that a selected ID exists. `ViewerPlayerComparePage.tsx`
  follows a related legacy path.
* `viewerComparisonRender.tsx` shows underlying `overall`, technique,
  movement, physical and mental values and their differences. Reading these
  as approved Public data would make the old App fixture green for the wrong
  reason. Do not equate any of these values with predicted odds.
* The canonical `getViewerPlayers(productRunId)` reader and
  `verifiedViewerPlayers` can verify Saved branch identity and exact public
  player identities. The current public serializer has no approved source for
  the raw detailed ability fields. The legacy `ViewerOtherCountriesDeferredPage`
  also needs its Saved source reviewed separately; its read-only/static guard
  is not proof of canonical history.

For a separate product change, keep exact player/branch ownership, clear old
results on identity changes, preserve missing/malformed/mismatched rejection,
render only allowed public fields, and retain read-only/no-odds behavior. Test
real navigation and separate public versus any future explicitly approved
revealed-mode numeric comparisons. Do not replace unavailable values with
guesses, tie this work to a change in engine PR #2261, or hide the red App cases
with an exclusion.

## Product candidate: scoped resolution

Match Predictor, Player Compare and the comparison alias at `/viewer/h2h`
now share the verified Saved Public comparison reader. They resolve Product
Run and Viewer Branch first, bind the required Saved revision on a distinct
GET endpoint, and validate actual Saved clock and response shape. A different
historical week does not cause a latest roster lookup; a deliberate “Use latest
Saved week” action only changes Viewer navigation. A missing, stale, malformed
or foreign response never produces a partial comparison. An older backend
without the dedicated endpoint leaves the feature unavailable.

The new endpoint redacts internal ratings before serializing. The interface
renders public name, identity, country, age and status, and compares public
age only. It does not derive odds, ability values or H2H records. It adds
neither a reveal mode nor access to another checkpoint. The existing public
directory endpoint and its other consumers are outside this focused change.

Related Country ranking/talent/records placeholders and the two deferred
global H2H leaderboards no longer request unrelated statistics merely to
populate an unavailable page. They offer canonical navigation for the verified
Saved context; selected published Rivalries remains its distinct route.
The search result landmark now differs from the topbar's navigation landmark.
These changes do not certify every Viewer feature or browser workflow. See
the actual integrated proof, not the historical red counts above, for this
product candidate.
