# [EXPERIMENT — DO NOT MERGE] K‑27 v Gen II‑L5, Lifecycle a Health

[Draft #2088](https://github.com/Jasmetk0/squash-tour-beta/pull/2088) nad
[#2031](https://github.com/Jasmetk0/squash-tour-beta/pull/2031) · 11.–12. prosince 2026.
Všechny změny formátu a způsobu ověření čekají na rozhodnutí Radima.

[Příkazy pro reprodukci](experiment_gen2_k27/README.md)

## Otázka a rozsah

Kolik paměti a času běžného týdne ušetří L5, když drží jen aktuální pár
Lifecycle a Health a starší dvojice nechá v původním obsahově adresovaném
SQLite úložišti? Jde o návrh z [fáze 8, oddíl 9](EXPERIMENT_GEN2_PHASE8_BOUNDED_SIMULATION_20261210.md#9-handoff-pro-work).
Z [#1991](https://github.com/Jasmetk0/squash-tour-beta/issues/1991) přebírám
způsob párování, ověřování a evidence. Tato zkouška používá bázi a scénáře L5
podle zadání pro K‑27. Původní experiment nad FAX, jeho W15 a veřejný HTTP
Inspect tím nejsou ověřeny. Změny #2046 a #2082 nejsou zahrnuté.

- Kontrola **A** je `02d8173b95afd7415e0ea51ad31add79e69d1a00`, původní L5.
- **B** je `751d6b126106bd23803a3c84d018922ee24b538e`, stejný L5 s `G2_K27=1`.
  Obě porovnání používají měřicí skript z B. Změny měřeného runtime jsou
  v `b4b0d7471d906d62cd30068cf40461f4d16bc091`.
- Po měření následovala oddělená oprava **C**
  `7df9b3e8a14a587eac36126d11161f1fecb26ab6`. Chrání před ztrátou
  připravených segmentů při opakování neúspěšného Save. Pro další
  ověřování používejte C. Původní A i měřené B mají níže popsanou chybu.
- Pro oba režimy platí `G2_L5=1 G2_INCR=1 G2_SHARE=1`. Žádná úprava
  produkčního Saved v2, sportovních pravidel, výchozího chování, `buuk` ani
  závislostí. Výchozí běh bez příznaku zachovává plnou historii L5.
  K‑27 odmítá kombinaci s dřívějším nenulovým `G2_L5_LIFE`.

## Výsledek

**K‑27 omezilo růst paměti i cenu pozdního běžného týdne v obou scénářích.
Největší přímý přínos je v ověření historie a při otevření.** U 1 040 hráčů
stoupla paměť rodiče mezi vybranými časnými a pozdními týdny o 733,4 MiB
v A a o 621,9 MiB v B. Rozdíl je 111,5 MiB. Při 256 hráčích byl rozdíl
20,5 MiB. Živá historie obou vrstev přitom na konci zabírala podle odhadu
grafu v obou případech přibližně o 98 % méně. Na celý proces působí také
další datové struktury.

- **Pozdní přechod týdne** u 1 040 hráčů trval 4,198 → 2,421 s.
  Příprava Health a kontrola narození uvnitř přechodu klesla z 1,836 na
  0,173 s. Uzavírání historie stálo o 45 ms více. Tato režie je už v čase
  přechodu. V obou pořadích vyšla stejná tendence.
- **Celý pozdní týden** klesl ze 117,51 na 114,13 s. U 256 hráčů
  z 36,80 na 34,84 s. Pro obě populace je rozdíl mezi pozdními a časnými
  týdny na B menší. Časné týdny u 1 040 jsou naopak o 0,7 % delší.
  Sloty stále zabírají přes 70 % pozdního týdne a kolísá i jejich čas.
  Připsat celých 2,9 % či 5,3 % úspory jen změně verifikace by bylo
  nepodložené.
- **Save a disk** nevykazují praktický přínos. Celkový čas Save se změnil
  o +0,7 % a −0,1 %. Soubor u 256 klesl o 94 208 bajtů, u 1 040 narostl
  o 24 576 bajtů. Historická data se nevyhazují.
- **Rozhodnutí pro vlastníka.** Doporučuji ponechat prototyp pro další
  experimenty. Před případnou adopcí je třeba rozhodnout, zda je přijatelná
  odložená kontrola starých těl, jak řešit přenositelnost kontextu SHA
  a zda uznat odvozené důkazy a zrcadlo zdrojů. Trvá hranice L5 vůči
  produkčnímu Saved v2. Schválení těchto změn a merge zůstávají na Radimovi.

![Průběh času týdne, verifikace historie a RSS v obou populacích](experiment_gen2_k27/curves.png)

Propad po přechodu sezony připadá na dva týdny bez odehraných zápasů.
Přechodné snížení RSS po novém procesu souvisí i s alokátorem. Srovnávaná
okna mají v rámci každé populace stejné počty zápasů, příkazů a Save.

[Data 256](experiment_gen2_k27/bench256.jsonl.gz) ·
[Data 1 040](experiment_gen2_k27/bench1040.jsonl.gz) ·
[Ověření a souhrn](experiment_gen2_k27/report.py)

## Profil A před změnou

32 hráčů, dvě Edice po čtyřech, týden 4 v první a třetí sezoně po osmi
týdnech. Nejprve proběhly dva týdny s restartem po každém, potom samostatně
16 týdnů ze stejné migrace. Sondu jsem spustil v novém procesu nad kopií
každého vstupu. [Profil A](experiment_gen2_k27/profile-32-A.jsonl) rozděluje
společný dotaz na těla podle vrstev a časuje aktivní validátory. Mění náklady
měřeného kódu. Slouží k hledání příčiny, rychlost celého scénáře měří
samostatný skript bez této sondy.

| Metrika | s0w4, 4 dvojice | s2w4, 20 dvojic |
|---|---:|---:|
| Otevření s inicializací driveru, s | 1,149 | 1,166 |
| Kanonické bajty obou seznamů po rozbalení | 48 261 | 327 657 |
| SQL, rozbalení a SHA těla, ms | 0,254 | 1,077 |
| Striktní dekódování včetně validace Pydantic, ms | 0,921 | 8,881 |
| Další JSON kopie v payloadu, ms | 0,293 | 3,072 |
| Dosažitelné objekty obou seznamů s kopiemi, bajty | 380 521 | 2 319 685 |
| Health včetně přenosu stavu v teplém týdnu, ms | 2,24 | 10,02 |
| Kontrola historie narození a první přihlášky, ms | 1,92 | 13,71 |
| Hash seznamu Health po převodu na slovníky, ms | 0,21 | 0,74 |
| Synchronizace obou oken, ms | 0,16 | 0,32 |
| Šest zápasů sekvenčně, ms | 386,26 | 397,61 |
| Nativní ranking bez vnořené kontroly narození, ms | 1,29 | 5,53 |
| Všechny Save, ms | 53,1 | 64,2 |
| Celý týden včetně Save, s | 0,776 | 0,929 |

Otisk SHA‑256 SQLite pro s0w4 je
`99136b815af20c47d84173e5cc551ba01e8fb398aa3e0e6deedc394d585ad6da`
a pro s2w4
`cd1a27a0a2be784f332fc2f2689a1ea79b7fd41d578f95272ce5b291105c348e`.

Velikost grafu je odhad `sys.getsizeof` se sdílenými identitami započtenými
jednou. Neobsahuje režii alokátoru. U otevřeného L5 jsou oba seznamy již
v paměti. Běžný týden je znovu nečte z disku. Dvakrát, v Preview a Execute,
však validuje prefix a vytváří hash celé historie Health. Tady dává smysl
nahradit opakované zpracování všech hráčů ověřením nového týdne.

## Jak se změnil stav a důkaz

1. Migrace, starší revize L5 i příkazy před prvním skutečným přechodem
   zůstávají v původním rozložení. První Week nebo Season Transition
   projde plnými validátory a uzavře prefix obou seznamů. Každý další
   přechod uzavře dosavadní hlavu. Zápis těla, segmentu, souhrnu, příkazů
   a přesun ukazatele sdílejí stávající transakci Save. Před potvrzením
   jsou změny v paměti a příkazy v žurnálu.
2. `k27.py` používá `ClosedSeq`, `_Sink` a původní manifesty L5 pro
   `lifecycle.states` a `health.states`. V paměti zůstává jedna dvojice
   a její kopie v payloadu. Počet logických položek a akumulátor jejich
   kanonických otisků pokrývají celý seznam. Při každém přechodu se kontrolují
   pořadí, návaznost, Run, Branch, počáteční svět a vazba Health na Lifecycle.
3. SHA‑256 historie Health se rozšiřuje postupem K‑24 přes kanonické UTF‑8
   bajty od otevírací závorky pole. Souhrn zahrnuje jen uzavřenou část.
   Aktuální a nový stav, čárky a koncová závorka dávají stejný původní hash.
   Ověřuje se typ, délka a rozložení kontextu a počet uzavřených položek.
   Přetrvává závislost na ABI OpenSSL a pořadí bajtů. Přenositelný formát
   kontextu je otevřené rozhodnutí.
4. Důkaz `calendar_native_birth_replay_proof.v1` zahrnuje všechny otisky
   Lifecycle, událostí narození a přihlášek i přijatá ID. Pro novou hranu
   se znovu odvodí narození, Turn Pro a výsledný Lifecycle. Starší přihlášky
   váže SHA v původním pořadí. Nové se kontrolují nad tehdejší soupiskou.
   Souhrn drží první týden, identitu podepsaného zdroje a řídkou mapu
   událostí narození včetně zemí hráčů pro Turn Pro.
5. `runtime_l5.py` zapojuje tato pravidla jen do stávajícího izolovaného
   kontextu L5. Zachovává počet zdrojových stavů Health, původní otisky
   a význam změn v účtence. Kód používá dočasné náhrady funkcí stejně
   jako původní L5. Předpokládá jediného řidiče simulace v procesu.
   Paralelní workery počítají zápasy se stávajícím přenosem JSON.
6. `l5audit.py` prochází i historii, která po Restore zmizí z aktuální větve.
   Při replayi lze před prvním spuštěním K‑27 přehrát běžné týdny L5.
   Přechod na původní rozložení z K‑27 je přípustný přes Restore staré
   revize. Otevření nové revize bez `G2_K27=1` se odmítne. Pro návrat
   k původnímu enginu je nejjednodušší použít oddělenou výchozí kopii.

### Návrh ke schválení a meze důvěry

**Nový fyzický kontrakt** `g2.l5.closing.k27.v1` mění rozdělení obou
manifestů na uzavřenou část a okno, jejich kořeny, sekce souhrnu
`closed`, `closing_policy`, `k27`, hash souhrnu, kořen hlavičky a
`parent_root` potomků. Struktura logických položek a checkpoint zůstávají
původní. **Změna způsobu dokazování** spočívá v důvěře v ověřený prefix
mezi audity. K‑27 neřeší starší odchylky L5 včetně K‑13, K‑16, K‑21,
K‑23 a K‑28. Fork odděluje ukazatele nad společnou sportovní identitou.

| Operace | Rozsah kontroly |
|---|---|
| Otevření | Kořen a manifesty, adresáře segmentů obou vrstev včetně stránek, návaznost a akumulátor, živý pár, událost týdne a SHA historie Health |
| `history_at(i)` | Adresáře a vyžádaná dvojice, SHA uložených těl, striktní dekódování, předchůdci a vzájemné vazby. Starší modely v cache nezůstávají |
| `audit_history` a Restore cíle K‑27 | Postupně všechna uložená těla, přirozený přenos Health, SHA prefixu, přihlášky a odvozená fakta o narození |
| `audit_checkpoint` | Nezávislý výpočet produkčního otisku z úplných kanonických bajtů událostí včetně zápasů |
| Úplný `replay_audit` od migrace | Znovuprovedení kroků K‑20 a porovnání manifestů, souhrnu, kroků a otisků, včetně kontroly uložených dvojic na hranicích Restore a na konci |

Nečtené staré tělo může mít poškozené bajty, přesto lze otevřít aktuální stav.
Jeho čtení, audit i obnova cíle obsahujícího takové tělo musí selhat.
Soubor s kompletně přepočítanými hashi vyžaduje důvěryhodnou migrační bázi
a replay. Běžný start ani kotva K‑26 bez klíče nenahrazují tuto kontrolu.
Ověření starých událostí už není součástí každého přechodu.

Práce nad hráči pro nový týden a velikost živé dvojice závisí na populaci.
Dál se procházejí otisky týdnů, přihlášky a události narození. Samostatně
rostou data rankingu a zrcadla. Čtení jednoho páru prochází adresář
o velikosti O(počtu týdnů). Stará těla jsou dostupná bez rekonstrukce
celé simulace. Celý engine tím nezískává konstantní paměť ani čas.

## Vstup a metoda

Jedna linuxová instance x86_64 (AMD EPYC 9V45), kvóta 4 CPU, paměť
16 GiB. CPython 3.11.16, výchozí alokátor při porovnání A/B,
SQLite 3.53.1, OpenSSL 3.5.8, Pydantic 2.13.5, pydantic-core 2.46.5,
SQLAlchemy 2.1.4, FastAPI 0.142.4, pytest 9.1.1. Verze Pythonu se liší
od původního reportu fáze 8. Porovnávám výhradně zde naměřená A a B.

### Cena jednorázové přípravy na A

HTTP/SQLite tvorba proběhla přes skutečné Saved v2. Následuje import,
šest týdnů L3 a plně ověřená migrace L5. Tato společná příprava běžela
jednou na každou populaci, částečně souběžně s přípravou a malými kontrolami.
[Log](experiment_gen2_k27/prepare.log) obsahuje i CPU, kořeny a hashe
mezistupňů. [Jednotlivé kroky přípravy](experiment_gen2_k27/prepare-steps.jsonl.gz)
obsahují také průběh RSS a časy malých kontrol. Čas je vnější `time` v sekundách, paměť je zaznamenané maximum
`VmHWM` v KiB. U migrace uvádím i interní čas. Vnější čas zachycuje start i
ukončení Pythonu. Kopírování mezistupňů a závěrečný WAL checkpoint jsou
mimo tyto čtyři součty.

| Hráči | ref-build s / KiB | import s / KiB | šest týdnů s / KiB | migrace vnější (vnitřní) s / KiB | součet s |
|---|---:|---:|---:|---:|---:|
| 256 | 125,718 / 914 348 | 14,427 / 392 612 | 73,663 / 647 684 | 119,252 (113,918) / 3 460 248 | 333,060 |
| 1 040 | 266,640 / 1 929 944 | 36,472 / 859 236 | 225,850 / 1 461 920 | 342,023 (327,856) / 7 934 648 | 870,985 |

Příprava `ready` pro 1 040 hráčů trvala souhrnně 128,417 s. V jejím
následujícím týdnu byl nejdelší jednotlivě logovaný Inspect 2,162 s,
Execute 10,736 s a Save 10,457 s. Migrace 1 040 překročila 120 s.
Souhrnné časy celé přípravy a celých týdnů zahrnují více operací.

| Hráči | Základna L5 v s0w11 | Bajty | SHA‑256 SQLite po uzavření WAL |
|---|---|---:|---|
| 256 | `g2-drive-000156` | 25 120 768 | `7f0ada96e412348fd4c895ff7881a080f382859ac6beb47c048453278505bd6d` |
| 1 040 | `g2-drive-000268` | 60 538 880 | `c4939b8538841f65e53650adfea32e67e45b9c390c8f01ea737be709589c7c73` |

Oba vstupy mají 25 událostí a 11 dvojic stavů. Počty účtenek jsou
222 a 398. Edice mají po osmi hráčích. Driver připravuje osm, respektive
šestnáct Edic pro příští dostupný termín. Semeno příkazu je 231, semeno
Edice `1000 + 10 × týden + index`. Setup používá
`_deterministic_ids("experiment-gen2-season")`. Při každém pokusu se
ověřuje SHA‑256 předlohy a její nové kopie. Originál je pouze pro čtení.
Při nezávislé rekonstrukci ověřte i logický kořen, fyzické bajty SQLite
mohou záviset na knihovnách a sestavení databáze. V Gitu nejsou databáze.

### Co měří časovaný běh

- `experiment_gen2_k27_bench.py` spouští postupně nové procesy, jednu
  kopii pro každé rameno a nový proces pro každý blok. Před každým
  blokem kontroluje verzi načteného enginu, čistotu sledovaných souborů,
  SHA commitu i měřicího skriptu. `PYTHONHASHSEED=0`. Čtyři původní
  workery L5 s JSON přenosem, bez změny časového limitu mezi rameny.
  Struktura porovnání má zachytit i kolísání výkonu stroje.
- `week.wall` sahá od vstupu do `play_week` po návrat. Zahrnuje kontrolu
  slotů a blockerů, Preview, Execute, Save i první převod K‑27.
  `save` je součet volání Save za týden. `transition` obsahuje Preview
  a Execute přechodu, `life_history` je vnořená příprava Health a
  ověřování narození. Nezahrnuje samostatné vytvoření SHA seznamu.
  V krátkém profilu je tato operace samostatně.
  `closing` zahrnuje uzavírání všech vrstev L5 včetně Tour.
  `pool_s` je součástí času slotů. Vnořené časy se nesčítají.
- `open.wall` je otevření L5 po startu nového procesu. `from_spawn` u
  otevření měří i start a importy od zavolání procesu. Poslední proces
  pouze otevírá a zavírá. Systémovou cache souborů nevyprázdňuji.
  `complete.seconds` zahrnuje zkopírování, starty, běh, uzavření workerů,
  checkpointy WAL, kontrolu výsledků i závěrečný reopen. Pro cenu od
  prázdného stroje přičtěte jednorázovou přípravu z tabulky výše.
- CPU rodiče je součet `process_time` procesů v záznamech `closed`.
  CPU workerů je součet přírůstků uživatelského a systémového času
  v `/proc` během týdnů. Peak RSS rodiče je nejvyšší zaznamenané linuxové
  `VmHWM`. Součet individuálních maxim workerů je oddělený údaj.
  Nesděluje současnou spotřebu všech procesů. Konečná velikost SQLite
  je po `wal_checkpoint(TRUNCATE)` bez kompakce. `db_wal_bytes` zachycuje
  soubor i WAL během běhu.
- Před prvním B jsem určil dvě okna po pěti teplých týdnech podle
  **začátku** týdne, s0w12–16 a s0w45–49. Obě leží uvnitř bloků
  a před přechodem sezony. Pro každý pokus uvádím aritmetický průměr.
  První týdny bloků, přechod a týdny s jiným počtem příkazů zůstávají
  ve všech celkových časech. Dvě opakování na variantu umožní posoudit
  směr a rozptyl, neposkytují spolehlivý interval pro malý rozdíl.
- Po každém bloku se porovnají identity po otevření, postup týdnů,
  počty příkazů, Save, zápasů, přenos, události, účtenky, celý checkpoint
  a Tour, oba akumulátory stavů a SHA posloupnosti příkazů s oběma
  otisky po každém kroku. Nesoulad ukončí běh s prvním rozdílem.
  Restart v rámci daného pokusu musí zachovat i fyzický root.

## Naměřené časy, paměť a úložiště

Obě série A/B/B/A skončily bez neshody, všech 48 procesů se ukončilo
s kódem 0. Každý pokus prošel jedním Season Transition, bez restartu
workerů či přesunu jejich práce na rodiče. Ve 396 týdnech celkem proběhlo
23 936 příkazů, 14 976 Save a 31 360 zápasů včetně opakování.
Při dvou výpadcích spojení s konzolí v 01:04 a 04:07 UTC běžel
na stroji dál tentýž proces s PID 6184. Žádný pokus se nevracel zpět
ani nezačínal znovu. Po ukončení byly znovu ověřeny obě vstupní SHA‑256.

| Hráči | Interval UTC | Týdnů na pokus | Příkazů | Save | Zápasů | Zápasů / příkazů / Save v každém z vybraných týdnů |
|---|---|---:|---:|---:|---:|---:|
| 256 | 11. 12. 22:48 – 12. 12. 00:20 | 52 do s1w11 | 2 202 | 1 402 | 2 800 | 56 / 44 / 28 |
| 1 040 | 12. 12. 00:20 – 04:45 | 47 do s1w6 | 3 782 | 2 342 | 5 040 | 112 / 84 / 52 |

| Hráči a revize | Hodnota | SHA‑256 |
|---|---|---|
| 256 `g2-drive-001558` | checkpoint A = B | `723dc09a34186569c4a84ad9118528b3c46f4778e7cd470a17d8f753cf3b77e5` |
| 256 | kořen 1A = 4A | `dee656ee59a5703d8475fa4c39e19d8c2bba6fd25a475f07904bfee92e769bcb` |
| 256 | kořen 2B = 3B | `51010d8fc5ab2546921eccb291a06ace75f70792693a803a5c4e43538c66f385` |
| 1 040 `g2-drive-002610` | checkpoint A = B | `f63e20bcc1e04126320cf998bbcc58e9d5cf08543aaaca369173533c8dee78a7` |
| 1 040 | kořen 1A = 4A | `dfd00ca04bc116eaec2f268f5109d267371bcc840c76cbc2e52f0cff54e24108` |
| 1 040 | kořen 2B = 3B | `4aba04b956a686045d54072ac50d660a6590302404a4d86c7f484fdb91aa37c9` |

Změna je `(průměr B / průměr A − 1) × 100`. Přírůstek je hodnota
v pozdním okně minus hodnota v časném okně. Srovnání zahrnuje skutečný
vývoj sezony i restartování. Nelze jím izolovat vliv délky samotné historie
od postupné změny velikosti vstupů rankingu a slotů.

### Průměr dvou běhů na variantu

| Metrika | 256 A → B | změna | 1 040 A → B | změna |
|---|---:|---:|---:|---:|
| Běžný týden 12–16, s | 13,45 → 12,98 | −3,5 % | 44,37 → 44,66 | 0,7 % |
| Běžný týden 45–49, s | 36,80 → 34,84 | −5,3 % | 117,51 → 114,13 | −2,9 % |
| Přírůstek času týdne, s | 23,34 → 21,86 | −6,3 % | 73,15 → 69,47 | −5,0 % |
| Kontroly 12–16, ms | 107,8 → 20,4 | −81,1 % | 354,6 → 52,4 | −85,2 % |
| Kontroly 45–49, ms | 697,6 → 79,1 | −88,7 % | 1 836,0 → 173,3 | −90,6 % |
| Uzavření všech vrstev 45–49, ms | 4,3 → 27,5 | 541,3 % | 7,9 → 53,3 | 572,3 % |
| Přechod týdne 45–49, s | 1,466 → 0,821 | −44,0 % | 4,198 → 2,421 | −42,3 % |
| Sloty 45–49, s | 26,44 → 25,47 | −3,7 % | 87,22 → 86,14 | −1,2 % |
| Season Transition, s | 1,546 → 0,880 | −43,1 % | 4,614 → 2,633 | −42,9 % |
| Všechny přechody, s | 58,08 → 35,41 | −39,0 % | 153,72 → 99,09 | −35,5 % |
| Všechny Save, s | 60,33 → 60,78 | 0,7 % | 145,16 → 145,05 | −0,1 % |
| Poslední reopen, s | 3,045 → 2,302 | −24,4 % | 5,429 → 3,827 | −29,5 % |
| Poslední reopen včetně startu, s | 3,446 → 2,803 | −18,7 % | 5,988 → 4,230 | −29,4 % |
| Reopen, rozbalené MiB | 21,61 → 14,05 | −35,0 % | 50,51 → 28,05 | −44,5 % |
| Reopen, peak RSS MiB | 303,2 → 238,9 | −21,2 % | 573,6 → 378,4 | −34,0 % |
| RSS 12–16, MiB | 607,7 → 589,6 | −3,0 % | 1 154,9 → 1 115,7 | −3,4 % |
| RSS 45–49, MiB | 900,0 → 861,3 | −4,3 % | 1 888,3 → 1 737,6 | −8,0 % |
| Přírůstek RSS, MiB | 292,3 → 271,7 | −7,0 % | 733,4 → 621,9 | −15,2 % |
| Peak RSS rodiče, MiB | 1 033,7 → 981,5 | −5,1 % | 2 232,5 → 2 059,1 | −7,8 % |
| CPU rodiče a workerů, s | 2 206,7 → 2 170,8 | −1,6 % | 6 930,0 → 6 794,0 | −2,0 % |
| Celý běh se starty, s | 1 388,3 → 1 356,4 | −2,3 % | 4 017,7 → 3 917,7 | −2,5 % |
| Včetně společné přípravy, s | 1 721,4 → 1 689,5 | −1,9 % | 4 888,6 → 4 788,6 | −2,0 % |

### Všechna opakování

| Pokus | Čas se starty s | Týdny Σ s | CPU rodič s | CPU workery s | Save Σ s | Přechody Σ s | Kontroly Σ s | Uzavírání Σ s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 256 1A | 1 408,158 | 1 391,378 | 1 092,756 | 1 147,360 | 61,093 | 58,671 | 26,043 | 0,213 |
| 256 2B | 1 367,560 | 1 351,782 | 1 058,383 | 1 133,000 | 61,143 | 35,606 | 3,183 | 1,131 |
| 256 3B | 1 345,322 | 1 330,383 | 1 043,795 | 1 106,400 | 60,409 | 35,213 | 3,158 | 1,131 |
| 256 4A | 1 368,470 | 1 351,938 | 1 065,301 | 1 108,020 | 59,563 | 57,497 | 25,559 | 0,204 |
| 1 040 1A | 4 033,340 | 3 993,604 | 2 985,066 | 4 004,420 | 144,829 | 154,737 | 58,985 | 0,361 |
| 1 040 2B | 3 917,157 | 3 886,155 | 2 897,048 | 3 899,540 | 144,824 | 99,178 | 5,998 | 1,993 |
| 1 040 3B | 3 918,149 | 3 887,095 | 2 898,448 | 3 892,890 | 145,267 | 99,010 | 5,975 | 1,913 |
| 1 040 4A | 4 001,987 | 3 961,286 | 2 981,366 | 3 889,160 | 145,491 | 152,696 | 57,454 | 0,342 |

| Pokus | Týden časný s | pozdní s | Kontroly časné ms | pozdní ms | Týden s přechodem sezony s | jen přechod s | Nejdelší týden s | Týdnů nad 120 s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 256 1A | 14,236 | 37,271 | 112,25 | 696,27 | 37,846 | 1,567 | 43,360 | 0 |
| 256 2B | 13,107 | 34,741 | 20,30 | 78,52 | 35,618 | 0,834 | 41,449 | 0 |
| 256 3B | 12,857 | 34,946 | 20,51 | 79,71 | 35,963 | 0,925 | 44,286 | 0 |
| 256 4A | 12,672 | 36,321 | 103,32 | 698,85 | 36,737 | 1,525 | 42,683 | 0 |
| 1 040 1A | 44,312 | 118,665 | 357,57 | 1 820,65 | 124,322 | 4,616 | 134,205 | 8 |
| 1 040 2B | 44,880 | 113,544 | 52,37 | 173,62 | 121,981 | 2,600 | 129,879 | 5 |
| 1 040 3B | 44,439 | 114,710 | 52,35 | 172,93 | 123,773 | 2,665 | 131,170 | 5 |
| 1 040 4A | 44,423 | 116,362 | 351,68 | 1 851,42 | 125,237 | 4,612 | 135,313 | 7 |

| Pokus | Peak KiB | Σ maxim workerů MiB | Poslední reopen s | od startu s | peak KiB při reopen | Všechna otevření s | DB bajty |
|---|---:|---:|---:|---:|---:|---:|---:|
| 256 1A | 1 056 628 | 862 | 2,991 | 3,386 | 310 548 | 11,053 | 683 196 416 |
| 256 2B | 1 004 920 | 855 | 2,360 | 2,972 | 244 676 | 9,671 | 683 102 208 |
| 256 3B | 1 005 096 | 870 | 2,243 | 2,633 | 244 520 | 9,585 | 683 102 208 |
| 256 4A | 1 060 420 | 868 | 3,099 | 3,507 | 310 472 | 10,894 | 683 196 416 |
| 1 040 1A | 2 288 192 | 1 856 | 5,386 | 6,127 | 587 284 | 28,159 | 1 601 777 664 |
| 1 040 2B | 2 109 400 | 1 804 | 3,970 | 4,390 | 387 464 | 21,744 | 1 601 802 240 |
| 1 040 3B | 2 107 616 | 1 823 | 3,685 | 4,070 | 387 580 | 21,668 | 1 601 802 240 |
| 1 040 4A | 2 283 912 | 1 823 | 5,472 | 5,849 | 587 420 | 29,164 | 1 601 777 664 |

Nad 120 s se dostaly jen celé týdny s 1 040 hráči. Jednotlivý slot, přechod ani Save se na tuto hranici nedostal. I součty těchto operací v každém týdnu a zbývající čas týdne leží pod ní. Zde je úplný výčet podle výchozího týdne.

- 1A  s0w48 (120,33 s), s0w49 (121,90 s), s0w50 (124,40 s), s0w51 (120,36 s), s0w52 (124,32 s), s1w3 (126,56 s), s1w4 (130,59 s), s1w5 (134,20 s)
- 2B  s0w50 (121,45 s), s0w52 (121,98 s), s1w3 (121,84 s), s1w4 (127,03 s), s1w5 (129,88 s)
- 3B  s0w49 (120,06 s), s0w52 (123,77 s), s1w3 (125,66 s), s1w4 (128,95 s), s1w5 (131,17 s)
- 4A  s0w49 (121,57 s), s0w50 (125,03 s), s0w51 (120,79 s), s0w52 (125,24 s), s1w3 (126,11 s), s1w4 (131,46 s), s1w5 (135,31 s)

### Dodatečná kontrola se stejnou dobou od restartu

Původní okna mají stejnou pozici v sezoně mezi A a B. Časný a pozdní
úsek však nezačínají stejně dlouho po spuštění Pythonu. Po skončení
měření jsem proto zvlášť srovnal první a poslední **celý** blok běžných
týdnů před změnou sezony. V obou blocích jsem vynechal jen první týden.
Druhý týden porovnávám s druhým, třetí se třetím a tak dále. Všechny
porovnané týdny mají v rámci populace stejný počet zápasů, příkazů a Save.

| Hráči | Začátek a konec sezony 0 | Přírůstek RSS A → B | Přírůstek času týdne A → B | Z toho přechod A → B | Z toho kontroly A → B |
|---|---|---:|---:|---:|---:|
| 256 | w12–23 a w38–49 | 214,8 → 196,5 MiB (−8,5 %) | 17,46 → 15,68 s | 0,787 → 0,348 s | 465 → 45 ms |
| 1 040 | w12–18 a w44–50 | 710,4 → 602,6 MiB (−15,2 %) | 69,70 → 66,47 s | 2,371 → 0,878 s | 1 496 → 118 ms |

Také v této kontrole je v obou opakováních B přírůstek RSS, času týdne
i přechodu menší než v obou opakováních A. Rozdíl v době od restartu
tedy sám o sobě nevysvětluje naměřený směr. Jde o jiný výběr ze stejných
dat. Nepřidává další nezávislá opakování. Výpočet po jednotlivých bězích
vypíše [kontrolní skript](experiment_gen2_k27/check_evidence.py).

## Ověření výsledku a nezávislé kontroly

### Co se opravdu porovnávalo

Krátký běh používá skutečný `_Driver` a příkazy služeb s potvrzením,
SQLite žurnálem a Save. `experiment_gen2_k27_check.py` zaznamenává u
každého příkazu SHA‑256 kanonických bajtů celého requestu, Preview a
výsledku, checkpoint, Tour a počet i akumulátor každé sekvence. Tyto
závazky zahrnují i pořadí současných událostí, zápasy s rally, výsledky,
ranking a účtenky. Každou hlavičku čte přes její fyzický kořen. Při
logickém porovnání nahrazuje rozdělení obou seznamů druhem, počtem a
akumulátorem všech položek. Vynechává právě `parent_root` a z fyzického
souhrnu politiku uzavírání, `k27` a oba adresáře uzavřené historie.
Identita předchůdce zůstává. Vstupní časy se nenormalizují.

Po otevření a po týdnech načítá každou historickou dvojici a porovnává
její kanonické bajty s uloženými. Mimo upravený kontext nad úplnou historií
znovu počítá `prepare_native_health_history`,
`verify_calendar_native_birth_history` a SHA pole Health. Původní
checkpoint ověřuje nezávisle pomocí `hashlib`. Úplné načtení pro tuto
kontrolu je záměrně mimo časovanou simulaci.

- **32 hráčů, osm týdnů v sezoně.** Čtyři týdny, nový proces, tři týdny
  a zkouška větví. Shoda 87 příkazů včetně 14 slotů a Season Transition,
  67 Save, 17 kontrol historie. SHA rozbalené
  [shodné stopy](experiment_gen2_k27/trace-short.jsonl.gz)
  `7b3bc0bc7c3619c24e20c17b47083e584c4702db488cfbd52f20ab5b196c0c13`.
  Po zopakování na pinovaných SHA a na opraveném C se shoda potvrdila.
  Když na C příznak `G2_K27` v prostředí vůbec nebyl, byla koncová
  databáze bajt po bajtu shodná s A. Se zapnutým příznakem byly bajtově
  shodné databáze B a C. [SHA‑256 všech čtyř stop a databází](experiment_gen2_k27/optin.sha256).
  Obě větve samostatně dohrály týden bez posunu HEAD druhé větve.
  Restore na první uložený přechod i na migrační bázi prošel včetně
  pokračování. K‑20 od migrace prošel pro ukazatel `branch` (60 revizí,
  74 příkazů) i pro `alternate` (49 revizí, 64 příkazů).
- **16 hráčů, šest týdnů v sezoně, dvě uzavřené části na stránku.**
  Poškození bajtů i smazání stránky, segmentu nebo těla na obou vrstvách,
  celkem dvanáct variant. Kontroly je odmítly na odpovídající úrovni.
  Restore se špatným tělem neposunul HEAD. Ztrátu starého těla pouze
  v části historie opuštěné po Restore zjistil plný replay u obou vrstev.
  Otevření obnovené kratší historie zůstalo funkční a pozdější týden
  z ní nebyl dostupný. Po přepočítání kořene s vymyšleným závazkem
  přihlášek selhal audit historie i replay. Změnu jednoho bitu kontextu
  SHA Health při přepočítaném kořeni odmítlo už otevření, protože hash
  nesouhlasil se záznamem v checkpointu. Zkouška pokrývá vypnutý příznak,
  přerušení po žurnálu Season Transition a opakování potvrzeného příkazu.
- **Skutečné narození v šestém týdnu**, osm týdnů v sezoně. Počet hráčů
  se zvýšil ze 16 na 17. Historie před narozením obsahuje 16 hráčů.
  Plné ověření A′ a segmentované B používají stejné soukromé zrcadlo
  z podepsaných řádků a dávají shodnou stopu. Ověřeno i replayem po 34 příkazech a 26 revizích.
  Tato doplňková zkouška má jinou kontrolu než hlavní A/B. Důvod je níže.

- **Dalších 69 týdnů, 32 hráčů, kalendář 52 × 3.** Kontrola A
  proti opravenému C. SHA původní SQLite
  `5465efcae5e4110174192a0b4e73cc3b6b3d3e37035c9d87b3ef7910d384b651`.
  Nový proces po 60 a po 65 týdnech, poté další čtyři týdny.
  U obou vrstev se tak ověřilo otevření těsně před i po naplnění
  výchozí stránky 64 segmentů a čtení všech předchozích dvojic.
  [Uložení obou vrstev](experiment_gen2_k27/pages.jsonl) na C
  přešlo od 60 segmentů bez stránky přes jednu stránku a jeden nový
  segment po jednu stránku a pět nových segmentů.
  Shoda 857 příkazů, 597 Save,
  72 úplných kontrol historie i replaye obou ramen.
  SHA rozbalené [stopy](experiment_gen2_k27/trace-long.jsonl.gz)
  `84eaa125bda10427ff78ad3d378e5810806c6c32c3b051d77970bdae4ace9dc4`.

### Kontrola uložených výsledků 1A a 2B

Po obou sériích vznikly soukromé kopie výsledných souborů. Pro každou
populaci se shoduje celá posloupnost logických hlaviček včetně migrace. Ověřil jsem
i fyzickou návaznost každé hlavičky na předchozí kořen.
Pro oba konce byly přečteny a ověřeny všechny uložené příkazy, všechny
dvojice stavů, úplný důkaz narození, historie Health a původní checkpoint
z celé řady událostí. Na obou stranách také dvakrát prošlo čtení uzavřené
účtenky, Edice, rankingu a historického zápasu včetně detailu (584 938
znaků). Na B navíc prošel audit uložených segmentů K‑27.

| Hráči | Hlaviček | Příkazů | Událostí | Dvojic | Živé modely a kopie A → B v bajtech |
|---|---:|---:|---:|---:|---:|
| [256](experiment_gen2_k27/review-256.jsonl) | 1 403 | 2 202 | 227 | 63 | 56 706 497 → 1 018 107 |
| [1 040](experiment_gen2_k27/review-1040.jsonl) | 2 343 | 3 782 | 207 | 58 | 176 099 885 → 3 306 674 |

Digest posloupnosti dvojic `[ID revize, logický SHA]` včetně LF za každou
dvojicí je u 256 `b28077ef4d21fdad771b153398843c22d0a9c088dc42f8d94eeec468958aa164`,
u 1 040 `e69443f44767e31789674935711143511cc00fa3560eef69c0c276cfadc06967`.
Soubory s logickými otisky revizí A a B pro každou populaci se shodovaly
i bajt po bajtu při porovnání přes `cmp`. Další pokusy 3B a 4A prošly
stejnými kontrolami uvnitř benchmarku a porovnáním fyzických kořenů
s prvním během vlastní varianty.

**Navíc prošel [úplný K‑20 pro 1 040 hráčů v běhu 2B](experiment_gen2_k27/audit-1040-2B.jsonl).**
Z ověřené migrační báze `g2-drive-000268` bez kotvy se
znovu provedlo 3 782 příkazů včetně 5 040 zápasů. Všech 2 342 nových revizí
se shodovalo se záznamem, do poslední `g2-drive-002610`.
Na konci se znovu kontrolovala fyzicky uložená historie obou vrstev.
Výpočet proběhl v jednom procesu L5 se čtyřmi workery bez restartů
a bez převzetí práce rodičem. Trval 3 674,604 s a maximum rodiče
bylo 2 093 616 KiB. Jde o kontrolu správnosti, čas do porovnání
A/B nevstupuje. Na zbývajících velkých kopiích se K‑20 znovu nespouštěl.

## Nalezené chyby, odchylky a návrat po selhání

1. **Pilot měřidla.** [První pokus](experiment_gen2_k27/pilot-32-failed.jsonl)
   na `744628c825d79160aa4e214198b06dfc13ba61e1` skončil v prvním A.
   Celočíselný časovač `self.transition` skryl metodu stejného jména.
   Výsledek `TypeError` před dokončením prvního týdne, otevření od startu
   1,580 s, VmHWM 177 848 KiB. Po přejmenování na `transition_wall`
   [druhý pilot](experiment_gen2_k27/pilot-32.jsonl.gz) na B prošel
   (A / B, tři týdny v blocích 2 + 1 a závěrečné otevření, celkem
   8,823 / 8,090 s). Pilot nevstupuje do odhadu efektu.
2. **První nesoulad krátkého testu.** Při opakování potvrzeného příkazu
   byl první rozdíl `result.impact.ages`. Další pole byla
   `retired_player_ids`, `admitted_player_ids`, `health_states`.
   Okamžitý výsledek používá tuple, uložená JSON účtenka poskytuje list.
   U nezměněného A i B je SHA celého kanonického výsledku před a po
   obnově `fc37f37b6759493dad743f68bca96e4c52733d457799a70d021defc97f37fb81`.
   Oprava testu používá úplný kanonický JSON. Výchozí běh 30 prošlo,
   jeden selhal, opakování 31 prošlo. Test narození byl přidán a spuštěn
   ještě samostatně.
3. **Zdroje narození.** Produkční Save odmítl dodatečné podepsání zdroje
   ve čtvrtém týdnu, protože se rozcházela historie zápasů a vývoje
   (`Native sporting week differs from genuine match counts/development`).
   Podepsání v setupu už ve druhém týdnu před prvním nativním přechodem
   prošlo. SHA L5 `0dd7dbc9114c25c91c4814fd4b02e1a20950b8502c05b8094e43ac70f593dd72`.
   Původní A bez živých řádků `RunProspectModel` odmítlo přechod ze
   čtvrtého týdne (`Saved Revision prospect source is missing from the live Run`).
   Po doplnění řádků chyběl při kontrole blockerů živý Lifecycle
   (`NoneType.run_id`). **Další návrh ke schválení** v B promítá pouze
   podepsané řádky do soukromého zrcadla, nechá je porovnat původním
   validátorem a zpřístupní mu aktuální Lifecycle. Analogická plná
   kontrola A′ má tento adaptér zapnutý a uzavírání dvojic vypnuté.
   Ve velkých měřeních nedošlo k žádnému narození.
4. **[Opakovaný Save po rollbacku](experiment_gen2_k27/rollback.jsonl).** Na kopii původního L5 po dvou týdnech
   (SHA `eb52a61c3c026fb89b51ca0fdf4bd3bc8c9efaffa0c29d09bffd545cd7862065`)
   jsem zapnul K‑27 uprostřed historie. Po prvním přechodu zůstává v A
   přes slabé reference dosažitelných všech 12 starých modelů. V B se
   všech 12 uvolnilo. Čtení každé dvojice i replay po 23 příkazech prošly.

   Poté jsem po stejném přechodu, těsně před Save, nastavil
   `G2_FAULT=save_after_entries`. Po výjimce jsem jej odstranil a zopakoval
   Save ve stejném objektu. Původní A i měřené B předčasně ztratily
   obsah `_Sink.pending`. První chyba při otevření byla
   `Blob 1250cbdbff2c is missing`. B mělo jen 186 místo 211 blobů, i když
   kořen `8ec5d9e57ea5840ecc967fcdc4ca88dfbcf46532fc063a37fb6e20dd6d428c9a`
   byl identický s bezchybnou revizí. Samotné porovnání kořenů takový
   problém nezachytí. Restart před opakováním Save obnovil v obou režimech
   jeden záznam z deníku a celý replay prošel.

   V samostatném commitu **C** `7df9b3e8a14a587eac36126d11161f1fecb26ab6`
   drží opt-in režim odkazy na připravené bloby a indexy do konce transakce.
   Po rollbacku je lze znovu použít. Po opakování na C je shodný obsah
   všech šesti tabulek s čistou revizí B. Zkouška pokrývá i zamčenou
   databázi, selhání po zápisu revize a těsně před COMMIT, nový proces
   po úspěšném zápisu a odmítnutí duplicitního Save. Původní režim L5
   zůstává kontrolou se stejným omezením. V A nebo v měřeném B po takové
   chybě znovu otevřete poslední potvrzenou revizi a obnovte draft ze
   žurnálu ještě před dalším Save. V časovaných bězích A/B žádný Save neselhal.
   **Hlavní série měří výhradně A a B.** Dodatečná ochrana C prodlužuje
   život již připravených objektů do potvrzení zápisu a může ovlivnit
   okamžitou špičku paměti. Proto ji níže ověřuji samostatně.

## Oddělená kontrola nákladu opravy C

Jeden další běžný týden s1w6 → s1w7, 1 040 hráčů,
16 Edic po osmi, 112 zápasů, 84 příkazů a 52 Save.
Vstup už používá K‑27 a pochází z konce druhého pokusu **2B**.
SHA‑256 SQLite `eec1db7f7df510a4db6eed4ec0044141339b50d13dd8056ce63c333c3252f625`.
Po všech předchozích kontrolách následovaly na témže stroji postupně
čtyři kopie v pořadí B/C/C/B. Každou otevřel nový proces a po jednom
týdnu a uzavření WAL ji ověřil další proces. Pro obě varianty platí
stejné nastavení jako u B v dlouhém běhu včetně původních čtyř workerů.
V tomto týdnu jsou v čase také starty workerů. Celkem zahrnuje i novou
kopii a ověření bajtů. [Všechna měření](experiment_gen2_k27/after-1040.jsonl).

| Pokus | Otevření s | Týden s | Save Σ s | Reopen s | Peak rodiče KiB | SQLite bajty | Celkem s |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1B | 3,864 | 132,939 | 5,377 | 3,473 | 2 071 016 | 1 651 404 800 | 149,646 |
| 2C | 3,343 | 129,287 | 5,100 | 3,439 | 2 061 736 | 1 651 404 800 | 143,828 |
| 3C | 3,354 | 129,156 | 5,127 | 3,473 | 2 102 920 | 1 651 404 800 | 142,627 |
| 4B | 3,314 | 128,122 | 5,310 | 3,603 | 2 119 752 | 1 651 404 800 | 142,560 |

Ve všech čtyřech pokusech se shodují i fyzické kořeny až po nový
`g2-drive-002662` s kořenem
`5c7c89c9fab0bd34b805126446dcb00ecdd2b0d89b9af99a74f024a88ab1e9ac`.
Shodný checkpoint `f6b8fcb86e20e9dcb4c710e5b4004c57004f0d0ac0723dc6c9ec86128416ae92`.
Průměr B → C pro Save je 5,343 → 5,113 s, peak rodiče 2 046,3 → 2 033,5 MiB,
celý týden 130,531 → 129,222 s. Tento krátký test ověřuje, že C umí pokračovat
nad skutečným výstupem B. Dvě opakování jediného týdne se studeným
startem nedokládají dlouhodobý výkon opravené verze.

Po uzavření všech čtyř databází se shodovala
[SHA‑256 celých souborů](experiment_gen2_k27/after-1040.sha256),
`5e817214156427d4268e3638c4142c593d70a415345e64022c76a43be8c60464`.
Na kopii výsledku 2C jsem znovu [ověřil uložení](experiment_gen2_k27/review-after-1040.jsonl)
všech 2 395 hlaviček, 3 866 příkazů
a 59 dvojic, původní checkpoint, důkaz narození
a historické čtení. Posloupnost logických otisků 2B z hlavní série
je přesným prefixem nového výstupu 2C.

## Stav dalších kontrol

- `GITHUB_EVENT_NAME=k27_acceptance python -m pytest tests/experiment_gen2 --durations=5`
  na `0b5d08c1f131181a99006e47a7eea3173c0e016a` se stejným kódem
  enginu jako C. [Výpis](experiment_gen2_k27/pytest.txt) uvádí
  **39 úspěšných testů** za 167,78 s,
  441 upozornění SQLAlchemy na starší podpis `PoolEvents.reset`.
- [Původní matice L5](experiment_gen2_k27/matrix.jsonl) s `G2_K27=1`
  na C, na stavu s0w8 před přechodem sezony,
  SHA‑256 `9fd2c6f3a44172288ea8ae347de3762b37ff9f38a0d60b980dec7cc091816c0a`.
  **22/22 podle očekávání**. Zahrnuje souběžný Save, tři pády procesu,
  nedostatek prostoru a paměti, kompakci xz, záměnu obsahu, opakování
  příkazu, bránu zápisu i podvrženou kotvu. Poslední případ je důkaz
  známého omezení K‑26. Soubor s přepočteným rankingem i kotvou projde
  zkráceným replayem. Plný replay od migrace jej odmítá.
- Ruff na změněných modulech, skriptech a testech a `git diff --check`
  bez nálezu. Lokálně proběhly simulace i následné kontroly.
  Na GitHubu prošlo Fast CI na [měřeném B](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48892358886),
  [opravě C](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48933136176)
  i [rozšířených testech](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48935960221).
  [První běh profilu](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48889312031)
  byl zrušen po dalším pushi.
- Neproběhla produkční akceptace, plná regresní sada, L4 nad tisícem
  hráčů, více celých sezon nad 1 040 hráči ani nezávislá série FAX.
  Vynechané kontroly draftu se za průchod nepočítají.

### Doporučené pokračování

Nejprve rozhodnout o důvěře mezi dvěma úplnými audity, reprezentaci
stavu SHA a povoleném zdroji pro kontrolu narození. Pro další měření
ponechat A a použít C nad týmž vstupem s delším kalendářem založeným
už při tvorbě fixture. Po přechodu stránky 64 segmentů se vyplatí sledovat
odděleně přenos a dekódování hráčů, průchod adresářem segmentů a ověřování
přihlášek. Vlastník může samostatně rozhodnout také o opravě opakovaného
Save pro původní L5. Zde je tato změna omezena na K‑27.
