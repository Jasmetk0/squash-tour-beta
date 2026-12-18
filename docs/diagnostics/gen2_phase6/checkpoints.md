# Soukromé kontrolní body FAX

Nástroj ukládá celou SQLite jednoho samostatného referenčního Runu s jedinou Branch. Vyžaduje čistý Saved a vlastníka ověřeného proti zadanému Runu, Branch, revizi i otisku. Není to obecný export z více kariér. Gen II pokračuje z L5. Předstartovní snímek nativního Adminu lze pořídit před migrací pomocí `--native`. Pokračování nativní kariéry používá původní Admin a běžný postup migrace.

## Co připravit

Použij čistý checkout stejného commitu, Python 3.11 a jeho uzamčené závislosti. Na Linuxu je sada pro testy v `.github/requirements/fast-ci-linux.lock.txt`. L5 potřebuje kompatibilní libcrypto. Nástroj používá standardní interní profil s Pythonem. Verze Pythonu, platformy, architektury, SQLite, OpenSSL, formátu stavu SHA-256, balíčků, commit a otisk kódu se kontrolují znovu při obnově. Přenos na jinou platformu, aktualizace enginu a přechod na jinou verzi archivu vyžadují zvláštní ověření.

Vlastník si připraví neveřejný lokální adresář mimo checkout. Použij souborový systém s pevnými odkazy, na Windows zkontroluj také oprávnění nadřazené složky. Pro obnovu ponech volné místo na dvě další kopie databáze a režii SQLite. Archiv obsahuje i neveřejné sportovní údaje. Nepřidávej jej, pracovní databázi ani související soubory do Gitu, výstupů workflow, cache, veřejného nebo neschváleného úložiště. Obsah není šifrován. Soukromá kopie na jiném vlastním disku chrání i proti poruše původního disku. Dočasný runner po skončení úlohy tuto kopii nezachová.

## Pořízení a obnova

1. Po potvrzeném Save pozastav zápisy, včetně obnovy a výměny souboru. Existující spojení a čtenáři mohou zůstat otevření. Z ověřeného dokladu převezmi Run, Branch, Saved HEAD a kořen L5. V diagnostice s Finals je poslední položkou seznamu `history` v odpovídajícím `seal.json` dvojice `id` a `root`. Zakládání nové historie vyžaduje nové doklady. Shodné číslo týdne není důkazem stejné historie.
2. V samostatném procesu spusť zachycení do nové složky. Zkontroluj úspěšný návrat a ulož vrácené `manifest_sha256` odděleně od archivu spolu s identitou kontrolního bodu. Samotný otisk neobnoví databázi a neprokazuje původ nedůvěryhodného souboru.
3. Pro obnovu zvol novou cestu mimo archiv. Důvěryhodný otisk převezmi z nezávislého záznamu. Existující soubor, symlink nebo zbytky WAL, SHM či rollback journalu u cíle obnovu zablokují. V případě konfliktu použij jiné jméno a uchovej původní soubory.
4. Spusť nový proces Adminu nad obnoveným souborem, porovnej Saved a týden a teprve na této kopii ověř platnou operaci přes Preview, Execute a explicitní Save. Po restartu zkontroluj novou hlavu. Zachovej původní archiv.

```sh
export PYTHONPATH=src:.
export BETA_ENGINE_MATCH_WORKERS=0
python -m tools.phase6_checkpoint create "$DB" "$ARCHIVE" \
  --run "$RUN" --branch "$BRANCH" --saved-head "$SAVED" --root "$ROOT_HASH"
python -m tools.phase6_checkpoint restore "$ARCHIVE" "$NEW_DB" \
  --manifest-sha256 "$MANIFEST_SHA"
python -m beta_engine.experiment_gen2.internal serve "$NEW_DB" \
  --run "$RUN" --branch "$BRANCH" --port 8012
```

U nativní předstartovní SQLite přidej k `create` volbu `--native`. Hodnota `--root` je v tomto režimu SHA-256 přesných uložených bajtů `branch_saved_revisions.payload_json` dané revize, jak jej eviduje `payload_sha256` v nativním předávacím dokladu. Není to kořen L5. Obnova zvolí režim z ověřeného manifestu. Nativní server vyžaduje `serve "$NEW_DB" --engine gen1`.

## Hranice ověření

- Čtení používá SQLite backup uvnitř čtecí transakce. Zachytí i potvrzené stránky dosud v otevřeném WAL. Zápisy do zdrojové SQLite nástroj neprovádí. Jiný Saved nebo rozpracovaný draft zachycený při následné kontrole vede k odmítnutí. Výsledek vždy představuje zadanou hranici, a to i kdyby se živý Run po záloze posunul.
- Při vytvoření i obnově probíhá kontrola velikosti a SHA-256 kopie, SQLite integrity a cizích klíčů, schématu, identity, draftu a samostatného otevření další obnovené kopie. Nativní vrstva čte validovanou historii Saved. L5 kontroluje vazby revizí, obsah všech přítomných blobů, stránky, segmenty a odkazy, rekonstruuje otisk sportovního checkpointu a otevírá aktuální herní stav. Manifest obsahuje identitu balíčků, verze pravidel, počáteční seed a u L5 také otisk seedů příkazů. Podrobná data zůstávají uvnitř SQLite.
- Volba `restore … --replay` před zveřejněním souboru na lokální cílové cestě navíc vyžádá nezávislý replay L5 od migrace bez kotvy a ověří začátek, konec i počty kroků a revizí. Bez této volby se zápasy znovu neodehrají. Obnova sama nevykonává novou sportovní operaci. Neověřuje znovu úseky před migrací. Zachovej také jejich doklady a původní nativní checkpoint.
- Archiv obsahuje právě `career.sqlite` a `manifest.json`. Manifest se připojí jako poslední. Při přerušení před dokončením lze znovu zachytit tentýž ověřený Saved pod novým jménem. Nástroj nepřepisuje starší snímky. Kontrolní součet není podpis. Obnovuj výhradně vlastní důvěryhodné archivy v soukromé složce bez souběžných zásahů.
- Pro pokračování přes konkrétní diagnostický skript Phase 5 vedle archivu soukromě zachovej i odpovídající verzi skriptu, `inputs.json`, `verify.json`, `migration.json` a `seal.json`. Nativní příprava má navíc vlastní doklady, kopii zdrojového světa a tabulky bodů. Při ručním hraní pokračuj přes Admin. Žádné automatické přidělování diagnostických identit do produkčního Adminu nedoplňuj.

Doporučené samostatné hranice jsou nativní čistý stav před otevřením sezony, dokončená W13, dokončená W59 nebo W60 před výběrem Finals, uložené potvrzené Finals před přechodem a otevřená S2 W2. Každá potřebuje vlastní úspěšnou obnovu a zdokumentovanou možnost pokračovat. Seznam hranic neznamená existenci fyzických archivů.

Cílený test `PYTHONPATH=src:. BETA_ENGINE_MATCH_WORKERS=0 python -m pytest -sv tests/experiment_gen2/test_phase6_checkpoint.py` používá skutečný nativní Run s osmi hráči a dvěma turnaji. Pokrývá nativní kopii, migraci, otevřený WAL, odmítnutý draft, novou cestu L5, replay, další slot, Save, restart a poškození. Tento rozsah sám o sobě nedokládá sezonu FAX s tisícem hráčů ani dlouhodobé uchování dat.
