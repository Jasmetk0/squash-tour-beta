# Gen II: čtení historie, otevření a Replay (29. 12. 2026)

Zadání [#2480](https://github.com/Jasmetk0/squash-tour-beta/issues/2480), základ `buuk@a67574fa6`. Podrobná měření a zamítnuté
varianty jsou v komentářích CP-001 až CP-007. Žádný výchozí režim, limit ani formát se nemění.

## Co větev přidává

| Část | Výchozí stav | Co dělá | Jak ji vyjmout |
|---|---|---|---|
| `SQUASH_GEN2_WINDOW_READERS=1` | vypnuto, mimo profil | Při otevření, Restore a Forku dekóduje neuzavřenou část kariéry na více jádrech. | smazat `window_readers.py` a jeho blok v `_decode_cp` |
| `SQUASH_GEN2_CLOSING_FACTS=1` | vypnuto, mimo profil | Přijetí na Finals nedekóduje znovu záznamy, které tentýž proces sám uzavřel. | odebrat `learn_closed_events` a volání v `_close_events` |
| Pauza úklidu v `history_lookup._events` | vždy | Automatický úklid paměti neběží během dekódování jednoho starého záznamu. | vrátit jeden blok |
| Proud náhody pro pomocníky (`archive_of`) | vždy, když pomocníci běží | Pomocník ověřuje se stejnou aritmetikou jako hlavní proces. | nevyjímat, je to oprava |
| `end_readers` zavře i zápisový konec | vždy | Ukončený pomocník nemůže zablokovat úklid. | nevyjímat, je to oprava |

Obě opravy pomocníků se týkají i dnešního `buuk` (`ARCHIVE_READERS`, `FINALS_AHEAD` v profilu `fast`).

## Co kontroluje `WINDOW_READERS`

- Hlavní proces každý řádek sám přečte a ověří jeho otisk.
- Model od pomocníka přijme, jen když se znovu zakóduje přesně na tytéž bajty. Otisk celého checkpointu se počítá jako dřív.
- Chybějící, cizí nebo poškozená odpověď, ztracený i zaseknutý pomocník znamená, že záznam dekóduje hlavní proces.
  Chyba v datech se proto hlásí na stejném místě a stejnou zprávou.
- Spoléhá na to, že stejný program v pomocníkovi provede stejné přísné kontroly. Kontrola, která se v textu neprojeví,
  proběhla jen v pomocníkovi.
- Replay a `audit` ho nepoužívají. Bez kompilovaného modulu, bez volného jádra nebo paměti nezačne.

## Pořadí přenosu

1. `0987df4c2` bez `window_readers` a `runtime_l5`: obě opravy pomocníků s testy.
2. `33ef9ff23`: pauza úklidu.
3. `a8672cbde` a `a28155a4a`: `CLOSING_FACTS`.
4. `2bb5db382` se zbytkem `0987df4c2`: `WINDOW_READERS`.

Body 1 až 3 jsou na sobě nezávislé, bod 4 potřebuje bod 1. Commit `0987df4c2` je potřeba rozdělit ručně, protože
opravuje i nové čtečky. Přenos po částech na čistý `buuk` zatím nikdo nevyzkoušel.
