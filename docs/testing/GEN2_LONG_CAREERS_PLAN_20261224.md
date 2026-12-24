# Dva dlouhé testy: 25 a 20 sezón

**Připraveno a vyzkoušeno, dlouhé testy nespuštěny.** Radim oba testy schválil 24. prosince a chce je pustit v noci na stabilní verzi #2412.

## Co poběží

Workflow `.github/workflows/gen2-long-careers.yml`, dva souběžné běhy na samostatných strojích GitHubu.
Kariéra je stejná jako v [desetisezónním testu](GEN2_JOINT_TEN_SEASONS_20261224.md): FAX v0.3, 1 040 hráčů, seed 2030001,
61 týdnů a 76 turnajů na sezónu, přihlášky v2, `logical-week.v2`, Python 3.12.10, navržený profil (`PROFILE`).

| Běh | Obsah | Odhad |
|---|---|---:|
| A | 25 sezón v jednom procesu bez přerušení | 5,1 h |
| B | 20 sezón, potom Cold Reopen, Audit, Restore před poslední Finals a dohrání sezóny v novém procesu | 5,3 h |
| Porovnání | A proti B a oba proti deseti sezónám | minuty |

Odhady vycházejí z naměřených deseti sezón. Po dvanácti a více sezónách zatím nic naměřeno není.

## Spuštění

Na větev `claude/project-thread-4d5cx1-long-runs` se pushne změněný soubor `.github/gen2-long-careers.json`
(teď obsahuje krátkou zkoušku):

```json
{"sha": "<celé SHA stabilní verze>",
 "A": {"seasons": 25, "play_minutes": 345},
 "B": {"seasons": 20, "play_minutes": 276, "check": true}}
```

Nic jiného běh nespustí. Měří se přesně commit `sha`; z této větve se do něj přidá jen měřicí nástroj.

## Pojistky

| Riziko | Co se stane |
|---|---|
| Šestihodinový limit GitHubu | Další sezóna nezačne, pokud by se nevešla do `play_minutes`. Kariéra skončí na uloženém stavu a běh je **neúplný** (červený), B má dál čas na kontrolu. |
| Výpadek stroje nebo limitu | Výsledky odcházejí ze stroje po 1., 5., 10., 15. a 20. sezóně a na konci. Chybí-li poslední odeslání, porovnání použije dřívější a oznámí to. |
| Místo na disku | Před každou sezónou se ověří místo na dvě další, u B i na kopii databáze. V desetisezónním běhu bylo volných 101 GB před úklidem, 25 sezón potřebuje odhadem 19 GB, B s kopií 31 GB. |
| Paměť | Strom procesů nad 8 GiB se zastaví, výsledky dokončených sezón zůstanou. |
| Úplná shoda ve skupině Finals | Nástroj nic nerozhodne. Zastaví se na uloženém stavu a zapíše `admin_decision_required`, turnaj, skupinu a počet hráčů (Master 15.14). Pozná ji jen podle blokace `group_tie_resolution_required`; každá jiná chyba zůstává chybou. |

Databáze zůstává jen na stroji a po běhu zmizí, protože repozitář je veřejný. Po zastavení na shodě tedy nejde
pokračovat ze stejného souboru: po Radimově rozhodnutí by se kariéra odehrála znovu.

## Co se zaznamená po každé sezóně

- čas, CPU hlavního procesu a pomocníků, časy podle druhu příkazu, nejdelší příkaz,
- paměť hlavního procesu a celého stromu, SQLite, WAL, počty a velikost záznamů v tabulkách, volné místo,
- HEAD root a otisk každého týdenního žebříčku (pořadí hráčů, body, započtené turnaje),
- jen diagnosticky: aktivní, ukončení a profesionální hráči, noví profesionálové, rozložení věku, průměrný věk všech,
  profesionálů a první stovky, počet hráčů s body. Engine tyto hodnoty nečte a nic se podle nich neladí,
- skutečná aktivita: odehrané zápasy, hráči, kteří opravdu hráli, losy, místa v nich a volné losy (bye), turnaje bez losu
  pro málo přihlášek (skupinový los Finals se do losů nepočítá, jeho zápasy ano); z toho čas na 1 000 zápasů a na 100 příkazů a přírůstek databáze na zápas.

## Kdy je výsledek v pořádku

1. HEAD root i týdenní žebříčky společných sezón A a B jsou stejné.
2. HEAD root po sezónách 1 až 10 je stejný jako v desetisezónním běhu
   (`GEN2_JOINT_TEN_SEASONS_HEADS_20261224.json`).
3. Audit projde a obnovené komponenty jsou stejné jako jejich zdroj.
4. Kariéra dohraná po Restore má do konce sezóny stejné týdenní žebříčky i populaci jako původní.
5. Strom procesů nepřekročí 8 GiB.

Závěrečné porovnání dá jeden ze tří výsledků:

| Výsledek | Kdy | Barva |
|---|---|---|
| COMPLETE | A dohrálo 25 a B 20 sezón, všech 20 společných se shoduje a kontrola B prošla | zelená |
| INCOMPLETE | zastavení pro čas, disk nebo rozhodnutí Admina, chybějící sezóna, kontrola nebo odeslání; vypíše se ověřený začátek | červená |
| DIFFERENT | jakýkoli rozdíl mezi běhy, proti desetisezónnímu testu nebo po Restore | červená |

## Populace testovací kariéry stárne

Do této kariéry nepřicházejí noví hráči. `native_creation.py` k ní nezakládá zdroj budoucích patnáctiletých
a místní zkouška to potvrdila: po první sezóně eviduje stejných 1 040 hráčů, jen 1 022 aktivních.
Hráči končí ve 46 letech. Z věků po první sezóně vychází tento počet aktivních (**výpočet, ne měření**):

| Po sezóně | 1 | 5 | 10 | 15 | 20 | 25 |
|---|---:|---:|---:|---:|---:|---:|
| Aktivní hráči | 1 022 | 993 | 958 | 754 | 584 | 233 |

Jde tedy o testy vytrvalosti a uložené historie. Čas pozdních sezón nebude odpovídat kariéře s doplňovanou populací,
některé turnaje možná nenaplní pole a s méně zápasy poroste pomaleji i historie. Naměřená databáze a paměť proto
nejsou horní mez pro plně obsazenou kariéru. Test s novými hráči je potřeba později zopakovat.

**Radim rozhodl 24. prosince:** testy poběží s touto postupně ubývající populací. Příchod nových hráčů, vývoj talentu,
stárnutí a ukončování kariér je samostatná pozdější etapa. Pozdní sezony se vyhodnotí s ohledem na klesající zátěž,
tedy podle času a databáze na odehraný zápas a na příkaz, ne jen podle celkového času sezóny.

## Co testy neprokážou

- Otevření ani Restore po 25 sezónách, protože A na ně nemá čas.
- Úplný Replay takto dlouhé kariéry, chování na Windows ani hraní s vypnutými přepínači.
- Zátěž kariéry s novými hráči ani vhodnost vývoje populace. Čísla jsou podklad pro pozdější rozhodnutí.

## Zkouška nanečisto

24. prosince na commitu `379301063`, místní stroj, Python 3.12.3, stejná kariéra a profil:

- `play` s limitem 20 minut skončil po první sezóně na uložené revizi 634 (`time_budget_reached`).
- `check`: první otevření 65 s, Audit 12 s, Restore 19 s, otevření v novém procesu 11 s. Dvacet příkazů dohraných po
  obnově dalo stejné týdenní žebříčky i populaci jako původní kariéra.
- Druhá sezóna po navázání na přerušenou kariéru: 5 258 zápasů, 75 běžných losů a Finals, žádný turnaj bez losu,
  492 volných losů na 6 312 místech. Aktivních bylo 1 016 hráčů, ale skutečně hrálo jen 502. Kontrola po ní prošla.
- `tests/tools/test_measure_gen2_long_career.py`: nástroj se na skutečné úplné shodě zastaví na uloženém stavu a
  `compare` hlásí každý rozdíl i každou neúplnost. Odmítnutí z jiného důvodu zůstane chybou.

HEAD root z Pythonu 3.12.3 se s během na 3.12.10 porovnat nedá, obsahuje verzi Pythonu.

### Zkouška workflow na GitHubu

Běh [51641352047](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51641352047) na `379301063`, Python 3.12.10,
A dvě sezóny a B jedna s kontrolou, výsledek **COMPLETE**:

| Běh | Sezóna | Čas s | Špička stromu MiB | Databáze MiB | Zápasy | Hrálo hráčů | Aktivních | HEAD |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| A | 1 | 627 | 3 712 | 812 | 5 258 | 490 | 1 022 | `930f3647` |
| A | 2 | 651 | 4 375 | 1 562 | 5 258 | 502 | 1 016 | `cc70029f` |
| B | 1 | 517 | 3 686 | 812 | 5 258 | 490 | 1 022 | `930f3647` |

- Kořeny obou sezón jsou stejné jako v desetisezónním testu na `a15006683`. A a B běžely na různých procesorech,
  proto se jejich časy liší.
- Kontrola B: první otevření 39 s, Audit 9 s, Restore 12 s, dohrání po obnově shodné.
- Průběžná i poslední odeslání jsou na místě. Volné místo na disku bylo 101 GB.
- Volných losů je v obou sezónách 492 na 6 312 místech, takže patří k velikosti polí. Nedostatek hráčů by ukázal
  až jejich nárůst.
