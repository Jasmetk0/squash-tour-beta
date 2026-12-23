# §11 · Schopnosti, potenciál, vývoj a hráčská AI

[Metodika](README.md) · [Rejstřík](chapter_index.md) · [Registr](source_registry.md) · [Generování](chapter_09.md) · [Profil](chapter_10.md)

**23. 12. 2026 · všech 784 evidovaných účinných řádků posouzeno na obou pinech.** Na obou pinech má sportovní záznam všech 57 oddělených atributů. Když jsem mezi Forehand a Drop Shot prohodil 0 a 200, po převodu dostal zápas v obou případech stejného hráče. Dalším samostatným problémem je zastavení růstu kalendářní cestou při dosažení potenciálu. Tyto nálezy lze vyhodnotit bez volby optimální rychlosti růstu.

| Ukazatel | B | C |
|---|---:|---:|
| N / E | 919 / 784 | 919 / 784 |
| Audit | 784 / 784 (100,0 %) | 784 / 784 (100,0 %) |
| IMPLEMENTED & VERIFIED | 64 / 784 (8,2 %) | 64 / 784 (8,2 %) |
| IMPLEMENTED | 161 | 161 |
| PARTIAL | 236 | 236 |
| INCORRECT | 17 | 17 |
| NOT IMPLEMENTED | 306 | 306 |
| UNDECIDED | 132 | 132 |
| SUPERSEDED | 3 | 3 |
| NOT YET AUDITED | 0 | 0 |

B `fa4cd02dc5227768f75b3d12d3501a40ded30a68`, C `ae7f73098186bfb709db4db2ce9c1b5c27e51ef3`. M je řádek [Masteru v90 B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1841-L2135) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/SQUASH_ENGINE_MASTER_VISION.md#L1841-L2135), shodný blob `d06f5a96c7dde3f322270f3f9d94c0ddfaeed15c`. Inventura zahrnuje celý přímý text §11, včetně tabulek, výjimek a pozdějších cílů. Jmenovatel patří k této inventuře. Přílohy a odkazované kapitoly mají vlastní rozsah. ID MA-11-0001 až MA-11-0919, dále 0920. Čísla uvnitř kapitoly zkracuji na čtyři číslice. Ve Verified je 57 samostatných hodnot a sedm úzce vymezených kontrol katalogu a výpočtu. Provozní shodu celé simulace z toho nelze odvodit.

## Pravidla čtení

- Závaznost podle uvedeného M včetně záhlaví seznamu. M1843 je rámec enginu, M1845, 1895, 1916, 1956, 2062 rozhodnutí v principu. Invarianty M1853, 1879, 1930, 1965, 2022. První verze zahrnuje výslovná minima katalogu, stavů, tréninku, AI a přípravy. Official default platí pro M1887–91, 1901–14, 1946–54, 2072 a 2074. Značka ~ je prozatímní, M2010 slabý směr, M2070, 2076 a 2130 silný. M1918 a individuální váhy jsou cílové, M2004 je verze 3+. Neurčené podrobnosti jsou oddělené od již rozhodnutého chování. Příklady v M1975–2132 nevytvářejí povinné matematické vzorce.
- [PAQ-043 až 053](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5951-L5964) vážou jádro na MA-10-0025 až 0028 a ruční zásahy na §7.4 a §9.3. PAQ-045/046 v49 upřesňují aktivní katalog a oddělují škálu od labelů. Zámek hodnoty není Locked Player. Velký zásah má nabídnout varování a alternativní dopočet s režimy podle PAQ-044. [v40](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L112) → [nové rozhodnutí](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1969) a M6445, páry 0327 ↔ 0330, 0328 ↔ 0331, 0329 ↔ 0332 zachovávají oba směry náhrady samostatné trénovatelnosti. Přímý tréninkový cíl baru zůstává otevřený.
- [PAQ-054 až 061](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5968-L5975), [PAQ-112 až 115](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6044-L6047), [PAQ-151 až 156](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6125-L6130) a M5806 rozlišují minimum od kalibrace. PAQ-051 a 115 vyjadřují jedinou volbu loadu. PAQ-053 vyžaduje čtyři osy a možnost adaptovat se i setrvat. PAQ-058 a v72 vyžadují víc než ukládání diagnóz. Časové pořadí viz §6.5 a PAQ-032, přechod na Tour §9.2, finanční vliv §19.2, tempo §17.8.3. Plný Viewer a hluboké editory nelze vyžadovat jako první vydání pouze z dlouhodobých cílů (M5878, 6090, 6183, 6409–26).
- [D01–D09](source_registry.md) mají přednost před staršími plány. D04 rozlišuje nový režim a staré kořeny. D05 vyžaduje nové kariéry přímo v Gen II. D06 počítá ve FAX 75 edic a Finals, W61 a 25 sezon, rozšířeně 50. D07 zachovává celou historii a Replay. D08 odděluje budoucí kalibraci talentu, stárnutí, vývoje a obměny od implementace. [Rozhodnutí z 22. 12.](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/docs/coordination/GEN2_COORDINATION_CHECKPOINT_2026_12_22.md#L197-L202) Žádný výsledek zde nemění tyto cíle.

## Inventura

Klíče vedou k důkazům níže. M označuje stav samotného rozhodnutí, Ø nepřiřazený důkaz nebo PR, ≠ nedostatečný podklad. Kombinované důkazy se čtou společně. B a C mají při této přesnosti stejné počty. Rozdíly cest a RNG jsou popsány samostatně. NOT YET AUDITED je neuzavřená práce.

### 11 · Rozsah a individuální AI

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-11-0001 | 1843 | Skryté schopnosti | PARTIAL | PARTIAL | K+D+H+G | Ø |
| MA-11-0002 | 1843 | Podpora vývoje schopností | PARTIAL | PARTIAL | K+D+H+G | Ø |
| MA-11-0003 | 1843 | Podpora formy | PARTIAL | PARTIAL | K+D+H+G | Ø |
| MA-11-0004 | 1843 | Podpora únavy | PARTIAL | PARTIAL | K+D+H+G | Ø |
| MA-11-0005 | 1843 | Podpora zdraví | PARTIAL | PARTIAL | K+D+H+G | Ø |
| MA-11-0006 | 1843 | Podpora stylu | PARTIAL | PARTIAL | K+D+H+G | Ø |
| MA-11-0007 | 1843 | Podpora gameplanu | PARTIAL | PARTIAL | K+D+H+G | Ø |
| MA-11-0008 | 1843 | Rozhodování hráče | PARTIAL | PARTIAL | K+D+H+G | Ø |
| MA-11-0009 | 1843 | Vrstvy nesloučit do jediného OVR | IMPLEMENTED | IMPLEMENTED | K+F+H | Ø |
| MA-11-0010 | 1843 | Verzovat váhy | PARTIAL | PARTIAL | K+D+G | Ø |
| MA-11-0011 | 1843 | Verzovat vzorce | PARTIAL | PARTIAL | K+D+G | Ø |
| MA-11-0012 | 1843 | Verzovat rychlost vývoje | PARTIAL | PARTIAL | K+D+G | Ø |
| MA-11-0013 | 1843 | Verzovat pravděpodobnosti | PARTIAL | PARTIAL | K+D+G | Ø |
| MA-11-0014 | 1843 | Verzovat chování AI | PARTIAL | PARTIAL | K+D+G | Ø |
| MA-11-0015 | 1843 | Verzovat budoucí taxonomii | PARTIAL | PARTIAL | R11CAT + K≠ | Ø |
| MA-11-0016 | 1843,1845 | První verze připouští jednoduché individuální rozdíly | PARTIAL | PARTIAL | G | Ø |
| MA-11-0017 | 1843 | Dlouhodobě podrobný model | PARTIAL | PARTIAL | R11CAT + Ø | Ø |
| MA-11-0018 | 1845 | Rozhodnutí v téže situaci podle vlastností | PARTIAL | PARTIAL | G+A | Ø |
| MA-11-0019 | 1845 | Podle stavu | PARTIAL | PARTIAL | G+A | Ø |
| MA-11-0020 | 1845 | Podle informací | PARTIAL | PARTIAL | G+A | Ø |
| MA-11-0021 | 1845 | Podle historie | PARTIAL | PARTIAL | G+A | Ø |
| MA-11-0022 | 1845 | Rozdílné osobnosti | PARTIAL | PARTIAL | G+A | Ø |
| MA-11-0023 | 1845 | Kalibrace inteligence | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0024 | 1845 | Kalibrace chování | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0025 | 1845 | Kalibrace pravděpodobností nad funkční simulací | UNDECIDED | UNDECIDED | M | Ø |

### 11.1 · Skutečný stav, větve a zásahy

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-11-0026 | 1849 | Každý hráč má v každém bodě aktuální schopnosti | PARTIAL | PARTIAL | K+D | Ø |
| MA-11-0027 | 1849 | Match Engine používá skutečné aktuální schopnosti | PARTIAL | PARTIAL | J | Ø |
| MA-11-0028 | 1849 | Nerozhoduje pouze jméno | IMPLEMENTED | IMPLEMENTED | J | Ø |
| MA-11-0029 | 1849 | Nerozhoduje pouze ranking | IMPLEMENTED | IMPLEMENTED | J | Ø |
| MA-11-0030 | 1849 | Nerozhoduje jedno souhrnné číslo | IMPLEMENTED | IMPLEMENTED | J | Ø |
| MA-11-0031 | 1851 | Schopnosti oddělené od formy | IMPLEMENTED | IMPLEMENTED | K+H | Ø |
| MA-11-0032 | 1851 | Únava jako samostatný stav | IMPLEMENTED | IMPLEMENTED | K+H | Ø |
| MA-11-0033 | 1851 | Zdraví jako samostatný stav | IMPLEMENTED | IMPLEMENTED | K+H | Ø |
| MA-11-0034 | 1851 | Vrstvy si vzájemně nepřepisují význam | PARTIAL | PARTIAL | J | Ø |
| MA-11-0035 | 1851 | Případné další krátkodobé stavy | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0036 | 1851 | Další dlouhodobé stavy | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0037 | 1853 | Od divergence různá hodnota atributu na různých větvích | PARTIAL | PARTIAL | R11BR + B≠ | P63 |
| MA-11-0038 | 1853 | Od divergence různé ostatní stavy | PARTIAL | PARTIAL | B+H | Ø |
| MA-11-0039 | 1853 | Zachovat player_id mezi větvemi | PARTIAL | PARTIAL | B+H | Ø |
| MA-11-0040 | 1853 | Ruční zásah nepřenést na jinou větev téhož týdne | PARTIAL | PARTIAL | B+H | Ø |
| MA-11-0041 | 1855,1857 | Nastavit podporovaný atribut od daného týdne | NOT IMPLEMENTED | NOT IMPLEMENTED | B | P63 |
| MA-11-0042 | 1857 | Dále pokračuje běžný vývoj z upravené hodnoty | NOT IMPLEMENTED | NOT IMPLEMENTED | R11BR + B≠ | P63 |
| MA-11-0043 | 1857 | Další simulační vlivy pokračují | NOT IMPLEMENTED | NOT IMPLEMENTED | R11BR + B≠ | P63 |
| MA-11-0044 | 1855,1858 | Uzamknout konkrétní hodnotu atributu | NOT IMPLEMENTED | NOT IMPLEMENTED | B | Ø |
| MA-11-0045 | 1855,1858 | Odemknout pole | NOT IMPLEMENTED | NOT IMPLEMENTED | B | Ø |
| MA-11-0046 | 1858 | Do odemčení držet hodnotu | NOT IMPLEMENTED | NOT IMPLEMENTED | R11BR + B≠ | Ø |
| MA-11-0047 | 1860 | Po zásahu přepočítat odvozené hodnoty | NOT IMPLEMENTED | NOT IMPLEMENTED | B | P63 |
| MA-11-0048 | 1860 | Přepočítat OVR platným modelem | NOT IMPLEMENTED | NOT IMPLEMENTED | B | P63 |
| MA-11-0049 | 1860 | Zaznamenat původ Manual | NOT IMPLEMENTED | NOT IMPLEMENTED | B | P63 |
| MA-11-0050 | 1860 | Změna simulované minulosti přes branch a regeneraci | PARTIAL | PARTIAL | B | P63 |
| MA-11-0051 | 1860 | Zámek atributu odlišný od Locked Player §9.3 | NOT IMPLEMENTED | NOT IMPLEMENTED | R11BR + B≠ | Ø |

### 11.1 · Katalog, uložení a použití

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-11-0052 | 1862,1873 | Samostatná interní škála 0–200 každého kanonického atributu | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | Ø |
| MA-11-0053 | 1862 | Z atributu přímo nevzniká label potenciálu | IMPLEMENTED | IMPLEMENTED | K+P | Ø |
| MA-11-0054 | 1864 | Šest skupin v katalogu | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | Ø |
| MA-11-0055 | 1864 | Přesně 57 atributů v katalogu | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | Ø |
| MA-11-0056 | 1866,1873 | Technical · Forehand samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0057 | 1866,1873 | Technical · Backhand samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0058 | 1866,1873 | Technical · Volley samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0059 | 1866,1873 | Technical · Drop Shot samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0060 | 1866,1873 | Technical · Lob samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0061 | 1866,1873 | Technical · Boast samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0062 | 1866,1873 | Technical · Precision samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0063 | 1866,1873 | Technical · Variability samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0064 | 1866,1873 | Technical · Power samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0065 | 1866,1873 | Technical · Control samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0066 | 1867,1873 | Move · Footwork samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0067 | 1867,1873 | Move · Range samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0068 | 1867,1873 | Move · Positioning samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0069 | 1867,1873 | Move · Efficiency samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0070 | 1867,1873 | Move · Balance samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0071 | 1867,1873 | Move · Explosiveness samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0072 | 1867,1873 | Move · Hustle samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0073 | 1867,1873 | Move · Court Dominance samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0074 | 1867,1873 | Move · Blocking samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0075 | 1868,1873 | Tactics · Anticipation samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0076 | 1868,1873 | Tactics · Shot Selection samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0077 | 1868,1873 | Tactics · Pace samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0078 | 1868,1873 | Tactics · Adaptability samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0079 | 1868,1873 | Tactics · Analysis samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0080 | 1868,1873 | Tactics · Offense samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0081 | 1868,1873 | Tactics · Defense samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0082 | 1868,1873 | Tactics · Listening samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0083 | 1868,1873 | Tactics · Vision samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0084 | 1869,1873 | Mental · Focus samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0085 | 1869,1873 | Mental · Composure samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0086 | 1869,1873 | Mental · Consistency samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0087 | 1869,1873 | Mental · Patience samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0088 | 1869,1873 | Mental · Aggressiveness samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0089 | 1869,1873 | Mental · Confidence samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0090 | 1869,1873 | Mental · Self Control samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0091 | 1869,1873 | Mental · Discipline samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0092 | 1869,1873 | Mental · Motivation samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0093 | 1869,1873 | Mental · Toughness samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0094 | 1870,1873 | Physical · Speed samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0095 | 1870,1873 | Physical · Stamina samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0096 | 1870,1873 | Physical · Endurance samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0097 | 1870,1873 | Physical · Strength samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0098 | 1870,1873 | Physical · Flexibility samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0099 | 1870,1873 | Physical · Reflexes samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0100 | 1870,1873 | Physical · Coordination samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0101 | 1870,1873 | Physical · Agility samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0102 | 1870,1873 | Physical · Durability samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0103 | 1871,1873 | Creativity · Improvisation samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0104 | 1871,1873 | Creativity · Risk Taking samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0105 | 1871,1873 | Creativity · Unpredictability samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0106 | 1871,1873 | Creativity · Flair samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0107 | 1871,1873 | Creativity · Winner samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0108 | 1871,1873 | Creativity · Deception samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0109 | 1871,1873 | Creativity · Trick shots samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0110 | 1871,1873 | Creativity · Racket skill samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0111 | 1871,1873 | Creativity · Spin samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0112 | 1871,1873 | Creativity · Touch samostatně v PlayerSportingRecord | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | P8 |
| MA-11-0113 | 1873,1877 | Používat jen situačně relevantní atributy | INCORRECT | INCORRECT | J | Ø |
| MA-11-0114 | 1873,1877 | Drop Shot bez konstantního vlivu mimo odpovídající situaci | INCORRECT | INCORRECT | J | Ø |
| MA-11-0115 | 1875 | Později zkoušet katalog se styly | PARTIAL | PARTIAL | R11CAT + Ø | Ø |
| MA-11-0116 | 1875 | Zkoušet katalog s gameplany | PARTIAL | PARTIAL | R11CAT + Ø | Ø |
| MA-11-0117 | 1875,1881 | Konečný katalog po pre-alpha včetně rozšíření či slučování | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0118 | 1875,1881 | Budoucí rozsah stupnice | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0119 | 1875,1881 | Definitivní názvy | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0120 | 1875,1881 | Seskupení | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0121 | 1875,1881 | Vazby mezi atributy | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0122 | 1875,1881 | Kontextové váhy | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0123 | 1875,1881 | Frekvence aktualizací | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0124 | 1875,1881 | Migrace verzí | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0125 | 1877 | Kategorie organizují obrazovku | PARTIAL | PARTIAL | R11CAT + K≠ | Ø |
| MA-11-0126 | 1877 | Organizují práci s daty | IMPLEMENTED | IMPLEMENTED | K | Ø |
| MA-11-0127 | 1877 | Nevytvářet ze skupiny dodatečnou souhrnnou schopnost | INCORRECT | INCORRECT | J | Ø |
| MA-11-0128 | 1877 | Nepoužívat skupinu jako jednotný vstup simulace | INCORRECT | INCORRECT | J | Ø |
| MA-11-0129 | 1877 | Využít samostatné aktuální stavy | PARTIAL | PARTIAL | J+F | Ø |
| MA-11-0130 | 1879 | Zachovat identitu atributového modelu zápasu | PARTIAL | PARTIAL | J+D | Ø |
| MA-11-0131 | 1879 | Jeho verzi | PARTIAL | PARTIAL | J+D | Ø |
| MA-11-0132 | 1879 | Identitu simulátoru | PARTIAL | PARTIAL | J+D | Ø |
| MA-11-0133 | 1879 | Jeho verzi | PARTIAL | PARTIAL | J+D | Ø |
| MA-11-0134 | 1879 | Neměnit zpětně průběh při úpravě katalogu | PARTIAL | PARTIAL | J+D | Ø |
| MA-11-0135 | 1879 | Neměnit průběh změnou vah | PARTIAL | PARTIAL | J+D | Ø |
| MA-11-0136 | 1879 | Nepřepsat význam starých hodnot | PARTIAL | PARTIAL | R11CAT + J≠ | Ø |

### 11.1 · Informační hranice v72

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-11-0137 | 1883 | Fakta AI jen známá v daném čase | PARTIAL | PARTIAL | A+G | Ø |
| MA-11-0138 | 1883 | Ostatní odhady z tehdejších signálů | PARTIAL | PARTIAL | A+G | Ø |
| MA-11-0139 | 1883 | Z vlastní zkušenosti | PARTIAL | PARTIAL | A+G | Ø |
| MA-11-0140 | 1883,2100 | Vlastní schopnosti jen odhadovat | PARTIAL | PARTIAL | A+G | Ø |
| MA-11-0141 | 1883,2100 | Soupeřovy schopnosti jen odhadovat | PARTIAL | PARTIAL | A+G | Ø |
| MA-11-0142 | 1883,2100 | Odhadovat příležitosti | PARTIAL | PARTIAL | A+G | Ø |
| MA-11-0143 | 1883 | Vlastní potenciál neznat jako fakt | PARTIAL | PARTIAL | R11AI + A≠ | Ø |
| MA-11-0144 | 1883 | Potenciál soupeře neznat jako fakt | PARTIAL | PARTIAL | R11AI + A≠ | Ø |
| MA-11-0145 | 1883 | Neznat budoucnost | PARTIAL | PARTIAL | R11AI + A≠ | Ø |
| MA-11-0146 | 1883 | Žádný obecný přístup k engine truth | PARTIAL | PARTIAL | R11AI + A≠ | Ø |
| MA-11-0147 | 1883 | Odhad smí být nepřesný | PARTIAL | PARTIAL | A+G | Ø |
| MA-11-0148 | 1883 | Odhad smí být chybný | PARTIAL | PARTIAL | A+G | Ø |
| MA-11-0149 | 1883 | Rozhodování z omezeného vnímání | PARTIAL | PARTIAL | A+G | Ø |
| MA-11-0150 | 1883 | Odhad smí být opožděný | PARTIAL | PARTIAL | R11AI + A≠ | Ø |
| MA-11-0151 | 1883,2100 | Match Engine pracuje se skutečným stavem obou stran | PARTIAL | PARTIAL | J+H | Ø |
| MA-11-0152 | 1883 | Velikost chyb | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0153 | 1883 | Jistota odhadu | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0154 | 1883 | Váhy signálů | UNDECIDED | UNDECIDED | M | Ø |

### 11.2 · Závazná škála Official a skutečný potenciál

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-11-0155 | 1887,1889 | Zobrazit úplné pořadí tříd L, S, A, B, C, D, E, F | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0156 | 1891 | Třída L v pořadí +, bez znaménka, − | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0157 | 1891 | Třída S v pořadí +, bez znaménka, − | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0158 | 1891 | Třída A v pořadí +, bez znaménka, − | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0159 | 1891 | Třída B v pořadí +, bez znaménka, − | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0160 | 1891 | Třída C v pořadí +, bez znaménka, − | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0161 | 1891 | Třída D v pořadí +, bez znaménka, − | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0162 | 1891 | Třída E v pořadí +, bez znaménka, − | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0163 | 1891 | Třída F v pořadí +, bez znaménka, − | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0164 | 1893 | Skrýt skutečný potenciál ve výchozím Vieweru | PARTIAL | PARTIAL | V | Ø |
| MA-11-0165 | 1895 | Bez jediného zaručeného vrcholu | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0166 | 1895 | Bez zaručeného budoucího OVR | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0167 | 1895,1897 | Naplnění závisí na průběhu kariéry | PARTIAL | PARTIAL | D | Ø |
| MA-11-0168 | 1895,1897 | Na příležitostech | PARTIAL | PARTIAL | D | Ø |
| MA-11-0169 | 1895,1897 | Naplnění závisí na tréninku | NOT IMPLEMENTED | NOT IMPLEMENTED | D+T+H | Ø |
| MA-11-0170 | 1895 | Vliv osobnosti | NOT IMPLEMENTED | NOT IMPLEMENTED | R11POT + D≠ | Ø |
| MA-11-0171 | 1895 | Další budoucí vlivy | NOT IMPLEMENTED | NOT IMPLEMENTED | R11POT + D≠ | Ø |
| MA-11-0172 | 1897 | Přidělit skutečný potenciál při vytvoření každého hráče | PARTIAL | PARTIAL | P | Ø |
| MA-11-0173 | 1897 | Běžný vývoj nemění původní talent | IMPLEMENTED | IMPLEMENTED | P+D | Ø |
| MA-11-0174 | 1897 | Ruční změna potenciálu v minulosti přes branch a regeneraci | NOT IMPLEMENTED | NOT IMPLEMENTED | R11BR + B≠ | Ø |
| MA-11-0175 | 1899 | Jeden celkový skrytý Potential OVR na hráče | PARTIAL | PARTIAL | P | Ø |
| MA-11-0176 | 1899 | Bez pevných potenciálových stropů dílčích atributů | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0177 | 1899,1914 | Měkký orientační strop rozvoje | INCORRECT | INCORRECT | D | Ø |
| MA-11-0178 | 1899 | Neinterpretovat jako očekávaný vrchol | PARTIAL | PARTIAL | R11POT + P≠ | Ø |

### 11.2 · Prozatímní číselník Official

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-11-0179 | 1901,1905,1914 | ~L+ → Potential OVR 194 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0180 | 1901,1905,1914 | ~L → Potential OVR 193 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0181 | 1901,1905,1914 | ~L− → Potential OVR 192 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0182 | 1901,1906,1914 | ~S+ → Potential OVR 191 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0183 | 1901,1906,1914 | ~S → Potential OVR 190 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0184 | 1901,1906,1914 | ~S− → Potential OVR 189 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0185 | 1901,1907,1914 | ~A+ → Potential OVR 188 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0186 | 1901,1907,1914 | ~A → Potential OVR 187 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0187 | 1901,1907,1914 | ~A− → Potential OVR 186 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0188 | 1901,1908,1914 | ~B+ → Potential OVR 185 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0189 | 1901,1908,1914 | ~B → Potential OVR 184 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0190 | 1901,1908,1914 | ~B− → Potential OVR 183 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0191 | 1901,1909,1914 | ~C+ → Potential OVR 182 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0192 | 1901,1909,1914 | ~C → Potential OVR 181 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0193 | 1901,1909,1914 | ~C− → Potential OVR 180 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0194 | 1901,1910,1914 | ~D+ → Potential OVR 179 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0195 | 1901,1910,1914 | ~D → Potential OVR 178 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0196 | 1901,1910,1914 | ~D− → Potential OVR 177 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0197 | 1901,1911,1914 | ~E+ → Potential OVR 176 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0198 | 1901,1911,1914 | ~E → Potential OVR 175 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0199 | 1901,1911,1914 | ~E− → Potential OVR 174 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0200 | 1901,1912,1914 | ~F+ → Potential OVR 173 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0201 | 1901,1912,1914 | ~F → Potential OVR 172 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0202 | 1901,1912,1914 | ~F− → Potential OVR 171 | NOT IMPLEMENTED | NOT IMPLEMENTED | P | Ø |
| MA-11-0203 | 1916 | Překročení Potential OVR je možné | PARTIAL | PARTIAL | D | Ø |
| MA-11-0204 | 1916 | Pouze výjimečné překročení | INCORRECT | INCORRECT | R11POT + D≠ | Ø |
| MA-11-0205 | 1916 | Nad potenciálem strmě klesá šance dalšího růstu | INCORRECT | INCORRECT | D | Ø |
| MA-11-0206 | 1916 | Bez dodatečné pevné hranice nad rámec škály | INCORRECT | INCORRECT | D | Ø |
| MA-11-0207 | 1916 | Nejvyšší možné aktuální OVR je 200 | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | Ø |
| MA-11-0208 | 1918 | Cílový Reveal OVR podle úrovně | NOT IMPLEMENTED | NOT IMPLEMENTED | R11POT + V≠ | Ø |
| MA-11-0209 | 1918 | Reveal atributů podle úrovně | NOT IMPLEMENTED | NOT IMPLEMENTED | R11POT + V≠ | Ø |
| MA-11-0210 | 1918 | Reveal skutečného potenciálu podle úrovně | NOT IMPLEMENTED | NOT IMPLEMENTED | R11POT + V≠ | Ø |
| MA-11-0211 | 1920 | Křivka přiblížení k potenciálu | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0212 | 1920 | Křivka nad potenciálem | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0213 | 1920 | Četnost překročení | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0214 | 1920 | Distribuce labelů | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0215 | 1920 | Granularita uvnitř labelu | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0216 | 1920 | Pokročilý vliv na konkrétní atributy | UNDECIDED | UNDECIDED | M | Ø |

### 11.3 · OVR

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-11-0217 | 1924,1926 | OVR odvozené z aktuálních atributů kanonického záznamu | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | Ø |
| MA-11-0218 | 1924,1926 | Rozsah OVR 0–200 | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | Ø |
| MA-11-0219 | 1924,1926 | Normalizovaný vážený průměr, přípustné stejné váhy | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K | Ø |
| MA-11-0220 | 1924 | OVR není vlastní schopnost | IMPLEMENTED | IMPLEMENTED | K | Ø |
| MA-11-0221 | 1924,1926 | Výsledné OVR nevstupuje přímo do rozhodnutí zápasu | IMPLEMENTED | IMPLEMENTED | J | Ø |
| MA-11-0222 | 1928 | Společné váhy povoleny v první verzi, profil má verzi | PARTIAL | PARTIAL | K | Ø |
| MA-11-0223 | 1928 | Později váhy podle individuálních predispozic | NOT IMPLEMENTED | NOT IMPLEMENTED | K | Ø |
| MA-11-0224 | 1928 | Podle herního stylu | NOT IMPLEMENTED | NOT IMPLEMENTED | K | Ø |
| MA-11-0225 | 1928 | Podle role schopností | NOT IMPLEMENTED | NOT IMPLEMENTED | K | Ø |
| MA-11-0226 | 1928 | Různé OVR při stejných hodnotách dle vlastních předností | NOT IMPLEMENTED | NOT IMPLEMENTED | K | Ø |
| MA-11-0227 | 1930 | U historického OVR dohledat zdrojový stav | PARTIAL | PARTIAL | K+B | P58/P60 |
| MA-11-0228 | 1930 | Dohledat verzi hodnoticího modelu | PARTIAL | PARTIAL | R11CAT + K≠ | P60 |
| MA-11-0229 | 1930 | Změnou algoritmu nepřepsat historickou hodnotu | PARTIAL | PARTIAL | R11CAT + K≠ | P60 |
| MA-11-0230 | 1930 | Zpětný přepočet jen vědomým workflow změny minulosti | NOT IMPLEMENTED | NOT IMPLEMENTED | R11CAT + K≠ | P60 |
| MA-11-0231 | 1932 | Konkrétní první váhy | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0232 | 1932 | Přesný normalizační vzorec | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0233 | 1932 | Rozsah individualizace | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0234 | 1932 | Zaokrouhlení zobrazení | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0235 | 1932 | Vztah OVR k rolím | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0236 | 1932 | Vztah OVR ke stylům | UNDECIDED | UNDECIDED | M | Ø |

### 11.4 · Týdenní vývoj

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-11-0237 | 1936 | Jedno vyhodnocení schopností za týden | PARTIAL | PARTIAL | D | Ø |
| MA-11-0238 | 1936 | Během Week Transition §6.5 | PARTIAL | PARTIAL | D | Ø |
| MA-11-0239 | 1936 | Pouze stav do konce uzavřeného týdne | PARTIAL | PARTIAL | D | Ø |
| MA-11-0240 | 1936 | Pouze tehdy známá historie | PARTIAL | PARTIAL | D | Ø |
| MA-11-0241 | 1936 | Účinnost při otevření dalšího týdne | PARTIAL | PARTIAL | D | Ø |
| MA-11-0242 | 1936 | Hodnota může zůstat beze změny | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0243 | 1938 | Konečná Form před regresí ve výpočtu vývoje | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0244 | 1938 | Regrese až následně | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0245 | 1938 | Sharpness decay až následně | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0246 | 1938 | Obnova Fatigue až následně | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0247 | 1938 | Následné hojení | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0248 | 1940 | Bez povinného pevného peak_week | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0249 | 1940 | Dynamický průběh dovoluje plateau | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0250 | 1940 | Dovoluje nevyužitý potenciál | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0251 | 1940 | Více lokálních vrcholů | INCORRECT | INCORRECT | R11POT + D≠ | Ø |
| MA-11-0252 | 1940 | Návrat po poklesu | INCORRECT | INCORRECT | R11POT + D≠ | Ø |
| MA-11-0253 | 1942 | Jeden typ načasování při vzniku sportovního záznamu | IMPLEMENTED | IMPLEMENTED | P+D | Ø |
| MA-11-0254 | 1942 | Možnost Early Bloomer | IMPLEMENTED | IMPLEMENTED | P+D | Ø |
| MA-11-0255 | 1942 | Možnost Standard | IMPLEMENTED | IMPLEMENTED | P+D | Ø |
| MA-11-0256 | 1942 | Možnost Late Bloomer | IMPLEMENTED | IMPLEMENTED | P+D | Ø |
| MA-11-0257 | 1942 | Typ ovlivňuje růst | IMPLEMENTED | IMPLEMENTED | P+D | Ø |
| MA-11-0258 | 1942 | Typ ovlivňuje pokles | IMPLEMENTED | IMPLEMENTED | P+D | Ø |
| MA-11-0259 | 1942 | Typ se běžným vývojem nemění | IMPLEMENTED | IMPLEMENTED | P+D | Ø |
| MA-11-0260 | 1942 | Nezávislost typu na potenciálu | PARTIAL | PARTIAL | P | Ø |
| MA-11-0261 | 1942 | Early neimplikuje vyšší talent | PARTIAL | PARTIAL | P | Ø |
| MA-11-0262 | 1944 | Společná základní křivka | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0263 | 1944 | Posun Early asi −3 roky | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0264 | 1944 | Posun Late asi +3 roky | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0265 | 1944 | Bez pevného maxima schopností | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0266 | 1944 | Bez předepsaného maxima rankingu | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0267 | 1946,1950,1954 | ~Early Bloomer · podíl 16 % | PARTIAL | PARTIAL | R11POT + P≠ | P9 |
| MA-11-0268 | 1946,1950,1954 | ~Early Bloomer · střed 26 let | PARTIAL | PARTIAL | R11POT + P≠ | P9 |
| MA-11-0269 | 1946,1950,1954 | ~Early Bloomer · prime 24–28 let | PARTIAL | PARTIAL | R11POT + P≠ | P9 |
| MA-11-0270 | 1946,1951,1954 | ~Standard · podíl 68 % | PARTIAL | PARTIAL | R11POT + P≠ | P9 |
| MA-11-0271 | 1946,1951,1954 | ~Standard · střed 29 let | PARTIAL | PARTIAL | R11POT + P≠ | P9 |
| MA-11-0272 | 1946,1951,1954 | ~Standard · prime 27–31 let | PARTIAL | PARTIAL | R11POT + P≠ | P9 |
| MA-11-0273 | 1946,1952,1954 | ~Late Bloomer · podíl 16 % | PARTIAL | PARTIAL | R11POT + P≠ | P9 |
| MA-11-0274 | 1946,1952,1954 | ~Late Bloomer · střed 32 let | PARTIAL | PARTIAL | R11POT + P≠ | P9 |
| MA-11-0275 | 1946,1952,1954 | ~Late Bloomer · prime 30–34 let | PARTIAL | PARTIAL | R11POT + P≠ | P9 |
| MA-11-0276 | 1954 | Konkurence sama neposouvá biologickou křivku | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0277 | 1954 | Konkurence může měnit příležitosti | PARTIAL | PARTIAL | R11POT + Ø | Ø |
| MA-11-0278 | 1954 | Může měnit ranking | PARTIAL | PARTIAL | R11POT + Ø | Ø |
| MA-11-0279 | 1956 | Různý věkový účinek napříč schopnostmi | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0280 | 1956 | Fyzický pokles může nastat dřív | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0281 | 1956 | Technika se může udržet déle | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0282 | 1956 | Taktika se může udržet déle | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0283 | 1956 | Mentální schopnosti se mohou udržet déle | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0284 | 1956 | Přesné rozdělení atributů podle stárnutí | UNDECIDED | UNDECIDED | M | Ø |

### 11.4 · Experience, historie a solver

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-11-0285 | 1958 | Z historie odvozený dvousložkový profil Experience | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0286 | 1958 | Experience není atribut | NOT IMPLEMENTED | NOT IMPLEMENTED | R11EXP + T≠ | Ø |
| MA-11-0287 | 1958 | Není OVR | NOT IMPLEMENTED | NOT IMPLEMENTED | R11EXP + T≠ | Ø |
| MA-11-0288 | 1958 | Není omezený bar | NOT IMPLEMENTED | NOT IMPLEMENTED | R11EXP + T≠ | Ø |
| MA-11-0289 | 1960 | General Experience ze všech odehraných soutěžních zápasů | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0290 | 1961 | High-Pressure Experience z významných kol | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0291 | 1961 | Z finále | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0292 | 1961 | Z rozhodujících stavů | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0293 | 1961 | Z dalších tlakových situací | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0294 | 1963 | General celoživotně kumulativní | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0295 | 1963 | General bez pevného maxima | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0296 | 1963 | General neklesá | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0297 | 1963 | General má klesající mezní přínos | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0298 | 1963 | High-Pressure celoživotně kumulativní | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0299 | 1963 | High-Pressure bez pevného maxima | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0300 | 1963 | High-Pressure neklesá | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0301 | 1963 | High-Pressure má klesající mezní přínos | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0302 | 1965 | Historické ukládání měnících se hodnot | PARTIAL | PARTIAL | B+H | P60 |
| MA-11-0303 | 1965 | Admin v minulém týdnu ukáže tehdejší schopnosti | PARTIAL | PARTIAL | R11BR + B≠ | P60 |
| MA-11-0304 | 1965 | Admin v minulém týdnu ukáže tehdejší formu | PARTIAL | PARTIAL | R11BR + B≠ | P60 |
| MA-11-0305 | 1965 | Admin v minulém týdnu ukáže tehdejší únavu | PARTIAL | PARTIAL | R11BR + B≠ | P60 |
| MA-11-0306 | 1965 | Admin v minulém týdnu ukáže tehdejší zdraví | PARTIAL | PARTIAL | R11BR + B≠ | P60 |
| MA-11-0307 | 1965 | Admin v minulém týdnu ukáže tehdejší výšku | NOT IMPLEMENTED | NOT IMPLEMENTED | R11BR + B≠ | P60 |
| MA-11-0308 | 1965 | Admin v minulém týdnu ukáže tehdejší hmotnost | NOT IMPLEMENTED | NOT IMPLEMENTED | R11BR + B≠ | P60 |
| MA-11-0309 | 1965 | Admin v minulém týdnu ukáže tehdejší styl | PARTIAL | PARTIAL | R11BR + B≠ | P60 |
| MA-11-0310 | 1965 | Admin v minulém týdnu ukáže tehdejší další vrstvy | PARTIAL | PARTIAL | R11BR + B≠ | P60 |
| MA-11-0311 | 1965 | Admin bez dnešní náhrady | PARTIAL | PARTIAL | R11BR + B≠ | P60 |
| MA-11-0312 | 1965 | Admin bez tichého přepočtu novým modelem | PARTIAL | PARTIAL | R11BR + B≠ | P60 |
| MA-11-0313 | 1965 | Viewer v minulém týdnu ukáže tehdejší schopnosti | PARTIAL | PARTIAL | R11BR + B≠ | P60 |
| MA-11-0314 | 1965 | Viewer v minulém týdnu ukáže tehdejší formu | PARTIAL | PARTIAL | R11BR + B≠ | P60 |
| MA-11-0315 | 1965 | Viewer v minulém týdnu ukáže tehdejší únavu | PARTIAL | PARTIAL | R11BR + B≠ | P60 |
| MA-11-0316 | 1965 | Viewer v minulém týdnu ukáže tehdejší zdraví | PARTIAL | PARTIAL | R11BR + B≠ | P60 |
| MA-11-0317 | 1965 | Viewer v minulém týdnu ukáže tehdejší výšku | NOT IMPLEMENTED | NOT IMPLEMENTED | R11BR + B≠ | P60 |
| MA-11-0318 | 1965 | Viewer v minulém týdnu ukáže tehdejší hmotnost | NOT IMPLEMENTED | NOT IMPLEMENTED | R11BR + B≠ | P60 |
| MA-11-0319 | 1965 | Viewer v minulém týdnu ukáže tehdejší styl | PARTIAL | PARTIAL | R11BR + B≠ | P60 |
| MA-11-0320 | 1965 | Viewer v minulém týdnu ukáže tehdejší další vrstvy | PARTIAL | PARTIAL | R11BR + B≠ | P60 |
| MA-11-0321 | 1965 | Viewer bez dnešní náhrady | PARTIAL | PARTIAL | R11BR + B≠ | P60 |
| MA-11-0322 | 1965 | Viewer bez tichého přepočtu novým modelem | PARTIAL | PARTIAL | R11BR + B≠ | P60 |
| MA-11-0323 | 1967 | Alternativní dopočet historické cesty velké změny | NOT IMPLEMENTED | NOT IMPLEMENTED | B | Ø |
| MA-11-0324 | 1967 | Společná oranžová hranice extrému | NOT IMPLEMENTED | NOT IMPLEMENTED | B | Ø |
| MA-11-0325 | 1967 | Společný červený absolutní limit | NOT IMPLEMENTED | NOT IMPLEMENTED | B | Ø |
| MA-11-0326 | 1967 | Bez účelových oscilací pro zachování výsledků | NOT IMPLEMENTED | NOT IMPLEMENTED | R11BR + B≠ | Ø |
| MA-11-0327 | 112,1969,6445 | Explosive Stamina jako samostatně trénovatelná schopnost v40 | SUPERSEDED | SUPERSEDED | M | Ø |
| MA-11-0328 | 112,1969,6445 | Rally Stamina jako samostatně trénovatelná schopnost v40 | SUPERSEDED | SUPERSEDED | M | Ø |
| MA-11-0329 | 112,1969,6445 | Match Stamina jako samostatně trénovatelná schopnost v40 | SUPERSEDED | SUPERSEDED | M | Ø |
| MA-11-0330 | 1969,2018 | Explosive Stamina odvozená dynamicky místo původní samostatné schopnosti | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0331 | 1969,2018 | Rally Stamina odvozená dynamicky místo původní samostatné schopnosti | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0332 | 1969,2018 | Match Stamina odvozená dynamicky místo původní samostatné schopnosti | IMPLEMENTED | IMPLEMENTED | S | Ø |

### 11.4 · Trénink a otevřená kalibrace

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-11-0333 | 1971 | Jediná agregovaná volba General Training Load | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0334 | 1971 | Recovery | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0335 | 1971 | Light | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0336 | 1971 | Normal | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0337 | 1971 | Heavy | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0338 | 1971 | Omezená kapacita týdne sdílená se Study | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0339 | 1971 | Sdílení s Court Training | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0340 | 1971 | Obecný trénink fyzicky zatěžuje | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0341 | 1971 | Vyšší load může zlepšit vývoj | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0342 | 1971 | Zhoršit recovery | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0343 | 1971 | Zvýšit Fatigue | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0344 | 1971 | Zvýšit riziko přetížení | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0345 | 1971 | Zvýšit riziko zranění | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0346 | 1971 | AI bere vlastní odhad zdraví | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0347 | 1971 | Odhad únavy | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0348 | 1971 | Zápasové vytížení | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0349 | 1971 | Kalendář | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0350 | 1971 | Význam nejbližších soutěží | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0351 | 1971 | Admin přepíše konkrétní týden | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0352 | 1973 | Podrobný denní plán | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0353 | 1973 | Plán jednotek | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0354 | 1973 | Focus po atributech | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0355 | 1973 | Automatická periodizace | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0356 | 1973 | Burnout | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0357 | 1973 | Hluboký Admin editor | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0358 | 1973 | Číselné účinky loadu na vývoj | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0359 | 1973 | Na únavu | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0360 | 1973 | Na recovery | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0361 | 1973 | Na zranění | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0362 | 1975 | Přesný model vývoje | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0363 | 1975 | Růst | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0364 | 1975 | Plateau | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0365 | 1975 | Pokles | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0366 | 1975 | Návraty | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0367 | 1975 | Křivky skupin atributů | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0368 | 1975 | Váha potenciálu | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0369 | 1975 | Váha Experience | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0370 | 1975 | Váha tréninku | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0371 | 1975 | Váha vytížení | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0372 | 1975 | Váha zdraví | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0373 | 1975 | Váha osobnosti | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0374 | 1975 | Váha náhody | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0375 | 1975 | Třídění tlakových situací | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0376 | 1975 | Jejich váhy | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0377 | 1975 | Funkce přínosu Experience | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0378 | 1975 | Konkrétní účinky Experience | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0379 | 1975 | Mapování do tří fyzických barů | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0380 | 1975 | Mapování do krátké zátěže | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0381 | 1975 | Mapování do recovery | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0382 | 1975 | Samostatný tréninkový cíl některého baru | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0383 | 1975 | Trénink rozvíjí podkladové schopnosti | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |

### 11.5 · Form

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-11-0384 | 1979 | Forma oddělená od schopností | IMPLEMENTED | IMPLEMENTED | F+S | Ø |
| MA-11-0385 | 1979 | Stamina mimo OVR | IMPLEMENTED | IMPLEMENTED | F+S | Ø |
| MA-11-0386 | 1979 | Fatigue mimo OVR | IMPLEMENTED | IMPLEMENTED | F+S | Ø |
| MA-11-0387 | 1979 | Health mimo OVR | IMPLEMENTED | IMPLEMENTED | F+S | Ø |
| MA-11-0388 | 1979 | Stamina jako dynamický vstup zápasu | IMPLEMENTED | IMPLEMENTED | F+S | Ø |
| MA-11-0389 | 1979 | Fatigue jako samostatný vstup | IMPLEMENTED | IMPLEMENTED | F+S | Ø |
| MA-11-0390 | 1979 | Zdravotní stav jako skutečně vyhodnocovaný vstup | PARTIAL | PARTIAL | H | Ø |
| MA-11-0391 | 1981 | Jedna Form napříč Tour | IMPLEMENTED | IMPLEMENTED | F | Ø |
| MA-11-0392 | 1981 | Napříč kategoriemi | IMPLEMENTED | IMPLEMENTED | F | Ø |
| MA-11-0393 | 1981 | Soutěžemi | IMPLEMENTED | IMPLEMENTED | F | Ø |
| MA-11-0394 | 1981 | Soupeři | IMPLEMENTED | IMPLEMENTED | F | Ø |
| MA-11-0395 | 1981 | Kontext matchup | PARTIAL | PARTIAL | G | Ø |
| MA-11-0396 | 1981 | Kontext tlaku | PARTIAL | PARTIAL | G | Ø |
| MA-11-0397 | 1981 | Kontext gameplanu | PARTIAL | PARTIAL | G | Ø |
| MA-11-0398 | 1983 | Aktualizace po každém odehraném zápase | PARTIAL | PARTIAL | F | Ø |
| MA-11-0399 | 1983 | Účinek již v dalším utkání turnaje | PARTIAL | PARTIAL | F | Ø |
| MA-11-0400 | 1983 | Výkon vzhledem k soupeři a očekávání | IMPLEMENTED | IMPLEMENTED | F | Ø |
| MA-11-0401 | 1983 | Těsná prohra může zlepšit formu | IMPLEMENTED | IMPLEMENTED | F | Ø |
| MA-11-0402 | 1983 | Slabá výhra ji může zhoršit | IMPLEMENTED | IMPLEMENTED | F | Ø |
| MA-11-0403 | 1985 | Postupná týdenní regrese k individuální normě | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0404 | 1985 | Bez skokového resetu | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0405 | 1987 | Krátkodobé využití schopností | PARTIAL | PARTIAL | F | Ø |
| MA-11-0406 | 1987 | Forma sama nepřepisuje atributy | IMPLEMENTED | IMPLEMENTED | F+S | Ø |
| MA-11-0407 | 1987 | Nemění fyzickou kapacitu | IMPLEMENTED | IMPLEMENTED | F+S | Ø |
| MA-11-0408 | 1987 | Bez samostatného atributu Match Momentum | IMPLEMENTED | IMPLEMENTED | F+S | Ø |
| MA-11-0409 | 1987 | Bez samostatného bonusu Momentum | INCORRECT | INCORRECT | R11FORM (correction) | Ø |
| MA-11-0410 | 1987 | Zdánlivé momentum z kontextu hry | PARTIAL | PARTIAL | R11FORM + G≠ | Ø |
| MA-11-0411 | 1989 | Match Engine zná aktuální formu | IMPLEMENTED | IMPLEMENTED | F | Ø |
| MA-11-0412 | 1989 | Vlastní forma pouze z odhadu posledních výkonů | NOT IMPLEMENTED | NOT IMPLEMENTED | R11FORM + A≠ | Ø |
| MA-11-0413 | 1989 | Soupeřova ještě méně přesná | NOT IMPLEMENTED | NOT IMPLEMENTED | R11FORM + A≠ | Ø |
| MA-11-0414 | 1989 | Odhad z výsledků | PARTIAL | PARTIAL | R11FORM + A≠ | Ø |
| MA-11-0415 | 1989 | Z pozorování | PARTIAL | PARTIAL | R11FORM + A≠ | Ø |
| MA-11-0416 | 1989 | Další dostupné zdroje | PARTIAL | PARTIAL | R11FORM + A≠ | Ø |
| MA-11-0417 | 1989 | Bez skrytého přesného čísla | PARTIAL | PARTIAL | R11FORM + A≠ | Ø |
| MA-11-0418 | 1991,1993 | W/O před startem nemění formu | PARTIAL | PARTIAL | R11FORM + F≠ | Ø |
| MA-11-0419 | 1991,1993 | DQ před startem nemění formu | NOT IMPLEMENTED | NOT IMPLEMENTED | R11FORM + F≠ | Ø |
| MA-11-0420 | 1991,1994 | RET jen za odehraný výkon | PARTIAL | PARTIAL | F | Ø |
| MA-11-0421 | 1991,1994 | Bez automatického postihu za RET | PARTIAL | PARTIAL | F | Ø |
| MA-11-0422 | 1991,1994 | DQ po startu jen za odehraný výkon | NOT IMPLEMENTED | NOT IMPLEMENTED | R11FORM + F≠ | Ø |
| MA-11-0423 | 1991,1994 | Bez automatického postihu za DQ | NOT IMPLEMENTED | NOT IMPLEMENTED | R11FORM + F≠ | Ø |
| MA-11-0424 | 1995 | Váha neúplného výkonu podle množství dat | PARTIAL | PARTIAL | F | Ø |
| MA-11-0425 | 1996 | U Suspended odložit přepočet | NOT IMPLEMENTED | NOT IMPLEMENTED | R11FORM + F≠ | Ø |
| MA-11-0426 | 1996 | Po obnovení a dohrání započítat právě jednou | NOT IMPLEMENTED | NOT IMPLEMENTED | R11FORM + F≠ | Ø |
| MA-11-0427 | 1996 | Po ABN právě jednou | NOT IMPLEMENTED | NOT IMPLEMENTED | R11FORM + F≠ | Ø |
| MA-11-0428 | 1996 | Po No Contest právě jednou | NOT IMPLEMENTED | NOT IMPLEMENTED | R11FORM + F≠ | Ø |
| MA-11-0429 | 1996 | Vážit skutečnými daty | PARTIAL | PARTIAL | R11FORM + F≠ | Ø |

### 11.5 · Match Sharpness a psychika

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-11-0430 | 1998 | Samostatná dynamická rozehranost | IMPLEMENTED | IMPLEMENTED | F | Ø |
| MA-11-0431 | 1998 | Rozsah 0–100 % | IMPLEMENTED | IMPLEMENTED | F | Ø |
| MA-11-0432 | 1998 | Mimo atributy | IMPLEMENTED | IMPLEMENTED | F | Ø |
| MA-11-0433 | 1998 | Mimo OVR | IMPLEMENTED | IMPLEMENTED | F | Ø |
| MA-11-0434 | 1998 | Odlišná od Form | IMPLEMENTED | IMPLEMENTED | F | Ø |
| MA-11-0435 | 1998 | Odlišná od Fatigue | IMPLEMENTED | IMPLEMENTED | F | Ø |
| MA-11-0436 | 1998 | Odlišná od Health | IMPLEMENTED | IMPLEMENTED | F | Ø |
| MA-11-0437 | 2000 | Navýšení po soutěžním zápase | PARTIAL | PARTIAL | F | Ø |
| MA-11-0438 | 2000 | Podle délky | PARTIAL | PARTIAL | F | Ø |
| MA-11-0439 | 2000 | Podle intenzity | PARTIAL | PARTIAL | F | Ø |
| MA-11-0440 | 2000 | Pokles každý neaktivní týden | PARTIAL | PARTIAL | F+D | Ø |
| MA-11-0441 | 2000 | Bez automatického resetu | PARTIAL | PARTIAL | F+D | Ø |
| MA-11-0442 | 2002 | Vyšší rozehranost prospívá výkonu | IMPLEMENTED | IMPLEMENTED | F | Ø |
| MA-11-0443 | 2002 | Přetížení neobrací křivku | IMPLEMENTED | IMPLEMENTED | F | Ø |
| MA-11-0444 | 2002 | Vysoká rozehranost může souběžně existovat s vysokou únavou | IMPLEMENTED | IMPLEMENTED | F | Ø |
| MA-11-0445 | 2004 | V3+ nejsilnější dopad na začátku | NOT IMPLEMENTED | NOT IMPLEMENTED | F | Ø |
| MA-11-0446 | 2004 | V3+ částečné odeznění během hry | NOT IMPLEMENTED | NOT IMPLEMENTED | F | Ø |
| MA-11-0447 | 2004 | Kariérní zápis až po zápase | IMPLEMENTED | IMPLEMENTED | F | Ø |
| MA-11-0448 | 2004 | Podrobný průběh v zápase | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0449 | 2004 | Přesné ovlivněné složky | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0450 | 2006 | Samostatný Current Focus | NOT IMPLEMENTED | NOT IMPLEMENTED | L | Ø |
| MA-11-0451 | 2006 | Current Focus aktualizovat po každé rally | NOT IMPLEMENTED | NOT IMPLEMENTED | L | Ø |
| MA-11-0452 | 2006 | Current Focus rychleji podle rally | NOT IMPLEMENTED | NOT IMPLEMENTED | L | Ø |
| MA-11-0453 | 2008 | Current Focus znovu odvodit na začátku zápasu ze stavu | NOT IMPLEMENTED | NOT IMPLEMENTED | L | Ø |
| MA-11-0454 | 2008 | Current Focus z podkladových atributů | NOT IMPLEMENTED | NOT IMPLEMENTED | L | Ø |
| MA-11-0455 | 2008 | Current Focus bez přímého přenosu z minulého zápasu | NOT IMPLEMENTED | NOT IMPLEMENTED | R11MENT + L≠ | Ø |
| MA-11-0456 | 2008 | Current Focus jen nepřímý historický vliv | NOT IMPLEMENTED | NOT IMPLEMENTED | R11MENT + L≠ | Ø |
| MA-11-0457 | 2008 | Current Focus odlišit od dlouhodobého atributu | NOT IMPLEMENTED | NOT IMPLEMENTED | R11MENT + L≠ | Ø |
| MA-11-0458 | 2006 | Samostatný Current Confidence | NOT IMPLEMENTED | NOT IMPLEMENTED | L | Ø |
| MA-11-0459 | 2006 | Current Confidence aktualizovat po každé rally | NOT IMPLEMENTED | NOT IMPLEMENTED | L | Ø |
| MA-11-0460 | 2006 | Current Confidence pomaleji podle gamu a zápasu | NOT IMPLEMENTED | NOT IMPLEMENTED | L | Ø |
| MA-11-0461 | 2008 | Current Confidence znovu odvodit na začátku zápasu ze stavu | NOT IMPLEMENTED | NOT IMPLEMENTED | L | Ø |
| MA-11-0462 | 2008 | Current Confidence z podkladových atributů | NOT IMPLEMENTED | NOT IMPLEMENTED | L | Ø |
| MA-11-0463 | 2008 | Current Confidence bez přímého přenosu z minulého zápasu | NOT IMPLEMENTED | NOT IMPLEMENTED | R11MENT + L≠ | Ø |
| MA-11-0464 | 2008 | Current Confidence jen nepřímý historický vliv | NOT IMPLEMENTED | NOT IMPLEMENTED | R11MENT + L≠ | Ø |
| MA-11-0465 | 2008 | Current Confidence odlišit od dlouhodobého atributu | NOT IMPLEMENTED | NOT IMPLEMENTED | R11MENT + L≠ | Ø |
| MA-11-0466 | 2010 | ~Slabý směr skrytá Match-Day Baseline před zápasem | NOT IMPLEMENTED | NOT IMPLEMENTED | R11MENT + L≠ | Ø |
| MA-11-0467 | 2010 | ~Výkon se tvoří v rally ze soupeře, schopností, formy, stavu a rozhodování | PARTIAL | PARTIAL | G+S | Ø |

### 11.5 · Tři fyzické systémy

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-11-0468 | 2012 | Tři oddělené dynamické bary | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0469 | 2014 | Explosive pro krátké pohyby | PARTIAL | PARTIAL | R11RES + S≠ | Ø |
| MA-11-0470 | 2014 | Pro první krok | PARTIAL | PARTIAL | R11RES + S≠ | Ø |
| MA-11-0471 | 2014 | Pro dosažení míče | PARTIAL | PARTIAL | R11RES + S≠ | Ø |
| MA-11-0472 | 2014 | Pro opakované výpady | PARTIAL | PARTIAL | R11RES + S≠ | Ø |
| MA-11-0473 | 2015 | Rally pro udržení intenzity | PARTIAL | PARTIAL | R11RES + S≠ | Ø |
| MA-11-0474 | 2015 | Pro kvalitu během náročné rally | PARTIAL | PARTIAL | R11RES + S≠ | Ø |
| MA-11-0475 | 2016 | Match pro aerobní základ | PARTIAL | PARTIAL | S | Ø |
| MA-11-0476 | 2016 | Pro dlouhou výdrž | PARTIAL | PARTIAL | S | Ø |
| MA-11-0477 | 2016 | Pro recovery mezi rally | PARTIAL | PARTIAL | S | Ø |
| MA-11-0478 | 2016 | Pro kumulativní odolnost | PARTIAL | PARTIAL | S | Ø |
| MA-11-0479 | 2018 | Explosive kapacita podle atributů a stavu | PARTIAL | PARTIAL | S | Ø |
| MA-11-0480 | 2018 | Explosive naplnění z individuálních hodnot a stavu | PARTIAL | PARTIAL | S | Ø |
| MA-11-0481 | 2018 | Explosive obnova z atributů a stavu | PARTIAL | PARTIAL | S | Ø |
| MA-11-0482 | 2018 | Explosive vlastní čerpání | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0483 | 2018 | Explosive vlastní obnova | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0484 | 2018 | Rally kapacita podle atributů a stavu | PARTIAL | PARTIAL | S | Ø |
| MA-11-0485 | 2018 | Rally naplnění z individuálních hodnot a stavu | PARTIAL | PARTIAL | S | Ø |
| MA-11-0486 | 2018 | Rally obnova z atributů a stavu | PARTIAL | PARTIAL | S | Ø |
| MA-11-0487 | 2018 | Rally vlastní čerpání | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0488 | 2018 | Rally vlastní obnova | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0489 | 2018 | Match kapacita podle atributů a stavu | PARTIAL | PARTIAL | S | Ø |
| MA-11-0490 | 2018 | Match naplnění z individuálních hodnot a stavu | PARTIAL | PARTIAL | S | Ø |
| MA-11-0491 | 2018 | Match obnova z atributů a stavu | PARTIAL | PARTIAL | S | Ø |
| MA-11-0492 | 2018 | Match vlastní čerpání | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0493 | 2018 | Match vlastní obnova | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0494 | 2018 | Bez náhrady jediným průměrem | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0495 | 2018 | Recovery je proces | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0496 | 2018 | Vliv Match Stamina na obnovu | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0497 | 2018 | Vliv vlastností systému | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0498 | 2018 | Vliv doby odpočinku | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0499 | 2018 | Vliv dalšího fyzického stavu | PARTIAL | PARTIAL | S | Ø |
| MA-11-0500 | 2020 | Dlouhodobá Fatigue mimo bary | IMPLEMENTED | IMPLEMENTED | S+F | Ø |
| MA-11-0501 | 2020 | Vliv na vstup Explosive | IMPLEMENTED | IMPLEMENTED | S+F | Ø |
| MA-11-0502 | 2020 | Vliv na vstup Rally | IMPLEMENTED | IMPLEMENTED | S+F | Ø |
| MA-11-0503 | 2020 | Vliv na vstup Match | IMPLEMENTED | IMPLEMENTED | S+F | Ø |
| MA-11-0504 | 2020 | Health samostatně mimo stamina | IMPLEMENTED | IMPLEMENTED | S+F | Ø |
| MA-11-0505 | 2022 | Přenos fyzické rezervy mezi zápasy turnaje | INCORRECT | INCORRECT | S+F | Ø |
| MA-11-0506 | 2022 | Přenos rezervy mezi turnaji | INCORRECT | INCORRECT | S+F | Ø |
| MA-11-0507 | 2022 | Přenos rezervy přes týdny | INCORRECT | INCORRECT | S+F | Ø |
| MA-11-0508 | 2022 | Bez resetu rezervy novým zápasem | INCORRECT | INCORRECT | S+F | Ø |
| MA-11-0509 | 2022 | Přenos Fatigue mezi zápasy | PARTIAL | PARTIAL | F+D | Ø |
| MA-11-0510 | 2022 | Přes turnaje | PARTIAL | PARTIAL | F+D | Ø |
| MA-11-0511 | 2022 | Přes týdny | PARTIAL | PARTIAL | F+D | Ø |
| MA-11-0512 | 2022 | Bez resetu novým zápasem | PARTIAL | PARTIAL | F+D | Ø |
| MA-11-0513 | 2022 | Bez resetu novým turnajem | PARTIAL | PARTIAL | F+D | Ø |
| MA-11-0514 | 2022 | Bez resetu novým týdnem | PARTIAL | PARTIAL | F+D | Ø |
| MA-11-0515 | 2022 | Při nástupu zohlednit současné atributy | PARTIAL | PARTIAL | S | Ø |
| MA-11-0516 | 2022 | Fatigue | PARTIAL | PARTIAL | S | Ø |
| MA-11-0517 | 2022 | Zdraví | PARTIAL | PARTIAL | S | Ø |
| MA-11-0518 | 2022 | Předchozí zápasy | PARTIAL | PARTIAL | S | Ø |
| MA-11-0519 | 2022 | Cestování | PARTIAL | PARTIAL | S | Ø |
| MA-11-0520 | 2022 | Při nástupu zohlednit nesenou fyzickou rezervu | NOT IMPLEMENTED | NOT IMPLEMENTED | S | Ø |
| MA-11-0521 | 2022 | Skutečný čas odpočinku mezi zápasy | NOT IMPLEMENTED | NOT IMPLEMENTED | S | Ø |
| MA-11-0522 | 2024 | Explosive po každé rally | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0523 | 2024 | Rally Stamina po každé rally | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0524 | 2024 | Match Stamina po každé rally | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0525 | 2024 | Mezirally recovery podle uplynulého času | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0526 | 2024 | Match během aktivní hry prakticky bez obnovy | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0527 | 2024 | Drobná obnova Explosive v klidné části rozehrané rally | NOT IMPLEMENTED | NOT IMPLEMENTED | S | Ø |
| MA-11-0528 | 2024 | Přesný vznik mezer mezi rally | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0529 | 2024 | Délka běžné mezery | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0530 | 2026 | Asymetrická zátěž hráčů | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0531 | 2026 | Individuální zátěž po úsecích rally | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0532 | 2026 | Krátká exploze může být náročnější než dlouhá klidná hra | PARTIAL | PARTIAL | R11RES + S≠ | Ø |
| MA-11-0533 | 2026 | Vyšší náklady pod tlakem vůči kontrole T | IMPLEMENTED | IMPLEMENTED | R11RES + S≠ | Ø |
| MA-11-0534 | 2028 | Spojitý účinek | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0535 | 2028 | Nelineární účinek | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0536 | 2028 | Nízký postih při vysoké rezervě | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0537 | 2028 | Pozvolný ve středu | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0538 | 2028 | Strmější při vyčerpání | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0539 | 2028 | Nula sama neznamená prohru | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0540 | 2028 | Nízká Explosive zhorší start | PARTIAL | PARTIAL | R11RES + S≠ | Ø |
| MA-11-0541 | 2028 | Dosah | PARTIAL | PARTIAL | R11RES + S≠ | Ø |
| MA-11-0542 | 2028 | Návrat na T | PARTIAL | PARTIAL | R11RES + S≠ | Ø |
| MA-11-0543 | 2028 | Nízká Rally zhorší intenzitu | PARTIAL | PARTIAL | R11RES + S≠ | Ø |
| MA-11-0544 | 2028 | Přesnost | PARTIAL | PARTIAL | R11RES + S≠ | Ø |
| MA-11-0545 | 2028 | Nízká Match zhorší recovery | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0546 | 2028 | Nízká Match prohloubí kumulativní pokles | PARTIAL | PARTIAL | S | Ø |

### 11.5 · Health, souběh a lifecycle

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-11-0547 | 2030,2032 | Typ Injury | IMPLEMENTED | IMPLEMENTED | H | Ø |
| MA-11-0548 | 2032 | Konkrétní zasažená oblast | PARTIAL | PARTIAL | H | Ø |
| MA-11-0549 | 2032 | Profil omezení zranění | PARTIAL | PARTIAL | H | Ø |
| MA-11-0550 | 2030,2033 | Typ Illness | IMPLEMENTED | IMPLEMENTED | H | Ø |
| MA-11-0551 | 2033 | Celkový nebo typový profil nemoci | PARTIAL | PARTIAL | H | Ø |
| MA-11-0552 | 2035 | Souběh více samostatných záznamů | IMPLEMENTED | IMPLEMENTED | H | Ø |
| MA-11-0553 | 2035 | Bez sloučení do jednoho Health baru | IMPLEMENTED | IMPLEMENTED | H | Ø |
| MA-11-0554 | 2035 | Nezávislý simulovaný vývoj jednotlivých potíží | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0555 | 2035 | Nezávislé léčení | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0556 | 2037 | Severity v rozsahu 0–100 | IMPLEMENTED | IMPLEMENTED | H | Ø |
| MA-11-0557 | 2037 | 100 krajní závažnost | IMPLEMENTED | IMPLEMENTED | H | Ø |
| MA-11-0558 | 2037 | Nula označuje vyléčení | PARTIAL | PARTIAL | H | Ø |
| MA-11-0559 | 2037 | Vlastní profil omezení každého záznamu | PARTIAL | PARTIAL | H | Ø |
| MA-11-0560 | 2037 | Odlišný účinek stejné Severity podle typu | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0561 | 2039 | Kombinace účinků podle domén | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0562 | 2039 | Klesající mezní dopad | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0563 | 2039 | Bezpečná horní mez | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0564 | 2039 | Nepoužívat prostý součet procent | NOT IMPLEMENTED | NOT IMPLEMENTED | R11H + H≠ | Ø |
| MA-11-0565 | 2039 | Přesný skládací vzorec | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0566 | 2041,2043 | Samostatný At Risk | IMPLEMENTED | IMPLEMENTED | H | Ø |
| MA-11-0567 | 2043 | Latentní příznak ještě nepovažovat za aktivní problém | PARTIAL | PARTIAL | R11H + H≠ | Ø |
| MA-11-0568 | 2041,2044 | Active označuje trvající problém | IMPLEMENTED | IMPLEMENTED | H | Ø |
| MA-11-0569 | 2044 | Možnost zhoršení aktivního stavu | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0570 | 2041,2045 | Odlišit Recovering | IMPLEMENTED | IMPLEMENTED | H | Ø |
| MA-11-0571 | 2045 | Postupné léčení | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0572 | 2045 | Během léčení mohou trvat omezení výkonu | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0573 | 2041,2046 | Stav Recovered | IMPLEMENTED | IMPLEMENTED | H | Ø |
| MA-11-0574 | 2041,2046 | Uchovat zotavení v historii | IMPLEMENTED | IMPLEMENTED | H | Ø |
| MA-11-0575 | 2041,2046 | Ukončit akutní účinek | IMPLEMENTED | IMPLEMENTED | H | Ø |
| MA-11-0576 | 2046 | Recovered se Severity 0 | PARTIAL | PARTIAL | H | Ø |
| MA-11-0577 | 2041 | Simulovaný přechod At Risk → Active | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0578 | 2041 | Active → Recovering | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0579 | 2041 | Recovering → Recovered | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0580 | 2048 | Přímé odeznění At Risk po prevenci | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0581 | 2048 | Nevymýšlet přechodnou aktivní diagnózu | PARTIAL | PARTIAL | R11H + H≠ | Ø |
| MA-11-0582 | 2048 | Historicky zaznamenat opakování | PARTIAL | PARTIAL | H | Ø |
| MA-11-0583 | 2048 | Původní stopu nemazat | PARTIAL | PARTIAL | H | Ø |
| MA-11-0584 | 2050 | Nejisté rozmezí zotavení | PARTIAL | PARTIAL | H | Ø |
| MA-11-0585 | 2050 | Bez garantovaného data | PARTIAL | PARTIAL | H | Ø |
| MA-11-0586 | 2050 | Simulovat Severity postupně | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0587 | 2050 | Podle odpočinku | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0588 | 2050 | Podle zátěže | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0589 | 2050 | Léčby | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0590 | 2050 | Náhody | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0591 | 2050 | Dřívější zotavení | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0592 | 2050 | Pozdější zotavení | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0593 | 2050 | Možné zhoršení | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0594 | 2050 | AI bez jistého termínu | PARTIAL | PARTIAL | R11H + V≠ | Ø |
| MA-11-0595 | 2050 | Viewer bez jistého termínu | PARTIAL | PARTIAL | R11H + V≠ | Ø |
| MA-11-0596 | 2052 | Individuální náchylnost k Injury | PARTIAL | PARTIAL | H | Ø |
| MA-11-0597 | 2052 | Náchylnost k Illness | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0598 | 2052 | Rozlišení obou predispozic | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0599 | 2052 | Možná náchylnost podle typu | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0600 | 2052 | Podle oblasti | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0601 | 2052 | Individuální zotavení Injury | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0602 | 2052 | Individuální zotavení Illness | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0603 | 2052 | Oddělit predispozice od modifikátoru financí §19.2 | PARTIAL | PARTIAL | R11H + H≠ | Ø |

### 11.5 · Health Check a start

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-11-0604 | 2054 | Jeden kontextový Health Check pro vznik | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0605 | 2054 | Pro aktivaci | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0606 | 2054 | Pro zhoršení | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0607 | 2054 | Zohlednit uplynulou zátěž | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0608 | 2056 | Běžné události na hranici slotu | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0609 | 2057 | Zohlednit týdenní tréninkový load | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0610 | 2058 | Zachytit akutní Injury v rally | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0611 | 2058 | Zhoršení během rally | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0612 | 2060 | Riziko podle uplynulého času | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0613 | 2060 | Podle skutečné zátěže | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0614 | 2060 | Injury během zápasu | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0615 | 2060 | Při tréninku | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0616 | 2060 | Mezi sloty | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0617 | 2060 | Vznik Illness mezi sloty | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0618 | 2060 | Zhoršení Illness mezi sloty | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0619 | 2060,2066 | Neúčtovat tři plná rizika | NOT IMPLEMENTED | NOT IMPLEMENTED | R11H + H≠ | Ø |
| MA-11-0620 | 2062 | Nastoupit se zvládnutelným zraněním | PARTIAL | PARTIAL | H | Ø |
| MA-11-0621 | 2062 | Nastoupit s nemocí | PARTIAL | PARTIAL | H | Ø |
| MA-11-0622 | 2062 | Stav ovlivní výkon | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0623 | 2062 | Gameplan | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0624 | 2062 | Výdrž | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0625 | 2062 | Zhoršení | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0626 | 2062 | Možnost pozdějšího RET | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0627 | 2062 | Vliv důležitosti utkání na start | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0628 | 2062 | Osobnosti | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0629 | 2062 | Dalších okolností | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0630 | 2064 | Objektivní nezpůsobilost před zápasem vyvolá W/O | NOT IMPLEMENTED | NOT IMPLEMENTED | R11H + H≠ | Ø |
| MA-11-0631 | 2064 | Zákaz startu od FAX | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0632 | 2064 | Od turnajového lékaře | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0633 | 2064 | Od jiné oprávněné autority | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0634 | 2066 | Kontrola po každé rally | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0635 | 2066 | Účinek před další rally | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0636 | 2068 | Zdravotní volba pokračovat | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0637 | 2068 | Zvolit zdravotní přestávku | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0638 | 2068 | Zvolit RET | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0639 | 2068 | Po přestávce zkontrolovat stav | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0640 | 2068 | Ověřit účinek ošetření | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0641 | 2068 | Až pak AI rozhodne o pokračování | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0642 | 2068 | Případně o RET | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0643 | 2070 | ~Jedna obecná přestávka bez rozlišení původu a zavinění | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0644 | 2070 | ~Náhlé zhoršení nemoci dovolí pokračovat | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0645 | 2070 | ~Dovolí přestávku | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0646 | 2070 | ~Dovolí RET | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0647 | 2072 | Official limit tři minuty | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0648 | 2072 | Konfigurace pravidly soutěže | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0649 | 2072 | Obnova ošetřovaného po skutečnou dobu | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0650 | 2072 | Obnova soupeře po skutečnou dobu | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0651 | 2072 | Ošetření ovlivní Injury State | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0652 | 2072 | Bez bonusu k obnově stamina | NOT IMPLEMENTED | NOT IMPLEMENTED | R11H + H≠ | Ø |
| MA-11-0653 | 2072 | Bez automatického vyléčení dlouhé Injury | NOT IMPLEMENTED | NOT IMPLEMENTED | R11H + H≠ | Ø |
| MA-11-0654 | 2072 | Přesný zdravotní účinek ošetření | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0655 | 2074 | Nominální výchozí dvě minuty | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0656 | 2074 | Nastavení mezihry pravidlem zápasu | PARTIAL | PARTIAL | S | Ø |
| MA-11-0657 | 2074 | Explosive se obnovuje bez resetu | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0658 | 2074 | Rally se obnovuje bez resetu | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0659 | 2074 | Match se obnovuje bez resetu | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0660 | 2074 | Podle skutečného času a hráče | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-11-0661 | 2074 | Zranění bez resetu | PARTIAL | PARTIAL | R11H + S≠ | Ø |
| MA-11-0662 | 2074 | Fatigue bez resetu | PARTIAL | PARTIAL | R11H + S≠ | Ø |
| MA-11-0663 | 2076 | ~Odlišná délka podle připravenosti | NOT IMPLEMENTED | NOT IMPLEMENTED | S | Ø |
| MA-11-0664 | 2076 | ~Odchylka podle objektivních událostí | NOT IMPLEMENTED | NOT IMPLEMENTED | S | Ø |
| MA-11-0665 | 2076 | Taktické tempo mezi rally již v pre-alpha §17.8.3 | PARTIAL | PARTIAL | S | Ø |
| MA-11-0666 | 2076 | Chování po vypršení přestávky | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0667 | 2076 | Vynucení proti zdržování mezi gamy | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0668 | 2078 | Bez automatické sankce za start se zraněním | PARTIAL | PARTIAL | R11H + H≠ | Ø |
| MA-11-0669 | 2078 | Za start s nemocí | PARTIAL | PARTIAL | R11H + H≠ | Ø |
| MA-11-0670 | 2078 | Také při pozdějším zveřejnění | PARTIAL | PARTIAL | R11H + H≠ | Ø |
| MA-11-0671 | 2078 | Simulace sportovních následků startu | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0672 | 2078 | Zdravotních následků startu | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0673 | 2078 | Mimo základní model podvod | PARTIAL | PARTIAL | R11H + H≠ | Ø |
| MA-11-0674 | 2078 | Úmyslná absence úsilí | PARTIAL | PARTIAL | R11H + H≠ | Ø |
| MA-11-0675 | 2078 | Porušení bezpečnosti | PARTIAL | PARTIAL | R11H + H≠ | Ø |
| MA-11-0676 | 2078 | Manipulace sázek | PARTIAL | PARTIAL | R11H + H≠ | Ø |

### 11.5 · Znalost, prevence a návrat

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-11-0677 | 2080 | Interní zdravotní pravda v Adminu | PARTIAL | PARTIAL | H | Ø |
| MA-11-0678 | 2080 | Viewer jen tehdy veřejně známé informace | PARTIAL | PARTIAL | R11H + V≠ | Ø |
| MA-11-0679 | 2080 | Přípustná oficiální oznámení | NOT IMPLEMENTED | NOT IMPLEMENTED | R11H + V≠ | Ø |
| MA-11-0680 | 2080 | Přípustný odhad z veřejných signálů | NOT IMPLEMENTED | NOT IMPLEMENTED | R11H + V≠ | Ø |
| MA-11-0681 | 2080 | Možnost zatajení lehkého zranění | PARTIAL | PARTIAL | R11H + V≠ | Ø |
| MA-11-0682 | 2080 | Možnost zatajení nemoci | PARTIAL | PARTIAL | R11H + V≠ | Ø |
| MA-11-0683 | 2080 | Odhad nevydávat za jistotu | PARTIAL | PARTIAL | R11H + V≠ | Ø |
| MA-11-0684 | 2082 | AI nemá přímý přístup ke zdravotní pravdě | PARTIAL | PARTIAL | R11H + A≠ | Ø |
| MA-11-0685 | 2082 | Nedokonalé vnímání typu | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0686 | 2082 | Severity | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0687 | 2082 | Rizika | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0688 | 2082 | Možnost přehlédnutí | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0689 | 2082 | Možnost podcenění | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0690 | 2082 | Možnost odhalit At Risk zázemím | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0691 | 2082 | Mírný vliv Financial Level na odhalení | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0692 | 2082 | Mírný vliv na přesnost | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0693 | 2082 | Nezaručit odhalení | PARTIAL | PARTIAL | R11H + H≠ | Ø |
| MA-11-0694 | 2084 | Detekce nevynutí odpočinek | PARTIAL | PARTIAL | R11H + H≠ | Ø |
| MA-11-0695 | 2084 | Pouze abstraktní zázemí | PARTIAL | PARTIAL | R11H + H≠ | Ø |
| MA-11-0696 | 2084 | AI po odhalení zvažuje vnímanou závažnost | NOT IMPLEMENTED | NOT IMPLEMENTED | H+T | Ø |
| MA-11-0697 | 2084 | Osobnost | NOT IMPLEMENTED | NOT IMPLEMENTED | H+T | Ø |
| MA-11-0698 | 2084 | Důležitost soutěže | NOT IMPLEMENTED | NOT IMPLEMENTED | H+T | Ø |
| MA-11-0699 | 2084 | Kalendář | NOT IMPLEMENTED | NOT IMPLEMENTED | H+T | Ø |
| MA-11-0700 | 2084 | Může snížit trénink | NOT IMPLEMENTED | NOT IMPLEMENTED | H+T | Ø |
| MA-11-0701 | 2084 | Změnit přípravu | NOT IMPLEMENTED | NOT IMPLEMENTED | H+T | Ø |
| MA-11-0702 | 2084 | Vědomě riskovat | NOT IMPLEMENTED | NOT IMPLEMENTED | H+T | Ø |
| MA-11-0703 | 2084 | Prevence snižuje riziko aktivace | NOT IMPLEMENTED | NOT IMPLEMENTED | H+T | Ø |
| MA-11-0704 | 2084 | Podpoří recovery | NOT IMPLEMENTED | NOT IMPLEMENTED | H+T | Ø |
| MA-11-0705 | 2084 | Sníží development | NOT IMPLEMENTED | NOT IMPLEMENTED | H+T | Ø |
| MA-11-0706 | 2084 | Sníží Match Preparation | NOT IMPLEMENTED | NOT IMPLEMENTED | H+T | Ø |
| MA-11-0707 | 2086 | Podrobné kategorie přestávek | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0708 | 2086 | Původ zranění | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0709 | 2086 | Zavinění | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0710 | 2086 | Počet přestávek | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0711 | 2086 | Podrobná léčba | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0712 | 2086 | Další okrajová pravidla | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0713 | 2088,2035 | Taxonomie diagnóz | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0714 | 2088,2035 | Přesné profily omezení | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0715 | 2088,2060 | Pravděpodobnosti Health Checku | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0716 | 2088,2060 | Křivky kontrol | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0717 | 2088,2060 | Detekce | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0718 | 2088,2060 | Hojení | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0719 | 2088,2060 | Prahy startu | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0720 | 2088,2060 | Prahy RET | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0721 | 2088,2060 | Prahy W/O | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0722 | 2088,2060 | Nakažlivost | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0723 | 2088 | Vzorec Explosive | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0724 | 2088 | Vzorec Rally | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0725 | 2088 | Vzorec Match | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0726 | 2088 | Vzorec Focus | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0727 | 2088 | Vzorec Confidence | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0728 | 2088 | Mapování atributů | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0729 | 2088 | Čerpání | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0730 | 2088 | Recovery | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0731 | 2088 | Výpočet dlouhodobé únavy | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0732 | 2088 | Počáteční vstupy | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0733 | 2088 | Kalibrace odvození | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0734 | 2088 | Podrobný travel model nad §5.5 | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0735 | 2088,1985 | Škála Form | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0736 | 2088,1985 | Individuální normál | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0737 | 2088,1985 | Model očekávání | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0738 | 2088,1985 | Váha odehraných dat | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0739 | 2088,1985 | Rychlost regrese Form | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0740 | 2088 | Inicializace Sharpness | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0741 | 2088 | Přírůstky | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0742 | 2088 | Týdenní úbytek | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0743 | 2088 | Vliv cíleného tréninku | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0744 | 2088 | Výkonnostní křivka | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0745 | 2090 | Trvalé omezení po akutním zranění | PARTIAL | PARTIAL | H | Ø |
| MA-11-0746 | 2090 | Následek dohledatelný samostatně | PARTIAL | PARTIAL | H | Ø |
| MA-11-0747 | 2090,1897 | Zdraví mění možnost naplnit potenciál | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0748 | 2090 | Vyšší náchylnost k recidivě | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0749 | 2090 | Účinek typu na recidivu | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0750 | 2090 | Severity na recidivu | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0751 | 2090 | Historie na recidivu | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0752 | 2090 | Zdraví mění aktuální schopnosti | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0753 | 2090 | Oba následky současně | NOT IMPLEMENTED | NOT IMPLEMENTED | R11H + H≠ | Ø |
| MA-11-0754 | 2090 | Jen omezení | PARTIAL | PARTIAL | R11H + H≠ | Ø |
| MA-11-0755 | 2090 | Jen náchylnost | NOT IMPLEMENTED | NOT IMPLEMENTED | R11H + H≠ | Ø |
| MA-11-0756 | 2090 | Žádný následek | PARTIAL | PARTIAL | R11H + H≠ | Ø |
| MA-11-0757 | 2090 | Zdraví nemění vrozený potenciál běžnou simulací | IMPLEMENTED | IMPLEMENTED | D | Ø |
| MA-11-0758 | 2090 | Křivky následků | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0759 | 2090 | Síla | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0760 | 2090 | Trvání | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0761 | 2090 | Četnost | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0762 | 2090 | Prahy | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0763 | 2092 | V návratu použít odhad zdraví | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0764 | 2092 | Osobnost | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0765 | 2092 | Zkušenost | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0766 | 2092 | Dřívější předčasný návrat | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0767 | 2092 | Dřívější recidivu | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0768 | 2092 | Dopad zkušenosti na riziko | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0769 | 2092 | Volit zátěž | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0770 | 2092 | Odpočinek | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0771 | 2092 | Načasování návratu | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-11-0772 | 2092 | Zkušenost nemusí vždy vést k bezpečnější volbě | PARTIAL | PARTIAL | R11H + H≠ | Ø |
| MA-11-0773 | 2092 | Dobrovolné odhlášení pro únavu | PARTIAL | PARTIAL | R11H + H≠ | Ø |
| MA-11-0774 | 2092 | Pro recovery | PARTIAL | PARTIAL | R11H + H≠ | Ø |
| MA-11-0775 | 2092 | Pro změnu programu | PARTIAL | PARTIAL | R11H + H≠ | Ø |
| MA-11-0776 | 2092 | Pozdní odhlášení podle tehdejší policy | PARTIAL | PARTIAL | R11H + H≠ | Ø |
| MA-11-0777 | 2092 | Nabídka léčebných postupů | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0778 | 2092 | Ruční změna stavu v Adminu | IMPLEMENTED | IMPLEMENTED | H | Ø |
| MA-11-0779 | 2092 | Bez požadavku na podrobný lékařský management | IMPLEMENTED | IMPLEMENTED | R11H + H≠ | Ø |

### 11.6 · Styl, AI a úsilí

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-11-0780 | 2096 | Dlouhodobá změna herního stylu po vytvoření | NOT IMPLEMENTED | NOT IMPLEMENTED | G | Ø |
| MA-11-0781 | 2098 | Změna gameplanu uvnitř zápasu | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0782 | 2098 | Možnost chybné změny | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0783 | 2098 | Úspěch není zaručen | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0784 | 2098 | Vliv schopností | PARTIAL | PARTIAL | G | Ø |
| MA-11-0785 | 2098 | Inteligence | PARTIAL | PARTIAL | G | Ø |
| MA-11-0786 | 2098 | Dostupných informací | PARTIAL | PARTIAL | G | Ø |
| MA-11-0787 | 2098 | Fyzického stavu | PARTIAL | PARTIAL | G | Ø |
| MA-11-0788 | 2098 | Průběhu utkání | PARTIAL | PARTIAL | G | Ø |
| MA-11-0789 | 2100 | Bez automatické znalosti stavu soupeře | PARTIAL | PARTIAL | G | Ø |
| MA-11-0790 | 2100 | Odvození z předchozího pozorování | PARTIAL | PARTIAL | G | Ø |
| MA-11-0791 | 2100 | Z aktuálních signálů | PARTIAL | PARTIAL | G | Ø |
| MA-11-0792 | 2100 | Dalších přípustných informací | PARTIAL | PARTIAL | G | Ø |
| MA-11-0793 | 2100 | Vliv scoutingu na odhad | NOT IMPLEMENTED | NOT IMPLEMENTED | G | Ø |
| MA-11-0794 | 2100 | Veřejných výsledků | NOT IMPLEMENTED | NOT IMPLEMENTED | G | Ø |
| MA-11-0795 | 2100 | Historie H2H | NOT IMPLEMENTED | NOT IMPLEMENTED | G | Ø |
| MA-11-0796 | 2102 | Odhad s nejistotou | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0797 | 2102 | Možnost chyby | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0798 | 2102 | Plán vychází z odhadu | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0799 | 2104 | Odhad vlastní únavy s omezenou chybou | PARTIAL | PARTIAL | G | Ø |
| MA-11-0800 | 2104 | Bez přesného čísla | PARTIAL | PARTIAL | G | Ø |
| MA-11-0801 | 2104 | Odhad únavy soupeře z pohybu | NOT IMPLEMENTED | NOT IMPLEMENTED | R11EFF + G≠ | Ø |
| MA-11-0802 | 2104 | Z chyb | NOT IMPLEMENTED | NOT IMPLEMENTED | R11EFF + G≠ | Ø |
| MA-11-0803 | 2104 | Z průběhu rally | NOT IMPLEMENTED | NOT IMPLEMENTED | R11EFF + G≠ | Ø |
| MA-11-0804 | 2104 | Z predispozic | NOT IMPLEMENTED | NOT IMPLEMENTED | R11EFF + G≠ | Ø |
| MA-11-0805 | 2104 | Z ostatních signálů | NOT IMPLEMENTED | NOT IMPLEMENTED | R11EFF + G≠ | Ø |
| MA-11-0806 | 2104 | Opoždění | NOT IMPLEMENTED | NOT IMPLEMENTED | R11EFF + G≠ | Ø |
| MA-11-0807 | 2104 | Chybný odhad únavy | NOT IMPLEMENTED | NOT IMPLEMENTED | R11EFF + G≠ | Ø |
| MA-11-0808 | 2106 | Volba před rally | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0809 | 2106 | Pracovní conserve | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0810 | 2106 | Normal | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0811 | 2106 | Increased | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0812 | 2106 | Maximum | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0813 | 2106 | Změna uvnitř rally dle kontroly | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0814 | 2106 | Dle tlaku | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0815 | 2106 | Šetřit síly | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0816 | 2106 | Zvýšit úsilí pro převahu | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0817 | 2106 | Provedení může selhat | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0818 | 2106 | Stabilizace | PARTIAL | PARTIAL | R11EFF + G≠ | Ø |
| MA-11-0819 | 2106 | Riskovat rychlý konec | PARTIAL | PARTIAL | R11EFF + G≠ | Ø |
| MA-11-0820 | 2106 | Vzdát skoro nedosažitelný míč | NOT IMPLEMENTED | NOT IMPLEMENTED | R11EFF + G≠ | Ø |
| MA-11-0821 | 2106 | Reakce na vnímanou únavu soupeře | NOT IMPLEMENTED | NOT IMPLEMENTED | R11EFF + G≠ | Ø |
| MA-11-0822 | 2106 | Chybná volba úsilí | PARTIAL | PARTIAL | R11EFF + G≠ | Ø |
| MA-11-0823 | 2108 | Osa Risk | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0824 | 2108 | Tempo | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0825 | 2108 | Court Positioning | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0826 | 2108 | Variation | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0827 | 2108 | Čtyři osy současně | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0828 | 2108 | Vyvíjející se Natural Style Profile | PARTIAL | PARTIAL | G | Ø |
| MA-11-0829 | 2108 | Individuální Style Familiarity pro kombinace | PARTIAL | PARTIAL | G | Ø |
| MA-11-0830 | 2108 | Style Execution z relevantní podmnožiny 57 | INCORRECT | INCORRECT | G+J | Ø |
| MA-11-0831 | 2108 | Použít skutečný atribut Adaptability | INCORRECT | INCORRECT | G+J | Ø |
| MA-11-0832 | 2108 | Využít familiarity | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0833 | 2108 | Provést counter podle odhadu | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0834 | 2108 | Možnost zůstat u vlastní hry | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0835 | 2108 | Setrvat pro pozdější efekt | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0836 | 2108 | Setrvat kvůli nízké adaptabilitě | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0837 | 2108 | Chybné interpretaci | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0838 | 2108 | Uložit mechanismus | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0839 | 2108 | Horizont | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0840 | 2108 | Confidence | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0841 | 2108 | Práh přehodnocení | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0842 | 2108 | Přehodnotit při dosažení prahu | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0843 | 2108 | Bez automatické revize kvůli krátké nepřízni | IMPLEMENTED | IMPLEMENTED | G | Ø |
| MA-11-0844 | 2108 | Provedení podle fyzického stavu | PARTIAL | PARTIAL | G | Ø |
| MA-11-0845 | 2108 | Setrvání kvůli tvrdohlavosti | PARTIAL | PARTIAL | G | Ø |
| MA-11-0846 | 2108 | Provedení podle mentálních barů | NOT IMPLEMENTED | NOT IMPLEMENTED | G+T | Ø |
| MA-11-0847 | 2108 | Podle Match Preparation | NOT IMPLEMENTED | NOT IMPLEMENTED | G+T | Ø |

### 11.6 · Match Preparation, Forecast a výhled

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-11-0848 | 2110 | Samostatný dočasný stav | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0849 | 2110 | Vazba na plánovaný zápas | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0850 | 2110 | Vazba na nejbližší utkání | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0851 | 2110 | Jeden výsledný bar | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0852 | 2110 | Rozsah 0–100 % | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0853 | 2110 | Evidovat příspěvek Study | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0854 | 2110 | Odděleně Court Training | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0855 | 2112 | Studium zápasů | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0856 | 2112 | Statistik | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0857 | 2112 | Návyků | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0858 | 2112 | Dalších dostupných informací | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0859 | 2113 | Nácvik taktiky | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0860 | 2113 | Nácvik situací | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0861 | 2113 | Nácvik provedení | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0862 | 2115 | Různé náklady zdrojů | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0863 | 2115 | Study spotřebuje čas | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0864 | 2115 | Spotřebuje soustředění | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0865 | 2115 | Zanedbatelná přímá fyzická únava Study | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0866 | 2115 | Court Training čerpá běžnou kapacitu | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0867 | 2115 | Vytváří fyzickou zátěž | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0868 | 2115 | Malé riziko přetížení | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0869 | 2115 | Malé riziko zranění | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0870 | 2117 | Odlišný účinek stejného času podle schopností | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0871 | 2117 | Vliv proveditelnosti plánu | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0872 | 2117 | Studium samo nezajistí chybějící úder | NOT IMPLEMENTED | NOT IMPLEMENTED | R11PREP + T≠ | Ø |
| MA-11-0873 | 2119 | Obecná příprava bez známého soupeře | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0874 | 2119 | Cílit na jednoho pravděpodobného | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0875 | 2119 | Nést riziko jiného postupujícího | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0876 | 2119 | Bez požadavku na paralelní optimalizaci více soupeřů | NOT IMPLEMENTED | NOT IMPLEMENTED | R11PREP + T≠ | Ø |
| MA-11-0877 | 2121 | Uzavření po cílovém zápase | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0878 | 2121 | Historie studií | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0879 | 2121 | Historie zkušenosti | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0880 | 2121 | Usnadnění další přípravy na téhož soupeře | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0881 | 2121 | Zachovat vzájemné zápasy v historii | PARTIAL | PARTIAL | T+F | Ø |
| MA-11-0882 | 2121 | Žádný trvalý bonus původního baru | NOT IMPLEMENTED | NOT IMPLEMENTED | R11PREP + T≠ | Ø |
| MA-11-0883 | 2123,2125 | Okamžitý účinek na využití schopností | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0884 | 2123,2125 | Okamžitý účinek na gameplan | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0885 | 2123,2126 | Malý dlouhodobý příspěvek příslušným atributům | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0886 | 2123,2126 | Přes Weekly Player Development Update | NOT IMPLEMENTED | NOT IMPLEMENTED | T | Ø |
| MA-11-0887 | 2128 | Bez skoku podkladové schopnosti před zápasem | NOT IMPLEMENTED | NOT IMPLEMENTED | R11PREP + T≠ | Ø |
| MA-11-0888 | 2130,1883 | Bez přístupu AI k Absolute Forecastu | PARTIAL | PARTIAL | R11PREP + A≠ | Ø |
| MA-11-0889 | 2130,1883 | Bez přístupu k virtuálním budoucnostem | PARTIAL | PARTIAL | R11PREP + A≠ | Ø |
| MA-11-0890 | 2130,1883 | Bez přístupu ke skutečným pravděpodobnostem | PARTIAL | PARTIAL | R11PREP + A≠ | Ø |
| MA-11-0891 | 2130,1883 | ~Pozdější nezávislé hodnocení AI Adminem | NOT IMPLEMENTED | NOT IMPLEMENTED | R11PREP + A≠ | Ø |
| MA-11-0892 | 2130 | ~Omezené vstupy rozhodování | PARTIAL | PARTIAL | A+G | Ø |
| MA-11-0893 | 2130 | ~Vliv osobnosti | PARTIAL | PARTIAL | A+G | Ø |
| MA-11-0894 | 2130 | ~Inteligence | PARTIAL | PARTIAL | A+G | Ø |
| MA-11-0895 | 2130 | ~Zkušenosti | PARTIAL | PARTIAL | A+G | Ø |
| MA-11-0896 | 2130 | ~Vnímaného rizika | PARTIAL | PARTIAL | A+G | Ø |
| MA-11-0897 | 2130 | ~Scouting jako podklad rozhodnutí | NOT IMPLEMENTED | NOT IMPLEMENTED | G | Ø |
| MA-11-0898 | 2132 | Přesný scouting | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0899 | 2132 | Dostupnost záznamů | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0900 | 2132 | Kvalita záznamů | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0901 | 2132 | Paměť | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0902 | 2132 | Váha Study | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0903 | 2132 | Váha Court Training | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0904 | 2132 | Inicializace přípravy | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0905 | 2132 | Decay přípravy | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0906 | 2132 | Přesné náklady | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0907 | 2132 | Vztah k Sharpness | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0908 | 2132 | Usnadnění opakované přípravy | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0909 | 2132 | Abstraktní analytika | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0910 | 2132 | Číselná tvorba plánu | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0911 | 2132 | Změna plánu | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0912 | 2132 | Matematika úsilí | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0913 | 2132 | Rychlost adaptace | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0914 | 2132 | Šance správného odhadu | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0915 | 2132 | Jemnější taktika | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0916 | 2132 | Podrobné vzory úderů | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0917 | 2132 | Kalibrace vzorů | UNDECIDED | UNDECIDED | M | Ø |
| MA-11-0918 | 2132 | Vyloučené entity trenérů §1.4 | IMPLEMENTED | IMPLEMENTED | R11PREP + Ø | Ø |
| MA-11-0919 | 2132 | Vyloučené samostatné podpůrné týmy §1.4 | IMPLEMENTED | IMPLEMENTED | R11PREP + Ø | Ø |

## Důkazy a reprodukce

**Rozsah kontroly.** Linux, Python 3.12.16, Pydantic 2.14.2, pytest 9.2. Tytéž izolované výběry jako §10, bez zápisu do repozitáře. Na každém pinu proběhla samostatná syntetická kontrola K, J a D přímo přes produkční funkce. Další závěry jsou statické, převzaté nebo výslovně označené. Automatická kontrola zablokovala příkaz s prázdným výběrem testů, protože by spustil celý pytest. Nebyl proveden. Pozdější omezený seznam měl 24 konkrétních funkcí B, 25 C a limit 70 s na kopii. Výstup obsahoval jen čtyři tečky bez souhrnu. Samostatný pokus s doménovým výběrem skončil před sběrem kvůli chybějícímu zapisovatelnému dočasnému adresáři. Tyto pokusy nepočítám jako průkazné průchody. Žádné nové Actions, dlouhý FAX, desktopové UI ani ověřený plný Replay.

### K · Katalog a OVR

[ATTRIBUTE_GROUPS B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/attribute_catalog.py#L5-L86) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/attribute_catalog.py#L5-L86) → [PlayerSportingRecord.exact_catalog a ovr B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/sporting.py#L136-L190) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/sporting.py#L285-L340). Vlastní vstup podle [population B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/domain/test_calendar_sporting_week.py#L24-L57) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/domain/test_calendar_sporting_week.py#L24-L57), W61. Z M1866–71 jsem nezávisle načetl všech šest pojmenovaných skupin v pořadí a porovnal přesných 10 + 9 + 9 + 10 + 9 + 10 názvů. Pro každý z 57 klíčů jsem v jinak konstantním vektoru 100 zkusil jednotlivě −1, 0, 200, 201 přes model_validate. Na každém pinu 114 odmítnutí mimo meze a 114 přijetí hranic. Po model_dump_json → model_validate_json se shodovala všechna jména a hodnoty, včetně 56 nezměněných sousedů a samostatného čtení klíče.

OVR vždy odpovídalo zaokrouhlenému součtu dělenému 57. Konstantní vektory 0, 1, 199, 200 daly týž výsledek. Všechna čísla v uzavřeném intervalu nemohou při těchto stejných vahách vyprodukovat průměr mimo něj. To pokrývá výhradně 0052, 0054–0112, 0207, 0217–0219. Doplňkem je §10 U, po Admin adopci a Save opravdu čtyři záznamy po 57, přičemž initial_world nese sedm. Samostatná verze použité hodnoticí funkce a individuální váhy se z vlastnosti ovr ani z časového otisku hráče nedají rekonstruovat. Důkaz po výměně algoritmu chybí.

### J · Převod do zápasu

[continuation_projections B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_continuation_match.py#L114-L141) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_continuation_match.py#L114-L141) → [project_player a projected_engine_player B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/simulation_slots.py#L136-L260) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/simulation_slots.py#L136-L260) → [_base_strength B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/match_engine.py#L1869-L1890) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py#L1883-L1904). Sonda K se stejným ID, věkem 20, stylem balanced, archetypem all_court, stejnou politikou a formou. Forehand / Drop Shot 0 / 200 a 200 / 0 daly při všech ostatních 100 shodný celý objekt Player. Pouhá změna Drop Shot z 0 na 200 při Forehand 0 zvýšila technique ze 40 na 50 bez znalosti rally. Příčina je průměrování skupin do sedmi hodnot 1–99 ještě před výběrem situace. Kanonický vektor zůstane u projekce, ale samotnému hráči v Match Enginu se předají agregáty. Je to konkrétní rozpor s M1873 a 1877. Sonda neporovnávala vítěze. Další samostatná cesta s původními sedmi vstupy je doložena v §10 S včetně Save a Replay. V projekci jsou verze převodu, otisky a aktuální stavy, nikoli důkaz úplného verzování všech historických modelů.

### P · Potenciál a původ

[PotentialTier B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/initial_pool.py#L22-L30) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/initial_pool.py#L22-L30) používá S, A, B, C, D. [derive_bootstrap_record B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/sporting_bootstrap.py#L44-L74) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/sporting_bootstrap.py#L44-L74) přepočítává potential_ability poměrem 200/99, typ vybírá podle growth_curve. [Politika prospecta B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/prospect_sporting_profile.py#L25-L44) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/prospect_sporting_profile.py#L25-L44) a [materialize_prospect_sporting_profile B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/prospect_sporting_profile.py#L149-L190) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/prospect_sporting_profile.py#L149-L190) používají rozsah 110–190 s dolní mezí aktuálního OVR a pro načasování samostatný vstup a tři indexy. [Přijetí při narození B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_native_sporting_intake.py#L82-L106) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_native_sporting_intake.py#L82-L106) hlídá shodu potenciálu a typu. D neprovádí pozdější přepis talentu. Chybí úplná zobrazovací škála i převod konkrétních labelů na této cestě, pouhá shoda jednoho čísla s orientační tabulkou není převod. Rovnoměrný výběr indexu v jedné funkci není měřená distribuce celého Official Runu. Stav u prozatímní mapy nehodnotí správnost kalibrace.

### D · Dvě různé podmínky vývoje

[Náhled týdne B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_sporting_week_service.py#L48-L166) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_sporting_week_service.py#L48-L166) → [develop_and_recover B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_sporting_week.py#L135-L241) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_sporting_week.py#L135-L293) s kontrolou týdne a populace. Nejdříve se s posunem vývojového typu vyhodnotí věk a koncová forma. Roční expozice používá dělitel 10 000 × W. Pro Physical a Move platí dřívější pokles. Následuje regrese k vlastnímu normálu, pokles Sharpness při nulovém počtu a recovery únavy. Při official je nad hranicí retirementu hráč přeskočen. [Posuny a prahy B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/sporting.py#L57-L79) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/sporting.py#L204-L225) jsou −3/0/+3 s výchozími hranicemi 27, 30 a 34 let. Vliv historie je zprostředkován uloženým stavem. Nepotvrzuji všechny přesuny přes konec sezony, počet volání v každém režimu ani efekt dosud chybějícího tréninku.

**Vlastní hraniční sonda.** Čtyři hráči v population, 20 let, vše 100, forma i normál 80, potenciály 99/100/101/101, nula utkání, seed 3. Pouze v paměti expozice 10 000 a vliv formy 0 pro vynucení kroku při W1. Při W1 změněno 0/0/57/57 atributů, výsledné OVR 100/100/101/101 na B i C. Při W61 součet přírůstků 0/0/1/1 v původním režimu B i C, na C s logical-week.v2 0/0/2/1. Čísla slouží jako kontrola větve výpočtu, nejsou sportovní cíle. Podmínka růstu je striktně OVR menší než potenciál. Přeskočení meze v jednom kroku při jiných parametrech nevylučuji, ale z rovnosti nebo vyššího OVR další růst touto cestou nezačne.

Oproti tomu [původní týdenní výpočet B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/sporting.py#L236-L311) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/sporting.py#L486-L506) nebrzdí růst podle rozdílu od potenciálu. [Testy typu a měkkého stropu B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/domain/test_player_sporting_week_state.py#L181-L215) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/domain/test_player_sporting_week_state.py#L181-L215) míří na tuto jinou cestu. Hodnota 199 s potenciálem 80 a vynuceným krokem v testu nedokládá útlum v kalendářní simulaci. To je rozdíl mechanismu. Kolik mají hráči reálně vyrůst, zůstává otázkou D08.

**RNG.** B používá otisk checkpointu, C zachovává tuto větev při chybějícím režimu a přidává logical-week.v2. [Nový kořen](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_creation.py#L580-L602) a [CLI](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/internal.py#L159-L170) mají nový výchozí režim. V C se vstup pro týden odvodí z kalendáře, pozice, politiky a seedu, pak hráče a atributu. [Přechod s nově příchozími](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/domain/test_gen2_logical_week_population.py#L20-L101) a [návaznost větví](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_weekly_rng_lineage.py#L81-L100) jsou čtené testy. Sonda dokládá volbu obou režimů ve funkci, ne úplný Restore, Replay nebo Fork. [Noční zpráva](https://github.com/Jasmetk0/squash-tour-beta/blob/bb75d533845bf3863c2318c6d0d444701c3a9203/docs/coordination/GEN2_OVERNIGHT_RESULTS_2026_12_23.md#L17-L24) upozorňuje na odlišný výsledek způsobilosti, vyžaduje párovat stejné vstupy se starým i novým režimem.

### B a V · Větve a viditelnost

Klíč B v důkazech znamená kontrolu větví pro oba piny. [Editace poolu B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/initial_player_pool_service.py#L229-L298) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/initial_player_pool_service.py#L229-L298) mění přípravný registr. [Vstup B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/initial_pool.py#L181-L203) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/initial_pool.py#L181-L203) a [stav B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_sporting_checkpoint.py#L50-L92) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_sporting_checkpoint.py#L50-L92) spolu s D nenesou pokyn nastavit nebo uzamknout jeden kanonický atribut od určitého týdne. Ani úprava exhibice v §10 G nemá tuto funkci. Proto u těchto akcí a solveru chybí cesta od Adminu do týdenního výpočtu. Samostatná editace zdraví H přináší dílčí podporu větví. Není přímým důkazem izolace ručního zásahu do schopnosti.

V navazuje na [§10 U](chapter_10.md) a [§2](chapter_02.md). [Projekce seznamu B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/viewer_people_read_model.py#L159-L188) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/viewer_people_read_model.py#L249-L293) a skutečný DOM nad HTTP v §10 odhalily B OVR 155, C pomlčku. Potenciál nebyl v tomto výpisu odhalen ani na B. Výsledky seznamu a detailu neprokazují pokrytí všech exportů, přepínání Reveal, historických údajů a veřejných zdravotních signálů. [Saved profil B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_run_home.py#L367-L389) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_run_home.py#L367-L389) čte současný head. Stav každého pole v minulém týdnu po zásahu a změně modelu zůstává jednotlivě neověřený.

### F, S a L · Form, rozehranost, fyzický a mentální stav

**F.** [Vstup B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_match_state.py#L24-L61) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_match_state.py#L24-L61) a [advance_played_slot B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_match_state.py#L106-L156) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_match_state.py#L111-L161) hlídají hráče a průběžně přenášejí aktuální Form, Sharpness a dlouhodobou únavu. [derive_match_effect_values B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/simulation_slots.py#L355-L470) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/simulation_slots.py#L355-L470) odvozuje znaménko změny z podílu bodů proti očekávání, sílu podle odehraných rally, zátěž z času a individuální práce. Proto může být výkon poraženého nad očekáváním. Sharpness přidává nezáporný člen do změny a působí příznivě ve výpočtu síly J. Krátká zátěž se může zaokrouhlit na nulu. Nulový počet rally vede k chybě při volání výpočtu. Neprokazuje správné odklonění W/O, DQ, odložení a jediné zaúčtování po Suspended či ABN. [MatchContext B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/models.py#L16-L60) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/models.py#L16-L60) zná vlastní RET při startu setu. Zbývá prokázat správné napojení všech výsledkových stavů.

**S.** [Profil B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/stamina.py#L157-L210) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/stamina.py#L169-L222) určuje různé kapacity, náklady a obnovu, naplnění odvozuje z fatigue, health a travel modifierů. [Inicializace B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/stamina.py#L543-L565) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/stamina.py#L580-L610) a [změna B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/stamina.py#L605-L659) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/stamina.py#L642-L694) chrání jednotlivé meze. Během rally odečítají práci u všech tří systémů, proto klidný úsek neobnoví Explosive. Mimo rally využívají čas a podle verze i naplnění Match. [Individuální úseky B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/rallies.py#L177-L249) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/rallies.py#L177-L249) a [dopad B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/match_engine.py#L3317-L3341) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py#L3328-L3351) kombinují relativní deficity s exponentem 2,2 a omezeným postihem. Plynulý účinek v modelu nezaručuje zvláštní dopady na první krok či návrat na T.

V [navazujícím zápasu B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_continuation_match.py#L129-L181) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_continuation_match.py#L129-L181) jsou po dohrání pro další start přeneseny tři hodnoty F. Ani v týdenním D nejsou tři koncové rezervy. Při stejné únavě a jiných koncových rezervách je nový profil nedokáže rozlišit. Podpora modifikátoru sama nedokládá přenos reálné cesty a zdravotního záznamu. [Nominální pravidlo B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/timing.py#L40-L105) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/timing.py#L40-L105) umožňuje změnit 120 sekund. [Game break B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/match_engine.py#L1763-L1782) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py#L1777-L1795) a [validace B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/timeline.py#L112-L131) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/timeline.py#L116-L131) ztotožňují skutečný a nominální čas. Běžnou mezeru řeší [připravenost mezi rally B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/match_engine.py#L1627-L1680) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py#L1641-L1694). Ta nenahrazuje zdravotní přestávku.

**L.** [Stav po rally B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/rallies.py#L83-L101) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/rallies.py#L83-L101), F, S a [omezení gameplanu B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/gameplans.py#L164-L196) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/gameplans.py#L164-L196) neobsahují navazující pár dynamických mentálních barů. Confidence plánu a atributy K jsou jiné veličiny. Neověřené jsou přenos a budoucí výjimky, včetně slabého směru Match-Day Baseline.

### H · Zdravotní fakta a jejich účinek

[Admin čtení a potvrzení B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_player_health.py#L39-L126) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_player_health.py#L39-L126) → [inspect, preview, commit B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/admin_health_edit.py#L528-L605) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/admin_health_edit.py#L528-L605) → [záznamy B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/health.py#L18-L164) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/health.py#L18-L164). Samostatné typy a čtyři statusy, rozsah 0–100, pole domén, volitelná dvojice mezí zotavení, odkazy na recidivu stejného typu a následky po Recovered jsou uložitelná fakta. [Kalendář B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_health.py#L16-L33) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_health.py#L16-L33) výslovně vynucuje nulu u Recovered. Obecný validátor kontroluje data, stejnou kontrolu nuly v něm nevidím. At Risk patří mezi current records. Tím se ještě nerozhoduje účinek. [HiddenCareerTraits B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/models.py#L13-L24) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/models.py#L13-L24) má injury_proneness, nedává samostatnou dvojici predispozic a léčebných rychlostí.

[Nativní přechod B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_native_health_transition.py#L118-L197) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_native_health_transition.py#L118-L197) kopíruje dřívější profily, skutečné nově narozené přijme s prázdným záznamem. [Původní přenos B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/health.py#L213-L235) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/health.py#L213-L235) a [zápasová projekce B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/health.py#L39-L67) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/health.py#L39-L67) nedávají procesu léčby ani kombinování účinků simulovaný průběh. Projekce deklaruje numeric_effect_applied false. F nepřenáší účinek jednotlivých záznamů do vlastního zdravotního modifikátoru. [Přestávky B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/timeline.py#L173-L198) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/timeline.py#L173-L198) a omezený RET v MatchContext nenesou rozhodování po ošetření. Konkrétní zdravotní kontroly ve slotu, při tréninku i po rally, recidivu podle historie a reálný účinek prevence proto nelze získat z těchto vstupů. Přesné koeficienty jsou samostatná otevřená otázka.

[Editace a obnovení B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_calendar_health_edit.py#L116-L263) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_calendar_health_edit.py#L116-L263) popisuje dvě diagnózy, editaci větve, 409 cizího potvrzení, Save, návrat a restart. [Případ Severity 25 B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_calendar_knockout_health_flow.py#L41-L137) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_calendar_knockout_health_flow.py#L41-L137) výslovně očekává uložený popis bez číselného účinku a 409 před uložením. Čteno jako rozsah scénáře, bez přidělení Verified. Stav při konkrétní neschopnosti nastoupit, zveřejnění a pozdní odhlášení nelze odvodit z těchto chyb.

### A, G a T · Rozhodnutí, styl a příprava

**A.** [Vnímaná připravenost prospecta B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/turn_pro_model.py#L544-L635) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/turn_pro_model.py#L549-L640) při volbě příslušné politiky používá perceive_self, vlastnosti a readiness. Návaznost na §9.2 se týká rozhodnutí přejít na Tour. Není tím prokázána univerzální hranice vlastních a soupeřových znalostí včetně budoucnosti, zdraví a Forecastu.

**G.** [Profil a revize plánu B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/gameplans.py#L104-L196) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/gameplans.py#L104-L196), [materializace B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/gameplans.py#L312-L466) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/gameplans.py#L312-L466) a [strategie a odhad B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/gameplans.py#L471-L543) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/gameplans.py#L471-L543) tvoří čtyři osy ze stylu a ID, odhad přidává chybu a kombinuje předchozí pozorování. Counter, vlastní hra a odložený efekt mají samostatný význam. Familiarity využívá vzdálenost od vlastního profilu, adaptabilitu nahrazuje kombinace mental a consistency. Přesný katalogový Adaptability se samostatně nepřenese. [Přehodnocení B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/match_engine.py#L2029-L2122) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py#L2047-L2139) pracuje s prahy, očekávaným přínosem a mylným vyhodnocením. [Úsilí B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/match_engine.py#L2156-L2297) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py#L2174-L2314) zkresluje vlastní rezervu, odděluje přání od provedení a [změny uvnitř rally B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/match_engine.py#L2861-L2935) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py#L2876-L2949) reagují na tlak a kontrolu. Z tohoto omezeného modelu nelze vyvozovat paměť H2H, rozpoznávání soupeřovy únavy ani vývoj stylu přes sezony.

**T.** Vstup K, přechod D, stav F a plán G dohromady postrádají pravidelnou volbu loadu, společnou kapacitu, vazbu na konkrétního soupeře a historii obou zdrojů přípravy i dvě kumulativní složky Experience. G uvádí přípravu a paměť přímo mezi nepodporovanými součástmi. [Player Lab B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/player_test_lab_service.py#L620-L632) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/player_test_lab_service.py#L620-L632) má omezení i mimo Run. [Příprava dalšího zápasu](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_fork_staging.py#L316-L363) představuje sestavení vstupu pro přehrání. Výsledky utkání jsou v historii, chybí jejich použití pro přenos studie či zkušenosti. Na neexistující případ nepřenáším automaticky shodu se zákazem trvalého bonusu.

## Samostatné otevřené PR a noční důkazy

Odečet 23. 12. 2026, stav vztahu k uvedeným ID. Heady nejsou součástí hodnocení B a C.

- P8 [#2081](https://github.com/Jasmetk0/squash-tour-beta/pull/2081) `7fa19b9fcff512856b337bd57471959353283590`. NOT YET AUDITED pro 0056–0112. [Zdrojová definice](https://github.com/Jasmetk0/squash-tour-beta/blob/7fa19b9fcff512856b337bd57471959353283590/src/beta_engine/domain/player_packages.py#L125-L165) připouští hodnoty, ale u každé by bylo potřeba ověřit přenos do kariéry. [Omezený runtime](https://github.com/Jasmetk0/squash-tour-beta/blob/7fa19b9fcff512856b337bd57471959353283590/src/beta_engine/application/player_package_runtime.py#L208-L215) výslovně nepokrývá postup týdnů.
- P58 [#2058](https://github.com/Jasmetk0/squash-tour-beta/pull/2058) `a57380a0c41c9400fa876cd948ab770dd2e8fa00`. PARTIAL pro 0227, [Admin Saved hodnoty](https://github.com/Jasmetk0/squash-tour-beta/blob/a57380a0c41c9400fa876cd948ab770dd2e8fa00/src/beta_engine/application/saved_player_sporting_profile.py#L62-L86) bez průkazu historického modelu.
- P60 [#2060](https://github.com/Jasmetk0/squash-tour-beta/pull/2060) Draft `41da40f93676a70e12ff0b1f186842a47e2de003`. PARTIAL pro 0227 a 0302, ostatní přiřazené NOT YET AUDITED. [Dostupné Saved body](https://github.com/Jasmetk0/squash-tour-beta/blob/41da40f93676a70e12ff0b1f186842a47e2de003/src/beta_engine/application/saved_player_sporting_history.py#L31-L95) neprokazují úplnost každého týdne a každé vrstvy.
- P63 [#2063](https://github.com/Jasmetk0/squash-tour-beta/pull/2063) `2d808469d1a7e46a946cd10fdbcdc1ed824f290d`. PARTIAL pro 0041 a 0047–0050, ostatní přiřazené NOT YET AUDITED. [Set](https://github.com/Jasmetk0/squash-tour-beta/blob/2d808469d1a7e46a946cd10fdbcdc1ed824f290d/src/beta_engine/application/native_fork_player_attributes.py#L11-L75) na začátku týdne Forku eviduje Manual, změnu a OVR. Nedokládá dlouhodobý zámek ani přenos do všech dalších týdnů.
- P9 [#2386](https://github.com/Jasmetk0/squash-tour-beta/pull/2386) Draft `624afd21b16f9e49d8d7bb0d870b6df7a357800e`. NOT YET AUDITED pro 0267–0275. [Nález 8](https://github.com/Jasmetk0/squash-tour-beta/blob/624afd21b16f9e49d8d7bb0d870b6df7a357800e/docs/coordination/INDEPENDENT_ARCHITECTURE_AUDIT_2026_12_22.md#L256-L276) nad #2371 `84ddcd2d766e9634f12069e62759d7a99fd499e5` hlásí přibližně bod růstu za deset sezon. Rozdíl věkových mediánů startovní populace není měření kariérní trajektorie. Nejde o schválení nové křivky. [Meze auditu](https://github.com/Jasmetk0/squash-tour-beta/blob/624afd21b16f9e49d8d7bb0d870b6df7a357800e/docs/coordination/INDEPENDENT_ARCHITECTURE_AUDIT_2026_12_22.md#L629-L634) nezaručují taktiku, řízení sil, zdraví ani obrazovky.
- Kontext #2256 a #2258 v [§10](chapter_10.md) podléhá rozhodnutím registru. [N nad C](https://github.com/Jasmetk0/squash-tour-beta/blob/bb75d533845bf3863c2318c6d0d444701c3a9203/docs/coordination/GEN2_OVERNIGHT_RESULTS_2026_12_23.md#L64-L74) uvádí 1 040 hráčů, S0 a dvě odehrané sezony. Plný Replay byl přerušen při paměťovém limitu. Kontroly dvou sezon nejsou důkazem průběhu 25–50 sezon ani každého bodu §11.

## Kritické hodnocení

Vlastní úsudek. UX vychází z doložených cest a omezení, samostatný nový průchod obrazovkami §11 neproběhl.

| ID | ARCH | Admin | Viewer | Desítky sezon |
|---|---|---|---|---|
| 0001–0154 | Kanonické uložení je přesné, převod do zápasu ztrácí rozdíly. | Je třeba odlišit opravu vstupu, změnu ve větvi a zámek. | Skrytý stav vyžaduje kontrolu každé veřejné projekce. | Uchovat interpretaci katalogu i všech přepočtů po změně verze. |
| 0155–0383 | Dvě pravidla pro dosažený potenciál komplikují reprodukci. | Rozlišit původ hodnoty, odhad a skutečnost včetně použitého týdne. | Z průběhu OVR nelze publikovat talent ani budoucí maximum jako jistotu. | Sledovat kohorty při stejném W, seedu, verzi a složení populace. |
| 0384–0546 | Přenos Fatigue nenese tři nezávislé rezervy. | Užitečný je rozpad před a po utkání včetně času odpočinku. | Přítomnost logu sama neurčuje veřejnou viditelnost. | Hlídat návaznost i přes finále a konec sezony, množství dat roste s rally. |
| 0547–0779 | Zdravotní evidence má vyšší pokrytí než simulace jejích účinků. | Uložený nález může svádět k dojmu aktivního omezení. | Historické zveřejnění vyžaduje vlastní časový údaj. | Zachovat akutní epizody, recidivy i trvalé následky bez dvojího účtování. |
| 0780–0919 | Rozhodování v rally má odhad a historii plánu, chybí propojení s přípravou. | Důvod setrvání je cennější než pouhý výsledek rally. | Důvody AI mohou prozradit neveřejné signály. | Ukládat skutečně využité pozorování bez předvýpočtu každé dvojice hráčů. |

## Nálezy

- **FIND-11-001 · vysoká** — K, J, G. Záměna dvou dovedností mizí v agregaci. Dopad je strukturální i při perfektně vyladěných vahách. Potřebný důkaz je odlišná reakce v relevantní a shodná v irelevantní situaci.
- **FIND-11-002 · vysoká** — D, 0177 a 0205–0206. Kalendářní růst se na potenciálu zastaví, druhý výpočet růst nad ním podle odstupu netlumí. Frekvence průlomů není určena.
- **FIND-11-003 · vysoká** — F a S, 0505–0508. Načtení nového účastníka ztrácí koncové rezervy. Rozhodný případ jsou dvě utkání se shodnou Fatigue a rozdílným fyzickým koncem předchozí hry.
- **FIND-11-004 · vysoká** — H a L. Popis omezení v zápase nedokládá zdravotní účinek. Herní rozhodnutí nelze zaměnit za chybějící dynamickou psychiku.
- **FIND-11-005 · vysoká** — T a G. Volba strategie nemá sdílenou tréninkovou kapacitu ani oba zdroje konkrétní přípravy. Není doložen ani přenos zkušeností z minulých střetnutí.

## Návrhy k rozhodnutí

- **PROPOSAL-11-001.** U každé herní situace evidovat konkrétní využité atributy a verzi převodu. Usnadní se kontrola vlivu změny, zvětší se log. Stačí uložit klíč verzovaného pravidla a jeho vstupy?
- **PROPOSAL-11-002.** Oddělit kontrolu možností růstu pod, na a nad potenciálem od pozdějšího měření distribucí. Zpřesní příčinu odchylek, vyžaduje souběžnou údržbu historických politik. Které kariéry budou referenční pro budoucí kalibraci?
- **PROPOSAL-11-003.** Uložit čas poslední změny a tři fyzické rezervy do návazného stavu. Umožní odlišit krátký a dlouhý odpočinek, zvýší cenu rekonstrukce. Jak porovnat odvozenou obnovu s Replay na přelomu týdnů?
- **PROPOSAL-11-004.** V Adminu rozlišit zaznamenaný zdravotní fakt, využitý účinek a pozorování dostupné AI. Umožní vysvětlit rozhodnutí, ale přibude správa časových oprávnění. Které informace mají být zveřejnitelné po dodatečném oznámení?
- **PROPOSAL-11-005.** Sledovat týdenní kapacitu a oba zdroje přípravy odděleně od trvalé zkušenosti. Omezí dvojí započtení, vyžaduje pravidla při změně soupeře. Jaký díl cílené přípravy má přežít výměnu soupeře?

Návrhy nezavádějí změny produktu. Zbývajících 161 položek na každém pinu má stav NOT YET AUDITED.

## R11 · Reziduální audit I: katalog, historické stavy, potenciál a vývoj

**R11CAT.** K ověřil všech 57 nezávislých uložených hodnot ve skutečném modelu, nikoli jejich skutečné nezávislé situační využití; J stejný Match Engine Player z opačných Forehand/Drop Shot a konstantní bonus. D verzovaný weekly policy_id a J verzovaný převod a fingerprint jsou užitečné, ale ne obecná katalogová migrace. [PlayerSportingRecord B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/sporting.py#L136-L190) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/sporting.py#L285-L340) má přesně canonical tuple a ovr property, vyhodnotí právě funkci aktuálního kódu. Model_version hodnoticího algoritmu odděleně chybí, uložený raw stav je cenný základ, není důkaz že změna katalogu/zpětného zobrazení nemůže změnit dřívější význam či OVR. §7 historický solver absent, N pro jeho workflow. Katalogové groups organizují data, 57 samostatných vstupů do ordinary Admin editoru nemáme doložených (§9/10 sedm stock); Lab a gameplans existují (G/T), ale nejsou experimentem s plnou nezávislou 57 sadou, P pro dlouhodobý směr nikoli dokončení. Vlastní návrh: nezrychlovat/nekalibrovat detailní weight map před malým společným context→relevant attributes kontraktem; vědomě verzovat Match Input a OVR zvlášť.

**R11BR.** §7 úplné posouzení E317: konkrétní Save/Fork historická data fungují dílčím způsobem, explicitní ruční set-from-week/field lock canonical attribute a 3 režimy historického dopočtu nejsou implementovány. D model nese branch scope i immutable value a běžný vývoj, ale žádný příkaz hodnoty k týdnu, takže nevydávat za podporu dalšího developmentu po takovém zásahu. §10 G úprava samostatné exhibice/legacy sedm hodnot, §9 locked player není field lock po startu. 0303–22: Saved historie obsahuje raw sport records (K/D), zdravotní fakta (H), ordinary Admin/Viewer profil čte head (B/V a §10 U), přesná historie vybraného starého weeku v běžném UI není totéž co obnovení Saved checkpointu. §27 skutečný read model přiznává absence, C native exact Saved public subset, ne úplné historical profiles. P pro uložené vrstvy/ochranu absence, N pro nezadanou výšku/hmotnost (§10 R10CORE). Neprohlašuji, že aktuální hodnota skutečně unikla jako stará. Viewer full historical detail navíc není první PA scope; nesplněný dlouhodobý cíl neznamená blocker téže priority. 0326 N: bez solveru nelze potvrdit jeho zákaz účelových oscilací.

**R11AI.** B/C [perceive_self](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/turn_pro_perception.py#L140-L184) konkrétně bere 57 true attributes a vytváří bias, per-group/weekly chybu; potenciál ani budoucnost nejsou argument. G opponent observation s chybou a dřívějším signálem, §9 turn-pro hazard. C entry portfolio používá zveřejněné ranking/cutoffs a vlastní score, chybí univerzální accessible-information authority pro každou AI, včetně formy/potenciálu a opožděného zjištění; P ne potvrzený engine truth leak. Finanční Level je explicitně unknown. §22 samostatná budoucí simulace nemá plný Forecast, tedy nelze absenci Forecastu vydávat za jeho izolaci.

**R11POT · důležitý sportovní rozdíl.** [Native prospect B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/prospect_sporting_profile.py#L164-L190) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/prospect_sporting_profile.py#L164-L190) oba skutečně vybírají tři timing indexy rovnoměrným roll 0..2, tedy nominálně 1/3 každého, ne prozatímních Official 16/68/16. Opening bootstrap [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/sporting_bootstrap.py#L44-L74) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/sporting_bootstrap.py#L44-L74) odvozuje timing z různého legacy growth_curve. P v orientační tabulce, ne naměřená populace ani nový návrh závazné distribuce. Posuny ±3 skutečné, growth_end27, physical decline30, other34; to není samostatně modelovaný peak 26/29/32 ani přesné prime pásmo. Ranking a entry reagují na konkurenci (MA §15/18), ne biologická křivka, obecná soutěžní příležitost jen dílčí. **FIND-11-007 (statický, navazuje na D):** B/C calendar_sporting_week oba mají grows = age <= old.growth_end_age and player.ovr < player.potential_ovr, následně direction 1, 0 nebo −1 dle pevného věku ([C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_sporting_week.py#L209-L260), B totéž). Při výchozím monotónním věku a žádném externím zásahu skutečný pokles nezačne dříve než po ukončení kladné fáze; růst po poklesu a vícenásobné lokální vrcholy nejsou dosažitelné běžným weekly development. Form mění nezápornou rychlost, ne směr. D již doložil ostrou bránu na rovnosti/po překročení Potential OVR; eventuální overshoot posledního kroku není strmě klesající pravděpodobnost dalšího růstu. INCORRECT pro 0204/0251–52, nikoli tvrzení, že konkrétní kariéry nemají rankingový comeback. Potenciál není v modelu explicitní předpověď vrcholu, ale striktní gate se chová jinak než požadovaný měkký strop. Osobnost/trénink v weekly development přímo nevstupují, Reveal plný profile podle stupně chybí (B §10 U interní OVR public je jiný problém). Doporučení: dříve než ladit distribuci talentu a prime age, odsouhlasit skutečný společný nativní růstový model počáteční populace i intake (§9), umožnit jeden realistický případ decline→recovery bez umělého přepisu, testovat na malé syntetické sadě místo opakování sezony. D08 kalibrace je otevřená; žádná změna pravidel.

**R11EXP.** T a [K](#k--katalog-a-ovr) ukazují, že Experience není explicitní atribut ani bar, ale chybí požadovaný dvousložkový profil úplně. N pro potřebnou separaci jako funkční kontrakt, nikoli tvrzení o zavedeném nesprávném atributu.

## R11 · Reziduální audit II: Form, rezervy, zdraví, rozhodování a příprava

**R11FORM · FIND-11-008 (oprava dřívějšího kladného verdiktu).** Při cíleném trasování se ukázal skutečný samostatný Momentum bonus v obou pinech: MatchEngine `momentum_owner` dostane winner posledního setu ([B L748/929](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/match_engine.py#L748) · [C L763/944](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py#L763)), přidává přesně +0.035 k síle výherce v další setové větvi, v live i batch cestě ([B L362–370](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/match_engine.py#L362-L370) · [C L377–385](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py#L377-L385); [B batch L1093](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/match_engine.py#L1093-L1098) · [C L1108](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py#L1108-L1114)). M1987 ho výslovně zakazuje. MA-11-0409 IMPLEMENTED→INCORRECT (předešlé F+S ho přehlédlo), 0410 P pro kontextové score/pressure/stamina/gameplan skutečně působící vedle bonusu. Není samostatný dlouhodobý atribut (0408 unchanged); neodvozovat konkrétní procentuální zvýšení šance na vítězství z +0.035 strength units. Nejde o nový běh ani změnu kódu.

A/G skutečné odhady soupeře a performance signal, vlastní přesná Form se používá ve výpočtu síly, ale oddělený vlastní a soupeřův perceived-form model není; výsledky/pozorování dílčím způsobem vstupují do plánu, nikoli do univerzální Form znalosti. W/O [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/walkover_authority.py#L1-L31) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/walkover_authority.py#L1-L31) skutečný non-played result a C [native fork slot](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_fork_chain.py#L97-L132) porovnává terminal_players pouze z nových played continuations; P pro W/O before-start (separate #2385 regression, nikoli plná obyčejná cesta B/C). §16 T16-1 RET0 rozpor; DQ, Suspended, ABN/No Contest nemají úplnou native authority, N pro odložení/once-only/disciplinary exclusion, P pro skutečná data ve F. Historický §13 odkládá zvláštní lifecycle mimo first PA; zde auditujeme specifikaci, ne další gate. F actual výkon/expectation/množství rally je základ, nesimulovat DQ jako played result.

**R11MENT/RES.** L neobsahuje skutečné dynamic Current Focus/Confidence, nejde o confidence plánu ani katalogový Focus. N i pro pravidla jejich přenosu a provisional Match-Day Baseline (není PA podmínka). S actual Explosive/Rally/Match odlišné kapacity a recovery, ale [B stamina delta](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/stamina.py#L605-L659) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/stamina.py#L642-L694) násobí tutéž workload_units specifickým bar cost, všechny ztrácejí současně. [C _stamina_impact](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py#L3328-L3351) nelineárního váženého deficitu 0,45/0,35/0,20 → jediný strength penalty, totéž B. P pro různé zamýšlené efekty start/dosah/návrat/precision/intensity: rozdílné váhy a kapacity nejsou context-specific účinky. Neoznačovat za záměnu samotných tří storage barů. [C segment workload](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py#L2635-L2657) tempo, délka, shots, úsilí, pohybová efektivita, styl, gameplan a pressure factor; tlak zvyšuje náklad a kontrola snižuje ([B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/match_engine.py#L3136-L3150) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py#L3142-L3156)), 0533 I pro mechanismus ne V. Kratší náročnější rally je možná v parametrickém modelu, P bez konkrétního párového svědka, ne že je větší náklad vždy. H/F/D actual carried long-term fatigue, immutable health snapshot a game interval recovery bez resetu v rámci zápasu, ale koncové tři rezervy se mezi zápasy zahazují (0505–08 incorrect unchanged); P 0661/62, nikoli plně kontinuální fyziologie. Opravit autoritativní inter-match state/recovery time před rozsáhlou kalibrací. Neopakovat již provedené K/J/D sondy.

**R11H.** [Health projection B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/health.py#L113-L139) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/health.py#L113-L139) přímo přiznává unsupported numeric_limitation_effects, health_check, start_wo_ret_decision a medical_timeout_effect. N pro skládání a jednotné riziko, objektivní health W/O a medical timeout bez zvláštního recovery bonusu či léčby (ne existující chybné vyléčení). Actual generické W/O či povolení vstupu podle active status není zdravotní start-test. At Risk rozlišený status, avšak active_records zahrnuje At Risk čímž se projekce neaktivuje jako diagnóza; bez numerical effect nelze dokázat latent→recovered bez mezistavu v simulaci. [Record B/C] v H dovoluje min/max range, skutečný recovered_week pouze uzavřený, ale AI ani veřejná vrstva nemají doložené samostatné časově přípustné recovery estimates, P ne absolutní privacy. Explicitní origin injury_proneness a Financial Level unknown (§19), ne dvě samostatné predispozice/healing. Žádné tři plné rizikové hodnosti nepozorovány, ale jednotný context risk vůbec chybí (N ne PASS). §16/20 W/O reason/discipline authority oddělené; chybí auto postih za samotný start, současně nejsou sportovní následky ani následná disclosure, P pro explicitní požadovaný zákaz a oddělení fraud/effort/safety/betting od zdravotního modelu (ne tvrzení, že současný disciplinary module umí všechny). Viewer §10 current public roster health details neukazuje, P pro ochranu skrytého stavu, N pro actual public announcements/estimates a absence jejich certainty schema, nikoli prokázaný leak. HealthCheck/AI perception model absent, P pro nepřítomnost explicitního full truth API ve zkoušené decision routine, bez univerzální auth proof. At Risk nezpůsobí v modelu nucený odpočinek, ale ani žádné detection/AI zvažování/due preventive load, P.
[PermanentHealthConsequence](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/health.py#L28-L65) nese jen limitation_severity a affected_domains; recurrence_of_record_id zachovává skutečný historický vztah, nikoliv predispozici nebo pravděpodobnost recidivy. P pro ručně uložitelný pouze limitation/žádný následek, N pro jen zvýšenou náchylnost a obojí s funkčním účinkem. §15 native withdrawals důvod a auditovaný cutoff/locks, ne AI dobrovolný rest/recovery/plán; P rozhodovací schopnost/pozdní policy, nikoli skutečný adaptive choice. Health return experience a její nejednoznačnost P pouze z obecné stochastic personality/observation, specifické zdravotní rozhodnutí chybí. Detail doctor management se nevyžaduje, skutečně absent, I (scope, ne sportovní efekt). Dlouhodobý Health model není rozhodnutá matematika: konkrétní křivky jsou odloženy, ale mechanismus jako takový je výslovně v PA.

**R11EFF/PREP.** [C effort](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py#L2213-L2309) vlastní reserve + noise, score/risk/tempo/pressure, odlišuje intent od execution; [within-rally](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py#L2880-L2947) vlastní perceived_reserve, control/pressure, random tactical variation. B obdobné G. Nečte odhad opponent stamina z konkrétních pohybů/chyb/rally/predispozic a jejich odloženou hodnotu; N pro takový explicitní model a reakci na něj. Stabilizace/rychlé zakončení P přes control advantage/intensity, ne specifická intention; N pro vzdání obtížného míče. Feasibility a noisy volba lze odlišit ale objective optimality nemá oracle (P). Match Preparation T není reálný targeted state, nelze z absence vyvodit shodu s no-free-skill/no-permanent-bonus/no-instant-jump požadavky, N jako chybějící contract (ne již pozorovaný skok). §22 no full Absolute Forecast, absence explicitního přístupu hráčské AI v zkoušené decision routine P, nikoli bezpečnostní boundary, N pro budoucí Admin nezávislé hodnocení. Entity coach/support team v produkci B/C nejsou samostatné modely (kontrola tříd/ID, §1.4 scope): I ne nový požadavek; abstraktní zdravotní zázemí nedokončeno.

**Doporučení auditora:** priorita P1 společné skutečné stavové vrstvy Form, health, fatigue a tři rezervy před hledáním „realistického” vítěze. Fixovat konkrétní schválenou odchylku samostatného Momentum bonusu přes koordinátora, nikoli měnit Master; posoudit s malým párovým fixture stejné situace před/po setu a actual replay identity a verzovat sportovní model pro budoucí kariéru. Neprovádět opakovaný dlouhý FAX bez konkrétního důvodu. Všechny 784 evidovaných E posouzeny, V64/64 unchanged; no new tests/MA IDs.
