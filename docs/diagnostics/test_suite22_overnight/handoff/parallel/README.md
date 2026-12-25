# Kontroly pro souběžné větve Phase 8 a Storage

Základní inventář platí pro `buuk@642e209574408af660c8c44713e6e6133812aad9`.
Tento dodatek sleduje oddělené piny #2194, #2196 až #2215, #2218 a #2220.
Zakládá důkaz pro předání oběma vývojovým chatům. Nezavádí žádné automatické
spouštění. Neobsahuje skutečné archivní soubory kariér, zálohy ani přístup
k uživatelskému Disku.

## Rozsah a mezery

- [23 Draftů](paths.json) mělo 117 výskytů cest, 101 různých jmen. [Přehled kontrol](checks.json)
  zachycuje každou hlavu zvlášť. Základ jednotlivých PR se lišil.
- [22 dvojic artefaktů Fast CI](critical.json) dalo 118 269 položek kolekce.
  Zkontroloval jsem oba archivy každého běhu podle velikosti, SHA-256, členství,
  checkoutu, rodičů a vazby kolekce na výsledek. Z 32 výskytů upravených
  testovacích modulů napříč 23 PR bylo v těchto maticích nalezeno 278 úspěšných
  výskytů ID, 258 unikátních názvů. Tentýž název na jiném SHA má samostatný
  důkaz. Pro tuto doplňkovou sondu jsem neověřoval jednotlivé shardy.
  #2197 neměl tento backendový běh.
- [Nezávislé čtení kódu a workflow](review.json) porovnává spouštěcí podmínky
  a obsah změn. Samotné spuštění Fast CI pro `tests/**` nedokládá vykonání
  případu bez kritického markeru. Osm modulů Phase 7/8 má pouze smoke.
  Další mezery v pravidelné kontrole zahrnují jeden Restore v #2198,
  devět případů historie v #2204 a jednu migraci se souběžným draftem v #2206.
  Jde o výsledky na konkrétních větvích. Součet nepopisuje vydání produktu.
- [Devět záznamů úloh](diagnostics.json) odlišuje mimořádné spouštění
  a specializované platformy od opakovaných kontrol. #2194 měl
  [deset případů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49399841791),
  #2207 měl [114 + 2 na Linuxu i Windows](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49418118077).
  #2197 má [95 kontrol Windows](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49411221661)
  včetně celého desktopového modulu. [#2198](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49411023274)
  v tichém režimu neposkytl seznam vykonaných ID. U [#2204](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49412263918)
  je samostatný příkaz klienta i prohlížeče. [#2206](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49413343239)
  zaznamenal pět očekávaných neúspěchů na původním kódu před dvěma různými
  kontrolami 11 a 17 případů. Žádný z těchto výsledků se nepřenáší na další SHA.

## Skutečné uložení a obnova v izolaci

[První složený strom](combined.json) obsahuje #2189 → #2194 → #2207 a
přesně vyjmenované změny testů a nástrojů. Vůči #2207 zůstaly `src`,
`config`, `web`, nástroje Phase 6–8 a testy experimentů nedotčené.
Na privátním lokálním checkoutu `c9914c06a655da9de94e7d4864e39a0d969a5e93`
byly oba běhy [126 skutečných ID](roster.json) spuštěny na CPU 2.
Python 3.11.16, SQLite 3.53.1, Linux, zámek Fast CI, čisté prostředí,
lokální syntetické kariéry a izolované protějšky testů. Žádné cloudové účty.
Předběžná chyba ovladače s chybějícím argumentem plugins zastavila první
přípravu před kolekcí. Nedostala žádný kredit.

| Pokus | Fáze call | Wall s | CPU s | pytest s | RSS KiB | Blokové čítače vstup / výstup |
|---|---:|---:|---:|---:|---:|---:|
| [Nižší priorita, nice 4](local/full.jsonl.gz) | 125 prošlo, 1 selhání | 2 305,537 | 574,066 | 2 296,207 | 503 324 | 17 096 / 1 446 536 |
| [Opakování, nice 0](local/repeat.jsonl.gz) | 126 prošlo | 469,514 | 423,940 | 467,925 | 487 124 | 75 632 / 1 414 944 |
| [Samostatná změna CLI testu](local/guard.jsonl.gz) | 2 prošly | 176,571 | 165,139 | 174,487 | 395 580 | 48 872 / 474 680 |

[Parametry a stav každého pokusu](local/attempts.json) zachovávají včetně
neúspěchu pořadí vybraných ID a fáze. Wall zahrnuje ovladač spouštění a
podprocesy. CPU je součet uživatelského a systémového času. RSS zde udává
nejvyšší hodnotu podle rusage dětí, nikoli součet současně živých procesů.
Blokové čítače nejsou bajty ani účet za runnery.

První skutečný pokus selhal při pokračování po obnově. V
`test_real_save_restart_from_independent_local_transport` čekal rodič na
`/health` 40 s a dítě ještě nemělo návratový kód. Celá fáze call trvala
791,378 s. Po novém vytvoření vstupů a bez změny limitu prošla za 142,629 s.
Zatížení hostitele a priorita se lišily. Přesná příčina není prokázána.
Tento rozdíl nezapočítávám jako časovou úsporu.

## Dvě doporučení pro Storage

1. V #2207 přijímá `_run(fail=True)` libovolný nenulový kód i při pádu
   interpretu nebo chybě argumentů. [Párový test](local/cli-negative.json)
   ukázal 16 chybných přijetí ze 22 simulovaných odpovědí pro dva příkazy.
   [Návrh změny testu](local/cli-failure.patch) vyžaduje kód 1, prázdný
   standardní výstup a právě jedno hlášení FileExistsError. Všech 22
   simulovaných odpovědí vyhodnotil správně. Ověřil jsem i skutečné dvojí
   init-local a oba testy modulu na samostatném stromu
   `f275fa9c8a4e95e3c344815d8626fd81b76799a1`. Zahrnují dvě obnovení,
   odmítnutí přepisu, ověření otisku a pokračování skutečného enginu.
   Doporučuji posoudit na původní větvi a doplnit Windows. Simulace CRLF
   nestačí k doložení Windows. Zdroj testu na integrační větvi dosud chybí.
2. [Neaktivní návrh akceptace](proposal/README.md) má 53 pravidel a
   vyžaduje všech 126 ID včetně každé fáze. Jeho aktivace vyžaduje vhodný
   základ, nové nezávislé měření a Radimovo schválení. Změny správy účtů
   ani autorizace přístupu k Disku nejsou součástí tohoto návrhu.

## Opakovatelná kontrola archivu

Ve složce tohoto souboru spusťte `python verify.py` a
`python proposal/check_proposal.py` v prostředí s PyYAML. První příkaz
kontroluje i původní selhání. Nekontaktuje GitHub, nespouští další kariéry
a neslouží jako schválení nové verze. Šablona má záměrně příponu
`.template` a leží mimo aktivní workflow.
