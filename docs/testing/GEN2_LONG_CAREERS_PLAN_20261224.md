# Dva dlouhé testy: 25 a 20 sezón

**Připraveno, nespuštěno.** Radim oba testy schválil 24. prosince a chce je pustit v noci na stabilní verzi #2412.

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

Na větev `claude/project-thread-4d5cx1-long-runs` se pushne soubor `.github/gen2-long-careers.json`:

```json
{"sha": "<celé SHA stabilní verze>",
 "A": {"seasons": 25, "play_minutes": 345},
 "B": {"seasons": 20, "play_minutes": 276}}
```

Nic jiného běh nespustí. Měří se přesně commit `sha`; z této větve se do něj přidá jen měřicí nástroj.

## Pojistky

| Riziko | Co se stane |
|---|---|
| Šestihodinový limit GitHubu | Další sezóna nezačne, pokud by se nevešla do `play_minutes`. Kariéra skončí na uloženém stavu, B má dál čas na kontrolu. |
| Výpadek stroje nebo limitu | Výsledky odcházejí ze stroje po 1., 5., 10., 15. a 20. sezóně a na konci. |
| Místo na disku | Před každou sezónou se ověří místo na dvě další, u B i na kopii databáze. V desetisezónním běhu bylo volných 101 GB před úklidem, 25 sezón potřebuje odhadem 19 GB, B s kopií 31 GB. |
| Paměť | Strom procesů nad 8 GiB se zastaví, výsledky dokončených sezón zůstanou. |
| Úplná shoda ve skupině Finals | Nástroj nic nerozhodne. Zastaví se na uloženém stavu a zapíše `admin_decision_required`, turnaj, skupinu a počet hráčů (Master 15.14). |

Databáze zůstává jen na stroji a po běhu zmizí, protože repozitář je veřejný. Po zastavení na shodě tedy nejde
pokračovat ze stejného souboru: po Radimově rozhodnutí by se kariéra odehrála znovu.

## Co se zaznamená po každé sezóně

- čas, CPU hlavního procesu a pomocníků, časy podle druhu příkazu, nejdelší příkaz,
- paměť hlavního procesu a celého stromu, SQLite, WAL, počty a velikost záznamů v tabulkách, volné místo,
- HEAD root a otisk každého týdenního žebříčku (pořadí hráčů, body, započtené turnaje),
- jen diagnosticky: aktivní, ukončení a profesionální hráči, noví profesionálové, rozložení věku, průměrný věk všech,
  profesionálů a první stovky, počet hráčů s body. Engine tyto hodnoty nečte a nic se podle nich neladí.

## Kdy je výsledek v pořádku

1. HEAD root i týdenní žebříčky společných sezón A a B jsou stejné.
2. HEAD root po sezónách 1 až 10 je stejný jako v desetisezónním běhu
   (`GEN2_JOINT_TEN_SEASONS_HEADS_20261224.json`).
3. Audit projde a obnovené komponenty jsou stejné jako jejich zdroj.
4. Kariéra dohraná po Restore má do konce sezóny stejné týdenní žebříčky i populaci jako původní.
5. Strom procesů nepřekročí 8 GiB.

Kterýkoli rozdíl skončí červeně a vypíše se, co se liší.

## Co testy neprokážou

- Otevření ani Restore po 25 sezónách, protože A na ně nemá čas.
- Úplný Replay takto dlouhé kariéry, chování na Windows ani hraní s vypnutými přepínači.
- Vhodnost vývoje populace. Čísla jsou podklad pro pozdější rozhodnutí.
