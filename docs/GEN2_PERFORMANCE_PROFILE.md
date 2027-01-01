# Výkonnostní profil Gen II

Jedna proměnná `SQUASH_GEN2_PROFILE` místo dvaceti přepínačů. Bez ní běží engine stejně jako dřív.
Jen zabalená aplikace pro Windows si bez výslovné volby sama vybere `fast`.

| Hodnota | Význam |
|---|---|
| nenastaveno, `off` | Referenční režim, všechny přepínače jako dřív. |
| `fast` | Celý výkonnostní profil. |
| `fast-verify` | Totéž a každý znovu použitý nebo souběžný výsledek spočítá i běžná cesta a porovná se. Pomalé, vyžaduje nativní modul. Vedle kariéry vznikne pomocný soubor `*.verified`, který lze smazat. |

Podporované a testované jsou jen tyto tři stavy. Ostatní kombinace zůstávají nástrojem pro vývoj.

## Zapnutí

```sh
SQUASH_GEN2_PROFILE=fast python -m beta_engine.experiment_gen2.internal serve-managed DATA
```

Aplikace pro Windows (`Spustit_Squash_Engine_Gen2.bat`) používá `fast`. Přednost má volba
`--profile off`, `fast` nebo `fast-verify`, po ní proměnná `SQUASH_GEN2_PROFILE`. Prázdná proměnná není volba.
Výchozí hodnotu drží jediné místo, `GEN2_DEFAULT_PROFILE` v `tools/desktop/launcher.py`. Server spuštěný
z příkazové řádky, testy, měření i `audit` zůstávají bez profilu. Program při startu vypíše
například `Gen II performance profile: fast; set separately: MATCH_WORKERS=0`.
Profil se mění jen restartem. Do kariéry se nezapisuje a stejnou kariéru lze otevřít s ním i bez něj.

## Pravidla

1. **Jednotlivý přepínač má přednost.** `SQUASH_GEN2_PROFILE=fast SQUASH_GEN2_MATCH_WORKERS=0`
   je profil bez pomocníků pro zápasy. Prázdná proměnná se bere jako nenastavená.
2. **Překlep se s profilem odmítne** při startu, před otevřením kariéry. Jinak by přepínač, který chtěl
   někdo při hledání chyby vypnout, zůstal potichu zapnutý. Bez profilu se jen zapíše varování
   a engine se chová jako dřív.
3. **Nezávislý Replay profil nepoužívá.** Příkaz `audit` a nástroje pro kontrolu a měření Replaye ho
   zahodí. Přepínače nastavené jednotlivě se v nich dál uplatní.
4. Bez nativního modulu běží `fast` v Pythonu, se stejnými výsledky a pomaleji. `fast-verify` skončí chybou.
5. Profil nejde spojit s `SQUASH_GEN2_READ_V2=1`.

## Složení

Jediný seznam je `SWITCHES` v `src/beta_engine/experiment_gen2/performance_profile.py`.

| Skupina | Přepínače v profilu |
|---|---|
| Nativní modul | `CPP_CANONICAL=on`, `CPP_WEEK_COMPOSITION`, `NATIVE_MATCH_RNG` |
| Neopakovat důkaz ve stejném procesu | `ARCHIVE_FACTS`, `COMPLETED_RESULT_REUSE`, `CONTENT_GUARD`, `DRAW_PLAN_REUSE`, `ENTRY_EVIDENCE_REUSE`, `PREPARED_APPLICATION_REUSE`, `TERMINAL_DIGEST_REUSE`, `WEEK_TEXT_REUSE`, `VERIFIED_HEADS=process` |
| Paměť a pomocné procesy | `ARCHIVE_READERS=load`, `COMPACT_HISTORY`, `FINALS_AHEAD`, `MATCH_WORKERS`, `SHARED_FIELD_SETS`, `STEP_GC_PAUSE`, `THREADED_DEFLATE` |
| Admin | `HISTORY_ON_DEMAND`, `SAVED_READER` |

Je to návrh z `docs/coordination/GEN2_JOINT_CANDIDATE_2026_12_24.md` s jednou změnou: `CPP_CANONICAL=on`.
Měřicí nástroje si kompilovaný zápis vždy zapínaly samy, návrh ho nejmenoval, a Admin ani aplikace
pro Windows by ho proto s navrženým profilem nepoužily.

`ARCHIVE_READERS=load` přibylo ve společném kandidátovi 25. 12. Zrychluje první otevření a Restore dlouhé
kariéry (po deseti sezonách 273 místo 657 s), ale celý strom procesů má při otevření špičku až 4,3 GiB místo 1,8 GiB. Podrobnosti:
`docs/testing/GEN2_FIRST_OPEN_20261224.md`. S `fast-verify` čtenáři nic nepředpočítají, protože tam vše ověřuje hlavní proces.

Mimo profil podle rozhodnutí Radima: `VERIFIED_HEADS=stored`, `SEALED_MATCHES`, `FINALS_DIRECT_EVENTS`
a `DENSE_ARCHIVE`. Dále `INSPECTION_FINE_PARTS` a `REPLAY_READ_REUSE`, bez doloženého přínosu
v tomto složení.

Mimo profil zatím zůstávají i `CLOSING_FACTS` a `WINDOW_READERS` z 29. 12. (zadání #2480). Nejsou změřené na Windows.
Viz `docs/testing/GEN2_PHASE2_READERS_20261229.md`.

Mimo profil jsou také dva pokusy s menší otevřenou kariérou z 30. 12.: `CLOSING=v2` (jen při založení nové kariéry,
`docs/testing/GEN2_PHASE2_CLOSING_V2_20261230.md`) a `HELD_WEEKS=1` (i pro stávající kariéry, uložený obsah se nemění,
`docs/testing/GEN2_PHASE2_HELD_WEEKS_20261230.md`). `HELD_WEEKS` posouvá přísné dekódování dohraných týdnů na okamžik,
kdy se čtou. O zapnutí rozhoduje Radim.

## Měření 24. 12. 2026

FAX, 1 040 hráčů, seed 2030001, celá S0 a S1 W1 až W12: 196 příkazů, 22 rozlosovaných turnajů, 1 314 zápasů.
Kód `213c31b5` (větev `V` a její `P` `9df14e1e`), CPython 3.12.3, jeden čtyřjádrový stroj, větve po sobě v pořadí
U, P, W, N, P, U. Nástroj `tools/measure_gen2_integration.py --legs U,P,W,N,P-2,U-2 --target 73`.
Všech šest běhů má stejnou identitu kariéry i stejný kořen po Restore.

| Větev | Hraní | CPU všech procesů | Špička stromu při hraní | Cold Reopen | Špička při otevření |
|---|---:|---:|---:|---:|---:|
| U: bez nastavení, jako dnes Admin | 732 a 784 s | 730 a 782 s | 3 163 MiB | 63 a 55 s | 4 322 MiB |
| P: `SQUASH_GEN2_PROFILE=fast` | 201 a 218 s | 319 a 344 s | 1 832 MiB | 43 a 40 s | 1 633 MiB |
| W: `fast` bez `CPP_CANONICAL` | 526 s | 699 s | 1 822 MiB | 74 s | 1 680 MiB |
| N: jednotlivé přepínače jako v #2412 | 220 s | 347 s | 1 825 MiB | 47 s | 1 586 MiB |

- P a N jsou stejné nastavení. Rozdíl mezi nimi a mezi opakováními, do 10 %, je šum stroje. Krátká kalibrace
  před a po každé větvi kolísala až dvojnásobně, proto z tabulky plyne řád, ne přesné procento.
- Dřívější párová čísla z #2412 (1 157 na 536 s za celou S1) měla kompilovaný zápis zapnutý i ve větvi
  „vypnuto“. Skutečné výchozí nastavení Adminu je pomalejší.
- Bez kompilovaného zápisu zůstane z přínosu profilu jen malá část. Aplikace pro Windows ho proto potřebuje v balíku.

`fast-verify` na téže kariéře do S1 W3: 278 s proti 83 s s `fast`, stejná identita, žádný rozdíl. Otevření
57 proti 9 s.

Měření předchází zařazení `ARCHIVE_READERS=load`. Celá sezona je změřená v #2421, aplikace pro Windows a paměť při
otevření delší kariéry v `docs/testing/GEN2_WINDOWS_FAST_DEFAULT_20261225.md`.

## Nová optimalizace

1. Přepínač se v modulu čte jako dosud, `os.environ.get(FLAG)`.
2. Přidá se jeden řádek do `SWITCHES`. Bez něj neprojde `test_every_switch_of_the_source_is_listed`.
3. Bez hodnoty `fast` zůstane mimo profil. Zařazení znamená doplnit ji, upravit tabulku `FAST` v testu
   a seznam v `gen2-integration-regression.yml`. Test hlídá, že se všechny tři shodují.

Profil se do jednotlivých proměnných rozepíše jednou, na začátku `configure_internal_runtime()`. Pomocné
procesy je zdědí. Proměnná `SQUASH_GEN2_PROFILE_SUPPLIED` si pamatuje, co doplnil profil, aby šel
v podřízeném procesu změnit nebo zahodit. Ručně se nenastavuje.
