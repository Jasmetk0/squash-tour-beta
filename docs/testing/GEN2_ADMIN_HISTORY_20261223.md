# Generation II – první zobrazení historie turnajů v Adminu

**Draft / HOLD, 23. prosince 2026.** O sloučení rozhoduje Radim.
Základ je `ae7f7309` (`verify/gen2-overnight-20261222`), nezávisle na #2393.
Bez databází, jmen hráčů a lokálních cest.

První zobrazení historie po otevření kariéry trvá na konci druhé sezony 163 s místo 270 s.
Výsledek je shodný a celý strom procesů zabere 6,8 GiB. Přepínač
`SQUASH_GEN2_INSPECTION_FINE_PARTS=1` je ve výchozím stavu vypnutý.

## Kde se čas ztrácí

Admin při prvním zobrazení přísně validuje každou výměnu všech odehraných zápasů celé
kariéry. V profilu připadají asi tři čtvrtiny času na dekódování slotů. Kariéra s turnaji
přes více týdnů se dosud dělila jen na dvě poloviny pro dva procesy.

## Co se mění

Stejná práce se rozdělí na více celých uzavřených úseků, asi na osm až deset, a největší
začínají první. Procesy jsou tři až čtyři, pokud se rodič a všechny procesy vejdou do 8 GiB
podle naměřené potřeby 1 920 MiB na proces a rezervy 256 MiB. Jinak zůstávají dva.

Kontroly se nemění. Každý slot se dál čte, ověřuje proti SHA-256 a úplně validuje. Když
hranice přeruší turnaj, výsledky procesů se zahodí a vše se přečte znovu v jednom procesu,
jako dosud. Výsledky se vyhodnocují v pořadí historie, takže se ohlásí nejstarší chyba.

## Měření

4 vCPU, 15 GB RAM, CPython 3.12, nový proces nad kopií stejné databáze, od každé varianty
jeden běh. Otevření kariéry se nepočítá a pro měření bylo zkrácené. Projekce historie se
volala přímo, mimo HTTP.

| Kariéra | Vypnuto | Zapnuto | Změna |
|---|---:|---:|---:|
| Konec S2, 152 turnajů, 790 událostí (s) | 269,7 | 163,0 | −40 % |
| S2 W6, 84 turnajů, 443 událostí (s) | 122,9 | 85,8 | −30 % |
| Strom procesů, konec S2 (MiB) | neměřeno | 6 816 | |
| Strom procesů, S2 W6 (MiB) | 5 712 | 7 087 | +24 % |

Kód zapnutých běhů je `18da340d`. Běh konce S2 s vypnutým přepínačem je z předchozí verze,
která v tomto stavu dělí práci stejně, a vedle něj chvíli běžely krátké testy. Otisk všech
řádků historie je v každé dvojici shodný.

Paměť je součet RSS, sdílené stránky se tedy počítají vícekrát.

## Testy

- Skutečná krátká vícesezonní kariéra: tři skutečné procesy dají stejné řádky jako čtení
  v jednom procesu a poškozený slot odmítnou.
- Dělení zachová všechny události, pořadí a hranice úseků. Paměťový limit, jiné běžící
  procesy, neznámá paměť a vypnutý stav vracejí dva procesy.
- Pozdější chyba nepřebije starší neúplný úsek.

Nezávislé review nenašlo nic blokujícího. Pořadí chyb, rezerva paměti a chybějící testy
jsou opravené. Samotné opravy už druhé review neměly.

## Limity a další krok

- Na Windows je ověřené jen zjišťování paměti a dělení práce, ne čtení velké kariéry.
  Bez údaje o paměti, například na macOS, zůstává dosavadní chování.
- Čas dál roste lineárně s počtem odehraných zápasů. Více procesů růst neodstraní.
- Po Restore se historie zahodí a načte celá znovu.
- Neměřeno: skutečná HTTP odpověď velké kariéry a kariéra delší než dvě sezony.

Doporučený další krok je načítat v Adminu nejdřív jen turnaje, které se počítají do
aktuálního žebříčku, a starší sezony až po otevření jejich detailu. Každý slot by se dál
validoval při načtení. Mění to ale odpověď API, proto to nejdřív potřebuje rozhodnutí.
