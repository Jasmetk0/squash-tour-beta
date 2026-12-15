## Opakované čtení historie po Save

[#2230 nad #2204](https://github.com/Jasmetk0/squash-tour-beta/pull/2230) ponechává odmítnutí staré pozice. Jestliže během úplné paralelní kontroly proběhne jediný přímý Save a uzavřená historie zůstane stejná, může další požadavek jednou převzít kompaktní výsledky. Při novém čtení musí souhlasit vlastník, vazba na původní revizi, stav SQLite, oba adresáře a každé uložené tělo. Odpověď i aktuální body se sestavují znovu. Přerušený zápis, změněný soubor, změna dat, použití rozpracovaných podkladů, neúplný výstup a obnova v novém procesu tuto možnost vylučují. Žádné prodloužení limitu 120 s.

[45 cílených a 7 procesních testů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49491378865/job/152358634777) prošlo. Cílené testy zahrnují řízené výstupy pracovníků, fyzickou SQLite, zásah do dat, rollback, poruchy, zrušení čtení, chybějící i opakované výsledky. [11 kontrol adresáře a 24 případů interní migrace](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49491509420/job/152359072899) se s nimi částečně překrývá. [Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49491509347/job/152369964829) schválilo 5 407 testů s pěti přeskočenými a nulovým překryvem. SonarCloud prošel s připomínkou S9152 u `append_scope`. Po výjimce se nesmí obnovit důvěra v data. Ukončení sledování běžící kontroly zajišťuje vlastní blok `finally` v `observe`.

### Řízený W52 se skutečnými procesy

[Osm kopií stejného vstupu](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49496196971/job/152374735747) s 256 hráči, 18 uzavřenými edicemi a 37 událostmi. Po předání práce až třem procesům proběhlo potvrzení přihlášky a Save. Všech osm starých žádostí skončilo 409. Ani jednou se do běžné paměti výsledků neuložila stará odpověď. Po Save i po novém otevření souhlasily všechny kontrolované otisky včetně historie a odpovědi. Měření používá přímo funkce Adminu a SQLite bez přenosu přes síť. Pro každý režim jde o dva pokusy na stranu.

| Metrika | Vypnuto, ABBA | Vyžádaný C++, BAAB |
| --- | ---: | ---: |
| Druhá kontrola v s | 7,752 → 0,289 | 7,781 → 0,288 |
| První žádost až nová odpověď včetně Save a čekání v s | 15,638 → 8,275 | 15,603 → 7,926 |
| CPU hlavního procesu ve stejném intervalu v s | 0,095 → 0,360 | 0,095 → 0,360 |
| CPU včetně ukončených potomků v s | 45,612 → 23,711 | 45,614 → 22,566 |
| Špička RSS hlavního procesu před novým otevřením v KiB | 290 334 → 298 360 | 292 082 → 298 122 |
| Nejvyšší jednotlivá špička RSS potomka v KiB | 339 514 → 337 922 | 338 572 → 336 212 |
| Logické čtení v MB | 217,07 → 123,42 | 217,06 → 123,42 |
| Nová instance Adminu s úplným ověřením v s | 9,057 → 9,299 | 8,910 → 9,005 |

Přínosem je vynechání druhého výpočtu pracovníků. Hlavní proces musí znovu ověřit těla událostí. Po zavření Adminu je nutný nový úplný výpočet. Nová instance běžela ve stejném interpretu. Počet skutečných volání C++ zde neměříme a srovnání neobsahuje #2196. Samostatný vliv C++ z něj nelze vypočítat. Fyzické čtení 0 B ukazuje vliv mezipaměti systému. [Vzorky, I/O a dřívější pokus](admin-save.json) zachovávají také nezdařený vedlejší dotaz po prvních čtyřech pokusech.

[Další pokus s validací historických modelů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49493691883/job/152366302233) měl v jiném syntetickém vzorku W52 shodné výsledky, ale čas vzrostl o 0,39 % v Pythonu a o 0,83 % při zapnutém C++. Ochrany proti poškození zůstaly funkční. Tuto variantu nezařazujeme. [Včetně pořadí a negativních testů](validator-trial.json).

## Návaznost W1 a W2

[#2232 nad #2205](https://github.com/Jasmetk0/squash-tour-beta/pull/2232) vyžaduje jediný původní doklad W2, shodu odkazu na W1, potvrzení a stejná ID u příkazu i výsledku. U obou týdnů si lze ID nadále zvolit. Obě historické uzávěrky Main 009 a 010 používají společné ověření YW36 v původním pořadí. Doklady se kontrolují ze zdrojového seznamu a jeho akumulátoru.

[Původní verze a opravená větev](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49492977226/job/152363945944) zvládly platný případ. U původní verze v 23 z 31 testů poškození chybělo očekávané odmítnutí, včetně záměny odkazu na W1. V opravené samostatné sadě prošlo 262 případů. Ve společném dočasném stromu `2afae0fc52e398caf10390124756d5fb79249435` prošlo 314 kontrol. [Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49493077546/job/152379376706) dokončilo 5 404 testů s pěti přeskočenými a nulovým překryvem.

Ve stejném společném stromu prošel FAX s 1 000 hráči dvěma nezávislými obnovami a shodou 210 914 volání ve srovnávacím režimu do W5. Ve W8 souhlasilo prvních 40 položek včetně migrace. Přehrání od migrovaného počátku bez kotvy znovu sestavilo 85 příkazů přes 39 revizí. Následná kontrola databáze i otevření uspěly. [Pozice, prostředí a metriky](status.json) jsou v části `followup.entry.early_trial`.

### Kontrola odlišných otisků předstartovní SQLite

[Nové samostatné vytvoření dvou vstupů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49494571609/job/152369245741) na přesném #2189 porovnalo 112 tabulek, 28 řádků a všech 35 574 stránek v každém souboru. V obou případech odpovídalo všech pět revizí a každá obnova zachovala přesné bajty svého archivu. Lišilo se 27 stránek. V logických datech se lišily pouze čtyři časy vytvoření auditních událostí, pět časů vytvoření revizí a jeden čas poslední změny rozpracované pozice. Původní noční databáze se neuchovávaly. Příčinu jejich rozdílu už nelze prokázat.

## Potvrzení účastníků Finals

[#2234 nad #2211](https://github.com/Jasmetk0/squash-tour-beta/pull/2234) ověřuje doklad o výběru ve W61 na dvou místech. Stejná kontrola se použije při načtení výběru a před převzetím již oznámeného losu. Kontroluje celé potvrzení příkazu, přesný typ souhlasu, ID, akci, rozsah, datum a právě jeden los Finals. Kontrola oznámení z W60, zdroje, žebříčku Race, seznamu účastníků a kalendáře zůstává samostatná.

[Přímé porovnání s původním kódem](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49498049776/job/152381068118) použilo na obou stranách stejný opravený testovací vstup s úplným potvrzením. Řízený scénář používá skutečný výpočet výběru a losů. Historie, podklady pro vítěze a přechody jsou připravené testovací vstupy. Otisky platného dokladu, záznamu, publikace, Race a výběru byly stejné.

| Záměrně poškozené vstupy | Zkoušek | Přijato původně | Přijato po opravě |
| --- | ---: | ---: | ---: |
| Čtení výběru | 14 | 6 | 0 |
| Povolení již oznámeného losu | 14 | 9 | 0 |

Stejných 14 variant se zkouší na obou místech. Původní šestice byla společná. Chybějící potvrzení, záporná hodnota, jednička, text, neúplný otisk náhledu a cizí identifikátor edice. Pouze druhá kontrola propustila i změnu ID příkazu, ID výsledku a opakovaný los. Samostatná opravená větev prošla 162 kontrolami včetně dalších zkoušek duplicity, týdne, publikace, Race a účastníků. Tato zkouška dokládá chování při záměně vstupu. Neprokazuje spontánní chybu uložené hry.

[Kontroly geometrie](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49498311226/job/152381980229) prošly včetně 80 zdrojových edic a 3 440 možných zápasů. V tomto testu se nehrál žádný zápas. [Kontrola migrace](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49498311333/job/152381979617) prošla s 11 a 24 případy.

## Rozsah společné zkoušky

| Dočasný strom | Zkouška a výsledek | Co v něm chybí |
| --- | --- | --- |
| `ea84c73a` | [W61 a pořadí ABBA](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49491685286) s #2230 | #2232, #2234, #2195, #2197, #2203, #2209, #2215 |
| `2afae0fc` | [Windows Server 2022, Python 3.12](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49494707242/job/152369698438) s #2232. FAX 314 za 59,48 s, Admin a historie 117 za 119,90 s | #2234, #2195, #2197, #2203, #2209, #2215 |
| `24eda80c` | [25 návrhů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49496132054/job/152374513584) na Linuxu. 651 testů backendu za 304,22 s, 12 klienta a sestavení webu | #2234 |
| `c2e71cd8` | [26 návrhů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49498049776/job/152381068118) na Linuxu. 684 testů backendu za 293,17 s, 12 klienta a sestavení webu | Zahrnuje všechny návrhy v [mapě](integration-map.json) včetně části `after_2234` |

Přehled zahrnuje #2189. Nepřidává #2169 podruhé. Větve pro trvalé úložiště a Test Suite 2.2 zůstaly samostatné. Oba rozsáhlé běhy na Linuxu použily 45 souborů testů a měly po 1 210 varováních, mezi nimi původní signaturu SQLAlchemy PoolEvents.reset a serializaci Pydantic. Jde o výběr testů, bez závěru o zrychlení z rozdílu mezi pracovníky. Windows zde znamená řízené testy na serveru, bez měření na cílovém počítači. Žádné počty z různých řádků se nesčítají.

## Další zkoušky na FAXu

Běží [oddělená zkouška překryvu na W61](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49491685286) nad stromem s #2230 a [průchod se všemi 26 návrhy](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49498740815), který má zkontrolovat skutečně vytvořený doklad W61, nezávislou obnovu a přehrání od migrace. K tomuto snímku nemají konečný výsledek.
