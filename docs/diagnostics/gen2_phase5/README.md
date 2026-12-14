# Gen II · Phase 5 · průběžné předání 14. 12. 2026

Druhý kontrolní bod v 12.42 SEČ. Navazuje na [fázi 4](../gen2_phase4/README.md) v `09ca94130c1b62c8a15c8bf37cff24ad4e9b02f5`. Pouze interní pre-alpha. O merge rozhoduje Radim. Žádné produkční přepnutí, změna historických oprávnění, seedů či prahů. Žádná akceptace sezony.

## Základ a integrace

Na začátku bloku je buuk `e8fb488147ea606d6083334c53c3f381c972e970`. #2183, #2178, #2179, #2182, #2174 a #2171 jsou otevřené. #2185 `a98b396b29dc716fcf044d4eeb2d149cd28a0911` nad buuk a #2186 `c25435ea039ad49252b588aa253afbbfe8d2d9f0` nad #2171 jsou v režimu Ready. Akceptace po opuštění Draftu je nutné ověřit na těchto SHA. Fast CI #2186 [49274574014](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49274574014). #2187 `f87a401d3c399ce05a7054649ca3984274cba6cf` je samostatný návrh exportu FIFA nad #2183, běží Fast CI 49274636754. #2169 zůstává Draft s nevyřešeným CodeScene. SonarCloud po integraci nelze potvrdit před mergem. #2184, F, G, ranking ani #2176 neintegrovat.

## Aktivní stav a historie

- #2186 kontroluje čerstvou serializaci vnořených hodnot při opakovaném užití otisku, omezuje čtečky podle prostředků a ponechává GC běžet v procesu HTTP. [Cílená větev](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49273396167/job/151597204210) `a38592391c53d618cf8491548da34ad4383f974a` má 20 úspěšných kontrol a jeden průchod Restore s nezávislým replayem pěti příkazů a sedmi revizí. V následné změně se oddělilo spouštění poolu od přípravy segmentů.
- Izolovaný [prototyp](https://github.com/Jasmetk0/squash-tour-beta/tree/5c94e72a1a720f387b70672001ebf90da2b1d155) `5c94e72a1a720f387b70672001ebf90da2b1d155` nad #2186 je jen pro vyhrazený lokální Admin s `SQUASH_GEN2_READ_V2=1`. Žádný Viewer ani nové zapisovací rozhraní. Od `/calendar-tour` dostupné `/v2/active`, `/v2/history`, `/v2/history/{index}`, `/v2/players/{player_id}/contributions` a `/v2/verified`. Kromě aktivního stavu vyžadují `snapshot`. Úplné důkazy edic nejsou plný replay. Při nepodporované lokalizaci je nutné nejprve ověřit vše. Výchozí GET zůstává úplný.
- [Stejný kód v malém testu](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49274471971/job/151600890220) `53c3233d43995eda4e1c76a4eb1cb07ee689d530` přes HTTP, SQLite, stránkování, příspěvky, čtyři čtenáře, Preview, Execute, Save, restart a poškození. Start 4,320 s, první aktivní 0,011 s. První pokus chybně porovnával čítač draftu před restartem s hodnotou po restartu. Nyní se porovnávají dva restarty ve všech polích.
- [Dlouhá diagnostika](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49274888249/job/151602353985) `96a32369b056bb4a0153f1366cfa914774990e3a` nad `1d1b07a27c4f72f5b48faa7dcd1bec251d1fc73a`. Stejné vstupy, ID a podmínky původní v5 s běžnou 080. Oddělit časy startu, aktivní odpovědi a celé historie, párovou shodu, plný replay a přísné porovnání s jiným archivem. Měřit i RSS potomků a skutečné procesy. První milník W5 je níže.

## Nová historie

Běží samostatný Run s Finals v původním plánu. První kontrola `b86e9b69d12bbc7db335913694a0ec272a1da66d` v [49273402885](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49273402885) připravuje ověřitelný manifest. Nikdy nezveřejňovat SQLite. Pro izolovaný návrh seedů běží 49273930562, `0448c4319a0ff84b079dc19bff790206c70e9b82`. Zachovat původní reference A–D, odlišit změnu technických vstupů a skutečnou regresi.

## Kontrola v 12.42 SEČ

[Ověřené výsledky W5 a kontroly přes všechny stránky](w5-and-checks.json), [ověřovací job](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49277870076/job/151612691094). ZIP 16747385476 ověřen vůči SHA-256. Na shodném v5 Saved HEAD s 1 000 hráči a 7 dokončenými edicemi je kontrolní součet všech polí úplného HTTP shodný. Starý úplný endpoint měří samostatný proces. Čísla níže jsou pro prototyp na `96a32369b056bb4a0153f1366cfa914774990e3a`, bez pozdější úpravy zámku.

| Povolená CPU | Procesů čtečky | Start s | Do aktivního stavu od startu s | Podruhé s | GET celé historie v2 s | Špička RSS stromu MiB |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0 | 7.522 | 8.198 | 0.635 | 36.959 | 1101.203 |
| 2 | 2 | 7.518 | 8.205 | 0.662 | 20.801 | 1692.234 |
| 4 | 4 | 7.519 | 8.168 | 0.614 | 11.951 | 3009.648 |

Běžný úplný GET 12,256 s. První detail 8,585 s, podruhé 0,0013 s. Katalog 0,033 s. Preview přihlášek 2,064 s. Všechny tři stromy po ukončení bez potomků. Součet VmRSS vzorkovaný po 80 ms může sdílené stránky počítat vícekrát a krátkou špičku minout. Čtyřjádrová zkouška navíc zahrnuje dvě souběžná úplná čtení, kontrolu Preview a příspěvků. Výsledek nelze extrapolovat na W60.

- Prototyp pokračuje na `7726327f9ccd726ba49453db12c5f67ef3e5a10f` nad předchozím commitem. Jeden zámek pro úplné čtení obou cest. [7 kontrol](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49276812029/job/151608993064) včetně souběžných požadavků, přerušení a změny zdroje. Následuje ověření přesunu prvního detailu mimo HTTP vlákno.
- #2186 má [19/19 na ARM64 i 19/19 na Windows](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49276549381) na diagnostickém potomkovi `c4e44816da56f14f4d4fc49e5af398b8f4d7a879`. Zrušenou kontrolu geometrie 151601243041 nahradila úspěšná 151601667091 na stejném SHA. #2185 je Ready, 19 úspěšných a 4 nepoužitelné přeskočené kontroly. SonarCloud na obou PR uspěl, na buuk po integraci dosud neověřen.
- #2169 `8a0cc886c5d286d510bee027394c9a8db3961bc4` prošlo 130 cílenými kontrolami v [49275892185](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49275892185). CodeScene hlásí stále 32 souborů pod 10. U fax_opening_service 7,22 → 8,41. Zbývají zejména verify_root, _require_original_main a _edition. Nové zdroje ani prahy nemaskovat.
- [Nový FAX](https://github.com/Jasmetk0/squash-tour-beta/blob/c140813f8a2deb0ab61f15d8660ca5f58fd52c59/docs/diagnostics/gen2_phase5/fax_finals.md) v prvním průchodu W1 dokončena, W2 otevřena. Název artefaktu w5 nezaručuje W5. Zastavila ho kontrola n-tice proti seznamu v diagnostice. Opravený běh [49275884700](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49275884700) na `a8b129234f449dd676c48413624edcc5b0e5580c`.
- [Zkouška sportovní a technické identity](https://github.com/Jasmetk0/squash-tour-beta/tree/a93496de0961380eb3feda3bbaef4d284027ec25/docs/diagnostics/gen2_phase5_seeds) včetně nezávislých Runů a Forku. 49273930562 a 49274691014. Zachovat původní algoritmus. Jediný nový experiment H porovnává úroveň komprese velkých bloků, 49277701494. U FIFA se čeká na celou Fast CI.
- [Pět syntetických sezon W52](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49275791326) na `5a4348ffda33cf6e53fcf01a88210ca33384ee76` je v běhu. První diagnostický pokus po migraci postrádal dvě explicitní volby pro původní měřicí skript.

Další bod po měření W13, kontrole delších testů a ověření stavu nového FAX.