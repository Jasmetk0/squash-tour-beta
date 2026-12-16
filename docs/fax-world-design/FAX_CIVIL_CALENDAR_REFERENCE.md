# FAX — referenční denní kalendář (1–2100)

**Stav: autorský podklad světa, nikoli nová runtime mechanika.** Radim 11. 12. 2026 předal `Calendar Official(Full Calendar (1 - 2100)).csv` jako doplňující denní kalendář. Výslovně potvrdil, že engine nadále používá pouze weeky a přesně 61 týdnů v roce/sezoně. Tento dokument uchovává ověřený roční model a předběžnou pomůcku pro narození custom hráčů, nikoli kompletní specifikaci civilního kalendáře.

## Zdroj a kontrola

- CSV: 172 606 bajtů; SHA-256 `fe97bc92428f0e6ce26d6ddf3776c3944e0f2021bbc2af9313941981caebbe94`.
- Středník jako oddělovač, desetinná čárka, čteno jako Windows-1250. Některé původní znaky jsou již nahrazené otazníky.
- 2 100 souvislých ročních řádků (1–2100) a záhlaví. Každý řádek má 22 sloupců včetně prázdných polí. Obsahuje přesnou délku, reálnou délku, kumulativní teoretické a reálné dny, odchylku, první den roku a poznámky ke korekcím. **Neobsahuje tabulku měsíců, jednotlivých dní nebo definici převodu civilního data na YW.**
- Konstantní teoretická délka roku: 428,5646875 dne. Skutečné délky: 932 roků po 428 dnech, 1 167 roků po 429 dnech, jeden korekční rok 297 s 447 dny.
- Součet skutečných délek 899 986 dní; teoretický součet 899 985,84375 dne. Všechny reálné kumulativní součty a indexy začátku roku souhlasí s délkami roků. Číselný první den je index začátku modulo 7 (neděle = 0, pondělí = 1 … sobota = 6).
- Původní poznámky: V1 korekce každý sudý přestupný rok; V2 korekce +19 dní v roce 297 a zavedení každého 16. roku P od 303; další korekce u 689, 1067, 1433 a 1657. Přesná civilní definice jednotlivých korekčních dnů není v tomto CSV.

## Kompaktní přesná rekonstrukce ročních délek

Níže je odvozená reprezentace **skutečně evidovaných** délek pro roky 1–2100, porovnaná řádek po řádku s původním CSV bez rozdílů. Uchovává všechny roční délky i možnost rekonstruovat reálný kumulativní počet dní a den v týdnu, nikoli původní text všech buněk ani celý soubor. Neextrapolovat mimo rozsah zdroje.

```text
1 <= rok <= 296: 429 je-li rok sudý, jinak 428
rok == 297: 447
298 <= rok <= 2100:
  429 je-li rok sudý nebo rok mod 16 == 15
      nebo rok patří do {689, 1067, 1433, 1657}
  jinak 428
```

První den roku = 1 + součet skutečných délek všech předchozích roků. Kumulativní počet dní na konci roku = součet délek včetně daného roku. Číslo dne v týdnu = index prvního dne modulo 7. Kontrola příkladů:

| Rok | Skutečná délka | Začátek (index dne) | Konec (kumulativně) | První den |
| --- | ---: | ---: | ---: | --- |
| 297 | 447 | 126837 | 127283 | čtvrtek |
| 2000 | 429 | 856702 | 857130 | neděle |
| 2003 | 428 | 857988 | 858415 | pátek |
| 2015 | 429 | 863130 | 863558 | úterý |
| 2018 | 429 | 864416 | 864844 | neděle |
| 2025 | 428 | 867416 | 867843 | čtvrtek |
| 2026 | 429 | 867844 | 868272 | pátek |
| 2100 | 429 | 899558 | 899986 | úterý |

## Oddělení od času enginu

- Year Week 1–61, Season Week 1–61, SW1 = YW37, první sezona 2000/01.
- Pro YW 1–36 platí SW = YW + 25; pro YW 37–61 platí SW = YW − 36. Při YW 1–36 sezona začala v předchozím kalendářním roce.
- 61 sedmidenních úseků odpovídá 427 dnům. Civilní roky mají 428 nebo 429 dní (výjimka 297). Umístění dodatečných dní a jejich vztah k civilním týdnům zůstává otevřené; nezavádíme 62. week, neprodlužujeme rok enginu, neměníme délku sezony ani věkový model.
- Civilní kalendář je podklad pro autorské datum, historii a případné budoucí zobrazení; nevytváří požadavek na simulaci jednotlivých dní. Žádné datum nepřevádíme pomocí gregoriánského nebo ISO kalendáře.

## Pracovní převod narození custom hráčů

CSV samotný nestačí k jednoznačnému převodu datum → week. Ve starším návrhu Radima měl FAX 15 střídavě dlouhých měsíců (29/28 dní, dohromady 428 dní). Tento návrh není nově potvrzen předaným CSV. Pro orientační převod zkoušíme liché měsíce po 29, sudé po 28 dnech, sedmidenní bloky počítané od prvního dne roku: pořadí dne = součet předchozích měsíců + den v měsíci, YW = ceil(pořadí dne / 7). Případné vložené dny před datem, skutečné začátky civilních týdnů a mapování konce roku se tím neurčují.

| Hráč | Původní datum | Den roku v základním 428denním schématu | YW narození | SW narození | Aktivace v enginu v 15 letech |
| --- | --- | ---: | --- | --- | --- |
| Arebady Macky Jr. | 5. 5. 2000 | 119 | 17 (přímo zadáno v původní timeline) | 42, sezona 1999/00 | 2015 YW17 / SW42, sezona 2014/15 |
| Benjamin Paris | 11. 3. 2003 | 68 | 10 (předběžně odvozeno) | 35, sezona 2002/03 | předběžně 2018 YW10 / SW35, sezona 2017/18 |
| Olivier da Silva | 2. 8. 2003 | 202 | 29 (předběžně odvozeno) | 54, sezona 2002/03 | předběžně 2018 YW29 / SW54, sezona 2017/18 |

Arebadyho přímo zadaný YW17 souhlasí se základním pracovním převodem, ale samotná shoda nepotvrzuje veškerá civilní pravidla (rok 2000 je v CSV 429denní). Rok 2003 má 428 dní; u Benjamina a Oliviera přesto ponecháváme odvozené weeky jako předběžné, dokud nebude potvrzena struktura měsíců a způsob číslování weeků. Aktivaci odvozujeme z pracovního roku a YW narození podle dosavadního týdenního modelu, nikoli novým přepočtem data v jiném civilním roce. Přesné datum Turn Pro zůstává otevřené.

Viz [Custom Players](CUSTOM_PLAYERS.md) a [Arebadyho původní timeline](AREBADY_MACKY_JR_TIMELINE.md). Do runtime, Masteru, skutečných balíčků ani ostatních větví se nic nepřenáší.
