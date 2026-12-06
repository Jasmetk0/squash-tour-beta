# Research protocol — evidence and decisions

Use existing research statuses and templates; PLANNED is not product approval. Every bounded study should provide:
- Question and non-goals; current buuk commit and exact relevant paths; related studies/PRs; baseline evidence and missing information.
- External sources: exact commit/tag/file-line permalinks or DOI/version, dates, license/terms and upstream provenance, access limitations. Distinguish directly observed code, documentation claims, measured evidence, empirical study, analogy and hypothesis.
- How the technique works, why it may help, constraints, complexity, differences from our engine, trade-offs, alternatives, failure modes, counterevidence and maintenance/security risks.
- Decision candidate: already implemented / investigate / experiment / defer / reject, with reason and reviewer. No unsupported percentage or guaranteed speedups.
- Proposed bounded experiment with acceptance metrics and safeguards; estimate effort/cost qualitatively until measured.

## Rights and security first
Follow AGENTS and product-wide release/data rights gates. Public visibility is not permission. No unauthorized copying, bulk extraction, access circumvention, external data ingestion, publication or dependency adoption. Verify licenses, terms, attribution, database rights and upstream rights separately. Pause restricted/unclear systematic tennis data collection; refer material uncertainties to Work's existing release clearance register. Prefer independent implementation from verified general principles and synthetic fixtures. Do not execute arbitrary untrusted code or upload our private repo/saves/secrets to third parties. Use isolated reproducible test environments when a later experiment is authorized.

## Performance experiment protocol (future work only)
Measure on fixed commit/hardware/platform, workload/seed and snapshot; include cold vs warm distinctions, elapsed and CPU time, peak/retained RSS, IO/DB size, result integrity, repeats and variance. Profile allocations/queries before optimizing. Compare baseline and candidate under equivalent semantics; check small and large workloads, long history, restart, Save, Inspect, Execute, draft/revision/branch isolation, rollback and corruption detection as applicable. Preserve determinism, RNG, sporting semantics, historical fidelity and compatibility unless an explicit owner-approved change says otherwise. Do not present extrapolated or unrun tests as evidence. Follow existing test policy and PR gates.

## Catalog and review
Keep small per-study reports under existing research conventions, index references rather than duplicate huge sources. Log unsuccessful experiments. Independent review precedes product decision or implementation; owner decides merge and any open product mechanics. No new product authority or release scope is established here.
