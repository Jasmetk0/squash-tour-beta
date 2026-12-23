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
  stejné. Zrychlí se tím i veřejný přehled přihlášek ve Vieweru, který zůstává úplný.
- Automatický běh (`gen2_managed_auto_runner`) se zastaví kvůli turnaji s málo přihláškami i tehdy,
  když je z dřívějšího týdne. Výsledky dřívějších turnajů si na začátku přečte ze stránek.

## Měření

Stejný stroj (4 vCPU), stejné databáze, stejné přepínače, vždy dva běhy vedle sebe, takže časy
jsou zatížené souběhem. „Dnes“ je `45dfd409`.

| | v1, dvě sezóny (183 týdnů) | v2, tři sezóny (243 týdnů) |
|---|---:|---:|
| Turnaje celkem / z dřívějších týdnů | 225 / 150 | 225 / 225 |
| Přehled ve stavu kariéry, dnes | 54–55 s | 62 s |
| Přehled ve stavu kariéry, nově | 1,9 s | 0,45 s |
| Velikost přehledu, dnes | 7,3 MB | 10,4 MB |
| Velikost přehledu, nově | 0,55 MB | 0,20 MB |
| Stránka 20 turnajů | 1,9–3,5 s | 1,0–4,3 s |
| Přihlášky jednoho turnaje, všechny stránky po 200 | 4,3–5,3 s | 0,8–1,9 s |

Úplné seznamy sestavené novým kódem mají stejný otisk jako dnes u obou kariér
(`34a7c801fbc4d3c8`, `3196ac61fef6c653`). Stránky dohromady obsahují každý dřívější turnaj
právě jednou, se stejnými počty a výsledkem losu; přihlášky se porovnaly u 7 a 10 turnajů.

## Omezení

- Ve formátu v1 obsahuje poslední rozhodnutí všechny přihlášky od začátku kariéry, takže čtení
  v něm s délkou kariéry dál roste. Formát v2 z #2392 tohle nemá.
- V přehledu zůstává souhrn Finals za každou sezónu. Ve třech sezónách je to celých 0,20 MB.
- Neměřeno: víc než tři sezóny a odezva v prohlížeči na velké kariéře.
