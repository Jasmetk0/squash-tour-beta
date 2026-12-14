# Interní pilot soukromých checkpointů

Přenos pracuje s již ověřeným adresářem Phase 6. Ponech originál mimo synchronizaci, Git, veřejné artefakty i projektové logy. Jde o experiment na vlastním účtu, bez podpory sdílených složek. Start hry nad souborem na Disku není podporován.

## Lokální zkouška

Pracuj v čistém checkoutu **stejného SHA** a s odpovídajícími závislostmi. Vytvoř čerstvý checkpoint podle [návodu Phase 6](diagnostics/gen2_phase6/checkpoints.md) a uschovej důvěryhodný otisk jeho manifestu mimo adresář zálohy. Starší zálohy vyžadují původní verzi nebo samostatně ověřenou migraci. Výstupní adresář STORE musí být soukromý, mimo repozitář a archiv, na disku s pevnými odkazy. Komprese neposkytuje šifrování.

```sh
umask 077
export PYTHONPATH=src:.
mkdir -m 700 "$STORE"
python -m tools.phase7_reference pack "$ARCHIVE" "$STORE" --manifest-sha256 "$MANIFEST_SHA"
python -m tools.phase7_reference restore-local "$STORE" "$NEW_DB" --recipe-sha256 "$RECIPE_SHA" --manifest-sha256 "$MANIFEST_SHA" --replay
```

Druhý příkaz vrátí mimo jiné recipe_sha256. Uschovej ho nezávisle na úložišti. Použij jej v RECIPE_SHA. Příznak --replay je pro migrovanou L5. Archivuje se celá čistá SQLite jednoho Runu a větve, nikoli libovolný rozpracovaný stav. Spouštěj nové zápisy až na nezávislé obnovené kopii. Vyžaduj Preview, Execute, Save a kontrolu po restartu. Zachovej i doklady pro doplňkové diagnostické skripty, pokud potřebuješ další automatickou reprodukci.

Každý index obsahuje celý původní manifest a uspořádaný seznam všech objektů. Bloky mají až 256 KiB původních dat, zlib 6 a název podle SHA-256 transportních bajtů. Identické objekty se před opětovným použitím ověřují. Starší index není závislostí nového. Rozdílné verze kompresoru mohou snížit podíl shodných bloků. Při chybě může zůstat nepoužitý blok. Neodstraňuj ho bez inventury všech indexů a schválené retence. Lokální záloha neprovádí globální účetnictví Drive.

## Soukromý přenos

Tento pilot je pouze pro čtení. Nevytváří přihlašovací údaje, nezískává souhlasy a nic automaticky nenahrává. Provozní vydavatel katalogu vyžaduje samostatné rozhodnutí vlastníka. Soukromý orientační dokument pro agenty na Disku je odlišný od ověřeného binárního katalogu. Nemá oprávnění sám určit důvěryhodné bajty.

1. Před publikací zkontrolovat rozsah oprávnění a využití projektu včetně Archive, pracovních kopií, verzí a dočasných objektů vůči 30 000 000 000 B. Při neznámé nebo nedostatečné kapacitě cloudový přenos zastavit. Zachovat lokální kopii.
2. V soukromé složce pod jediným vlastníkem znovu použít jen ověřené shodné objekty. Nové bajty přenést jako samostatné binární soubory včetně indexu. Zkontrolovat stažení každého z nich a porovnat přesné bajty. Nikdy nepřepisovat platné objekty.
3. Připravit nový soukromý binární katalog ve stejné složce. Vazby na objekty jsou stabilní ID, vyhledávací jméno je jednoznačný logický klíč včetně světa, ročníku a hranice. Každý vstup musí projít nezávislým testem obnovy před označením verified. Nepoužívat přímé odkazy z veřejných dokumentů.
4. Izolovaně stáhnout a zkontrolovat katalog. Nové stabilní ID a otisk verzovaného katalogu zpřístupnit až po kontrole, odděleně důvěryhodnou cestou. Předchozí sadu ponechat nedotčenou. Aktuální implementace neřeší zápisy více vydavatelů, automatickou rotaci oprávnění ani změnu verze enginu.

Ukázka tvaru privátního katalogu s fiktivními zástupnými hodnotami. Objekty musí zahrnout index i každý odkazovaný komprimovaný blok.

```json
{
  "schema": "squash.private.reference-catalog.v1",
  "folder_id": "FOLDER",
  "objects": {"RECIPE_SHA": "INDEX_FILE", "BLOCK_SHA": "BLOCK_FILE"},
  "entries": {"FAX/2000-2001/before-finals": {
    "status": "verified",
    "recipe_sha256": "RECIPE_SHA",
    "manifest_sha256": "MANIFEST_SHA"
  }}
}
```

Soukromá konfigurace důvěryhodného spouštěče předává SQUASH_REFERENCE_FOLDER, SQUASH_CATALOG_ID a SQUASH_CATALOG_SHA256. Jednorázový krátkodobý přístupový token SQUASH_DRIVE_ACCESS_TOKEN smí dodat pouze pověřený lokální poskytovatel po souhlasu vlastníka. Neposílat do chatu, GitHubu, příkazové řádky, souboru repozitáře ani veřejných úloh. Nepoužívat sdílené nebo nedůvěryhodné počítače. Interní čtení přes [Drive files.get](https://developers.google.com/workspace/drive/api/reference/rest/v3/files/get) vyžaduje autorizaci ke konkrétním objektům. V případě neúplných údajů o vlastnictví, sdílení či překročení limitu se obnova zastaví.

```sh
python -m tools.phase7_reference restore-drive "$REFERENCE_KEY" "$NEW_DB" --replay
```

U velkých checkpointů mohou množství jednotlivých přenosů, ověřování metadat a dočasný prostor převážit nad úsporou. Nejdříve skutečně vyzkoušet malý binární přenos a výpadek spojení. Pro větší dávky následně vyhodnotit seskupení bloků do větších neměnných souborů. Před úspěšným pilotem nespoléhat na cloudovou kopii.
