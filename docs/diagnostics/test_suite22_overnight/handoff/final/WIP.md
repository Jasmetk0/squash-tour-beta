# Rozpracované změny mimo dvacet PR

Stav k pokynu ukončit vývoj. Žádná z těchto změn se neaktivuje přidáním dokumentace. Prioritou bylo uchovat přesný obsah bez dalších PR a bez opakování drahých workflow. [Katalog patchů](wip/patches.json) uvádí původní lokální commit, výchozí commit, cílový strom, změněné cesty, SHA-256 komprimovaného i rozbaleného rozdílu. Pro každý archiv jsem použil samostatný dočasný Git index, načetl uvedený základ, aplikoval rozdíl a porovnal výstup git write-tree s původním cílovým stromem. Všech sedm se shoduje. Lokální commity nemusejí být na GitHubu dostupné jako samostatné revize.

### Obnova pro budoucí kontrolu

V čistém dočasném klonu použij jako zdroj adresář tohoto předání mimo zkoušený strom. Nejprve ověř obě SHA-256 z katalogu, potom na izolovaném checkoutu uvedeného základu přečti změny a zkontroluj výsledek. Příklad pro `isolation`, kde HANDOFF odkazuje na tuto složku final.

```bash
set -euo pipefail
test "$(git rev-parse HEAD)" = 642e209574408af660c8c44713e6e6133812aad9
test -z "$(git status --porcelain)"
python - "$HANDOFF/wip" isolation <<'PY'
import gzip, hashlib, json, os, pathlib, subprocess, sys, tempfile
folder = pathlib.Path(sys.argv[1])
record = json.loads((folder / "patches.json").read_text())[sys.argv[2]]
blob = (folder / record["file"]).read_bytes()
if hashlib.sha256(blob).hexdigest() != record["sha256_gz"]:
    raise SystemExit("Compressed digest mismatch")
diff = gzip.decompress(blob)
if hashlib.sha256(diff).hexdigest() != record["sha256_diff"]:
    raise SystemExit("Diff digest mismatch")
with tempfile.TemporaryDirectory() as d:
    env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(d) / "index"))
    subprocess.run(["git", "read-tree", record["parent"]], env=env, check=True)
    subprocess.run(["git", "apply", "--cached", "-"], input=diff, env=env, check=True)
    tree = subprocess.check_output(["git", "write-tree"], env=env, text=True).strip()
    if tree != record["tree"]:
        raise SystemExit("Different tree")
    print(tree)
PY
```

Toto pouze rekonstruuje strom v databázi objektů. Nevytváří integrační commit, nepřepíná větev a netestuje kód. Výjimkou ze společného základu je D. Ten má jako rodiče lokální dokumentovaný C. Pro jeho budoucí čtení stačí nejprve rekonstruovat strom C a použít ho jako zdroj dočasného indexu pro D. **D nezačleňovat, nespouštět jako gate a nevydávat za ověřený návrh.** Uchovaný rozdíl slouží novému chatu pouze ke kontrole rozpracované práce.

## 1. Izolace API testů na Gen I

* [isolation](wip/isolation.patch.gz), [29 cílených procesů](review/api-isolation-isolation.json), [původní stav](review/api-isolation-original.json), [struktura](review/api-isolation-structural.json). Ve čtyřech modulech volání os.replace zapsala po případech 65, 281, 285, 289 postupně 238, 455, 672 a 889 B do config/simulation/season_category_points.json. Poslední otisk `9c93227f960dbec92112182aa9e3d5f518a4b207422ccc3d875238883f96617d` přesně reprodukuje zbytek v rozšířené sadě. Test 71 mohl projít díky cizímu souboru. Zůstalo všech 438 původních přímých asercí v 55 testech. U 14 různých ID prošlo všech 29 provedení včetně samostatného pořadí a poškozeného výchozího souboru. Celých 55 ani 674 případů jsem po změně neopakoval.
* [simulation](wip/simulation.patch.gz), [protokol](review/simulation-report.json), [historie](review/simulation-lineage.json). Obnova připojení aplikace ve scénáři late replacement a plnohodnotného uloženého vstupu prospecta. Na základu reprodukovány 4 chyby, po změně 2 obnovené a 2 stále otevřené. Opačné pořadí 2/2, spolu se sousedy 5/5, deset z deseti izolovaných poruch zachyceno. Kontrola 404 proti 409 a původní activity při 410 zůstaly beze změn.
* [prospects](wip/prospects.patch.gz), [doklad](review/prospects-visible-prospects.json). Skutečný Save s W1 a W2, žebříčkem a dvěma zdroji. Všech 29 původních kladných asercí i markery zachovány. Prošlo 5/5 včetně sousedů a 3/3 obráceně se Saved v2. [Živý stav W3](review/prospects-experiments.json) a [čekající smazání](review/prospects-pending.json) jsou samostatná rizika. Nejprve musí Work potvrdit, že nová příprava nezakryje únik neuloženého stavu.

Ani jedna ze šesti původních chyb API nezávisela na společném registru. Před případným návrhem provést kritickou revizi těchto tří rozdílů, výběr celých dotčených modulů, oddělené procesy v obou pořadích a kontrolu čistoty vstupů. Čtyři opravené případy nelze odečíst od úvodních selhání a prezentovat jako společný zelený běh.

## 2. Saved v2 a skutečně využitý digest

[Patch digest](wip/digest.patch.gz) obsahuje dokumentaci, JSON a změnu jediného testu. [Původní rozlišení fází](review/saved-digest-phases.json), [nezávislá revize](review/saved-digest-review.json) a [27 procesů](review/saved-digest-candidate.json) se vztahují k měřenému kódu `635a6ac93d1ec649283785419445651660c09e76`. Dokumentace na `b90bb0c1a74fb4226820a01817f750e41864b2ed` se znovu neměřila.

Původní agregované počítadlo zůstalo zelené i při 16 vynucených neúspěšných vyhledáních výhradně v druhém Save nebo při odstranění 15 právě vypočtených hodnot. Nová diagnostika váže pozorování na správný požadavek a pracovní kontext. Dřívější pokus při přerušení klienta nechal dva globální pozorovatele pozměněné a přepsal následné hodnoty. Konečný kód prošel oběma interferenčními kontrolami. Celkem 15 úspěšných a 12 očekávaně neúspěšných procesů, z toho 3 řízená přerušení. V osmi čistých spuštěních prošly oba původní uzly v obou pořadích. Testy poškození stále odmítaly zápis beze změny logického obsahu. Úspora času neprokázána. Znovu posoudit náklad širokého triggeru před zveřejněním.

## 3. W30 a rozlišení výsledků poháru

[Patch W30](wip/w30.patch.gz) zachovává kandidáta C a jeho původní dokumentaci. U finále musí jít vítězi 100 a druhému 60, oběma semifinalistům 30. Pořadí 1 až 4 má mít celočíselnou podobu, body nesmějí stoupat, při shodě neurčuje pořadí pevné ID. [Výchozí revize](review/w30-baseline.json) a [tři porovnané verze](review/w30-703d.json) ukazují, proč prostý součet nestačí. Ze 1 728 kombinací pro každou verzi je 144 platných. Původní kontrola navíc přijímala 288 chybných převodů.

[Čtyři skutečná spuštění a otisky](review/w30-live.json.gz) na Linuxu, Python 3.11.16, CPU 1, uzamčené závislosti, nový proces a soukromá SQLite, samostatné validate_w30_report. Volání tools.release_w30 s přesným očekávaným SHA. Identický input.json má SHA-256 `145476c618d3285c52156766993c2c8444c78dd4ef4784ebb10d054ecd1dd031`. Konfigurace vytvořených světů má pro každý běh jiný otisk. Jde o syntetickou integraci čtyř profesionálů mimo referenční FAX. Nejde o Windows certifikaci.

| Běh | Sekundy wall | CPU s | Špička KiB | Druhá validace s | Výsledek |
| --- | ---: | ---: | ---: | ---: | --- |
| A1 základ | 614,121 | 475,221 | 912 580 | 15,261 | prošlo |
| C1 | 575,096 | 458,665 | 895 556 | 12,614 | prošlo |
| C2 | 617,932 | 520,149 | 893 948 | 13,142 | prošlo |
| A2 základ | 476,899 | 469,107 | 906 432 | 12,095 | prošlo |

C je `06bac88d10a4b4759ba51510fb39adaebe529539`. Každý běh prošel sedmi kontrolami, 30 hranicemi, třemi různými procesy a opětovnou kontrolou 242 fyzických otisků. Dokládá průchod zdravých vstupů. **Zůstává 16 širších rozporů**, například změněný soupeř a odpovídající body současně ve W29 a archivech navzdory jiným potvrzeným příkazům. [Pracovní poznámka D](wip/w30-D-note.md) eviduje nehotový pokus a jeho hranice. Neexistuje samostatná plná akceptace D.

## 4. Výběr případů Native a Gen II hybrid

[Patch dispatch](wip/dispatch.patch.gz) rozděluje příkazy, u nichž může PowerShell vrátit jen poslední úspěch, zahrnuje dosud chybějící vstupy Windows a Linux x64 a vrací chybu při neznámé značce Native. Úlohy a platné příkazy zůstaly zachované. Bez dalšího zúžení triggerů. Na společný hybridní YAML sahá i #2231.

[Úplný přehled 116 pokusů](review/matrix-dispatch.json.gz) zahrnuje nezměněný základ a tři následné verze. V každé proběhl reálný výběr pytestu přes Bash u 14 platných značek. Všech 41 ID, vazby fixtures, markery, pořadí i argumenty se shodují a samotná ID odpovídají také historickému běhu 49463499385. Dvanáct neplatných hodnot na základu vracelo 0 bez pytestu, u všech tří úprav 64. Tři úmyslně prázdné výběry vracely 5 u všech verzí. Toto je zkouška kolekce, nikoli nová akceptace SQLite nebo browseru. Při vývoji selhal neúplný sparse checkout, po přechodu na plný prošlo 48 testů politiky v obou pořadích a 48 s poslední změnou.

[První revize](review/matrix-d1f4.json), [druhá](review/matrix-71cc.json) a [třetí](review/matrix-1b22.json) zachycují rozhodnutí. Poslední verze odmítá 114/131 převzatých variant a 22/30 doplňkových včetně sedmi duplicitních klíčů. Mezi přijatými byly kladné kontroly i vědomé hranice, žádný dříve odmítnutý případ nově neprošel. GitHub Windows, ARM a všech 21 skutečných úloh Native na tomto pinu zůstávají neověřené.
