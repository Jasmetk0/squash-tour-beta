# Product-wide legal, compliance and external-release gate

**Owner decision, 2026-11-29 — applies to the entire Squash Engine project.** Before external release of anything the project produces, the coordinating ChatGPT technical lead must establish whether the actual intended use, content, implementation and distribution introduce legal, contractual, privacy, security, commercial or other material release risks. Unknown is not approved. This is a development and release policy, not a legal opinion or a guarantee of zero risk. The [historical tennis rights gate](TENNIS_DATA_RIGHTS_RELEASE_GATE.md) is a specific application of this policy, not its limit.

## 1. Scope and timing

Applies to all source code (including AI-assisted code), dependencies, datasets, fictional and real-world content, art, fonts, sounds, UI, branding, documentation, builds, installers, saves, exports, APIs, mods, websites, marketing, demos, hosted services and third-party integrations. Applies to free, paid, open-source, closed-source and community distributions, including external pre-alpha and invitations to testers. Review the actual intended markets, audience, platform and distribution model; do not assume a release model has been selected.

- At intake and design: identify material rights, terms, privacy/security and regulatory risks before adopting a source, asset, service or feature. Do not postpone a known collection/access problem until launch. If unclear, isolate the affected work and seek permission, an independently permitted alternative or qualified advice.
- During development: each relevant PR identifies new or changed third-party inputs, obligations and release risks; link evidence or an open item. No full legal audit for every routine change without a changed risk boundary. Never represent AI-generated material as automatically rights-cleared.
- Before external release: inventory the actual candidate and obtain scope-specific review of every relevant category below. Recheck changes since prior review, rather than relying on old approval or only inspecting source code.
- Internal technical testing remains governed by the Master and existing test policy. Keep lawful, access-controlled internal development distinct from external distribution; private testing is not an exemption from source terms, privacy or security duties. Do not rewrite historical Saved Runs or compromise deterministic replay to implement distribution restrictions.

## 2. Mandatory review domains

| Domain | Technical lead must verify or explicitly establish non-applicability |
| --- | --- |
| Code and dependencies | Origin and ownership, contributor permissions, direct/transitive packages, vendored snippets, generated code, licence compatibility, notices, source-offer and redistribution obligations, build tools and bundled binaries; review actual dependency versions and release contents. |
| Data and research | Collection/access terms, database and copyright rights, permissions for transformation, commercial use and onward distribution, attribution, source lineage, retention and licence expiry. Applies to all sports, countries, geography, maps, statistics and other sources, not just ATP. |
| Brands, names and identity | Product/project name and logo, fictional names that may conflict, real organisations, competitions, players, likenesses, publicity/personality rights, patents or other IP where relevant; check intended territories and avoid implying endorsement. |
| Creative assets and UI | Artwork, fonts, icons, music, sounds, screenshots, video, translations, layouts, templates, AI-generated assets, reference material and their upstream rights; ensure permitted modifications and commercial use. |
| Privacy and personal data | Inventory actual data flows, accounts, telemetry, logs, saves, support, cookies and third-party processors; determine applicable laws and lawful basis, minimisation, retention/deletion, access rights, security, notices, international transfers and minors' protections where applicable. Fictional records and real-person data must be distinguished. |
| Security and reliability | Threat model appropriate to local/hosted deployment, authentication/authorisation, secrets, dependencies and vulnerabilities, input validation and untrusted imports/mods, file paths, update integrity, backups/recovery, incident response, isolation and data loss risks. Do not publish test secrets or private artifacts. |
| Distribution and platform | Verify store/platform terms, developer agreements, signing, installer/update rules, accessibility and age/content ratings where applicable, support and compatibility claims; check actual packages, downloadable data, repositories, demos, exports and promotional material. |
| Commercial and consumer | If monetised or externally offered: entity/contract arrangements, taxes and invoicing, prices and disclosures, refunds, subscriptions, consumer rights, terms of use, warranty/support and marketing claims; assess jurisdictions with qualified advisers. |
| Integrations and AI | API and AI service terms, output/use rights, attribution, limits, costs, retention/privacy, disclosure and platform policies; no reliance on an external service whose terms do not cover the intended use. |
| Community and user content | If supported: mod/upload terms, reporting/takedown, moderation, user licences, prohibited content, privacy and security; user uploads and free DLC do not remove project obligations. |
| Sporting and other sensitive features | If applicable: real-money betting, payments, chance-based purchases, regulated services, accessibility and other region-specific obligations; features not present should be recorded as N/A, not invented as new product requirements. |
| Engineering release acceptance | Existing Master, pre-alpha test policy and release evidence remain mandatory; verify final build, deterministic integrity, migrations, data isolation, performance, recovery and operational readiness for the actual audience. Legal clearance does not replace engineering acceptance, and vice versa. |

The checklist is intentionally broad and must be tailored to the actual candidate. Applicable requirements and third-party terms can change: use current authoritative sources, record dates and obtain qualified legal, privacy, security or tax review when needed. No specific jurisdiction, commercial model or licence is pre-approved by this document.

## 3. Technical-lead risk and clearance register

Use the [single release register](RELEASE_RISK_REGISTER.md). Link specialist evidence by stable ID. Review public source, generated archives, CI artifacts and evidence separately, including during development.

Maintain one discoverable, versioned release register; reuse specialised inventories rather than duplicating evidence. For each material item record stable ID, category, affected feature/component/source/version, owner, intended usage/channel/territory, risk and impact, applicable obligations and primary evidence, review date, mitigation/permission, residual risk, dependency on other items and status. Use **UNKNOWN**, **OPEN**, **BLOCKED**, **CLEARED_FOR_DEFINED_SCOPE**, **EXCLUDED**, or **NOT_APPLICABLE** (with rationale). Internal research approval is not external release approval. Store sensitive agreements, personal data and security details in access-controlled locations with non-sensitive references in the repository.

The coordinating ChatGPT technical lead maintains the register, routes remediation to relevant agents, raises new blockers promptly and includes this track in release planning. Agents identify risks and implement bounded approved remediation. The owner approves material business/product choices, external outreach/contracts, merges and release. Qualified experts assess legal or regulatory uncertainty; no AI or owner sign-off alone can waive an applicable obligation.

## 4. Release decision — fail closed

For every external release candidate (including external tests, updates, DLC and new distribution channels):

1. Freeze candidate commit, package/build hashes, asset/data/dependency inventory (including SBOM where applicable), enabled features, target platforms/territories/audience and distribution terms.
2. Map every relevant review domain to evidence, cleared scope or justified N/A. Check effective permissions, notices, obligations, security/privacy and actual release payload, not just the development tree.
3. Resolve blockers, replace/remove/exclude uncleared content or disable affected features through reviewed packaging without weakening runtime correctness. Verify the resulting artifact and its alternate delivery/export paths.
4. Require final-head technical acceptance separately. Obtain qualified review of outstanding material legal/compliance questions and document the decision and limitations.
5. The coordinating ChatGPT technical lead presents a release report: candidate identity, completed checks, evidence, unresolved items, excluded content, scope restrictions, residual risks and recommendation **GO / NO-GO**. Any relevant unknown permission, unresolved material legal or compliance risk, unmitigated release-blocking security/privacy issue or failed mandatory engineering gate means NO-GO for the affected release scope. No owner approval can override an unmet legal requirement.
6. The owner expressly approves the exact cleared release scope; no automatic publishing. Reopen review for changed terms, markets, features, dependencies, assets, new data or licence expiry. Maintain incident, takedown and remediation procedures where appropriate.

## 5. Implementation boundary

This document establishes policy only. It does not certify any existing code/data/assets, run an actual product-wide audit, install an SBOM/scanner or enforce packaging in CI. The coordinating ChatGPT technical lead should plan the baseline inventory and proportionate automated checks as separate scoped tasks (dependency licences/security, secret scan, release allowlist and artifact verification) before external release. Report missing evidence and do not claim green release readiness from documentation alone. Continue independent lawful engineering and fictional FAX work; do not silently defer known risks or expand the scope of the internal pre-alpha Master.
