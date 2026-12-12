# Kam připadá čas rodiče

[Závěr a čisté srovnání](README.md) · **EXPERIMENT — DO NOT MERGE**

V [#2106](https://github.com/Jasmetk0/squash-tour-beta/blob/ba30c99a920fd3a79820d32ef4aaef86bb7506eb/docs/diagnostics/experiment_gen2_slot_returns/README.md) byl v jednom profilovaném D čas Preview + Execute 16,2849 s a zbytek mimo `SlotPool.accept_slot` 10,2392 s (10,2288 s CPU). Rekonstrukce stejné hranice na stejném S1W6 dává 10,5644 s z 16,8482 s, tedy 62,7 %. Původní běh neměl časovače uvnitř tohoto zbytku. Členění níže je nové přímé pozorování. Žádné dílčí časy nejsou přepočteny tak, aby součet vyšel na 10,2392.

![Pět nepřekrývajících se částí času rodiče ve variantě D](outside.svg)

První dvojice pruhů slučuje vlastní čas přípravy a aplikace slotu s dekódováním vstupů. Čtvrtá slučuje validaci Tour se zbytkem synchronizace oken. Podrobné hodnoty jsou níže.

## Hranice průchodu D

[Časové úseky 64](late-spans.jsonl) · [Časové úseky 32](semi-spans.jsonl) · [Ovladač](../../../scripts/experiment_gen2_parent_profile.py)

| Fáze | 64 s | CPU s | Max. MiB | 32 s | CPU s | Max. MiB |
|---|---:|---:|---:|---:|---:|---:|
| Preview | 1,7077 | 1,7073 | 698,2 | 0,2776 | 0,2776 | 979,0 |
| Execute | 15,1405 | 12,8270 | 1 268,0 | 6,0379 | 4,5588 | 1 065,0 |
| Z toho pool včetně předání | 6,2838 | 3,9726 | | 3,0289 | 1,5536 | |
| **Preview + Execute po odečtení poolu** | **10,5644** | **10,5616** | | **3,2866** | **3,2829** | |
| Save | 0,8929 | 0,8928 | 1 268,0 | 0,2586 | 0,2586 | 1 065,0 |
| Sémantický restart | 25,3105 | 25,2726 | 1 449,3 | 16,1943 | 16,1602 | 1 181,5 |

Čas a CPU v sekundách. CPU měří rodiče včetně jeho vláken. Maxima RSS jsou kumulativní do konce fáze. Nový interpret má vlastní maximum. Rekonstrukce probíhá po ukončení prvního procesu s novým spojením SQLite, bez čištění systémové cache. V profilovaném restartu měříme vytvoření úložiště, poolu bez spuštění procesů a `L5Runtime.open(..., semantic=True)` po importech. Čisté série mají samostatnou hranici startu ovladače popsanou v [README](README.md).

### Rozklad bez dvojího započítání

Každý řádek používá vlastní čas po odečtení sledovaných potomků. Pouze řádek validace slučuje rodiče i jeho dekodéry. Čísla v závorce jsou počty volání. Zaokrouhlení na čtyři místa může změnit součet posledního místa.

| Práce mimo pool | 64 s | CPU s | 32 s | CPU s |
|---|---:|---:|---:|---:|
| Příprava a kontroly `_preview_slot` (2) | 0,8335 | 0,8331 | 0,2184 | 0,2184 |
| Dekodér GlobalSlot před hrou včetně zpětné serializace (3) | 3,4328 | 3,4315 | 0,6974 | 0,6974 |
| Zbytek `_apply_slot` po odečtení poolu, dekodéru a otisků (1) | 0,2274 | 0,2273 | 0,1513 | 0,1513 |
| `cp_fingerprint` včetně rozšíření SHA bez vytvoření textu (6) | 0,1167 | 0,1167 | 0,0181 | 0,0181 |
| **K‑24, převod nové události na kanonický text (1)** | **2,7174** | **2,7173** | **1,1792** | **1,1788** |
| `_validate_tour` (1) včetně 16 autorit Edic a 1 záznamu příkazu | 0,8150 | 0,8150 | 0,0999 | 0,0999 |
| **Ledger, stejná událost znovu včetně SHA a předání (1)** | **1,4153** | **1,4152** | **0,5056** | **0,5056** |
| Ostatní `_sync_lists` (1) včetně nových autorit a záznamu příkazu | 0,2781 | 0,2781 | 0,0332 | 0,0332 |
| Řízení příkazu, GC mezi bloky, journal, přijetí a otisk Tour | 0,7282 | 0,7275 | 0,3835 | 0,3802 |
| **Celkem** | **10,5644** | **10,5616** | **3,2866** | **3,2829** |

Uvnitř poolu trvaly odeslání a sběr odpovědí 2,5266 / 1,5742 s (CPU 0,2272 / 0,1018). Ostatní `compute` včetně načtení zápasů 3,7565 / 1,4539 s. Předání do doménového `accept_slot` a okolní režie 0,0007 / 0,0008 s. Tyto časy jsou v Execute. Zbytek se vypočítá odečtením celé obálky `pool.accept_slot`, čímž se zachovává hranice #2106. Čisté měření zná pouze interní statistiku `pool.seconds` pro `compute`.

### Vnoření měřených volání

V tabulce je vlastní čas, čas sledovaných přímých potomků a celkový čas funkce. Například `_apply_slot` obsahuje pool, další přípravu, dekódování a výpočet checkpointu. Časy napříč řádky se překrývají.

| Metoda | 64 vlastní | vnořené | celkem | 32 vlastní | vnořené | celkem |
|---|---:|---:|---:|---:|---:|---:|
| Preview | 0,0166 | 1,6910 | 1,7077 | 0,0094 | 0,2682 | 0,2776 |
| Execute | 0,7095 | 14,4309 | 15,1405 | 0,3688 | 5,6690 | 6,0379 |
| `_preview_slot` obě přípravy | 0,8335 | 2,1357 | 2,9693 | 0,2184 | 0,2743 | 0,4927 |
| `_apply_slot` | 0,2274 | 10,4148 | 10,6422 | 0,1513 | 4,6490 | 4,8003 |
| `cp_fingerprint` | 0,1167 | 2,7174 | 2,8341 | 0,0181 | 1,1792 | 1,1973 |
| `_accept` | 0,0016 | 2,5086 | 2,5102 | 0,0030 | 0,6392 | 0,6422 |
| `_validate_tour` | 0,1309 | 0,6841 | 0,8150 | 0,0225 | 0,0774 | 0,0999 |
| `_sync_lists` | 0,2781 | 1,4153 | 1,6934 | 0,0332 | 0,5056 | 0,5388 |

## Co skutečně prochází pamětí

| Pozorovaná data v UTF‑8 | S1W6 | S0W11 |
|---|---:|---:|
| Jeden úplný vstup GlobalSlot před hrou | 28 214 990 B | 5 437 518 B |
| Čtyři compact vstupy celkem bez obálky IPC | 8 945 652 B | 8 282 484 B |
| Odpovědi včetně všech logů | 45 396 774 B | 24 523 905 B |
| Z toho samostatné hodnoty rally_log | 30 646 427 B | 16 571 069 B |
| Události rally | 3 051 | 1 649 |
| **Dokončený slot v kanonickém JSON, jeden průchod** | **73 611 427 B** | **29 961 327 B** |
| SHA‑256 kanonické události | `6bd2fedcc9928b0ec2770ba92b56e41b2ff9a3c89bf1606aa7984452ef15eb92` | `ca5da423bda95998034ae22740beb1138b2664fd6bab009dff8c0c78b1a25775` |

1. `freeze_slot` skládá a serializuje vstup pro Preview. Execute znovu ověří Preview a po výpočtu zápasů `apply_global_slot` sestaví nezávislý vstup pro kontrolu `frozen_slot != slot`. Všechna tři skutečná volání dekodéru dostala bajtově shodný vstup. Jedno patří jinému požadavku. V Execute dvě dekódování stála 1,0568 + 1,2975 s nebo 0,1366 + 0,4233 s. Druhé nelze prostě vrátit odkazem na první objekt bez rizika znehodnocení kontroly. D i F zachovávají kontrolu a samostatné objekty.
2. `SlotPool.compute` posílá stejnou projekci do čtyř dávek v původním pořadí `ids[i::4]`. Každá odpověď se v rodiči přísně načte jednou. Doménový `accept_slot` vloží výsledky v pořadí match ID do nového zmrazeného GlobalSlot. Srovnání původních odpovědí s přijatými modely, vstupů a vybraných ID je v samostatných důkazních průchodech.
3. `apply_global_slot` potřebuje otisk nástupce. K‑24 v `CheckpointHash._extend` zavolá `_event_text` právě pro novou událost. `model_dump(mode="json")` projde i logy, `u_text` seřadí klíče a vrátí kanonický řetězec. Pozdější čtení otisku stejného checkpointu využijí stav SHA. V D první nová serializace nevytvoří záznam v `_digests`.
4. Následuje journal, přijetí stavu a validace Tour. Teprve `_sync_lists → _set_window → digest_of(put=True)` potřebují text pro ledger. V D zopakují převod stejného objektu včetně logů. V S0W11 je navíc jeden dřívější slot se známým digestem. Jeho záznam se v tomto kroku pouze vyhledá. Identitu nového objektu kontroluje profil operátorem `is`, shodu obou skutečných textů úplným porovnáním, poté i s uloženým blobem. Profil drží reference na texty až do kontroly, což zvyšuje jeho paměťovou stopu.
5. Uvnitř Execute byl první text pro K‑24 nutný. Odstranitelnou horní mez pro druhé zpracování tvoří 1,4153 s (13,4 % mimo pool, 8,4 % slotu) a 0,5056 s (15,4 % mimo pool, 8,0 % slotu). Stále je potřeba SHA‑256 samostatné události a kontrola úložiště. [F 64](late-f.jsonl) a [F 32](semi-f.jsonl) mají `same_text_object=true`, zbývá 0,0550 a 0,0237 s na předání s hashem. První převod kolísá i v těchto profilech. Odčítání obou profilovaných slotů by nebylo spolehlivým měřením přínosu.

## Kontrola na úrovni funkcí

[První průzkum na čistém D](pilot.jsonl.gz) · [Profil volání 64](late-calls.jsonl.gz) · [Profil volání 32](semi-calls.jsonl.gz)

Další nezávislé průchody s `cProfile.Profile.runcall` v hlavním vlákně rodiče. Bez přepisování metod nebo změny slovníků modulů diagnostikou. Přidaná režie a chvíle, kdy proběhne GC uvnitř drahé operace, ovlivňují hlavně jednotlivá volání. Tabulka používá přímo `tottime` a `cumtime`. První čas už má odečtená ostatní profilovaná volání včetně nativních, druhý je obsahuje. Počty zahrnují rekurzi. Některé řádky zahrnují práci uvnitř poolu a jsou označeny.

| Fáze a funkce | 64 volání | vlastní s | celkem s | 32 volání | vlastní s | celkem s |
|---|---:|---:|---:|---:|---:|---:|
| Preview · freeze_slot | 1 | 0,0007 | 1,6283 | 1 | 0,0004 | 0,3031 |
| Preview · SlotDecoder | 1 | 0,0013 | 1,0539 | 1 | 0,0003 | 0,1759 |
| Preview · vazba rankingu, _fingerprint | 32 | 0,0141 | 0,5415 | 32 | 0,0018 | 0,0711 |
| Execute · freeze_slot | 2 | 0,0016 | 2,8435 | 2 | 0,0008 | 0,8001 |
| Execute · SlotDecoder včetně změněných prvků Tour | 19 | 0,0085 | 3,0757 | 19 | 0,0007 | 0,3708 |
| Execute · ranking, _snapshot | 48 | 0,0031 | 0,2612 | 48 | 0,0006 | 0,0289 |
| Execute · vazba rankingu, _fingerprint | 48 | 0,0217 | 1,3378 | 48 | 0,0024 | 0,0854 |
| Execute · snapshot_fingerprint včetně compact vstupu | 6 | 0,0060 | 0,7846 | 6 | 0,0056 | 0,4880 |
| Execute · načtení odpovědí v poolu, dict comprehension | 1 | 0,0008 | 3,8676 | 1 | 0,0004 | 1,8049 |
| Execute · validate_event v poolu | 3 051 | 0,0529 | 0,7708 | 1 649 | 0,0279 | 0,4464 |
| Execute · přechody stamina v poolu | 6 038 | 0,0606 | 0,7763 | 3 266 | 0,0319 | 0,3794 |
| Execute · _event_text | 1 | 0,0560 | 2,1223 | 1 | 0,0266 | 1,4055 |
| Execute · všechny digest_of | 179 | 0,0661 | 1,6781 | 202 | 0,0290 | 0,5487 |
| Execute · digest_text | 19 | 0,0012 | 0,0657 | 19 | 0,0001 | 0,0173 |
| Execute · model_dump včetně poolu | 21 945 | 0,0066 | 4,4717 | 14 647 | 0,0042 | 2,1840 |
| Execute · model_dump_json včetně poolu | 422 | 0,0012 | 1,1408 | 422 | 0,0003 | 0,1342 |
| Execute · GC, explicitní sběr | 3 | 0,6640 | 0,6640 | 3 | 0,3513 | 0,3513 |
| Restart · _decode_cp | 1 | 0,1009 | 13,2927 | 1 | 0,1196 | 12,0789 |
| Restart · _decode_tour | 1 | 0,0004 | 6,9193 | 1 | 0,0004 | 0,4114 |
| Restart · _event_text | 2 | 0,0693 | 1,4738 | 3 | 0,0850 | 2,0081 |

Z hran volání v archivu lze rozlišit následující práci.

- `_event_text → model_dump` jedenkrát 1,3756 / 1,1263 s. `_event_text → u_text` jedenkrát 0,6908 / 0,2526 s. Zbytek připadá na vlastní čas včetně úklidu dočasných objektů.
- `digest_of → model_dump` i `digest_of → u_text` mají po 18 voláních. Jde o jeden nový slot, 16 autorit a záznam příkazu. Celkem 0,7481 + 0,7971 s u 64 a 0,2541 + 0,2478 s u 32. Samotný nový slot s výpočtem otisku izolují časové úseky v témže běhu na 1,4310 / 0,5137 s. Převody zbývajících 17 prvků F zachovává.
- `SlotPool.compute → dict comprehension → model_validate_json` načte 64 / 32 odpovědí za 3,8667 / 1,8045 s, včetně ověření všech událostí. Počet `validate_event` se rovná součtu délek úplných rally logů. V tomto průchodu se druhé přísné načtení těchto výsledků mimo pool nepotvrdilo.
- Nový proces přečetl 344 / 133 blobů, 129 198 571 / 108 767 121 B po rozbalení. Při `_decode_cp` proběhl nejdřív `json.loads` kvůli určení modelu, poté `model_validate_json` samostatně nad každým celým textem v okně (2 / 3 události, ve druhém scénáři včetně už odehraného čtvrtfinále). Pouze tyto přímé validace trvaly 11,3706 / 10,0468 s. Restart má vlastní kontrolu checkpointu a čerstvě načtených dat. Předávání textu přes konec příkazu by porušilo rozsah F.

První průzkum použil jen `cProfile` na Preview a Execute stejného S1W6 bez Save. Oba pozdější profily D mají navíc samostatné časovače, Save, porovnání a restart. Formát `calls` v JSONL ukládá u každého klíče soubor, řádek a jméno funkce, v hodnotě počet všech a primitivních volání, vlastní a celkový čas a slovník přímých volajících se stejnými čtyřmi údaji. Ukládají se uzly s celkem alespoň 3 ms nebo vlastním časem alespoň 1 ms a hrany od 3 ms. Časové úseky `spans` nemají tento filtr. `at` je monotónní čas, `depth` hloubka, `wall` a `cpu` včetně potomků, `self_*` bez měřených potomků a `nested_*` pouze potomci. RSS je `ru_maxrss` v KiB. Měřené bajty jsou velikosti aplikačních textů, bez kopií uvnitř knihoven a OS.
