# R2 · Admission and offline evaluation

The pinned engine is `ecdf78ffa25f32352c27218dd91f1fd3f3369db0`. These modules
live entirely in the R lab. They own no worker, simulation state, settings,
database or production switch. The caller owns cleanup. The replay in this
document means a discrete-event **resource simulation**. Authoritative sporting
Replay always remains serial.

## Decision contract

`policy.decide(Inputs(...), Config(...), Costs(...))` is a pure function. The
default configuration is disabled. Call at a boundary under the existing step
and pool ownership rules. Inputs describe only today's queue and resources.
The scheduler cannot inspect a match, seed, score, rally, future slot or
future cancellation. The experimental adapter must still enforce all original
slot eligibility, frozen input identity, stream, verification, command and
history checks.

* `matches` counts available work. `live` includes children still starting.
  `ready` counts validated greetings. `cap` is a **total** ceiling, never an
  allowance to add that many children. Pass `None` if unknown.
* `engine_cap()` checks the pinned mode, unknown helpers and the original
  `match_workers._count()`. This retains slot-worker exclusion, the four-child
  limit, CPU and reader limits, 8,192 MiB tree, 1,536 MiB parent reserve and
  192 MiB per child. Already registered helpers remain charged by
  `inspection_budget.held_mib()`. Using the resulting new-pool limit as a
  total ceiling can release workers early. It never credits their memory back.
  An injected limit for experiments may only reduce the live ceiling. This
  admission estimate cannot certify physical memory usage on an 8 GiB PC.
* `can_spawn=False` permits reuse only. `busy=True` marks an Execute in
  progress. A speculative Preview alone is outside that interval. `failed`
  is a caller-owned latch for the current pool generation. Keep it set after
  startup or worker loss until an explicit reset such as a new store. Do not
  try again in a loop. `replay=True` suppresses match-worker use.
* `idle_ms` is the interval since last use, excluding time spent playing.
  `since_close_ms` starts at zero on nonempty-to-empty transition. Leave it
  unset if no pool has closed. Scheduler time is strictly local diagnostics.
* `Decision.keep` is the total target. Trim at safe boundaries, retaining
  ready children first. `use=False` routes new work to stock serial even if
  idle children are being kept. `queue` caps outstanding requests **per**
  helper, including work in progress. Never exceed stock depth two. One
  child alone cannot overlap the stock parent playing another match while
  its queue is busy. It could overlap independent Preview-to-Execute work,
  but stock forbids one-child startup and the adaptive policies preserve that.
* `reason="drain"` means no changes to an active turn. Preserve the running
  requests and their normal validation, then re-poll. Do not apply a new
  depth to existing requests. Unconsumed Preview replies still belong to
  their original turn. Closing speculative work cannot commit a result.

| Reason | Effect at a boundary |
|---|---|
| disabled, config, invalid, unfitted | No pool for disabled, incompatible or missing inputs |
| replay, budget, failure | Stop or stay serial |
| spawn_blocked, cooldown | No new children |
| small, startup, cost | Serial, retain idle capacity within grace |
| idle_expired | Release at an idle check |
| threshold_cold, threshold_warm | A admits |
| cost_cold, cost_warm | B admits and reports estimated match time in ms |

The version `r2.v1` defaults to 1,000 ms of idle grace and a 250 ms restart
cooldown. These are experimental settings. Grace expires when a boundary
check with insufficient work occurs, including an explicit zero-work poll.
The pure function schedules no background timer. Release on store close and
before competing readers continues to be the runtime's responsibility.
Never expand a live pool. A budget drop can shrink it, including down to
zero. A single surviving child at a boundary triggers serial fallback.

## Two policies on the same measurements

For each backend independently let `n` be the available matches, `k` a worker
count, `C` median serial compute per match, `I` median parent IPC service per
accepted match, `L` median synchronous launch per child and `S` median time
from the end of launch to observing a greeting. Both require positive compute,
positive IPC, known nonnegative startup and a positive total startup price.

**A** uses the largest permissible width, at most the work count when cold.
Cold admission requires at least 16 matches and `n*C >= 2*(S+k*L)`.
This intentionally simple hurdle reserves half the serial work for startup.
After two greetings the default threshold drops to two matches. It ignores
IPC magnitude, so high IPC can make it lose even when it admits.

**B** tests integer widths from two through the smaller of work and cap on
startup. For a live pool it evaluates just that pool, pricing only ready
width once at least two children are ready. For each width the estimate is
`ceil(n/k)*C + n*I`, plus `S+k*L` when cold. Ties favor fewer children.
Only a strict improvement over `n*C` admits. The estimate charges complete
IPC and cold startup without assuming free think time or useful parent work
during imports. A warming pool with fewer than two greetings also faces the
cold hurdle. Neither policy assumes a later slot to amortize startup.

## Trace and fit

Run from the checkout root with Python 3.11+ and the R1 measurements. The
following command illustrates the interface. Supply the actual backend and
training seeds in the results manifest.

```text
python -m experiments.phase2_r_adaptive_workers.simulator rows.jsonl --backend python --train-seeds 802 --output replay.json
python -m unittest discover -s experiments/phase2_r_adaptive_workers/tests -p test_policy.py
```

One JSONL row is one process. Use a single compatible engine, machine,
instrumentation and workload family per comparison. Use the harness'
signature checks independently before drawing conclusions. A mix of engine
or binary fingerprints, or inconsistent signatures for one case and seed,
is rejected. Use profiled PASS rows without verification overhead for the
selected backend. Use modes `serial`, `stock`, `cap2`,
`cap3`, `cap4`. Adaptive results never train their own model. Row keys for
pairing are `case`, `seed`, `block`, `profile` and the slot sizes. `order`
remains in the record. `spawned` counts children launched during that process.
The L5 trace reads numeric prefixes in `commands` to capture pre-draw work
and zero-match startup. Other traces use `slots` directly.

| Slot field | Interpretation |
|---|---|
| size, accepted | Available matches and actual child results used |
| wall_ms | Serial operation including Preview, excluding gap and external setup |
| compute_ms | Parent play total, required for every played serial slot |
| ipc_ms | Parent request and reply service total, excluding wait |
| launch_ms | Synchronous launch during this slot, counted once |
| start_ms | Time from launch start to observed first greeting, zero if unobserved |
| gap_ms, preview_ms | Optional inter-operation gap and independent Preview-to-Execute time, default zero |
| cap | Optional counterfactual ceiling, default four for the simulation, explicit null forces serial |
| cancelled, replay | Optional flags for abandoned Preview and sporting Replay |

`fit(rows)` accepts one backend. The fit uses medians of nonempty serial-slot
compute divided by size and of worker-slot IPC divided by accepted count.
Worker processes contribute one launch sample each after summing launch
time and dividing by children started. A process with a greeting contributes
the earliest observed startup less total launch, floored at zero. Use a
single startup generation per calibration process. Sparse modes, missing
greetings and zero-acceptance slots cannot supply all prices. No complete
fit means no B recommendation. First greeting observed by a polling parent
can overstate child readiness latency. IPC may also include wasted requests.

`compare(rows, train_seeds=..., backend=...)` reserves every other seed for
evaluation. Both partitions require usable observations for all costs.
The JSON report records sample counts, train and held-out seeds, coefficients,
configurations, timelines and one-at-a-time sensitivity checks for queue depth
one, immediate release at idle checks and zero cooldown. Each held-out serial
row starts a new cold clock. The policy sees only training coefficients and
the state observable at the decision boundary. Observed held-out compute and
held-out environment prices drive the event clock, hidden from the policy.
Two separate errors use median paired stock wall time.

* `trained_stock_median_absolute_error_ms` prices startup, IPC and match work
  from training data only, holding the observed serial non-match work fixed.
* `stock_median_absolute_error_ms` measures residual simulator error when
  supplied with held-out prices. A large value weakens any inference from
  simulated differences. Without paired stock evidence the errors are null.

## Clock and limitations

Stock prepares at the first non-Replay operation, including a singleton or
zero-match command. Adaptive policies wait for eligible work. The model
advances the parent during startup one match at a time until a queue is
busy. Each worker accepts a bounded FIFO. The parent charges half the IPC
cost to submitting and half to collecting. It wakes at the next greeting
or reply and refills work. A ready Preview can overlap independent work.
Abandoned tasks consume capacity and late replies never count as accepted.
Gap time advances age and cooldown but is excluded from reported operation
wall time. `elapsed_ms` includes gaps.

This model spreads a slot's serial play time evenly across its matches,
assumes simultaneous greetings after launch, and holds all other serial work
constant at the end of each slot. It does not estimate OS contention, child
pack time separately, process teardown, store switching, working sets,
per-match stragglers, crash recovery or the production verification overhead.
A missing gap or absent Preview overlap is modeled as zero. Use measured
end-to-end experiments for any recommendation. The generated test traces
are mechanism checks only.

## Measured R2 split

From the repository root, with the PowerShell variables in README and the lab directory in $d.

```powershell
python -B -m "$lab.simulator" $d/evidence/train-python.jsonl --backend python --train-seeds 802 --output "$p/python-fit.json"
python -B -m "$lab.simulator" $d/evidence/train-zig.jsonl --backend zig --train-seeds 802 --fit-only --output "$p/zig-fit.json"
```

Python bank 802 estimated launch 12.06 ms per helper, residual startup 2111.18 ms, parent compute 187.75 ms and IPC 45.55 ms per accepted reply. These are local noisy estimates. The fit uses the first child-observed greeting when recorded, falling back to parent observation on earlier traces. Subtracting all launch time assumes a simultaneous start, so this is an approximation. The held-out 803 workload took 12533 ms serial and 7803 ms stock in the actual operation. Training-only stock forecast absolute error was 1928 ms. The discrete-event simulation priced using held-out component costs gave 6204 ms stock and 9530 ms for each adaptive policy. Neither wins this case against the early stock launch. The identical A/B estimate gives no reason to adopt a more complex policy.

Zig bank 802 estimated 14.21 ms launch, 3072.04 ms startup, 170.31 ms compute and 12.84 ms IPC. Bank 803 had no worker admission at all. The ordinary comparison refuses this incomplete validation set. Its distinct fit-only artifact has no held-out simulation claim. The actual engine experiments use the estimates as experimental parameters only. Full costs and sensitivity results are retained in the JSON artifacts. These results do not set production thresholds.
