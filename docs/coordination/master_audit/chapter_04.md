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

Tabulka níže je dílčí. I = IMPLEMENTED, P = PARTIAL, X = INCORRECT, U = NOT YET AUDITED, O = UNDECIDED, N = NOT IMPLEMENTED. Ověřená shoda není odvozena jen z přečtení kódu. Zdroj M je Master stejného pinu B/C. Další dávka doplní §4.3–6, §4.10, §4.12 i jemnější rozpad kombinovaných položek; nejprve porovná původní §3, §7–8 a další aliasy. ID jednou zveřejněná neměnit.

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
| MA-04-0019 | 643 | Víc branchí měnit jen kontrolovanou operací | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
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
| MA-04-0040 | 663 | World Package samostatně exportovat | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-04-0041 | 663 | Category Package samostatně import/export | PARTIAL | PARTIAL | A CAT | Ø |
| MA-04-0042 | 663 | Series Package samostatně import/export | PARTIAL | PARTIAL | A CAT | Ø |
| MA-04-0043 | 663 | Calendar Package samostatně import/export | PARTIAL | PARTIAL | A CAT | Ø |
| MA-04-0044 | 663 | Setup Package samostatně import/export | PARTIAL | PARTIAL | A CAT | Ø |
| MA-04-0045 | 663 | Player Package samostatně import/export | NOT YET AUDITED | NOT YET AUDITED | CAT | Ø |
| MA-04-0046 | 663 | Přesný souborový formát neuzavřen | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0047 | 665 | Globální správa Packages mimo Run | PARTIAL | PARTIAL | CAT W | Ø |
| MA-04-0048 | 665 | Editor rozliší zdroj a Run kopii | PARTIAL | PARTIAL | CAT V1 | Ø |
| MA-04-0049 | 667 | Player Package nesmí importovat falešnou kariéru | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-04-0050 | 667 | Player Package zachová kopii, preview, provenance | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-04-0051 | 667 | Player Package validace a read-only vestavěné zdroje | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-04-0052 | 667 | Player identita/závislosti/Setup otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0053 | 667 | Katalog dalších budoucích typů otevřen | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0054 | 669 | Přenos vybraných zemí do Runové kopie | IMPLEMENTED | IMPLEMENTED | V1 W | Ø |
| MA-04-0055 | 669 | Země v kopii lze měnit i přidávat | PARTIAL | PARTIAL | V1 W N1 | Ø |
| MA-04-0056 | 669 | Samostatné schéma Countries neuzavřeno | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0057 | 669 | Woorld FAX přímé spojení není požadováno | UNDECIDED | UNDECIDED | M mimo rozsah | Ø |
| MA-04-0058 | 669 | Název země nedokazuje identitu | IMPLEMENTED | IMPLEMENTED | A | Ø |
| MA-04-0059 | 669 | Tlačítka kolizí neodsouhlasená | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0060 | 772 | Import Series/Calendar bez chybějícího cíle | PARTIAL | PARTIAL | A V3 N1 | Ø |
| MA-04-0061 | 776–779 | Series nese dlouhodobou identitu/defaulty, ne week | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-04-0062 | 777–779 | Calendar nese sezonní plány a overrides | PARTIAL | PARTIAL | A V2 R | Ø |
| MA-04-0063 | 779 | Jemné pole a souborové schéma otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0064 | 781 | Pět typů podporuje výslovný dílčí scope | PARTIAL | PARTIAL | A V1 N1 | Ø |
| MA-04-0065 | 781 | Partial import mění jen vybrané entity | IMPLEMENTED | IMPLEMENTED | A T04-1 | Ø |
| MA-04-0066 | 781 | Neuvedená entita se nemaže | IMPLEMENTED | IMPLEMENTED | A | Ø |
| MA-04-0067 | 781 | Nahrazení/smazání jen samostatně s vymezeným scope | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-04-0068 | 781 | Nahrazení/smazání má preview a potvrzení | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-04-0069 | 783 | Calendar může pokrýt jednu sezonu | PARTIAL | PARTIAL | V2 R | Ø |
| MA-04-0070 | 783 | Calendar může pokrýt více vybraných sezon | PARTIAL | PARTIAL | V2 R | Ø |
| MA-04-0071 | 783 | Calendar může pokrýt celý horizont Runu | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-04-0072 | 783 | Calendar může pokrýt část sezony nebo Series/Tour | PARTIAL | PARTIAL | A R | Ø |
| MA-04-0073 | 785 | Neuvedená sezona mimo scope, ne prázdný kalendář | PARTIAL | PARTIAL | A R | Ø |
| MA-04-0074 | 785 | Neuvedený věcný scope není příkaz ke smazání | IMPLEMENTED | IMPLEMENTED | A | Ø |
| MA-04-0075 | 787 | Výchozí Calendar import slučuje přes preview | IMPLEMENTED | IMPLEMENTED | A V2 | Ø |
| MA-04-0076 | 787 | Úplná náhrada jen explicitně a bez smazání mimo scope | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-04-0077 | 791 | Reference nebrání bezpečnému importu | PARTIAL | PARTIAL | A V3 N1 | Ø |
| MA-04-0078 | 793 | Původní zdrojová dvojice při chybějícím cíli přetrvá | IMPLEMENTED | IMPLEMENTED | D T04-1 | Ø |
| MA-04-0079 | 793 | Chybějící cíl neproměnit v null | IMPLEMENTED | IMPLEMENTED | D T04-1 | Ø |
| MA-04-0080 | 793 | Vazbu oznámit jako Unresolved | PARTIAL | PARTIAL | A F1 | Ø |
| MA-04-0081 | 797 | Not included odlišit od Unresolved | PARTIAL | PARTIAL | A F1 | Ø |
| MA-04-0082 | 798 | Unresolved odlišit od Invalid | PARTIAL | PARTIAL | A F1 | Ø |
| MA-04-0083 | 799 | Invalid identifikuje pravidlo/schéma | PARTIAL | PARTIAL | A R | Ø |
| MA-04-0084 | 801 | Neúplnost vyvolá info nebo oranžové upozornění | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-04-0085 | 801 | Červená chyba pouze na potřebné operaci | PARTIAL | PARTIAL | §3/MA-03-0163 N1 | Ø |
| MA-04-0086 | 803 | Pozdější import správného zdroje vyřeší vazbu | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0087 | 803 | Ruční pozdější mapping zachová provenance | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-04-0088 | 805 | Náhled oznámí přesnou dostupnou source dvojici před confirm | PARTIAL | PARTIAL | A F1 | Ø |
| MA-04-0089 | 805 | Po potvrzení dvojice dojde k rozpoznání cíle | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0090 | 805 | Žádné automatické propojení pouze podle jména | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0091 | 805 | Heuristický matching, priority, ruční UI otevřeny | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0092 | 809 | Ověřit typovou kompatibilitu | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0093 | 809 | Ověřit schématickou kompatibilitu | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0094 | 810 | Bezpečný unresolved uložit se zachováním reference | IMPLEMENTED | IMPLEMENTED | A D T04-1 | Ø |
| MA-04-0095 | 810 | Oranžové upozornění na konkrétním objektu | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-04-0096 | 810 | Nesouvisející operace smí pokračovat | PARTIAL | PARTIAL | §3/MA-03-0163 N1 | Ø |
| MA-04-0097 | 811 | Nekompatibilní vybraná logická jednotka odmítnuta | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0098 | 811 | Nevalidní vybraná logická jednotka odmítnuta | IMPLEMENTED | IMPLEMENTED | A R | Ø |
| MA-04-0099 | 811 | Nezávislé validní jednotky mohou pokračovat | PARTIAL | PARTIAL | A F1 | Ø |
| MA-04-0100 | 812 | Blokace obsahuje konkrétní příčinu | PARTIAL | PARTIAL | A R | Ø |
| MA-04-0101 | 812 | Blokace obsahuje dopad a přímou cestu k nápravě | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-04-0102 | 814 | Neomezený ruční mapping není PA preview | IMPLEMENTED | IMPLEMENTED | A | Ø |
| MA-04-0103 | 814 | Pozdější mapping nesmí obcházet kompatibilitu a provenance | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-04-0104 | 818 | Setup je volitelný kompoziční typ | IMPLEMENTED | IMPLEMENTED | A V2 | Ø |
| MA-04-0105 | 818 | Setup zahrnuje skutečné payloady World/Category/Series/Calendar | PARTIAL | PARTIAL | A V2 N1 | Ø |
| MA-04-0106 | 818 | Setup přenáší mapování, validaci a provenance | PARTIAL | PARTIAL | A D F1 | Ø |
| MA-04-0107 | 820 | Setup pouze skládá, nevytváří pravidla | IMPLEMENTED | IMPLEMENTED | A | Ø |
| MA-04-0108 | 822 | Setup může postrádat celé Packages | PARTIAL | PARTIAL | A N1 | Ø |
| MA-04-0109 | 822 | Setup může postrádat části Package | PARTIAL | PARTIAL | A N1 | Ø |
| MA-04-0110 | 822 | Setup může obsahovat unresolved | PARTIAL | PARTIAL | A N1 | Ø |
| MA-04-0111 | 824 | Export nese skutečné payloady, ne lokální odkazy | NOT YET AUDITED | NOT YET AUDITED | A export neověřen | Ø |
| MA-04-0112 | 826 | Verze Setupu připíná konkrétní verze dětí | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0113 | 826 | Změna součásti sama nemění existující Setup | PARTIAL | PARTIAL | A D | Ø |
| MA-04-0114 | 826 | Změněná kompozice vytvoří novou verzi téhož Setupu | NOT YET AUDITED | NOT YET AUDITED | CAT | Ø |
| MA-04-0115 | 826 | Předchozí verze Setupu dostupná | NOT YET AUDITED | NOT YET AUDITED | CAT | Ø |
| MA-04-0116 | 828 | Novější dostupná verze je modré info | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-04-0117 | 828 | Oranžové varování při problému kompatibility/závislosti | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-04-0118 | 828 | Červená pouze při blokaci konkrétní operace | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-04-0119 | 830 | Run může vzniknout prázdný bez Setupu | IMPLEMENTED | IMPLEMENTED | §3/V09 | Ø |
| MA-04-0120 | 832 | Neúplný Setup v Runu použije výhradně nesený obsah | PARTIAL | PARTIAL | A V2 N1 | Ø |
| MA-04-0121 | 832 | Preview rozliší additions/updates | IMPLEMENTED | IMPLEMENTED | A V2 | Ø |
| MA-04-0122 | 832 | Preview rozliší zcela nezahrnuté části | PARTIAL | PARTIAL | A F1 | Ø |
| MA-04-0123 | 832 | Preview rozliší unresolved a invalid | PARTIAL | PARTIAL | A F1 | Ø |
| MA-04-0124 | 832 | Validní výběr nedestruktivně do Working Draftu | IMPLEMENTED | IMPLEMENTED | A T04-1 | Ø |
| MA-04-0125 | 832 | Nevytvářet chybějící Packages ani placeholdery | IMPLEMENTED | IMPLEMENTED | A | Ø |
| MA-04-0126 | 832 | Nic mimo scope se nemaže | IMPLEMENTED | IMPLEMENTED | A | Ø |
| MA-04-0127 | 832 | World+Category bez Series/Calendar použitelné mimo dotčené operace | PARTIAL | PARTIAL | A N1 | Ø |
| MA-04-0128 | 832 | Simulace turnaje blokována až do doplnění potřebných závislostí | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-04-0129 | 846 | Stable package_id | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0130 | 846 | Běžné uložení zdroje vytvoří novou verzi téhož ID | INCORRECT | INCORRECT | F3 | Ø |
| MA-04-0131 | 846 | Duplikace nové ID a vlastní verze 1 | PARTIAL | PARTIAL | W F3 | Ø |
| MA-04-0132 | 848 | Staré verze read-only k prohlížení/porovnání | NOT YET AUDITED | NOT YET AUDITED | CAT | Ø |
| MA-04-0133 | 848 | Staré verze dostupné k importu | NOT YET AUDITED | NOT YET AUDITED | CAT | Ø |
| MA-04-0134 | 848 | Nejnovější verze výchozím zdrojem | NOT YET AUDITED | NOT YET AUDITED | CAT | Ø |
| MA-04-0135 | 848 | Obnovení minulé verze vytvoří novou bez ztráty historie | NOT YET AUDITED | NOT YET AUDITED | CAT | Ø |
| MA-04-0136 | 850 | Archivace před smazáním | NOT YET AUDITED | NOT YET AUDITED | W | Ø |
| MA-04-0137 | 850 | Obnova z archivu | NOT YET AUDITED | NOT YET AUDITED | W | Ø |
| MA-04-0138 | 850 | Smazání až z archivu s potvrzením | NOT YET AUDITED | NOT YET AUDITED | W | Ø |
| MA-04-0139 | 850 | Smazání zdroje neovlivní existující Run snapshot | PARTIAL | PARTIAL | D N1 | Ø |
| MA-04-0140 | 852 | Přenos mezi PC zachová package_id i verzi | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-04-0141 | 852 | Přenos nevytváří novou identitu bez duplikace | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-04-0142 | 856 | Zdrojová dvojice zachovává identitu napříč verzemi | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0143 | 857 | Shodné source_entity_id různých Packages jsou různé entity | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0144 | 858 | Výslovné ruční mapování totožných entit | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-04-0145 | 858 | Stejný název sám nestačí | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0146 | 860 | Import přidělí stabilní číselné Run-local ID | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0147 | 860 | Zdrojová dvojice zůstane provenance | IMPLEMENTED | IMPLEMENTED | A D | Ø |
| MA-04-0148 | 862 | Průběh ručního merge ID aliasů a referencí neuzavřený, odložený | UNDECIDED | UNDECIDED | M | Ø |
| MA-04-0149 | 864 | Stejné package_id odlišný otisk stejné verze = konflikt | IMPLEMENTED | IMPLEMENTED | A | Ø |
| MA-04-0150 | 864 | Divergentní novější ancestry = konflikt | IMPLEMENTED | IMPLEMENTED | A | Ø |
| MA-04-0151 | 864 | Divergentní aktualizace téhož Package odmítnuta | IMPLEMENTED | IMPLEMENTED | A | Ø |
| MA-04-0152 | 864 | Samostatná nová identita s názvem/provenance/bodem divergence | NOT YET AUDITED | NOT YET AUDITED | CAT | Ø |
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
