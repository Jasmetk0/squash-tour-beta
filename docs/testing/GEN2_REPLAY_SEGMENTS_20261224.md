# Generation II – úplný Replay po souběžných úsecích

**Draft / HOLD, 24. prosince 2026.** O sloučení rozhoduje Radim. Větev stojí na #2409.
Bez databází, jmen hráčů a lokálních cest.

Úplný Replay bez opory (anchor) dosud běží v jednom procesu od první revize do poslední.
Volba `--workers N` (`internal audit`, `tools/measure_gen2_replay_memory.py`) ho rozdělí na
po sobě jdoucí úseky asi po 100 revizích a pouští je souběžně. Bez volby se nemění nic.

## Proč to dokazuje totéž

Replay u každé revize dokazuje: provedení uložených kroků nad stavem `i − 1` dá přesně uložený
stav `i`. V jednom procesu je stav `i − 1` ještě v paměti a právě se bajtově potvrdil proti
uloženému. Úsek ho proto může stejně dobře načíst z databáze.

- První úsek začíná u základu, jako celý Replay.
- Každý další začíná revizí, kterou předchozí úsek končí. Tu dokazuje předchozí úsek.
- Uspět musí všechny. Základ je prokázaný a každý uložený stav plyne z předchozího, takže
  indukcí je prokázaný i HEAD. Když kterýkoli úsek selže, neplatí nic a hlásí se nejčasnější chyba.
- Restore se porovnává s dřívější revizí, kterou dokazuje jiný úsek. Závěrečný audit K-27 běží
  jednou, v posledním úseku.

Každý krok se provede jednou a každá revize se porovná jednou, jako dosud. Navíc je jen jedno
přísné načtení stavu na začátku úseku. To může odmítnout poškozený stav, který by jeden proces
nečetl, takže Replay po úsecích je nejvýš přísnější.

Úsek při tomto načtení neověřuje znovu celý archiv před sebou (`verify_live_sources`), protože
ani jeden proces to cestou nedělá. Archiv dokazují úseky, které ho vytvořily.

## Paměť

Každý úsek běží v novém procesu, takže se nehromadí fragmentovaná paměť Pythonu. Počet procesů
omezuje počet CPU, volná paměť a strop 8 GiB na celý strom (nejvýš 3 procesy po 2,5 GiB).
Zabitý proces, například kvůli paměti, ukončí Replay chybou a o kariéře nic neříká. Když skončí
hlavní proces, úseky skončí s ním. Tuto chybu odhalilo až první velké měření: tři osiřelé procesy
běžely dál a držely přes 6 GiB. Má vlastní test.

## Měření

Přirozená třísezónní FAX kariéra (1 762 kroků, 15 774 zápasů), kombinace přepínačů C z #2399,
stroj se 4 CPU a 16 GB, nic jiného neběželo.

| | jeden proces | 3 procesy |
|---|---:|---:|
| čas | 5 498 s ¹ | 1 886 s |
| špička paměti celého stromu | 3 501 MiB ¹ | 6 904 MiB |
| provedené kroky a porovnané revize | 1 762 | 1 762 |

¹ Dřívější měření téže kariéry ve vlákně #2391/#2392 (starší kód, jiná sestava přepínačů).
Není to párové měření na stejném stroji. Odpovídá ale součtu: 3 × 1 886 s je 5 658 s práce.

Paměť je blízko stropu 8 GiB. Určují ji tři souběžně rozehraná okna uprostřed sezony, ne
délka kariéry. Každý další úsek začíná v novém procesu.

## Testy

`tests/experiment_gen2/test_replay_segments.py` na skutečné kariéře s Finals: stejný výsledek
jako v jednom procesu, Restore uprostřed s dalším hraním, pokračování od kotvy auditu, zkrácený
rozsah, dvě podvržené revize v různých úsecích (hlásí se první), podvržená revize jen v posledním
úseku, zabitý proces a Fork s vlastním ukazatelem větve. Nezávislé review logiku úseků nerozbilo.

Dále 11 souborů testů auditu, Replay, Finals, Forku a přenosu mezi formáty nad touto větví:
51 testů prošlo.

## Co zůstává otevřené

- Měřená je jedna kariéra na jednom stroji.
- `verify` ani Windows měřené nejsou.
- Zrychlení je dané počtem jader, práce procesoru se nezmenšuje.
