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
