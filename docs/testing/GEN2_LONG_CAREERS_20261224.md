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

- **Databáze** přibývá rovnoměrně. Ve třísezónní kariéře (2 293 MiB těl záznamů) tvoří zápasové
  sloty 69 %, sportovní týdny 12 %, záznamy provedených příkazů 5 % a rozhodnutí o přihláškách 4 %.
  Kvadratický růst formátu přihlášek v1 řeší #2392, ve formátu v2 jsem žádný další nenašel.
- **Přechody týdnů** se s každou sezónou zpomalovaly. `finals_admission_blocker` před každým přechodem a při každém zobrazení
  v Adminu znovu četl a rozbaloval z archivu potvrzení všech minulých Finals, 21 MiB textu po třech sezónách.
  Teď se jen ptá ověřeného adresáře klíčů, zda potvrzení existuje (`has_receipt`, stejná úprava jako v #2407).
  Po třech sezónách trvá dotaz 4 ms místo 297 ms a čte 226 KiB, se stejnou odpovědí. Přepínač není potřeba.
  Tabulka v oddílu 2 je ještě bez této opravy.
- **Ostatní příkazy** (33 příkazů na začátku sezóny 2 a 4) se liší jen počtem odehraných výměn, ne délkou historie.
- **Otevření a Restore** rostou s počtem sezón, viz oddíl 3. Tuto část řeší jiné vlákno.

### Záruka

Obsah potvrzení minulých Finals se při této otázce už nedekóduje, jen se ověří adresář, který na něj ukazuje. Samotný záznam se
dál ověří při otevření, Restore, auditu a vždy, když se jeho obsah použije. První verze (`e3662eee`) si odpověď pamatovala
do dalšího načtení. Byla slabší a nic navíc nepřinesla, proto jsem ji odstranil.

## 6. Hustší uložení (`SQUASH_GEN2_DENSE_ARCHIVE=1`)

zlib vidí opakování jen v posledních 32 KiB. Týden přitom obsahuje čtyři úplné seznamy 1 040 hráčů (7,6 MB textu) a slot se
opakuje na mnohem větší vzdálenost. Vzorek z kariéry, podíl uloženého těla na textu a rychlost komprese:

| Záznam | zlib 6 (dnes) | rychlé xz (0) | husté xz | xz 6 |
|---|---:|---:|---:|---:|
| sportovní týden | 15,8 %, 53 MB/s | **3,9 %, 123 MB/s** | | 2,2 %, 4 MB/s |
| zápasový slot | 10,7 %, 86 MB/s | 9,6 %, 50 MB/s | **7,0 %, 8 MB/s** | 6,5 %, 4 MB/s |

Husté xz u slotů je změřené na menším vzorku. Tučné varianty se používají: týden rovnou při Save, ostatní texty od 64 KiB
na samostatném vlákně. Hotová těla se zapíšou hned po COMMIT některého dalšího Save v samostatné malé transakci.

- Otisk je nad textem, takže se nemění žádný root, hlavička ani zápasová historie. Čtečky xz přijímaly už dřív.
- Před výměnou se tělo rozbalí a ověří proti otisku. Ukončený proces, chyba i plný disk nechávají platné původní tělo
  a uložený Save neovlivní.
- Čekající texty jsou omezené na 4 kusy a 128 MiB. Co se nevejde, zůstane v zlib. Zavření kariéry rozdělané balení zahodí.
- Existující kariéru přebalí `tools/compact_gen2_history.py`, dá se přerušit a pustit znovu.
  Kariéru otevřenou jinde odmítne.
- Cena: rozbalení xz je zhruba dvakrát pomalejší než zlib a vlákno zaměstná další jádro.

@@DENSE@@

**Nezávislá revize** našla dvě chyby první verze: při téměř plném disku nebo odmítnutém vlákně mohl kvůli volitelnému balení
selhat jinak platný Save. Obě jsou opravené v `e9057b50` spolu s limitem paměti a rychlým zavřením. Nové testy projdou
skutečným Save a Restore a po odebrání kteréhokoli z obou míst v runtime selžou.

**Opravená verze na skutečné kariéře** (6 týdnů sezóny 2, oba běhy současně na stejném stroji): stejný HEAD root `32a3e242…`.
Bez přepínače 161,1 s, CPU 167 s, špička 1 587 MiB, přírůstek databáze 77 MiB. S přepínačem 161,5 s, CPU 231 s, 1 761 MiB, 55 MiB
(o 29 % méně). 71 těl vyměněno, 41 přeskočeno, žádná chyba. Zápis hotových těl zabral dohromady 0,23 s, nejdéle 0,03 s.

## 7. Slepé uličky

- Vlastní hledání dlouhých shod před zlib (C++ prototyp): slot 9,2 %, týden 3,4 %. Oproti xz malý přínos a nový formát těla, zahozeno.
- xz přímo při Save i pro sloty: rychlé xz šetří jen desetinu, husté by Save zdrželo o vteřiny.
- Seznam hráčů ve slotu je z většinou (odhadem přes 90 %) shodný s předchozím slotem. Úspora napříč záznamy by znamenala nový formát slotu
  nebo závislost jednoho těla na druhém. Nechávám jako návrh.

## 8. Omezení a doporučení

- Místní běh ve vývojovém stroji byl dvakrát násilně ukončen a navázal. Jednou zbyl provedený, ale neuložený příkaz a uložil se po obnově.
  Jeho časy nepoužívám, protože vedle něj běžely jiné úlohy.
- 25 sezón nebylo odehráno. Větší riziko než simulace je dnes doba otevření.
- Další krok s největším přínosem pro velikost i čtení: slot bez opakovaného seznamu hráčů a týden s jedním seznamem místo čtyř,
  jako verzovaný formát jen pro nové kariéry. To je změna uloženého formátu a potřebuje souhlas Radima.
