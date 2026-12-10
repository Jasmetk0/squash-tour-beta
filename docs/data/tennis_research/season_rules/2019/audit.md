# 2019 — závěrečný audit a předávka
Kontrola 2026-12-06. PROZKOUMÁNO (s otevřenými mezerami). 20 oblastí v open.md, 20 modulů před auditem, 21 po přidání tohoto souboru.

## Kontrola uložených tabulek
Programově načtené Markdown řádky z HEAD 2c5eac335ed26b2b7615476a116c972eea3d4f55:
| Kontrola | Výsledek |
|---|---|
| ATP main DA+Q+WC+SE, oba krajní případy | 10/10 |
| Challenger main ATP DA+ITF DA+WC+Q+SE | 6/6 |
| Q DA+WC=Q, postupy×2^kol=Q, počet seedů podle režimu | 7/7 |
| ATP seed sloty jedinečné, rozsah a počet | 3/3 |
| Exhibit M cíle ATP500 | 13/13 |
| Challenger 48 singles payout součty | 10/10 |
| Bonus pool počet a součet | 12/12, 8400000/10500000 USD |
| ATP Finals skutečné odměny/body | 8/8, 6968000 USD, 3700 bodů, 12 RR výher |
| Next Gen skutečné odměny | 8/8, 1360000 USD, 12 RR výher |
| Inventura oblastí | 20/20 |
O: GS USO 104+16+8=128 a 119+9=128. ATP Finals max 1500/2871000, Next Gen max 429000, nominální fond1400000, rozdíl40000 proti 8 hráčům (unbeaten bonus a alternate sazba, nikoli důkaz skutečné platby). Ludwigshafen 56+8 BYE=64, 41 ATP/Alt+7 ITF+6 WC+2 Q=56. P1 nominální singles37640 + doubles10760=48400 vs deklarovaných46600 EUR. Výplata a mechanismus financování rozdílu1800 N. Matematická konzistence není důkaz pravdivosti všech vstupů; CI registru neověřuje historickou správnost sezonních pravidel.

## Klíčové časové a zdrojové hranice
- Challenger 48/56, Q4/2, kategorie 80/90/100/110/125; dubnová změna ITF rezerv z4/6 na5/7, P1 dokládá 7 v červenci, od26.8. bez rezerv. Nezaměňovat se zánikem ITF bodů za Q.
- ITF leden–červenec dva rankingy, malé ATP body jen M25, A5 31.7. změna předpisu, I3 operační ranking 5.8., seed 12.8., entry 26.8., přesná retroaktivita. ITF body souběžně do konce roku; R M25+H ITF Q 4/3. 
- 250 větší draw Q=5 v A2/A3, starší 5/10 R bez zpětného právního rozhodnutí.
- PR reference od posledního eventu, ATP Cup výjimka pro budoucí 2020; žádná edice 2019.
- Finals 8.3. RR games nedokončené zápasy, ne potvrzené pro Next Gen. Next Gen R cutoff 28/30.10., WC vs alternate playoff, třetí místo předpis vs realizace, finanční F5 retrospektiva odlišná od F2.
- GSB 2019 úplný předpis N, čtyři rozdílné deciding sets doloženy, WIM a USO eventové dokumenty. Masters clock povinný na každém kurtu od Q, 500/250 doporučený; A5 4.4. continuous play revize.
- Exhibit J 10 normativních 48 payout, P1 konkrétní 56 výjimka s běžnými sazbami, účetní rozdíl N. A5 §3.18 A–F textové znění, nikoli skutečné auditní výsledky.
- Laver Cup od 24.5. součást ATP kalendáře, bez ATP bodů. DC nová 18-team Finals, úplný konečný tie-break N.
## Analytická předávka (O)
Rozlišovat datovanou normu, vstupní/seed snapshot, rankingovou konverzi a eventový týden, druh rankingu a bodový award, rezervovanou kvótu od způsobu přijetí, nominální draw od bracketu, eventový payout od účetního ledgeru, odehraný vs dokončený zápas, týmové vs ranking body. Žádné rozhodnutí o squash implementaci. Další profil 2020: předcovidový plán, ATP Cup, ITF přechod, pozastavení a restart, freeze, best-of pravidla a jejich přesná časová účinnost, zvláštní finanční a entry režimy. 
