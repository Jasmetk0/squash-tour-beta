# EXPERIMENT — DO NOT MERGE | Gen II-L5 FAX od W14 do W21

**Obě Edice se odehrály po skutečných přihláškách. Všech 44 přímých účastníků podle W14 nastoupilo v Main.** Deset z nich by bez výsledků W13 skončilo pod přímým řezem. Za 86 zápasů W20 dostalo 88 hráčů dohromady 19 886 bodů. Ty se poprvé započítaly v oficiální W21.

| Edice | Přímí | WC | Z Q | Hráčů v Q | Zápasy Q + Main | Výměny | Body | Vítěz |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 026 Platinum | 26 | 2 | 4 | 24 | 20 + 31 | 2 911 | 13 266 | P-2000-BOG-0085 |
| 027 Gold | 18 | 2 | 4 | 16 | 12 + 23 | 1 954 | 6 620 | P-2000-BOG-0047 |

Z deseti hráčů, které výsledky W13 posunuly pod čáru přímého vstupu, se všichni dostali do Q. Tři se z ní probojovali do Main, `0078` a `0098` na 026, `0022` na 027. Z obou nově přihlášených do Q postoupil `0007` a za 340 bodů se posunul z 58. místa na 29. Hráč `0004` získal v Q 20 bodů. Čísla hráčů zde zkracují prefix `P-2000-BOG-`.

## Od přihlášky k zápasu

1. Výchozí [#2130](https://github.com/Jasmetk0/squash-tour-beta/pull/2130) ohlásilo obě Edice ve W12. Na každou přišlo 32 přihlášek Main ve W13 a 32 ve W14. Načtená W14 musí souhlasit s původním HEAD, kořenem, checkpointem a Tourem. Znovu se vypočítá její publikace i důkaz převzetí. Kontrolní výpočet vyjme pouze výsledky 017 a 018. Všechna rozhodnutí, totožnost hráčů, čas, historie a politika zůstávají stejné. Oba výpočty a pořadí Direct musí přesně odpovídat [uloženému důkazu #2130](../experiment_gen2_fax_saved/pair-1040.json).
2. Ve W15 zůstává všech 128 přihlášek v platnosti. K nim přibývají ručně zvolené vstupy do Q z téže populace, `P-2000-BOG-0007` pro 026 a `P-2000-BOG-0004` pro 027. Oba mají publikovanou W14 (58. a 59. místo) a v těchto Edicích neměli přihlášku Main. Volba je konkrétním testovacím vstupem. Způsobilost, dřívější přihlášky, T−6 a pořadí pole kontrolují stejné validátory jako v #2130. Scénář #2130 nominuje na WC první dva pod čarou Q podle [postupu v testovací kopii](https://github.com/Jasmetk0/squash-tour-beta/blob/ad8646d6a514fba8e4071a9394a18d8e495c7828/docs/FAX_REGULAR_ENTRY_SCHEDULE.md). Pro 026 jsou to 0116 a 0097, pro 027 jde o 0021 a 0041.
3. Přechody přes W16–19 zachovávají celé rozhodné pořadí W14. Ve W19 vzniknou oba losy se seedem `200001`. Samostatný Save uloží řádky losu. Po restartu převzetí čte původní uložené bajty, kontroluje Run, větev, oznámení, podání, zdrojový kořen, plán i rozvrh. Obě převzetí se uloží atomicky. V obou případech vznikne `calendar_tournament_edition.v4`. Objekt `tournament_draw_input_authority` má u 026 verzi 12 a u 027 verzi 3.
4. W20 má samostatný Save po prvním zápase, potom po každém z osmi slotů a po každém ze dvou potvrzení výsledků. Zápasy odpovídají uzlům losů, BYE nevytvářejí zápasy a čtyři vítězové Q v každé Edici obsadí správné strany v Main. Všichni přímí účastníci jsou dohledáni až po první skutečný zápas Main. Nezávislá kontrola podle fyzických kol a prvního vítězství odečetla v 027 dvakrát 70 bodů po volném losu. U 026 k takové úpravě nedošlo.
5. Přechod W20 → W21 publikuje ocenění. Po restartu se znovu spočítá celý žebříček z podepsané historie, včetně důkazu převzetí a kontrolní varianty bez obou výsledků W20. Za každého hráče se porovnají započítané výsledky a přesné změny bodů se skutečným oceněním. Kontrolní výpočty se do historie neukládají.

[Účastníci](entrants.csv) obsahují 128 přihlášek Main a dvě Q. `change` porovnává přímé přijetí podle W14 s výpočtem bez výsledků W13. Hodnota 1 označuje nově přijatého a −1 vytlačeného. Prázdná hodnota u přihlášky do Q znamená, že se o Direct neucházela. `entry` značí cestu do turnaje. `first_main_match` zahrnuje i postupující z Q.

[Zápasový archiv](matches.jsonl) obsahuje 313 jednoznačných ID včetně tří úvodních zápasů W1, 138 dřívějších malých turnajových zápasů a 86 + 86 z W13 a W20. Každý řádek nese týden, slot, hráče A/B, přesný celočíselný seed, vítěze, skóre v setech, body jednotlivých setů vždy z pohledu A/B, ukončení a počet výměn z `rally_log.events`. Pro seed použijte čtení celých čísel bez zaokrouhlení na typ double. `record` je otisk úplného záznamu. Zápasy se čtou z úvodního Saved a uzavřených segmentů checkpointu. Před publikací se porovná zápis slotů s oběma turnaji a po ní s archivem.

## Co kontroluje běh

- `G2_FAX_W21=1` prodlužuje limit již označené interní kopie. Výchozí varianta #2130 končí ve W14. Ověřená příprava má 1 040 hráčů, kalendář s 61 týdny a začátkem v YW37 roku 2000, Run `run` a vlastní větev `branch`. Beze změny kontraktu sportovních pravidel či produkčního Saved.
- Načtení i další operace kontrolují vazbu rozhodného pořadí na uložený příkaz při uzávěrce. Před každou fází se pošle původní operace z předchozího HEAD s čerstvým ID. Původní ID by správně vyvolalo idempotentní odpověď. Tím se testuje skutečné odmítnutí starého zdroje. Porovnává se stav Tour, checkpoint, zrcadlo, komponenty, pracovní změny a počty zápisů do SQLite. Zvlášť se mění otisky, pořadí Direct z W14, přihlášky, WC, potvrzení, uložený plán a zdrojová revize. Předčasné přechody, neúplné uložení obou převzetí i přechod za W21 musí selhat.
- Každá nová uložená revize se načte v novém procesu. Porovnává se ID, kořen, Tour, produkční otisk checkpointu, týden a během W20 všechny dosavadní zápasy. Před i po každé fázi se kontroluje celá W14 proti původnímu seznamu, později i pole Q, WC a vstupy losu. V osmi slotech se kontroluje paralelní výpočet čtyř workerů proti sériovému, včetně zákazu náhradního výpočtu při selhání workeru.
- Úplný replay začíná na migraci W2. Každý uložený krok se znovu provede sériově bez auditní kotvy. V každé revizi se porovnávají komponenty, souhrn, příkazy a oba otisky. Samostatně se rekonstruuje produkční otisk checkpointu. Kontrola zahrnuje `PRAGMA integrity_check`, `PRAGMA foreign_key_check`, prázdné pracovní zápisy a shodný SHA-256 souboru před a po auditu. Zápasy W1 jsou součástí výchozího Saved, replay L5 je znovu nesimuluje.

## Přesná identita

| Položka | Hodnota |
| --- | --- |
| [#2130](https://github.com/Jasmetk0/squash-tour-beta/pull/2130) a společný předek | `92e9e357cc9e06441c84734430d40eb0226e329b` |
| Implementace rozšíření | `22b3a35a855aa78a5e6c10aaa6723ab0536a8f35` |
| [Měřený kód](https://github.com/Jasmetk0/squash-tour-beta/commit/4385f4a8881fa0efbe4ee9b76a8e183145ca3fa7) | `4385f4a8881fa0efbe4ee9b76a8e183145ca3fa7` |
| Kontrolované `buuk` po #2113 | `423242eaa1f41991f7365f48de759251e5da34aa` |
| Vstupní SQLite W14, 45 219 840 B | `9d237cd0a393362bbdf221416310273744a2d5cb66a23bb050944e45808a210a` |
| W14 `g2-drive-000114` | `95be0447148d7e1992202044ae3db2b803945afe3fe6d4d71aa85212c9b97834` |
| Publikace W14 | `bdc37a5cb27e5b4fb06be19bfc695d29b0d33e0d8c931cfe0c96d0ee8672bc74` |
| Zdroj obou losů W19 `g2-drive-000121` | `03694648a406d2645457b3af6ed2df288e69baa28cbab2fecb83e35c1a6850ad` |
| W21 `g2-drive-000135` | `923bdd239f663453d07e4762ebd4b045b204be0b88d70d636475612fa8498efb` |
| Publikace W21 | `b62790142af6e9f21105b1fc4e0241e942cd5aab8f392a66a4c47a7ea693990c` |
| Checkpoint W21 | `08eeef982dfaf36fcfe43e9a74dbd81f3c5f5fad2464f4dbd359d600e76ec8e0` |
| SQLite W21, 65 916 928 B | `1f0f54bacb17b6c55fd725b6c4ced4d4de212bd51d4538e7318fc80d7a4beacd` |

### Rozdíl souborů při různém počtu restartů

[Srovnání se sériovým pilotem](pilot-comparison.json) potvrzuje stejné výsledky, soubory zápasů a obsah všech stránek po prvních 100 bajtech. Při porovnání celé SQLite se liší pouze bajty 27 a 95 (číslováno od nuly). Jde o poslední bajty polí [file change counter a version-valid-for](https://www.sqlite.org/fileformat.html#the_database_header) v hlavičce SQLite, v pilotu 10, při opakovaném otevírání 29. Při kontrole determinismu se žádný bajt uložených komponent nevynechává. Nedošlo ke změně formátu.

## Co ukázalo měření

Jedno ověřovací měření na Linuxu, Python 3.11.16, SQLite 3.53.1, limit čtyř CPU. Zahrnuje nové procesy, kontrolu negativních případů, čtení závazné W14, ověření zápisů, paralelní kontrolu zápasů a režii testu. Časy celých procesů proto nelze použít jako odhad doby odehrání běžného týdne. Každý řádek zahrnuje pouze uvedenou část. Řádky se překrývají.

| Rozsah | Čas na hodinách (s) | CPU uživatel + systém (s) | Nejvyšší maxRSS (KiB) |
| --- | ---: | ---: | ---: |
| 23 procesů včetně výchozího zákazu a auditu | 568,135 | 552,438 | 1 188 048 |
| 21 procesů od otevření W15 po publikaci W21 | 396,882 | 381,558 | 1 188 048 |
| Od prvního zápasu přes potvrzení obou výsledků | 280,846 | 265,779 | 1 188 048 |
| Závěrečný audit W21 včetně sériového replay | 166,257 | 165,901 | 994 624 |

- Ve 21 procesech od W15 do publikace zabralo vytvoření ovladače s otevřením L5 celkem 177,652 s. Samotných 21 Save trvalo v součtu 2,6696 s, medián byl 0,1338 s. Volání Preview a Execute pro první zápas trvalo 1,5637 s a pro dalších osm kroků slotů celkem 53,1267 s.
- Před zahájením hry W20 trvalo otevření 2,442 s. Před posledním slotem to bylo 20,308 s a před publikací 21,529 s. Po uzavření W20 trvalo otevření W21 opět 3,225 s. Restart s otevřeným rozehraným týdnem je vhodný cíl dalšího profilování. Příčinu růstu tato měření nerozlišují.
- Publikace W21 samotná včetně náhledu trvala 7,745 s a její Save 0,3464 s. Samotný sériový replay od migrace trval 138,83749 s. Zkontroloval 125 následných revizí, 171 provedených kroků a navazující historii. Audit checkpointu zahrnul 45 událostí. SQLite vrátila `ok`, počet porušení cizích klíčů i rozpracovaných zápisů byl nula.
- 42 negativních kontrol během průchodu uspělo. Při dalším pokusu na kopii W21 se odmítlo otevření bez opt-in a šest variant s chybějícími či poškozenými podklady W14, W15 a W19. Všechny pokusy proběhly bez zápisu ze strany enginu. Po zrušení testovacího poškození se původní soubor i kořen ověřily znovu.

[Souhrn](summary.json) · [Časy procesů a RSS](processes.jsonl) · [Časy jednotlivých operací](steps.jsonl) · [Kontroly po fázích a všechny otisky](reports.json) · [Poškození historie](cold.json) · [Samostatné obnovení výchozí W14](rebuild-processes.jsonl)

Čas i CPU procesu jsou z měření rodičem přes `perf_counter` a `wait4`. Hodnota maxRSS je maximum hlášené systémem pro jeden proces, nikoli součet souběžných špiček. `reports.json` uvádí uvnitř procesu `open` od začátku přípravy ovladače a `steps.jsonl` měří zvlášť vlastní otevření runtime. Příkazy FAX vykazují náhled samostatně, standardní příkazy Tour zahrnují náhled v `execute`. Příprava původní W14 běžela zvlášť, částečně souběžně s vývojovými kontrolami. Její časy slouží jen k doložení průběhu. Měřený průchod začal po jejím dokončení.

## Reprodukce

Z kořene repozitáře v linuxovém prostředí projektu s Pythonem 3.11.16 a SQLite 3.53.1.

```bash
export PYTHONPATH="$PWD/src:$PWD/scripts:$PWD"
export GITHUB_EVENT_NAME=gen2_l5_acceptance PYTHONHASHSEED=0
proof="$(mktemp -d)"
FAX_V4_PAIR=1 FAX_V4_EVIDENCE="$proof/pair" python -m pytest -sv tests/experiment_gen2/test_g2_fax_saved.py
FAX_W14_DB="$proof/pair/l5.sqlite" FAX_W21_EVIDENCE="$proof/w21" python -m pytest -sv tests/experiment_gen2/test_g2_fax_w21.py
```

Druhý test bez `FAX_W14_DB` vytvoří vlastní vstup přes tutéž přípravu. Zadanou SQLite kontroluje proti SHA-256 z #2130 a pracuje na kopii. Výstupní adresáře musejí být nové. Test izoluje příznaky Gen II po procesech a zapíná `G2_FAX_W21=1` pouze pro pokračování.

Obnovení vstupu a kontroly do W14 prošly (3 testy, 393,85 s). Test hranic a průchod W14–21 prošly (2 testy, 571,00 s). Pro samostatnou kontrolu poškození a cílené regrese na výsledné větvi se používá stejné pracovní prostředí.

```bash
G2_L5=1 G2_SHARE=1 G2_INCR=1 G2_K27=1 G2_FAX_V4=1 G2_FAX_W21=1 \
  BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2 BETA_ENGINE_MATCH_WORKERS=0 \
  python scripts/experiment_gen2_fax_cold.py "$proof/w21"
python -m pytest -v --disable-warnings tests/experiment_gen2/test_g2_ledger.py tests/experiment_gen2/test_g2_restore_rules.py tests/experiment_gen2/test_g2_l2z.py tests/experiment_gen2/test_g2_compact_slot_worker.py tests/experiment_gen2/test_g2_slot_isolation.py tests/domain/test_native_canonical_knockout_contracts.py
```

`matches.jsonl`, `reports.json` a `processes.jsonl` vzniknou přímo v adresáři `$proof/w21`. Soubor `steps.jsonl` sdružuje jednotlivé soubory fází v pořadí měření. Tabulka účastníků spojuje `qualify.fields` a `publish` s [původním kontrolním výpočtem](../experiment_gen2_fax_saved/pair-1040-players.csv) a uloženými publikacemi W14, W20, W21. U každého hráče se samostatně ověřila rovnost rozdílu bodů mezi W20 a W21 s oceněním příslušné Edice.

## Rozsah a doporučení

Podle [AGENTS.md](../../../AGENTS.md), [Master §15](../../../SQUASH_ENGINE_MASTER_VISION.md) a [testovací politiky](../../PRE_ALPHA_TEST_POLICY.md) jde o omezený interní experiment na fiktivních datech. Změny jsou v `experiment_gen2/fax_entry.py` a `fax_draw.py`, v průchodu scénářem, testech a důkazech. Zůstává stávající návrh formátu z #2130. Tento běh nedává souhlas k vydání, změně produkčního kontraktu ani sloučení.

Zachovat za opt-in. Ruční, oddělené skupiny, testovací WC a historická politika životního cyklu nepokrývají volbu hráčské AI, souběžné přihlášky, náhrady, opravy, v87 Turn Pro nebo zděděné větve. Ostatní turnaje, otevření celé sezony, Finals a přechod sezony zůstávají mimo tento průchod. Srovnání s #2131 je samostatné.
