# Gen II: dlouhé FAX kariéry po sezónách a hustší uložení historie (24. 12. 2026)

**Stav HOLD.** Draft PR #2410, větev `claude/project-thread-4d5cx1-dense-archive`. Nic není mergnuté, nové přepínače jsou vypnuté.
Všechna čísla jsou naměřená, pokud u nich není výslovně slovo odhad.

## 1. Zátěž a nástroj

FAX v0.3, 1 040 hráčů, seed 2030001, 61 týdnů a 76 turnajů na sezónu, plán kariéry 25 sezón, formát přihlášek v2, RNG v2.
Zapnutá je kombinace C z #2399 (`COMBINATION` v `tools/measure_gen2_integration.py`). Kód: `9abf0938` a měřicí nástroj.

`tools/measure_gen2_long_career.py play` odehraje kariéru v jednom procesu a po každé sezóně uloží souhrn. `check` pak nad kopií
v nových procesech změří otevření s auditem, Restore na revizi před posledními Finals, nové otevření a pokračování do dalšího týdne.
Běh: [51472524375](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51472524375), `ubuntu-24.04`, Python 3.12.10, dva různé stroje.

## 2. Sezóna po sezóně

@@SEASONS@@

## 3. Otevření, audit, Restore a pokračování

@@CHECK@@

## 4. Úplný Replay pěti sezón

Samostatný proces, bez audit anchoru, zapnutý jen `COMPACT_HISTORY` a kompilovaný zapisovač, limit stromu 8 GiB:
2 902 z 2 902 revizí shodných, 8 977 s, špička stromu 3 370 MiB. Paměť po dvou sezónách téměř neroste:
3 138 MiB u revize 1 101 a 3 341 MiB na konci.

## 5. Co s délkou kariéry roste a proč

- **Databáze** přibývá rovnoměrně. Ve třísezónní kariéře tvoří 73 % zápasové sloty a 13 % sportovní týdny.
  Kvadratický růst formátu přihlášek v1 řeší #2392, ve formátu v2 jsem žádný další nenašel.
- **Přechody týdnů** se s každou sezónou zpomalovaly. `finals_admission_blocker` před každým přechodem a při každém zobrazení
  v Adminu znovu četl z archivu potvrzení všech minulých Finals. S `ARCHIVE_FACTS=1` je teď jedno načtení HEAD čte jednou.
  Profil šesti přechodů na začátku sezóny 2 a 4: rozdíl v této funkci byl 1,18 s, po opravě se počet dekódovaných záznamů
  mezi sezónami neliší. Tabulka v oddílu 2 je ještě bez opravy.
- **Ostatní příkazy** (33 příkazů na začátku sezóny 2 a 4) se liší jen počtem odehraných výměn, ne délkou historie.
- **Otevření a Restore** rostou s počtem sezón, viz oddíl 3. Tuto část řeší jiné vlákno.

### Změněná záruka opravy

S `ARCHIVE_FACTS=1` se potvrzení minulých Finals po načtení HEAD kontroluje jednou, ne před každým přechodem. Poškození,
které vznikne v archivu až za běhu, tak tato kontrola zjistí až při dalším načtení. Restore a nové otevření začínají znovu,
aktuální Finals se kontrolují vždy, Replay zapamatované odpovědi nepoužívá. Režim `verify` kontroluje pokaždé a při rozdílu skončí chybou.

## 6. Hustší uložení (`SQUASH_GEN2_DENSE_ARCHIVE=1`)

zlib vidí opakování jen v posledních 32 KiB. Týden přitom obsahuje čtyři úplné seznamy 1 040 hráčů (7,6 MB textu) a slot se
opakuje na mnohem větší vzdálenost. Vzorek z kariéry, podíl uloženého těla na textu a rychlost komprese:

| Záznam | zlib 6 (dnes) | rychlé xz (0) | husté xz | xz 6 |
|---|---:|---:|---:|---:|
| sportovní týden | 15,8 %, 53 MB/s | **3,9 %, 123 MB/s** | | 2,2 %, 4 MB/s |
| zápasový slot | 10,7 %, 86 MB/s | 9,6 %, 50 MB/s | **7,0 %, 8 MB/s** | 6,5 %, 4 MB/s |

Husté xz u slotů je změřené na menším vzorku. Tučné varianty se používají: týden rovnou při Save, ostatní texty od 64 KiB
na samostatném vlákně. Hotové tělo zapíše až další Save ve své transakci.

- Otisk je nad textem, takže se nemění žádný root, hlavička ani zápasová historie. Čtečky xz přijímaly už dřív.
- Před výměnou se tělo rozbalí a ověří proti otisku. Ukončený proces, chyba i rollback nechávají platné původní tělo.
- Existující kariéru přebalí `tools/compact_gen2_history.py`, dá se přerušit a pustit znovu.
- Cena: rozbalení xz je zhruba dvakrát pomalejší než zlib a vlákno zaměstná další jádro.

@@DENSE@@

## 7. Slepé uličky

- Vlastní hledání dlouhých shod před zlib (C++ prototyp): slot 9,2 %, týden 3,4 %. Oproti xz malý přínos a nový formát těla, zahozeno.
- xz přímo při Save i pro sloty: rychlé xz šetří jen desetinu, husté by Save zdrželo o vteřiny.
- Seznam hráčů ve slotu je z 90 až 99 % shodný s předchozím slotem. Úspora napříč záznamy by znamenala nový formát slotu
  nebo závislost jednoho těla na druhém. Nechávám jako návrh.

## 8. Omezení a doporučení

- Místní běh ve vývojovém stroji byl dvakrát násilně ukončen a navázal. Jednou zbyl provedený, ale neuložený příkaz a uložil se po obnově.
  Jeho časy nepoužívám, protože vedle něj běžely jiné úlohy.
- 25 sezón nebylo odehráno. Větší riziko než simulace je dnes doba otevření.
- Další krok s největším přínosem pro velikost i čtení: slot bez opakovaného seznamu hráčů a týden s jedním seznamem místo čtyř,
  jako verzovaný formát jen pro nové kariéry. To je změna uloženého formátu a potřebuje souhlas Radima.
