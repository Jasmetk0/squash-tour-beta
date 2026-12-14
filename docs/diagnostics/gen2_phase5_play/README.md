# Phase 5 · vliv komprese L5 na hraní a Save

**Interní experiment H. Větev neintegrovat.** Základem je D na `6c25b8b53279f75753b8b87efe826b9e59451675`. Kontrolní větev bez změny a experimentální větev používají stejný hybridní writer D s referenčními pravidly. E, F, G, změny rankingu ani lokální důkaz #2176 se nepoužívají.

## Proč právě tato změna

[Profil 49276005999 / 151606256021](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49276005999/job/151606256021) na `f0c2965b503d151adf39589c9ddce5cfc74ace2b` používá přesnou kopii D. [Výřez měření](profile.json) pochází z řádků `MEASURED`, `exclusive` a `inclusive`. [Úplný profil 16745876538](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49276005999/artifacts/16745876538) má SHA-256 `b9ff5e4fbdcb48fddec8bede652b5355283dc513358ed9d4fa656516078a2301`.

V profilovacím běhu se podle pořadí vyhledávání Pythonu načetly moduly z `probe/tools` v commitu profilu, přestože se stahoval také externí benchmark. SHA-256 profilovacího `segment.py` byl `ebbbee5da41f84d44f7726e0cd3c2f9a209f48504564f8fc51d826a23ad56640`. Od externího se liší pouze dvěma řádky vykazujícími statistiky workerů. Profilovací skript čte počty volání writeru přímo z úložiště. Při párovém měření je původ obou modulů vynucen před přípravou vstupu.

Jde o skutečné příkazy Gen II na syntetickém W52 kalendáři s 256 hráči, osmi plánovanými turnaji na týden a osmi hráči v losu. Vstup sestaví původní HTTP/SQLite příprava, poté probíhá hra v interním L5 přes Preview, Execute a Save. Skript v názvu kroku uvádí třetí a čtvrtý týden od přípravy. Připravený stav [začíná ve W4](../../../tests/api/test_calendar_global_slots.py#L24-L72), takže jde o sezonní W6 a W7. Skutečná v5 FAX ani pozdní restart Adminu se v tomto běhu neměřily.

Pod cProfile trvalo 88 příkazů, 112 zápasů a 56 Save celkem 29,3665 s. Z toho zpracování slotů zabralo 24,6639 s včetně vlastní simulace zápasů 15,3083 s. Tyto časy jsou vnořené. Největší vlastní položka profilovaných funkcí byla serializace `to_python` s 3,0499 s. Změna serializace by vyžadovala nový důkaz shody kanonického obsahu. Samotné volání `zlib.compress` představovalo 0,981 s ve 561 voláních. Cílem pokusu je snížit cenu zápisu větších záznamů bez zásahu do výpočtu zápasů nebo ověřování. Výsledek profileru slouží pouze k výběru kandidáta. Jeho vstup, identifikátory a režie se nepřenášejí do párového porovnání.

## Jediná změna

[H na ef2ee1b091c22e917c92f721ee6cf85a99685824](https://github.com/Jasmetk0/squash-tour-beta/commit/ef2ee1b091c22e917c92f721ee6cf85a99685824) při `G2_L5_FAST_BLOBS=1` uloží nový záznam o velikosti alespoň 65 536 bajtů před kompresí v UTF-8 úrovní zlib 3. Menší záznamy a jiná nastavení ponechávají úroveň 6. Hranice je pracovní volba pro větší záznamy. V tomto pokusu jsme nehledali nejlepší velikost ani úroveň.

Otisk vzniká nad stejným nekomprimovaným textem. Stávající zápis do SQLite zachovává deduplikaci. Čtečka, limity rozbalování, transakce, synchronizace, audit a Save formát se nemění. Zůstává stávající možnost znovu zabalit studenou historii, ale její pozdější cenu ani přínos nezapočítáváme.

## Rozhodnutí

**H neintegrovat.** Čas zápisu se v obou párech snížil. Úspora po rozložení na 78 Save dosáhla průměrně 4,92 ms na jeden Save. Hra včetně Save se zkrátila o 0,2695 s, zatímco hra po odečtení Save trvala o 0,1144 s déle. V prvním páru se celkový čas zvýšil, ve druhém klesl. Tak malý a nejistý přínos nevyvažuje dodatečných 3 547 136 B v SQLite již za čtyři týdny. Výsledek neprokazuje rychlejší výpočet zápasů. Objem historie pro celou sezonu z něj nelze spolehlivě extrapolovat.

### Párové měření

[Úspěšný běh 49278732233 / 151615653668](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49278732233/job/151615653668) na `7ffe852f15ac0e6d9bd419dbb70ba2145c9043c6`. [Souhrn](paired.json) odpovídá řádku `PAIRED`. [Archiv 16748671386](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49278732233/artifacts/16748671386) má SHA-256 `f1b7964ee215f16981499e1a57a062599bd1fac69dba4a94c1f6ae819fae74a8`.

Po jednorázové přípravě v D za 70,253 s proběhla série D, H, H, D na témže linuxovém runneru ve čtyřech izolovaných fyzických kopiích. Každý průchod začal na začátku W4 první sezony a skončil otevřením W8. Celkový čas zahrnuje starty procesů, otevření, hru, restart, inspekci a plný replay. Příprava, kopie a vnější kontrola souborů jsou mimo měření. Časy složek se překrývají. Relativní změna porovnává aritmetické průměry, poslední sloupce oba páry samostatně vůči D. Záporná změna času znamená zrychlení. Dvě dvojice jsou malý vzorek.

| Ukazatel | D průměr | H průměr | H vůči D | 1D → 2H | 4D → 3H |
| --- | ---: | ---: | ---: | ---: | ---: |
| Celkový čas obou procesů (s) | 39,4524 | 39,3494 | -0,26 % | +0,82 % | -1,38 % |
| Hra včetně Save (s) | 15,7998 | 15,5303 | -1,71 % | -1,37 % | -2,05 % |
| Save (s) | 1,1041 | 0,7203 | -34,76 % | -35,36 % | -34,16 % |
| Hra po odečtení Save (s) | 14,6957 | 14,8100 | +0,78 % | +1,18 % | +0,36 % |
| Sloty včetně Preview (s) | 11,8960 | 12,0345 | +1,16 % | +1,61 % | +0,70 % |
| Plný replay (s) | 14,7850 | 14,8516 | +0,45 % | +1,19 % | -0,31 % |
| CPU rodiče (s) | 37,6712 | 37,5888 | -0,22 % | +1,24 % | -1,72 % |
| SQLite po uzavření (B) | 14315520 | 17862656 | +24,78 % | +24,78 % | +24,78 % |
| Maximum SQLite + WAL na konci týdnů (B) | 18935816 | 24759000 | +30,75 % | +30,75 % | +30,75 % |
| Nové velké bloky po kompresi (B) | 11436491 | 14978376 | +30,97 % | +30,97 % | +30,97 % |
| Vzorkované maximum RSS procesů (KiB) | 612328 | 607000 | -0,87 % | -1,69 % | -0,04 % |

### Shoda a citlivost kontrol

- [23 testů](../../../tests/experiment_gen2/test_phase5_blob_compression.py) prošlo včetně vícebajtového UTF-8 pod hranicí, na ní i nad ní, přepnutí režimu a opakovaného čtení, deduplikace, rollbacku, přebalení do XZ a odmítnutí useknutého, prodlouženého i nahrazeného těla.
- SHA-256 společného SQLite vstupu po migraci `aa2635f143c8f68dbd12c1ea7fff272b1a5fb368b66a2fa956c45baa3556704c`. Výchozí Saved `saved-revision-2edaac8be8815f379309949c578c8e5c`. Závěrečný Saved `g2-drive-000091`.
- Každý průchod má stejných 110 příkazů, 118 přijatých zápasů a 78 Save. Nezávislý replay bez kotvy pokryl všech 110 kroků a 78 revizí. Kořen je `62128e9e6ade865745a4c03483512137ce53b6a7c82cdd1f17a3bd7f8c1eee81`.
- Společný SHA-256 porovnání historie, katalogu a replaye je `f2f4308b67476631a093a43743cbccf7e5d622ddf23902e885185fce5bc5cbab`. SHA-256 seřazených binárních digestů všech bloků je `2fb893f2e512c3fe6c4a42f1d4117d860f15dfa5bc75db8f4eb3d900f70128ea`.
- Ve všech čtyřech kopiích se zapsalo 27 nových velkých bloků o celkové původní velikosti 102 887 668 B. Po kompresi se jejich délky liší podle tabulky. Znovu vypočtený fyzický obsah všech nových bloků se shodoval s předepsanými úrovněmi pro danou variantu.

## Jak reprodukovat výpočet

Použít [workflow párového srovnání](../../../.github/workflows/phase5-pair.yml) s Ubuntu, CPythonem 3.11.16, hashovanými Linux závislostmi, `PYTHONHASHSEED=0`, bez paralelních workerů zápasů a se stejnou aktivací K-27, kompozice bajtů výsledků i writeru D. Pro sestavení použít původní `tools/build_gen2_canonical.py` zvlášť v D a H.

| Složka | Přesný strom |
| --- | --- |
| `control` | `6c25b8b53279f75753b8b87efe826b9e59451675` |
| `candidate` | `ef2ee1b091c22e917c92f721ee6cf85a99685824` |
| `schedule` | `77ea3b7d5ae828e5d92f04505ee96d4d04e3b2db` |
| `benchmark` | `2be5d39e682824e14a43f304174f6880659f87dc` |
| `probe` | `7ffe852f15ac0e6d9bd419dbb70ba2145c9043c6` |

Příprava probíhá jednou v D. [Skript pro vstup](../../../tools/phase5_source.py) používá existující testovací továrnu UUID5 s identifikátorem `phase5-frozen-play-256-8-v1` jen při založení dočasné historie. Otisk fyzického SQLite vstupu je závazný pro všechny čtyři kopie v páru. Při novém založení nelze bez porovnání automaticky předpokládat totožné bajty úložiště. [Řídicí skript](../../../tools/phase5_pair.py) navíc vyžaduje SHA-256 `matrix.py` rovný `ec15845d32a4445ab1dee704a2a6cd25fb62e1eb94491a21e40c698efb4cce08` a `segment.py` rovný `7433e5988beb5ee7215d55eafac8c47cca56a007f2c35a62a7d38e38c4e7a40e`.

```sh
export RUNNER_TEMP="$(mktemp -d)"
PYTHONPATH=benchmark/tools PYTHONHASHSEED=0 python -P -u probe/tools/phase5_pair.py
```

Původní [pokus 49277701494 / 151612099094](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49277701494/job/151612099094) na `cf0728cd92ebab9202493b456acbf83d02aaf0eb` zastavila po přípravě kontrola otisku `segment.py`. Žádný čas z tohoto pokusu se nepoužívá. Přepínač `-P` v opakování vyřadil adresář skriptu z přednostní importní cesty. Původní požadavky na oba otisky zůstaly v platnosti.

Každý průchod používá nový proces pro čtyři týdny a druhý proces pro znovuotevření, inspekci a plný replay bez kotvy. Porovnává sled otisků žádostí, náhledů, výsledků příkazů, serializovaných modelů všech přijatých zápasů, checkpointů a Tour. Průběžně kontroluje obsah životního cyklu a zdraví, ID a kořeny všech Save. U inspekce srovnává otisk checkpointu. Po skončení měření rozbalí každý blok, ověří SHA-256 obsahu, stejnost celé množiny digestů a přesnou fyzickou kompresi nových bloků. Navíc ověří `PRAGMA integrity_check`. Součástí artefaktu jsou jen souhrny, nikoli SQLite. Změna nepřidává knihovnu ani distribuční práva. Externí vydání vyžaduje [samostatnou kontrolu](../../PRODUCT_RELEASE_COMPLIANCE_GATE.md).
