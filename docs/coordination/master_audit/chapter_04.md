# §4 · Packages a jejich skládání — rozpracováno

[Metodika](README.md) · [Osnova](chapter_index.md) · [Zdroje](source_registry.md)

23. 12. 2026 · pokračovací dávka. B = fa4cd02dc5227768f75b3d12d3501a40ded30a68, C = ae7f73098186bfb709db4db2ce9c1b5c27e51ef3. Pouze audit, ne rozhodnutí ani integrace. Výřez, nikoli kompletní jmenovatel kapitoly. Cesta generického Product Runu není bez dalšího důkaz nativního Managed Gen II. Převzaté důkazy §2 V18–19, V36–37 a §3 V47 se neopakují. Nová vlastní úzká sonda T04-1 níže.

## Evidence a nálezy

### FIND-04-001 · P1 · Chybějící závislost se objeví až po potvrzení (F1)

**Reprodukováno B i C.** Generický PreviewRequest nese celý document, C i calendar_weeks; teprve ConfirmRequest nese selected_entities. B [RunPackageService._preview/confirm](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_package_service.py#L199-L697) sestaví available_targets z aktuálního stavu a všech validních příchozích položek. C [reference target review](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_package_service.py#L137-L167) navíc vylučuje blokovaná data, ale nezná výběr. Oba pak confirm přepočte preview celého dokumentu, vybere subset a zapíše pouze vybraný payload. Výsledný validátor povolí nepřítomný cíl a uchová source dvojici. To je správně pro bezpečné unresolved, ale náhled před potvrzením nemá pravdu o skutečném výsledku.

**T04-1.** Python 3.12.16, Linux, izolované B/C, dočasná SQLite. Helper z `tests/application/test_run_package_snapshot.py` na každém pinu. Vlastní nový scénář: prázdný Run, Setup Category K a Series S s referencí na K, preview celého dokumentu, potvrdit jen S, další preview a Save/reopen. Pozorované výstupy shodné na B i C:

| Krok | Výsledek |
|---|---|
| Preview | unresolved=(), automatically_resolvable=(), conflicts=() |
| Confirm | draft_version 1; pouze ('series','s') |
| Další preview | unresolved=('series/s->category/k',) |
| Save/reopen | otisk shodný s potvrzeným stavem; reference ('category','k') přetrvala |

Reproduktor, m je lokální pomocný modul uvedeného testovacího souboru:

```python
repo=m.repo(url); m.empty(repo); service=m.RunPackageService(repo)
category=m.doc(m.PackageType.CATEGORY, 'category',
    entities=(m.entity('k', {'name':'K'}, 'category'),))
ref=m.SourceReference(source_package_id='category',
    source_entity_id='k', expected_entity_kind='category')
series=m.doc(m.PackageType.SERIES, 'series',
    entities=(m.entity('s', {'name':'S'}, 'series', refs=(ref,)),))
setup=m.CanonicalPackageDocument(package_type=m.PackageType.SETUP,
    package_id='setup', source_version=1, explicit_scope=('world',),
    children=(category,series))
before=service.preview(run_id='run',branch_id='a',document=setup)
r=m.apply(service,setup,selected_entities=('series/s',))
after=service.preview(run_id='run',branch_id='a',
    document=m.doc(m.PackageType.WORLD,'empty',entities=()))
saved=m.RunWorkingDraftService(repo,m.ids('r1','audit1')).save(
    run_id='run',branch_id='a',expected_draft_version=1)
reopened=m.RunPackageService(m.repo(url)).get(run_id='run',branch_id='a')
assert not before.unresolved and after.unresolved
assert reopened.fingerprint==r.state.fingerprint
```

Důkaz je ze service, nikoli plné browser cesty. Neprokazuje ztrátu dat ani sportovní chybu. Pozdější test má prověřit UI a kompatibilitní konflikt nevybrané navržené verze cíle (statické riziko). B [RunPackageSetupPanel](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/RunPackageSetupPanel.tsx#L111-L115) navíc blokuje kopii pro libovolnou invalid/conflict položku, C [stejná cesta](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunPackageSetupPanel.tsx). Schopnost generického backendu vybrat nezávislé validní položky proto neprokazuje běžné UX.

### FIND-04-002 · P1 · Player Package v obecné správě chybí (F2)

Staticky B/C: [PackageType B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/run_packages.py#L45-L51) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/run_packages.py#L41-L47) vyjmenovává pět typů, nikoli Player, a generický HTTP preview tento typ validuje. [B/C katalog](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/admin/packageCatalog.ts#L1-L37) má filtr Players, ale skutečné položky pouze z World/Countries. Hledání alternativních routerů a player_package / Player Package neukázalo další produktovou správu. Zahrnutí hráčů do správy Packages je rozhodnuto M651/M667; jejich přesné schéma, historický čas a skladba se Setupem otevřené. Neodvozovat právo kopírovat falešnou historii.

### FIND-04-003 · P1 · World verze a fingerprint nejsou jedna historie (F3)

Staticky B/C shodné [update_country](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/world_package_countries_service.py#L287-L333): edit zapisuje do aktuálního adresářového World Package, validační chyba vrátí původní payload; nový obsahový fingerprint odliší změnu, ale žádný nový version záznam ani archiv starého payloadu nevzniká. [Registry](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/world_package_registry_service.py) version čte z world.json. [Clone](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/world_package_clone_service.py#L161-L192) kopíruje strom, nové world_id, custom metadata, ale ne explicitní reset version. Aktuální FAX zdroj je v1, takže v1 klonu není problém; jiná zdrojová verze je podmíněná neověřená mezera. Nezaměnit neměnný Run snapshot za verzovanou správu globálních zdrojů. Problém M846–848 je před větším authoringem historických šablon.

### FIND-04-004 · P1 · Nativní Gen II má omezenou tvorbu kompozic (N1)

[C snapshot_new_run_packages](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/new_run_package_snapshot.py#L13-L66) odmítá children, prázdné dokumenty, nevalidní entity a reference. [Managed Admin](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/gen2_managed_admin.py#L208-L270) zakládá přes profil. Obecná služba odmítá editaci native_fork_saved_root.v2 ([B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_package_service.py#L115-L129) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_package_service.py#L112-L128)). Není to doklad nemožnosti odehrát FAX; jde o produktovou správu libovolné kompozice. Viz FIND-01-002.

## Lokátory

A: RunPackageService (odkazy F1): current map klíč zdrojová dvojice; optimistic HEAD/draft/preview hash, transakce BEGIN IMMEDIATE, command receipt, explicitní konflikt keep_run/use_source, nedestruktivní subset. D: [B domain](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/run_packages.py#L45-L247) / [C domain](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/run_packages.py#L41-L280); [B storage](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/run_package_state.py) / [C storage](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/run_package_state.py): data by value, source identity/version, hash, Run/branch keys, revalidace při čtení, Saved capture/remap.

W: [world edit guard](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/world_package_countries_service.py#L202-L214), registry/clone F3, shodné bloby B/C. CAT: F2 a PackagesHome; typ a filtr samy nestačí. R: [B calendar adapter](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_package_run_adapter.py), [C date review](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_import_review.py), [C service](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_package_service.py#L254-L372). C ruční korekci termínu váže k otisku preview a Saved clock. V1 = §2 V18/19 (World selection, konflikt, Save/restart), V2 = §2 V36/37 (ATP Setup/import, 11 Category, 164 Series, 2444 Calendar entit, uložení; ne playthrough), V3 = §3 V47 (Unresolved po Save/Restore/export). Všechny výsledky jsou již dříve zaznamenané.

## Samostatné kalendářní změny

C obsahuje #2378 (head 68083d4d, shodná importní služba, date review, UI, test_calendar_import_target_guard.py) i #2377 (head 1dd348fa, shodný migration planner a fork staging, [C Saved blocker](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/internal.py#L67-L116)); přesto ancestry PR nejsou totožné. Přímý #2360/#2387 checkpoint fb734d9d má pouze [#2295 bounds check](https://github.com/Jasmetk0/squash-tour-beta/blob/fb734d9d9186ad0b1545d212836a460d93d78c12/src/beta_engine/application/run_package_service.py#L275-L290), B nemá pozdější guards. #2107 zůstává otevřeno; žádná nová end-to-end akceptace. Další audit §6/13/15.

## Doporučení (nikoli schválené změny)

- PROPOSAL-04-001: Preview jako transakční plán s výběrem a volbami keep_run/use_source v otisku; reference nad skutkovým výsledným stavem. Výhoda: viditelný skutečný unresolved, bezpečnější volba; nevýhoda: preview znovu po editaci výběru. Testovat nejdřív T04-1 přes UI.
- PROPOSAL-04-002: Jediný zdrojový version store (authoring -> reviewed canonical document -> Run snapshot -> Saved sportovní autorita), uložení globálního World vytvoří novou immutable verzi. Nativní Gen II používá stejný kontrakt; ne druhý sportovní katalog. Cena: migrace adresářové správy a compatibility politika. Nevytvářet změny produkčního kódu v auditním PR.
- Priorita: hratelný běžný Admin průchod FAX 76 a ATP 2000–26, bezpečné kompozice, Save/restart/Restore/Fork, sportovní integrita. Barvy upozornění až po správné vazbě. Schéma Player Package navrhnout odděleně, nikoli změnit generování.

## Inventura – rozpracovaný výřez

Tabulka níže je dílčí. I = IMPLEMENTED, P = PARTIAL, X = INCORRECT, U = NOT YET AUDITED, O = UNDECIDED, N = NOT IMPLEMENTED. Ověřená shoda není odvozena jen z přečtení kódu. Zdroj M je Master stejného pinu B/C. Druhá dávka níže inventarizuje §4.3–6, §4.10 a §4.12; detailnější audit dosud U položek a kontrola překryvů zůstávají otevřené. ID jednou zveřejněná neměnit.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-04-0001 | 637 | Založit Run bez Package | IMPLEMENTED | PARTIAL | §3/V09 N1 | Ø |
| MA-04-0002 | 637 | Ruční sestavení Runu bez balíčku | PARTIAL | PARTIAL | §3/MA-03-0144 | Ø |
| MA-04-0003 | 637 | Pozdější aplikace jednotlivých Packages | PARTIAL | PARTIAL | A V1 N1 | Ø |
| MA-04-0004 | 637 | Pozdější aplikace více Packages | PARTIAL | PARTIAL | A V2 N1 | Ø |
| MA-04-0005 | 639 | Převzít jen vybraný payload | PARTIAL | PARTIAL | A V1 N1 | Ø |
| MA-04-0006 | 639 | Uložit identitu zdrojového Package | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0007 | 639 | Uložit číslo jeho verze | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0008 | 639 | Kopie není živým odkazem | IMPLEMENTED | PARTIAL | A D N1 | Ø |
| MA-04-0009 | 641 | Změna zdrojového souboru nemění importovaný payload | IMPLEMENTED | PARTIAL | D N1 | Ø |
| MA-04-0010 | 641 | Edit Runu nemění globální Package | IMPLEMENTED | PARTIAL | A D N1 | Ø |
| MA-04-0011 | 641 | Edit Runu nemění jiný Run | IMPLEMENTED | PARTIAL | D N1 | Ø |
| MA-04-0012 | 641 | Aktualizace jen samostatnou explicitní operací | IMPLEMENTED | PARTIAL | A N1 | Ø |
| MA-04-0013 | 641 | Aktualizace vyžaduje preview | IMPLEMENTED | PARTIAL | A V1 N1 | Ø |
| MA-04-0014 | 641 | Aktualizace validuje obsah a závislosti | PARTIAL | PARTIAL | A F1 | Ø |
| MA-04-0015 | 641 | Aktualizace vyžaduje rozhodnout lokální konflikt | IMPLEMENTED | PARTIAL | A N1 | Ø |
| MA-04-0016 | 643 | Změna importovaného obsahu náleží dané branchi | IMPLEMENTED | PARTIAL | D N1 | Ø |
| MA-04-0017 | 643 | Ruční časově platný obsah dané branche | PARTIAL | PARTIAL | §3 D N1 | Ø |
| MA-04-0018 | 643 | Ostatní branche automaticky neměnit | IMPLEMENTED | PARTIAL | D N1 | Ø |
| MA-04-0019 | 643 | Víc branchí měnit jen kontrolovanou operací | PARTIAL | PARTIAL | Ø R4S | Ø |
| MA-04-0020 | 645 | Absence Package není globální chyba | PARTIAL | PARTIAL | §3/V09 N1 | Ø |
| MA-04-0021 | 645 | Chybějící obsah blokuje jen dotčenou operaci | PARTIAL | PARTIAL | §3/MA-03-0163 N1 | Ø |
| MA-04-0022 | 647 | Priorita více Packages stejného typu otevřená | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0023 | 647 | Přesná pravidla merge/replacement a scope otevřena | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0024 | 647 | Tichý přepis zakázán | PARTIAL | PARTIAL | A F1 | Ø |
| MA-04-0025 | 651 | World Package jako zdrojový typ | IMPLEMENTED | IMPLEMENTED | W A | Ø |
| MA-04-0026 | 651 | Category Package jako zdrojový typ | PARTIAL | PARTIAL | A CAT | Ø |
| MA-04-0027 | 651 | Series Package jako zdrojový typ | PARTIAL | PARTIAL | A CAT | Ø |
| MA-04-0028 | 651 | Calendar Package jako zdrojový typ | PARTIAL | PARTIAL | A CAT | Ø |
| MA-04-0029 | 651 | Setup Package jako zdrojový typ | PARTIAL | PARTIAL | A CAT | Ø |
| MA-04-0030 | 651,667 | Player Package zahrnout do správy první PA | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT F2 | Ø |
| MA-04-0031 | 651,667 | Přesné schéma a rozsah Player Package otevřeny | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0032 | 653–655 | Vestavěný zdroj není editovatelný z enginu | PARTIAL | PARTIAL | W CAT | Ø |
| MA-04-0033 | 657 | Lokální zdrojový Package je editovatelný | PARTIAL | PARTIAL | W CAT | Ø |
| MA-04-0034 | 659 | Duplikace vytvoří nezávislou lokální kopii | PARTIAL | PARTIAL | W | Ø |
| MA-04-0035 | 659 | Duplikace má nové ID a verzi 1 | PARTIAL | PARTIAL | W F3 | Ø |
| MA-04-0036 | 659 | Duplikace ponechá originál nedotčen | PARTIAL | PARTIAL | W | Ø |
| MA-04-0037 | 661 | Snapshot upravitelný jen pro tento Run | PARTIAL | PARTIAL | A D N1 | Ø |
| MA-04-0038 | 661 | Read-only Run chrání vložený obsah | IMPLEMENTED | PARTIAL | A N1 | Ø |
| MA-04-0039 | 663 | World Package samostatně importovat | IMPLEMENTED | IMPLEMENTED | V1 W | Ø |
| MA-04-0040 | 663 | World Package samostatně exportovat | PARTIAL | PARTIAL | Ø R4X | Ø |
| MA-04-0041 | 663 | Category Package samostatně import/export | PARTIAL | PARTIAL | A CAT | Ø |
| MA-04-0042 | 663 | Series Package samostatně import/export | PARTIAL | PARTIAL | A CAT | Ø |
| MA-04-0043 | 663 | Calendar Package samostatně import/export | PARTIAL | PARTIAL | A CAT | Ø |
| MA-04-0044 | 663 | Setup Package samostatně import/export | PARTIAL | PARTIAL | A CAT | Ø |
| MA-04-0045 | 663 | Player Package samostatně import/export | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT R4P | Ø |
| MA-04-0046 | 663 | Přesný souborový formát neuzavřen | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0047 | 665 | Globální správa Packages mimo Run | PARTIAL | PARTIAL | CAT W | Ø |
| MA-04-0048 | 665 | Editor rozliší zdroj a Run kopii | PARTIAL | PARTIAL | CAT V1 | Ø |
| MA-04-0049 | 667 | Player Package nesmí importovat falešnou kariéru | PARTIAL | PARTIAL | Ø R4P | Ø |
| MA-04-0050 | 667 | Player Package zachová kopii, preview, provenance | NOT IMPLEMENTED | NOT IMPLEMENTED | Ø R4P | Ø |
| MA-04-0051 | 667 | Player Package validace a read-only vestavěné zdroje | NOT IMPLEMENTED | NOT IMPLEMENTED | Ø R4P | Ø |
| MA-04-0052 | 667 | Player identita/závislosti/Setup otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0053 | 667 | Katalog dalších budoucích typů otevřen | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0054 | 669 | Přenos vybraných zemí do Runové kopie | IMPLEMENTED | IMPLEMENTED | V1 W | Ø |
| MA-04-0055 | 669 | Země v kopii lze měnit i přidávat | PARTIAL | PARTIAL | V1 W N1 | Ø |
| MA-04-0056 | 669 | Samostatné schéma Countries neuzavřeno | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0057 | 669 | Woorld FAX přímé spojení není požadováno | UNDECIDED | UNDECIDED | M mimo rozsah | Ø |
| MA-04-0058 | 669 | Název země nedokazuje identitu | IMPLEMENTED | IMPLEMENTED | A | Ø |
| MA-04-0059 | 669 | Tlačítka kolizí neodsouhlasená | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0060 | 772 | Import Series/Calendar bez chybějícího cíle | PARTIAL | PARTIAL | A V3 N1 | Ø |
| MA-04-0061 | 776–779 | Series nese dlouhodobou identitu/defaulty, ne week | PARTIAL | PARTIAL | Ø R4H | Ø |
| MA-04-0062 | 777–779 | Calendar nese sezonní plány a overrides | PARTIAL | PARTIAL | A V2 R | Ø |
| MA-04-0063 | 779 | Jemné pole a souborové schéma otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0064 | 781 | Pět typů podporuje výslovný dílčí scope | PARTIAL | PARTIAL | A V1 N1 | Ø |
| MA-04-0065 | 781 | Partial import mění jen vybrané entity | IMPLEMENTED | IMPLEMENTED | A T04-1 | Ø |
| MA-04-0066 | 781 | Neuvedená entita se nemaže | IMPLEMENTED | IMPLEMENTED | A | Ø |
| MA-04-0067 | 781 | Nahrazení/smazání jen samostatně s vymezeným scope | PARTIAL | PARTIAL | Ø R4S | Ø |
| MA-04-0068 | 781 | Nahrazení/smazání má preview a potvrzení | PARTIAL | PARTIAL | Ø R4S | Ø |
| MA-04-0069 | 783 | Calendar může pokrýt jednu sezonu | PARTIAL | PARTIAL | V2 R | Ø |
| MA-04-0070 | 783 | Calendar může pokrýt více vybraných sezon | PARTIAL | PARTIAL | V2 R | Ø |
| MA-04-0071 | 783 | Calendar může pokrýt celý horizont Runu | PARTIAL | PARTIAL | Ø R4S | Ø |
| MA-04-0072 | 783 | Calendar může pokrýt část sezony nebo Series/Tour | PARTIAL | PARTIAL | A R | Ø |
| MA-04-0073 | 785 | Neuvedená sezona mimo scope, ne prázdný kalendář | PARTIAL | PARTIAL | A R | Ø |
| MA-04-0074 | 785 | Neuvedený věcný scope není příkaz ke smazání | IMPLEMENTED | IMPLEMENTED | A | Ø |
| MA-04-0075 | 787 | Výchozí Calendar import slučuje přes preview | IMPLEMENTED | IMPLEMENTED | A V2 | Ø |
| MA-04-0076 | 787 | Úplná náhrada jen explicitně a bez smazání mimo scope | PARTIAL | PARTIAL | Ø R4S | Ø |
| MA-04-0077 | 791 | Reference nebrání bezpečnému importu | PARTIAL | PARTIAL | A V3 N1 | Ø |
| MA-04-0078 | 793 | Původní zdrojová dvojice při chybějícím cíli přetrvá | IMPLEMENTED | IMPLEMENTED | D T04-1 | Ø |
| MA-04-0079 | 793 | Chybějící cíl neproměnit v null | IMPLEMENTED | IMPLEMENTED | D T04-1 | Ø |
| MA-04-0080 | 793 | Vazbu oznámit jako Unresolved | PARTIAL | PARTIAL | A F1 | Ø |
| MA-04-0081 | 797 | Not included odlišit od Unresolved | PARTIAL | PARTIAL | A F1 | Ø |
| MA-04-0082 | 798 | Unresolved odlišit od Invalid | PARTIAL | PARTIAL | A F1 | Ø |
| MA-04-0083 | 799 | Invalid identifikuje pravidlo/schéma | PARTIAL | PARTIAL | A R | Ø |
| MA-04-0084 | 801 | Neúplnost vyvolá info nebo oranžové upozornění | PARTIAL | PARTIAL | Ø R4S | Ø |
| MA-04-0085 | 801 | Červená chyba pouze na potřebné operaci | PARTIAL | PARTIAL | §3/MA-03-0163 N1 | Ø |
| MA-04-0086 | 803 | Pozdější import správného zdroje vyřeší vazbu | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0087 | 803 | Ruční pozdější mapping zachová provenance | NOT IMPLEMENTED | NOT IMPLEMENTED | Ø R4S | Ø |
| MA-04-0088 | 805 | Náhled oznámí přesnou dostupnou source dvojici před confirm | PARTIAL | PARTIAL | A F1 | Ø |
| MA-04-0089 | 805 | Po potvrzení dvojice dojde k rozpoznání cíle | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0090 | 805 | Žádné automatické propojení pouze podle jména | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0091 | 805 | Heuristický matching, priority, ruční UI otevřeny | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0092 | 809 | Ověřit typovou kompatibilitu | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0093 | 809 | Ověřit schématickou kompatibilitu | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0094 | 810 | Bezpečný unresolved uložit se zachováním reference | IMPLEMENTED | IMPLEMENTED | A D T04-1 | Ø |
| MA-04-0095 | 810 | Oranžové upozornění na konkrétním objektu | PARTIAL | PARTIAL | Ø R4S | Ø |
| MA-04-0096 | 810 | Nesouvisející operace smí pokračovat | PARTIAL | PARTIAL | §3/MA-03-0163 N1 | Ø |
| MA-04-0097 | 811 | Nekompatibilní vybraná logická jednotka odmítnuta | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0098 | 811 | Nevalidní vybraná logická jednotka odmítnuta | IMPLEMENTED | IMPLEMENTED | A R | Ø |
| MA-04-0099 | 811 | Nezávislé validní jednotky mohou pokračovat | PARTIAL | PARTIAL | A F1 | Ø |
| MA-04-0100 | 812 | Blokace obsahuje konkrétní příčinu | PARTIAL | PARTIAL | A R | Ø |
| MA-04-0101 | 812 | Blokace obsahuje dopad a přímou cestu k nápravě | PARTIAL | PARTIAL | Ø R4S | Ø |
| MA-04-0102 | 814 | Neomezený ruční mapping není PA preview | IMPLEMENTED | IMPLEMENTED | A | Ø |
| MA-04-0103 | 814 | Pozdější mapping nesmí obcházet kompatibilitu a provenance | PARTIAL | PARTIAL | Ø R4S | Ø |
| MA-04-0104 | 818 | Setup je volitelný kompoziční typ | IMPLEMENTED | IMPLEMENTED | A V2 | Ø |
| MA-04-0105 | 818 | Setup zahrnuje skutečné payloady World/Category/Series/Calendar | PARTIAL | PARTIAL | A V2 N1 | Ø |
| MA-04-0106 | 818 | Setup přenáší mapování, validaci a provenance | PARTIAL | PARTIAL | A D F1 | Ø |
| MA-04-0107 | 820 | Setup pouze skládá, nevytváří pravidla | IMPLEMENTED | IMPLEMENTED | A | Ø |
| MA-04-0108 | 822 | Setup může postrádat celé Packages | PARTIAL | PARTIAL | A N1 | Ø |
| MA-04-0109 | 822 | Setup může postrádat části Package | PARTIAL | PARTIAL | A N1 | Ø |
| MA-04-0110 | 822 | Setup může obsahovat unresolved | PARTIAL | PARTIAL | A N1 | Ø |
| MA-04-0111 | 824 | Export nese skutečné payloady, ne lokální odkazy | PARTIAL | PARTIAL | A export neověřen R4X | Ø |
| MA-04-0112 | 826 | Verze Setupu připíná konkrétní verze dětí | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0113 | 826 | Změna součásti sama nemění existující Setup | PARTIAL | PARTIAL | A D | Ø |
| MA-04-0114 | 826 | Změněná kompozice vytvoří novou verzi téhož Setupu | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT R4V | Ø |
| MA-04-0115 | 826 | Předchozí verze Setupu dostupná | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT R4V | Ø |
| MA-04-0116 | 828 | Novější dostupná verze je modré info | NOT IMPLEMENTED | NOT IMPLEMENTED | Ø R4V | Ø |
| MA-04-0117 | 828 | Oranžové varování při problému kompatibility/závislosti | PARTIAL | PARTIAL | Ø R4S | Ø |
| MA-04-0118 | 828 | Červená pouze při blokaci konkrétní operace | PARTIAL | PARTIAL | Ø R4S | Ø |
| MA-04-0119 | 830 | Run může vzniknout prázdný bez Setupu | IMPLEMENTED | IMPLEMENTED | §3/V09 | Ø |
| MA-04-0120 | 832 | Neúplný Setup v Runu použije výhradně nesený obsah | PARTIAL | PARTIAL | A V2 N1 | Ø |
| MA-04-0121 | 832 | Preview rozliší additions/updates | IMPLEMENTED | IMPLEMENTED | A V2 | Ø |
| MA-04-0122 | 832 | Preview rozliší zcela nezahrnuté části | PARTIAL | PARTIAL | A F1 | Ø |
| MA-04-0123 | 832 | Preview rozliší unresolved a invalid | PARTIAL | PARTIAL | A F1 | Ø |
| MA-04-0124 | 832 | Validní výběr nedestruktivně do Working Draftu | IMPLEMENTED | IMPLEMENTED | A T04-1 | Ø |
| MA-04-0125 | 832 | Nevytvářet chybějící Packages ani placeholdery | IMPLEMENTED | IMPLEMENTED | A | Ø |
| MA-04-0126 | 832 | Nic mimo scope se nemaže | IMPLEMENTED | IMPLEMENTED | A | Ø |
| MA-04-0127 | 832 | World+Category bez Series/Calendar použitelné mimo dotčené operace | PARTIAL | PARTIAL | A N1 | Ø |
| MA-04-0128 | 832 | Simulace turnaje blokována až do doplnění potřebných závislostí | PARTIAL | PARTIAL | Ø R4S | Ø |
| MA-04-0129 | 846 | Stable package_id | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0130 | 846 | Běžné uložení zdroje vytvoří novou verzi téhož ID | INCORRECT | INCORRECT | F3 | Ø |
| MA-04-0131 | 846 | Duplikace nové ID a vlastní verze 1 | PARTIAL | PARTIAL | W F3 | Ø |
| MA-04-0132 | 848 | Staré verze read-only k prohlížení/porovnání | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT R4V | Ø |
| MA-04-0133 | 848 | Staré verze dostupné k importu | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT R4V | Ø |
| MA-04-0134 | 848 | Nejnovější verze výchozím zdrojem | PARTIAL | PARTIAL | CAT R4V | Ø |
| MA-04-0135 | 848 | Obnovení minulé verze vytvoří novou bez ztráty historie | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT R4V | Ø |
| MA-04-0136 | 850 | Archivace před smazáním | NOT IMPLEMENTED | NOT IMPLEMENTED | W R4V | Ø |
| MA-04-0137 | 850 | Obnova z archivu | NOT IMPLEMENTED | NOT IMPLEMENTED | W R4V | Ø |
| MA-04-0138 | 850 | Smazání až z archivu s potvrzením | NOT IMPLEMENTED | NOT IMPLEMENTED | W R4V | Ø |
| MA-04-0139 | 850 | Smazání zdroje neovlivní existující Run snapshot | PARTIAL | PARTIAL | D N1 | Ø |
| MA-04-0140 | 852 | Přenos mezi PC zachová package_id i verzi | PARTIAL | PARTIAL | Ø R4X | Ø |
| MA-04-0141 | 852 | Přenos nevytváří novou identitu bez duplikace | PARTIAL | PARTIAL | Ø R4X | Ø |
| MA-04-0142 | 856 | Zdrojová dvojice zachovává identitu napříč verzemi | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0143 | 857 | Shodné source_entity_id různých Packages jsou různé entity | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0144 | 858 | Výslovné ruční mapování totožných entit | NOT IMPLEMENTED | NOT IMPLEMENTED | Ø R4S | Ø |
| MA-04-0145 | 858 | Stejný název sám nestačí | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0146 | 860 | Import přidělí stabilní číselné Run-local ID | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0147 | 860 | Zdrojová dvojice zůstane provenance | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0148 | 862 | Průběh ručního merge ID aliasů a referencí neuzavřený, odložený | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0149 | 864 | Stejné package_id odlišný otisk stejné verze = konflikt | IMPLEMENTED | IMPLEMENTED | A | Ø |
| MA-04-0150 | 864 | Divergentní novější ancestry = konflikt | IMPLEMENTED | IMPLEMENTED | A | Ø |
| MA-04-0151 | 864 | Divergentní aktualizace téhož Package odmítnuta | IMPLEMENTED | IMPLEMENTED | A | Ø |
| MA-04-0152 | 864 | Samostatná nová identita s názvem/provenance/bodem divergence | PARTIAL | PARTIAL | CAT R4V | Ø |
| MA-04-0153 | 864 | Při odmítnutí stávající zdroj a Run kopie beze změny | PARTIAL | PARTIAL | A D | Ø |
| MA-04-0154 | 866 | Pokročilé slučování divergentních historií odloženo, kontrakt otevřen | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0155 | 868 | Žádná kolize skrytým přepisem | PARTIAL | PARTIAL | A F1 | Ø |
| MA-04-0156 | 868 | Náhled ukáže všechny bezpečné volby | PARTIAL | PARTIAL | A F1 | Ø |
| MA-04-0157 | 868 | Názvy akcí a field-level workflow otevřeny | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0158 | 870–872 | Opakovaný totožný import bez duplicit | IMPLEMENTED | IMPLEMENTED | A D V2 | Ø |
| MA-04-0159 | 872 | Nezměněná aplikace = no-op pro Draft | IMPLEMENTED | IMPLEMENTED | A V2 | Ø |
| MA-04-0160 | 873 | Lokálně změněný obsah v diffu | IMPLEMENTED | IMPLEMENTED | A V1 | Ø |
| MA-04-0161 | 873 | Admin výslovně volí ponechat či obnovit hodnotu | IMPLEMENTED | IMPLEMENTED | A V1 | Ø |
| MA-04-0162 | 875 | Novější verze dovolí část změn | IMPLEMENTED | IMPLEMENTED | A | Ø |
| MA-04-0163 | 875 | Validace přepočte závislosti skutečně zvolených změn | PARTIAL | PARTIAL | A F1 | Ø |
| MA-04-0164 | 875 | Preview ukáže vazbu na nevybraný potřebný cíl a varianty | INCORRECT | INCORRECT | F1 T04-1 | Ø |
| MA-04-0165 | 875 | Nevybrané závislosti se nepřidají potichu | IMPLEMENTED | IMPLEMENTED | A | Ø |

Dílčí vzorek: 165 ID, 151 účinných; audit B 117, C 117. Žádné procento celé kapitoly. Další volné ID MA-04-0166.

## Druhá dávka · §4.3–6, §4.10, §4.12

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-04-0166 | 675 | World zdroj nese země | IMPLEMENTED | IMPLEMENTED | W2 | Ø |
| MA-04-0167 | 675 | World zdroj nese území | IMPLEMENTED | IMPLEMENTED | W2 | Ø |
| MA-04-0168 | 676 | Vnitřní geografické oblasti podporovaného modelu | IMPLEMENTED | IMPLEMENTED | W2 | Ø |
| MA-04-0169 | 677 | Travel Regions jako samostatná vrstva | IMPLEMENTED | IMPLEMENTED | W2 | Ø |
| MA-04-0170 | 677 | Timezone Areas jako samostatná vrstva | PARTIAL | PARTIAL | W2 | Ø |
| MA-04-0171 | 677 | Přiřazení zemí k Travel Regions | IMPLEMENTED | IMPLEMENTED | W2 | Ø |
| MA-04-0172 | 677 | Přiřazení zemí k Timezone Areas | PARTIAL | PARTIAL | W2 | Ø |
| MA-04-0173 | 678 | Kódy oblasti a země | IMPLEMENTED | IMPLEMENTED | W2 | Ø |
| MA-04-0174 | 678 | Názvy oblasti a země | IMPLEMENTED | IMPLEMENTED | W2 | Ø |
| MA-04-0175 | 679 | Populační historie | IMPLEMENTED | IMPLEMENTED | W2 | Ø |
| MA-04-0176 | 680 | Rozloha jako faktický údaj | IMPLEMENTED | IMPLEMENTED | W2 | Ø |
| MA-04-0177 | 680 | Region jako faktický údaj | IMPLEMENTED | IMPLEMENTED | W2 | Ø |
| MA-04-0178 | 680 | Court count mimo první PA | PARTIAL | PARTIAL | W2 | Ø |
| MA-04-0179 | 681 | Šest authorovaných squashových ratingů V1 | IMPLEMENTED | IMPLEMENTED | W2 | Ø |
| MA-04-0180 | 682 | Parametry produkční pipeline hráčů | PARTIAL | PARTIAL | W2 N1 | Ø |
| MA-04-0181 | 682 | Verzovaná logika produkční pipeline hráčů | PARTIAL | PARTIAL | W2 §9 | Ø |
| MA-04-0182 | 683 | World-specific pravidla | PARTIAL | PARTIAL | Ø R4S | Ø |
| MA-04-0183 | 684 | Stabilní zdrojová identita | IMPLEMENTED | IMPLEMENTED | W2 D | Ø |
| MA-04-0184 | 688 | Official FAX World nabízený default | PARTIAL | PARTIAL | W2 N1 | Ø |
| MA-04-0185 | 688 | Official FAX World vestavěný read-only zdroj | IMPLEMENTED | IMPLEMENTED | W W2 | Ø |
| MA-04-0186 | 688 | Run nemusí Official FAX World použít | IMPLEMENTED | PARTIAL | §3/V09 N1 | Ø |
| MA-04-0187 | 690 | Postupně pokrýt celý fiktivní svět FAX | PARTIAL | PARTIAL | F5 | Ø |
| MA-04-0188 | 696–699 | Historické populační návrhy 2020 před canonizací ověřit | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0189 | 703 | Real World vestavěný read-only balíček | IMPLEMENTED | IMPLEMENTED | W2 | Ø |
| MA-04-0190 | 703 | Real World se všemi současnými zeměmi a územími (starší směr) | PARTIAL | PARTIAL | W2 | Ø |
| MA-04-0191 | 703 | ISO-3 kódy (starší směr) | PARTIAL | PARTIAL | W2 | Ø |
| MA-04-0192 | 703 | Populace 1955–2050 (starší směr) | PARTIAL | PARTIAL | W2 | Ø |
| MA-04-0193 | 705 | Přesný rozsah Real World není nově potvrzen | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0194 | 709 | Samostatný Category Package jako zdroj | PARTIAL | PARTIAL | A CAT C2 | Ø |
| MA-04-0195 | 711 | Lokální zdrojový Category Package editovatelný | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT R4H | Ø |
| MA-04-0196 | 711 | Vestavěný Category Package zdroj read-only | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0197 | 711 | Run snapshot Category editovatelný jen pro daný Run | PARTIAL | PARTIAL | A N1 | Ø |
| MA-04-0198 | 713 | Official FAX Category Package nabízený default | PARTIAL | PARTIAL | C2 R4H | Ø |
| MA-04-0199 | 713 | Run nemusí Official Category použít | PARTIAL | PARTIAL | §3/V09 N1 | Ø |
| MA-04-0200 | 715 | Duplikovat vestavěný Category do nezávislé editovatelné kopie | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT R4H | Ø |
| MA-04-0201 | 717 | Category Package samostatně importovat | PARTIAL | PARTIAL | A V2 | Ø |
| MA-04-0202 | 717 | Category Package samostatně exportovat | PARTIAL | PARTIAL | EX R4X | Ø |
| MA-04-0203 | 719 | Kategorie nezávislé na World Package | PARTIAL | PARTIAL | A C2 | Ø |
| MA-04-0204 | 719 | Kategorie nevyžadují konkrétní zemi | PARTIAL | PARTIAL | A C2 | Ø |
| MA-04-0205 | 719 | Kategorie nevyžadují konkrétní region | PARTIAL | PARTIAL | A C2 | Ø |
| MA-04-0206 | 719 | Series/Calendar reference na World řešit jako měkké závislosti | PARTIAL | PARTIAL | A F1 N1 | Ø |
| MA-04-0207 | 723 | Hierarchie Category Package → Competition System | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0208 | 723 | Competition System → volitelný Tour | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0209 | 725 | Category přímo v Competition Systemu bez Tour | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0210 | 727 | Každá Category v sezoně má právě jeden Competition System | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0211 | 727 | Každá Category v sezoně má nejvýše jednu Tour | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0212 | 727 | Přesun Category mezi Tour při zachování ID | NOT IMPLEMENTED | NOT IMPLEMENTED | F6 R4H | Ø |
| MA-04-0213 | 727 | Přesun Category mezi soutěžními systémy při zachování ID | NOT IMPLEMENTED | NOT IMPLEMENTED | F6 R4H | Ø |
| MA-04-0214 | 727 | Zachovat předchozí historii Category při reorganizaci | PARTIAL | PARTIAL | F6 R4H | Ø |
| MA-04-0215 | 729 | Competition System stabilní číselné Package ID | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0216 | 729 | Tour stabilní číselné Package ID | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0217 | 729 | Category stabilní číselné Package ID | PARTIAL | PARTIAL | D F6 | Ø |
| MA-04-0218 | 729 | ID se nikdy znovu nepoužijí | PARTIAL | PARTIAL | D F6 | Ø |
| MA-04-0219 | 729 | ID se neodvozují od sportovní pozice/UI | PARTIAL | PARTIAL | D F6 | Ø |
| MA-04-0220 | 731 | Všechny uložené entity mají stabilní číselné Run-local ID | PARTIAL | PARTIAL | A D C2 | Ø |
| MA-04-0221 | 731 | Run-local ID se nikdy znovu nepoužije | PARTIAL | PARTIAL | A D C2 | Ø |
| MA-04-0222 | 731 | Společný schema envelope | PARTIAL | PARTIAL | D C2 | Ø |
| MA-04-0223 | 731 | Společná provenance envelope | PARTIAL | PARTIAL | D C2 | Ø |
| MA-04-0224 | 735 | Competition System má ID | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0225 | 735 | Competition System má časově platný název | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0226 | 735 | Competition System má období platnosti/aktivitu | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0227 | 735 | Competition System má display_order | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0228 | 736 | Tour má ID | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0229 | 736 | Tour má rodičovský Competition System | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0230 | 736 | Tour má časově platný název | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0231 | 736 | Tour má období platnosti/aktivitu | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0232 | 736 | Tour má display_order | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0233 | 737 | Category má ID | PARTIAL | PARTIAL | C2 F6 | Ø |
| MA-04-0234 | 737 | Category má Competition System | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0235 | 737 | Category má skutečně volitelné tour_id | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0236 | 737 | Category má časově platný název | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0237 | 737 | Category má sezonní platnost | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0238 | 737 | Category má display_order | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0239 | 737 | Category má volitelné tier_rank | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0240 | 738 | Series má stabilní series_id | PARTIAL | PARTIAL | C2 F6 | Ø |
| MA-04-0241 | 738 | Series má současný název | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0242 | 738 | Series má historické názvy | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0243 | 738 | Series má dlouhodobé defaulty | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0244 | 738 | Series má aktivitu | PARTIAL | PARTIAL | C2 R4H | Ø |
| MA-04-0245 | 738 | Series neobsahuje konkrétní sezonu | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0246 | 738 | Series neobsahuje konkrétní week | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0247 | 738 | Series neobsahuje výsledek | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0248 | 739 | Edition Plan vazba na Series | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0249 | 739 | Edition Plan nese cílovou sezonu | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0250 | 739 | Edition Plan nese occurrence/order key | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0251 | 739 | Edition Plan nese plánovaný week či rozsah | PARTIAL | PARTIAL | R C2 | Ø |
| MA-04-0252 | 739 | Edition Plan nese explicitní overrides | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0253 | 739 | Virtuální Plan má deterministický složený klíč Series+season+occurrence | PARTIAL | PARTIAL | Ø R4S | Ø |
| MA-04-0254 | 739 | Virtuální Plan ještě nemá vlastní uložené ID | PARTIAL | PARTIAL | Ø R4S | Ø |
| MA-04-0255 | 740 | Edition má stabilní edition_id | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0256 | 740 | Edition má series_id | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0257 | 740 | Edition má plan provenance | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0258 | 740 | Edition má sezonu | IMPLEMENTED | IMPLEMENTED | C2 | Ø |
| MA-04-0259 | 740 | Edition má skutečné weeky | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0260 | 740 | Edition má efektivní Category | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0261 | 740 | Edition má efektivní místo | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0262 | 740 | Edition má lifecycle/public state | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0263 | 740 | Edition má efektivní sportovní konfiguraci | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0264 | 740 | Entries povinné až od potřebné fáze | PARTIAL | PARTIAL | Ø R4S | Ø |
| MA-04-0265 | 740 | Draw povinný až od potřebné fáze | PARTIAL | PARTIAL | Ø R4S | Ø |
| MA-04-0266 | 740 | Výsledky povinné až od potřebné fáze | PARTIAL | PARTIAL | Ø R4S | Ø |
| MA-04-0267 | 742 | Povinná reference může být platná či Unresolved | PARTIAL | PARTIAL | A F1 | Ø |
| MA-04-0268 | 742 | Povinná reference nejednoznačně nezmizí do null | PARTIAL | PARTIAL | A F1 | Ø |
| MA-04-0269 | 742 | Skutečně volitelná reference smí být null | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0270 | 742 | Neúplný Draft lze uložit | PARTIAL | PARTIAL | A N1 | Ø |
| MA-04-0271 | 742 | Field required až dle operation-scoped prerequisite | PARTIAL | PARTIAL | A N1 | Ø |
| MA-04-0272 | 742 | Finance/marketing/budovy/kurty/detail venue mimo minimální kontrakt | UNDECIDED | UNDECIDED | M mimo požadované minimum | Ø |
| MA-04-0273 | 742 | Volitelná prize-money konfigurace zachována | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0274 | 744 | Oddělit display_order a tier_rank | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0275 | 744 | display_order sezonní platnost | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0276 | 744 | tier_rank sezonní platnost | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0277 | 744 | Obě hodnoty dědit do další sezony | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0278 | 744 | Změnit hodnoty bez přepisu starší historie | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0279 | 748 | Srovnatelná Tour/Category může mít tier_rank | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0280 | 749 | Speciální struktura může mít tier_rank null | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0281 | 750 | Význam speciální soutěže oddělen bodováním/prestiží | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0282 | 750 | Typ titulu, periodicita a kvalifikační pravidla oddělené od tier | PARTIAL | PARTIAL | C2 R4H | Ø |
| MA-04-0283 | 752 | Zařazení soutěží je obsah Runu | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0284 | 752 | tier_rank porovnat jen mezi sourozenci | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0285 | 754 | Název unikátní jen mezi sourozenci v jedné sezoně | NOT IMPLEMENTED | NOT IMPLEMENTED | F6 R4H | Ø |
| MA-04-0286 | 754 | Stejný název pod jiným rodičem povolený | NOT IMPLEMENTED | NOT IMPLEMENTED | F6 R4H | Ø |
| MA-04-0287 | 754 | Přejmenování zachová ID i historii | PARTIAL | PARTIAL | F6 T04-2 (odvozený pohled v rozporu) | Ø |
| MA-04-0288 | 756 | Tour může měnit název pod týmž ID | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0289 | 756 | Tour může měnit další časově platné údaje pod stejným ID | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0290 | 756 | Tour může být deaktivována | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0291 | 756 | Tour může být reaktivována | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0292 | 756 | Skutečně nová Tour dostane nové ID | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0293 | 756 | Hráč se k Tour nepřiřazuje jako člen | PARTIAL | PARTIAL | Ø R4H | Ø |
| MA-04-0294 | 756 | Tour organizuje soutěže a kategorie | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0295 | 758 | Category snapshot podporuje sezonní bodové tabulky | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0296 | 758 | Category snapshot podporuje další časově platné parametry | PARTIAL | PARTIAL | C2 | Ø |
| MA-04-0297 | 758 | Ranked Edition používá kategorii a sezonu odbavení bodů | PARTIAL | PARTIAL | C2 §14 budoucí | Ø |
| MA-04-0298 | 760 | Přesná hierarchie authoringu bodových tabulek prozatímní | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0299 | 762 | Category Package historicky popíše vznik | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0300 | 762 | Category Package historicky popíše změnu | PARTIAL | PARTIAL | C2 R4H | Ø |
| MA-04-0301 | 762 | Category Package historicky popíše deaktivaci | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0302 | 762 | Category Package historicky popíše nahrazení | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0303 | 762 | Celý kategoriální systém má historické změny | NOT IMPLEMENTED | NOT IMPLEMENTED | C2 R4H | Ø |
| MA-04-0304 | 762 | Běžné změny platí od začátku nové sezony | PARTIAL | PARTIAL | C2 R4H | Ø |
| MA-04-0305 | 764 | Přesný datový formát sezonních pravidel otevřený | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0306 | 764 | Merge novějšího zdroje, úplné UX overrides otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0307 | 766 | Přesné UX kompatibility a migrace schématu odloženo, neurčeno | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0308 | 768 | Sdílený tier_rank sourozenců odložený a neuzavřený | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0309 | 836 | Ručně vytvořený World z Runu exportovat jako nový Package | NOT IMPLEMENTED | NOT IMPLEMENTED | EX R4X | Ø |
| MA-04-0310 | 836 | Ručně vytvořený Category systém z Runu exportovat jako nový Package | NOT IMPLEMENTED | NOT IMPLEMENTED | EX R4X | Ø |
| MA-04-0311 | 836 | Ručně vytvořené Series z Runu exportovat jako nový Package | NOT IMPLEMENTED | NOT IMPLEMENTED | EX R4X | Ø |
| MA-04-0312 | 836 | Ručně vytvořený Calendar z Runu exportovat jako nový Package | NOT IMPLEMENTED | NOT IMPLEMENTED | EX R4X | Ø |
| MA-04-0313 | 838 | Nový Package uchová provenance vzniku | NOT IMPLEMENTED | NOT IMPLEMENTED | EX R4X | Ø |
| MA-04-0314 | 838 | Po exportu nový Package není živě propojen s Runem | NOT IMPLEMENTED | NOT IMPLEMENTED | EX R4X | Ø |
| MA-04-0315 | 838 | Změna nového Package nemění zdrojový Run | NOT IMPLEMENTED | NOT IMPLEMENTED | EX R4X | Ø |
| MA-04-0316 | 838 | Změna zdrojového Runu nemění Package | NOT IMPLEMENTED | NOT IMPLEMENTED | EX R4X | Ø |
| MA-04-0317 | 840 | Exportovaná entita má nové vlastní stabilní Package ID | NOT IMPLEMENTED | NOT IMPLEMENTED | EX R4X | Ø |
| MA-04-0318 | 840 | Původní Run ID jen v provenance | NOT IMPLEMENTED | NOT IMPLEMENTED | EX R4X | Ø |
| MA-04-0319 | 842 | Export obsahuje jen explicitně vybraný scope | NOT IMPLEMENTED | NOT IMPLEMENTED | EX R4X | Ø |
| MA-04-0320 | 842 | Export preview označí vynechanou závislost | NOT IMPLEMENTED | NOT IMPLEMENTED | EX R4X | Ø |
| MA-04-0321 | 842 | Export zachová externí či unresolved reference | NOT IMPLEMENTED | NOT IMPLEMENTED | EX R4X | Ø |
| MA-04-0322 | 842 | Další objekt či payload se nepřidá potichu | NOT IMPLEMENTED | NOT IMPLEMENTED | EX R4X | Ø |
| MA-04-0323 | 881 D01 | ATP Tour mužská dvouhra v PA 2000–2026 | PARTIAL | PARTIAL | ATP | Ø |
| MA-04-0324 | 881 D01 | Australian Open v PA 2000–2026 | NOT IMPLEMENTED | NOT IMPLEMENTED | ATP F7 R4A N1 | Ø |
| MA-04-0325 | 881 D01 | Roland Garros v PA 2000–2026 | NOT IMPLEMENTED | NOT IMPLEMENTED | ATP F7 R4A N1 | Ø |
| MA-04-0326 | 881 D01 | Wimbledon v PA 2000–2026 | NOT IMPLEMENTED | NOT IMPLEMENTED | ATP F7 R4A N1 | Ø |
| MA-04-0327 | 881 D01 | US Open v PA 2000–2026 | NOT IMPLEMENTED | NOT IMPLEMENTED | ATP F7 R4A N1 | Ø |
| MA-04-0328 | 881 | 1990–99 GS dlouhodobý rozsah (mimo PA, stále cíl) | NOT IMPLEMENTED | NOT IMPLEMENTED | ATP F7 R4A N1 | Ø |
| MA-04-0329 | 881 | Zrušený ročník evidován jako nekonaný | PARTIAL | PARTIAL | ATP | Ø |
| MA-04-0330 | 881 | Neúplný ročník označen podle zdrojů | PARTIAL | PARTIAL | ATP | Ø |
| MA-04-0331 | 881 | Budoucí ročník označen podle zdrojů | PARTIAL | PARTIAL | ATP | Ø |
| MA-04-0332 | 881 | Challenger/ITF/olympiády/tým/čtyřhra/Grand Slam Cup mimo aktuální skladbu | UNDECIDED | UNDECIDED | M mimo rozsah | Ø |
| MA-04-0333 | 883 | Oddělený verzovaný Grand Slam zdroj a společné schéma je technický návrh | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0334 | 883 | Plný ATP Earth preset zahrnuje Tour a Slams v založení Runu | NOT IMPLEMENTED | NOT IMPLEMENTED | N1 ATP R4A N1 | Ø |
| MA-04-0335 | 883 | Složený Setup připíná listové dokumenty obou zdrojů | PARTIAL | PARTIAL | ATP R4A N1 | Ø |
| MA-04-0336 | 883 | Nový GS zdroj nemění uložené kopie ATP | PARTIAL | PARTIAL | ATP R4S | Ø |
| MA-04-0337 | 885 | Podklady každé edice zachovávají původní termíny kvalifikace | PARTIAL | PARTIAL | ATP | Ø |
| MA-04-0338 | 885 | Podklady každé edice zachovávají původní termíny MD | PARTIAL | PARTIAL | ATP | Ø |
| MA-04-0339 | 885 | Podklady zachovávají průběh kvalifikace | PARTIAL | PARTIAL | ATP R4A N1 | Ø |
| MA-04-0340 | 885 | Podklady zachovávají průběh MD | PARTIAL | PARTIAL | ATP R4A N1 | Ø |
| MA-04-0341 | 885 | Podklady zachovávají dobový formát | PARTIAL | PARTIAL | ATP | Ø |
| MA-04-0342 | 885 | Podklady zachovávají velikost losů | PARTIAL | PARTIAL | ATP | Ø |
| MA-04-0343 | 885 | Podklady zachovávají nasazení | PARTIAL | PARTIAL | ATP | Ø |
| MA-04-0344 | 885 | Podklady zachovávají bodování | PARTIAL | PARTIAL | ATP | Ø |
| MA-04-0345 | 885 | Podklady zachovávají doložené změny pravidel | PARTIAL | PARTIAL | ATP | Ø |
| MA-04-0346 | 885 | Původní ročník uložen vedle W52 projekce | PARTIAL | PARTIAL | ATP R | Ø |
| MA-04-0347 | 885 | Původní fáze uložena vedle W52 projekce | PARTIAL | PARTIAL | ATP R | Ø |
| MA-04-0348 | 885 | Původní termín uložen vedle W52 projekce | PARTIAL | PARTIAL | ATP R | Ø |
| MA-04-0349 | 885 | Skutečný Run offset respektován | PARTIAL | PARTIAL | ATP R | Ø |
| MA-04-0350 | 885 | Překryv zobrazen a výslovně řešen či blokován | PARTIAL | PARTIAL | R R4S | Ø |
| MA-04-0351 | 885 | Posun zobrazen a výslovně řešen či blokován | PARTIAL | PARTIAL | R | Ø |
| MA-04-0352 | 885 | Hranice sezony výslovně vidět v náhledu | PARTIAL | PARTIAL | R | Ø |
| MA-04-0353 | 885 | Nekompatibilní formát výslovně vidět a vyžaduje adaptaci | PARTIAL | PARTIAL | ATP R | Ø |
| MA-04-0354 | 887 | Grand Slamy používají společné squash přihlášky | PARTIAL | PARTIAL | F7 R4A N1 | Ø |
| MA-04-0355 | 887 | Grand Slamy používají společný squash los | PARTIAL | PARTIAL | F7 R4A N1 | Ø |
| MA-04-0356 | 887 | Grand Slamy používají společný Match Engine | PARTIAL | PARTIAL | F7 R4A N1 | Ø |
| MA-04-0357 | 887 | Grand Slamy používají společné Simulation Slots | PARTIAL | PARTIAL | F7 R4A N1 | Ø |
| MA-04-0358 | 887 | Grand Slamy používají společný Official Ranking | PARTIAL | PARTIAL | F7 R4A N1 | Ø |
| MA-04-0359 | 887 | Grand Slamy používají společnou historii a Save | PARTIAL | PARTIAL | F7 R4A N1 | Ø |
| MA-04-0360 | 887 | Hráče vytváří engine | PARTIAL | PARTIAL | F7 R4A N1 | Ø |
| MA-04-0361 | 887 | Výsledky vytváří engine | PARTIAL | PARTIAL | F7 R4A N1 | Ø |
| MA-04-0362 | 887 | Kariéry vytváří engine | PARTIAL | PARTIAL | F7 R4A N1 | Ø |
| MA-04-0363 | 887 | Dobová pravidla tenisu se vedou se zdrojem | PARTIAL | PARTIAL | ATP | Ø |
| MA-04-0364 | 887 D02 | Nepodporované sportovní pravidlo vyžaduje doloženou odsouhlasenou adaptaci | PARTIAL | PARTIAL | ATP | Ø |
| MA-04-0365 | D02 | Schválení přesné verze šablony s výslovným seznamem edic | PARTIAL | PARTIAL | ATP R4A/D02 | Ø |
| MA-04-0366 | D02 | Každá nová výjimka či změna obsahu/rozsahu vyžaduje nové schválení | PARTIAL | PARTIAL | ATP R4A/D02 | Ø |
| MA-04-0367 | D02 | ATP seed kvalifikace je řízen verzí šablony | PARTIAL | PARTIAL | ATP | Ø |
| MA-04-0368 | D03 | Nejasný systematický sběr pozastaven; omezený interní scope | NOT YET AUDITED | NOT YET AUDITED | ATP | Ø |

### Evidence druhé dávky

- W2 · [B World adapter](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/world_package_run_adapter.py#L120-L226) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/world_package_run_adapter.py#L120-L226), [Country model B/C](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/countries/models.py#L45-L125). Country payloady, geography registry, populace a šest ratingů mají typed model; World adapter kopíruje konfiguraci a identity do Runu. Timezone soubor může chybět, source version se odvozuje z world metadata. Novější 1–10 scale vylučuje court_count, legacy kompatibilita přetrvává. Repo config FAX [country index](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/config/world_packages/official_fax_world/countries/index.json), Real [index](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/config/world_packages/real_world/countries/index.json); config/world_packages shodné B/C. Real index 250 kódů, metadata deklarují 1955–2050; úplnost a validitu všech ročních údajů jsme znovu netestovali.
- C2 · [CategoryService B/C](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/category_service.py) a [TournamentMasterService B/C](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/tournament_master_service.py) jsou read-only odvozené pohledy z templates, nikoli kanonické spravované historické entity. [SeasonCategoryPointsService B/C](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/season_category_points_service.py) má sezonní registry, neprokazuje plnou Run-local autoritu. [CalendarEvent B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/models.py#L190-L247) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/models.py#L190-L247) nese string event_id, template_id a category, termín, sportovní parametry, případné snapshot/fingerprint a ranking konfiguraci. Nezaměnit se Series+Edition Plan+materializovanou Edition. Obecný Package má číselné Run-local ID, ale libovolný string source_entity_id; existence feature sama nedokládá celý minimální věcný kontrakt. U znamená cílenou stopu v §13/14/18, nikoli definitivní absenci.
- EX · [B/C legacy WorldPackageService](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/world_package_service.py#L54-L72) a [B/C router](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/world_package.py) exportují globální countries_dataset a manual_player_overrides_dataset, nikoli vybraný Run-owned Package s novou identitou a provenance. Existuje celý Run export, ale není důkaz nového samostatného Package dle M836–842. Vyhledání package export/import routy našlo tuto starší cestu; alternativy ještě prověřit v §24. Záměrně U, nikoli automatická absence.
- ATP · [B/C Category/Series adapter](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/atp_reference_package_adapter.py), [B/C historical calendar](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/atp_historical_calendar_source.py), [B/C sporting profile adapter](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/atp_sporting_package_adapter.py) a [reference category scope](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/config/reference_packages/atp_tour_1990_2026/category.json#L1-L18). Category/Series adapter výslovně nehraje sport; kalendář vyžaduje doložené datum a varuje před W52 projekcí. Sportovní profily jsou oddělené, verzované s odkazy k occurrence; to není schválený úplný seznam všech edic. D01–D03 v registru zdrojů platí před staršími variantami Masteru. [K 11+11 syntetických KO případů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51190930757/job/158109481804) není native play-through ani plošný souhlas. Žádné nové získávání historických dat.

### FIND-04-005 · P2 · Official FAX World je obsahově zatím čtyřzemní

Repo index v obou pinech obsahuje BOG, GER, HUN, POL. World kód sice obecně podporuje další země, ale výčet M690 říká postupně celý svět, nikoli dnešní povinnou kompletní množinu. Real World má 250 codes a metadata 1955–2050. Tento obsahový rozdíl neznamená nehratelnost FAX; před kalibrací ověřit, zda zamýšlený oficiální referenční Run používá právě tyto testovací země nebo jiný schválený world scope. Nezaměnit 4 země s počtem hráčů ani starými neověřenými populačními návrhy.

### FIND-04-006 · P1 · Category a Tournament Masters read-only projekce mají ID od názvu

T04-2 · Nová cílená sonda na obou pinech, Python 3.12.16, Linux, dočasný isolated JSON s jedinou existující šablonou wt_platinum_32 z config/tournament_templates/mvp_templates.json. Před: CategoryService.list_categories → platinum; TournamentMasterService.list_tournaments → world-tour-platinum; zdrojová šablona wt_platinum_32. Po změně pouze názvů category a event_name (stejný template_id a sportovní payload): audit-renamed-category a audit-renamed-tournament, zdroj nezměněn. Oba piny totéž. Reproduktor: vytvořit dočasný soubor templates s prvním záznamem, použít TournamentTemplatesConfigService(config_path=p, calendar_dir=tmp), zavolat obě list služby; uložit změněný záznam a zavolat znovu. Bez mutace skutečných configů. Výsledek dokládá nestabilní odvozené ID v dané existující produktové cestě. **Není** důkaz, že odlišná generická Package identita nebo Saved sportovní historická autorita mění ID. Návrh: read-only projekci nepoužívat jako kanonický identity provider; přejít na stabilní ID+historické jméno (a mapování původních zdrojů) před širokým turnajovým authoringem. P1 pro potenciální chybnou vazbu v přenosu a editaci, ne pro sportovní výsledky.

### FIND-04-007 · P1 · Generická reference ATP Tour výslovně nezahrnuje Grand Slamy

Reference category provenance v B/C vylučuje GS; ATPReferencePackageAdapter hard-pins jediný obsahový zdroj 1990–2026 s no_playable_calendar. Repo config/reference_packages nemá druhý samostatný Slam zdroj v kontrolovaném stromu. Jiné cesty mohou jednotlivé edice podporovat; úplná PA cesta pro společný ATP+Slams Run 2000–26 není tím doložena. Nesnažit se obejít rozhodnutí a data rights D03 doplněním dat. Příští krok: zmapovat skutečný GS/ATP end-to-end zdroj a nativní profile registry, pak přesná povolená šablona + edice. Import či syntetické KO testy reportovat jako dílčí důkaz, nikoli 27 odehraných sezon.

Druhá dávka prošla dosud vynechané hlavní oddíly; další atomizaci kombinovaných položek (včetně vyloučených rozsahů, zvlášť významů jednotlivých polí, aliasů a PAQ) a posouzení všech U položek ponechává viditelně otevřené. Není prohlášena za úplnou inventuru §4. Po doplnění zásadních důkazů přejít §6, §13–18 namísto opakování málo hodnotných testů.

Souhrn obou dílčích dávek: 368 ID, 344 účinných, B 216 a C 216 posouzených. Jde o výřez, nikoli audit celé kapitoly. Další volné ID MA-04-0369.


## Residual pass 23.12. · explicit lokátorová kontrola a ATP/Player Package

Původních 368 MA a 344 účinných zůstávají. Proti M631–888 bylo identifikováno 13 neprázdných lokátorů neadresovaných přímo v MA buňce. Všechny jsou zavádějící věty/hlavičky již atomizovaného detailu; žádné nové MA jen z tohoto důvodu:

| M | Význam / existující vazby |
|---|---|
| 633 | Rozsah mechanismu vs Official default, MA-04-0001–0024, 0184–0186, 0198–0201 a M212–229. |
| 673 | Úvod seznamu World, MA-04-0166–0183. |
| 692,694,695 | Historické nekanonizované návrhy a dvě tabulkové hlavičky, MA-04-0188 (696–699). |
| 721 | Úvod hierarchie, MA-04-0207–0214. |
| 733,734 | Hlavičky entity minima, MA-04-0220–0273. |
| 746 | Srovnatelné/special tiers, MA-04-0279–0284. |
| 774 | Hranice Series/Calendar obsahu, MA-04-0061–0066. |
| 795 | Úvod tří stavů validace, MA-04-0081–0084 a 0094–0103. |
| 807 | Úvod přípustných pre-alpha preview cest, MA-04-0090–0103. |
| 854 | Úvod dvojice zdrojových ID, MA-04-0142–0146. |

Dílčí kontrola obsahu pododdílů po mapě: §4.1 Princip 0001–24, §4.2 0025–55, §4.3–5 0166–0193, §4.6 0194–0308 (včetně entity minima; vazby §13/14), §4.7 0056–0076, §4.8 0077–0104, §4.9 0105–0128, §4.10 0309–0322, §4.11 0129–0165, §4.12 0323–0368 (vč. D01–03). Hranice níže: žádný nový nezávislý požadavek při kontrole mezí; explicitní lokátorová rekonsiliace dokončena, ale celá **sémantická atomizace a kontrola překryvů detailů v odkazovaných kapitolách ještě neuzavřena**. Nevyhlašovat kompletní denominator jen na základě pokrytí všech řádků. 

### R4A · ATP / Grand Slam scope konkrétně ověřen v B/C, samostatné drafty

B i C [Category source](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/config/reference_packages/atp_tour_1990_2026/category.json) a [Series source](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/config/reference_packages/atp_tour_1990_2026/series.json) skutečně nesou 11 Category, 164 Series, span 1990–2026, výslovný governing_scope **bez Grand Slamů**. Existující [sporting source B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/config/reference_packages/atp_tour_1990_2026/squash_sporting_profiles_v1.json) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/config/reference_packages/atp_tour_1990_2026/squash_sporting_profiles_v1.json): version6, 23 profilů (19 KO v2 + 4 groups v1), Category IDs atp_250/atp_500/atp_finals/next_gen_finals. Čtena jen existující metadata/počty; žádný nový sběr historických dat. Git ls-tree celého reference_packages a hledání Grand Slam v src/web/src ukazují jen ATP source, [GS handoff](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/docs/GRAND_SLAM_W52_PACKAGE_HANDOFF.md) je zadání, nikoli nový balíček. [Reference adapter](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/atp_reference_package_adapter.py#L1-L49) pouze pevný source adapter, [sporting adapter C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/atp_sporting_package_adapter.py) má další omezené profily; [C Managed profiles](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/managed_profiles.py#L239-L263) přijímá reviewed/synthetic keys, ne libovolný authorovaný ATP/GS Setup. Proto konkrétní GS 2000–26, dlouhodobý 1990–99 a plný preset na kontrolovaných pinech N; samotné shared sporting component mechanisms a generické source evidencing/Setup jsou P pro GS flow, ne N celého shared enginu. Žádné skutečně odehrané konané Slamy nebo 27 sezon z tohoto důkazu.

**Approval boundary D02:** [novější explicitní owner decision](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/docs/coordination/GEN2_COORDINATION_CHECKPOINT_2026_12_22.md#L7-L10) schvaluje verzi šablony s přesným seznamem edic a znovu pouze změny/výjimky; starší #2258 checklist per-edition nezavádí opačné aktuální pravidlo. [ATPKnockoutProfile C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/atp_knockout_profile.py#L47-L98) má strict frozen source/geometry/fingerprint, ale žádný příslušný explicitní verzi šablony/list edic/owner approval receipt. Source hash není schválení, import preview není owner souhlas. Owner approval workflow existuje v dokumentu, přesné runtime enforcement není doloženo a guard pro změnu výčtu výslovně neexistuje v tomto modelu; §4.0365/66 P, ne nový schválený receipt schema. D03 evidence právní/distribuční boundary zůstává samostatně U pro celkovou compliance kontrolu, dokud není ověřen celý přesný artefakt/permission; nic nového nesbírat ani nepublikovat.

**Oddělené kandidáty, 23.12. 17:03 CET:** [Draft #2258 53814bb3](https://github.com/Jasmetk0/squash-tour-beta/blob/53814bb3d563da2810004f0cb7cf44eaca27f28e/docs/coordination/packages/ATP_MODERN_PILOT_REVIEW_QUEUE.md) dokumentační queue 127 historických moderních IDs (66/61, 8 GS, 19 ordinary installed KO, 4 fixed-selection, 82 source-only, 4 prior-year Q, 8 phase exceptions a 2 source gaps; mutually exclusive). Nominal 125 HOTOVO z 127, všichni qualified, 0 nově approved, IP-02 BLOCKED. 8/8 shape/point screen a 4/4 pair reuse, ale Q seed/WC policy a rank-date adaptace samostatně nutné; doporučení začít běžnými reprezentativními tvary, nic automaticky neschvalovat. Dříve 1636 dated ATP refs + 24 known-not-held vs širší historická research evidence 1742 files; **ne počet validních sportovních profilů**. Doklad syntetických V8 assertions, ne sportovní runtime. [#2259](https://github.com/Jasmetk0/squash-tour-beta/pull/2259) head 41a33dd113710d104c57c41f854c25b5fa1dbc5b, Draft; direct custom L5 W1 CLI root, ne plná GS composice, a [#2261](https://github.com/Jasmetk0/squash-tour-beta/pull/2261) head c2b20fa89d4e735b6bcf7beb8355287e9fc010e8 HOLD reference FAX. [#2292](https://github.com/Jasmetk0/squash-tour-beta/pull/2292) 3e9b8683 verified earlier §13: neutral generic shapes (35/39 games), not actual ATP edition. [#1919](https://github.com/Jasmetk0/squash-tour-beta/pull/1919) c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8 open Draft research evidence only. Žádný nový pytest/long simulation, bez nového acquisition.

### R4P · Player Package boundary
Původní F2 už prokázal odmítnutí typu generic Package; type set B/C beze změny. [B router](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_run_packages.py) a [C router](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_run_packages.py) get/preview/confirm, sanctioned source World/ATP/Calendar routes, nikoli Player Package. §27 canonical manual player create/import chybí, §9 samostatný generator/roster není přenos hráčského Package s historickou provenance. MA-04-0045/0050/0051 N v produktovém scope, 0049 P jen omezený fail-closed zákaz neexistujícího Player Package vstupu, nikoli záruka historie budoucí implementace. Přesné Player schema zůstává otevřené; nepřidávat umělé závěry o formě či přenosu potenciálu.

Tím přehodnoceno 24 dříve U řádků B i C (žádný VERIFIED). Další dávka: §4.6 Category hierarchy a §4.10/11 export/version/archival, selected subset preview a conflict safety; konkrétní zbývající U prefixy viz residual queue. Neměnit MA-04-0368 či jiná ID.


## Residual pass 17:10–17:14 CET · Category hierarchy, source export and version lifecycle

### R4H · Absence samostatné historické sportovní hierarchie

Oba piny shodné bloby: CategoryService 2eb8a0a58fb773a8b1026db7866de1efc874e304, TournamentMasterService d5d13e94b49f040518b4c748ded79df4de6aa9c8, SeasonCategoryPointsService 4de8e78d145356d952364690d39c2792e89971e6, router admin_categories d79c5cc7f28d98aeec0d2ac3e58b25abe3644af3. [CategoryService B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/category_service.py#L16-L89) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/category_service.py#L16-L89) group key template.category (name), slug string ID, optional tour_level (mixed → null) a valid_from/to, prestige_rank jsou summary defaults, nikoli historicky authorované entity. [Router](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_categories.py#L8-L13) pouze GET. [TournamentTemplate](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/models.py#L12-L13) TourLevel pouze WORLD_TOUR/ELITE_TOUR; [template](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/models.py#L103-L130) vyžaduje level, category string, individuální tournament params. [TournamentMasterService](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/tournament_master_service.py#L43-L84) se odvozuje ze jména, nemá historickou Series aktivitu jako doménovou entitu. [SeasonCategoryPointsService](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/season_category_points_service.py#L64-L106) ukládá sezonní tabulky z aktivních templates s ruční editací, nikoli plnou historii entity/parent. [Native C CalendarTourEdition](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_tour.py#L73-L99) má string edition_id, week, explicitní point_table a fixed match format, bez competition/tour/category hierarchie. Git grep B/C src + web/src mimo JSON na competition_system_id, tier_rank, display_order bez shod, zkontrolovány domain a API cesty; obecný opaque Package payload s type Category a numerickým run_local_id umí data uchovat, neumí je jako historický sportovní graph spravovat ani validovat. ATP reference historické periods nejsou jeho náhradou.

Proto N pro explicitní graph, volitelný Tour, entity ID/parent, season metadata, tier, sibling uniqueness, reactivation a vlastní create/duplicate workflow. P u existence dílčích source/season/history struktur (včetně generic saved snapshot a explicitního reference source) a jednotlivých sportovních vlastností. Nepřisuzovat starému derived view změnu sportovní Saved identity; T04-2 stále jen read projection. R4H potvrzuje významný implementační deficit systematického authoringu sezonně proměnlivých balíčků, zejména ATP 27 sezon: nelze se vypořádat jen s editovatelným points registry nebo vložit ruční výjimky pro každou edici. Žádné nové testy; původní F6/T04-2 a §14 T14-1 neopakovány. Pro hráčské cross-Tour členství model nemá vlastní Tour membership, ale plná napříč-Tour sportovní cesta (Challenger/Development summary) neověřena: P, nikoli V.

### R4X · Export payloadu není vytvoření nového kanonického Package

B/C shodná [WorldPackageService](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/world_package_service.py#L49-L69), blob 1c48ab9d8b8715360b0a9d8f54fa3d3328f18fd4; [GET /world/package/export](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/world_package.py#L15-L33) je globální legacy countries + manual overrides, package_version jako schema, exported_at; bez package_id, source_version, vztahu na Run/Branch a provenance. [Dependency](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/deps.py#L410-L414) je globální. [Templates exporter](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/tournament_templates.py#L50-L64) vrátí templates list, ne Source Category Package. [CanonicalPackageDocument](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/run_packages.py#L82-L122) explicitní payload a Setup children je serializovatelný, generický preview/confirm jej importuje, ale [Run archive API](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_run_archives.py#L21-L46) vybere Run/Branch, nikoli vybrané entity a nové source ID. Kontrola všech export routerů obou pinů našla archive, templates, legacy World/countries/manual overrides a Test Lab, žádný samostatný export libovolných Run-local entit jako nový CanonicalPackageDocument. Nativní export checkpointu §24 také není nová Package identity. Proto World/Category/Setup samostatný export nebo přenos verze P pro dílčí legacy/model mechanismus, ale MA-04-0309–0322 specifické Run → nový Package se scope, novou identitou a původním Run ID jen v provenance N. Není zjištěný silent destructive export incident; schopnost zatím chybí, stávající Run archive důkazy nezpochybňujeme.

### R4V · Source version lifecycle oddělený od Run snapshots

[Registry](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/world_package_registry_service.py#L34-L76) list/get pouze současný adresář jednoho world_id, ne immutable version history. [World API](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/world_packages.py) nabízí clone, aktualizaci zemí a geografii, validaci; delete country není archived Package delete; metadata archivable/deletable nejsou operace. Oba piny bez product source version registry/restore/archive/compare routes, CAT globální seznam World a dílčí derived sources. F3 ukázal edit in-place, nikoli uložení nové historie. R4V: N pro vytvoření nové Setup verze, historické version browse/import, obnovu do nového version, archival lifecycle a modrý update info. P pro výchozí aktuální zdroj (jeden visible current, nikoli version choice), explicitní import divergent JSON pod novým package_id je možná dílčí schopnost generic modelu, chybí dedicated bezpečný návrh nového názvu/bodu divergence UX. Žádný nový test; neprovádět archivaci či delete.

### Doporučení (není nové rozhodnutí)
Upgrade sportovní šablony potřebuje skutečný stabilní Category/Tour/Competition System graph s explicitní sezonní identitou, ne přepsání existujících event IDs na odvozené názvy. Priorita: co nejmenší end-to-end vertikální slice pro opakovanou šablonu a přesnou approval binding D02 na společném engine. Reuse skutečných Round/Entry/Ranking policy adapters. Export / source versions navrhnout společně, ne zvyšovat scope prvního běhu o nepotřebný kosmetický editor. Ponechat scope-safe partial import, starší immutable snapshot a fail-closed refs.


## Residual pass 17:16–17:17 CET · remaining Package safety scope

**R4S-1 · branch scope and destructive replace.** [RunPackageService confirm B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_package_service.py#L344-L458) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_package_service.py#L387-L516) explicit run_id/branch_id, expected HEAD/draft/state/preview, selected labels, keep_run/use_source, atomic transaction and reviewed entity subset. Supports targeted replacement of known payloads; non-selected and outside entities kept. No general delete or scoped replace-entire-domain operation in the ordinary package router/service, nor combined multi-branch operation; separately controlled one-branch operations only. P for multi-branch control and destructive replacement contract, not claim that generic import deletes unknown data. Prior T04-1 shows actual subset preview bug already, do not rerun it. [Both B/C entity edit](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_package_service.py#L768-L824) updates only payload with manual provenance, preserves source IDs and references. No later explicit mapping of arbitrary identical entities/reference targets; exact-compatible source resolver [_reference_targets](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_package_service.py#L137-L167) and B equivalent handle exact source IDs with type/schema guard. Mark 0087/0144 N manual mapping, 0103 P exact automatic compatibility, not evidence that arbitrary later user mapping works.

**R4S-2 · Package scope and warnings.** [CalendarPackageRunAdapter B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_package_run_adapter.py#L70-L140) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_package_run_adapter.py#L114-L150) one persisted season/source package, ATP multi-year reference source aggregates all 1990–2026 (not playable Calendar). Setup can contain multiple separate Calendars, not generic native entire-horizon editor. World adapter carries typed generation config plus geography/country facts [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/world_package_run_adapter.py#L87-L118); not universal authoring of arbitrary world-specific sporting policies. [RunPackageSetupPanel B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/RunPackageSetupPanel.tsx#L237-L245) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunPackageSetupPanel.tsx#L250-L268) shows unresolved count and generic dependent content review text; blocking invalid/conflict info and stale review. Not contextual per-object orange or direct repair for all missing refs. C partial invalid date exclusion and review workflow, B blocks global import for invalid result. [C edition draft](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/edition_drafts.py#L148-L170) has precise reason/repair and operation-scoped findings for bounded native review source mismatches; [edition_draft.py](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/edition_draft.py#L22-L84) critical/information, not full orange/blue/critical across Packages and World Events. Generic driver [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/authoritative_run_simulation_driver.py#L1198-L1206) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/authoritative_run_simulation_driver.py#L1195-L1212) missing owned Calendar does not fall back to global mutable source. Not yet universal operation prerequisites for each link in partial Setup. P for 0084/0095/0101/0117/0118/0128 with these concrete bounds.

**R4S-3 · plan identity and lifecycle.** [B dry-run helper](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/season_builder_candidate_identity.py#L27-L59) deterministic candidate ID and key, includes source template, slot, week, target season **and event name/category**. This is diagnostic preview, not Series+season+occurrence stable key independently of changes in name/week. [C same helper](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/season_builder_candidate_identity.py#L27-L59) plus [C reviewed FAX S2 builder](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/fax_second_season.py#L197-L218) explicit Series link and generated Calendar, fixture-specific materialization; no general inherited plan model. P for key and virtual not stored ID (read-only candidates, not general virtual plans). [SeasonEventLifecycleService B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/season_event_lifecycle_service.py#L35-L91) separate entry/draw/results artifacts and stage progression; C native command/fixture §13/15/17. P for component readiness, not proof of entire lifecycle matrix or correct status on every generic/natively supplied source.

**R4S-4 · ATP historical scope and independent copies.** Generic detached source ID/version and selected payload independent (§4 A/D, V1–3, R4A), but actual GS source not installed, so 0336 P for safety mechanism only; no actual new GS source change observed. [C Calendar date review](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_import_review.py#L50-L116) verifies source metadata, date/duration and explicit target shifts/dependencies per event; no inference that all real Q/Main overlaps and previous-year GS source semantics supported. B existing bounds and ATP projection, C explicit correction; 0350 P, not blanket prohibition on simultaneous tournaments. #2258 phase exception queue is not runtime proof.

**Remaining U MA-04-0368 D03:** valid standing owner scope, unclear source rights collection suspended; evidence of policy in C checkpoint, current #2258 says IP-02 BLOCKED and metadata-only. Cannot establish compliance of every historically collected source/actual distributable artefact from these docs. No new historical source acquisition or data publication in this audit. Preserve U for end-to-end rights/scope evidence and exact owner-cleared artefact; this is not a sport-engine defect, and does not block auditing other mechanics.

### Chapter §4 checkpoint

22 further B/C U resolved: **368 MA, E344, B/C 343 assessed each; one U each remains (D03).** No new MA, no V. Updated overlap aliases for §13 virtual plan (MA-13-0011/12/0072/73/74) using same exact evidence; not additional newly invented requirements. All original 13 unanchored lines reconciled. The 12 detail subheadings and old/new scope of §4 reviewed, including all recorded U except D03 bound. Remaining full-Master de-duplication, especially repeated category/Series/Edition and scope/preview rules across §§6/13/14/24/25 and within the original inventory, is not asserted complete; keep original denominator and §4 partial marker until cross-chapter atomic reconciliation. **No need to re-open already assessed items merely to increase count**; revisit exact affected head or when a concrete evidence/validation gap matters for a PA gate. Continue §6 and other chapter residuals before returning to D03 or redundant source arguments.

**19:09 CET · independent #2396/#2397** see [source registry](source_registry.md). Rights lexical inventory and exact template-batch review metadata progress, not actual release authorization, W52 play, full binding/materialization or verified rights artifact. MA-04-0368 unchanged U. Recommendation change-only diff for rebound vs changed exceptions; no approval rule changed.

### R4RIGHTS · MA-04-0368 zůstává U na B i C

D03 je povinnost procesu a konkrétního distribuovaného artefaktu, ne samotný runtime symbol. Historická technická omezená varianta 64 souborů (58 FAX + 6 základních) a nezávislé předběžné #2396/#2397 nejsou inventura skutečného finálního artefaktu ani potvrzení práv. K posouzení je potřeba přesný build/source SHA + manifest skutečně distribuovaných souborů/hashů, zdrojová a licenční provenance každé relevantní datové skupiny, doložené vyloučení či oprávnění nejasných dat a explicitní owner clearance pro daný rozsah/audience. Zatím nic nevyvozovat o skutečné distribuci ani porušení práv, nesbírat nejasná data, nemaž již uložená data. U je legitimní chybějící evidence, nikoliv sportovní bug; bez nového artefaktu nedává smysl opakovaně kontrolovat stejné piny. Viz [D03](source_registry.md) a [plán](prealpha_execution_plan.md).
