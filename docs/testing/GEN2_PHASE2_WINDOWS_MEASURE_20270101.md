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
