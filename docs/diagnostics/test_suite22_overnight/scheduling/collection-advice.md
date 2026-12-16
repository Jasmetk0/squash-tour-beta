# Fast CI collection and installation review

**Keep the current independent runs.** #2192, run 49381009552 attempt 1, checkout `46ae97fa42324e0ea22ebc911b11b4aa1397a0a9`. I matched 13 ZIP summaries to Actions jobs and cache records. All 13 reported the same primary pip cache hit and restore.

| Across 13 shards | Total seconds | Per-shard range |
| --- | ---: | ---: |
| pytest collection, inside 11,664.204 pytest seconds | 397.184 | 23.663–36.840 |
| Locked install including fresh venv and pip check | 139 | 9–12 |
| setup-python, recorded separately | 35 | 0–7 |

Even erasing both collection and installation would remove only **8.94 runner-minutes**, 4.47% of 12,000 shard job seconds. With identical starts and final overhead, elapsed time would fall from 25:13 to roughly 24:29. Shard 7 finished last after 213 seconds waiting and 1,046 running, including 33.274 collecting and 11 installing. Shard 11 ran longest at 1,095 seconds. These are counterfactual limits, with no measured or billed saving.

- **Explicit module lists** would bypass full discovery before `CriticalPartition.pytest_collection_finish`, changing import order, deselection hooks and fixture-aware placement. A local profile saw 810 modules for 573 selected. The unselected first API module `test_admin_branch_fork_api` imports `test_simulation_api`, which also supplies 20 critical modules. Its 8.50 CPU seconds include shared imports. Removing that collector cannot erase this initialization or prove equivalent state. The separate hosted unpartitioned audit spent 27.801 seconds collecting in 28.722 pytest seconds.
- **Restoring pyc or a venv** introduces executable state outside source and wheel verification. Bytecode invalidation and pytest assertion rewriting depend on source metadata, interpreter and import context. Keep cached downloads plus hash verification and isolated installation on each runner.
- **Overlapping preflight and shards** forfeits early failure protection. Both preflights already overlap. The focused migration step took 91 seconds, but its job finished 49 seconds before backend preflight. It also uses Python 3.11.16 and explicit worker settings versus shard Python 3.11.18.
- **Using twelve shards** removes one setup but changes grouping. The scheduling replay predicts a 42.51-second phase regression on #2195. Retain 13 pending a hosted comparison.
