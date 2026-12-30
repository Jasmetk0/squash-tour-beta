# §36 · Development Operating Model — procesní reconciliation

M7264–7324, všech devět podsekcí a novější samostatný #2256 §36.10/36.10.1. Governance není sportovní engine requirement, proto nezvyšuje počty MA. Závazné novější potvrzení mění organizační postup, nikoli sportovní pravidla.

| Oddíl | Lokátor | Procesní aplikace |
|---|---|---|
| 36.1 | M7268–75 | Radim owner, hlavní koordinátor technické vedení, specialisté oddělené zadání. Git/current evidence implementation truth, Master product authority, novější owner decisions mají přednost. |
| 36.2 | M7276–81 | Jediný canonical Master; CURRENT_STATE/ROADMAP/AGENTS jako pracovní mapy, audit ledger evidence (ne paralelní canon). Aktualizace a export Masteru jen dle schváleného zadání, nikoli tento audit. |
| 36.3 | M7282–87 | Před navázáním ověřit head a dependencies, prioritizovat vertical slice a hratelnost; tento audit výslovně jeden existující Draft PR bez výrobních změn. |
| 36.4 | M7288–95 | Risk-based testy, explicitní exact head, scope, crash/restore/determinism/ownership/future leak/retry; nepovažovat mock či CI skip za full acceptance. Samostatná kontrola ≠ povinně jiný agent. |
| 36.5 | M7296–99 | Postupný skutečný tok → week → více týdnů → sezona → Season Transition → dlouhý Run. D01/D06 jsou současný scale gate; dokumentační checkpoint není sportovní průchod. |
| 36.6 | M7300–06 | GitHub stav a historie, nástroje jen podle potřeby; předání obsahuje ověřené hranice a další krok, owner merge. |
| 36.7 | M7307–13 | Přímá implementace nebo volitelný Codex, ne duplicitní implementace. Staré označení Work role, nikoli sportovní podmínka. |
| 36.8 | M7314–19 | Hospodárný model, bounded review, při vyčerpání pokračovat od evidence/commit, nikoli druhý PR. |
| 36.9 | M7320–24 | Konsolidace Phase 9, neplést temporary candidate a buuk, zachovat unikátní testované kontrakty a determinismus/restore. Historická informace o sdílení limitu není ověřený dnešní Dot limit či náklad. |
| 36.10 | [Q2256 7338–45](https://github.com/Jasmetk0/squash-tour-beta/blob/a0f19c7eec16f34934017f5c7bae97e42838821e/SQUASH_ENGINE_MASTER_VISION.md#L7338-L7345) | Hlavní koordinátor architektura a závislosti, větší samostatné work packages připravuje vlastníkovi, společný soubor jeden editor. Koordinátor default Sol High, dražší model zdůvodnit; aktuální úloha explicitně preferuje Astra High, žádný switch. Sonar/CodeScene advisory, ne samo o sobě blocker. Úklid PR pouze owner. |
| 36.10.1 | [Q2256 7346–48](https://github.com/Jasmetk0/squash-tour-beta/blob/a0f19c7eec16f34934017f5c7bae97e42838821e/SQUASH_ENGINE_MASTER_VISION.md#L7346-L7348) | D05 direct Gen II místo trvalé Gen I user-career kompatibility; archivovat staré reference, zachovat společné pravidlo, unikátní testovací důkazy a recovery/Reader, dokud není prokázána nativní náhrada. Nezaměnit odklad legacy kompatibility s možností zahazovat novou Gen II historii (D07). |

[Draft #2256](https://github.com/Jasmetk0/squash-tour-beta/pull/2256) ověřen 23.12.: open/unmerged, a0f19c7eec16f34934017f5c7bae97e42838821e, base buuk. Samostatný dokument zachycuje explicitní novější rozhodnutí, ne důkaz sloučeného kódu. [§33](chapter_33.md) a [preambule](chapter_00.md) stejné workflow nepočítají znovu. Viz D05/D07 a [§3](chapter_03.md)/[§24](chapter_24.md) pro nativní runtime skutečnosti. Nativní create není hotové ordinary Admin jen díky existenci interního runneru.

**Doporučení auditora, ne rozhodnutí:** řídit zvlášť bezpečnou nativní náhradu každého unikátního Gen I kontraktu; historický artefakt/fixture evidovat se skutečným origin headem a možností čtení, ne udržovat paralelní sportovní autority. Neprovádět nic destruktivního v auditu.
