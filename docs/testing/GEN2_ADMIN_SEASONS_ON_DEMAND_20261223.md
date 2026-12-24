# Generation II – starší sezony v Adminu až při otevření

**Draft / HOLD, 23. prosince 2026.** O sloučení rozhoduje Radim.
Základ je společný kandidát #2399 (`45dfd409`). Bez databází, jmen hráčů a lokálních cest.

> Pozdější stav: `GEN2_ADMIN_LONG_CAREERS_20261224.md` rozšiřuje stejný přepínač i na dokončené
> turnaje aktuální sezony a mění tvar odpovědi. Text níže popisuje původní rozsah.

Přepínač `SQUASH_GEN2_HISTORY_ON_DEMAND=1` je ve výchozím stavu vypnutý. Vypnutý nemění
odpovědi ani cesty Adminu. Nejde kombinovat s `SQUASH_GEN2_READ_V2=1`.

## Co se mění

Admin dosud před první odpovědí přečetl a přísně ověřil všechny odehrané zápasy celé
kariéry, takže každá další sezona první zobrazení prodlužovala. Se zapnutým přepínačem:

- `GET …/calendar-tour` vrací doklady jen k turnajům aktuální sezony. Starší turnaje jsou
  v novém poli `deferred_history` se sezonou, názvem a týdnem.
- `GET …/calendar-tour/closed-history?edition_id=…` nebo `?season_index=…` načte jeden starší
  turnaj nebo celou sezonu.
- Webový Admin má část „Starší sezóny“: výběr sezony, seznam turnajů a po kliknutí zápasy a body.

Pole `contributions` v přehledu obsahuje jen body z načtených sezon. Žebříček sám se nemění
a zůstává úplný. Webový Admin toto pole z přehledu nepoužívá.

## Které záruky se mění

- Vše, co se zobrazí, prochází stejnou kontrolou jako dosud: otisk SHA-256, úplná validace
  slotů a zápasů, potvrzený los a výsledek.
- **Změna:** poškození ve starší sezoně neohlásí přehled, ale až otevření daného turnaje nebo
  sezony. Úplný audit a Replay se nemění a čtou celou historii.
- Při otevření jednoho turnaje se u ostatních slotů stejného úseku ověří jen otisk.
- Klíče úseků jen ukazují, kde hledat. Když podle nich turnaj nejde najít, rozhodne aktivní
  okno a potom celá historie, jako dosud.
- Uložená data, sportovní výsledky ani RNG se nemění.

## Měření

4 vCPU, 15 GB RAM, CPython 3.12, nový proces nad kopií stejné databáze, od každé varianty
jeden běh bez souběžné zátěže. Otevření kariéry se nepočítá. Historie se volala přímo, mimo
HTTP a bez přehledu přihlášek. `SQUASH_GEN2_INSPECTION_FINE_PARTS` byl vypnutý.

| Kariéra | Úplná historie | Na vyžádání |
|---|---:|---:|
| Začátek 3. sezony, 152 turnajů: první zobrazení historie | 282,5 s | 0,1 s |
| 6. týden 2. sezony, 84 turnajů: první zobrazení historie | 123,7 s | 17,3 s |
| Otevření jednoho staršího turnaje (osm měření, 15 až 137 zápasů) | – | 1 až 18 s |
| Velikost historie v odpovědi, 152 / 84 turnajů | 12,0 / 6,4 MiB | 0,04 / 0,4 MiB |

Nejhorší případ je konec sezony, kdy přehled čte celou aktuální sezonu. Přímo změřený není.
Načtení jedné celé sezony (76 turnajů) trvalo 128 až 137 s. Strom procesů měl při něm nejvýš
6,3 GiB, při úplné historii 5,6 GiB. Je to součet RSS, sdílené stránky se počítají vícekrát.

Součet přehledu a později otevřených sezon má u obou kariér stejný otisk dokladů i bodů jako
úplná historie.

## Testy

- Skutečná dvousezonní kariéra přes HTTP: přehled a otevřené sezony dají dohromady přesně
  úplnou historii. Draft, Save, Restore do první sezony a zpět, restart, neznámý turnaj
  a poškozený starší turnaj.
- Skutečná kariéra s turnajem přes více týdnů: uzavřený turnaj, jehož zápasy zůstaly
  v aktivním okně, se načte bez čtení celé historie.
- Zápis z jiného připojení, chyba uprostřed čtení a neuložená transakce nenechají staré řádky.
- Web: turnaj se načte až po kliknutí, odpověď z jiné pozice nebo jiného turnaje se odmítne.

Nezávislé review našlo jednu blokující chybu: turnaj držený v aktivním okně spouštěl čtení
celé kariéry. Je opravená a má vlastní test. Samotná oprava už druhé review neměla.

## Limity a další krok

- První zobrazení dál roste s počtem odehraných turnajů aktuální sezony, na jejím konci asi na
  dvě minuty. S délkou kariéry už neroste.
  Kdyby se na vyžádání načítaly i uzavřené turnaje aktuální sezony, byl by přehled bez čekání.
- Seznam starších turnajů roste, asi o 76 krátkých řádků za sezonu.
- Čtení celé sezony najednou trvá minuty a při něm server jiné požadavky nevyřizuje. Web ho
  nepoužívá.
- Kariéra delší než dvě sezony ani Windows změřené nejsou.
