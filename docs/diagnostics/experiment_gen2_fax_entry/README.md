# Gen II-L5 a přihlášky podle posledních výsledků

**EXPERIMENT — DO NOT MERGE** nad [#2096](https://github.com/Jasmetk0/squash-tour-beta/pull/2096)
na `77ea3b7d5ae828e5d92f04505ee96d4d04e3b2db`. Samostatný interní test
[§15.1 a §31.41](../../../SQUASH_ENGINE_MASTER_VISION.md). Výchozí chování, pravidla,
formát Saved a původní balíčky zůstávají beze změny. Výsledek se nevztahuje
na integraci do `buuk` ani na schválení experimentálních kontraktů.

## Co ověřuje původní počet zápasů

Radim předal souhrn samostatného běhu s připravenými losy na tomto commitu.
Uvádí 1 040 hráčů, 61 týdnů, 80 turnajů, 3 440 zápasů, 182 741 výměn,
608 Save a 668 přehrávaných kroků. Čas simulace 58 min 52,95 s a přípravy
65 min 51,49 s dává dohromady 2 h 4 min 44,44 s. Původní SQLite, CSV,
archivy a otisky nebyly součástí tohoto ověření. Z těchto čísel nelze
potvrdit ani vyvrátit provedení Season Transition.

Počet zápasů lze nezávisle zkontrolovat ze šablon. Při plném obsazení
a bez skrečí stojí postup čtyř hráčů z kvalifikace `Q − 4` zápasů.
Hlavní soutěž má `Main − 1` zápasů. Volný postup zápas nevytvoří.
Počet bodových řádků počítá postupující z Q právě jednou.

| Varianta | Q | Main | Zápasy | Řádky hráč × turnaj |
| --- | ---: | ---: | ---: | ---: |
| 1 Gold | 12 | 23 | 35 | 36 |
| 1 Platinum | 20 | 31 | 51 | 52 |
| 40 Gold a 40 Platinum | 1 280 | 2 160 | 3 440 | 3 520 |
| 40 Gold, 39 Platinum a Finals pro 8 hráčů | 1 260 | 2 136 | 3 396 | 3 476 |

Poslední řádek je výpočet pro [volitelný plán #2084](https://github.com/Jasmetk0/squash-tour-beta/blob/93cf1df39367698039c2abce27f6866e83771097/docs/PRE_ALPHA_FAX_REFERENCE_FINALS.md).
Nahrazuje Platinum 080 v týdnu 61. Oba kalendáře mají 80 edic.
Záměna by zakryla rozdíl 44 zápasů. Race, Finals ani první publikace další
sezony se tímto během neověřují.

## Spuštění na Linuxu

Z kořene repozitáře s CPythonem 3.11 a závislostmi z
[`fast-ci-linux.lock.txt`](../../../.github/requirements/fast-ci-linux.lock.txt) spusť

```sh
python -m pytest -vs --maxfail=1 --durations=5 tests/experiment_gen2/test_g2_fax_entry.py
```

Výchozí velikost je 144 hráčů, druhou velikost zvolíš předřazením
`FAX_ENTRY_POPULATION=1040` před příkaz. Pro obě velikosti je počet
přihlášek i zápasů stejný. Test používá vlastní dočasný adresář pytestu. Čte lokální šablony.
Dočasný registr kategorií kopíruje [testovací body #2075](https://github.com/Jasmetk0/squash-tour-beta/blob/066b4fc8d2db2b38aff9bba29b23957d528ea8b6/tests/api/fax_reference_points.py).
Čtvrtý klíč Gold neznamená odehrané kolo. Řídicí test nastaví samostatné
procesy, deterministické pořadí a režim D s K-27, sdílením rankingu,
kompaktním vstupem a čtyřmi workery s JSON. Všechny výsledky paralelních
zápasů porovná s přímým sériovým výpočtem. Celou historii po migraci pak
přehraje bez poolu a bez dřívější ověřovací kotvy. Tento režim provádí práci
navíc a jeho čas se nehodí k porovnání rychlosti s původním během.

## Dvě úrovně důkazu

**Uložená Tour Gen II.** HTTP/SQLite připraví sezonu 2000/01 s 61 týdny
a začátkem v YW37. Migrace ve W2 přenese dvě oznámení naplánovaná pro W3,
žádné přihlášky ani losy. Poté přichází skutečné Preview, potvrzené Execute,
Save, přechody, zavření a nové procesy. Test zadává přihlášky ručně.
Nehodnotí motivaci AI, automatická rozhodnutí Turn Pro ani jejich kalibraci.

| Týden | Zkouška v L5 | Odehráno při úspěchu |
| --- | --- | ---: |
| 4 | Dvě čtyřky mimo pozdější skupiny | 6 |
| 6 | Šestnáct osmiček pro 128 dalších hráčů | 112 |
| 7 | V každé skupině 8 zájemců o 4 místa, od nejhůře postaveného | 6 |
| 8 | V každé skupině 64 zájemců o 8 míst podle nové publikace | 14 |

Přijetí a pořadí pod čarou se porovnávají přímo s čísly pořadí
z publikace L5. Nový výsledek musí změnit alespoň jedno přijetí v obou
skupinách. Žádné jméno vítěze není předem vybrané. Po W8 se stejná
historie otevírá ve W13, kde už W7 a W8 nejsou v živém okně.
Kontrola porovnává příslušné otisky i schválené a skutečně dohrané losy.

**Samostatný výpočet Gold 017 a Platinum 018.** Používá stejné dvě
nepřekrývající se skupiny a publikace z tohoto Runu. Zkouší
[časování #2124](https://github.com/Jasmetk0/squash-tour-beta/blob/ad8646d6a514fba8e4071a9394a18d8e495c7828/docs/FAX_REGULAR_ENTRY_SCHEDULE.md)
pro hru ve W13. Ve W7 se ověří podklad 63 žádostí Main na edici.
Ve W8 se přidá nejvýše postavený hráč každé skupiny pouze do Q.
Přihlášky z Main pokračují i pod čarou, nikdo nežádá dvakrát.
Dvě testovací WC dostanou první dva pod čarou Q. Obě části losu mají
pořadí z W7. Změna pořadí doručení žádostí musí dát shodné pole.
Záměna W7 za W8 musí změnit konkrétní přijetí a kombinaci původního
pole s cizí publikací musí validace vstupů losu odmítnout.

Ověřený otisk pole se porovnává s podkladem pro los ve W12 a znovu
po restartu ve W13. V oddělené paměti se ze zdravotního a sportovního
stavu W13 a z reálného pořadí hráčů sestaví vstupy do MatchEngine.
Test kontroluje postup vítězů Q, vynechání BYE, jednotlivé výměny přes
otisk celého záznamu, bodové řádky a součet Q a Main u postupujících.
Výpočet se zopakuje v novém procesu s opačným pořadím zpracování uvnitř
stejné dávky. Zdroj losu má výslovně testovací identitu `diagnostic-only-…`.
Těchto 86 zápasů nevstupuje do výše uvedených 138 zápasů ani do
přehrání L5. V Runu nevzniká oficiální publikace bodů za W13.

**Vliv výsledků W13 na další přijetí.** Kontrolní výpočet W14 používá
kompletní historii životního cyklu včetně uzavřených týdnů a skutečný
náhled Week Transition. Musí souhlasit otisk žebříčku i důkaz jeho původu.
Druhý výpočet přidává 88 zkušebních výsledků na základě skutečně spočtených
zápasů. Test s Best 15 ověří rozdíl bodů všech hráčů, včetně nulové změny
u nezúčastněných. Ve W14 porovnává přímá místa u 026 a 027 pro W20 se
stejnými žadateli. Je to izolovaná zkouška dopadu bodů. Vývoj hráčů
zůstává v obou výpočtech stejný. Test W14 neotevře a ani jednu verzi
žebříčku nepublikuje.

## Kontrola bodů při volném postupu

Pouhé sečtení hodnot fyzických kol by dalo 6 760 bodů u Gold a 13 266
u Platinum. Podle Masteru §§15.4 a 18.1 získá hráč, který po BYE prohraje
první skutečný zápas, hodnotu prvního kola dané části pavouku.
Test znovu prochází uzly každého pavouku a skutečné vítěze. Počítadlo
výher začíná zvlášť pro každou sekci Q a pro Main. V této ukázce se
všechny skutečné zápasy odehrají. W/O se tím netestuje.

| První prohra po BYE | Hodnota fyzického kola | Připsáno | Rozdíl |
| --- | ---: | ---: | ---: |
| Gold, druhé kolo Main | 150 | 80 | 70 |
| Platinum, semifinále sekce Q | 18 | 9 | 9 |

Kontrola porovnává řádky jednotlivých hráčů, body postupujících z Q
a celkový přírůstek v kandidátovi W14. Výstup `bye_adjustments` jmenuje
příslušné hráče, zápasy, fyzické kolo a skutečnou bodovou hodnotu.
Počet těchto proher závisí na výsledcích. Rozdíl od 20 026 proto není pevný.

## Srovnání s předchozími běhy

[Kontrolní běh W14](w14-before-bye-check.json) na
[`5746705e`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49004612383)
předcházel doplnění nezávislého přepočtu po hráčích.
Při 144 hráčích získalo 88 účastníků 19 658 bodů.
V kontrolním výpočtu W20 se změnilo 6 přímých míst u 026 a 7 u 027.
Při 1 040 hráčích vyšlo 19 798 bodů a 5 změn v každé edici.
Zájemce pro první malé turnaje vybírá test z aktivních hráčů podle ID.
Nejde o reprezentativní vzorek zemí ani o model poptávky.

### Kontrolní běh před přidáním W14

[Protokol 144 hráčů](pilot-144.json) je výběr čtyř řádků JSON z
[běhu 94fceb4c](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49003924134/job/150726897820).
Na tomto SHA bylo přehráno 129 příkazů v 85 revizích. V každé osmičce
se díky W7 změnil jeden přijatý hráč. Prohození W7 za W8 při rozhodování
o W13 by změnilo 3 přímá místa v Gold a 4 v Platinum. Bylo zaznamenáno
1 987 a 2 721 výměn. Zkouška s opačným pořadím dala shodné otisky.
Výsledky dalších běhů jsou vždy vázané na jejich vlastní SHA a velikost
populace v protokolu GitHub Actions.

## Kde končí přenositelnost

- [Produkční create-edition](../../../src/beta_engine/application/calendar_tour_service.py)
  pro běžný pavouk v2 podporuje bodovanou hlavní soutěž 4/8.
- [Gen II-L2](../../../src/beta_engine/experiment_gen2/runtime_l2.py)
  odmítne v Preview příkaz `adopt-saved-draw` už podle typu příkazu.
  L5 přebírá tuto cestu. Test ověří obě odmítnutí beze změny revize,
  stavu Tour, checkpointu a verze pracovní kopie. Neověřuje přijetí
  platné autority v4.
- [Převzetí v4](../../../src/beta_engine/application/native_canonical_draw_adoption.py)
  čte z autentické uložené revize a na této základně vyžaduje budoucí
  oznámení. Kalendář osmdesáti edic s doplněnými body dál postrádá
  `native_announcement_week`. U příkladu W13 patří oznámení do W5,
  tedy před W7 a W12. Zpětné dopsání do již rozehraného Runu by změnilo
  historii znalostí hráčů.

Další integrační zkouška má převzít jediný skutečně uložený a již
oznámený los z nativního procesu, ověřit vazbu na Run, větev, revizi,
přihlášky a původní publikaci a uchovat ji pro přehrání po restartu.
Využít sdílený vývoj živého Entry. Diagnostické podklady nelze vydávat
za uloženou autoritu.
