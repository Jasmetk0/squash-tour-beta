# Generation II – opakované ověřování Finals minulých sezon

**Draft / HOLD, 23. prosince 2026.** O sloučení a o návrhu níže rozhoduje Radim.
Základ je `ae7f7309` (`verify/gen2-overnight-20261222`). Bez databází, jmen hráčů a lokálních cest.

S přepínačem `SQUASH_GEN2_ARCHIVE_FACTS=1` trvá na konci druhé sezony Restore 88 s
místo 297 s a otevření po Restore 42 s místo 156 s. Saved identity jsou shodné.
Úplně první otevření v novém procesu (asi 180 s) se tím nemění. Jeho zrychlení je
návrh ke schválení, v kódu zapnout nejde.

## Co se opakuje

Při každém načtení se u každé minulé sezony znovu ověřuje, kdo si zajistil přímou
účast na Finals. K tomu stačí čtyři zápasy, ale program přísně dekóduje a validuje
všech 83 archivních slotů kolem nich (asi 2,6 GB JSON na sezonu). Účtenky příkazů
se při jednom načtení čtou asi třikrát. Restore načítá dvakrát: jednou cíl před
zápisem, jednou nový HEAD po zápisu. Čas proto roste s každou dohranou sezonou.

## Co přepínač dělá

Otevřené úložiště (`L5Store`) si pamatuje malý výsledek dokončené přísné validace:
které zápasy slot obsahuje a které edice účtenka uzavírá. Klíčem je model a SHA-256
otisk textu.

- Každé další použití znovu přečte řádek z databáze a znovu ověří jeho SHA-256.
- Vše, co se hledá, se pokaždé znovu dekóduje, validuje a porovná.
- Neúspěch se nepamatuje, poškozený text selže pokaždé.
- Nic se neukládá na disk. Nový proces začíná bez znalostí. Replay přepínač nepoužívá.
- Na konci druhé sezony jde o 1 366 záznamů, uložené by měly 244 kB.
- `verify` dekóduje vše jako bez přepínače a selže, když se odpověď liší.

**Čeho se vzdává.** Druhé načtení ve stejném procesu už znovu nedekóduje text, který
nehledá a který tento proces jednou úspěšně validoval. Dosavadní kód měl výslovně
napsáno, že Reopen a Restore takový dřívější důkaz nepoužívají. Rozdíl by mohl
zachytit jen chybu samotného běžícího procesu (například vadnou paměť), protože bajty
jsou prokazatelně stejné. I proto je přepínač vypnutý a zapnutí patří do rozhodnutí níže.

## Měření

4 vCPU, 15 GB RAM, CPython 3.12, každý běh v novém procesu nad vlastní kopií stejné
databáze, od každé varianty jeden běh. Měřený kód je `28e8396b`. Pozdější commit po
review mění klíč, práci dětských procesů a testy.

| Konec S2 (1 202 revizí, 1,89 GB), bez souběžné zátěže | Vypnuto | Zapnuto | Změna |
|---|---:|---:|---:|
| První otevření (s) | 177,7 | 180,0 | +1 % |
| Audit checkpointu (s) | 24,5 | 23,8 | −3 % |
| Druhé otevření ve stejném procesu (s) | 203,4 | 48,8 | −76 % |
| Restore (s) | 297,3 | 88,1 | −70 % |
| Otevření po Restore (s) | 155,8 | 41,9 | −73 % |
| Špička paměti (MiB) | 2 201 | 1 911 | −13 % |

| S2 W6 (683 revizí, 970 MB) | Vypnuto | Zapnuto |
|---|---:|---:|
| První otevření (s) | 100,9 | 83,3 |
| Druhé otevření ve stejném procesu (s) | 96,4 | 28,0 |
| Restore (s) | 165,3 | 43,4 |
| Otevření po Restore (s) | 73,7 | 20,5 |
| Špička paměti (MiB) | 2 480 | 2 337 |

U S2 W6 běžely během obou variant krátké testy, víc během varianty „Vypnuto“. Rozdíl
u prvního otevření je tím zkreslený a není zlepšením. Rozhodující je tabulka z konce S2.

| W14 (bez minulých Finals, kód `1bd8e392`) | Vypnuto | Zapnuto |
|---|---:|---:|
| První otevření (s) | 37,2 | 37,3 |
| Restore (s) | 9,7 | 8,3 |
| Špička paměti (MiB) | 5 264 | 5 263 |

Otisk identit zahrnuje HEAD, komponenty, souhrn, otisky checkpointu a Tour, žebříček
a audit před Restore i po něm. V každé dvojici je shodný.

## Návrh: první otevření v novém procesu

Jednorázové pokusy mimo tento PR, po jednom běhu, kód `1bd8e392`, zapnutý přepínač:

| První otevření (s) | S2 W6 | Konec S2 | Co se mění na kontrolách |
|---|---:|---:|---|
| Dnes | 83,3 | 180,0 | – |
| C: dva pomocné procesy (`SQUASH_GEN2_ARCHIVE_READERS=1`, už existuje) | 56,9 | 114,2 | nic, jen víc paměti |
| A: dekódovat jen slot, jehož text obsahuje hledaný zápas | 34,4 | 66,5 | viz níže |
| B: výsledek validace uložený na disku | neměřeno | 50,0 | program věří dřívějšímu běhu |

**A.** Každý slot by se dál četl a ověřoval proti SHA-256. Přísně by se dekódoval jen
slot, v jehož textu je hledané ID zápasu. Kanonický text bez toho ID ten zápas obsahovat
nemůže, takže odpověď pro Finals je stejná, a nenalezený zápas by otevření zastavil. Ztratí se vedlejší efekt: otevření by už
neodhalilo slot, který má správný otisk, ale neplatný obsah, tedy chybu programu při
zápisu, ne poškození dat. Takové sloty dál najde plný Replay a historie turnajů v Adminu.
Ostatní archivní sloty takto otevření nevaliduje ani dnes.

**B.** Je o 17 s rychlejší než A, ale potřebuje ukládat výsledek, vázat ho na verzi
pravidel a zneplatňovat ho. Hlavně by program věřil záznamu, který si sám nevytvořil.

**Doporučení:** schválit A a zapnutí `SQUASH_GEN2_ARCHIVE_FACTS` po sloučení, B nedělat.
Bez souhlasu zůstává C jako cesta beze změny kontrol.

Žádná varianta růst neodstraňuje. Každá sezona dál přidá čtení a otisk asi 2,6 GB.
Mezi S2 W6 a koncem S2 přibylo dnes 97 s, u A 32 s. Lineární **odhad**, ne měření: na
konci páté sezony asi 8 min dnes a 3 min s A, na konci pětadvacáté asi 40 a 13 min.
Pro 25–50 sezon bude potřeba i menší archiv nebo přímý odkaz na konkrétní slot místo
celého segmentu, což je změna formátu pro nové kariéry.

## Testy

- Otevření, Fork, přerušený zápis, Restore, poškozené kopie, restart a pokračování na
  skutečné krátké vícesezonní kariéře: s přepínačem i bez něj shodné výsledky.
- Poškozený nebo smazaný řádek již známého slotu a účtenky, i s pomocnými procesy.
- Jiný Run nebo Branch, jiný model, Replay, režim `verify` pro sloty, účtenky i děti.
- Zkušební spojení s #2391 (`1458914f`) a #2392 (`50623f72`) bez konfliktu, 144 testů a zmíněná kariéra prošly.

Nezávislé review `28e8396b` nenašlo nic blokujícího. Chybějící testy, klíč podle modelu,
zbytečná práce dětí a zastaralé komentáře jsou opravené. Samotné opravy
už druhé nezávislé review neměly, jen testy.

## Limity

- Neověřeno: Windows, kariéra delší než dvě sezony, `verify` na velké kariéře, plný
  Replay velké kariéry s přepínačem (Replay ho nepoužívá).
- Paměť úložiště nemá strop. Podle počtu výše roste řádově o stovky kB za sezonu.
- **Větší brzda Adminu.** První zobrazení historie turnajů po otevření trvalo na konci S2
  dalších 310 s (jeden běh, čistá funkce mimo HTTP). Není součástí této změny, ale pro
  uživatele je delší než samotné otevření.
