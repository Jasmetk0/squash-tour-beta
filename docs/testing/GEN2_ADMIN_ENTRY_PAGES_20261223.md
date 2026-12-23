# Stránkovaný přehled přihlášek v administraci (23. 12. 2026)

Základ: společný kandidát #2399, `45dfd409`. Mění se odpověď Admin API a obrazovka.
Sportovní výsledky, RNG, uložená data, Replay, Restore ani Fork se nemění. Bez přepínače.

## Problém

Každé čtení stavu kariéry znovu sestavilo přihlášky **všech** turnajů od začátku kariéry.
Čas i velikost odpovědi proto rostly s každou sezónou, i když je nikdo neprohlížel.

## Co se mění

| Čtení | Obsah |
|---|---|
| Stav kariéry, `entry_portfolio.edition_lists` | Jen turnaje, jejichž týden ještě neskončil, s úplnými seznamy jako dosud |
| Stav kariéry, `entry_portfolio.past_editions` | Nové: počet turnajů z dřívějších týdnů. Když žádný není, pole chybí |
| `GET …/calendar-tour/entry-lists` | Stránka dřívějších turnajů od nejnovějšího: název, sezóna, týden, počty přihlášek, výsledek losu |
| `GET …/calendar-tour/entry-lists/{edition}` | Stránka přihlášek jednoho turnaje podle jména hráče |

- Parametry prvního čtení: `expected_revision_id` (povinný), `season_index`, `before_edition_id`,
  `limit` 1–50. Druhého: `expected_revision_id`, `offset`, `limit` 1–200.
- Obě čtení patří k jedné uložené revizi. Po dalším Save vrátí starý požadavek konflikt 409,
  takže se nesmíchají dvě revize. Neuložené změny neukazují.
- Číslo priority se neposílá a neplyne ani z řazení.
- Obrazovka má novou rozbalovací část „Přihlášky na odehrané turnaje“. Načte se až po otevření.
- Hranice „týden turnaje skončil“ plyne z kalendáře. Odlosovaný a dosud neodehraný turnaj proto
  ve stavu zůstává a upozornění na kolize se vždy týkají turnajů, které stav obsahuje.

## Kontroly

- Seznam uzavřený ve formátu v2 se před vrácením ověří celý proti počtu a otisku v rozhodnutí,
  které ho uzavřelo. Teprve potom se z něj vyřízne stránka.
- Uzavírací rozhodnutí může jmenovat víc turnajů, než kolik jich stránka ukazuje. Jména se dál
  porovnávají s kalendářem u všech, obsah u těch, které se čtou.
- Změna: stav kariéry už při každém čtení znovu nekontroluje losy a uzavřené seznamy dřívějších
  turnajů. Losy se dál ověřují při otevření kariéry a vše v auditu; seznam při svém zobrazení.
- Losy se čtou jedním průchodem archivu místo jednoho hledání na turnaj. Kontroly záznamů jsou
  stejné. Týká se to i veřejného přehledu přihlášek ve Vieweru, který zůstává úplný.
- Starší uložená revize čte losy stejnou dávkou. Dávka hlídá, že se od načtení revize nezměnila
  aktuální hlava větve ani databáze. Zápasy se z takové revize dál přes živé čtení číst nedají.
- Automatický běh (`gen2_managed_auto_runner`) se zastaví kvůli turnaji s málo přihláškami i tehdy,
  když je z dřívějšího týdne. Výsledky dřívějších turnajů si na začátku přečte ze stránek.

## Měření

Stejný stroj (4 vCPU), stejné databáze, stejné přepínače. Na stroji souběžně běžely další úlohy,
takže časy jsou orientační. „Dnes“ je `45dfd409`. První dvě kariéry mají stejný sport a liší se jen formátem.

| | v1, dvě sezóny | v2, dvě sezóny | v2, konec třetí sezóny |
|---|---:|---:|---:|
| Turnaje celkem / z dřívějších týdnů | 225 / 150 | 225 / 150 | 225 / 225 |
| Přehled ve stavu kariéry, dnes | 54–55 s | neměřeno | 60–62 s |
| Přehled ve stavu kariéry, nově | 1,9 s | 0,4–0,5 s | 0,45 s |
| Velikost přehledu, dnes | 7,3 MB | neměřeno | 10,4 MB |
| Velikost přehledu, nově | 0,55 MB | 0,55 MB | 0,20 MB |
| Stránka 20 turnajů | 1,9–3,5 s | 1,2–2,8 s | 1,0–4,3 s |
| Přihlášky jednoho turnaje, všechny stránky po 200 | 4,3–5,3 s | 1,3–1,8 s | 0,8–1,9 s |

Úplné seznamy sestavené novým kódem mají stejný otisk jako dnes (`34a7c801fbc4d3c8` pro obě kariéry
se dvěma sezónami, `3196ac61fef6c653` pro třetí). Stránky dohromady obsahují každý dřívější turnaj
právě jednou, se stejnými počty a výsledkem losu; přihlášky se porovnaly jen u vzorku turnajů.

## Omezení

- Ve formátu v1 obsahuje poslední rozhodnutí všechny přihlášky od začátku kariéry, takže čtení
  v něm s délkou kariéry dál roste. Formát v2 z #2392 tohle nemá.
- Dávkové čtení losů prochází adresář celého archivu. Při dvou až třech sezónách to stojí
  desetiny sekundy, úplně nezávislé na délce kariéry to ale není.
- Po každém Save se rozbalená část v administraci zavře, protože patří k předchozí revizi.
- V přehledu zůstává souhrn Finals za každou sezónu. Ve třech sezónách je to celých 0,20 MB.
- Neměřeno: víc než tři sezóny a odezva v prohlížeči na velké kariéře.
