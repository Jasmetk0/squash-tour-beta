# Pre-alpha · hlavní mechaniky a blokující problémy

23. 12. 2026 · pracovní přehled auditora, nikoli nové rozhodnutí nebo release sign-off. [Obsah auditu](README.md) · [zdroje a piny](source_registry.md).

| Mechanika | Co je doloženo | Co blokuje nebo zbývá doložit |
|---|---|---|
| Založení a konfigurace kariéry | Obecný prázdný Run, verze/draft, aplikace a uložení vybraných balíčků. C má nativní profilové založení. | Jednotný nativní průchod běžným Adminem s připravenou sezonou FAX 76, doplnění konfigurace a kompletní výběr balíčků bez paralelní autority. §4 / FIND-04-004. |
| FAX World Tour | C interní runner dokončil dvě sportovní sezony, 10 516 zápasů, kontrolu checkpointu, cold reopen a izolovaný Restore. [Přesný noční ledger](https://github.com/Jasmetk0/squash-tour-beta/blob/bb75d533845bf3863c2318c6d0d444701c3a9203/docs/coordination/GEN2_OVERNIGHT_RESULTS_2026_12_23.md#L64-L76). | Nepovažovat za ordinary Managed Admin play-through. 25 plných sportovních sezon, dostatečná startovní populace, finální FAX 75+Finals a dlouhá historie. |
| ATP 2000–26 | Referenční data se dají importovat a uložit v obecné cestě (V36/V37 §2). Samostatné KO testy 11+11 syntetických případů [#2258 proti #2388](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51190930757/job/158109481804). | 27 W52 sezon skutečně odehraných společným squashovým enginem, dvě sousední sezony jako mezikrok. Přesná schválení verze šablony + seznamu edic, výjimky pouze zvlášť, zrušené edice nehrát. Práva a distribuce nezávislá na sportovním schválení. FIND-04-007: kontrolovaný ATP reference zdroj výslovně vylučuje Slamy, společný hratelný průchod nedoložen. |
| Kalendář, entry, kvalifikace, los | C obsahuje date-review #2378 a Saved blocker #2377 na rozdíl od B. | §6 doložil chybu jednoletého labelu Earth v Entry Timing a source/effective clock nesoulad projekce po přesunu termínu; §13–15 navážou. ATP-specific seed pravidla podle schválené verze šablony, nikoli globální dvojnásobek. Přechody kvalifikace→MD, uzávěrky, náhrady, Finals a týdenní sloty včetně reálného Save/restartu. |
| Zápas a sportovní simulace | §1: jednotlivý zápas uložen na obou pinech; §11: 57 atributů uloženo. | Ztráta rozlišení dovedností v převodu, přenos fyzických rezerv, generační doplňování, autoritativní time/rally log a simulace typických i mimořádných výsledků. Kalibrace je samostatná etapa. |
| Ranking a historie | Historické read cesty a snapshoty mají dílčí důkazy §2; podrobný ranking audit ještě není. | Body, expiry a Best N pro správnou sezonní politiku, Q/MD vztah, konzistence po Restore/Replay i mezi sezonami. |
| Ukládání, Fork, determinismus, výkon | Předchozí izolované Save/Restore/Fork testy a noční C průchod. | P0 úplný no-anchor Replay dvousezonního C překročil 8 GiB guard (8 199,96 MiB sampled process tree); 23 selhání C non-long CI, 4 unikátní kandidátovi. Identita Fork, historie, recovery a znovu potvrzený head. |
| Packages | Obecný kopírovací kontrakt, lokální provenance a source identity. | §4/FIND-04-001: náhled neukáže unresolved po částečném výběru (reprodukováno B/C), FIND-04-003: edit zdroje nevytvoří novou verzi. Player Package schválen jako typ, chybí produktová správa; schéma otevřené. FIND-04-006: odvozená Category/Tournament ID se mění při přejmenování (B/C); nejde o prokázanou změnu uložené sportovní identity. |
| External release | Omezené interní FAX preview má oddělený datový scope. | Povinné clearance skutečného artefaktu, data a práva; nic nezveřejňovat ani neodstraňovat bez vlastníka. |

## Oddělený experiment, nikoli uzavřený blocker

[Draft #2391](https://github.com/Jasmetk0/squash-tour-beta/pull/2391), [report c91096ee](https://github.com/Jasmetk0/squash-tour-beta/blob/c91096ee9e8006509e3632a1b96f52d654376666/docs/testing/GEN2_LONG_CAREER_MEMORY_20261223.md): vysvětlení možného souběhu paměti simulation procesu a Replay, 682 byte-identických revizí na starším RNG do S2 W6, 5 817 → 2 741 MiB u samostatného procesu. Úplný dvousezonní Replay a další sezona v daném reportu nedoloženy; nejde o stejný process-tree benchmark ani o fix na C. Dvě hlavní nové optimalizace default-off. Audit nepřebírá výsledky oddělené větve jako integrovanou vlastnost.

## Co bych jako auditor dělal nejdřív

1. Integrační kandidát: opravovat či přesně vysvětlit odlišné červené testy a Replay/Restore/determinismus, se zachováním všech dat.
2. Jeden připravený FAX Run založený přes běžný Admin; provést celý lifecycle 76 edic, výsledky, ranking, restart, Restore a replay. Víc než samotný vnitřní runner.
3. Přenést mechaniky nativně přes jediný datový a sportovní kontrakt; až pak postupně odstranit závislosti Gen I. Nezdvojovat Package správu.
4. ATP mezikrok se schválenými daty a konkrétními verzovanými výjimkami; potom rozšířit na 27 sezon. Zvlášť měřit 25/50 sezon FAX.
5. Oddělit prokazatelnou hratelnost od kosmetiky, rozšířeného Vieweru, predikcí a dalších dlouhodobých cílů. Nevynechávat povinná sportovní pravidla.

Pořadí je doporučení, ne nové produktové rozhodnutí. Budoucí kapitoly doplní přesné štítky a ID; nynější přehled je nenahrazuje.
