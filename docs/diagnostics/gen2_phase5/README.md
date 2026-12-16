# Gen II · Phase 5 · bezpečné předání 14. 12. 2026

**Nový interní Run s Finals odehrál všech 80 edic a po restartu otevřel S2 W2.** Plný replay bez kotvy prošel. V samostatné původní historii W60 se aktivní údaje Adminu zobrazily přes HTTP za 7,87 s od startu serveru. Kompletní studený GET vyžaduje 110,62 s. Cíl 30 s zůstává otevřený.

Nic nebylo mergnuto. Integrační větev `buuk` zůstala na `e8fb488147ea606d6083334c53c3f381c972e970`. Rozhodnutí o merge patří Radimovi. Jde o výsledky interní pre-alpha. Prototyp čtení, plán Finals a oddělení seedů nejsou výchozí funkcionalitou. Splnění jedné sezony nepokrývá release gate ani požadavek na 25 sezon. Žádné zahájení Gen III.

## Rozhodnutí a pořadí integrace

[Ověření na všech stránkách GitHubu](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49300749713/job/151692081646) · [SHA, přesné workflow a kontroly](checks.json). Poslední sloupec znamená úspěch / podmíněné přeskočení / neúspěch / zrušení. Počty zahrnují i kontroly mimo Actions. Stav platí pro zaznamenané SHA a tehdejší základy.

| PR | Základ | HEAD | Režim | Kontroly |
|---|---|---|---|---|
| [#2183](https://github.com/Jasmetk0/squash-tour-beta/pull/2183) | buuk | `d1e69b0c134e0ed6404a05cb63a7ed8e5f36d7a3` | Ready | 29 / 4 / 0 / 0 |
| [#2178](https://github.com/Jasmetk0/squash-tour-beta/pull/2178) | buuk | `eec38a03a5da7c6d764979cfd44bcfb3007477e9` | Ready | 10 / 6 / 0 / 0 |
| [#2179](https://github.com/Jasmetk0/squash-tour-beta/pull/2179) | buuk | `2e894eb5c949fa9db20ac05cc29c8393f2fc035f` | Ready | 16 / 6 / 0 / 0 |
| [#2182](https://github.com/Jasmetk0/squash-tour-beta/pull/2182) | buuk | `b6e33a6ac5d0a6085847bcee2ed360119f617e1c` | Ready | 11 / 7 / 0 / 0 |
| [#2174](https://github.com/Jasmetk0/squash-tour-beta/pull/2174) | buuk | `6c25b8b53279f75753b8b87efe826b9e59451675` | Ready | 77 / 29 / 0 / 2 |
| [#2171](https://github.com/Jasmetk0/squash-tour-beta/pull/2171) | buuk | `2047d7b91530b10b4ef10f92072ae915ba5bf60c` | Ready | 91 / 4 / 0 / 0 |
| [#2185](https://github.com/Jasmetk0/squash-tour-beta/pull/2185) | buuk | `a98b396b29dc716fcf044d4eeb2d149cd28a0911` | Ready | 19 / 4 / 0 / 0 |
| [#2186](https://github.com/Jasmetk0/squash-tour-beta/pull/2186) | #2171 | `d409f68a1e9d6c643e99f835cceca9809ab11adb` | Ready | 63 / 4 / 0 / 0 |
| [#2187](https://github.com/Jasmetk0/squash-tour-beta/pull/2187) | #2183 | `f87a401d3c399ce05a7054649ca3984274cba6cf` | Ready | 18 / 4 / 0 / 0 |
| [#2169](https://github.com/Jasmetk0/squash-tour-beta/pull/2169) | buuk | `8a0cc886c5d286d510bee027394c9a8db3961bc4` | Draft | 32 / 43 / 1 / 0 |
| [#2184](https://github.com/Jasmetk0/squash-tour-beta/pull/2184) | buuk | `5c8df0689457e68bb11fd31630ee317cb44bfb07` | Draft | 18 / 4 / 0 / 0 |

- V souladu s [předáním fáze 4](../gen2_phase4/README.md) ponechat #2183 jako jedinou integraci #2168, #2180 a #2181. #2174 zahrnuje #2172 a dva zrušené běhy byly na stejném SHA nahrazeny úspěšnými. Nepřebírat #2169 jako společný merge. Obsahuje předky #2171, #2174 a #2182.
- Nejbližší nezávislá oprava #2185 vynucuje celočíselný rozsah let i při přímém volání služby. #2186 až po #2171, #2187 až po #2183. Po začlenění každého základu ověřit skutečný cíl, rozdíl a akceptace dalších PR. SonarCloud na #2185, #2186 i #2187 uspěl. Na dvou navazujících větvích chybí samostatný výsledek CodeScene. SonarCloud nad integrovaným buuk zatím nelze tvrdit.
- #2186 po Ready prošlo všech devět workflow včetně všech šesti dříve vynechaných akceptací. [Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49281261979/job/151645005953) potvrdila 5 119 úspěchů, 5 přeskočení a žádný překryv. [W52, W61 a W80](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49281261897) prošly na finálním SHA.
- #2169 zůstává zablokované CodeScene. [130 cílených kontrol](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49275892185/job/151605863098), [Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49276320862/job/151628670083) 5 268 úspěchů, 5 přeskočení, bez překryvu. Na šesti modulech byly rozděleny kontroly původu losu, uzávěrek a vazby přihlášek. U fax_opening_service 7,22 → 8,41. Stále 32 souborů pod 10. Další konkrétní místa jsou verify_root, _require_original_main a _edition. Neměnit pravidla ani potlačení.

## Odezva a rozsah historie

[Vyhodnocení W5–W60](v5-http.md) · [strojová data](v5-http.json) · [kontrakt, reprodukce a dlouhý test](active.md) · [pět syntetických sezon W52](scale.json).

| Běžná v5, 1 000 hráčů | Start v2 s | Aktivní od startu s | Podruhé s | Při kontrole celé historie s | Samostatný úplný GET s |
|---|---:|---:|---:|---:|---:|
| W5 | 7,52 | 8,17 | 0,61 | 1,28 | 12,26 |
| W13 | 7,52 | 8,17 | 0,59 | 1,45 | 28,45 |
| W60 | 7,27 | 7,87 | 0,57 | 1,10 | 110,62 |

Výchozí GET zůstává úplný. [Izolovaný prototyp](https://github.com/Jasmetk0/squash-tour-beta/tree/a0f5331e3fecbe768b374985bc1ca7b22e75b41e) `a0f5331e3fecbe768b374985bc1ca7b22e75b41e` na `work/phase5-active-projection-20261214` je vypnutý, dokud není výslovně povolen v interním Adminu. Vyšel z `c25435ea039ad49252b588aa253afbbfe8d2d9f0` a přenáší stejnou opravu Draftu jako #2186. Nenasazovat jako další souběžnou integrační větev. Na W5 a W13 bylo použito Preview skutečných přihlášek. Na původní W60 správně funguje blokace obyčejné Platinum 080. Časy měří API, bez vykreslení v prohlížeči. Tato měření předcházejí následným opravám souběhu a nepředstavují čas finálního HEAD ani nového Runu s Finals.

- [Ochrana otisků a Restore](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49273396167/job/151597204210) odmítá změny uvnitř zmrazených modelů. GC zůstává v HTTP procesu zapnutý. Limity CPU a paměti omezují počet procesů, při nedostatku se čte sériově. [19 kontrol na každé platformě](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49276549381) na ARM64 a Windows x64 před závěrečnou ochranou Draftu. Skutečné W5 při 1/2/4 CPU použilo 0/2/4 procesy čtečky. Po ukončení nezůstal žádný potomek.
- [Dva současné servery](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49280373242/job/151621330263) při stejném Saved HEAD reprodukovaly původní GET draftu 1 vedle skutečného draftu 2. Oprava odmítne zastaralé čtení i Save s 409. Novější draft lze uložit a po restartu načíst.
- [Dokončený prototyp](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49280915793/job/151623211306) má sedm úspěšných kontrol a samostatný Restore s replayem na odpovídajících zdrojích `f13834b76bce4e56244b206e718453a3a0f02218`. Zahrnuje změnu zdroje, zrušení požadavku, více klientů, úplnost živých edic a odmítnutí poškozené edice po restartu. Dílčí projekce neoznačuje nečtené důkazy za platné.
- U 32 syntetických hráčů počet edic 96 → 496 a čas do aktivního Adminu od startu 4,74 → 5,14 s. Celé čtení 10,18 → 49,58 s. Nezávislý replay všech pěti sezon ověřil 3 225 příkazů a 2 237 revizí. Po celou historii se stále ověřuje adresář otisků. Delší kariéry vyžadují další měření.

## Samostatný skutečný FAX s Finals

[Běh](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49275884700/job/151605836937) `a8b129234f449dd676c48413624edcc5b0e5580c` · [kontrola archivu](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49300873850/job/151692521973) · [koncový stav, revize a artefakty](fax.json) · [postup a podrobný manifest](https://github.com/Jasmetk0/squash-tour-beta/tree/978db16018a57aa2e3444e3ca9e67a9fddb245f6/docs/diagnostics/gen2_phase5).

Od vzniku Runu byl použit plán Finals. Dva samostatné začátky s předepsanými technickými ID reprodukovaly všech 23 nativních Saved revizí, účtenky deseti kroků a totožný kořen migrace. Fyzické SQLite se liší. Žádná autorita ani výsledek nebyly do staré v5 nebo v4 zpětně přidány.

- 001–079 potvrzeny. Oznámení ve W60. Race Best 15 pro 914 profesionálů, 3 432 příspěvků z 001–078. Edice 079 se dokončila ve W60 po rozhodné hranici. Přímá místa vítězů 003 a 004, šest hráčů z Race. Bez odstoupení, žádné skutečné nasazení náhradníka. [Izolované kontroly náhrad a autorit](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49274903201) jsou samostatné. Skutečná domácí příležitost ve W61 zde nenastala.
- W61, Finals 080, sedm zápasů v rozložení 4 + 2 + 1, 382 výměn. Osm přídělů 1 800 + 1 100 + 2 × 650 + 4 × 350 = 5 600. V S2 W1 správně zveřejněny. Celkem 80 edic, 3 396 zápasů a 3 476 přídělů. Doklad uvádí otisk výsledku, nikoli ID vítěze. [Kontrola ID nad privátní kopií](https://github.com/Jasmetk0/squash-tour-beta/blob/978db16018a57aa2e3444e3ca9e67a9fddb245f6/tools/check_phase5_fax_finish.py) nepředstavuje získání původní databáze.
- Po přechodu dokončena S2 W1, uloženo a nezávisle znovu otevřeno v S2 W2 s 1 000 hráči. Plný Python replay od migrace bez kotvy 730 příkazů, 336 revizí. Hlava `gen2-saved-e83b69f28d685a6480f531ba85ef219a`, kořen `83f6dd771a44f23bc3eca9e6e71dcd4f8a2802af299002f231833e808826fda4`. Velikost 575021056 B, SHA-256 `0d85b49fb5c846e9623b9bc99819935aaed454724041e9eba6c948665a130e84`. Závěrečný archiv 16757562164 obsahuje pouze doklady. Bez soukromé kopie vyžaduje obnovení celé simulace reprodukci podle manifestu.

## Rozhodnutí k seedům a výkonu

- Původní běžná v5 na `96a32369b056bb4a0153f1366cfa914774990e3a` prošla plným replayem 722 příkazů / 330 revizí, všemi dvanácti termíny GET i shodou šesti úplných odpovědí a databází. [Workflow](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49274888249/job/151602353985) je červené pouze na přísném srovnání s jiným archivem. W3 shoda, W4–W8 jiné otisky hráčů, W9–W13 také jiné počty výměn. Na totožných vstupech W3–W13 zůstává shoda Python/hybrid. Žádná výjimka v kontrolách.
- [Návrh oddělených otisků](https://github.com/Jasmetk0/squash-tour-beta/blob/a93496de0961380eb3feda3bbaef4d284027ec25/docs/diagnostics/gen2_phase5_seeds/proposal.md) a [zkoušky](https://github.com/Jasmetk0/squash-tour-beta/tree/a93496de0961380eb3feda3bbaef4d284027ec25/docs/diagnostics/gen2_phase5_seeds) samostatného vzniku, Forku, změny ID 004, změny seedu a negativních vstupů. Při shodných původních sportovních vstupech měl každý z nezávislých Runů jinou technickou identitu. Už na začátku měly 881 a 878 profesionálů. Prototyp se stálými sportovními identitami 879 v obou případech. Produkční seedy, původní replay a přísné kontroly neměnit bez souhlasu vlastníka.
- Zachovat [piny fází 2](../gen2_phase2/README.md) a [3](../gen2_phase3/README.md). [Jediný nový kandidát H](https://github.com/Jasmetk0/squash-tour-beta/tree/f39af00951eaa3d90cb893480f46b91e1400fbd1/docs/diagnostics/gen2_phase5_play) `ef2ee1b091c22e917c92f721ee6cf85a99685824` nad D `6c25b8b53279f75753b8b87efe826b9e59451675`. [DHHD](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49278732233/job/151615653668) potvrdilo shodu 110 příkazů, 118 zápasů, 78 Save i replaye. Méně náročná komprese velkých bloků zkrátila Save o 34,76 %, hraní o 1,71 %, celý průchod s restartem a replayem o 0,26 %. SQLite +24,78 %. Neintegrovat H, #2184, F, G, ranking ani #2176. Původní rekord ani cíl 2× se nově nepřeměřovaly.
- [FIFA, otisky, profil a kompletní CI](https://github.com/Jasmetk0/squash-tour-beta/tree/c261c3a42b252e336975ecf2411dd0ae0f2e30ab/docs/diagnostics/gen2_phase5). ABBA 149,577 → 32,659 s. Devět souborů i stdout shodných, cílené kontroly Linux 23 a Windows 11. Chyby mezi přejmenováními bezpečně vracejí původní sadu. Čtenáři při výměně potřebují koordinaci kvůli možné krátké nedostupnosti cesty. [Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49274636754) zachovala všech 5 106 původních výsledků, přibylo deset úspěšných testů. 5 111 úspěchů, 5 přeskočení a žádný překryv. 28:06 včetně čekání, 207,03 runner-minut, nejdelší shard 21:12. Cíl 20 minut nesplněn. [Profil forku](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49277271164/job/151610586795) naměřil 207,257 s na deset Save a 122,578 s na sedm čtení pozice. Na požadavek tři sestavení kalendáře, čtyři načtení balíčku a sedm úplných otisků.

## Nejbližší kroky

1. Radim rozhodne o pořadí začlenění. Přednost má #2171, potom #2186 po ověření proti skutečnému novému základu. Zachovat historii PR. Po integraci zkontrolovat SonarCloud na buuk.
2. Bez přepnutí výchozího API ověřit finální izolovaný Admin na nové historii s Finals. Změřit první obrazovku v prohlížeči, přípravu skutečné další operace v S2 a souběh s kontrolou kariéry. Připravit rozhodnutí o rozsahu dat a viditelnosti.
3. Pro další zrychlení kompletní historie nejdřív doložit návrh verzovaného důkazu nad jednotlivými segmenty s kontrolou změněných vstupů, odlišných pravidel, cizích dat a s invalidací při Restore. Zachovat možnost nezávislého replaye. Bez schválení neměnit důvěru ani sportovní pravidla. U #2169 pokračovat řešením výše uvedených konkrétních metod.

[Průběžné předání před replayem](https://github.com/Jasmetk0/squash-tour-beta/blob/eb16d5cd04056f0f49a72b3f0c2bb998a1b47f20/docs/diagnostics/gen2_phase5/README.md) uchovává časový průběh a odkazy na starší pokusy. Všechny dlouhé diagnostiky této fáze již skončily.