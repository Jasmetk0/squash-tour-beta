# Diagnostika staršího benchmarku Gen II

Inventář #2217 zjistil čtyři metody unittest mimo kořeny pytest. K jejich
spuštění je třeba čtveřice skutečných stop z jednoho `verified-short`.
Při následném auditu jsem našel dva samostatné archivy a přehrál je odděleně
čtečkou `tools/gen2_controlled_bench/verify_evidence.py` z
`buuk@642e209574408af660c8c44713e6e6133812aad9` na CPythonu 3.11.16.

| Původní běh Actions | Artefakt | Negativní metody | Lokální wall s | CPU s | Max RSS KiB |
|---|---:|---:|---:|---:|---:|
| [49136355595](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49136355595) | 16685329045 | 4/4 | 1,327 | 0,154 | 19 968 |
| [49137547989](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49137547989) | 16685588832 | 4/4 | 1,080 | 0,123 | 19 968 |

[Záznam](verified-short.json) obsahuje piny každého ramene, GitHub job ID,
velikost a SHA-256 obou ZIPů, všech 12 položek v každém z nich, verze,
původní parametry a výsledek místního procesu. Před spuštěním souhlasily
otisky původních matrix.py a segment.py s příslušnými Git objekty, piny
i identity obou workflow a původní krok negativních kontrol. Zdroj čtyř
metod je shodný. Podpůrná matrix.py mezitím prošla změnami, proto má
současná verze samostatný otisk. Obě vstupní databáze mají různé otisky.
Žádný výsledek z jiného běhu se nepoužívá pro akceptaci.

Při opakování vytvořte čerstvý pracovní adresář s podadresářem `evidence`.
Z jednoho ověřeného archivu vložte pouze `1B-0.jsonl`, `2C-0.jsonl`,
`2C-4.jsonl` a `2C-8.jsonl`. Z pracovního adresáře spusťte
`python -B "$CHECKOUT/tools/gen2_controlled_bench/verify_evidence.py"`.
Všechny čtyři soubory zůstaly po doběhnutí byte po bytu shodné. Změny
příkazů, zápasů, uložených kořenů, akumulátoru historie, restartu bez
replaye, fallbacku, restartu pracovníků a prázdného přenosu vstupu
probíhají jen v paměti. Trvalé předání obsahuje otisky a výsledky.
Dostupnost původních ZIPů na GitHubu je časově omezená.

**Doporučení** je ponechat historické měření ve skupině F včetně schopnosti
ověřit jeho podklady. `gen2-controlled-bench.yml` má ruční volbu a push
omezený na větev `work/gen2-controlled-bench-20261213` a vyjmenované cesty.
Rameno B zde znamená historické L5/K-27, rameno C konkrétní čtyřprocesový
kandidát s kompaktním přenosem. Nepoužívá se současná Phase 8.
Zrušení tohoto push filtru by současným běžným PR nepřineslo doloženou
úsporu. Ruční možnost a všechna historická data zůstávají zachována.
