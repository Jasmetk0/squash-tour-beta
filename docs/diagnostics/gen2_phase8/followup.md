# Ověření Phase 8 po noční zkoušce

## Úplná zkouška 26 návrhů

[Průchod až do S2 W2 včetně přehrání bez kotvy](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49498740815/job/152383451892) uspěl nad přesným stromem `c2e71cd8385af04333ff938f872b80f5f4f79861` se všemi třemi opravami. Je to stejný strom jako v sadě 684 testů. [Strojově čitelný záznam](joint-season.json) obsahuje všech 67 průběžných otisků a počtů, nezávislé obnovy, měření, zkoušky poškození i výsledky obou otevření v Chromu. Přesná vstupní SHA jsou v [mapě včetně části after_2234](integration-map.json). Při závěrečné kontrole zůstaly všechny hlavy, základy a buuk shodné.

- Interní FAX v5 od předstartovních přihlášek, 1 000 hráčů, 80 edic. Po obnově i po migraci do L5 shodné vstupy. Ve W2 až W5 se shodlo všech 210 914 volání v režimu kontroly C++. Další týdny do W60 využily 3 172 292 volání volitelného zápisu. Tato druhá skupina volání již nepoužívala dvojí výpočet.
- Ve W61 výběr z 914 hráčů v Race, 3 432 přípustných výsledků, pravidlo Best 15, osm účastníků. Dva postupy za titul a šest z Race. Všechny čtyři srovnávací pokusy na menším stromu měly stejné otisky výsledku příkazu, účastníků a Race jako nová plná sestava.
- Po novém otevření skutečné uložené nominace zkouška odmítla všech 17 změněných kopií před přijetím losu. Společná kontrola dokladu zachytila 14 změn. Další tři otisky byly formálně přípustné a až porovnání s původním oznámením, Race a výběrem je odmítlo. Původní serializace, historie, integrita SQLite i souhlas s platným losem se ověřily po posledním pokusu.
- Potvrzeno všech 80 edic. Ve Finals se ve slotech 2, 4 a 6 odehrálo sedm zápasů s 382 výměnami. Osm příspěvků v hodnotě 5 600 bodů se poprvé zveřejnilo v S2 W1. Po dalším týdnu i obnově zůstal příslušný žebříček stejný.
- Obnova S2 W2, přehrání od migrace bez kotvy, kontrola integrity SQLite, další čisté otevření a porovnání s [referencí Phase 6](https://github.com/Jasmetk0/squash-tour-beta/blob/60c378bf209b559c3809a7a6c0225aba5ee52089/docs/diagnostics/gen2_phase6/reference.json). Shoda všech 23 nativních revizí, 337 položek včetně migrace a společného otisku 730 příkazů přes 336 navazujících revizí. Přehrání trvalo 2 720,31 s a maximální RSS bylo 1 590 168 KiB. Konečný kořen je `83f6dd771a44f23bc3eca9e6e71dcd4f8a2802af299002f231833e808826fda4`.

### Nezávislé obnovy

Při každé obnově se kontroloval vlastní manifest, uložená revize a kořen. Ve všech devíti případech se shodovaly ID a kořen také proti oběma nočním běhům. Všech osm souborů po migraci mělo shodný SHA-256. U předstartovní SQLite se liší otisk souboru při shodě revize a kořene. Všechny soubory kariéry zůstaly v dočasném prostoru pracovníka.

| Bod obnovy | Bajtů SQLite | Vytvoření, ověření a obnova v s |
| --- | ---: | ---: |
| Před startem | 145 711 104 | 20,51 |
| Začátek W2 | 15 933 440 | 16,14 |
| Po W13 | 126 754 816 | 28,57 |
| Po W26 | 248 299 520 | 44,78 |
| Po W39 | 371 290 112 | 63,14 |
| Po W52 | 495 222 784 | 79,51 |
| Před Finals | 569 511 936 | 84,71 |
| Po Finals | 571 351 040 | 117,69 |
| S2 W2 | 575 021 056 | 86,23 |

### Admin na všech 26 návrzích

Jeden průchod v Chromu na AMD EPYC 9V74, čtyři dostupné procesory a 15 983 MiB RAM. Měl zapnutý volitelný C++. [Párové vyhodnocení samotného #2230](w61.md) používá jiný stroj a jinou sestavu. Rozdíl mezi stroji nelze použít jako měření dopadu přidaných PR.

| Zážitek hráče | Naměřeno | Cíl |
| --- | ---: | ---: |
| První zobrazení po spuštění serveru | 16,402 s | ≤ 10 s |
| První dostupná akce | 16,617 s | ≤ 10 s |
| První aktivní GET | 1,112 s | < 1 s |
| Opakovaný aktivní GET | 1,043 s | < 1 s |
| Historický detail | 6,325 s | < 3 s |
| Čekání po Save a druhé ověření | 56,041 + 11,114 = 67,155 s | < 30 s |
| Úplné ověření po novém spuštění | 106,012 s | < 30 s |

Server byl připraven po 6,896 s. Preview zabralo 39,692 s, Execute s obnovením 20,149 s a Save s obnovením 0,434 s. Nová historie doběhla v původním limitu. Po spuštění nového procesu na uloženém výběru prošel los, všechny sloty, potvrzení, přechod a uložení S2 W1 se všemi 80 uzavřenými edicemi. První zobrazení po restartu trvalo 8,058 s. Nejvyšší pozorovaná RSS serveru s pracovníky byla 3,643 GB a společně s klientem 5,001 GB. Sdílené stránky se mohou v součtu opakovat.

### Další krok

Pro rozhodnutí vlastníka o integraci má nejvyšší prioritu posouzení stávajících nálezů CodeScene a kontrola zabezpečení buuk. Z hlediska výkonu má největší dopad první úplné ověření po restartu. V [samostatném měření](validator-trial.json) se dílčí změna validátorů nevyplatila. Příští párová zkouška má rozlišit čekání na uvolnění čtenářů, rozbalení a validaci událostí a přípravu jednoho detailu. Zachovat úplnou kontrolu původu, odmítnutí staré pozice a test po obnově. Stále chybí cílové PC s Windows a ostrá souhra dvou překrývajících se kalendářů FAX. Test S2 W2 zde ověřuje pokračování původní reference.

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

Stejných 14 variant se zkouší na obou místech. Obě místa přijala doklad s chybějícím či záporným potvrzením, jedničkou, textem, neúplným otiskem náhledu nebo cizím identifikátorem edice. Pouze druhá kontrola propustila i změnu ID příkazu, ID výsledku a opakovaný los. Samostatná opravená větev prošla 162 kontrolami včetně dalších zkoušek duplicity, týdne, publikace, Race a účastníků. Tato zkouška dokládá chování při záměně vstupu. Neprokazuje spontánní chybu uložené hry.

[Kontroly geometrie](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49498311226/job/152381980229) prošly včetně 80 zdrojových edic a 3 440 možných zápasů. V tomto testu se nehrál žádný zápas. [Kontrola migrace](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49498311333/job/152381979617) prošla s 11 a 24 případy.

[Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49498311302/job/152394282972) u #2234 dokončilo 5 451 testů s pěti přeskočenými a nulovým překryvem. SonarCloud pro rozdíl proti #2211 nehlásí nové problémy.

## Rozsah společné zkoušky

| Dočasný strom | Zkouška a výsledek | Co v něm chybí |
| --- | --- | --- |
| `ea84c73a` | [W61 a pořadí ABBA](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49491685286) s #2230 | #2232, #2234, #2195, #2197, #2203, #2209, #2215 |
| `2afae0fc` | [Windows Server 2022, Python 3.12](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49494707242/job/152369698438) s #2232. FAX 314 za 59,48 s, Admin a historie 117 za 119,90 s | #2234, #2195, #2197, #2203, #2209, #2215 |
| `24eda80c` | [25 návrhů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49496132054/job/152374513584) na Linuxu. 651 testů backendu za 304,22 s, 12 klienta a sestavení webu | #2234 |
| `c2e71cd8` | [26 návrhů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49498049776/job/152381068118) na Linuxu. 684 testů backendu za 293,17 s, 12 klienta a sestavení webu | Zahrnuje všechny návrhy v [mapě](integration-map.json) včetně části `after_2234` |

Přehled zahrnuje #2189. Nepřidává #2169 podruhé. Větve pro trvalé úložiště a Test Suite 2.2 zůstaly samostatné. Oba rozsáhlé běhy na Linuxu použily 45 souborů testů a měly po 1 210 varováních, mezi nimi původní signaturu SQLAlchemy PoolEvents.reset a serializaci Pydantic. Jde o výběr testů, bez závěru o zrychlení z rozdílu mezi pracovníky. Windows zde znamená řízené testy na serveru, bez měření na cílovém počítači. Žádné počty z různých řádků se nesčítají.
