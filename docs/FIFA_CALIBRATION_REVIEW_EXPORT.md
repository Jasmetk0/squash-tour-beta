# FIFA calibration review export

The export is an internal research and CI operation. It does not update ratings,
authoritative world packages or the provenance checks. Existing FIFA clearance
and [release gates](PRODUCT_RELEASE_COMPLIANCE_GATE.md) remain open.

## Produce a review

Use a dedicated local output directory outside the input tree. Run from the
repository root with the locked CI dependencies.

~~~sh
PYTHONPATH=src:. python scripts/export_fifa_calibration_review.py /tmp/fifa-review
~~~

Each successful invocation publishes eight reports and `summary.json` with
the existing filenames and schema. Read the directory after successful exit.
Use a fresh destination per invocation if a consumer has to keep reading an
earlier publication while another job runs.

## Input and output boundaries

- A full canonical index build validates the datasets and both resolution sets.
  Each consumer receives a separate deep copy. A second independent canonical
  build must match the first, including its dataset and resolution digests.
- Both passes over all eight reports must produce identical bytes. Model v1,
  model v2, the review policy, real populations and the prototype retain their
  own loaders. Input fingerprints also include the FIFA research shards, source
  mappings, normalized FIFA observations and country inputs. Add any new source
  path to `scripts/fifa_review_inputs.py` when extending the pipeline.
- The exporter compares file identities, timestamps and SHA-256 digests before
  and after preparation. These are consistency checks on local files. They do
  not freeze external authoring processes. An edit after final validation or
  an undetectable change restored between reads can escape those checks.
- A sibling directory named `.<output-name>.fifa-export` reserves a single
  writer across processes. Different destinations remain independent. Existing
  reports must occupy a dedicated directory containing only recognized regular
  files. Links, unrelated entries, competing writers, changed output bytes and
  incomplete staging are rejected.
- The exporter checks the whole staged set before renaming directories.
  Replacing an existing destination takes two renames. Between them the path
  can be absent, and a reader spanning publication can see two generations.
  Readers requiring a stable view must use separate destinations or coordinate
  with the writer. This is a local filesystem protocol without power-loss
  durability guarantees.

## Interrupted publication

A regular install failure restores the previous directory. If restoration fails,
the reservation and the `previous` copy remain. After a hard interruption,
stop competing exporters and inspect the target, `previous` and `next` under
the sibling reservation before any retry. Preserve every surviving copy outside
the reservation. When the target is missing, restore the verified previous set
to the target. An abandoned `next` may be incomplete. Never use it as evidence
of success. Once recovery has been checked and no process owns the reservation,
move the reservation aside and export into a fresh directory.

## Concurrent local readers

Use `scripts.export_fifa_calibration_review.read_review(output_dir)` to return
all nine files as an independent byte snapshot. This short read takes the
same exclusive reservation as the writer. Retry a busy destination only
after the previous owner exits. A retained reservation after failure requires
inspection of the backup before any cleanup. Direct filesystem readers,
including external programs opening the files one at a time, need to be
stopped during publication because directory renames can expose a gap.
