# ATP research consolidation · executable offline review manifest · 17 December 2026

**HOLD for combined dataset publication.** This is an integration manifest of existing Git object IDs, CI state and proposed metadata reconciliation, not the combined source dataset. No production package, engine, shared source branch, CI workflow, external collection or Codex work changed; no new public research artifact produced. [Prior Phase 9 acceptance](PHASE9_GEN2_PACKAGE_ACCEPTANCE.md) · [Rule model](ATP_GEN2_RULE_MODEL_AND_INTEGRATION.md) · [Crosswalk](ATP_GEN2_RESEARCH_CROSSWALK.md).

## 1. Why the actual consolidation stays offline

Live GitHub repository metadata reports `private=false, visibility=public`. The current buuk [Tennis rights gate](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/docs/TENNIS_DATA_RIGHTS_RELEASE_GATE.md) forbids publishing/mirroring uncleared historical research and systematic collection without a reviewed permission basis. [IP-02 in #2256](https://github.com/Jasmetk0/squash-tour-beta/blob/d1d818c1651e91d6c3361d3aa2c7a363ab3529d3/docs/RELEASE_RISK_REGISTER.md) is BLOCKED and explicitly records existing public source and Actions exposure. These are repository policies, not a legal opinion. #1919's own [workflow](https://github.com/Jasmetk0/squash-tour-beta/blob/c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8/.github/workflows/real-tennis-research.yml) publishes combined Markdown views and state artifacts on data/** pushes and relevant PRs. Even a consolidation of already visible source branches creates a new combined payload and artifact. Do not write/advertise a new source tree or dispatch validation on public GitHub; do not make visibility changes or delete existing content. Owner/rights coordinator must determine a suitable authorized non-public local destination and permissible use before materializing the tree; no transfer to another repository inferred. Keep agreements/private evidence outside public Git.

The offline method below is an exact reproducible candidate on the **research** parent #1919 (not a runtime integration on buuk). It uses the already existing objects; all computed roots below are hypothetical hashes only, **not remote commits or created Git tree objects**. No branch or PR merging; no creation of authoritative sporting profiles.

## 2. Actual research completion — authoritative existing CI evidence

Read the existing successful `Real tennis research views` push run and its `validate` log for every one of the 23 open specialist PRs, and base #1919. All 24 jobs succeeded; each output has `Ran 7 tests` and a JSON `TENNIS_RESEARCH_STATE` with `source_commit` **equal to the exact source PR head**, not a merge SHA and not stale PR text. Each individual run validates that isolated source snapshot; no combined regression has been run. Extract the specialist year's state from its own log (do not sum overlapping global totals); 2023–26 from parent log [46644984643](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46644984643). Scope: 2000–26, GS and ATP men's singles, no extra circuits.

| Year | Source | HOTOVO nominal | ROZPRACOVÁNO | Not started in historical queue | Exact CI state |
|---|---|---:|---:|---:|---|
| 2000 | #1998 | 0 | 69 | 0 | [49019717945](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49019717945/job/150778164471) |
| 2001 | #1997 | 0 | 69 | 0 | [49020017528](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49020017528/job/150779153116) |
| 2002 | #2007 | 0 | 66 | 0 | [49018032378](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49018032378/job/150772718345) |
| 2003 | #1995 | 0 | 67 | 0 | [49018901840](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49018901840/job/150775530684) |
| 2004 | #1993 | 0 | 67 | 0 | [49018904954](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49018904954/job/150775541647) |
| 2005 | #1994 | 0 | 67 | 0 | [49018907615](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49018907615/job/150775550475) |
| 2006 | #1996 | 17 | 50 | 0 | [47408342317](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47408342317/job/145304817880) |
| 2007 | #1978 | 1 | 65 | 0 | [47350685562](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47350685562/job/145101991130) |
| 2008 | #1977 | 2 | 63 | 0 | [47350358917](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47350358917/job/145100843664) |
| 2009 | #1976 | 0 | 65 | 0 | [47349260889](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47349260889/job/145097080565) |
| 2010 | #1974 | 0 | 65 | 0 | [46928729630](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46928729630/job/143630950957) |
| 2011 | #1975 | 0 | 65 | 0 | [46931363957](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46931363957/job/143640605039) |
| 2012 | #1972 | 7 | 58 | 0 | [46931959931](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46931959931/job/143642767021) |
| 2013 | #1973 | 17 | 48 | 0 | [46929884356](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46929884356/job/143635209494) |
| 2014 | #1971 | 0 | 64 | 0 | [46927533342](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46927533342/job/143626472976) |
| 2015 | #1968 | 15 | 51 | 0 | [46932492909](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46932492909/job/143644878454) |
| 2016 | #1969 | 54 | 12 | 0 | [46936299339](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46936299339/job/143658771064) |
| 2017 | #1965 | 27 | 41 | 0 | [46713340429](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46713340429/job/142878563344) |
| 2018 | #1964 | 42 | 26 | 0 | [46711028521](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46711028521/job/142870219227) |
| 2019 | #1966 | 60 | 7 | 0 | [46711955872](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46711955872/job/142873558721) |
| 2020 | #1963 | 31 | 1 | 0 | [48959697158](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48959697158/job/150585797802) |
| 2021 | #1962 | 7 | 55 | 0 | [48959858378](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48959858378/job/150586308255) |
| 2022 | #1961 | 68 | 1 | 0 | [48959863143](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48959863143/job/150586322230) |
| 2023 | #1919 | 62 | 4 | 0 | [46644984643](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46644984643/job/142633735950) |
| 2024 | #1919 | 65 | 1 | 0 | [46644984643](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46644984643/job/142633735950) |
| 2025 | #1919 | 60 | 1 | 0 | [46644984643](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46644984643/job/142633735950) |
| 2026 | #1919 | 49 | 10 | 0 | [46644984643](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46644984643/job/142633735950) |
| **Total** | | **584** | **1158** | **0** | **1742 existing historical profiles** |

**33.52%** nominal complete (584/1742), **66.48%** open (1158/1742). This corrects the interpretation of the earlier 99.94% by existence: all 1742 historical queue keys have started files, but 1,158 still have at least one nominal evidence gate open. Plus 2026 Next Gen remains an older static future row; conditional 1743 candidates if held. Existing production 23 explicit ATP profiles and eight GS research-only are unchanged; no new approval, no native played-edition count or licence clearance. Past statuses remain as reported by the specialist authors; not an independent source correctness review.

Observations: 2000–2005 all 405 profiles open; 2009–2011 all 195 open; 2014 all 64 open; 2019 60/67 nominal done, 2020 31/32, 2022 68/69. The 2024/25 pilot remains 125/127 complete with limitations. Do not schedule 1,158 fresh independent historical searches. First classify missing gates and reused period rules from existing data and source-rule notes, then do only authorized genuinely missing research. The policy gap for 2013–14 and 2021–25 consolidated yearly rule shards remains; technical prototype may use synthetic fields without implying sport approval.

## 3. Pinned tree transplant manifest (23 source years)

Base [#1919](https://github.com/Jasmetk0/squash-tour-beta/tree/c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8) `c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8`, root Git tree `076e6062ccbaae5a86efcebb6c81e905231bf06a`. All 23 PRs are still draft/open, have this exact base SHA and target `data/real-tennis-tournament-register`. Queried their complete changed filenames and the recursive year subtrees; no truncated result. For every source, every other year's SHA equals the parent. Subtree replacement preserves every byte (root hash cryptographic identity), including profile/open pairs, history references and year inventory. In this metadata audit, 2000–19 all changes are disjoint and scoped to their year: **2,674 paths, 1,327 source profiles + 1,327 open files + 20 inventories**. 2020–22: keep exact year subtree but shared summary requires reconciliation. Total changed-file counts of individual PRs 2,892, of which 3 are the same shared path; combined expected unique changed paths 2,890 (2,889 year-specific + 1 common). No new source content written.

| Year | PR | Source commit | Base year tree | Source year tree | Changed paths (PR) | Profile files (year tree) | Open files (year tree) |
|---|---|---|---|---|---:|---:|---:|
| 2000 | #1998 | `f56c1dad800d3c44c1d0e5926d5cc6423f5db3a3` | `24c47135e56971cb915c6f6761d3569893d7de11` | `7398b7f5284f96cd642172b01a711d2136f07960` | 139 | 69 | 69 |
| 2001 | #1997 | `a3451f35f7435c7a8166ef2416a33bd9d57bf327` | `fc14542bac4801ea1ea622187af28d13d6cb5fc5` | `ede1fb2f117f6dd3e022ea83b8aa8920830680ba` | 139 | 69 | 69 |
| 2002 | #2007 | `58cb9e727d39bcebe507b58a8441b4ba09dfebac` | `998fe993fe58513039cd4a3ba67238139865119d` | `63e6da41bcf8d745fb7b261990161dea1d34a1e0` | 133 | 66 | 66 |
| 2003 | #1995 | `e2d327f00e73dde6f6d72b8d0999e09be047ed66` | `1a244567613160542aba2087e8baa52964c5eec3` | `a7922b21242150d1c0916d0244a798cc4d9d1dfd` | 135 | 67 | 67 |
| 2004 | #1993 | `bd526b5a70c17be4acc2517d35c5bb90f34f872c` | `722bc0ff10248a4b3de799c49099dc3c1803c7c1` | `0acc473639a57b8f70070c32d9121a304a661c3a` | 135 | 67 | 67 |
| 2005 | #1994 | `5900bb7f5f3a07750235d0a691303fa8e6b414f7` | `bdc563a9d9593b0c73b5ce20407dc79db1ab23d7` | `540ba89c8a12bb7080ea50af358e465c7ca2074b` | 135 | 67 | 67 |
| 2006 | #1996 | `14cd6071dce28129b9bf583047e362408374d49e` | `a3ec8bc695a5d2bc03eeead1b54dab8184ca6a46` | `490010b93581d415b25e50bd24a9e6d6390a255d` | 135 | 67 | 67 |
| 2007 | #1978 | `ef0248c805d98ce4dc6cc658e0acbaf1335a5a17` | `69feeeea013223a8fcbb89dc5c070c9ba631d81f` | `13dcd71d8080665d157fd2e1d6f1eef8184253eb` | 133 | 66 | 66 |
| 2008 | #1977 | `45be11d0d0e2689bcdc4316cf57ad3266af6fab9` | `373b33b048331c7fbec4e58b4d670268c7d9c4ed` | `56c3df6e746919718a20a4763d0b1fc9025644d8` | 131 | 65 | 65 |
| 2009 | #1976 | `69a7e2802dc6c63504893aa11a274c3e3365f967` | `32140bbd98dd51caea2053dd68cf4e116eda401e` | `b288dfb9514c621223081ff46109426b88b597f7` | 131 | 65 | 65 |
| 2010 | #1974 | `a80c53ea669ff279649fcd86ef28bcfd572ea987` | `6206116d2da628a0b408384eb590ba2f20648de0` | `0097933677cdddbd6bfc33162f71c442aac04527` | 131 | 65 | 65 |
| 2011 | #1975 | `9fe02d830fada9e097b6709946bf03541af8810e` | `14837ca8b3dca18926ff4dee1b0b78ccc7fcfd4d` | `246ab1b211e67b792672d2de1856f9bec52182ae` | 131 | 65 | 65 |
| 2012 | #1972 | `3a1393bb040b46fe08f4cbfd088f1c03104a7aea` | `f9ee998e94c55b8ed7ab9e0e8bdb5ac36080acb0` | `1e835da90859213abf6838c531ca68ff334f6d41` | 131 | 65 | 65 |
| 2013 | #1973 | `5e09761218946d2b1577aa867a8bc1aa8b18325a` | `c5eed2113a199403812f520b9d37c710f59c7592` | `a42857232f5d4eb5a8c310559b1b9da4c0dff303` | 131 | 65 | 65 |
| 2014 | #1971 | `93027ce7ef9b8dc2b5ee0cd6a57c2a2cbbf4d0d0` | `0d0d50a594a10d7632d47e9be5bacef2a369fce0` | `d44495652843dd977ae7c8d76fb6da0bf392d4f8` | 129 | 64 | 64 |
| 2015 | #1968 | `2fc98f29dd61873d06f02d07b595fe5b326333b6` | `eaaf71caf6619efee9fbd41ef851da26743ac401` | `5bd0a92072786fbc638d9d4a654c5abd52f26225` | 133 | 66 | 66 |
| 2016 | #1969 | `8dee98ddddfde226ea81526375872ab2bb790b46` | `d45b899d94e20be9956ab6d45d107df2dde56f1c` | `97fa2dae69850acf3c08a53a2d903ac464688a60` | 133 | 66 | 66 |
| 2017 | #1965 | `dc39fe675cebc00da53dfa5485393eb96bbddadb` | `b059f2f393d961bbcd4c43c931d98d69c42fa9c7` | `74f80479c60ea26207395905644484a405b48377` | 137 | 68 | 68 |
| 2018 | #1964 | `dbf9c045cedec8145c0201ba6ff0d8661f9aa74d` | `1689080f85828f1b104ced564d1ffe92e691a8b5` | `301c26f262c79ebe9d0a3b1fe60b916e9e55addd` | 137 | 68 | 68 |
| 2019 | #1966 | `2cd28e4cd8293dab8ee522cec69d793dfd423ae2` | `204791517c599c1e2f7737b62ffed5dac4a05ac6` | `303f7be9b04265cad40615f4d41b6068371c2414` | 135 | 67 | 67 |
| 2020 | #1963 | `bab814eecb8d4c58b2ab57f85cc6dc0d8eef38e2` | `9192041327ac29af34f57245e671ba8d6621bee9` | `a26c543765270b1ed3af1e9ea2403dc4e9b339f1` | 66 | 32 | 32 |
| 2021 | #1962 | `8b6f55cfb3d9924e05946efef2552f497322301c` | `054af1d651e3ef7b6d236fea93688e001ed3c4fe` | `fea58a43223bcb3a9a1949a03dcdf6618c83894d` | 126 | 62 | 62 |
| 2022 | #1961 | `9597949e303f6de6448af0fc6164411bc193e5b5` | `84191811514b55a34461b54a4113f0954d463e7b` | `664768fb6dfcbfd2f44c61cb92e3477e68821db6` | 26 | 69 | 67 |

### Expected staged virtual root tree hashes

Computed using Git's actual SHA-1 object encoding in read-only connector-side JS (not a simulated merge and not GitHub object creation). SHA-1 known-vector check passed; rehashed six real existing tree objects (root-to-season path plus shared baseline tree) and all four existing versions of inventory-intro.md byte-for-byte; their returned SHAs matched. All virtual tree objects are expected *local* hashes, refer to unmaterialized composition only.

| Stage | Year tree composition | Expected seasons tree | Expected complete root Git tree |
|---|---|---|---|
| 1 | 2000–2004 | `26868b7f28a2749f33364d40dff1dd1e2dea7618` | `5670b6f03ec5ff0b95d03dfc2d4c16f11e8c9197` |
| 2 | 2000–2009 | `22063a07c60e288b0583c6bfbab0110a87f6369f` | `33d4da8b6a25e30f7aea67a908d54ce1aa2d49b7` |
| 3 | 2000–2014 | `95a4896a2d797e53f11956e4372709920f0b5f8a` | `eb8e47d5579ad53057747d848f9f286da880bf76` |
| 4 | 2000–2019 | `d3d5d79a397e66e537dc71e3cec40b84b7e5297a` | `355bedf256cd883c9876c82fc9c4e2f24457b12c` |
| 5 (manual reconciliation) | 2000–2022 + common intro proposed below | `af4d8c7f3c4727b9acde674ec901f64518320f5f` | `f604c83558401454a20f26c75fae4b1ebb8d7117` |

Stages 1–4 must not change any shared file. Stage 5 applies all three year subtrees and **explicitly** changes only one common intro file as specified. Preserve archive SHA256 constants, scripts, existing parent rows 1990–99/2023–30 and all other root paths. No public commit/tree/CI creation.

### Shared conflict: 2020–22 calendar cancellations, not-holding vs missing data

Actual per-year static `NEKONÁNO` rows compared by stable series key with the exact parent inventory. No previously known static key was removed. Source scope (not production package changes):

| Year | Parent cancelled rows | Specialist cancelled rows | Added distinct keys |
|---|---:|---:|---:|
| 2020 | 13 | 38 | 25 |
| 2021 | 7 | 12 | 5 |
| 2022 | 4 | 5 | 1 |
| **Total additional** | | | **31** |

The earlier installed census 24 ATP known-not-held + cancelled Wimbledon 2020 accurately described buuk/older research, not these source-only audits. Source proposed combined inventory has **56 known-not-held (55 ATP + Wimbledon 2020)** including the unaffected 2008 row, with 2021 still explicitly lower-bound evidence: unknown Tokyo status is not declared cancelled. This does not change the played candidate count/queue; there are no new playable editions in these 31 rows. Source claims and review remain separate from production authority, do not auto-publish cancellation bindings. Source references are the pinned 2020/21/22 inventory files, not a new copy of their content.

All three change `docs/data/tennis_research/baseline/inventory-intro.md` independently:
- Parent blob `01b6a17b64edc7d401d942e0f9af7f282ba658d0`.
- 2020 `1cd6b59e9ffecba567e060569925df2d890bbf64`: +25 and changes one methodology sentence permitting sourced GS dates in independent season audit.
- 2021 `3e654a1d61f4a3eaf1fadaa4e0cbf23a488382a9`: +5 and static table total.
- 2022 `fa874fa61e40cd29c3833d219d08283f8ec7e37a`: +1 and static table total.

Proposed resolved intro: use 2020 version preserving its methodology change. Replace its one aggregate bullet with the following new authored metadata summary; update the final known-not-held count in its static total row from 25 to 56 (renderer calculates live status totals independently). Keep every other line unchanged. Never overwrite archived `baseline/state.json` or the two original large snapshots. This is a draft conflict resolution awaiting isolated validation.

```text
- 56 známých nekonaných edic (55 ATP + Wimbledon 2020). Celkem 2675 řádků: 2553 historických + 64 budoucích + 2 předběžné + 56 nekonaných. Samostatné audity 2020 (#1963, +25), 2021 (#1962, +5) a 2022 (#1961, +1) rozšířily původní soupis #1919. Viz inventury ročníků a jejich zdrojové odkazy; před další integrací přepočítat souhrn. Nekonané nejsou ve jmenovateli sportovní rešerše.
| **Celkem** | **2406** | **147** | **2553** | **293** | **20** | **2240** | **2260** | **56** |
```

Expected resolved intro blob `2244bbe54e41d562c910228355b9f79f431dc7b1`, baseline tree `dda166fbd0330078ff1d67d1f46fd0997f7e2d37`. `research.py validate` explicitly checks the intro count and total rendered rows; the 56/2675 change is required, not cosmetic. The historical 2553 full-1990–2026 queue, 64 future, two provisional remain unchanged; static baseline table's 293/20 etc. are archival scaffold and current renderer replaces them. Do not use global archived counts for 2000–26 status.

### 2022 overlap reviewed structurally

Year subtree from #1961 contains 137 leaves (69 profiles, 67 open, inventory); parent 117 leaves. 112 exact same blobs, 20 new files, five changed existing files, zero removed. Existing 2022 Adelaide and Marseille/lyon profile+open pairs and inventory changed at the specialist head. Both profile headers are now nominal HOTOVO with limitations and both exact source branch jobs validated; source version has parent #1919 as base. This is a proposed reviewed-source preference, retains older history via pinned parent and never overwrites the original branches. Two legacy profiles (queens_club, tel_aviv_2022) were already present without an open file and are explicitly HOTOVO; absent open files do not mean missing profile or create fictitious data. Keep exact specialist subtree, subject to owner review of source consolidation; do not copy all old and new duplicate records.

## 4. Offline materializer (copy-ready, no network/branch operations)

Only after the owner/rights coordinator confirms an appropriately authorized **isolated non-public** local clone with the existing object SHAs already available. No request here to fetch uncleared data from external sources or to upload anywhere. This reference Python 3 standard-library utility builds tree objects in the specified local clone **without checkout, index changes, new commits, merges or push**. It parses the pinned 23-row manifest table above and demands every source/base year tree hash, exact expected stage root and resolved intro blob. It fails on missing source objects instead of fetching, or divergence/mismatch. This code is a proposed local reproduction of the independently checked connector-side tree math; no Python execution in current unavailable executor. Never run on an ordinary working installation; use the designated clone, keep all validation outputs inside approved local storage.

Save the code block as `materialize_review.py` in the authorized scratch directory alongside this Markdown file, then run e.g. `python materialize_review.py --repo /path/to/isolated/clone --manifest ATP_RESEARCH_CONSOLIDATION_REVIEW.md --through 2004 --authorized-offline`.

```python
import argparse
from pathlib import Path
import re
import subprocess

BASE = "c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8"
YEAR_PATH = "docs/data/tennis_research/seasons"
INTRO = "docs/data/tennis_research/baseline/inventory-intro.md"
EXPECTED_ROOT = {
    2004: "5670b6f03ec5ff0b95d03dfc2d4c16f11e8c9197",
    2009: "33d4da8b6a25e30f7aea67a908d54ce1aa2d49b7",
    2014: "eb8e47d5579ad53057747d848f9f286da880bf76",
    2019: "355bedf256cd883c9876c82fc9c4e2f24457b12c",
    2022: "f604c83558401454a20f26c75fae4b1ebb8d7117",
}
EXPECTED_INTRO = "2244bbe54e41d562c910228355b9f79f431dc7b1"

parser = argparse.ArgumentParser()
parser.add_argument("--repo", type=Path, required=True)
parser.add_argument("--manifest", type=Path, required=True)
parser.add_argument("--through", type=int, choices=EXPECTED_ROOT, required=True)
parser.add_argument("--authorized-offline", action="store_true", required=True)
args = parser.parse_args()
assert args.authorized_offline

def git(*command, data=None):
    return subprocess.run(
        ["git", "-c", "protocol.allow=never", "-C", str(args.repo.resolve()), *command],
        input=data, stdout=subprocess.PIPE, check=True,
        env={**__import__("os").environ, "GIT_NO_LAZY_FETCH": "1"},
    ).stdout

def revision(spec):
    return git("rev-parse", "--verify", spec).decode("ascii").strip()

def replace_tree(tree, segments, sha):
    # mktree writes only local content-addressed objects; no refs or index.
    lines = git("ls-tree", "-z", tree).split(b"\0")
    out, seen = [], 0
    wanted = segments[0].encode("ascii")
    for line in lines:
        if not line:
            continue
        meta, name = line.split(b"\t", 1)
        mode, kind, current_sha = meta.split(b" ")
        if name == wanted:
            seen += 1
            if len(segments) > 1:
                if kind != b"tree":
                    raise RuntimeError("Not a tree: " + line.decode())
                target = replace_tree(current_sha.decode(),
                                      segments[1:], sha)
            else:
                target = sha
            line = b" ".join((mode, kind, target.encode())) + b"\t" + name
        out.append(line)
    if seen != 1:
        raise RuntimeError("Unexpected path match count")
    return git("mktree", "-z", data=b"\0".join(out) + b"\0").decode().strip()

records = {}
for line in args.manifest.read_text(encoding="utf-8").splitlines():
    cols = [c.strip() for c in line.strip("|").split("|")]
    if len(cols) != 8 or not re.fullmatch(r"20\d\d", cols[0]):
        continue
    ids = [c.strip(chr(96)) for c in cols[2:5]]
    if not all(re.fullmatch(r"[0-9a-f]{40}", x) for x in ids):
        continue
    year = int(cols[0])
    if year in records:
        raise RuntimeError(f"Duplicate manifest year {year}")
    records[year] = ids
if set(records) != set(range(2000, 2023)):
    raise RuntimeError("Missing or unexpected manifest years")

tree = revision(BASE + "^{tree}")
if tree != "076e6062ccbaae5a86efcebb6c81e905231bf06a":
    raise RuntimeError("Unexpected base root")
for year in range(2000, args.through + 1):
    source, original, proposed = records[year]
    path = f"{YEAR_PATH}/{year}"
    if revision(f"{BASE}:{path}") != original:
        raise RuntimeError(f"Base tree mismatch {year}")
    if revision(f"{source}:{path}") != proposed:
        raise RuntimeError(f"Source tree mismatch {year}")
    tree = replace_tree(tree, path.split("/"), proposed)

if args.through == 2022:
    source2020 = records[2020][0]
    if revision(f"{source2020}:{INTRO}") != "1cd6b59e9ffecba567e060569925df2d890bbf64":
        raise RuntimeError("Shared intro source mismatch")
    original = git("show", f"{source2020}:{INTRO}").decode("utf-8")
    lines = original.split("\n")
    summary = [i for i, line in enumerate(lines)
               if line.startswith("- 50 známých nekonaných edic")]
    totals = [i for i, line in enumerate(lines) if line.startswith("| **Celkem**")]
    if len(summary) != 1 or len(totals) != 1:
        raise RuntimeError("Unexpected shared intro structure")
    lines[summary[0]] = (
        "- 56 známých nekonaných edic (55 ATP + Wimbledon 2020). Celkem 2675 řádků: 2553 historických + 64 budoucích + 2 předběžné + 56 nekonaných. Samostatné audity 2020 (#1963, +25), 2021 (#1962, +5) a 2022 (#1961, +1) rozšířily původní soupis #1919. Viz inventury ročníků a jejich zdrojové odkazy; před další integrací přepočítat souhrn. Nekonané nejsou ve jmenovateli sportovní rešerše."
    )
    lines[totals[0]] = "| **Celkem** | **2406** | **147** | **2553** | **293** | **20** | **2240** | **2260** | **56** |"
    blob = git("hash-object", "-w", "--stdin",
               data="\n".join(lines).encode("utf-8")).decode().strip()
    if blob != EXPECTED_INTRO:
        raise RuntimeError("Unexpected reconciled intro blob")
    tree = replace_tree(tree, INTRO.split("/"), blob)

if tree != EXPECTED_ROOT[args.through]:
    raise RuntimeError(f"Unexpected composed root {tree}")
print(f"Verified local tree: {tree}")
```

For each stage, locally extract only the candidate's `docs/data` subtree from verified generated root into a NEW disposable directory (e.g. `git archive --format=zip --output <new-temp-path> <tree> docs/data` then extract there; do not use a public runner or existing installation). In the extracted tree run the exact existing validation and regression commands: `python -m unittest discover -s docs/data/tennis_research -p 'test_research.py'`, then `python docs/data/tennis_research/research.py validate`, then `python docs/data/tennis_research/research.py render --output-dir <new-private-output>`. Record candidate tree separately; do not use a tree ID as `--source-commit` or claim a commit exists. Require expected per-year statuses, preserved archived SHA256, all anchors/identities/links and cancellations consistent; investigate combined cross-year collisions if any. Recheck source heads before proceeding; changed heads require recomputation. Only then request review of a new authorized private commit/branch; never publication to public repo by default. 2000–2019 and then 2020–22 are an integration sequencing proposal, not a change to chronological production-conversion approval policy.

## 5. Next independent work

No need to wait for Codex or repeat broad historical research. Use the already populated 2024/25 sources and a synthetic mechanism prototype to design versioned category and geometry bindings, review the actual open gates and per-edition exception matrix. Keep all test input entirely synthetic unless rights/permissions and isolated use are resolved. Draft with missing values remains incomplete; no production profile from a source status or unreviewed cancellation. Final first-pre-alpha scope remains Radim's 27 seasons, not just 2024–25. FAX, FIFA and PSA preserve previous gates. This manifest does not authorize or change any other workstream.
