# Historical tennis data — rights and release gate

**Owner request, 2026-11-29.** The coordinating ChatGPT technical lead must plan for source permissions and intellectual-property clearance of the historical ATP/Grand Slam packages before any public release. This document records an operational precaution and open legal questions, not a legal opinion, granted licence or assertion that existing research is lawful/unlawful. Technical acceptance and rights clearance are independent. Do not change the Master's sporting rules or internal technical acceptance criteria on this basis.

This is the tennis-specific workstream under the [product-wide legal, compliance and external-release gate](PRODUCT_RELEASE_COMPLIANCE_GATE.md). Both gates apply; completion of this workstream alone cannot clear the entire product for external release.

## 1. Immediate research boundary

- Treat PR #1919 and other historical references as uncleared research, not a redistributable dataset. Verify repository/artifact visibility and access; do not publish or mirror uncleared data, PDFs, logos or screenshots. Escalate any existing public exposure to the coordinating ChatGPT technical lead and the owner; do not silently delete history or change visibility.
- Before further systematic extraction from each source, check applicable terms, licence, rights holder, collection method, territory and intended use. ATP's published terms prohibit systematic retrieval for a database without prior express written permission. Pause systematic collection from ATP and similarly restricted or unclear sources pending permission or a documented legal basis reviewed by qualified counsel. Manual/AI-assisted collection, alternative mirrors, combining sources and student/private use are not automatic exemptions. Do not bypass restrictions, authentication, paywalls or technical blocks.
- Continue engine development, fictional FAX fixtures, rights inventory, source-permission assessment and research from independently verified permitted sources. Preserve provenance and uncertainty. Audit previously collected data, including inherited sources, without assuming that elapsed time or a public URL clears rights.
- Record facts in original wording and separate source evidence from public payloads. Avoid reproducing protected expressive text, complete documents, graphics or proprietary database arrangements. Data accuracy and permission are distinct. No new commercial use, scraping or publication is authorized by this PR.

## 2. Rights inventory (technical-lead planning deliverable)

For every source/dataset and material downstream field group, record:

| Field | Required evidence |
| --- | --- |
| Source identity | URL, publisher, dataset/version/date, edition IDs, fields supported, acquisition method/date |
| Rights holder | Identified or unknown; actual owner versus intermediary |
| Terms and licence | URL, version/access date, relevant conditions, evidence reference; avoid copying entire terms |
| Collection | Manual/automated/systematic access, permitted scope and limitations |
| Intended usage | Internal research, private test, external pre-alpha, free/paid game, DLC/mod, export/API, marketing |
| Permissions | Collection, transformation, storage, distribution, commercial use, sublicensing, attribution, territories, expiry, platform limits |
| Disposition | UNKNOWN / RESTRICTED / PERMISSION_PENDING / CLEARED_FOR_DEFINED_SCOPE / EXCLUDED; link written permission or counsel-reviewed basis |
| Dependencies | Derived values, copied source lineage, affected package versions and distribution channels |
| Follow-up | Owner, action, blocker, review date |

Record permission at the actual scope granted; do not infer redistribution from API access or commercial use from a sandbox. Unknown means not cleared. Keep agreements and personal contacts in access-controlled storage, with non-sensitive references in the repository. A permission from one rights holder does not clear unrelated material.

## 3. Licensing outreach (open, owner approval before sending)

1. **Tennis Data Innovations (TDI)**: https://www.tennisdata.com/ — ask who can license historical ATP tournament data and whether an archive/feed or limited independent-game licence is available. https://www.tennisdata.com/tennis-data-platform describes an archive and sandbox, not a redistribution grant. TDI results terms: https://results.tennisdata.com/en/terms-and-conditions .
2. **ATP Tour**: https://www.atptour.com/ — confirm appropriate licensing/partnership contact and ask for written permission for systematic historical collection, storage, transformation and intended redistribution; separately ask about ATP marks and competition names. Terms: https://www.atptour.com/en/terms-and-conditions .
3. **Grand Slam organisers**: Tennis Australia (https://ausopen.com/), FFT (https://www.rolandgarros.com/), AELTC (https://www.wimbledon.com/), USTA (https://www.usopen.org/). Confirm the actual rights holder for each dataset, name and mark; ATP permission is not presumed to cover all four. Consult ITF and individual tournament organisers where their materials are involved.
4. **Other providers**: verify original licence and upstream provenance of every secondary archive and data feed. Do not assume Wikipedia, public GitHub repositories or archived copies grant rights in underlying third-party data.

Ask about independent/student development, historical coverage from 1990 onward, non-live simulation with fictional players, private testing, future free/paid distribution, optional packages/mods, derived data, export and commercial terms. Request written scope, fee/royalty, territory, term, attribution, update rights and any restrictions. The coordinating ChatGPT technical lead prepares the outreach draft and tracks replies; owner authorizes external communications and contracts. No contact has been made, no offer or permission obtained, no price assumed.

## 4. Separate product and distribution boundaries

- Keep the fictional FAX base game and original art/names independent of the historical package. Preserve existing technical package interfaces and deterministic replay; do not silently rewrite Saved Runs or remove previously pinned content.
- Plan opt-in separable historical packages, a build/distribution allowlist and exclusion of uncleared research from installers, repositories, demo bundles, exports, hosted downloads and promotional assets. Separate packaging, free mods, disclaimers or community uploads do not by themselves resolve rights.
- Consider a neutral working public label (e.g. Historical Men's Tennis Tour) subject to clearance. No official ATP/Grand Slam branding, marks, logos, player images or endorsement claims without applicable clearance. Factual reference use needs contextual review. Real-player identities, likenesses and personal data would require separate assessment if introduced; actual player names/results are not required by the current sporting scope.
- Before external distribution even if free, verify data acquisition AND distribution rights, branding, assets, third-party notices, export/API and package contents. Private/internal pre-alpha sporting tests remain separate from public rights approval and must use lawfully accessible inputs.

## 5. Technical-lead checkpoints and acceptance

| Stage | Required action |
| --- | --- |
| Now | Link this policy from AGENTS and historical backlog; audit PR #1919 sources, inherited packages and access scope; flag restricted/unknown collection; prepare owner-reviewed outreach |
| Before expanded historical research | Document permitted collection scope and route blocked sources to permission request or independently permitted alternatives |
| Before external alpha/beta | Review actual intended release payload, rights matrix and legal advice; use only cleared or original fictional data/assets |
| Before public release / monetisation | Owner approves documented scope-specific legal clearance; verify packaging and marketing, applicable licences/attribution; unresolved items excluded |
| After release | Recheck changed terms, licence expiry, new seasons/sources and new distribution channels; record revocation/remediation procedure |

The coordinating ChatGPT technical lead should maintain a named legal/licensing backlog and include unresolved blockers in pre-release reporting. Do not label a sporting profile legally cleared merely because nine evidence groups, owner W52 approval, import tests or simulation checks pass. A future implementation PR may add machine-readable rights metadata and fail-closed packaging checks; this documentation PR does not implement them. The final public-release decision requires owner approval and qualified IP/legal review appropriate to actual markets. Do not assume permission is available or needed for every fact; assess each source and proposed use.

## 6. Legal starting points checked 2026-11-29

- ATP website terms: https://www.atptour.com/en/terms-and-conditions (systematic retrieval restriction; verify applicable version).
- TDI official platform and results terms linked above.
- EU Database Directive 96/9/EC, especially Article 7: https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=celex%3A31996L0009 — qualifying substantial investment can support rights against extraction/reutilisation, including certain repeated extraction. Individual facts are not automatically copyright-protected; database protection is distinct.
- Czech Copyright Act 121/2000 Sb., especially §§ 88–94: https://e-sbirka.gov.cz/sb/2000/121 — check current text and applicability with counsel.
- EU trademark Regulation 2017/1001, Article 14: https://eur-lex.europa.eu/eli/reg/2017/1001/oj/eng — referential use may be permissible in context and subject to honest practices; not a blanket right to brand a game.

These references are initial issue spotting, not a jurisdiction-by-jurisdiction legal determination. No individual source licence, historical database protection term, trademark registration, contractual enforceability or exception is conclusively adjudicated here.
