# ATP 2000–2026 — source rights inventory, 2026-12-23

**Status: REVIEW REQUIRED / no release clearance.** Supporting provenance index for the existing `docs/TENNIS_DATA_RIGHTS_RELEASE_GATE.md` and `docs/PRODUCT_RELEASE_COMPLIANCE_GATE.md`; not a second release-risk register, not legal advice, and not approval of any historical edition or dataset. Owner: Radim. Technical baseline: `buuk@fa4cd02dc5227768f75b3d12d3501a40ded30a68`; historical research is pinned separately in [the machine-readable inventory](atp_source_rights_inventory_20261223.json).

## 1. Scope and prior decisions

The first pre-alpha must cover all 27 ATP-inspired seasons, 2000–2026, playing squash through common Gen II contracts. Two adjacent seasons are an engineering milestone, not the promised scope. Radim approved versioned template + explicit edition-list approval, with exceptions approved separately; ATP qualifying seeding is versioned by template. These decisions do **not** license historical data. Radim requested inventory first and subsequent decision about rights, and limited preview containing only approved data. No new systematic collection from unclear sources; no repository visibility/history changes, removal of existing data, rights-holder contact or new distribution in this work.

The coordinator's [2026-12-22 checkpoint (pinned)](https://github.com/Jasmetk0/squash-tour-beta/blob/bb75d533845bf3863c2318c6d0d444701c3a9203/docs/coordination/GEN2_COORDINATION_CHECKPOINT_2026_12_22.md) records the existing package inventory and release-preview concerns; [#2258](https://github.com/Jasmetk0/squash-tour-beta/pull/2258) addresses the template/edition crosswalk. This pass counts only references already stored in selected **research documents** without fetching the historical records they cite. It advances provenance triage, rather than repeating the package file-count inventory or the sporting design.

## 2. Measured evidence

| Corpus | Documents | Literal URL mentions | Distinct URL strings | Distinct normalized hosts |
|---|---:|---:|---:|---:|
| [#1919 historical register](https://github.com/Jasmetk0/squash-tour-beta/blob/c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8/docs/data/REAL_TENNIS_TOURNAMENT_REGISTER.md) | 1 | 6574 | 5936 | 598 |
| Selected year-specific rule source lists | 19 | 843 | 750 | 137 |
| Union, including supporting documents and overlapping snapshots | 32 | 7675 | 6914 | 697 |

The register also covers years earlier than 2000. The year-specific source lists represent 2000–2012 and 2015–2020. A standalone year-specific source list was not included in this sample for 2013, 2014 or 2021–2026; this is a sampling/locating gap, **not** proof those seasons lack research. The union includes internal GitHub links and duplicate research snapshots; values are not additive across rows. Counts are literal URL strings, not necessarily resolvable URLs, unique pages, publishers, rights holders, independently collected observations, or active licenses. A reference does not prove acquisition of a dataset or the date/method of acquisition. No historical URL availability, content correctness, or individual license was independently verified.

Top hosts by distinct URL strings across the union:

| Host | Distinct URLs |
|---|---:|
| `atptour.com` | 1074 |
| `protennislive.com` | 624 |
| `en.wikipedia.org` | 353 |
| `de.wikipedia.org` | 333 |
| `canaltenis.com` | 256 |
| `en.tennistemple.com` | 196 |
| `github.com` | 188 |
| `itftennis.com` | 113 |
| `tennisteen.it` | 97 |
| `tennisexplorer.com` | 75 |
| `livetennis.it` | 73 |
| `lta.org.uk` | 72 |
| `raquetc.com` | 60 |
| `usopen.org` | 59 |
| `wimbledon.com` | 58 |
| `fantatennis.net` | 58 |
| `tennis.com.au` | 57 |
| `skysports.com` | 55 |
| `tennisuptodate.com` | 54 |
| `tenniscompanion.org` | 50 |

The JSON contains all 697 host counts, document indices, PR numbers, pinned commits and blob hashes in addition to the precise counting method. It does not duplicate raw URLs, historical records, names of players, or source-document text. The same file path at different commits intentionally remains a separate document. The counts were checked on the complete returned text of 32 documents; this is not a crawl of the entire repository or all its draft PRs.

## 3. Rights routing, not per-host approval

All indexed hosts start **UNREVIEWED** for release purposes. Source-specific policy observations below are precautionary routing, not a determination that every historical item has the same terms.

| Stable review ID | Evidence family / examples | Preliminary disposition | Review action |
|---|---|---|---|
| ATP-SRC-01 | ATP official pages, rulebooks and calendar; atptour.com | HOLD, scope-specific restrictions indicated | Identify operator and the rights/terms of each actual source; determine rights for derived schedule, admission rules, stats, database use and brand independently. |
| ATP-SRC-02 | Official score / draw / match data; protennislive.com, Tennis Data Innovations | HOLD, scope-specific restrictions indicated | Confirm current and historical provider chain and document-specific terms; exclude match databases unless necessary and explicitly cleared. |
| ATP-SRC-03 | ITF, Grand Slam organizations, national federations, local tournament websites | HOLD, individually unreviewed | Separate organization, jurisdiction and document type; do not extend any ATP permission to them without evidence. |
| ATP-SRC-04 | Wikimedia language editions and related community sources | HOLD pending actual item/license/provenance check | Record exact revision, license and attribution obligations where applicable; a community page does not itself settle upstream database or brand rights. |
| ATP-SRC-05 | Press, independent database websites and commercial sports trackers | HOLD, individually unreviewed | Distinguish corroboration from extraction; source-by-source authorization and dependencies. |
| ATP-SRC-06 | Mirrors, web archives, document hosting (e.g. web.archive.org, yumpu.com) | HOLD, original holder unverified | Recover original issuer and document/version provenance without new systematic collection; mirror access alone is not permission. |
| ATP-SRC-07 | ATP Earth / geographic and demographic inputs | HOLD, outside this sample | Inventory separately at actual dataset/version level, including license, redistribution, attribution and personal-data considerations. |
| ATP-SRC-08 | Internal GitHub documents and crosswalks | Internal evidence only | Trace to first external source; self-authored documentation cannot grant rights to underlying third-party material. |
| ATP-SRC-09 | Real players, logos, commercial branding, photos, actual historic match results | HOLD, not a precondition for generic sport-mechanics testing | Evaluate separately; prefer original/synthetic substitutes for engine acceptance. Do not equate name/mark, image, statistics and personal-data rules. |

### Primary policy observations (checked 2026-12-23)

- ATP's public [disclaimer](https://www.atptour.com/en/disclaimer) includes a site reproduction/storage notice. The separate full site terms endpoint could not be retrieved in this pass. The notice is a reason for a release gate, not a ruling on independent factual observations.
- TDI's official results service terms (operator-hosted at results.tennisdata.com, section headed “How you may use material on our Website” and the following data-mining section) limit permitted use to personal/domestic purposes, assert data/database rights, and disallow automated extraction. That was checked for the TDI results service specifically, not treated as identical terms for every legacy ProTennisLive PDF. No historical results were collected from that service. Commercial use of its content needs the relevant license.
- Wikimedia Foundation's [developer guidelines](https://foundation.wikimedia.org/wiki/Legal:Developer_app_guidelines) describe licensing and attribution/share-alike requirements for much of Wikipedia text, and individual asset licensing. This is potential license evidence, not clearance for the ATP dataset, third-party facts/database extractions, marks, or copied tables.
- No rights-holder permission, negotiated license or definitive case-specific legal assessment was obtained. Prior collection context, terms at acquisition and permission for *public repository*, *internal preview*, *public download*, and *commercial distribution* are separate questions. Public availability alone does not clear them.

## 4. Join data rights to the sporting implementation, not vice versa

| Field group | Minimum purpose for playable ATP-inspired squash | Proposed treatment pending owner approval |
|---|---|---|
| Season/edition identity, dates, category, geography | Calendar and historical era | Start with exact field-level provenance inventory and licensed/original alternatives; no assumption one calendar source licenses a compiled historical database. |
| Main/qualifying draw capacity, stage topology, seed slots, entry pathways | Universal Gen II tournament templates | Implement abstract, independently defined rules using synthetic examples; keep historical parameter assignments pending clearance. Record discrete edition exceptions. |
| Ranking points, cut-offs, eligibility/selection rules and their effective dates | Versioned ranking and entry behavior | Distinguish engine rule logic from reproduced tables/text; version the minimal parameters and trace each to cleared evidence. Follow Master decisions. |
| Actual player identities, prior rankings/results, prize money and real match statistics | Not required for generic deterministic squash mechanics | Do not make them dependencies of native Gen II or public preview. Any optional use requires separate review and explicit scope. |
| Real marks/logos/photos and historic document copies | Not required to simulate a sport | Keep excluded from newly built limited previews unless separately approved. |
| Original FAX, fictional player pool and synthetic ATP-like fixtures | Full generic-engine correctness testing | Keep separate from restricted history; verify actual source/license of dependencies even in a restricted build. |

This separation avoids implementing 1,600+ individually coded tournament editions and avoids blocking the core simulation on historical-data licensing. It does not reduce the 27-season product commitment or imply synthetic substitutes satisfy the final historical ATP acceptance.

Proposed future release record (not a schema change today): stable source ID, exact dataset/document ID and version/date or hash, operator and actual rightsholder (or UNKNOWN), original publisher and route/acquisition dates/method (or UNKNOWN), terms/permission evidence and applicable jurisdiction, exact field/data dependencies, separate use/distribution scopes, attribution/retention obligations, decision/status, owner/reviewer and timestamp. Record exception and unresolved dependencies. An approved sporting template and edition list cannot override an uncleared source, and cleared source rights cannot approve a sporting rule.

## 5. Next concrete work and exit criteria

1. **P0:** Keep the existing limited-preview release gate. No production/preview paths or packaged files modified here. Do not publish a new ATP historical build merely because it runs. Keep technical acceptance of generic ATP-format fixtures independent.
2. **P1:** Start with ATP-SRC-01/02 (1,074 and 624 distinct URL strings respectively for atptour.com and protennislive.com in this sample), then three independent organizer groups and rulebook documents. Counts prioritize triage only; they do not prove dependency on each domain. Build exact field-to-source rows for the two-season milestone first using existing repository evidence. Expand to 27 seasons before release. Mark all unknown acquisition dates/methods explicitly.
3. **P1:** Use the year/edition crosswalk in #2258 and remaining source PRs to close the eight unsampled season-list gaps, locate each actual historical parameter and map the original issuer/terms. Review ATP Earth and assets separately. Do not fetch historical datasets from unclear sources.
4. **P2:** Provide Radim a decision matrix of actual necessary data, cleared alternatives, rights outstanding, commercial/noncommercial restrictions, likely package exclusions, and proposed next legal review. Do not contact a rights holder or purchase a license without permission. Any decision to change visibility, remove existing data or distribute the historical package requires separate owner instruction.
5. The release gate can advance only when required data dependencies have exact evidence and permitted intended use, applicable attribution/notice requirements are met, unresolved sources are absent from delivery, and the owner approves the exact package/template versions and edition set. Commercial release may need qualified legal review. A passing engine test or public URL is not rights approval.

## 6. Reproduction and limitations

Inputs: exact PR commits and blobs in companion JSON (principally #1919, #1997, #1998, #2027, #2028, #2030, #2258, #2026, #2029). Retrieve these existing repository files, extract literal HTTP(S) URLs per the documented regex, strip terminal punctuation, deduplicate exact strings, lowercase hosts and strip a leading `www.`, then group URL sets and record zero-based document indices. Independent aggregate assertions: 32 documents, 7,675 mentions, 6,914 distinct strings, 697 hosts, sum of host-level distinct counts = 6,914. JSON round-trip checked. This is a documentary/provenance change only; no engine code, sport rules or test workflows are changed, no engine benchmarks asserted. The selected corpus is not exhaustive; no individual source permission, edition-level mapping or legal clearance has been established.
