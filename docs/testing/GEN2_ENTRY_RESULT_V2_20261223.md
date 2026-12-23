# Přihlášky bez opakovaného ukládání: formát `entry_portfolio_result.v2`

Experimentální prototyp z 23. 12. 2026, ve výchozím stavu vypnutý. Zadal Radim
23. 12. (12:32 Praha). Navazuje na [#2391](https://github.com/Jasmetk0/squash-tour-beta/pull/2391),
kde je popsáno, proč dnešní formát brání desítkám sezón
([měření](GEN2_LONG_CAREER_MEMORY_20261223.md)).

## Výsledek

- Každé rozhodnutí dnes ukládá všechny přihlášky od začátku kariéry. Nový formát
  ukládá jen turnaje, které ještě nebyly rozlosované.
- Historie je úplná. Konečný seznam každého turnaje zůstává celý v rozhodnutí,
  které použil jeho los. Test i měření z ní znovu složily celý původní seznam.
- **Sportovní chování se nemění.** Stejná kariéra v obou formátech má stejné
  přihlášky, čísla priorit, losy, zápasy, výsledky i žebříčky.
- Existující kariéry zůstávají v původním formátu. Nedají se přepnout.

## Čísla priorit a sportovní pořadí

| | Co to je | Kdo o tom rozhoduje |
|---|---|---|
| Sportovní pořadí v poli | Kdo se dostane do hlavní soutěže, kvalifikace a mezi náhradníky | Žebříček, u hráčů bez umístění pořadí rozhodovacího slotu a rozlosovací token (`TournamentEntryFieldResolver.entry_priority_key`) |
| Pořadí zájmu hráče | V jakém pořadí se jednomu hráči přidělují čísla | Skóre zájmu, při shodě identita turnaje |
| Číslo `priority` | Technický štítek přihlášky | Nejnižší volné číslo hráče |

Číslo `priority` v Portfoliu nečte žádný výběr do pole, los ani žebříček. Slouží
jen k zápisu. Závisí ale na historii: odehrané přihlášky svá čísla dál obsazují.
Kdyby je nový formát prostě zapomněl, čísla by začínala znovu od 1.

Proto se ukládají obsazená čísla každého hráče jako rozsahy, například `1–64`.
Čísla tak vycházejí přesně jako dnes a není co schvalovat. Rozsahy zabírají
53 kB a mezi S1 a S2 nerostly, protože se čísla zaplňují souvisle. Přesný původ
rozhodnutí se liší jen v otiscích (hash), které pojmenovávají celý vstup.

## Formát

Volba je pole `entry_result_format` v příkazu založení kariéry a v jejím světě,
stejně jako `weekly_rng`. Patří do identity kariéry, takže ji nejde změnit při
otevření, Restore ani Fork. U ostatních kariér se pole vůbec nezapíše.

| Pole výsledku v2 | Obsah |
|---|---|
| `applications` | Všechny přihlášky živých turnajů, i stažené |
| `closed` | Turnaje, které tímto rozhodnutím odešly ze seznamu: počet přihlášek a otisk jejich úplného seznamu |
| `occupied_priorities` | Obsazená čísla odešlých turnajů po hráčích, jako rozsahy |
| ostatní | Beze změny proti v1 |

**Kdy turnaj odejde.** Při prvním rozhodnutí po týdnu svého losu. Balíčky s kontrolou
kolizí (`concrete-same-venue-slots.v1`) ho drží až do týdne, kdy se hraje, protože
na kolize s ním ještě upozorňují.

**Kde je úplný seznam.** V posledním rozhodnutí před losem, tedy přesně v tom, ze
kterého los vznikl. Později se už nemění. Čtení je přísné oběma směry: kariéra v1
odmítne výsledek v2 a naopak.

**Zvažovaná alternativa.** Ukládat jen změněné přihlášky by ušetřilo i opakování
uvnitř živého okna (4 000 až 13 000 přihlášek). Každé čtení by ale skládalo řetěz
několika rozhodnutí. Živé okno neroste s délkou kariéry, tak jsem dal přednost
jednoduššímu čtení.

## Zapnutí

```
python -m beta_engine.experiment_gen2.internal create … --experimental-entry-result entry_portfolio_result.v2
python tools/bench_fax_v03_full_season.py … --experimental-entry-result entry_portfolio_result.v2
```

## Měření

<!-- MEASUREMENTS -->

## Ověření

- `tests/domain/test_entry_portfolio_result_v2.py`: 20 náhodných kariér s překryvy,
  stažením, návratem, zámky a zmrazenými poli. Živé přihlášky, čísla i změny jsou
  v každém rozhodnutí shodné s v1.
- `tests/api/test_gen2_entry_result_v2.py`: dvojče dvou sezón s Finals a dvojče
  s kolizemi turnajů, porovnané příkaz po příkazu; úplný Replay bez opory, studené
  otevření, Restore, Fork a návrat přes hranici, kde turnaj odešel; úplné veřejné
  seznamy.
- Ruční zámek a veřejná předpověď přihlášek mají stávající testy i ve variantě v2.

Nezávislá revize našla jednu chybu: u balíčků s kontrolou kolizí zmizela upozornění
na turnaj po losu, ale před odehráním. Je opravená a test na původním pravidle selže.
Balíčků FAX v0.3 se netýkala.

## Omezení

- **Jiná kariéra.** Formát je součástí identity a některé sportovní náhody používají
  ID kariéry. Dvě kariéry se stejným seedem a různým formátem se proto odehrají jinak,
  stejně jako dvě kariéry s jiným názvem. Párová měření mají identitu připnutou jen v testu.
- **Přehled v administraci** ukazuje i seznamy odehraných turnajů. V novém formátu je
  čte z jejich vlastních rozhodnutí, tedy z více záznamů než dnes.
- Druhá brzda dlouhých kariér, opakované ověřování minulých Finals při otevření, tím
  není vyřešená.
- Neověřeno: Windows, více než dvě celé sezóny, převod existující kariéry (záměrně chybí).
