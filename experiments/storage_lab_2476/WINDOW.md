# Experiment 04 · Dvě uložení ve stejném týdnu a přesun do archivu

**28. 12. 2026 · HOLD** · Spuštěn model v JavaScriptu. Připravený pokus se skutečným L5 zatím nebylo možné spustit. Žádné zapojení do aplikace, změny pravidel viditelnosti ani nová data do uživatelského Save.

## Rozhodnutí, které test připravuje

Pro index z [etapy 3](HISTORY.md) nelze rozlišovat obsah jen pomocí čísla týdne nebo příznaku potvrzení edice. Klíč čtení musí zahrnout ověřený Run, ukazatel větve, sportovního vlastníka, přesnou revizi a její kořen. Výběr pro konkrétního volajícího dále závisí na pravidlech, oprávnění a zvoleném čase. Zápas zůstává jediným výsledkem i při přesunu detailu z aktivního okna do archivu. Přesun nesmí přičíst druhou výhru. Odlišný obsah pod stejným ID na běžném pokračování této zkoušky je chyba. U Restore, Fork a schválených historických oprav se musí vybrat a ověřit správná cesta zvlášť.

[Runtime L5](../../src/beta_engine/experiment_gen2/runtime_l5.py) mění při dílčím přijetí zápasů také poslední rozpracovaný slot. Při posunu týdne funkce `_close_events` respektuje stále otevřené edice, včetně přesahu do dalšího týdne. Proto nelze obecně odvodit aktuální umístění výhradně z data. [Dávkové čtení](../../src/beta_engine/experiment_gen2/history_lookup.py) hledá nejprve v okně. Pouhý úspěšný výsledek lookupu sám o sobě nedokazuje, že ID nemá v obou částech duplicitní výskyt.

## Ověřeno na syntetickém vzorku

Model [window.cjs](window.cjs) využívá počty dvou turnajů po šesti slotech z [PaddedPairCase](../../tests/support/gen2_native_qmain.py). Jde o účetní kontrolu evidovaných zápasů před aplikací publikační politiky a filtrů H2H. Identifikátory a otisky v syntetické sadě jsou náhradní hodnoty. Model jim nepřisuzuje žádnou kryptografickou autoritu.

| Uložená revize | Nové výsledky | Přesunuto | V okně | V archivu |
|---|---:|---:|---:|---:|
| W4 po druhém slotu | 16 | 0 | 16 | 0 |
| W4 po šestém slotu | 24 | 0 | 40 | 0 |
| W4 po potvrzení první edice | 0 | 0 | 40 | 0 |
| W4 po potvrzení druhé edice | 0 | 0 | 40 | 0 |
| W5 po přechodu | 0 | 40 | 0 | 40 |

- Nezávisle na této pětici prošlo 40 přidání po jediném zápasu a 40 jednotlivých přesunů. Jde o mezní situace modelu, zejména částečné přijetí v jednom slotu. Netvrdíme, že runtime provádí 40 fyzických přesunů.
- [Protokol](window.json) obsahuje 251 očekávaných odmítnutí. U všech 40 pozic se ověřilo vynechání, duplicita mezi archivem a oknem, změna ID, slotu, edice a otisku. Dalších 11 zkoušek zahrnuje starou revizi, týden, vlastníka, vadný vstup, neoprávněnou změnu či odebrání dříve přijaté položky, změnu umístění a zachování předchozího stavu po chybě. Pořadí řádků na vstupu je záměrně jiné než ve vzoru.
- V8 provedlo testovací funkci a nezávislou variantu se vstupem řazeným podle edic a s posunutým pořadím pozorování. Obojí dalo stejnou tabulku. Toto není měření latence, zápisů, atomické transakce ani uživatelské viditelnosti. Algoritmus staví při každé revizi celé mapy v čase a paměti O(n) pro n zápasů v kontrolovaném výřezu. Slouží jako kontrola pro budoucí přírůstkovou implementaci.

## Připraveno pro ověření na Gen II

[window_case.py](window_case.py) volá existující testovací kariéru z [gen2_case.py](gen2_case.py) s volitelným zachycením pěti kopií. Výchozí režim testu bloků kopie navíc nepořizuje.

1. V dočasném adresáři se vytvoří nativní kariéra se 128 hráči. Plán obsahuje ID, čísla slotů a edice z Tour před odehráním. Pro každou z pěti revizí se pořídí samostatná SQLite záloha z transakce s ověřeným HEAD. Původní běh vyžaduje na konci Replay od původního rootu bez kotvy.
2. Inspekce nad uzavřenou kopií kontroluje HEAD, přímého předchůdce, vlastníka, absenci Draft a přesný obsah souboru před a po čtení. Pro tuto konkrétní přímou větev musí jít o bezprostředního potomka. Při druhém otevření nesmí vzniknout skrytý Save.
3. První čtení prochází všechny uzavřené elementy i aktivní události a dohledá edici v rozpisu slotu. Druhé použije plán a `match_details` s přesnou uloženou pozicí. Kontrolují se i skutečné detaily rally, časové osy a výdrže. Obě cesty porovnají SHA-256 stejné serializace modelu zápasu. To není hash původní uložené události. Čtení sdílejí doménový model a dekodér.
4. Jen krátké evidence projdou lokální rourou do porovnávače. Vstup `--generated` je vyhrazený důvěryhodnému pomocnému procesu. Není to import cizího archivu. Výstupem jsou počty. Databáze, jednotlivé otisky a detaily se do repozitáře neukládají.

Z kořene experimentální větve v prostředí projektu s Node 20+ a připravenými vývojovými závislostmi Pythonu lze spustit každý krok samostatně.

```sh
node experiments/storage_lab_2476/window.cjs
PYTHONPATH=src python -m experiments.storage_lab_2476.window_case
```

Druhý příkaz je integrační pokus v dočasném adresáři, který vyžaduje místo i pro pět kopií a lokální testovací server. Oba příkazy zůstávají neověřené v cílovém prostředí Node a Python. Při nesouladu nejprve prověřit skutečnou hranici uzavření okna a vazby revizí. Nezahazovat duplicity ani neupravovat počty podle výstupu bez vysvětlení. Po průchodu ověřit totéž při dílčím Save uvnitř jediného fyzického slotu, v přesahující edici a s aktivní publikační politikou Vieweru.
