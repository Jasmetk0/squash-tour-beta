# Internal Gen II and the saved FAX opening

This candidate joins the native Entry stack through #2124 and the later #2109 diagnostics on the integrated L5/K-27 storage engine. The reviewed resolution from 4d79eeb preserves the two workflow paths and documentation. Both native parent histories remain available. The Saved Draw adapter is ported from the W7 experiment at 686e457. The process still runs the integrated L5, without experimental workers or a season archive.

## Replay the retained W7

The [checkpoint workflow](../.github/workflows/gen2-fax-w7.yml) checks the original artifact hashes and uses disposable copies. The W7 input is the internal fixture from run 49094498281, artifact 16667838283. Only JSON reports are published. Retain the original internally if a repeat after artifact expiry is needed. To repeat locally, create a private empty directory named `fax-verification` at the repository root and place a copy of that exact SQLite file there as `seed.db`. The scripts use only fixed filenames and refuse to replace previous reports.

```bash
PYTHONPATH=src:. PYTHONHASHSEED=0 BETA_ENGINE_MATCH_WORKERS=0 G2_L5=1 G2_SHARE=1 G2_INCR=1 G2_K27=1 \
  python tools/gen2_fax_w7.py
```

The check requires the recorded source SHA-256, native Run and Branch, W2 migration parent, sporting root, Tour, checkpoint, all player states, exact last ranking, 80 planned editions, confirmation through 008 and no Working Draft. It verifies all 54 committed commands across 21 revisions without an anchor, opens the same file in a new interpreter and checks the final bytes. This v4 history stops at 009 and 010. Their YW36 Main history belongs to v5. It must never be invented on an old W7.

## Compare the two native W2 histories

The workflow exercises migration, real HTTP Admin calls, restart and replay separately for two different native files. The [v4 fixture](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48997590471) owns a live W1 Qualification for 008. Pass `--saved-draw 2000/2001 FAX-ACCEPT-WT-004` to the [internal migration](GEN2_INTERNAL.md) for its reviewed W2 Draw. After a successful migration, query `GET /admin/runs/{run}/branches/{branch}/packages/fax-opening/adoptions?expected_revision_id={head}`. Use one returned plan as the data of an `adopt-saved-draw` command, then Preview, explicit confirmation, Execute and a separate Save. A missing, foreign, altered or stale source cannot grant approval.

The [v5 fixture](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48999672174) already records the simultaneous W1 action. Its W2 Admin inspection must recover the original receipt even when L5 has closed it. It must use the exact W1 publication for 009/010, the W2 publication for 011 and the announced Main opening for 012. Keep `opening_entry_required:W2` active until the simultaneous decisions are implemented and saved. Reading the pending operations grants no execution authority. No past notices, decisions or results are added to either input.

```bash
PYTHONPATH=src:. PYTHONHASHSEED=0 BETA_ENGINE_MATCH_WORKERS=0 \
  python tools/gen2_fax_w2.py v5
```

Use a fresh `fax-verification` directory for each run, with its native `seed.db` as the only input. Migration refuses an existing target. For rollback use the unmodified native SQLite or a compatible earlier Saved copy. The L5 file is independent of its input. Earlier readers may reject the FAX sporting root or the historical announcement clock. The restrictions from #2134 remain in force. No additional archive is generated during migration. The tests use internal fictional fixtures and existing locked dependencies. Public release and full-season acceptance remain separate.
