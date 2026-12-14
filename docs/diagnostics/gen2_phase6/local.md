# Uchování kontrolních bodů na vlastním disku

Tato reprodukce používá jednu důvěryhodnou historii FAX, nemění identifikátory běžně vytvářených kariér. Všechny soubory zůstávají na vlastním disku. Ani Gitem ani z dokladů na GitHubu nelze získat již zaniklou SQLite.

## První vytvoření

Příklad pro Linux x86-64, Python 3.11.16, C++17 a čistý lokální klon. Počítej s prostorem na databáze jednotlivých období, archivy i dvě další kopie pro obnovu. Používej soukromý adresář bez automatického sdílení a souborový systém podporující pevné odkazy. Do stávajícího pracovního stromu se nic neinstaluje. Následující příkazy předpokládají výchozí adresář uvnitř klonu. Pracovní cestu lze změnit před prvním spuštěním.

```sh
set -eu
umask 077
private="$HOME/squash-phase6"
mkdir -m 700 "$private"
git fetch origin work/phase6-fax-accept-20261214 diagnostic/phase6-reference-restart-20261214
git show 3c95ac1381891e3633acefa1864cfc572b55771b:tools/phase6_private_run.py > "$private/runner.py"
git worktree add --detach "$private/engine" 7d69b5991d586cf0fd2c324ef5836071c025561a
cd "$private/engine"
python3.11 -m venv "$private/venv"
. "$private/venv/bin/activate"
python -m pip install --only-binary=:all: --require-hashes -r .github/requirements/fast-ci-linux.lock.txt
python -m pip check
python -I tools/build_gen2_canonical.py
python -I tools/build_gen2_canonical.py --check
python -I "$private/runner.py" "$private/first" --until prestart
```

Ulož mimo výstupní adresář obě hodnoty z posledního řádku RESUME_RECEIPT. První otisk ověřuje doklady pro pokračování a druhý hodnotu manifestu SQLite. Neodvozuj důvěryhodný otisk z jediného potenciálně změněného souboru. Před rizikovými změnami zkopíruj celý soukromý výstup i na další vlastní disk.

## Pokračování do dalšího kontrolního bodu

Po návratu do stejného checkoutu a prostředí použij pro RECEIPT první uchovaný otisk daného bodu. Vždy vyber nový adresář. Zdroj zůstává beze změny.

```sh
python -I "$private/runner.py" "$private/next" --until W13 \
  --resume "$private/first/resume-prestart" --receipt-sha256 "$RECEIPT"
```

Podporované zastávky jsou prestart, W2-open, W13, W26, W39, W52, before-finals, after-finals a S2-W2. W13 označuje dokončenou W13. Volba `--until S2-W2 --audit` požaduje navíc nezávislý replay od migrace a přesné porovnání původních dokladů. Při chybě zvol poslední úspěšně potvrzený adresář resume-LABEL a příslušný první otisk. Původní běh ani archiv nepřepisuj.

## Ruční hraní

Adresář `fax-phase5/archive-LABEL` obsahuje career.sqlite a manifest.json. Pro [samostatnou obnovu](https://github.com/Jasmetk0/squash-tour-beta/blob/7d69b5991d586cf0fd2c324ef5836071c025561a/docs/diagnostics/gen2_phase6/checkpoints.md) použij druhý otisk MANIFEST. Vygeneruj novou kopii mimo archiv. Run a Branch čti z ověřeného manifestu. Nástroj podporuje obnovu v přesně shodné verzi. Nepoužívej tuto kopii na jiném SHA bez migrace.

Na této konkrétní verzi 7d69b599 spouští aktivní rozhraní po sestavení webu dva samostatné procesy. Spusť příkazy ze stejného checkoutu, první dva pro sestavení stačí jednou. Druhý terminál potřebuje také hodnoty RUN a BRANCH. Pouze pro vlastní interní test v lokální smyčce. Před použitím zvaž otevřený stav SonarCloud a navazující opravu v předání.

```sh
npm --prefix web ci --ignore-scripts
VITE_API_BASE_URL='' npm --prefix web run build
PYTHONPATH=src:. SQUASH_GEN2_READ_V2=1 python -m beta_engine.experiment_gen2.internal serve "$NEW_DB" --run "$RUN" --branch "$BRANCH" --port 8012
```

```sh
node web/scripts/phase6-serve.mjs 8012 "$RUN" "$BRANCH"
```

Na nativním předstartovním bodě lze pokračovat nativním postupem. Aktivní Admin Gen II vyžaduje migraci. Pro ruční hru je vhodná kopie před Finals. Diagnostické porovnání a ruční hru prováděj na dvou různých obnovených souborech.
