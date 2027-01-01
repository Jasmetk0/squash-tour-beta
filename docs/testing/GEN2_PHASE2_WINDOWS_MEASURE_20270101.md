# Měření vypnutých voleb na Windows

Radim 1. 1. 2027 rozhodl: `SQUASH_GEN2_HELD_WEEKS` (rychlejší otevírání) se nejdřív změří na skutečném počítači
s Windows. Do té doby zůstává vypnuté. Skript `tools/gen2_phase2/option_measure.py` změří při jednom i přípravu
předem (`SQUASH_GEN2_PREVIEW_AHEAD`), o které se rozhodne později.

## Co je potřeba

Windows x64, Git for Windows (má `sh`), CPython 3.12 x64, asi 8 GiB místa na disku a 40 až 60 minut, kdy na
počítači neběží nic jiného. Notebook v síti. Nic se neinstaluje do systému ani do uživatelského projektu, nečte se
žádná uživatelská kariéra. Vše je v jedné nové složce, kterou jde potom smazat.

## Postup

V PowerShellu, `$W` je nová prázdná složka mimo projekt:

```powershell
git clone --no-checkout https://github.com/Jasmetk0/squash-tour-beta.git $W\repo
cd $W\repo
git fetch origin coord/phase2-I-integration claude/project-thread-326ldy
git -c core.autocrlf=false checkout --detach 0f3c9939e
git config core.autocrlf false
git config user.name measure ; git config user.email measure@localhost
& "$env:ProgramFiles\Git\bin\sh.exe" tools/gen2_phase2/compose_all.sh ../tree held ahead
py -3.12 -m venv $W\venv
& $W\venv\Scripts\python -m pip install "fastapi==0.162.0" "pydantic==2.14.2" "sqlalchemy==2.1.6" "uvicorn==0.54.0" "httpx2==2.18.4" "ziglang==0.14.1"
& $W\venv\Scripts\python tools\gen2_phase2\option_measure.py $W\tree $W\work --zig --limit-gib 5
```

Postup je záměrně připnutý na `0f3c9939e`, pozdější změny větve měření nemění. Skládání musí skončit řádkem `both options: 9be92b816a84b0610df4721b7ef04cb9cb1617fe`, jinak se neměří. `--zig`
sestaví modul C++ bez Visual Studia a ověří ho zkouškou projektu. Při opakování už `--zig` není potřeba a hotová
kariéra se použije znovu. `--limit-gib 5` řekne enginu, že má pro všechny své procesy jen 5 GiB, jako na počítači
s 8 GiB. Není to náhrada skutečného stroje s 8 GiB, paměť se tím nezastaví, jen se změří špička.

Zveřejnit se smí jen `$W\work\summary.json` (systém, procesor, časy, paměť, otisky). Neobsahuje jména ani složky.

Skript v připnutém commitu má chybu v měření paměti (viz Výsledek). Před spuštěním `option_measure.py` proto vezmi
jeho opravenou podobu, sestavy se to netýká:
`git checkout origin/claude/project-thread-326ldy -- tools/gen2_phase2/option_measure.py`.

## Co rozhoduje

1. Uložený obsah je ve všech bězích stejný (`stored content equal`).
2. Otevření a první Fork jsou s volbou zřetelně kratší v obou dvojicích.
3. Špička paměti s volbou není vyšší.

## Zkouška na Linuxu

Celý návod prošel z čisté kopie (sestava, prostředí, modul přes `ziglang`, krátká hra). Modul se přes `ziglang`
přeložil i pro Windows x64, jen jako překlad, spuštěný na Windows ještě nebyl.

Měření `--only open --limit-gib 5`, pořadí vypnuto, zapnuto, zapnuto, vypnuto. Vedle běžela sada testů, časy jsou
proto delší než na volném stroji a platí jen jako zkouška skriptu. Uložený obsah byl ve všech čtyřech bězích stejný.

| | vypnuto | HELD_WEEKS |
| --- | ---: | ---: |
| první otevření | 77,1 / 78,6 s | 31,5 / 29,5 s |
| vytvoření prvního Forku | 19,7 / 17,2 s | 18,1 / 12,8 s |
| otevření Forku | 15,9 / 13,2 s | 13,5 / 8,3 s |
| Restore | 31,0 / 33,0 s | 26,7 / 26,8 s |
| špička paměti všech procesů | 2 545 / 2 562 MiB | 1 176 / 1 130 MiB |

## Výsledek na Windows, 1. 1. 2027

Notebook s Windows 10 (19045), i7-9750H, 15,85 GiB paměti, v síti. CPython 3.12.10, modul C++ sestavený přes
`ziglang` prošel zkouškou projektu. Strom `9be92b816`, `--limit-gib 5`, na začátku volných 6,7 GiB, během měření
nejméně 4,6 GiB. Jeden počítač, jedna zkušební kariéra (FAX, 17. týden druhé sezony), v obou případech dvě dvojice
v pořadí vypnuto, zapnuto, zapnuto, vypnuto. **Uložený obsah byl ve všech bězích každého případu stejný.**

| `HELD_WEEKS` | vypnuto | zapnuto | průměr |
| --- | ---: | ---: | ---: |
| první otevření | 62,5 / 62,0 s | 21,4 / 21,6 s | −65 % |
| vytvoření prvního Forku | 14,6 / 14,8 s | 10,8 / 10,8 s | −26 % |
| otevření Forku | 11,9 / 11,9 s | 8,1 / 8,2 s | −31 % |
| Restore | 23,8 / 24,1 s | 16,3 / 16,2 s | −32 % |
| špička paměti všech procesů | neplatné / 2 326 MiB | 951 / 959 MiB | −59 % |

| `PREVIEW_AHEAD`, obojí s `HELD_WEEKS`, 34 kroků | vypnuto | zapnuto | průměr |
| --- | ---: | ---: | ---: |
| čekání celkem | 39,4 / 37,1 s | 25,4 / 24,4 s | −35 % |
| nejdelší čekání | 4,6 / 4,6 s | 2,8 / 2,2 s | −46 % |
| špička paměti všech procesů | 1 961 / 1 959 MiB | 2 050 / 2 081 MiB | +5 % |
| vyhrazená paměť | 1 930 / 1 931 MiB | 2 140 / 2 139 MiB | +11 % |

Všechna tři kritéria jsou splněná, třetí jen podle jednoho platného měření bez volby. V prvním běhu se měřič
připojil až po spuštění skutečného Pythonu a viděl jen spouštěč z venv (4 MiB, jeden proces). Skript teď spouští
Python přímo, stejně jako `multiprocessing`. Časů a obsahu se chyba netýkala.

Neověřeno: skutečný počítač s 8 GiB, pozdější sezony na Windows, MSVC a ARM.
