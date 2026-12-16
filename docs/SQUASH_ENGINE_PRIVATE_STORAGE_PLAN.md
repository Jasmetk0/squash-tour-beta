# Squash Engine — plán soukromého úložiště a Storage Efficiency

**Rozhodnutí vlastníka 14. 12. 2026.** Projektový směr schválen:
Google Drive jako hlavní soukromé úložiště referenčních kariér a dalších
neveřejných projektových dat; společný rozpočet **30 GB pro celý Squash
Engine včetně Squash Engine Archive**. Minimalizovat fyzickou velikost
uložených dat bezeztrátově. Nejde o již vytvořené úložiště, garantovanou
kapacitu účtu, aktivní automatizaci ani povolení k veřejnému zveřejnění.

## 1. Rozsah a principy

30 GB (30 000 000 000 B jako navrhovaná implementační jednotka, potvrdit
při implementaci) je celkový logický provozní rozpočet projektu, nikoli
nová kvóta pro herní Run. Patří sem referenční Saved kariéry, checkpointy,
soukromé části archivu (např. originály projektových konverzací), benchmarky,
manifesty, zálohy a další nezbytná projektová data. Nezakládat druhé
duplicitní úložiště vedle stávajícího archivu. Upřednostnit jedinou
autoritativní kopii objektu a odkazy, pokud neohrozí obnovitelnost.
Podporovat lokální kopii pro obnovu/hraní; nezávislá záloha je žádoucí
podle dostupnosti a schválené retence. Veřejný GitHub uchovává pouze
kód, veřejně bezpečnou dokumentaci a schválené důkazy; žádné osobní
konverzace, soukromé DB, tajemství, účty, soukromé katalogy ani neveřejné
identifikátory. Uplatnit release compliance, klasifikaci a oprávnění.

Navrhovaná struktura (detaily implementace otevřené):
- Squash Engine/Archive — soukromá část archivu, odkazovat na veřejné
  historické evidence, nikoliv bezdůvodně kopírovat.
- Squash Engine/Reference Runs — FAX, ATP, PSA, FIFA, Synthetic Runs a další
  Packages; checkpointy prestart, W2, W13, před/po Finals, S2 W2 a
  budoucí víceleté kariéry S5/S25/S50.
- Squash Engine/Benchmarks a Backups — pouze potřebné soubory, bez duplicity.
- Soukromý katalog (např. catalog.json, případně efektivnější verzovaný
  formát) a manifesty. Fyzická hierarchie není produktový kontrakt.

Všechna tato jména jsou návrh, ne existující složky. Google Drive
není běhový SQLite disk. Nikdy nespouštět hru nad živou synchronizovanou
databází; používat izolovanou lokální kopii.

## 2. Automatické dohledání a obnova

Cílový princip schválen: Work, Codex a engine mají při oprávněném
interním použití vědět, kde potřebnou kariéru najít, bez ručního posílání
souborů/odkazů vlastníkem. Navrhovaná architektura: soukromá konfigurace
stabilního ID kořenové složky + verzovaný katalog mapující logické jméno
checkpointu na stabilní ID souboru/objektu a jeho důvěryhodný manifest.
Nespoléhat na jedinečnost názvu souboru, pořadí položek nebo uživatelův PC.
Při nejednoznačnosti nebo chybě přístupu bezpečně odmítnout, nevymyslet
náhradní historii. Nezaměnit veřejný důkaz za dostupnou kopii.

Každý archivovaný checkpoint eviduje:
- engine SHA, formát a verze schémat, konfigurace, seedy, pravidla a Packages;
- Run/Branch, Saved HEAD, kořen historie a časový bod, populace a rozsah;
- fyzické bajty před/po kompresi, SHA-256 originálu a transportních objektů,
  původ a závislosti, umístění a důvěryhodný manifest;
- použitý backup mechanismus, skutečný stav ověření a nezávislé obnovy,
  kompatibilitu a datum ověření; status rozlišuje důkaz a uložená data.

Použít existující přenos/obnovu a checkpoint nástroje, nepsat druhý
paralelní exportér bez důvodu:
[RUN_BRANCH_ARCHIVE_V1.md](RUN_BRANCH_ARCHIVE_V1.md),
[Phase 6 lokální obnova](https://github.com/Jasmetk0/squash-tour-beta/blob/5470f6796c5416d6f48f70b31a494a310193de58/docs/diagnostics/gen2_phase6/local.md).
Přesná kompatibilita a rozsah těchto nástrojů se musí ověřit na finálním
integrovaném SHA. Není dovoleno vydávat interní backup za všechny tři
produktové formáty exportu Masteru.

Navrhovaný postup: konzistentní SQLite backup/čistý Saved, kontrola WAL
a Working Draft dle existujících kontraktů; bezeztrátově komprimovat;
bezpečně nahrát, ověřit skutečné bajty, teprve poté publikovat/aktualizovat
katalog. Stáhnout do nové izolované pracovní složky, ověřit identitu
a obsah, obnovit a doložit skutečné pokračování, ne jen checksum.
Při chybě přenosu, souběhu, změně zdroje, poškození nebo plném disku
ponechat poslední platný archiv nedotčený, bezpečně pokračovat z ověřeného
bodu. Nevytvářet důvěryhodný otisk jen z potenciálně změněného manifestu.
Bez kompatibilní verze/migrace neotevírat archiv na jiném SHA.

## 3. Přístup a bezpečnost

Google Drive API/connector je možnost, nikoliv potvrzené funkční binární
propojení všech prostředí. ChatGPT konektor sám nezaručuje dostupnost pro
Work/Codex/GitHub Actions, přenos velkých souborů ani provoz při vypnutém PC.
Před implementací ověřit autentizaci, minimální oprávnění, dostupnost,
limity, obnovu po chybě, souběh a způsob bezpečného přenosu velké SQLite.
Vlastník schvaluje konkrétní způsob přístupu/rozsah oprávnění. Přístupové
údaje, tokeny, neveřejné ID souborů a soukromé manifesty nepatří do veřejného
Gitu, logů, PR nebo veřejných artefaktů. Žádné zveřejnění odkazem.
Neuvádět osobní údaje o účtu, jeho fakturaci ani ostatních souborech.
Bez schváleného soukromého transportu používat existující lokální
reprodukční/obnovovací postup; nikdy nezastírat nedostupnost originálu.

## 4. Storage Efficiency

Schválená priorita: uchovávat stejné unikátní informace v co nejmenším
prostoru, bez ztráty sportovní historie, přesnosti a reprodukovatelnosti.
Při návrhu porovnávat:
- Bezeztrátovou kompresi (algoritmus, úroveň, cena CPU/RAM, rychlost obnovy);
- Deduplikaci neměnných bajtů/segmentů/Package snapshotů a společné historie;
- Inkrementální backup, pokud je celý řetězec obnovitelný a ověřitelný;
  prověřit i potřebu periodických úplných checkpointů a cenu čtení;
- Efektivnější SQLite, indexy, datové struktury a zmenšení dočasných souborů;
- Retenci důležitých checkpointů vs. obnovitelných dočasných pracovních kopií.

Neodstraňovat unikátní události, výměny, výsledky, auditní důkazy nebo
sportovní historii, nepřepisovat seedy/identity/hashované formáty bez
schválené kompatibilní změny. Deduplikace podle otisků nezastupuje
ověření skutečných bajtů a jejich původu. Bezpečné obnovy otestovat i při
poškození/chybějící závislosti; nikdy potichu nevytvořit zkrácenou historii.
Nesmí vzniknout neověřitelný řetězec závislostí jen kvůli menšímu archivu.

Měřit podle [technologické roadmapy](GEN2_DEVELOPMENT_ROADMAP.md):
velikost DB/WAL/SHM, fyzické uložené bajty (ne jen logické součty),
kompresní poměr, duplicity, velikost na zápas, turnaj, hráče, týden,
sezonu; špičkový dočasný disk, CPU/RAM, latence a přenos při záloze
a obnově. Využít [existující read-only collector](RUN_STORAGE_MEASUREMENT.md)
a porovnání profilů. Odhad velikosti na základě jedné ~575MB sezony FAX
není naměřená víceletá velikost ani garantovaný kompresní poměr.
Měřit skutečné náklady uchování více checkpointů.

## 5. Provozní rozpočet a retence

Navržené hranice pro společných 30 GB (varovný plán, zatím
neimplementovaný, potvrdit automatické chování):
| Využití projektu | Navržená reakce |
| --- | --- |
| pod 24 GB | Běžný provoz |
| 24 až pod 27 GB | Upozornění, rozpad obsazenosti |
| 27 až pod 30 GB | Doporučit deduplikaci/kompresi, revizi retence |
| 30 GB nebo hrozící překročení | Nepřijímat další cloudové zálohy bez řešení rozpočtu, zachovat již uložená data |

Před přenosem zohlednit očekávanou fyzickou velikost, dočasné duplikáty,
verze souborů a skutečnou dostupnou kapacitu účtu; není možné garantovat
volné místo jen podle rozpočtu projektu. Překročení nesmí poškodit
lokální Save ani běžnou hru. Žádné samostatné mazání důležitých dat bez
schválených pravidel vlastníka, žádné automatické navýšení placené kapacity.
Přesná retenční politika, výjimky pro dočasné objekty a jednotky účtování
jsou zatím otevřené.

## 6. Pozdější pilot

Nezastavovat současný Work. Až bude vhodná etapa, nejdřív převzít existující
lokální recovery nástroje a provést jeden malý neveřejný end-to-end pilot:
založení schváleného úložiště, jednoznačné vyhledání, přenos, ověření,
obnova v odděleném prostředí a pokračování. Poté větší reálný FAX checkpoint,
změřit náklady a až po důkazu obnovitelnosti rozšířit na víceleté kariéry
a další archivní data. Vyřešit správu soukromého katalogu a vazbu na
Squash Engine Archive bez duplikace.
Tento dokument žádný nový přístup, složku, automatizaci nebo přenos dat
nezřizuje a neznamená schválení konkrétního technického řešení.

### Stav pilotu po původní dohodě

Ověřeno založení a opětovné nalezení prázdného neveřejného katalogu.
[Lokální zkouška](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49399841791) prověřila bezeztrátový přenos dvou malých checkpointů s náhradou síťové vrstvy, následnou obnovu, replay a hru. Zatím chybí skutečný přenos binární kariéry na Drive a nezávislá obnova z cloudu. [Rozpracovaný návrh #2194](https://github.com/Jasmetk0/squash-tour-beta/pull/2194) nezavádí přístupové údaje do repozitáře ani neposkytuje souhlas k externímu vydání.
