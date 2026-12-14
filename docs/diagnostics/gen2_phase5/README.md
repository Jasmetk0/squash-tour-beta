# Gen II · Phase 5 · průběžné předání 14. 12. 2026

První kontrolní bod v 12.24 SEČ. Navazuje na [fázi 4](../gen2_phase4/README.md) v `09ca94130c1b62c8a15c8bf37cff24ad4e9b02f5`. Pouze interní pre-alpha. O merge rozhoduje Radim. Žádné produkční přepnutí, změna historických oprávnění, seedů či prahů. Žádná akceptace sezony.

## Základ a integrace

Na začátku bloku je buuk `e8fb488147ea606d6083334c53c3f381c972e970`. #2183, #2178, #2179, #2182, #2174 a #2171 jsou otevřené. #2185 `a98b396b29dc716fcf044d4eeb2d149cd28a0911` nad buuk a #2186 `c25435ea039ad49252b588aa253afbbfe8d2d9f0` nad #2171 jsou v režimu Ready. Akceptace po opuštění Draftu je nutné ověřit na těchto SHA. Fast CI #2186 [49274574014](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49274574014). #2187 `f87a401d3c399ce05a7054649ca3984274cba6cf` je samostatný návrh exportu FIFA nad #2183, běží Fast CI 49274636754. #2169 zůstává Draft s nevyřešeným CodeScene. SonarCloud po integraci nelze potvrdit před mergem. #2184, F, G, ranking ani #2176 neintegrovat.

## Aktivní stav a historie

- #2186 kontroluje čerstvou serializaci vnořených hodnot při opakovaném užití otisku, omezuje čtečky podle prostředků a ponechává GC běžet v procesu HTTP. [Cílená větev](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49273396167/job/151597204210) `a38592391c53d618cf8491548da34ad4383f974a` má 20 úspěšných kontrol a jeden průchod Restore s nezávislým replayem pěti příkazů a sedmi revizí. V následné změně se oddělilo spouštění poolu od přípravy segmentů.
- Izolovaný [prototyp](https://github.com/Jasmetk0/squash-tour-beta/tree/5c94e72a1a720f387b70672001ebf90da2b1d155) `5c94e72a1a720f387b70672001ebf90da2b1d155` nad #2186 je jen pro vyhrazený lokální Admin s `SQUASH_GEN2_READ_V2=1`. Žádný Viewer ani nové zapisovací rozhraní. Od `/calendar-tour` dostupné `/v2/active`, `/v2/history`, `/v2/history/{index}`, `/v2/players/{player_id}/contributions` a `/v2/verified`. Kromě aktivního stavu vyžadují `snapshot`. Úplné důkazy edic nejsou plný replay. Při nepodporované lokalizaci je nutné nejprve ověřit vše. Výchozí GET zůstává úplný.
- [Stejný kód v malém testu](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49274471971/job/151600890220) `53c3233d43995eda4e1c76a4eb1cb07ee689d530` přes HTTP, SQLite, stránkování, příspěvky, čtyři čtenáře, Preview, Execute, Save, restart a poškození. Start 4,320 s, první aktivní 0,011 s. První pokus chybně porovnával čítač draftu před restartem s hodnotou po restartu. Nyní se porovnávají dva restarty ve všech polích.
- [Dlouhá diagnostika](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49274888249/job/151602353985) `96a32369b056bb4a0153f1366cfa914774990e3a` nad `1d1b07a27c4f72f5b48faa7dcd1bec251d1fc73a`. Stejné vstupy, ID a podmínky původní v5 s běžnou 080. Oddělit časy startu, aktivní odpovědi a celé historie, párovou shodu, plný replay a přísné porovnání s jiným archivem. Měřit i RSS potomků a skutečné procesy. Zatím bez výsledku.

## Nová historie

Běží samostatný Run s Finals v původním plánu. První kontrola `b86e9b69d12bbc7db335913694a0ec272a1da66d` v [49273402885](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49273402885) připravuje ověřitelný manifest. Nikdy nezveřejňovat SQLite. Pro izolovaný návrh seedů běží 49273930562, `0448c4319a0ff84b079dc19bff790206c70e9b82`. Zachovat původní reference A–D, odlišit změnu technických vstupů a skutečnou regresi.

Další kontrola po cílených akceptacích. Souběžně prověřit více sezon a CodeScene, u nového FAX uzavřít skutečné milníky a evidovat limity.