# Synthetic ATP template proposals with verifiable files

The reference planner on
[`178ea2b41`](https://github.com/Jasmetk0/squash-tour-beta/blob/178ea2b410c5fdf4beeca47bdd0f081ba36c1035/docs/coordination/packages/sport_template_review.mjs)
can audit bytes independently of a proposal. Metadata by itself could
name a component with no file to inspect. The native review functions now
share an optional in-memory collector. It preserves their existing public
metadata contract.

## What to verify

1. Supply the original package, the request, an **independent** roster,
   a review per edition, the compiler bytes and any exceptions.
   `native_template_review_bundle` verifies the compiled selection. A
   schedule with Finals requires all its ordinary editions as well.
2. Collect canonical JSON for template definitions, format, award, entry,
   calendar, ranking, seeding and resolved edition bindings. Keep the
   original compiler, evidence and exception files as bytes, including
   binary data and line endings. Shared references point to one object.
3. Check every object against its name and require the exact set of
   referenced objects. The synthetic CLI uses an exclusive new directory
   outside the checkout and writes `reference.json` last. On POSIX the
   directories have mode 0700 and the files 0600. The output may include
   complete synthetic selections, generated player IDs and source code.
   Keep the directory private.
4. Use the independent tool to build the plan and audit the files. The
   count of referenced objects includes only the planner's direct inputs.
   A component with a nested reference retains that reference. A byte
   check confers no meaning or authority on it.

## Reproduce

Use the repository Python 3.12 environment, Node and the referenced
Git object. The three invocations use synthetic inputs only.

```sh
set -eu
private=$(mktemp -d)
proof=178ea2b410c5fdf4beeca47bdd0f081ba36c1035
git archive "$proof" docs/coordination/packages | tar -x -C "$private"
tool="$private/docs/coordination/packages/sport_template_review.mjs"
export PYTHONPATH=.:src
for example in mixed ordinary two-seasons
do
  folder="$private/$example"
  python -m tests.support.atp_template_review_artifacts "$example" --private-bundle "$folder"
  node "$tool" plan "$folder/reference.json" >"$private/$example-plan.json"
  node "$tool" verify-artifacts "$folder/reference.json" "$folder/artifacts"
done
python -m pytest -q tests/api/test_gen2_atp_review_artifacts.py \
  tests/api/test_gen2_ordinary_template_{review,finals_review,policy_review,periods}.py \
  tests/api/test_gen2_template_finals_policy.py
```

## Local results

| Fixture | Editions | Templates | Exceptions | References | Files |
|---|---:|---:|---:|---:|---:|
| Two ordinary and two Finals | 4 | 2 | 1 | 26 | 21 |
| Two per year for 27 fictional years | 54 | 1 | 1 | 118 | 64 |
| [Eight M128 and two Finals](ATP_EARTH_OPENINGS_FINALS_W52_20261229.md) | 10 | 5 | 0 | 60 | 44 |

The mixed and 27-year metadata also matched independent outputs of
`c89d1d514` from before the collector was added.
All three plans had zero unresolved rows. The independent audit returned
`ARTIFACT_BYTES_VERIFIED_ONLY` each time. The shared calendar in the
first example was omitted from one copy and changed by one byte in
another. Each independently failed with exit 2. A separate Python
selection passed 81 tests and included corrupt, missing and additional
files, invalid component sets, an incomplete independent roster and
binary source preservation.

The compiler artifact in these examples is the exact file
`ordinary_template_package.py`. Its digest identifies that file only.
It does not cover the whole dependency tree, the installation or runtime.
The three plans contribute zero historical credit. They supply no
approval, rights assessment, execution result or entry into a Run.
For the separate 2000–01 reference use the
[blocked roster and decision record](ATP_EARTH_W52_2000_2001.md).
