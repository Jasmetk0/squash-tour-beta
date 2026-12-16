# Uchování kontrolních bodů na vlastním disku

Tato reprodukce používá jednu důvěryhodnou historii FAX, nemění identifikátory běžně vytvářených kariér. Všechny soubory zůstávají na vlastním disku. Ani Gitem ani z dokladů na GitHubu nelze získat již zaniklou SQLite.

## První vytvoření

Příklad pro Linux x86-64, Python 3.11.16, C++17, Node 22 a čistý lokální klon. Počítej s prostorem na databáze jednotlivých období, archivy i dvě další kopie pro obnovu. Používej soukromý adresář bez automatického sdílení a souborový systém podporující pevné odkazy. Do stávajícího pracovního stromu se nic neinstaluje. Následující příkazy předpokládají výchozí adresář uvnitř klonu. Pracovní cestu lze změnit před prvním spuštěním.

```sh
set -eu
umask 077
private="$HOME/squash-phase6"
mkdir -m 700 "$private"
git fetch origin work/phase6-fax-accept-20261214 diagnostic/phase6-reference-restart-20261214
git show 9c9e949dc6d15bf1b8472a4237682b6cb2de7947:tools/phase6_private_run.py > "$private/runner.py"
git worktree add --detach "$private/engine" 60c378bf209b559c3809a7a6c0225aba5ee52089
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

Adresář `fax-phase5/archive-LABEL` obsahuje career.sqlite a manifest.json. Pro [samostatnou obnovu](https://github.com/Jasmetk0/squash-tour-beta/blob/60c378bf209b559c3809a7a6c0225aba5ee52089/docs/diagnostics/gen2_phase6/checkpoints.md) použij druhý otisk MANIFEST. Vygeneruj novou kopii mimo archiv. Run a Branch čti z ověřeného manifestu. Nástroj podporuje obnovu v přesně shodné verzi. Nepoužívej tuto kopii na jiném SHA bez migrace.

Pro novou hrací kopii W13 z předchozího příkladu zadej do MANIFEST_SHA druhý otisk ze samostatně zaznamenaného řádku pro W13. Při další obnově zvol jiný název pro NEW_DB. Do archivu nikdy přímo nezapisuj.

```sh
export PYTHONPATH=src:.
export BETA_ENGINE_MATCH_WORKERS=0
ARCHIVE="$private/next/fax-phase5/archive-W13"
NEW_DB="$private/play-after-W13.sqlite"
python -m tools.phase6_checkpoint restore "$ARCHIVE" "$NEW_DB" --manifest-sha256 "$MANIFEST_SHA"
RUN="$(python -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["scope"]["run"])' "$ARCHIVE/manifest.json")"
BRANCH="$(python -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["scope"]["branch"])' "$ARCHIVE/manifest.json")"
```

Na verzi 60c378bf obsluhuje lokální klient i API přímo stejný server. Spusť příkazy ze stejného checkoutu. První dva pro sestavení stačí jednou. Otevři vypsanou adresu. Ověř na obrazovce Run, Branch, týden a Saved. Po práci ukonči server a ponech archiv beze změny. Pro nový bod po ruční hře zachyť novou čistou Saved revizi do odlišného adresáře.

```sh
npm --prefix web ci --ignore-scripts
VITE_API_BASE_URL='' npm --prefix web run build
PYTHONPATH=src:. SQUASH_GEN2_READ_V2=1 python -m beta_engine.experiment_gen2.internal serve "$NEW_DB" --run "$RUN" --branch "$BRANCH" --port 8012 --web
```

Na nativním předstartovním bodě lze pokračovat nativním postupem. Aktivní Admin Gen II vyžaduje migraci. Pro ruční hru je vhodná kopie před Finals. Diagnostické porovnání a ruční hru prováděj na dvou různých obnovených souborech.

## Ověřený rozsah

[Lokální postup na přesné verzi](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49354052605/job/151882898918) použil engine `60c378bf209b559c3809a7a6c0225aba5ee52089` a pomocný program `9c9e949dc6d15bf1b8472a4237682b6cb2de7947`. Nový adresář pro předstartovní stav, nový pro W2 po migraci, další pro W13 a ještě jeden pro nezávislou hru. Změněný doklad zabránil otevření kopie. Porovnání W13 pokrylo 69 položek historie a 148 příkazů. Zdroj i obnovený soubor měly 126 754 816 shodných bajtů.

Po obnově W13 se v prohlížeči otevřela S1 W14 s 1 000 hráči a 18 uzavřenými edicemi. Při omezení na jeden logický procesor proběhla kontrola historie, Preview přihlášek, skutečný Execute, Save a nové úplné čtení. Původní archiv zůstal shodný. [Síťové výsledky](one-cpu.json). Zkouška se týká Linuxu. Dočasná kopie z běhu již není k dispozici. Postup neověřuje přenos mezi verzemi ani provoz na Windows.
