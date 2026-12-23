# Generation II – opakované ověřování Finals minulých sezon

**Draft / HOLD, 23. prosince 2026.** O sloučení rozhoduje Radim.
Základ je `ae7f7309` (`verify/gen2-overnight-20261222`). Bez databází, jmen hráčů a lokálních cest.

Dva přepínače, oba ve výchozím stavu vypnuté. Na konci druhé sezony s oběma trvá první
otevření 63 s místo 178 s, Restore 90 s místo 297 s a otevření po Restore 41 s místo 156 s.
Saved identity jsou shodné a špička paměti klesla z 2 201 na 1 660 MiB.

- `SQUASH_GEN2_ARCHIVE_FACTS=1`: neopakovat validaci v rámci jednoho spuštění.
- `SQUASH_GEN2_FINALS_DIRECT_EVENTS=1` (varianta A): při načtení přísně dekódovat jen
  slot, který obsahuje hledaný zápas. Radim ji 23. prosince schválil jako experiment.
  [Změněné záruky](#varianta-a-co-se-mění-na-zárukách) jsou popsané níže.

## Co se opakuje

Při každém načtení se u každé minulé sezony znovu ověřuje, kdo si zajistil přímou
účast na Finals. K tomu stačí čtyři zápasy, ale program přísně dekóduje a validuje
všech 83 archivních slotů kolem nich (asi 2,6 GB JSON na sezonu). Účtenky příkazů
se při jednom načtení čtou asi třikrát. Restore načítá dvakrát: jednou cíl před
zápisem, jednou nový HEAD po zápisu. Čas proto roste s každou dohranou sezonou.

## Paměť validovaných textů (`SQUASH_GEN2_ARCHIVE_FACTS`)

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
jsou prokazatelně stejné.

## Měření paměti validovaných textů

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

## Varianta A: měření

Oba přepínače zapnuté, kód `9a09035d`, stejný stroj a databáze jako výše, od každé kariéry
jeden běh. Sloupec „Dnes“ je běh s vypnutými přepínači.

| Kariéra | Krok (s) | Dnes | S oběma přepínači |
|---|---|---:|---:|
| Konec S2 | První otevření | 177,7 | 63,2 |
| | Restore | 297,3 | 89,7 |
| | Otevření po Restore | 155,8 | 41,3 |
| | Špička paměti (MiB) | 2 201 | 1 660 |
| S2 W6 | První otevření | 100,9 | 30,6 |
| | Restore | 165,3 | 36,8 |
| W14 | První otevření | 37,2 | 35,3 |
| | Restore | 9,7 | 8,3 |

U S2 W6 běžely krátké testy vedle varianty „Dnes“ (se samotnou pamětí textů trvalo první
otevření 83,3 s). U W14 a W5 běžel vedle nové varianty jiný test. Identity jsou u všech
čtyř kariér, W5, W14, S2 W6 a konec S2, shodné s dřívějšími běhy.

## Varianta A: co se mění na zárukách

Změna platí jen tam, kde se při načtení opakuje už uložené rozhodnutí o Finals: otevření,
Restore, Fork z historie a historické náhledy. Nové přihlášení do Finals během hry čte
všechny své sloty přísně jako dosud.

**Zůstává:**

- Každý slot, který otevření četlo dosud, se dál čte a ověřuje proti SHA-256. Poškozený
  nebo smazaný řádek otevření zastaví. Čtení ale už dnes končí posledním hledaným zápasem
  a archiv mimo tyto úseky otevření nečte. Otisky celé historie ověřuje audit checkpointu.
- Slot s hledaným zápasem se úplně validuje, včetně vlastníka, vítěze, seedu a zdroje.
- Když se zápas takto nenajde, proběhne původní úplné hledání.
- Replay přepínač nepoužívá. Platí to i ve zkušebním spojení s #2391, kde Replay smí číst Finals společně.
- Slot se úplně validuje, kdykoli se načítá jeho zápas nebo historie turnajů v Adminu.

**Ztrácí se:** otevření už neohlásí tyto vady slotu, který k Finals nepotřebuje a jehož
otisk souhlasí. Vznikly by chybou programu při zápisu nebo záměrným přepsáním celého
řetězce otisků, ne poškozením disku.

| Vada nepotřebného slotu | Kdo ji dál ohlásí |
|---|---|
| Neplatný obsah | Replay, detail zápasu, historie turnajů v Adminu |
| Cizí Run nebo Branch | Replay, detail zápasu, historie turnajů v Adminu |
| Chybějící nebo neznámá verze schématu | Replay, detail zápasu, historie turnajů v Adminu |

Dvě výjimky: u záznamu začátku týdne kontroluje Admin jen verzi schématu, obsah ověří až
Replay. Samotný audit checkpointu ověřuje otisky, ne obsah. Mezi otevřením a prvním
zobrazením historie tedy taková vada může zůstat nepovšimnutá, i když se mezitím hraje dál.

`verify` čte vše jako bez přepínače a selže, pokud by varianta A hledaný slot minula.

## Varianta B jako záloha

Výsledek validace uložený na disku. Jednorázový pokus: první otevření konce S2 za 50,0 s.
Každý slot by byl aspoň jednou úplně validovaný, v tom je B silnější než A. Program by ale
musel věřit záznamu z dřívějšího běhu, vázat ho na verzi pravidel a chránit před přepsáním.
Není naprogramovaná. Vrátil bych se k ní, kdyby se u A ukázala vada, kterou má otevření zachytit.

Beze změny kontrol zůstává `SQUASH_GEN2_ARCHIVE_READERS=1` (dva pomocné procesy):
první otevření konce S2 za 114,2 s, S2 W6 za 56,9 s.

## Růst s délkou kariéry

Růst se zmenšil, ale nezmizel. Každá sezona dál přidá čtení a otisk asi 2,6 GB. Mezi S2 W6
a koncem S2 přibylo prvnímu otevření dnes 97 s, s oběma přepínači 33 s. Lineární **odhad**,
ne měření: na konci páté sezony asi 8 min dnes a 3 min s přepínači, na konci pětadvacáté
asi 40 a 14 min. Pro 25–50 sezon bude potřeba přímý odkaz na konkrétní slot místo celého
úseku, což je změna formátu pro nové kariéry.

## Testy

- Skutečná krátká vícesezonní kariéra: otevření, Fork, přerušený zápis, Restore do dvou
  sezon, poškozené kopie, restart a pokračování. Vypnuto, každý přepínač, oba i `verify`
  dávají stejný výsledek. Test hlídá i to, že nové přihlášení do Finals čte vše přísně.
- Plný Replay stejné kariéry bez audit anchoru po Restore a pokračování s oběma přepínači:
  121 revizí, 120 kroků, konečný HEAD souhlasí.
- Poškozený nebo smazaný řádek nepotřebného i známého slotu a účtenky, i s pomocnými procesy.
- Neplatný obsah nepotřebného slotu: s variantou A otevření projde, bez ní, ve `verify`,
  v Replay a při čtení samotného slotu selže. Tento test používá zástupné modely.
- Cizí vlastník, chybějící zápas, neobvyklý zápis ID, pouhý odkaz na ID, více úseků.
- Zkušební spojení s #2391 (`ea730b8e`) a #2392 (`21005438`) je bez konfliktu a cílené testy v něm prošly.

Obě části měly nezávislé review. Nenašlo nic blokujícího. U varianty A našlo, že se týkala
i nového přihlášení do Finals. To je opravené a hlídané testem. Samotné opravy už druhé
nezávislé review neměly.

## Limity

- Neověřeno: Windows na velké kariéře, kariéra delší než dvě sezony, `verify` na velké
  kariéře, plný Replay velké kariéry s přepínači (Replay je nepoužívá).
- Neplatný obsah se správným otiskem jsem nezkoušel na skutečné kariéře. Znamenalo by to
  přepsat celý řetězec otisků.
- Paměť validovaných textů nemá strop. Podle počtu výše roste řádově o stovky kB za sezonu.
