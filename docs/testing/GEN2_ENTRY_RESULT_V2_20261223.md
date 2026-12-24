# Přihlášky bez opakovaného ukládání: formát `entry_portfolio_result.v2`

Experimentální prototyp z 23. 12. 2026, ve výchozím stavu vypnutý. Zadal Radim
23. 12. (12:32 Praha). Navazuje na [#2391](https://github.com/Jasmetk0/squash-tour-beta/pull/2391),
kde je popsáno, proč dnešní formát brání desítkám sezón
([měření](GEN2_LONG_CAREER_MEMORY_20261223.md)).

## Výsledek

- Každé rozhodnutí dnes ukládá všechny přihlášky od začátku kariéry. Nový formát
  ukládá jen turnaje, které ještě nebyly rozlosované.
- Historie je úplná. Konečný seznam každého turnaje zůstává celý v rozhodnutí,
  které použil jeho los. Test i měření z ní znovu složily celý původní seznam.
- **Sportovní chování se nemění.** Stejná kariéra v obou formátech má stejné
  přihlášky, čísla priorit, losy, zápasy, výsledky i žebříčky.
- Existující kariéry zůstávají v původním formátu. Nedají se přepnout.

## Čísla priorit a sportovní pořadí

| | Co to je | Kdo o tom rozhoduje |
|---|---|---|
| Sportovní pořadí v poli | Kdo se dostane do hlavní soutěže, kvalifikace a mezi náhradníky | Žebříček, u hráčů bez umístění pořadí rozhodovacího slotu a rozlosovací token (`TournamentEntryFieldResolver.entry_priority_key`) |
| Pořadí zájmu hráče | V jakém pořadí se jednomu hráči přidělují čísla | Skóre zájmu, při shodě identita turnaje |
| Číslo `priority` | Technický štítek přihlášky | Nejnižší volné číslo hráče |

Číslo `priority` v Portfoliu nečte žádný výběr do pole, los ani žebříček. Slouží
jen k zápisu. Závisí ale na historii: odehrané přihlášky svá čísla dál obsazují.
Kdyby je nový formát prostě zapomněl, čísla by začínala znovu od 1.

Proto se ukládají obsazená čísla každého hráče jako rozsahy, například `1–64`.
Čísla tak vycházejí přesně jako dnes a není co schvalovat. Rozsahy zabírají
53 kB po S1 i S2 a 61 kB ve třetí sezóně, protože se čísla zaplňují souvisle. Přesný původ
rozhodnutí se liší jen v otiscích (hash), které pojmenovávají celý vstup.

## Formát

Volba je pole `entry_result_format` v příkazu založení kariéry a v jejím světě,
stejně jako `weekly_rng`. Patří do identity kariéry, takže ji nejde změnit při
otevření, Restore ani Fork. U ostatních kariér se pole vůbec nezapíše.

| Pole výsledku v2 | Obsah |
|---|---|
| `applications` | Všechny přihlášky živých turnajů, i stažené |
| `closed` | Turnaje, které tímto rozhodnutím odešly ze seznamu: počet přihlášek a otisk jejich úplného seznamu |
| `occupied_priorities` | Obsazená čísla odešlých turnajů po hráčích, jako rozsahy |
| ostatní | Beze změny proti v1 |

**Kdy turnaj odejde.** Při prvním rozhodnutí po týdnu svého losu. Balíčky s kontrolou
kolizí (`concrete-same-venue-slots.v1`) ho drží až do týdne, kdy se hraje, protože
na kolize s ním ještě upozorňují.

**Kde je úplný seznam.** V posledním rozhodnutí před losem, tedy přesně v tom, ze
kterého los vznikl. Později se už nemění. Čtení je přísné oběma směry: kariéra v1
odmítne výsledek v2 a naopak.

**Kontrola při skládání.** Přehled všech seznamů čte úplný seznam z rozhodnutí před
losem a porovná ho s počtem a otiskem, které zapsalo pozdější rozhodnutí, jež turnaj
uzavřelo. Obě místa určuje schválený kalendář, ne údaje v záznamech. Chybějící, cizí,
přidaný nebo změněný důkaz čtení zastaví. Test to zkouší deseti úpravami.

**Zvažovaná alternativa.** Ukládat jen změněné přihlášky by ušetřilo i opakování
uvnitř živého okna (4 000 až 13 000 přihlášek). Každé čtení by ale skládalo řetěz
několika rozhodnutí. Živé okno neroste s délkou kariéry, tak jsem dal přednost
jednoduššímu čtení.

## Zapnutí

```
python -m beta_engine.experiment_gen2.internal create … --experimental-entry-result entry_portfolio_result.v2
python tools/bench_fax_v03_full_season.py … --experimental-entry-result entry_portfolio_result.v2
```

## Měření

Stejný stroj (cloud, 4 vCPU, 16 GB), 1 040 hráčů, seed 2030001. Obě kariéry mají pro
měření připnutou stejnou identitu a stejné přepínače z #2391. Čísla ve sloupcích S3 a
v tabulce otevření jsou z běhů spuštěných současně vedle sebe.

**Shoda.** Dvě celé FAX sezóny a 15 týdnů třetí: 1 369 příkazů, 179 losů, 692 slotů,
177 odešlých turnajů. Po zakrytí otisků je výsledek každého příkazu shodný. Za obě celé
sezóny jsou shodné i žebříčky (176), výsledky turnajů (152), stavy hráčů a zdraví (183)
a zápasové detaily ve vzorku každé čtvrté události (198 ze 790). Původní seznam 167 629 přihlášek jde z nového formátu
složit beze zbytku.

| Uložená rozhodnutí o přihláškách (komprimovaně) | v1 | v2 |
|---|---:|---:|
| Sezóna 1 | 117 MB | 32 MB |
| Sezóna 2 | 276 MB | 33 MB |
| Sezóna 3, prvních 15 týdnů | 119 MB | 13 MB |
| Celá databáze po 2 sezónách | 1 806 MB | 1 478 MB |

| Čas CPU, S3 W1–W15 | v1 | v2 |
|---|---:|---:|
| 15 rozhodnutí o přihláškách | 128,7 s | 26,6 s |
| 29 losů | 57,1 s | 16,5 s |
| 84 zápasových slotů | 311,2 s | 313,7 s |
| Všechny příkazy | 559 s | 417 s |
| Špička paměti procesu | 4 002 MiB | 3 396 MiB |

| Po dvou sezónách | v1 | v2 |
|---|---:|---:|
| Studené otevření | 156,9 s | 117,8 s |
| Restore | 231,3 s | 158,7 s |
| Přehled přihlášek v administraci (před přidáním kontroly otisků) | 45 s | 26 s |

Rozhodnutí v nové sezóně stojí stejně jako v první: 76 s CPU za S1 a 81 s za S2.
Ve v1 rostlo s každou sezónou.

**Tři celé sezóny** (změřeno na běžně založené kariéře v2 bez připnuté identity: 228 turnajů
včetně Finals, 15 774 zápasů). Od 14:33 běžel na stejném stroji i úplný Replay a během celé
simulace testy, časy jsou proto orientační.

| | S1 | S2 | S3 |
|---|---:|---:|---:|
| CPU všech příkazů | 1 436 s | 1 634 s | 1 482 s |
| z toho rozhodnutí o přihláškách | 75 s | 91 s | 72 s |
| z toho losy | 38 s | 50 s | 44 s |
| z toho zápasové sloty | 1 029 s | 1 143 s | 1 036 s |
| Databáze na konci | 763 MiB | 1 468 MiB | 2 178 MiB |

Čas sezóny s délkou kariéry neroste a databáze přibývá asi o 710 MiB za sezónu. Špička
paměti simulace byla 4 523 MiB.

**Po třech sezónách** (stejná kariéra, přepínače #2391 zapnuté, vedle běžel Replay): otevření
196 s, Restore 388 a 443 s, Fork hned. Restore tam a zpět i otevřený Fork mají stejné otisky.
Čas otevření a Restore roste dál kvůli Finals minulých sezón, které řeší jiná práce.

**Úplný Replay bez opory** té samé kariéry, vlastní strom procesů, limit 8 192 MiB:

| | Dvě sezóny, bez úsporných přepínačů | Tři sezóny, s přepínači #2391 |
|---|---:|---:|
| Shodné revize | 1 202 | 1 762 |
| Špička stromu procesů | 6 298 MiB | 3 501 MiB |
| Čas | 3 728 s | 5 498 s |

První sloupec je nezávislá reference: nic se nepoužívá znovu a každá revize se porovná s
uloženými bajty. Běžela na kopii pořízené po konci S2 s kódem `094a2e04`, třísezónní běh s
kódem `21005438`. Novější commity mění jen chování po selhání zápisu. Oba běhy sdílely stroj
s dalšími úlohami.

**Obsazená čísla na 50 sezón** (syntetická zátěž, `tools/measure_entry_priority_scaling.py`:
40 hráčů, 76 turnajů a 61 týdnů za sezónu, jen rozhodnutí o přihláškách). První verze
prototypu si rozsahy při každém rozhodnutí rozepsala na jednotlivá čísla. Teď se počítá
přímo s rozsahy. Výsledek posledního rozhodnutí každé z 50 sezón má v obou verzích stejný otisk.

| CPU za sezónu | S1 | S10 | S25 | S50 |
|---|---:|---:|---:|---:|
| Rozepsaná čísla | 1,2 s | 2,5 s | 3,9 s | 5,4 s |
| Rozsahy | 1,4 s | 1,5 s | 1,5 s | 1,7 s |

V padesáté sezóně je obsazeno 128 628 čísel ve 201 rozsazích (3,8 kB) a paměť procesu
zůstala na 45 MiB. Populace je tu ale stálá. V kariéře zůstávají i rozsahy hráčů, kteří
už skončili, takže tato část poroste s počtem hráčů v historii. Paměť tedy není konstantní.

**Odhad pro dlouhé kariéry** (dopočet ze tří sezón, neměřeno). Databáze v2 roste asi o 0,74 GB
za sezónu, tedy lineárně: kolem 7,5 GB po 10, 19 GB po 25 a 37 GB po 50 sezónách. Ve v1 je
odhad 14 GB po 10 a 63 GB po 25 sezónách.
Zbývající růst nesou zápasy.

## Ověření

- `tests/domain/test_entry_portfolio_result_v2.py`: 20 náhodných kariér s překryvy,
  stažením, návratem, zámky a zmrazenými poli. Živé přihlášky, čísla i změny jsou
  v každém rozhodnutí shodné s v1.
- `tests/api/test_gen2_entry_result_v2.py`: dvojče dvou sezón s Finals a dvojče
  s kolizemi turnajů, porovnané příkaz po příkazu; úplný Replay bez opory, studené
  otevření, Restore, Fork a návrat přes hranici, kde turnaj odešel; úplné veřejné
  seznamy.
- Oba soubory testů prošly na Windows, Linuxu x64 a Linuxu ARM, včetně nového spuštění
  procesu, Restore, Fork a úplného Replay malé kariéry. Matice bere přeskočený test jako chybu.
- Starší kariéra v původním formátu (FAX, 1 040 hráčů, konec přípravné sezóny, 67 revizí)
  s novým kódem: úplný Replay bez opory skončil na stejné revizi, Fork má stejný stav a
  Restore tam a zpět vrátil stejné otisky.
- Druhá starší kariéra v původním formátu uprostřed druhé sezóny (S2 W6) s novým kódem:
  Fork i Restore tam a zpět mají stejné otisky. Její úplný Replay jsem znovu nespouštěl.
- Ruční zámek a veřejná předpověď přihlášek mají stávající testy i ve variantě v2.

Nezávislá revize našla jednu chybu: u balíčků s kontrolou kolizí zmizela upozornění
na turnaj po losu, ale před odehráním. Je opravená a test na původním pravidle selže.
Balíčků FAX v0.3 se netýkala.
Druhá revize po koordinačních připomínkách porovnala kontrolu uzavřených seznamů na 1 500
náhodných kalendářích a počítání s rozsahy na 2 500 náhodných případech. Chybu nenašla.

## Omezení

- **Stejný seed neznamená stejnou simulaci.** Formát je součástí identity a některé sportovní
  náhody používají ID kariéry. Dvě běžně založené kariéry se stejným seedem a různým formátem
  se proto odehrají jinak, stejně jako dvě kariéry s jiným názvem. Shoda popsaná výše platí
  pro dvojice, kterým měření identitu připnulo.
- **Přehled v administraci** při každém zobrazení skládá seznamy všech turnajů od začátku
  kariéry. Roste s délkou kariéry v obou formátech, viz návrh níže.
- Druhá brzda dlouhých kariér, opakované ověřování minulých Finals při otevření, tím
  není vyřešená.
- Neověřeno: více než tři celé sezóny, celá FAX kariéra na Windows, nezávislé zopakování měření,
  převod existující kariéry (záměrně chybí).

## Návrh: stránkovaný přehled přihlášek v administraci

Provedeno na společném kandidátovi, výsledek a odchylky od návrhu: `GEN2_ADMIN_ENTRY_PAGES_20261223.md`.

**Problém.** `public_inspection` je součást každého čtení stavu turnaje. Pokaždé znovu
přečte rozhodnutí všech uzavřených turnajů, i když správce žádný z nich neprohlíží.

**Co stojí čas** (dvě sezóny ve v2, 90 915 vypsaných přihlášek, stroj zatížený dalším během):

| Čtení | Čas |
|---|---:|
| Celý přehled včetně ověření 177 uzavřených seznamů | 32–34 s |
| Totéž bez přihlášek, jen názvy a výsledky losů | 17,7 s |
| Jeden uzavřený turnaj, obě rozhodnutí i ověření otisku | 0,3–0,5 s |

Víc než polovinu tedy stojí samotné čtení záznamů všech losů. Stránkovat jen přihlášky by nestačilo.

**Rozdělení čtení.**

| Čtení | Obsah | Co načte |
|---|---|---|
| Stav kariéry (dnešní) | Jen turnaje s otevřenými přihláškami nebo čekající na los | Poslední rozhodnutí |
| `GET …/entry-lists?season=&after=&limit=` | Názvy, týden, počet přihlášek, výsledek losu | Losy a uzavírací rozhodnutí jen té stránky |
| `GET …/entry-lists/{edition}?after=&limit=` | Přihlášky jednoho turnaje | Dvě rozhodnutí: před losem a uzavírací |

- Stránka turnajů má nejvýš 50 řádků, stránka přihlášek 200. Kurzor je identita turnaje
  nebo hráče spolu s uloženou revizí. Po novém Save starý kurzor vrátí konflikt, takže
  se nesmíchají dvě revize.
- Celý seznam turnaje se vždy ověří proti počtu a otisku, až potom se z něj vyřízne stránka.
- Místo obou rozhodnutí určí kalendář (`_closed_list_commands`), takže čas nezávisí na délce kariéry.
- V původním formátu v1 čte detail jedno rozhodnutí před losem. To zůstává velké a otisk nemá,
  chrání ho podpis uložené revize jako dnes.
- Kontrola losů všech turnajů, kterou dnes přehled dělá navíc, zůstane při otevření a v auditu.

**Dopad na uživatele.** Seznamy odehraných turnajů by se načetly až po rozkliknutí. To je
změna API i obrazovky, takže patří do samostatného PR.
