# Generation II · Paměť slotu a načítání historie

**26. prosince 2026 · Draft / HOLD** nad `buuk` po #2421 (`c0adda32e`).
Navazuje na [měření zápasů](GEN2_MATCH_COST_20261224.md) a využívá
izolované kopie kariér z [Windows #2352](GEN2_WINDOWS_2352.md).
[Jednotlivé běhy a otisky](results/gen2_history_cost_20261226.json)
obsahují i pomalejší pokusy. Bez osobních cest, kariér a hráčských dat.

## Výsledky

U 502 zápasů S1 W08–W10 klesl čas v posledním páru o **4,6 %** a špička
o **44 MiB**. V obou pořadích dohromady je průměr 84,88 → 82,30 s
(−3,0 %), z toho samotné příkazy se sloty 58,15 → 55,27 s (−5,0 %).
Při otevření W12 s 1 222 zápasy klesla špička v obou párech o 172–173 MiB.
Průměrný čas otevření včetně souhrnu klesl z 38,06 na 35,39 s (−7,0 %).

Poslední dvojice na přesném zdroji, vždy A → B v tabulce. Fyzicky se
nejdřív spouštěla B. Časy jsou v sekundách, paměť a I/O v MiB.
Poslední sloupec je společná velikost SQLite pro A i B.

| Úloha | Wall | CPU | Špička RSS | Čtení | Zápis | DB |
|---|---:|---:|---:|---:|---:|---:|
| FAX W05–W06, 16 příkazů | 42,78 → 41,01 | 45,86 → 44,14 | 1 011 → 938 | 49,54 → 49,54 | 65,99 → 65,99 | 157,68 |
| FAX W08–W10, 42 příkazů | 84,79 → 80,90 | 90,59 → 86,44 | 1 315 → 1 272 | 127,70 → 127,70 | 117,81 → 117,81 | 220,04 |
| FAX W12, otevření a souhrn | 37,99 → 34,17 | 40,16 → 36,33 | 1 464 → 1 291 | 96,53 → 96,53 | 0 → 0 | 236,38 |
| W52, 29 přechodů se Save | 4,62 → 4,15 | 4,80 → 4,31 | 232 → 231 | 18,84 → 18,85 | 12,53 → 12,53 | 36,30 |

W05–W06 s 294 zápasy má stabilní úsporu RAM kolem 74 MiB.
Medián ze čtyř základů a tří běhů se všemi optimalizacemi je však
42,91 → 43,48 s (+1,3 %), tedy bez průkazného zrychlení. Na W52 je první pár dokonce opačný
(4,07 → 4,45 s), proto bez závěru o zrychlení přechodů.
Celková velikost DB zůstala vždy stejná. Měření na sdíleném notebooku
s malým počtem opakování neprokazuje rychlost celé sezóny.

## Kde vznikají náklady

- V základním běhu `a1` zabralo deset příkazů se sloty 30,60 s z 35,88 s
  všech příkazů. Přihlášky stály 3,20 s, dva týdenní přechody 1,73 s
  a potvrzení 0,35 s. V `a8` stojí 21 slotů 58,09 s z 73,52 s.
  Vnitřní časovače L5 v `a8` uvádějí 42,09 s aplikace, 3,40 s Save,
  1,04 s validace, 0,07 s journalu a 0,86 s uzavírání historie.
  Validátory uvnitř výpočtu a čtení patří do jejich časů.
- Samostatný diagnostický průchod `wa` přes W08–W10 naměřil
  3,07 GB kanonických výstupů, z toho 901 MB pro GlobalSlot,
  401 MB pro MatchResult, 360 MB pro CalendarContinuationMatch,
  318 MB pro záznamy hráčů a 269 MB pro RallyEvent. Stejná fakta
  se v těchto vrstvách přirozeně opakují. Zápis GlobalSlot do paměti
  stál 4,68 s, sdílení a kompakce 4,09 s, ověřování kódování slotů
  3,48 s a všechna volání put_blob 2,28 s včetně práce před SQL.
  Časy se překrývají. Objem serializací mnohonásobně převyšuje
  zápis do souborů. Formát, transakce a indexy SQLite zůstaly stejné.
- V odděleném cProfile nad 11 příkazy W05 včetně 182 zápasů je 26,0 mil.
  volání, z toho 794 759 vstupů do validate_python (2,49 s vlastního
  času), 136 340 do encode_model (3,35 s), 48 266 vytvoření události
  s otiskem (4,93 s včetně potomků), osm kompaktování (1,30 s)
  a 56 explicitních sběrů GC (0,82 s). Samotná simulace zápasů včetně
  potomků zabrala 17,40 s. Sonda zvedla W05 z 24,22 na 36,14 s.
  Bez dostupného nativního modulu (`prof0`, požadováno on, sestavení
  tehdy nemělo registraci) se v profilu výrazně projevují iterencode
  a převody Pydantic. Všech 11 výsledků a kořenů souhlasí. Časy
  z profilů a z obalů metod se nepoužívají jako párové zrychlení.
- Ve W52, season_index 3, W11 → W40 zůstává 27 444 čtení blobů
  (52 375 887 B po rozbalení), 7 391 načtení segmentů a 526 zápisů
  (3 753 405 B podle čítače úložiště). Je to kandidát na měření
  opakovaných čtení v rámci jedné transakce. Syntetická kontrola
  bez zápasů nepokrývá náklady pozdní plné sezóny FAX.

## Změny a dílčí páry

1. **Životnost dat.** Při aktivní kompakci sdílí L5 množiny názvů polí už
   po validaci každého výsledku při výpočtu i čtení. Dříve se do konce slotu
   držely tisíce duplicitních množin. Kompakce celého grafu a její kontrola
   dál probíhají na hranici události. Na W05–W06 samotné časnější sdílení
   při výpočtu (`a1 → f1`) změnilo 42,39 → 42,32 s a 1 011 → 924 MiB.
   Pokus držet slot v bajtech až do Save (43,20 s, 921 MiB) byl vyřazen.
2. **Otevření.** Načtení známých typů používá ověřené UTF-8 bajty přímo
   v model_validate_json. Uvolní je před kompakcí a nezávislým převodem.
   Nejasný typ nebo chyba vrací řízení původnímu textovému parseru.
   Na W12 klesla špička z 1 460 na 1 407 MiB (`aopen → xopen`, 38,13 →
   38,79 s). Po změnách C++ na 1 398 MiB (`copen`, 33,53 s)
   a po časnějším sdílení i při čtení na 1 292 MiB (`eopen`, 35,23 s).
   Otevření v této sondě neprovádí žádný nový příkaz.
3. **C++ v existujícím modulu.** Kompakce používá jednu souvislou tabulku
   s otevřeným adresováním pro přesné bity double a vynechá návštěvní
   záznam pro objekt s jedinou referencí. Menší slovník naplní přímo
   a opět ověří pořadí, identity hodnot a velikost. Zapisovač nezakládá
   položku pro model, který drží jen rodič a dočasný odkaz při průchodu.

   Uložený slot rev-000106 (80 zápasů, 65 507 862 B) se třikrát v každé
   variantě znovu načetl, dvakrát zapsal, kompaktně uložil v paměti
   a dvakrát znovu zapsal. Každý zápis se rovnal původním bajtům.
   Níže jsou průměry sekund. GC mezi vzorky je mimo časy sloupců.

   | Varianta | Validace | 2× zápis před | Kompakce | 2× zápis po |
   |---|---:|---:|---:|---:|
   | základ mbase | 2,368 | 0,864 | 0,863 | 0,751 |
   | kompakce mcomp | 2,316 | 0,865 | 0,514 | 0,759 |
   | i zapisovač mwriter | 2,400 | 0,778 | 0,478 | 0,660 |

4. **Nové události.** Interní továrna doplní spočítaný otisk do výslovně
   vytvořeného pole soukromé validované instance před vrácením. Odpadá
   kopie celého modelu a množiny polí. U obnovy výdrže v1 může zapisovač
   přímo vynechat i player_workloads, shodně s dosavadním dump a pop.
   Veřejné továrny a ověřování uložených otisků se nemění.

   Samostatná sonda opakovala 358 událostí z `test_match_stamina._result()`
   v pořadí A C B B C A. A obnovuje obě původní funkce v tomtéž procesu,
   C vypouští kopírování a B navíc používá plán pro v1. Každý vytvořený
   otisk byl porovnán s původním. Jeden zahřívací průchod a GC před každým
   měřením. Průměry sekund za dávku mají u A velký rozptyl.

   | Zapisovač | Událostí na dávku | A | C | B |
   |---|---:|---:|---:|---:|
   | C++ | 30 430 | 2,184 | 1,689 | 1,473 |
   | Python | 12 530 | 1,502 | 1,294 | 1,371 |

   Bez C++ není pro v1 dostupný plán. Rozdíl mezi C a B v Pythonu
   neposkytuje důkaz zrychlení. V příloze jsou pro každou dávku postupně
   režim, varianta, počet, wall s, CPU s, špička MiB od startu procesu,
   přečtené a zapsané bajty. Sloupce `seconds` u sondy slotu jsou ve
   stejném pořadí jako čtyři měřené operace v tabulce.

## Jak měření zopakovat

- Windows x64, i7-9750H, 16 GiB, CPython 3.12.10, Pydantic 2.12.5,
  Zig 0.13.0, C++17, `-O3 -DNDEBUG`. Oba moduly sestavené lokálně pro
  stejný Python. SHA-256 modulu A je
  `e43621a6b83e54533301dcd8c992474b91de2dd8e0435ed9d483c04ce522fc85`,
  B je `8a3d98f0e6f5f083717ef18399ec32ceb2a6747d60568922c60aa0453b0a2bc3`.
  Pro vlastní sestavení použít repozitářový build a ověřit
  `python tools/build_gen2_canonical.py --check`. Zkontrolovat nenulové
  počty `serialization.models`. Samotné nastavení on dostupnost nedokazuje.
- Pro každou stranu nový proces a nová kopie stejné uzavřené databáze
  a příslušných metadat. Žádné čištění systémové cache. Každých 200 ms
  kontrola rezervy, zastavení pod 1 050 MiB volné fyzické RAM nebo nad
  2 650 MiB RSS procesu. Při zahájení bylo volných přibližně 3,4 GiB.
  Proto žádný celý FAX, souběžné zápasové procesy ani prognóza 25 sezón.
- Před importem nastavit proměnné s předponou `SQUASH_GEN2_`
  na `PROFILE=fast`, `MATCH_WORKERS=0`, `SLOT_WORKERS=1`,
  `ARCHIVE_READERS=0`, `MAX_READERS=1`. Z [benchmarku FAX](../../tools/bench_fax_v03_full_season.py)
  zavolat `configure_benchmark_runtime()` a poté
  `run_benchmark(target_ordinal=target, planned_seasons=4, db_path=copy, verify_reopen_restore=False)`.
  FAX v0.3 má 1 040 hráčů, seed 2030001, W61 a offset 37.
  Výchozí Saved revize 104, 130, 184 odpovídají cílům 67, 71, 72.
  U kontrolní W52 použít smyčku [recovery depth](../../tools/make_gen2_recovery_depth.py)
  z revize 279 do ordinálu 195 s postupnými ID `rev-{seq:06d}`,
  příkazy `transition-o{ordinal}` a Save po každém kroku.
- Wall a CPU jsou rozdíly perf_counter a process_time kolem běhu po importu
  a kopii. Zahrnují otevření, obal měření, výpočet otisku odpovědi a u FAX
  závěrečný souhrn a checkpoint. U příkazů se čas měří těsně kolem
  `_exec_and_save`, před otiskem odpovědi. Nový proces dává vlastní
  PeakWorkingSetSize včetně startu. Read/WriteTransferCount z Windows
  GetProcessIoCounters zahrnují i obslužné I/O procesu. Fyzické přenosy
  na SSD z těchto údajů zjistit nelze. SQLite je velikost souboru po
  checkpointu u FAX nebo po uzavření u W52. WAL před checkpointem je v JSON.
- `a*` a `lbase/lreva` jsou základ po #2421. `e1/e8/eopen/le` jsou změny
  historie bez úprav výpočtu otisků nových událostí. `b1/b2/b8/bopen/lfinal`
  už je obsahují. Závěrečné `b3/b9/bopen2/lrevb` používají přesný zdroj
  `31ed4fa3d` včetně omezení pozorovatele na vlastní vlákno.
  První `b8` se krátce překrýval s přípravou kontrol. Poslední dvojice
  běží v opačném pořadí B → A. Výsledky nelze přenášet mezi stroji.

## Integrita a samostatná kontrola rizik

Po každém příkazu se porovnal záznam (ID revize, akce, kořen,
kanonický otisk celé odpovědi). Otisk v příloze je SHA-256 kompaktního
JSON jejich posloupnosti. Dále se porovnaly konečné otisky, pořadí
a výsledky v reportu FAX a mimo měření v režimu read-only každý řádek
tabulek l5_meta, l5_blobs, l5_revisions, l5_branches, l5_drafts a l5_index,
včetně úplných komprimovaných dat. Porovnání používá SELECT * seřazený
podle prvního sloupce, u indexu podle prvních tří, a vyžaduje stejnou délku.
Fyzické umístění stránek SQLite do porovnání nevstupuje.

Z poslední události checkpointu každé nové revize next-slot byl navíc
ověřen SHA-256 rozbaleného slotu a spočítány neprázdné logy pro unikátní
zápasy. Na W05–W06 je 15 806 výměn, 31 318 položek časové osy a stejně
změn výdrže. Na W08–W10 je to 27 177, 53 852 a 53 852. Úplná shoda
obsahu zahrnuje i údaje, které tyto počty samy neprokazují.

- Výpadek po sdílení názvů při Execute před journalem a při otevření
  nesmí změnit DB. Výjimka uvolní vazbu na pozorovatele. Zkopírovaný
  kontext po ukončení a cizí vlákno ho nemohou použít. Ukládají se
  pouze stejné názvy polí pod stávající kontrolou neměnnosti.
- Zkontrolována životnost vypůjčených ukazatelů do konce průchodu, růst
  tabulky, sdílené kontejnery, znaménko nuly a bity NaN. Počet referencí
  slouží pouze k vynechání záznamu. Shodu neurčuje. Při vynechání
  opětovného použití zapisovač vypíše tutéž hodnotu znovu.
- Ověření UTF-8 a digestu zůstává v úložišti. Testy porovnávají i chyby
  pro duplicitní klíče, chybějící verzi, Unicode a poškozený JSON.
  Náhradní Python počítá původní payload. Změny nezasahují do seedu,
  simultánnosti, oprávnění větví, formátu dat ani politik zveřejnění.
- Žádné nové závislosti, značky, externí data nebo distribuční oprávnění.
  Návrat na základ vyžaduje původní kód a odpovídající sestavení modulu.
  Uložené kariéry nevyžadují převod. Cizí větve #2452, #2462, #2465,
  ATP ani rozdělování Masteru nejsou součástí práce.

## Lokální kontroly

- 355 testů v 17 souborech, včetně porovnání zápasů, výdrže, serializace,
  kompakce, obsahu, grafu, čteček, pracovníků, týdnů a auditu historie.
  První dlouhý příkaz pytest na Windows uvázl v testu záměrně zablokovaného
  startu procesu. Samostatně prošlo všech 28 testů čtečky a opakování
  celé sady s krátkým `@soubor` prošlo bez úpravy limitů nebo testů.
- Devět integračních scénářů nad skutečným úložištěm včetně HTTP,
  restartu, týdenního a sezónního přechodu po Restore, pádu při Save,
  Fork, obráceného pořadí zápasů, souběžných čtenářů a Replay mezi
  Pythonem a C++. Sada běžela při doplnění omezení pozorovatele na
  vlastní vlákno. Po této úpravě byly přímo na dalších kopiích zopakovány
  zkoušky před journalem, po journalu (MemoryError po dřívějším kroku)
  a po potvrzení Restore. Všechny tři prošly. Nejsou přičteny k počtu
  355 + 9. Obě sady pytest vydaly varování (198 a 1 306).
- Lokální kontrola sestavení, git diff --check a Ruff F, E9, B023 na
  jedenácti změněných Python souborech prošly. Nechtěně širší běh Ruff
  na celý repozitář hlásil 361 nálezů mimo rozsah změn.
  Bez ručního spouštění Actions, bez úplné sady pro vydání.
  O sloučení rozhoduje Radim.

## Další měření

Nejdřív zopakovat páry na vyhrazeném stroji včetně pozdní plné sezóny
a paměti celého stromu procesů. V zápasech dále měřit konstrukci
a validaci objektů rally a opakované převody stejných částí slotu.
Možnost dávkového předání do C++ musí zachovat nezávislou kontrolu
aktuální hodnoty a stejné chyby při změně modelu. V dlouhé historii
ověřit, kolik opakovaných čtení lze bezpečně sdílet jen v rámci jednoho
stabilního čtení SQLite. Přeskakování kontrol ani trvalá cache nad
měnitelnými daty nejsou součástí této změny.
