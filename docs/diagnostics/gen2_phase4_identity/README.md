# FAX v5 · proč se po Save může změnit hráč

Interní diagnostická větev pro Phase 4. **Bez merge.** Produkční strom je `91a0d79e3863424b7a30bc9ca1b4381595c98148`. Měřené edice jsou z interního v5 s 1 000 hráči. Starší v4 ani syntetický benchmark se do srovnání nezahrnují. Změna se týká pouze diagnostiky. [Návrh kompatibility pro samostatné rozhodnutí](compatibility.md).

## Tři různé otázky

| Porovnání | Důkaz | Co z něj plyne |
| --- | --- | --- |
| Python a hybrid, totožné vstupy | [49181250025 / 151294422772](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49181250025/job/151294422772), `V5_PAIRED` do W13 | Všech 11 týdnů se shoduje včetně hráčů, zápasů, příkazů a kořenů. |
| Archiv s neúplnými ID a současný průchod | [49170904575 / 151261231114](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49170904575/job/151261231114) oproti 49181250025 | Přísná kontrola selhala. Už při otevření W3 se liší otisk Tour. Závěr W3 má shodné hráče, výsledek 004, sloty a sportovní checkpoint, ale jiné kořeny. |
| Jedna změna zdroje losu 004 | `V5_ONE_ID` ve 49181250025 a níže popsaná samostatná kontrola | Experiment mění první ID W2 na vlastní alternativu. Nevytváří dvě ztracená ID starého archivu. |

## Jak se identita dostane do vývoje

Následující odkazy míří do nezměněných zdrojových souborů této větve. Přesná čísla řádků platí na výše připnutém SHA.

1. [saved_draw.py](../../../src/beta_engine/experiment_gen2/saved_draw.py#L190-L223) skládá plán z aktuálního `head_id` i `head_root`. V pokusu se mění ID prvního Save W2 po vyřešení přihlášek. Do hlavičky [runtime_l5.py](../../../src/beta_engine/experiment_gen2/runtime_l5.py#L1386-L1395) patří ID, rodič a jeho kořen. [L5Store](../../../src/beta_engine/experiment_gen2/l5store.py#L230-L245) otiskuje celou hlavičku. I když další přidělená ID opět souhlasí, rozdíl kořenů postupuje dál přes `parent_root`.
2. [Nativní převzetí](../../../src/beta_engine/application/native_canonical_draw_adoption.py#L209-L238) uloží `canonical_binding`, `created_saved_head` a `played_saved_head`. [Binding](../../../src/beta_engine/domain/tournaments/native_canonical_knockout.py#L80-L123) chrání ID, obsah zdroje a plán. [Otisk provedení](../../../src/beta_engine/domain/tournaments/calendar_tour.py#L188-L207) zahrnuje binding i zdrojové ID.
3. [Slot](../../../src/beta_engine/domain/tournaments/calendar_global_slots.py#L669-L700) má ve svém otisku autority edic. [Zmrazení a výpočet zápasu](../../../src/beta_engine/domain/tournaments/calendar_global_slots.py#L1204-L1323) dále zapisují zdrojový head, otisk vstupu a příkazu. [Kotva](../../../src/beta_engine/domain/players/calendar_continuation_match.py#L95-L110) svazuje původ s logem zápasu. Jiný otisk logu sám o sobě nedokazuje jiné skóre. [Seed zápasu v tomto typu losu](../../../src/beta_engine/domain/tournaments/canonical_knockout_feeders.py#L61-L78) vychází z draw seedu, edice, sezony a uzlu zápasu.
4. [CheckpointHash](../../../src/beta_engine/experiment_gen2/l5hash.py#L97-L148) zahrnuje kanonické události včetně těchto slotů. Za W3 se v původním pokusu lišily před vývojem checkpointy `d3d65b9b…` a `e85ea6e5…`. Otisk hráčů byl na obou stranách `a0d6e72e…`, odehrálo se 51 zápasů a 2 769 výměn.
5. [Nativní týdenní přechod](../../../src/beta_engine/domain/players/calendar_native_sporting_intake.py#L168-L181) volá [develop_and_recover](../../../src/beta_engine/domain/players/calendar_sporting_week.py#L166-L223). Vstupem pro [`_roll`](../../../src/beta_engine/domain/players/sporting.py#L228-L233) je posloupnost ID politiky, otisku checkpointu, seedu příkazu, ID hráče a jména atributu spojená znakem `|`. Z BLAKE2b o 8 bajtech, čteného jako celé číslo v pořadí big-endian, se vezme zbytek po dělení `10000 × W`. Při 61 týdnech v roce je dělitel 610 000. Při nenulovém směru změny a zbytku roční sazby dostane krok jednotku navíc, pokud je los pod tímto zbytkem. Seed 231 se nezměnil, ale jiný otisk mění los. Po přechodu se liší hráči `dabf4b81…` a `4deb0dfe…`.
6. [Projekce hráče](../../../src/beta_engine/domain/simulation_slots.py#L181-L265) převádí 57 atributů přes zaokrouhlené skupinové průměry na sedm hodnot MatchEnginu. Mnoho jednotlivých rozdílů se tím ještě neprojeví. Teprve rozdílný vstup do zápasu může při stejném seedu změnit průběh bodů, délku nebo výsledek. Počty výměn nejsou úplný záznam skóre.

## Přísná archivní kontrola

[Strojová evidence](archive-delta.json) obsahuje všech 11 týdnů, dvojice kořenů a otisků hráčů. V původním logu je 66 různých `gen2-saved` identifikátorů. Přesně odpovídají [reviewed_ids](../../../tools/gen2_fax_reviewed_ids.json). Shoduje se všech 63 přidělených ID od W3 do W13. Z W2 jsou známé tři z pěti. Chybí Save zápasů 003 a potvrzení jejich výsledku. Otisk Tour při otevření W3 se už liší. Po odehrání W3 má stejný head `gen2-saved-a6bb5dc861d34d389741d29e3b0c5e78` kořeny `0c28ab62…` a `aaa55426…`.

Ve W4 se mění otisky obou edic 005 a 006, slotů, checkpointu, rankingu a hráčů. V souladu s tímto pořadím načítají 005 a 006 při převzetí ve W3 také obsahový kořen Saved. To vysvětluje možnou cestu od dříve změněných ID, avšak nelze přiřadit jednotlivé odchylky dvěma nezaznamenaným hodnotám. Historie navíc běžely na různých revizích zdrojů. Otisk pořadí ani otisk rozhodnutí Turn Pro sám neříká, že se změnilo konkrétní místo nebo počet rozhodnutí.

| Týdny | Archiv | Nový průchod | Rozdíl v původně kontrolovaných polích |
| --- | ---: | ---: | --- |
| W3 | 2 769 | 2 769 | žádný |
| W4–W8 | 16 774 | 16 774 | hráči |
| W9 | 3 042 | 3 046 | hráči a výměny |
| W10 | 4 974 | 4 973 | hráči a výměny |
| W11 | 2 107 | 2 058 | hráči a výměny |
| W12 | 3 186 | 3 179 | hráči a výměny |
| W13 | 4 696 | 4 724 | hráči a výměny |
| Celkem výměn | 37 548 | 37 523 | přísná kontrola zůstává červená |

Z kořene repozitáře lze s Node.js a dvěma původními textovými logy ověřit, že přehled reprodukuje původní `ARCHIVE_CROSS_INPUT_DIFF`. Skript zachová návratový kód 1 při původní neshodě. Opakovaná měření uvnitř jedné větve porovná bez času a RSS. Odděleně ověří a vyřadí poslední, úmyslně odlišnou W3 z `V5_ONE_ID`.

```sh
node docs/diagnostics/gen2_phase4_identity/archive-delta.mjs 151261231114.log 151294422772.log > /tmp/archive-delta.json
```

## Pokus na tomtéž kódu

[Workflow](../../../.github/workflows/gen2-v5-identity.yml) ověřuje ZIP i vnitřní databázi z artefaktu 16627639243. [Řídicí skript](../../../tools/gen2_identity_trial.py) provede jednu ověřenou migraci, založí dvě izolované kopie a v Pythonu přehraje příkazy W2 přímo přes Preview, Execute a Save. Nepotřebuje další trojí HTTP restart. Použije původní ID z `fixed_opening` a `fixed_ids` s jedinou úmyslnou změnou. Každý dokončený týden ověřuje referenční kořen, prázdný draft a integritu SQLite. Další týden vždy znovu otevře úložiště v témže procesu. Zastaví se po prvním týdnu s doloženým rozdílem skóre a počtu výměn, nejpozději po W9.

[Kontroly](../../../tools/gen2_identity_witness.py) zkoumají vazbu prvního slotu až po kotvu výměn, průběh bodů všech zápasů 004, čtyři kombinace čisté funkce týdenního vývoje a nezávislý výpočet hodů pro změněné atributy. Pro případný pozdější rozdíl skóre vyžadují totožné hráče, zdravotní vstupy a seed a zkouší ještě oba skutečné kontexty u téže kotvy. Tyto izolované výpočty se do žádného Runu nezapisují. Výstupem je pouze shrnutí v JSON. Celé databáze zůstávají na dočasném runneru. Samostatný pokus nenahrazuje úplný replay ani sezonní akceptaci.

[První cílený běh 49239110745 / 151481042344](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49239110745/job/151481042344) používá `502713fb91b4fa4b9e7c644e22af18fd5e41a9fa`. Všechny kroky prošly. [Artefakt 16729748067](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49239110745/artifacts/16729748067) má SHA-256 ZIP `26efc98efcc1dc5073edff442edcadf3a4745f86734d83ea37a3381b83e71eab`. [Trvalé shrnutí](identity.json) je sestaveno z řádků `OBSERVED` v logu tohoto jobu. Číslo seedu čtěte jako celé číslo bez zaokrouhlení.

### Výsledek jediného změněného ID

Při výpočtu po W3 se lišilo **156 atributů u 141 z 1 000 hráčů**. Výchozí záznamy všech hráčů, počty odehraných zápasů, týden, pravidla, seed i otisk životního cyklu byly shodné. Obě sady vstupů jsme znovu předali čisté funkci vývoje se zdrojem A a se zdrojem B. Všechny čtyři kombinace přesně reprodukovaly vývoj i obnovu příslušného cíle. Výsledek přepnula samotná změna otisku checkpointu. U jednoho atributu `Toughness` byl práh 1 098 ze 610 000. Hod 821 způsobil růst z 89 na 90, hod 531 142 ponechal 89.

| Týden | Páry zápasů | Odlišný MatchContext | Odlišný průběh bodů | Odlišné výsledné skóre | Výměny A / B |
| --- | ---: | ---: | ---: | ---: | ---: |
| W3 | 51 | 0 | 0 | 0 | 2 769 / 2 769 |
| W4 | 86 | 5 | 0 | 0 | 4 807 / 4 807 |
| W5 | 35 | 3 | 0 | 0 | 2 016 / 2 016 |
| W6 | 51 | 0 | 0 | 0 | 2 865 / 2 865 |
| W7 | 86 | 6 | 1 | 1 | 4 803 / 4 801 |
| Celkem | 309 | 14 | 1 | 1 | 17 260 / 17 258 |

Párovat šlo všech 309 zápasů podle uzlu, hráčů ve stejném pořadí, seedu a zdravotního vstupu. **První odlišné skóre v tomto pokusu přišlo ve W7.** U druhého hráče se lišily projekce `mental` 77 → 78 a `clutch` 79 → 80. Vyhrál na obou stranách 3:0. Z jeho pohledu skončily první dva sety shodně 11:9 a 11:5, třetí 11:5 oproti 11:3. Zápas trval 53 oproti 51 výměnám. Seed byl `808948645916688646`. Při obou izolovaných přehráních se stejnou kotvou, seedem a zdravím stačila záměna skutečného MatchContextu k reprodukci příslušného průběhu bodů a skóre. Test neurčuje oddělený účinek každé z těchto dvou hodnot. Příklad s `Toughness` ukazuje rozhodování na prahu a neidentifikuje příčinu konkrétního bodu.

Ve všech pěti týdnech souhlasí kořeny první kopie s během 49181250025. Experiment končí na W7 podle předem určené podmínky. Nový pokus vysvětluje mechanismus, nikoli konkrétní chybějící údaje z archivního srovnání.

## Reprodukce a hranice důkazu

S připnutým vstupem `fax-verification/seed.db` z uvedeného členu ZIP, prázdným zbytkem pracovního adresáře `fax-verification`, Pythonem 3.11.16 a uzamčenými závislostmi z workflow spustit z kořene repozitáře

```sh
PYTHONHASHSEED=0 BETA_ENGINE_MATCH_WORKERS=0 PYTHONPATH=src:. SQUASH_GEN2_CPP_CANONICAL=off python -u -m tools.gen2_identity_trial
```

Porovnat výstup s `identity.json` v tomto adresáři. Výpočet nepoužívá C++. Porovnání archivů proběhlo zvlášť. Skript pro archiv byl ověřen v JavaScriptu V8 nad oběma úplnými logy, včetně ověření záporného výsledku, a odmítl pět pozměněných vstupů. Žádné původní workflow ani práh se nezměnily. Diagnostika nevytváří produktové oprávnění k distribuci dat nebo k vydání enginu.
