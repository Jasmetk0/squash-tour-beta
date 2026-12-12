# Převzetí uloženého losu v4 po migraci Gen II‑L5

**EXPERIMENT — DO NOT MERGE** · [Draft #2130](https://github.com/Jasmetk0/squash-tour-beta/pull/2130)

**Převzetí funguje pro oba zkoušené turnaje.** Na 1 040 hráčích došlo po migraci k vytvoření a převzetí obou losů ve W12, 86 zápasům ve W13 a publikaci 19 728 bodů pro 88 hráčů ve W14. Výsledky W13 změnily obsazení 10 ze 44 míst přímého přijetí pro dvě následující Edice W20. Při úplném sériovém přehrání nebyla nalezena neshoda. Všechny pokusy o použití poškozených nebo neaktuálních vstupů byly odmítnuty.

| Běh | Turnaj | Přímí + WC + postupující | Q → zápasy | Zápasy Main | Výměny | Body W14 | Vítěz |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 144 | 017 Gold | 18 + 2 + 4 | 16 → 12 | 23 | 1 982 | 6 410 | P-2000-GER-0011 |
| 1 040 | 017 Gold | 18 + 2 + 4 | 16 → 12 | 23 | 1 956 | 6 480 | P-2000-BOG-0047 |
| 1 040 | 018 Platinum | 26 + 2 + 4 | 24 → 20 | 31 | 2 856 | 13 248 | P-2000-BOG-0102 |

Obě populace vznikly samostatně. V každém běhu porovnáváme původní exekuci s jejím vlastním replay. U Gold s 1 040 hráči snižují body čtyři prohry po BYE bez předchozího vítězství v Main o 4 × 70 z 6 760. U Platinum jde o 2 × 9 z 13 266 v kvalifikaci. U menšího Gold jde o 5 × 70. Rozpis fyzických kol, postupů a bodových korekcí je v `reports.play.played`.

## Důsledek pro další přijetí

Z celé podepsané historie Lifecycle a výsledků se znovu spočítá W14. Je vyžadována shoda publikace i důkazu převzetí žebříčku s přechodem. Druhý výpočet vynechá právě výsledky sledovaných Edic W13. Zůstává stejná W13, politika, původní přihlášky, populace i všechny ostatní výsledky. Rozdíl bodů musí pro každého hráče přesně odpovídat ocenění za jeho zápasy. Pořadí přijatých se zkontroluje nezávislým seřazením stejných 64 zájemců o každou Edici. Do L5 se ukládá jen skutečná uzávěrka.

| Populace | Edice W20 | Místa Direct | Nově přijato | Vytlačeno |
| --- | --- | ---: | ---: | ---: |
| 144 | 027 Gold | 18 | 6 | 6 |
| 1 040 | 027 Gold | 18 | 5 | 5 |
| 1 040 | 026 Platinum | 26 | 5 | 5 |

Hráč `P-2000-BOG-0067` na Gold získal 40 bodů v Q a 560 v Main. Z 64. místa ve W13 postoupil na 10. a dostal se přímo do 027. Hráč `P-2000-BOG-0133` na Platinum získal 1 000 bodů v Main, posunul se z 63. na 6. místo a vešel se do 026. Bez výsledků W13 by oba zůstali mimo přímé přijetí. [Všech 128 zájemců](pair-1040-players.csv) a [64 v menším běhu](gold-144-players.csv) obsahují také hráče pod čarou. `change` je rozdíl indikátorů přijetí, +1 znamená nově přijatého, −1 vytlačeného.

## Výchozí stav a zdroje

| Kontrola | Přesný commit |
| --- | --- |
| `buuk` po #2113 | `423242eaa1f41991f7365f48de759251e5da34aa` |
| [#2096](https://github.com/Jasmetk0/squash-tour-beta/pull/2096), D | `77ea3b7d5ae828e5d92f04505ee96d4d04e3b2db` |
| [#2127](https://github.com/Jasmetk0/squash-tour-beta/pull/2127), rodič této větve | `b03fff5f7b832fc2912e567f84282003a0337d81` |
| [#2124](https://github.com/Jasmetk0/squash-tour-beta/pull/2124), kontrola termínů a WC | `ad8646d6a514fba8e4071a9394a18d8e495c7828` |
| [Měřená implementace](https://github.com/Jasmetk0/squash-tour-beta/commit/731203f41958bf22f30f43b25fcba686fcd07cb4) | `731203f41958bf22f30f43b25fcba686fcd07cb4` |

Kontrola proběhla před vývojem i při měření. Všechny tři výchozí PR byly otevřené drafty. Respektovány [AGENTS.md](../../../AGENTS.md), CURRENT_STATE, ROADMAP, [Master v90](../../../SQUASH_ENGINE_MASTER_VISION.md) §15.1, §31.41 a §36, [testovací politika](../../PRE_ALPHA_TEST_POLICY.md) a [termíny #2124](https://github.com/Jasmetk0/squash-tour-beta/blob/ad8646d6a514fba8e4071a9394a18d8e495c7828/docs/FAX_REGULAR_ENTRY_SCHEDULE.md). Výchozí diagnostika z [#2127](../experiment_gen2_fax_entry/README.md) zůstává samostatná.

### Ověřené identity dvojice

| Hodnota | SHA‑256 |
| --- | --- |
| Zdrojový kalendář | `2bb9e5be340913d424cad774fadcde562b482d6421011aa113d11c6cd33bb185` |
| Stav balíčků Runu | `9c6a3751d981ccacfca0e27df0e8c288ffcc4789b5a2edf93ff4872264383501` |
| SQLite L5 po migraci W2 | `4a3095274c06ea3e4e4795abb12d3b82f0c9fe583722f8ad10d69ebadd1a16ea` |
| Rozhodná W7 | `a56c62c57734c36c0ddbd6f35e3b698d4a9d26433edc17265b7543a6dafe7bbf` |
| Kořen losů W12, `g2-drive-000098` | `890ecc953e6acc42285c279b457bc4a229e2f6340d7060db3bc7c0ed8f9a4db6` |
| Uložené turnajové řádky W12 | `dc9d3577c1b064e93306c7b4e42d7fde3fdd50b5097ca79bfe8d42155fceb8c4` |
| Publikace W14 | `bdc37a5cb27e5b4fb06be19bfc695d29b0d33e0d8c931cfe0c96d0ee8672bc74` |
| Kontrola W14 bez výsledků W13 | `084733f5e763c9f7ee59230312405245ae8351f45d744a1ca5cf6f6cd4d03c38` |
| Checkpoint W14 | `f68cc5f68d3ce1373bfeb8c6154972f16083b31dbb4147c7e9aaf67e3f593e72` |
| Kořen W14, `g2-drive-000114` | `95be0447148d7e1992202044ae3db2b803945afe3fe6d4d71aa85212c9b97834` |
| Konečná SQLite | `9d237cd0a393362bbdf221416310273744a2d5cb66a23bb050944e45808a210a` |

Revize s identickým názvem v jiném běhu má jiný kořen. Vždy patří k příslušné SQLite, Runu `run` a větvi `branch`. Přesné údaje obou běhů včetně výchozího Saved, SHA souborů, otisků losů, plánu, zápasů, výsledků a časů jednotlivých procesů jsou v [gold-144.json](gold-144.json) a [pair-1040.json](pair-1040.json).

## Jak vzniká důkaz

Nová dočasná kopie má kalendář Runu se 61 týdny a začátkem v YW37. Obsahuje všech 80 položek testovací geometrie. `scripts/experiment_gen2_fax_seed.py` přidá explicitní datum oznámení jen sledovaným Edicím. Ověří Preview a potvrzení balíčku v Runu a uloží ho před migrací. Tabulky bodů kvalifikace jsou z izolovaného testu #2075 podle #2127. V žádné chvíli se nezapisuje do sdíleného registru. Před W2 jsou přes skutečné API naplánovány dvě malé Edice W4. Nemají přihlášky ani los. Přenos L2 → L5 ověřuje stejné ID zdrojové revize. Po migraci se veškeré operace odehrávají na vlastním kořeni L5.

| Období | Ověřená operace |
| --- | --- |
| W2–4 | Kontrola absence losu na začátku a absence předčasného oznámení. Malé Edice podle #2127 vytvoří reálnou historii. |
| W5 | Preview přechodu obsahuje oznámení. Před zápisem přechodu do deníku se k jeho veřejné události přidají právě oznámené Edice. Pozdější převzetí má pouze právo tuto událost číst. |
| W6–7 | Na každou Edici připadá 32 a 31 přihlášek Main. Nativní dávky se zapisují do úložiště přihlášek se zachováním prvního vstupu. W7 používá právě otevřenou oficiální publikaci po zápasech W6. Při uzávěrce se ukládá její vazba a přímé přijetí. |
| W8 | Jeden zbývající hráč se hlásí do Q. Rozhodná zůstává W7. Skutečné pole se sestaví z obou oken. Přímé přijetí se nesmí změnit. Operátor potvrzuje dvě WC podle testovacího pořadí dalších zájemců pod čarou Q z #2124. |
| W12 | Přechod oznamuje také příslušné následné turnaje W20. Samostatný potvrzený příkaz vytvoří a uloží vstupy a losy pro W13. Čtečka načte uložené bajty z ověřeného HEAD. Vstupy převzetí obsahují Edici, sezonu, otisk plánu a rozvrh kol. Každé převzetí vyžaduje Preview a explicitní potvrzení. |
| W12 → W13 | Po Execute se proces ukončí před Save. Další proces obnoví deník, znovu provede příkazy a společně uloží převzetí. Oba losy musí odkazovat na tutéž revizi W12. Neúplný Save dvojice se odmítá. |
| W13 | První vlna přihlášek na W20. Samostatný Save po prvním skutečném zápase, restart uprostřed slotu a dokončení soutěže. Ověřují se všechny uzly, čtyři postupy z Q v každé Edici, BYE bez zápasu, záznamy výměn, časová osa, únava, nezávislý součet bodů a potvrzení výsledků. |
| W14 | Nový proces znovu ověří oba výsledky v případě dvojice. Týdenní přechod publikuje body. Druhá vlna přihlášek a potvrzená uzávěrka Main W20 uloží přímá přijetí. Závěrečný proces načte uzavřenou historii a provede úplný sériový replay. |

### Původ a hranice změny

- [runtime_l5.py](../../../src/beta_engine/experiment_gen2/runtime_l5.py) zapojuje experiment výhradně pro označený Run s `G2_FAX_V4=1` a K‑27. Běžné L5 a produkční engine žádné nové operace nedostávají. Pro zděděný ukazatel větve režim odmítne zápis. Nepřepisuje vlastníka.
- [fax_entry.py](../../../src/beta_engine/experiment_gen2/fax_entry.py) váže příkaz na aktuální HEAD, checkpoint a Tour. Při potvrzení znovu čte zdroj. Prochází ověřené rodiče k migraci, ověřuje původní přechody, přihlášky, aktivní hráče, uzávěrky a publikace z jejich vlastních revizí. Přihlášky vstupují do nativního výpočtu Lifecycle a rankingu i po uzavření historie. K‑27 a stávající otisky zůstávají aktivní.
- [fax_rows.py](../../../src/beta_engine/experiment_gen2/fax_rows.py) používá existující modely, validátory řádků a kodek `simulation_slot_match_state`. W8 ukládá `entry_fields` a `wild_card_authorities`. W12 k nim přidává `draw_inputs` a `draw_authorities`. Identifikátory podřízených operací jsou jedinečné pro Edici. Nominace WC v1 používá datum a audit skutečného nativního příkazu W8. Nevznikají dodatečné historické Simulation Slots.
- [fax_draw.py](../../../src/beta_engine/experiment_gen2/fax_draw.py) volá existující `read_saved_fax_draw` nad komponentami fyzické revize, znovu sestaví `freeze_knockout_feeder_plan` z jejího ID a ověřeného kořene a vytvoří nativní `calendar_tournament_edition.v4`. Standardní validace kontroluje zdroj, kalendář, účastníky, bodovací tabulku a rozvrh. Původní obecná adopce vyžaduje budoucí oznámení. Tento adaptér uznává výhradně prokázanou událost W5 před rozhodnutími. Odmítá její chybění, změnu i pokus převzít neuložený los.
- **Návrh ke schválení** zahrnuje novou experimentální komponentu `experiment_gen2_fax` s verzí `experiment.gen2.fax.v1`, příkazy, doplnění veřejné události a pravidlo převzetí po oznámení. Vazba typu `TournamentRankingSnapshotAuthority.v2` míří na skutečný `CalendarOfficialRankingSnapshot`. Starší SQL úložiště pro `OfficialRankingSnapshot` se nepřevádí. Obsah Saved v2 a výchozí nastavení se nemění. Generická produkční obnova těchto L5 revizí není předmětem důkazu.

### Záporné kontroly a opakování

[Ovladač](../../../scripts/experiment_gen2_fax_saved.py) ověřuje neměnnost Preview, shodu dopadu po Execute a idempotentní opakování. Před W12 se odmítá opakovaná přihláška, cizí hráč, nesprávná nominace a převzetí před vytvořením losu. [Zkoušky W12](../../../scripts/experiment_gen2_fax_checks.py) navíc mění HEAD, vstupní otisky, potvrzení, identitu, rozvrh, Run, větev, přihlášky, žebříček, volné karty, oznámení a fyzické bloky SQLite. Po každé chybě kontrolují stav Tour, checkpoint, zrcadlo databáze, počet změn, revize, ukazatel i deník. Vložené chyby jsou v samostatných transakcích s úplným rollbackem. Kontrolní součet databáze před celou fází a po ní musí souhlasit.

Sériový `replay_audit(from_anchor=False)` běží bez poolu od migrace. Porovnává pro každou revizi všechny komponenty, souhrn, kroky, otisky checkpointu i Tour a ověřuje uzavřenou historii. `audit_checkpoint` přepočte celý checkpoint ze sekvence událostí. Zápas z prvního dílčího Save musí mít stejný otisk po restartu i při čtení z archivu. Následuje `PRAGMA integrity_check`, `PRAGMA foreign_key_check`, prázdný deník a shoda SHA‑256 souboru před a po auditu.

## Měření

Dva oddělené běhy postupně na stejném stroji, každý s vlastní testovací populací. Jedno úplné měření na variantu. Účelem je doložit proveditelnost a cenu operací. Z rozdílu mezi těmito dvěma populacemi nelze odvodit zrychlení. Čtyři workery mají v zápasových fázích zapnutý také sériový kontrolní výpočet. Na W13 zkontrolovaly 33 zápasů menšího běhu a 85 u dvojice. Jednotlivé zápasy mimo pool a všechny ostatní operace znovu ověřil úplný sériový replay.

| Metrika | 144, Gold | 1 040, dvojice |
| --- | ---: | ---: |
| Procesy od vytvoření zdroje po W14 bez samostatných fází reject a audit | 147,68 s | 286,63 s |
| Z toho L5 po migraci | 99,69 s | 183,69 s |
| W13 včetně přihlášek, restartu, kontrol a potvrzení | 26,87 s | 66,58 s |
| W13 CPU | 24,21 s | 62,05 s |
| W13 peak RSS | 515 292 KiB | 953 060 KiB |
| Součet běžných příkazů next-slot ve W13 bez Save | 14,34 s, 7 volání | 40,18 s, 8 volání |
| Uložení všech revizí L5 | 102 za 2,0040 s | 104 za 4,4491 s |
| Medián Save | 3,8 ms | 4,4 ms |
| Sériový replay od migrace | 146 kroků za 41,28 s | 149 kroků za 78,53 s |
| Všech 12 procesů včetně zkoušek poškození a auditu | 200,61 s | 386,99 s |
| CPU všech procesů | 190,00 s | 374,26 s |
| Nejvyšší procesní RSS | 882 572 KiB | 1 037 708 KiB |
| Konečná SQLite | 21 655 552 B | 45 219 840 B |

Časy procesů zahrnují start Pythonu a ukončení procesu. `processes` obsahuje skutečný čas, uživatelský a systémový čas a maximum RSS z Linux `wait4`. Nejvyšší RSS je maximum jednotlivého procesu, bez sčítání souběžných rezidentních pamětí poolu. `reports` měří uvnitř procesu a uvádí také `VmHWM`. Čas `open` zahrnuje inicializaci ovladače. Údaje z různých úrovní měření se překrývají.

| Operace v sekundách | 144 | 1 040 |
| --- | ---: | ---: |
| W12 vytvoření losu, Preview / Execute / Save | 0,07336 / 0,09157 / 0,0047 | 0,19727 / 0,27223 / 0,0096 |
| Otevření procesu pro převzetí | 1,17450 | 2,20685 |
| Převzetí 017, Preview / Execute | 0,09455 / 0,12506 | 0,16872 / 0,19985 |
| Převzetí 018, Preview / Execute | — | 0,21047 / 0,22640 |
| Otevření včetně obnovy deníku / Save převzetí | 1,27963 / 0,0848 | 2,47293 / 0,2228 |
| Znovuotevření po prvním zápase | 1,46442 | 2,89883 |
| Znovuotevření po všech zápasech před přechodem | 5,98493 | 18,28501 |
| Přechod do W14, Preview + Execute / Save | 2,3345 / 0,0912 | 7,1672 / 0,3102 |

Nejdražší ze sledovaných restartů nastal po dohrání celé W13 před uzavřením výsledků. Pro další profilování je vhodná právě tato revize. Cena otevření zahrnuje všechny kontroly a sama neprokazuje konkrétní příčinu.

### Podklady

- [144, kroky](gold-144-steps.jsonl) a [1 040, kroky](pair-1040-steps.jsonl) obsahují měření z ovladače. Nativní příkazy uvádějí pod `execute` společný čas Preview a Execute. Nové příkazy mají obě doby odděleně. U malých turnajů se zapisují společné Save, proto počet řádků neodpovídá počtu přehrávaných příkazů.
- [144, historie](gold-144-history.jsonl) a [1 040, historie](pair-1040-history.jsonl) obsahují výběr skutečných hlaviček, jejich kořeny, oznámení, pořadí týdnů a vazby na komponenty. [Export](../../../scripts/experiment_gen2_fax_export.py) nezávisle ověří hash a návaznost každé hlavičky v SQLite otevřené pouze pro čtení. Pro CSV spočítá body z řádků započtených ve W14 a zkontroluje změnu oproti W13.
- [Vývojové pokusy](pilots.json) jsou vedeny odděleně. První verze testovala uloženou projekci. Při kontrole řádků se ukázala nutnost oddělit ID příkazů pro obě Edice a nepřidělit dvěma nominacím stejný starší slot. Finální verze ukládá standardní řádky s vlastními ID a používá postup nominací podle #2124. Vývojové kopie před commitem mají uvedený stav bez vymyšleného SHA. Mezi dílčími chybami je chybějící továrna ID, správné odmítnutí symlinku konfigurace, příliš úzké očekávání výjimky pro zkrácený blok a dva změněné bajty hlavičky při RELEASE SAVEPOINT. V měřených bězích se žádná z těchto chyb neopakovala.

## Kontroly

- [Měřený commit](https://github.com/Jasmetk0/squash-tour-beta/commit/731203f41958bf22f30f43b25fcba686fcd07cb4) prošel [Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49010106925), včetně [Backend PR critical](https://github.com/Jasmetk0/squash-tour-beta/runs/150747092163). [SonarCloud](https://github.com/Jasmetk0/squash-tour-beta/runs/150747552131) hlásí úspěch a žádné anotace. Vynechané kontroly Draftu nejsou důkazem úplné akceptace produktu.
- Lokálně prošly všechny tři testy nového modulu pro každou konfiguraci. Celkový čas pytest byl 201,75 s a 388,25 s. V každém běhu prošly čtyři dřívější kontroly odmítnutí a 26 ve W12, u dvojice navíc pokus o neúplný Save. Obě SQLite vrátily `ok` a neměly porušení cizích klíčů.
- Ruff na všech změněných souborech Pythonu a `git diff --check` prošly.

## Opakování

Měřeno lokálně na Linuxu x86‑64, AMD EPYC 9V45, kvóta 4 CPU a 16 GiB RAM. Python 3.11.16, SQLite 3.53.1 a pytest 9.1.1. V čistém pracovním stromu měřeného commitu s nainstalovanými závislostmi projektu spusťte z kořene repozitáře následující příkazy. Adresáře vznikají nové.

```bash
export PYTHONPATH="$PWD/src:$PWD/scripts:$PWD"
export GITHUB_EVENT_NAME=gen2_l5_acceptance PYTHONHASHSEED=0
export PYTHONPYCACHEPREFIX="$(mktemp -d)"
proof="$(mktemp -d)"
FAX_V4_PAIR=0 FAX_V4_EVIDENCE="$proof/gold" python -m pytest -sv tests/experiment_gen2/test_g2_fax_saved.py
FAX_V4_PAIR=1 FAX_V4_EVIDENCE="$proof/pair" python -m pytest -sv tests/experiment_gen2/test_g2_fax_saved.py
python -m pytest -v tests/experiment_gen2 tests/infrastructure/test_fax_reference_player_draw.py tests/application/test_saved_fax_knockout_feeders.py tests/domain/test_native_canonical_knockout_contracts.py --ignore=tests/experiment_gen2/test_g2_fax_saved.py
```

[Test](../../../tests/experiment_gen2/test_g2_fax_saved.py) nastavuje dětským procesům výslovně `G2_L5=1 G2_SHARE=1 G2_INCR=1 G2_K27=1 G2_FAX_V4=1`, `BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2` a `BETA_ENGINE_MATCH_WORKERS=0`. Zápasové fáze používají D z #2096 s `G2_PARALLEL=4 G2_PARALLEL_TRANSFER=json G2_PARALLEL_INPUT=compact G2_SLOT_RANKING=1 G2_PARALLEL_CHECK=1`. Seed losů je 200001. Zkontrolujte `fixture.json`, `reports.json`, `processes.jsonl` a kroky jednotlivých fází. Test ponechá ve zvoleném adresáři i SQLite. V repozitáři jsou surové výsledky a kontrolní součty. Kontinuitu určuje ověřený kořen L5 a logické otisky, fyzické bajty nově vytvořeného HTTP zdroje mohou mezi běhy kolísat.

Samostatný export patří k závěrečnému reportu. Z aktuálního vrcholu Draftu jej lze zopakovat nad zachovanými složkami testu. Export používá pouze standardní knihovnu a nezapisuje do SQLite.

```bash
python scripts/experiment_gen2_fax_export.py "$proof/gold" "$proof/export-gold" --measured-sha 731203f41958bf22f30f43b25fcba686fcd07cb4
python scripts/experiment_gen2_fax_export.py "$proof/pair" "$proof/export-pair" --measured-sha 731203f41958bf22f30f43b25fcba686fcd07cb4
```

## Rozsah a zbývající práce

1. **Celý kalendář.** Tento průchod začíná prázdnými losy ve W2 a končí přijetím ve W14. Nepokrývá úvodní historická rozhodnutí před W2, ostatní Edice 005–079, Finals 080 ani přechod sezony. Původní `/workspace/output/FAX/` nebyl v tomto prostředí připojen. Jeho obsah jsem nepoužil ani neměnil. Údaje z minulého celosezonního běhu s připravenými losy zde nelze nezávisle ověřit.
2. **Přihlášky.** Stejná historická životní politika a ručně vybrané, vzájemně disjunktní kohorty jako ve výchozím experimentu. Z 1 040 hráčů vstupuje do sledovaných uzávěrek 2 × 64 konkrétních zájemců. Žádné tvrzení o volbách všech hráčů pomocí AI, kompletním v87 Turn Pro nebo chování při souběhu přihlášek jednoho hráče na stejný týden. Testovací WC a dočasné body Q čekají na produktové posouzení.
3. **Další operace.** Zatím chybí obecné plánování všech souběžných oken, odhlášení, náhradníci, opravy a revize losu, uzávěrky s nedostatkem hráčů, zděděné větve a produkční rozhraní. Experiment odmítá přechod z W14. Jeho kontrola předchozích revizí má rostoucí náklady s délkou historie.
4. **Další ověřitelný krok.** Ze stejného konce W14 rozšířit na izolované kopii plán o Q a WC pro 026 a 027 ve W15, jejich losy ve W19 a kontrolu následného přijetí při souběhu dalších oken. Před větším během změřit cenu čtení předků a ověřit úplný replay. Tento test není odhadem času celé sezony.
5. **Interní použití.** Žádné nové externí zdroje dat, závislosti ani licence. Jde o interní syntetickou testovací kopii s odděleným rozhodnutím o schválení kontraktu, vydání i merge.
