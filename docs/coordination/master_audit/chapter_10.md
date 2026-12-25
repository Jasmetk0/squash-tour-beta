# §10 · Hráčský profil a identita

[Metodika](README.md) · [Rejstřík](chapter_index.md) · [Zdroje a rozhodnutí](source_registry.md) · [§9](chapter_09.md)

**23. 12. 2026 · první průchod.** Ve Vieweru se podařilo otevřít správného Jana Nováka podle ID. Uživatel ale z popisku nepozná, na kterého Jana Nováka kliká. V B navíc profil nazývá interní OVR veřejným. C tuto hodnotu na zkoušené cestě skryl. Ani jedna verze nedoložila historicky správnou sportovní reprezentaci.

| Metrika | B · buuk | C · společný kandidát |
|---|---:|---:|
| N / E | 273 / 240 | 273 / 240 |
| Audit | 240 / 240 (100,0 %) | 240 / 240 (100,0 %) |
| IMPLEMENTED & VERIFIED | 6 / 240 (2,5 %) | 6 / 240 (2,5 %) |
| IMPLEMENTED | 13 | 13 |
| PARTIAL | 68 | 67 |
| INCORRECT | 18 | 19 |
| NOT IMPLEMENTED | 135 | 135 |
| UNDECIDED | 33 | 33 |
| SUPERSEDED | 0 | 0 |
| NOT YET AUDITED | 0 | 0 |

B `fa4cd02dc5227768f75b3d12d3501a40ded30a68`. C `ae7f73098186bfb709db4db2ce9c1b5c27e51ef3`. M označuje čísla řádků [Masteru v90 §10 B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1704-L1840) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/SQUASH_ENGINE_MASTER_VISION.md#L1704-L1840), shodný blob `d06f5a96c7dde3f322270f3f9d94c0ddfaeed15c`. Druhý průchod specifikací zahrnuje nadpisy a tabulku M1776–80, výjimky i opakování. Stabilní rozsah MA-10-0001 až MA-10-0273, další volné 0274. Níže užívám i poslední čtyři číslice. Audit zahrnuje také zjištěné rozpory a absence. Šest ověřených bodů je omezeno na konkrétní jevy v A a U. Všech 240 evidovaných účinných položek posouzeno na obou pinech; 6/6 V beze změny. Viz R10.

## Rozsah a přednost rozhodnutí

- M1706 určuje invariant identity, historického profilu a času. Ostatní hodnoty jsou základem Official Runu, pokud není výslovně řečeno jinak. Rozhodnuté pro první pre-alphu jsou M1714–36, 1774–92 a 0254–0260. Z toho M1774 a 1792 jsou invarianty, M1784–88 Official default. [PAQ-043 v57](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5951) shrnuje jádro, Draft a rozlišení jmen. [M5809](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5809) otevírá pouze styl, šířku a lokalizaci. [Dočasné generované jméno](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1654) neodstraňuje povinná pole. Srov. MA-09-0344 až 0349, vstupy a původ MA-09-0048 až 0059, 0171 až 0174, 0183 až 0191 a 0303 až 0330. Otázka recyklace ID po smazání zůstává u [PAQ-008](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5904).
- [Validace operací](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L3284-L3311) a [PAQ-034](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5939) platí i při pozdějším nastavení D09. [Aktivní atributy](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5598) a M5652 odlišují uloženou sadu od skutečné simulace. Obecné „mohou mít“ v M5289 čtu podle konkrétnějšího M1714–28 a M5652. M1740 odkládá metodu a prezentaci, možnost přezdívky platí. M1760, 1812 a 1835 platí nyní. M1756 uvádí příklady dopadů (dosah, síla, stabilita, pohyb, výdrž, únava), nepředepisuje šest rovnic. [Otevřená matematika a změny](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5806-L5807) a [souhrn](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5378-L5380) nemění přesnou specifikaci věku. Při W61 má 17 + 28/61 dát 17,459. W a posun kalendáře viz M1042, 1228–32.
- [Země podle původu a reprezentace](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5134) a [rekordy zemí](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5156) vyžadují zachovat rozdíl mezi původem, aktuálním a tehdejším sportovním zařazením. M1794 je trvalý cíl enginu. [PAQ-143 v69](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6089) s [§31.25](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6155) omezuje pouze první vydání a pozdější změnu Country → Country. Neruší World ani Neutral, nezakazuje počáteční zemi. M1796 je rozhodnutá vzácnost pro Official. Značka **~** znamená prozatímní směr M1756 či Official M1798–1827, s výjimkou pevného M1812 a již rozhodnutých invariantů. M1814 říká přesně 122 týdnů, automatický přepočet na 2W nedovozuji. M5701 shrnuje prozatímní pravidla. M1786 výslovně přebírá 122 pro World. M1829 nedává schválenou výjimku. M1790 číst s [týmy](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L4808), [vyloučením týmových soutěží z první verze](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5878) a [PAQ-144](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6090). Pro Admin je povinná historie libovolného existujícího týdne. Viewer v minulém týdnu je až další cíl. M1831 nevyžaduje v prvním FAX plné zápasy nižších úrovní (M2647–51, 5384, 6282).
- [Juniorský profil](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L4363-L4398) a M1965 rozlišují veřejné údaje v daném čase od interního přehledu. Patří sem narození, vlajka i fyzické údaje, bez budoucích informací či fiktivních profesionálních výsledků. Výjimka M1579, 1639 dovoluje výslovný Admin náhled připravených hráčů. M6183 odkládá plný Viewer. [První Admin](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6407-L6426) vyžaduje mimo jiné hledání, profil s výsledky a historií pořadí a přiznání mezer. Posuzuji i dlouhodobé cíle, jejich absence sama neurčuje vydání.
- D01–D09 z [registru při zahájení](https://github.com/Jasmetk0/squash-tour-beta/blob/d465eb614c3d37ea80986dd33d22b9b48122791f/docs/coordination/master_audit/source_registry.md) platí nad starším plánem. ATP W52 2000–26, konkrétní schválené šablony a omezené preview neopravňují k publikaci identit. Nové kariéry přímo Gen II, zachovat režim již uložených kořenů. Původní cesta je samostatný důkaz dílčí schopnosti. [D06–D08](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/docs/coordination/GEN2_COORDINATION_CHECKPOINT_2026_12_22.md#L197-L202) mění starých 80 edic na 75 + Finals, ponechávají W61, 1 000+ hráčů, 25 sezon a rozšířených 50, úplnou historii i Replay. Kalibrace populace, talentu a vývoje patří do další etapy.

## Inventura

Každý řádek nese stav pro celý uvedený výrok v jeho rozsahu. Důkazy jsou níže. Lomítko odděluje zdroje B a C, plus jejich kombinaci. **≠** upozorňuje na konkrétní mezeru, **Ø** na chybějící přiřazení, M v důkazu na otevřené rozhodnutí. PR používají samostatné klíče a stavy.

### 10.1 · Identita a povinné jádro

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-10-0001 | 1706,1712,1716 | Stabilní neměnné systémové player_id přes celou kariéru | PARTIAL | PARTIAL | A | P8 |
| MA-10-0002 | 1706,1792,1802 | Historicky správný profil podle vybraného okamžiku · M1965 | PARTIAL | PARTIAL | H | P58/P60/P63/P70/P76 |
| MA-10-0003 | 1706 | Engine ukládá proměnlivé hodnoty s časovou platností | PARTIAL | PARTIAL | H | P58/P60/P63/P70/P76 |
| MA-10-0004 | 1706 | Rozlišit rozsah Player Policy konkrétního Runu od invariantů enginu | PARTIAL | PARTIAL | F | Ø |
| MA-10-0005 | 1710 | Stejné zobrazované jméno smějí mít dva různí hráči | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | A+U | Ø |
| MA-10-0006 | 1712,1716 | Odlišit jmenovce jedinečným interním ID v témže uloženém seznamu | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | A+U | Ø |
| MA-10-0007 | 1717 | V jádře samostatné given_name | INCORRECT | INCORRECT | F | P8 |
| MA-10-0008 | 1717 | V jádře samostatné family_name | INCORRECT | INCORRECT | F | P8 |
| MA-10-0009 | 1717 | Zobrazované jméno složit z obou polí · dočasná konvence M1654 | INCORRECT | INCORRECT | F | P8 |
| MA-10-0010 | 1718 | Uložit rok narození | IMPLEMENTED | IMPLEMENTED | F | P8 |
| MA-10-0011 | 1718 | Uložit týden narození podle W | PARTIAL | PARTIAL | F+A | P8 |
| MA-10-0012 | 1719,1774 | Stabilní origin_country_id zachová původ populace | PARTIAL | PARTIAL | R | P8 |
| MA-10-0013 | 1719,1774 | Oddělit původ od veřejné reprezentace | INCORRECT | INCORRECT | R | P8 |
| MA-10-0014 | 1720,1774 | Neprázdná sportovní identita | PARTIAL | PARTIAL | R | P8 |
| MA-10-0015 | 1720,1774 | Časově verzovaná Sporting Representation | INCORRECT | INCORRECT | R | Ø |
| MA-10-0016 | 1721,1744 | Uložit dominantní ruku | INCORRECT | INCORRECT | F | P8 |
| MA-10-0017 | 1722,1750 | Uložit výšku | INCORRECT | INCORRECT | F | P8 |
| MA-10-0018 | 1722,1750 | Uložit hmotnost | INCORRECT | INCORRECT | F | P8 |
| MA-10-0019 | 1723 | Lifecycle status | PARTIAL | PARTIAL | L | P8 |
| MA-10-0020 | 1723 | Uložit týden účinnosti statusu | PARTIAL | PARTIAL | L | Ø |
| MA-10-0021 | 1724 | Původ vytvoření Generated | PARTIAL | PARTIAL | F+A | Ø |
| MA-10-0022 | 1724 | Původ vytvoření Manual | PARTIAL | PARTIAL | F+A | Ø |
| MA-10-0023 | 1724 | Původ vytvoření Imported | PARTIAL | PARTIAL | R10CORE + F≠ | P8 |
| MA-10-0024 | 1725 | Stabilní rankingový tie-break token | PARTIAL | PARTIAL | L | Ø |
| MA-10-0025 | 1726 | Vyžadovat všech 57 aktivních atributů v simulačním jádře | INCORRECT | INCORRECT | S | P8/P58/P60/P9 |
| MA-10-0026 | 1726 | Potential OVR | PARTIAL | PARTIAL | S | P8/P58/P60/P9 |
| MA-10-0027 | 1726 | Typ vývoje | PARTIAL | PARTIAL | S | P8/P58/P60/P9 |
| MA-10-0028 | 1726 | Aktuální sportovní stavy nutné pro konkrétní simulaci | PARTIAL | PARTIAL | S | P8/P58/P60/P9 |
| MA-10-0029 | 1728 | Přezdívka není povinná | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | A+S | Ø |
| MA-10-0030 | 1728 | Fotografie není povinná · viz 10.4 | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | A+S | Ø |
| MA-10-0031 | 1728 | Ostatní doplňkové údaje včetně médií jsou volitelné | PARTIAL | PARTIAL | F | P8 |
| MA-10-0032 | 1728,1760 | Neukládat hometown v současné verzi | IMPLEMENTED | IMPLEMENTED | F | Ø |
| MA-10-0033 | 1728 | Dovolit neúplný profil jako Draft | NOT IMPLEMENTED | NOT IMPLEMENTED | R10CORE + D≠ | P8 |
| MA-10-0034 | 1728 | Blokovat pouze operaci závislou na chybějícím údaji · PAQ-034 | PARTIAL | PARTIAL | D | Ø |
| MA-10-0035 | 1728 | Takové blokování označit červeně | NOT IMPLEMENTED | NOT IMPLEMENTED | R10CORE + D≠ | P6 |

### 10.1 · Jmenovci, vyhledávání a odkazy

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-10-0036 | 1730 | Bez shody použít jako popisek pouze jméno | IMPLEMENTED | IMPLEMENTED | U | Ø |
| MA-10-0037 | 1730,1732 | Přidat k popisku všech jmenovců v seznamu reprezentaci | INCORRECT | INCORRECT | U | Ø |
| MA-10-0038 | 1730,1732 | Současně rok narození | INCORRECT | INCORRECT | U | Ø |
| MA-10-0039 | 1730,1733 | Až při přetrvávající shodě přidat birth_year_week | INCORRECT | INCORRECT | U | Ø |
| MA-10-0040 | 1730,1734 | Poslední rozlišení krátkým veřejným diskriminátorem | INCORRECT | INCORRECT | U | Ø |
| MA-10-0041 | 1734 | Diskriminátor stabilně odvodit z player_id | INCORRECT | INCORRECT | U | Ø |
| MA-10-0042 | 1736 | Globální hledání vždy uvádí Sporting Representation | PARTIAL | PARTIAL | U | Ø |
| MA-10-0043 | 1736 | Globální hledání vždy uvádí rok narození | INCORRECT | INCORRECT | U | Ø |
| MA-10-0044 | 1736 | Admin může zobrazit celé player_id | IMPLEMENTED | IMPLEMENTED | U | Ø |
| MA-10-0045 | 1736 | Viewer běžně nepotřebuje celé ID · nejde o zákaz jeho přenosu | PARTIAL | PARTIAL | U | Ø |
| MA-10-0046 | 1736 | Profil identifikován player_id | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | A+U | Ø |
| MA-10-0047 | 1736 | Odkazy na profil cílit podle player_id | IMPLEMENTED | IMPLEMENTED | A+U | Ø |
| MA-10-0048 | 1736 | Trvalá URL používá player_id | IMPLEMENTED | IMPLEMENTED | U | Ø |
| MA-10-0049 | 1736 | Přejmenování nevytváří nového hráče | PARTIAL | PARTIAL | F / F+G | Ø |
| MA-10-0050 | 1736,1800 | Změna reprezentace zachová stejné ID | PARTIAL | PARTIAL | R10CORE + Z≠ / G≠ | Ø |
| MA-10-0051 | 1738 | Přidělit přezdívku | NOT IMPLEMENTED | NOT IMPLEMENTED | F | P8 |
| MA-10-0052 | 1740 | Odložený způsob generování přezdívek | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0053 | 1740 | Odložené zobrazování přezdívek | UNDECIDED | UNDECIDED | M | Ø |

### 10.2 · Fyzické údaje

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-10-0054 | 1744,1746 | Podporovat praváka | NOT IMPLEMENTED | NOT IMPLEMENTED | F | P8 |
| MA-10-0055 | 1744,1747 | Podporovat leváka | NOT IMPLEMENTED | NOT IMPLEMENTED | F | P8 |
| MA-10-0056 | 1744,1748 | Podporovat obourukého | NOT IMPLEMENTED | NOT IMPLEMENTED | F | P8 |
| MA-10-0057 | 1722,1752 | Časově proměnlivá výška | NOT IMPLEMENTED | NOT IMPLEMENTED | F | Ø |
| MA-10-0058 | 1722,1752 | Časově proměnlivá hmotnost | NOT IMPLEMENTED | NOT IMPLEMENTED | F | Ø |
| MA-10-0059 | 1752 | Změny výšky hlavně při juniorském růstu a dospívání | NOT IMPLEMENTED | NOT IMPLEMENTED | F | Ø |
| MA-10-0060 | 1752 | Změny hmotnosti po celou kariéru | NOT IMPLEMENTED | NOT IMPLEMENTED | F | Ø |
| MA-10-0061 | 1754 | Přesná růstová křivka | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0062 | 1754 | Přesná hmotnostní křivka | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0063 | 1754 | Intervaly změn výšky | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0064 | 1754 | Intervaly změn hmotnosti | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0065 | 1754 | Rozsah výšky | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0066 | 1754 | Rozsah hmotnosti | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0067 | 1754 | Vazba na věk | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0068 | 1754 | Vazba na vývoj | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0069 | 1754 | Vazba na zdraví | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0070 | 1754 | Vazba na trénink | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0071 | 1756 | ~Výška ovlivňuje schopnosti | NOT IMPLEMENTED | NOT IMPLEMENTED | S | Ø |
| MA-10-0072 | 1756 | ~Hmotnost ovlivňuje schopnosti | NOT IMPLEMENTED | NOT IMPLEMENTED | S | Ø |
| MA-10-0073 | 1756 | ~Výška ovlivňuje herní styl | NOT IMPLEMENTED | NOT IMPLEMENTED | S | Ø |
| MA-10-0074 | 1756 | ~Hmotnost ovlivňuje herní styl | NOT IMPLEMENTED | NOT IMPLEMENTED | S | Ø |
| MA-10-0075 | 1756 | ~Výška ovlivňuje gameplan | NOT IMPLEMENTED | NOT IMPLEMENTED | S | Ø |
| MA-10-0076 | 1756 | ~Hmotnost ovlivňuje gameplan | NOT IMPLEMENTED | NOT IMPLEMENTED | S | Ø |
| MA-10-0077 | 1756 | ~Vyšší hráč není automaticky lepší | NOT IMPLEMENTED | NOT IMPLEMENTED | R10CORE + S≠ | Ø |
| MA-10-0078 | 1756 | ~Těžší hráč není automaticky lepší | NOT IMPLEMENTED | NOT IMPLEMENTED | R10CORE + S≠ | Ø |
| MA-10-0079 | 1756 | Přesné výhody a nevýhody výšky | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0080 | 1756 | Přesné výhody a nevýhody hmotnosti | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0081 | 1756 | Matematické vazby na hru · M5806 | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0082 | 1758 | Viewer ukazuje tehdejší výšku | NOT IMPLEMENTED | NOT IMPLEMENTED | U | Ø |
| MA-10-0083 | 1758 | Viewer ukazuje tehdejší hmotnost | NOT IMPLEMENTED | NOT IMPLEMENTED | U | Ø |
| MA-10-0084 | 1758 | Viewer ukazuje platnou dominantní ruku · M4371 | NOT IMPLEMENTED | NOT IMPLEMENTED | U | Ø |
| MA-10-0085 | 1758 | Nevydávat dnešní či budoucí fyzické hodnoty za minulé | PARTIAL | PARTIAL | R10CORE + U≠ | Ø |

### 10.2 · Věk ve Vieweru

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-10-0086 | 1762,1764 | Zobrazení v celých letech | PARTIAL | PARTIAL | U | Ø |
| MA-10-0087 | 1762,1765 | Zobrazení let a týdnů od narozenin | NOT IMPLEMENTED | NOT IMPLEMENTED | U | Ø |
| MA-10-0088 | 1762,1766 | Desetinný věk | NOT IMPLEMENTED | NOT IMPLEMENTED | U | Ø |
| MA-10-0089 | 1762,1768 | Globální přepnutí režimu | NOT IMPLEMENTED | NOT IMPLEMENTED | U | Ø |
| MA-10-0090 | 1768 | Výchozí zobrazení v celých letech | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U | Ø |
| MA-10-0091 | 1768 | Uložit globální preferenci | NOT IMPLEMENTED | NOT IMPLEMENTED | U | Ø |
| MA-10-0092 | 1768 | Použít vybranou preferenci ve všech výpisech Vieweru | NOT IMPLEMENTED | NOT IMPLEMENTED | U | Ø |
| MA-10-0093 | 1770 | Desetinná část z uplynulých týdnů od narozenin dělených skutečným W | NOT IMPLEMENTED | NOT IMPLEMENTED | U | Ø |
| MA-10-0094 | 1770 | Přičíst ji k celým rokům | NOT IMPLEMENTED | NOT IMPLEMENTED | U | Ø |
| MA-10-0095 | 1770 | Zobrazit nejvýše tři desetinná místa | NOT IMPLEMENTED | NOT IMPLEMENTED | U | Ø |
| MA-10-0096 | 1770 | Odstranit zbytečné koncové nuly | NOT IMPLEMENTED | NOT IMPLEMENTED | U | Ø |
| MA-10-0097 | 1770 | Zaokrouhlit na nejbližší tisícinu | NOT IMPLEMENTED | NOT IMPLEMENTED | U | Ø |

### 10.3 · Druhy reprezentace

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-10-0098 | 1774,1800 | Platnost reprezentace od konkrétního effective weeku | NOT IMPLEMENTED | NOT IMPLEMENTED | R | Ø |
| MA-10-0099 | 1774 | V každém okamžiku právě jeden ze tří povolených typů | INCORRECT | INCORRECT | R | P8 |
| MA-10-0100 | 1778 | Country odkazuje na existující zemi | PARTIAL | INCORRECT | R / R+G | P8 |
| MA-10-0101 | 1778 | Zobrazit její kód | PARTIAL | PARTIAL | U | Ø |
| MA-10-0102 | 1778 | Zobrazit její vlajku na profilu | NOT IMPLEMENTED | NOT IMPLEMENTED | U | Ø |
| MA-10-0103 | 1779,1784 | World jako sportovní identita bez konkrétní země | NOT IMPLEMENTED | NOT IMPLEMENTED | W | P8 |
| MA-10-0104 | 1779 | Zobrazit kód WRL pro World | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0105 | 1779 | Zobrazit symbol zeměkoule | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0106 | 1780,1788 | FAX Neutral jako dočasný regulátorem uložený či schválený status | NOT IMPLEMENTED | NOT IMPLEMENTED | W | P8 |
| MA-10-0107 | 1780 | Zobrazit kód NTL pro FAX Neutral | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0108 | 1780 | Zobrazit neutrální znak FAX | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0109 | 1782 | World nesmí být Country | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + W≠ / G≠ | P8 |
| MA-10-0110 | 1782 | World bez populace | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + W≠ | Ø |
| MA-10-0111 | 1782 | World bez území | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + W≠ | Ø |
| MA-10-0112 | 1782 | World bez Country Modelu | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + W≠ | Ø |
| MA-10-0113 | 1782 | World bez národní federace | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + W≠ | Ø |
| MA-10-0114 | 1782 | World nesmí mít country_id | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + W≠ | P8 |
| MA-10-0115 | 1782 | FAX Neutral nesmí být Country | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + W≠ / G≠ | P8 |
| MA-10-0116 | 1782 | Chybějící hodnota se nesmí převést na World | PARTIAL | PARTIAL | W | Ø |
| MA-10-0117 | 1782 | Chybějící hodnota se nesmí převést na FAX Neutral | PARTIAL | PARTIAL | W | Ø |
| MA-10-0118 | 1782 | Unknown se nesmí převést na World | PARTIAL | PARTIAL | W | Ø |
| MA-10-0119 | 1782 | Unknown se nesmí převést na FAX Neutral | PARTIAL | PARTIAL | W | Ø |
| MA-10-0120 | 1782 | Chybějící reprezentace je validační chyba při potřebě simulovat | PARTIAL | PARTIAL | W | Ø |
| MA-10-0121 | 1782 | Neznámá reprezentace je validační chyba při potřebě simulovat | PARTIAL | PARTIAL | W / W+G | Ø |

### 10.3 · World a FAX Neutral v Official Runu

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-10-0122 | 1784 | World začíná dobrovolnou volbou | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0123 | 1784 | Uložený důvod Personal Global Identity | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0124 | 1784 | Důvod No National Affiliation | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0125 | 1784 | Důvod Stateless or Displaced | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0126 | 1784 | Důvod No Recognised Federation | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0127 | 1784 | Ručně vytvořený hráč může začít jako World | NOT IMPLEMENTED | NOT IMPLEMENTED | W | P8 |
| MA-10-0128 | 1784 | Velmi vzácná žádost AI o World | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0129 | 1784 | FAX vždy schvaluje začátek World | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0130 | 1784 | FAX určuje týden účinnosti World | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0131 | 1784,1829 | Přesná pravděpodobnost a kalibrace žádosti AI o World | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0132 | 1786 | Bez dosavadního závazného startu lze World od schváleného týdne | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0133 | 1786 | Se startem vyčkat před World zbývající část 122 týdnů od posledního závazného startu | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0134 | 1786 | Country → World spotřebuje jednu dobrovolnou změnu | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0135 | 1786 | World → Country spotřebuje jednu dobrovolnou změnu | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0136 | 1786 | Zákaz obcházení limitu přes World | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + W≠ | Ø |
| MA-10-0137 | 1788 | FAX Neutral při suspendaci federace | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0138 | 1788 | FAX Neutral ze sankčních důvodů | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0139 | 1788 | FAX Neutral z důvodu integrity | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0140 | 1788 | Jiný výslovně odůvodněný regulační důvod | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0141 | 1784,1788 | Neutral není volba hráče | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + W≠ | Ø |
| MA-10-0142 | 1784,1788 | Odlišit dobrovolný World od nucené neutrality | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0143 | 1788 | Neutral nespotřebuje dobrovolnou změnu | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + W≠ | Ø |
| MA-10-0144 | 1788 | Po skončení obnovit stále platnou Country | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0145 | 1788 | Případně obnovit stále platnou World | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0146 | 1788 | Současně schválená jiná účinná změna má přednost | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |

### 10.3 · Účast, statistiky a týmy

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-10-0147 | 1790 | Individuální MSA Tour dostupná pod World | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0148 | 1790 | Individuální MSA Tour dostupná pod Neutral | NOT IMPLEMENTED | NOT IMPLEMENTED | W | Ø |
| MA-10-0149 | 1790 | Rovné postavení World v rankingu | PARTIAL | PARTIAL | R10REP + W≠ | Ø |
| MA-10-0150 | 1790 | Rovné postavení Neutral v rankingu | PARTIAL | PARTIAL | R10REP + W≠ | Ø |
| MA-10-0151 | 1790 | Stejné body World | PARTIAL | PARTIAL | R10REP + W≠ | Ø |
| MA-10-0152 | 1790 | Stejné body Neutral | PARTIAL | PARTIAL | R10REP + W≠ | Ø |
| MA-10-0153 | 1790 | Stejné prize money World | PARTIAL | PARTIAL | R10REP + W≠ | Ø |
| MA-10-0154 | 1790 | Stejné prize money Neutral | PARTIAL | PARTIAL | R10REP + W≠ | Ø |
| MA-10-0155 | 1790 | Stejné tituly World | PARTIAL | PARTIAL | R10REP + W≠ | Ø |
| MA-10-0156 | 1790 | Stejné tituly Neutral | PARTIAL | PARTIAL | R10REP + W≠ | Ø |
| MA-10-0157 | 1790 | Stejné osobní rekordy World | PARTIAL | PARTIAL | R10REP + W≠ | Ø |
| MA-10-0158 | 1790 | Stejné osobní rekordy Neutral | PARTIAL | PARTIAL | R10REP + W≠ | Ø |
| MA-10-0159 | 1790,4808 | World nelze nominovat za národní tým k roster locku | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + Ø | Ø |
| MA-10-0160 | 1790,4808 | Neutral nelze nominovat za národní tým k roster locku | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + Ø | Ø |
| MA-10-0161 | 1790,4808 | Z těchto hráčů nevzniká automatický světový tým | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + Ø | Ø |
| MA-10-0162 | 1790,4808 | Pokud vznikne World Select, pouze samostatná exhibice | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + Ø | Ø |
| MA-10-0163 | 1790,4808 | World Select netvoří zemi | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + Ø | Ø |
| MA-10-0164 | 1790,4808 | World Select se nesmí účastnit Team World Championship | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + Ø | Ø |
| MA-10-0165 | 1790,4808 | World Select bez vlivu na stav ani statistiky šampionátu | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + Ø | Ø |
| MA-10-0166 | 1792,1801 | Každý start nese vlastní snapshot tehdejší reprezentace | INCORRECT | INCORRECT | H | Ø |
| MA-10-0167 | 1792,1801 | Každý výsledek nese vlastní snapshot tehdejší reprezentace | INCORRECT | INCORRECT | H | Ø |
| MA-10-0168 | 1792,1801 | Změna nezmění minulé vlajky | PARTIAL | PARTIAL | R10REP + H≠ | Ø |
| MA-10-0169 | 1792,1801 | Změna nezmění minulé symboly | PARTIAL | PARTIAL | R10REP + H≠ | Ø |
| MA-10-0170 | 1792,1801 | Změna nepřepíše minulé výsledky | PARTIAL | PARTIAL | H / H+G | Ø |
| MA-10-0171 | 1792 | Změna nepřepíše statistiky | PARTIAL | PARTIAL | H | Ø |
| MA-10-0172 | 1792,1806 | Výsledky World nepatří žádné zemi | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + H≠ | Ø |
| MA-10-0173 | 1792,1806 | Umožnit oddělený součet za World | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-10-0174 | 1792 | Umožnit současnou analytiku World podle původu | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-10-0175 | 1794 | Změnit zemi v průběhu kariéry · cíl po první pre-alpha | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0176 | 1794 | Uložit změnu země historicky | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0177 | 1796 | Změny země velmi výjimečné | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + Z≠ | Ø |

### 10.3 · Country ↔ Country jako cílový model

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-10-0178 | 1798,1801 | ~Nepřepisovat staré losy | PARTIAL | PARTIAL | R10REP + H≠ | Ø |
| MA-10-0179 | 1798,1802 | ~Viewer ukazuje historickou reprezentaci v zadaném týdnu | NOT IMPLEMENTED | NOT IMPLEMENTED | U | Ø |
| MA-10-0180 | 1798,1802 | ~Na aktuálním profilu současnou reprezentaci | PARTIAL | PARTIAL | U | Ø |
| MA-10-0181 | 1798,1802 | ~Profil zpřístupní historii reprezentací | NOT IMPLEMENTED | NOT IMPLEMENTED | U | Ø |
| MA-10-0182 | 1803 | ~Jedna souvislá kariéra včetně zápasů | PARTIAL | PARTIAL | H | Ø |
| MA-10-0183 | 1803 | ~Neoddělovat kariérní tituly | PARTIAL | PARTIAL | H | Ø |
| MA-10-0184 | 1803 | ~Neoddělovat osobní rekordy | PARTIAL | PARTIAL | H | Ø |
| MA-10-0185 | 1803 | ~Zachovat ostatní individuální statistiky | PARTIAL | PARTIAL | H | Ø |
| MA-10-0186 | 1803 | ~Možnost celkového zobrazení kariéry | PARTIAL | PARTIAL | H | Ø |
| MA-10-0187 | 1803 | ~Možnost rozdělení podle tehdejší reprezentace | NOT IMPLEMENTED | NOT IMPLEMENTED | H | Ø |
| MA-10-0188 | 1804 | ~Platné rankingové body se nevynulují | PARTIAL | PARTIAL | R10REP + L≠ | Ø |
| MA-10-0189 | 1804 | ~Body pokračují se stejným hráčem | PARTIAL | PARTIAL | R10REP + L≠ | Ø |
| MA-10-0190 | 1804 | ~Neměnit historické rankingové snapshoty | PARTIAL | PARTIAL | H | Ø |
| MA-10-0191 | 1805 | ~Týmové starty zůstávají tehdejší zemi | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + Ø | Ø |
| MA-10-0192 | 1805 | ~Týmové tituly zůstávají tehdejší zemi | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + Ø | Ø |
| MA-10-0193 | 1805 | ~Týmové medaile zůstávají tehdejší zemi | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + Ø | Ø |
| MA-10-0194 | 1806 | ~V individuální statistice země jen tehdy platný typ Country | PARTIAL | PARTIAL | H | Ø |
| MA-10-0195 | 1806 | ~Neutral nepatří dnešní zemi | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + H≠ | Ø |
| MA-10-0196 | 1806 | ~Neutral nepatří původové zemi | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + H≠ | Ø |
| MA-10-0197 | 1808 | ~Běžná změna vyžaduje občanství nové země | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0198 | 1808 | ~Současně alespoň jedna skutečná vazba | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0199 | 1808 | ~Uznat narození hráče v nové zemi | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0200 | 1808 | ~Uznat narození alespoň jednoho rodiče v nové zemi | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0201 | 1808 | ~Uznat skutečný pobyt alespoň pět let | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0202 | 1808 | ~Samotná vyšší šance na nominaci nestačí | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + Z≠ | Ø |
| MA-10-0203 | 1808 | ~Mimořádná nesportovní situace umožňuje zvláštní eligibility posouzenou FAX | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0204 | 1808 | ~Výjimka z eligibility automaticky nepromíjí čekání | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + Z≠ | Ø |
| MA-10-0205 | 1810 | ~Povolit jednu běžnou dobrovolnou změnu za kariéru | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0206 | 1810 | ~Druhá změna jen výjimečně rozhodnutím FAX | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0207 | 1810 | ~Alternativou je vědomý ruční override Admina | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0208 | 1812 | Nyní bez detailní simulace stěhování | IMPLEMENTED | IMPLEMENTED | Z | Ø |
| MA-10-0209 | 1812 | Bez detailní simulace rodičů | IMPLEMENTED | IMPLEMENTED | Z | Ø |
| MA-10-0210 | 1812 | Bez podrobné pobytové historie | IMPLEMENTED | IMPLEMENTED | Z | Ø |
| MA-10-0211 | 1812 | Bez detailního pasového řízení | IMPLEMENTED | IMPLEMENTED | Z | Ø |
| MA-10-0212 | 1812 | Velmi vzácná abstraktní událost získání eligibility | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0213 | 1812 | Velmi vzácná abstraktní událost získání občanství | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0214 | 1812 | Uložit nejméně důvod události | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0215 | 1812 | Uložit týden události | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0216 | 1812 | Případné budoucí rozšíření modelu migrace a životní historie | UNDECIDED | UNDECIDED | M | Ø |

### 10.3 · Čekací lhůta a schvalování

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-10-0217 | 1814 | ~Standardní čekání přesně 122 týdnů | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0218 | 1814,1825 | ~Počítat od posledního skutečného závazného oficiálního startu za starou zemi | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0219 | 1814 | ~Zahrnout závazné mezistátní utkání | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0220 | 1814 | ~Vlajka na individuální MSA Tour není takovým startem | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + Z≠ | Ø |
| MA-10-0221 | 1816,1818 | ~Hráč nemusí přijmout nominaci staré země | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + Z≠ | Ø |
| MA-10-0222 | 1816,1818 | ~Nemusí za ni nastoupit | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + Z≠ | Ø |
| MA-10-0223 | 1816,1819 | ~Možnost dále hrát všechny individuální turnaje MSA Tour | PARTIAL | PARTIAL | R10REP + Z≠ | Ø |
| MA-10-0224 | 1816,1819,1823 | ~Do účinnosti stará země | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + Z≠ | Ø |
| MA-10-0225 | 1816,1819 | ~Do účinnosti stará vlajka | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + Z≠ | Ø |
| MA-10-0226 | 1816,1820 | ~Ještě nesmí nastoupit v závazné soutěži za novou zemi | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + Z≠ | Ø |
| MA-10-0227 | 1816,1821 | ~Nový závazný start za starou zemi posune rozhodný týden | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0228 | 1816,1821 | ~Spustí znovu plnou 122týdenní lhůtu | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0229 | 1823 | ~Ke změně je třeba individuální výslovný souhlas FAX | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0230 | 1823 | ~Samotné vypršení čekání nemá účinek | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + Z≠ | Ø |
| MA-10-0231 | 1823 | ~Účinnost až od určeného týdne | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0232 | 1825 | ~Žádost kdykoli po získání eligibility včetně čekání | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0233 | 1825 | ~Podmíněné předběžné schválení FAX | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0234 | 1825 | ~Stanovit budoucí týden účinnosti | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0235 | 1825 | ~Neodvozovat lhůtu od žádosti | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + Z≠ | Ø |
| MA-10-0236 | 1825 | ~Po uplynutí lze s výslovným souhlasem okamžitě | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0237 | 1827 | ~Simulovat více kroků při extrémní vzácnosti | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0238 | 1827 | ~Velmi nízká šance, že oprávněný hráč začne uvažovat o změně | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0239 | 1827 | ~Velmi nízká šance podání žádosti | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0240 | 1827 | ~Rozhodnutí FAX podle pravidel a konkrétních důvodů | NOT IMPLEMENTED | NOT IMPLEMENTED | Z | Ø |
| MA-10-0241 | 1827 | ~Bez nevysvětleného náhodného verdiktu | NOT IMPLEMENTED | NOT IMPLEMENTED | R10REP + Z≠ | Ø |
| MA-10-0242 | 1829 | Doklady k eligibility | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0243 | 1829 | Ověření eligibility | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0244 | 1829 | Číselné pravděpodobnosti a jejich kalibrace mimo žádost o World | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0245 | 1829 | Juniorské výjimky | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0246 | 1829 | Taxonomie dalších mimořádných nesportovních situací | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0247 | 1829 | Úplný automatický postup | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0248 | 1829 | Úplný ruční postup | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0249 | 1829 | Důvody zamítnutí | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0250 | 1829 | Přesné podmínky druhé změny | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0251 | 1829 | Detailní Admin UX | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0252 | 1829 | Zda a kdy FAX smí lhůtu Country ↔ Country zkrátit | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0253 | 1829 | Zda a kdy ji smí prominout | UNDECIDED | UNDECIDED | M | Ø |

### 10.3 · Přímá výjimka první pre-alpha a MSA Tour

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-10-0254 | 1794,6089 | Počáteční reprezentovaná země přípustná · PAQ-143 | PARTIAL | PARTIAL | R | P8 |
| MA-10-0255 | 1794,6089 | Pozdější přestup Country → Country v první verzi odmítnout | PARTIAL | PARTIAL | R10GUARD + Z≠ | Ø |
| MA-10-0256 | 1794,6089 | Odmítnout srozumitelně | NOT IMPLEMENTED | NOT IMPLEMENTED | R10GUARD + Z≠ | Ø |
| MA-10-0257 | 1794,6089 | Odmítnout atomicky | PARTIAL | PARTIAL | R10GUARD + Z≠ | Ø |
| MA-10-0258 | 1794,6089 | Identita při odmítnutí beze změny | PARTIAL | PARTIAL | R10GUARD + Z≠ | Ø |
| MA-10-0259 | 1794,6089 | Historie beze změny | PARTIAL | PARTIAL | R10GUARD + Z≠ | Ø |
| MA-10-0260 | 1794,6089 | Eligibility beze změny | PARTIAL | PARTIAL | R10GUARD + Z≠ | Ø |
| MA-10-0261 | 1831 | MSA Tour je společný profesionální okruh | PARTIAL | PARTIAL | T | P5 |
| MA-10-0262 | 1831 | World Tour je jeho součástí | PARTIAL | PARTIAL | T | P5 |
| MA-10-0263 | 1831 | Elite Tour je jeho součástí | PARTIAL | PARTIAL | T | P5 |
| MA-10-0264 | 1831 | Challenger Tour je jeho součástí | NOT IMPLEMENTED | NOT IMPLEMENTED | R10TOUR + T≠ | P5 |
| MA-10-0265 | 1831 | Development Tour je jeho součástí | NOT IMPLEMENTED | NOT IMPLEMENTED | R10TOUR + T≠ | P5 |
| MA-10-0266 | 1831 | Hráč není trvale přiřazen jedné úrovni | IMPLEMENTED | IMPLEMENTED | T | P5 |
| MA-10-0267 | 1831 | Může nastupovat napříč úrovněmi podle pravidel turnajů | PARTIAL | PARTIAL | T | P5 |

### 10.4 · Fotografie a média

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-10-0268 | 1835 | Hráči nyní bez fotografií | IMPLEMENTED | IMPLEMENTED | F | Ø |
| MA-10-0269 | 1835 | Hráči nyní bez AI avatarů | IMPLEMENTED | IMPLEMENTED | F | Ø |
| MA-10-0270 | 1837 | Možné pozdější portréty po dosažení konzistentní podoby stejného hráče | UNDECIDED | UNDECIDED | M | Ø |

### Doplnění · Otevřená podoba stejnojmenných profilů

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-10-0271 | 1730,5809 | Přesná vizuální stylizace rozlišení | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0272 | 1730,5809 | Responzivní zkracování | UNDECIDED | UNDECIDED | M | Ø |
| MA-10-0273 | 1730,5809 | Lokalizace rozlišení | UNDECIDED | UNDECIDED | M | Ø |

## Důkazy

Vlastní izolované kontroly 23. 12. na Linuxu. Kopie potřebných souborů (mj. src, tests, config, web/src, scripts, pyproject a zámek balíčků webu) porovnány s Git bloby B 5 712 a C 6 341. Nešlo o čisté sestavení celých stromů, mimo výběr 10 529 a 10 468 cest. Python 3.12.16, pytest 9.2, FastAPI 0.162.0, SQLite 3.55, SQLAlchemy 2.1.6, Pydantic 2.14.2. Vybrané existující testy prošly B 8 (A šest, S a H), C 11 (totéž, porovnání a dva Managed). Dále vlastní krátké pokusy A, A2, U a G mimo počty pytest. Zbytek je trasování kódu, případně výslovně označený převzatý výsledek. Bez nových Actions, dlouhé simulace či ověření vydaného balíku.

### A · Vytvoření, identita a čtení po Save

Oba piny zvlášť. [ApiServer a _create_run B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_saved_revision_history_api.py#L25-L89) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_saved_revision_history_api.py#L25-L89), dočasná databáze a samostatný dočasný JSON pool, HTTP přes lokální Uvicorn. Přes [Admin create a update B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_players.py#L1169-L1196) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_players.py#L1169-L1196) a [create_custom_player B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/initial_player_pool_service.py#L159-L227) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/initial_player_pool_service.py#L159-L227) jsem odeslal POST `/admin/players/custom` s [custom_api_payload B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_initial_player_pool_api.py#L192-L225) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_initial_player_pool_api.py#L192-L225), vždy Jan Novák. Ponechávám syntetické kódy přesně podle vstupu.

| Vstup | B i C |
|---|---|
| p1 a p2 BOG 1977/W8, p3 BOG 1977/W9, p4 GER 1976/W9 | 4× 200 bez přezdívky i fotografie |
| p1 znovu, GER 1977/W1 | 400 již existuje |
| p5 WRL, p6 NTL, p7 UNK, 1977/W8 | 3× 400 země není nakonfigurovaná |
| p7 BOG, jednotlivě height_cm 185, given_name Jan, handedness left, weight_kg 75, sporting_representation World, nickname JJ, hometown B | 7× 422 |

POST `/run-containers` Twins → [postup adopce B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_initial_world_ranking_integration.py#L157-L190) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_initial_world_ranking_integration.py#L157-L190) pod `/admin/players/runs/{run}/branches/{branch}/initial-world`. Příkaz adopt-twins, 2000/2001, seed 17, best_n 4, official_run false. Preview 200, s otiskem adopce 201, Viewer players před Save 404, po save/preview s očekávanou verzí a otiskem Save 201. [Kontrola unikátnosti B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/initial_world.py#L70-L93) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/initial_world.py#L70-L93).

GET `/viewer/runs/{run}/players` v S0 W1 čtyři aktivní, věk 23/23/23/24, bez roku a týdne narození. Parametr `?week=2` vrátil totožný obsah, endpoint týdny takto nevolí. GET countries v B BOG průměr 155, top p1, v C obě hodnoty null. GET prospects/next-gen v obou 409 `Effective lifecycle requires an authoritative world head`. Odlišit od chybějícího Saved v §9. Žádný důkaz viditelnosti budoucího juniora. GET `/admin/runs/{run}/branches/{branch}/player-profiles/{pid}` pro p1–p4 správné identity, p5 odpověď 200 s identity null. SQL dump před čtením a po něm shodný, po znovuotevření serveru nad stejnou DB v témže procesu stejných devět odpovědí.

Další důkazy na obou pinech. [test_saved_player_profile_excludes_live_state_and_foreign_branches_after_restart B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_saved_player_profile_api.py#L17-L54) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_saved_player_profile_api.py#L17-L54) a [test_identity_http_saved_head_no_live_leak_cross_run_and_restart B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_run_home_player_identity_api.py#L19-L64) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_run_home_player_identity_api.py#L19-L64) vkládají stav přímo, ověřují Saved proti Live, cizí kontext 404, duplicitní a 26člennou dávku 422. [Čtyři testy projekce B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_viewer_people_read_model.py#L198-L294) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_viewer_people_read_model.py#L198-L294) mají syntetické hráče včetně ukončené kariéry a narozeného prospecta a kontrolu nesouladu zdrojů. Jen C má navíc [test_bound_comparison_roster_withholds_ovr_and_rejects_stale_actual_saved_revision](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_viewer_public_comparison_roster_api.py#L19-L130), čtyři hráči W1, bez OVR, zastaralá revize 409, chybějící 422, bez změny SQL.

### U · Co člověk skutečně vidí

**Vlastní běh B i C.** Opakování A s novou DB. Node 24.24.0, React 18.3.1, jsdom 25, esbuild 0.25.12, Testing Library 16.3.2, React Router 7.18.7. MemoryRouter, LanguageProvider, QueryClient a aktivní Product Run nad skutečným HTTP serverem přes VITE_API_BASE_URL. Připojeny dvě produkční stránky s hranicí ViewerProductRunRouteBoundary podle [tras aplikace B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/App.tsx#L255-L306) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/App.tsx#L258-L309), bez náhrady odpovědí. Jde o DOM, nikoli spuštění celé aplikace v desktopovém prohlížeči.

- [Dotaz B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/viewer/people/ViewerPlayersPage.tsx#L115-L119) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/viewer/people/ViewerPlayersPage.tsx#L115-L119) a [tabulka B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/viewer/people/ViewerPlayersPage.tsx#L240-L259) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/viewer/people/ViewerPlayersPage.tsx#L240-L259) ukázaly čtyřikrát stejný text odkazu Jan Novák. Vedle stojí plné ID, kód a věk, i u p1/p2. Schází první úroveň kontextu reprezentace s rokem, p3 se neodliší týdnem, p1/p2 nemají krátký odvozený diskriminátor. Samostatný sloupec country_code není součástí popisku ani časová identita. Bez kolize tatáž šablona přímo píše jméno. To vysvětluje 0036–0041.
- [viewerPlayerProfilePath B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/viewer/viewerRoutes.ts#L235-L237) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/viewer/viewerRoutes.ts#L235-L237) vrátil čtyři různé odkazy `/viewer/runs/{run}/players/{pid}/career`. Klik na druhý otevřel [ViewerRunPlayerCareerPage B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/ViewerRunPlayersCountriesPage.tsx#L548-L633) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/ViewerRunPlayersCountriesPage.tsx#L548-L633) pro p2, Jan Novák, BOG, věk 23, S0 W1. Výchozí celé roky potvrzeny v seznamu i detailu. Proto 0090 hodnotí pouze výchozí formát. Úplnost napříč Viewerem, narozeninami a kalendáři neprokázána. Čtyři hráči se stejným jménem, odmítnutá duplicita ID, Save a opakované načtení jsou rozhodující hranice 0005–0006, 0029–0030 a 0046. Trvalost hlubokého odkazu po skutečné změně reprezentace netestována.
- V B se u p2 vykreslilo **Veřejné OVR 155**, v C pomlčka. [Saved endpointy B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/viewer_people.py#L30-L107) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/viewer_people.py#L43-L165) a [resolve_viewer_players B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/viewer_people_read_model.py#L95-L192) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/viewer_people_read_model.py#L207-L304) čtou poslední lifecycle, B předává sporting OVR i do [agregace zemí](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/viewer_people_read_model.py#L197-L235), C jej v [veřejné projekci](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/viewer_people_read_model.py#L50-L107) a [agregaci](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/viewer_people_read_model.py#L148-L182) potlačí. Vztah k M396 a [oddělení ratingů](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L3872-L3874) předávám §2 bez přidělení dalšího ID. Prázdné pole v C neprokazuje výpočet nezávislého veřejného ratingu.

**Staticky.** [Vyhledávání B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/viewer/explore/ViewerSearchPage.tsx#L293-L339) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/viewer/explore/ViewerSearchPage.tsx#L293-L339) a [metadata B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/viewer/people/viewerPeopleRender.tsx#L44-L66) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/viewer/people/viewerPeopleRender.tsx#L44-L66) pracují s ID, jménem, zemí a věkem. Rok narození nelze vždy dopočítat z celého věku. [Next Gen B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/viewer/people/ViewerNextGenPlayersPage.tsx#L149-L222) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/viewer/people/ViewerNextGenPlayersPage.tsx#L149-L222) ukazuje rok, ID a věk, nikoli celý týden dostupný v [projekci B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/visible_prospect_read_model.py#L149-L175) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/visible_prospect_read_model.py#L149-L175). Formát v seznamu, detailu, hledání a juniorech čte prosté číslo. Ve sledované cestě chybí napojení na globální režim, uložení, převod a zaokrouhlení, stejně jako výška, váha, ruka, vlajka a časová řada reprezentace. Kontrola má pokračovat na hranicích narozenin, W52/61/80 a po přepnutí jazyka a restartu. Next Gen ani globální vyhledávání jsem neproklikal.

Admin [seznam B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/PlayersPage.tsx#L128-L170) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/PlayersPage.tsx#L128-L170) a [inventář B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/saved_players_inventory.py#L124-L147) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/saved_players_inventory.py#L124-L147) oddělují připravené hráče přepínačem. [Detail B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/SavedPlayerIdentityPage.tsx#L36-L69) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedPlayerIdentityPage.tsx#L36-L69), [časová osa B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/SavedPlayerIdentityPage.tsx#L166-L189) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedPlayerIdentityPage.tsx#L166-L189), [API B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_run_home.py#L367-L392) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_run_home.py#L367-L392) a [Saved profil B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/saved_player_profile.py#L53-L144) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/saved_player_profile.py#L53-L144) rozlišují identitu na Saved headu od historických událostí. Dostupnost plného ID je doložena, historická úplnost nikoli. Admin DOM nebyl součástí U.

**Pouze C, nativní Managed.** [Směrování](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/gen2_managed_admin.py#L300-L313), [selektory](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/gen2_managed_viewer.py#L118-L133), [_player_page](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/gen2_managed_viewer.py#L237-L302) vycházejí z ověřené uložené revize a členství v lifecycle. [UI](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/gen2/ManagedViewerEntries.tsx#L289-L303) čteno staticky. [Dva spuštěné testy](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_managed_viewer_entries.py#L53-L116) mají různou váhu.

1. HTTP nad SQLite, synthetic-w52-entry-portfolio-v1 W1, 72 hráčů. První strana 30, od offsetu 60 zbývá 12, poslední hráč přes revizi a ID přesně souhlasí, jen sedm polí bez OVR. Vadné selektory 422, neznámý hráč s revizí 404, POST 405, no-store, uložené bajty beze změny.
2. Přímá projekce umělých objektů vynechala budoucí c i soukromá pole a odmítla chybějící identitu či nesoulad. Skutečný přechod přes narozeniny, únik v dalších čtečkách ani interakci Managed UI neřeší.

### G · Samostatná exhibice v C

Vlastní dočasná SQLite, CLI create-empty po náhledu a potvrzení, [pomocné funkce](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_manual_roster.py#L10-L42), [_player](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_standalone_match_acceptance.py#L59-L92), [review a Save](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_empty_standalone.py#L14-L42), [HTTP proces](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/support/gen2_http.py#L20-L67). Pod `/admin/runs/{run}/branches/{branch}/standalone-match` přes [Admin](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/gen2_manual_admin.py#L76-L97), [příkazy](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_empty.py#L296-L320), [roster](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_roster.py#L53-L106) a [authored_exhibition_player](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/manual_exhibition_player.py#L23-L86) proběhlo toto.

1. add-roster-player pro čtyři Jany Nováky, rok 1976 W1, technique 80, country_code = nationality, postupně A WRL, B NTL, C UNK, D CZE. Save zachoval všechny čtyři, opakované A s CZE při review 409 kvůli ID.
2. play-exhibition C proti D, seed 12, výsledek 3–2, Save. Detail zápasu obsahoval nationality UNK a CZE bez typu Sporting Representation. Cestu k existující Country nikdo neověřil. Proto je u 0100 na C konkrétní rozpor s požadavkem na vazbu na entitu, zatímco A kontroluje seznam kódů. UNK je zadaný řetězec, není důkazem zpracování varianty Unknown. Stejně tak WRL ani NTL neaktivovaly prokázaný sportovní status.
3. update-roster-player D na Jiný a GER, Save a restart procesu. Nový roster i původní detail zápasu se po restartu přesně shodovaly s očekáváním, starý detail zůstal původní. [Ovládání](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/gen2/ManagedManualCareer.tsx#L132-L146) nabízí jméno a techniku. Přímé HTTP nad exhibicí netestuje kariérní změnu země, národní nominaci ani zákaz PAQ-143.

### F · Co přežije vytvoření a úpravu

[Vytvoření a změna B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/initial_pool.py#L132-L203) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/initial_pool.py#L132-L203) a [uložený model B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/initial_pool.py#L217-L263) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/initial_pool.py#L217-L263) zakazují další pole. Jedno name, volitelně ID při vytvoření, zadaný rok a týden do pevného výchozího W, bez rozděleného jména, přezdívky, hometown, ruky, výšky, hmotnosti a portrétu. A dokládá průchod i odmítnutí konkrétních polí. Zobrazení a aktualizace U, G, L, S dál nemají nositele pro tři hodnoty ruky, fyzický vývoj či média. Proto je jádro, které projde bez povinných údajů, v rozporu s M1714, zatímco samostatné možnosti zadání a časového vývoje chybí. Dobrovolnost ostatních údajů lze hodnotit jen v rozsahu přijatých polí. Schází důkaz importované kariéry a volby rozsahu těchto pravidel podle Runu.

**A2, druhá vlastní HTTP sonda na B i C.** Před vytvořením Runu A jsem přidal PATCH `/admin/players/{id}`. [update_player B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/initial_player_pool_service.py#L229-L298) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/initial_player_pool_service.py#L229-L298) zachoval p1 po přejmenování na Jiný s nationality UNK (200), p2 přijal GER (200), p3 odmítl změnu country_code na GER jako nepovolené pole (422), p4 přijal nationality NTL (200). Preview nového světa obsahovalo páry BOG/UNK, BOG/GER, BOG/BOG, GER/NTL. Po adopci a Save četly profily opět země BOG, BOG, BOG, GER a p1 jako Jiný. SQL dump beze změny při čtení, po znovuotevření shoda. Změna v přípravném registru nemění už probíhající kariéru.

[Příprava sezony B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/season_player_bootstrap_service.py#L23-L75) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/season_player_bootstrap_service.py#L23-L75) a [mapování původu B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/season_player_bootstrap_service.py#L281-L321) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/season_player_bootstrap_service.py#L281-L321) přenášejí narození, kód i nationality, ale manual_override stačí pro přepis odvozené kategorie na manual. V A byly všechny čtyři uložené jako manual. Původ vytvoření a poslední zásah se tak mohou směšovat. [Kalendářní validace B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_initial_pool.py#L68-L95) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_initial_pool.py#L68-L95) bere W z Runu, hlídá věk před otevřením W1 a [bootstrap_calendar_player B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_initial_world.py#L196-L239) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_initial_world.py#L223-L266) zachovává údaje generované populace. Nesoulad s pevným W ručního vstupu ponechává 0011 částečné.

**D · Draft.** [Příprava populace B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_players.py#L580-L624) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_players.py#L580-L624) a adopce A rozlišují návrh celého světa a Save. F odmítá neplatné údaje ihned, zatímco s chybějící fyzikou pustí hráče dále. Přípravné návrhy z §9 nenahrazují samostatný neúplný profil. Pro 0033–0035 chybí výběr dvou různých operací nad týmž Draftem, průkaz lokálního bloku, červené indikace, nezávislé úspěšné operace a návratu po restartu.

**L · Lifecycle a pořadí.** [Populační a profesionální identita B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_lifecycle.py#L19-L55) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_lifecycle.py#L19-L55), [stav B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_lifecycle.py#L100-L148) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_lifecycle.py#L100-L148) a [postup B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_lifecycle.py#L224-L286) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_lifecycle.py#L224-L286) vážou stav k týdnu, evidují vstup na Tour a dále i ukončení. Populační identita sama nemá token. [Vznik tokenu B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/initial_world.py#L168-L196) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/initial_world.py#L168-L196) pracuje s identitou, narozením a zdrojem. [Rankingová vazba B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_native_ranking_bridge.py#L108-L147) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_native_ranking_bridge.py#L136-L176) pracuje s tokenem. Chybí důkaz platnosti každé změny statusu a neměnnosti tokenu či bodů přes přestup, opravu údajů, Fork a Replay.

### S · Uložený profil versus vstup do zápasu

V DB sondy U měla u všech p1–p4 komponenta initial_world sedm hodnot, player_lifecycle týdny narození 8/8/9/9 a player_sporting_state samostatných 57, potential 174 a typ Standard. [derive_bootstrap_record B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/sporting_bootstrap.py#L20-L74) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/sporting_bootstrap.py#L20-L74) odvozuje hodnoty z původních skupin, [sportovní záznam B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/sporting.py#L136-L192) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/sporting.py#L285-L340) a [prospect B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/prospect_sporting_profile.py#L58-L97) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/prospect_sporting_profile.py#L58-L97) dokládají širší model. [Pokračující zápas B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_continuation_match.py#L115-L127) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_continuation_match.py#L115-L127) projektuje sportovní záznam s profilem do zápasu. [Sloty B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/simulation_slots.py#L181-L238) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/simulation_slots.py#L181-L238) poskytují další část stavů. Není doložena úplnost pro každou operaci a každý původ.

Na obou pinech jsem spustil [test_real_calendar_match_manual_save_restart_and_exact_engine_replay B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_calendar_standalone_match_flow.py#L24-L130) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_calendar_standalone_match_flow.py#L24-L130), pouze parametr clock1, W80, začátek 37, rok 2100, tři sezony v nastavení. Čtyři hráči, první týden, seed 418, přes 20 událostí rally, stejný retry, změněný seed 419 vyvolal 409, Save, restart a přesný Replay zápasu. [Vstup B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_authoritative_simulation.py#L985-L1066) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_authoritative_simulation.py#L985-L1066) → [simulate B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_standalone_match_service.py#L138-L199) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_standalone_match_service.py#L138-L199) → [calendar_engine_player B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_engine_player.py#L5-L25) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_engine_player.py#L5-L25) → [Player B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/models.py#L24-L40) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/models.py#L24-L40). Tato cesta umí skutečně hrát ze sedmi hodnot bez vynucení úplného 57prvkového jádra. Rozpor 0025 spočívá v požadavku na **uložený vstup**, nikoli v použití podmnožiny při úderu. Ruka, výška a váha se nedostávají ani do projekce pro styl a gameplan, účinky 0071–0076 chybějí. Bez jejich variace nelze posoudit výhodu 0077–0078. Samotnou definici [pomocného adaptéru](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_fax_v03_season.py#L428-L444) nepovažuji za doklad jeho použití.

### R · Původ a veřejná identita

A kontroluje [existenci kódu a přidělení ID B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/initial_player_pool_service.py#L374-L393) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/initial_player_pool_service.py#L374-L393), ale A2 ukazuje rozdílnou nationality. [Narození B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_prospect_birth.py#L178-L221) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_prospect_birth.py#L178-L221) a [identita kariéry B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/native_career_identity.py#L15-L36) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/native_career_identity.py#L15-L36) spojují profil s jedním kódem. V C rovněž [vstup](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_creation.py#L77-L92) a [založení](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_creation.py#L361-L425). Země tedy zůstává dohledatelná, ale U přebírá pro veřejný profil kód ze zdrojového hráče. S současně předává nationality. Nejsou tu dvě autority se stabilním origin_country_id a právě jednou verzovanou sportovní identitou v každém týdnu. Ani dvě různá textová pole v A2 tuto funkci neplní. G navíc umožní na C použít country_code bez vyhledání země. U 0254 jde o dílčí možnost zadat počáteční zemi, nikoli prokázanou reprezentaci.

**W · World a Neutral.** Kontrola F, R, U, G, přihlášky H a přechodu Z neukázala místo pro typované WRL/NTL, důvod, schválení, počátek, návrat ani symbol. [Označení neutral setup](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/fax_neutral_setup.py#L1-L7) se týká založení světa. World jako název světa, World Tour nebo kód země není dobrovolná identita. A odmítlo nenakonfigurované kódy. Chybějící nationality může převzít country_code, který je na vstupu povinný. Není zde automatické vytvoření statusu z prázdné či neznámé hodnoty, ale ani validace všech potřebných hráčů vůči reprezentaci. Proto 0116–0121 částečné. K ověření zákazů 0109–0115, výjimek a rovnosti odměn je potřeba skutečný typ World a Neutral, pokus vytvořit u nich zemi, následný start a přepočet všech výstupů. U 0159–0165 a 0191–0193 je potřeba samostatný test nominace, uzamčení sestavy a týmového výsledku.

**Z · Změna a její odmítnutí.** [Sezonní override B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/manual_player_overrides_service.py#L139-L164) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/manual_player_overrides_service.py#L139-L164), editace F a G ani [přechod týdne B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_tour_service.py#L1390-L1433) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_service.py#L1418-L1461) nenesou kariérní přestup. [CalendarTourTransition B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/calendar_tour.py#L317-L336) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_tour.py#L405-L424) a [CalendarTourState B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/calendar_tour.py#L433-L453) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_tour.py#L521-L541) ukládají věk, retirement, profesionální rozhodnutí a vazby na sportovní data. V těchto tocích není detailní simulace osobní historie ani požadovaná abstraktní událost občanství či vazby, evidence posledního závazného startu, stav žádosti, čekání, kontroly limitu nebo rozhodnutí FAX. Z toho plynou absence kladných schopností. Zákazy a podmíněné výjimky vyžadují skutečný případ. Chybějící tlačítko a chyby 422 z A2 nebo 409 z G nic nedokazují o 0255–0260. Potřebný důkaz je pokus o druhou Country v běžící akceptační kariéře, přesný důvod a porovnání identity, historie, eligibility, revize a nezapsaných změn před i po restartu. Budoucí model ověřit odděleně v týdnech +121 a +122 od startu, s novým startem i pouhou individuální vlajkou.

### H · Co lze historicky připsat hráči a zemi

[TournamentEntryApplication B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/entry_field.py#L31-L49) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/entry_field.py#L31-L49) ukládá ID, okno a token. Sama přihláška ještě není start. U [NativeCanonicalTournamentResult B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/native_canonical_knockout.py#L198-L220) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/native_canonical_knockout.py#L273-L295) je seznam účastníků, los, zápasy a jejich vazby. Vlastní projekce S nese řetězec nationality. Chybí snapshot typu a verze reprezentace při účasti i výsledku. Ani zdrojový otisk nevytvoří chybějící význam. G uchovalo minulou exhibici, což je jen dílčí důkaz 0170.

[Identita k okamžiku B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_tour_player_career.py#L89-L108) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_player_career.py#L89-L108) a [timeline B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_tour_player_career.py#L150-L262) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_player_career.py#L154-L266) omezují dostupné žebříčky časem, vylučují předčasnou kariéru, sčítají tituly, účasti a kariérní maximum podle ID. Kód u profilu je stále z téhož zdrojového hráče. [Historie zemí B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/country_saved_match_records.py#L130-L207) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/country_saved_match_records.py#L130-L207) doplňuje identity po dávkách přes [Saved identity B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_home_player_identity.py#L77-L121) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_home_player_identity.py#L77-L121), [agregace B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_country_records_read_model.py#L90-L135) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_country_records_read_model.py#L90-L135) počítá podle kódu. [get_player B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/country_player_standings.py#L87-L117) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/country_player_standings.py#L87-L117) při různých jménech stejného ID ve vstupních důkazech vyhodí chybu. Riziko je podmíněné, nebylo vyvoláno legitimním přejmenováním během kariéry.

Na obou spuštěn [test_country_match_history_distinguishes_real_saved_calendar_from_pre_save_history B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_country_saved_match_records_api.py#L54-L87) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_country_saved_match_records_api.py#L54-L87). Po přímé přípravě, Save a restartu odlišuje starší prázdnou revizi a připravený aktuální stav. Obě mají nulu odehraných zápasů. Pro 0168–0174 a 0178–0196 zbývá dvojice skutečných edic před a po změně, kontrola původního losu, zemí, ocenění a historických i aktuálních součtů včetně Neutral a World a nezávislé kontroly v Replay.

**T · MSA Tour.** [TourLevel B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/models.py#L18) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/models.py#L18), [mapování B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/models.py#L343-L355) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/models.py#L343-L355) a [kalendář B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/season_calendar_service.py#L319-L323) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/season_calendar_service.py#L319-L323) přiřazují World a Elite edici. [professional_ranking_players B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/calendar_tour.py#L888-L910) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_tour.py#L1026-L1046) vychází z profesionálního statusu a ID bez trvalého zařazení do úrovně. Viz i [nativní vstup](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/native_entry_portfolio_slot.py#L47-L61). Nelze tím potvrdit sjednocení všech čtyř úrovní, dvě konkrétní přihlášky stejného hráče s odlišnými podmínkami, ani vyloučit abstraktní reprezentaci Challenger a Development v jiném balíčku.

**Noční kontext.** [Zpráva N o C](https://github.com/Jasmetk0/squash-tour-beta/blob/bb75d533845bf3863c2318c6d0d444701c3a9203/docs/coordination/GEN2_OVERNIGHT_RESULTS_2026_12_23.md#L64-L74) uvádí 1 040 hráčů, přípravu S0 a dvě odehrané sezony S1/S2. Úplný Replay byl přerušen při paměťové hranici, hlášené maximum 8 199,96 MiB. Neměřil jsem jej znovu. [Samostatné výsledky Managed](https://github.com/Jasmetk0/squash-tour-beta/blob/bb75d533845bf3863c2318c6d0d444701c3a9203/docs/coordination/GEN2_OVERNIGHT_RESULTS_2026_12_23.md#L35-L45) nelze přenést na jinou konkrétní chybu 409 nebo na správnost profilů.

## Samostatné otevřené PR

Stav k 23. 12. 2026 na uvedených headech. Vztahuje se jen na řádky s příslušným klíčem. **Ø** v inventuře znamená, že jsem samostatnou změnu nepřiřadil. Žádný z níže uvedených stavů nezvyšuje audit ani ověření B nebo C.

| Klíč a revize | Stav v rozsahu ID | Zdůvodnění a mez |
|---|---|---|
| P58 [#2058](https://github.com/Jasmetk0/squash-tour-beta/pull/2058) [a57380a0c41c9400fa876cd948ab770dd2e8fa00](https://github.com/Jasmetk0/squash-tour-beta/commit/a57380a0c41c9400fa876cd948ab770dd2e8fa00) | PARTIAL 0002–0003, 0025–0028 | [Saved sporting profile](https://github.com/Jasmetk0/squash-tour-beta/blob/a57380a0c41c9400fa876cd948ab770dd2e8fa00/src/beta_engine/application/saved_player_sporting_profile.py#L62-L86) přidává dostupná data do Adminu. Čtení stavu není požadavek na vstup každé simulace ani plná historie. |
| P60 [#2060](https://github.com/Jasmetk0/squash-tour-beta/pull/2060) Draft [41da40f93676a70e12ff0b1f186842a47e2de003](https://github.com/Jasmetk0/squash-tour-beta/commit/41da40f93676a70e12ff0b1f186842a47e2de003) | PARTIAL 0002–0003, 0025–0028 | [Historické hodnoty](https://github.com/Jasmetk0/squash-tour-beta/blob/41da40f93676a70e12ff0b1f186842a47e2de003/src/beta_engine/application/saved_player_sporting_history.py#L31-L95) z dostupných Saved bodů. Není prokázán každý týden, fyzické změny ani reprezentace. |
| P63 [#2063](https://github.com/Jasmetk0/squash-tour-beta/pull/2063) [2d808469d1a7e46a946cd10fdbcdc1ed824f290d](https://github.com/Jasmetk0/squash-tour-beta/commit/2d808469d1a7e46a946cd10fdbcdc1ed824f290d) | PARTIAL 0002–0003 | [Příprava editace na nativním Forku](https://github.com/Jasmetk0/squash-tour-beta/blob/2d808469d1a7e46a946cd10fdbcdc1ed824f290d/src/beta_engine/application/native_fork_player_attributes.py#L11-L75) pro vybrané atributy. Chybí celý profil a změna identity v čase. |
| P70 [#2070](https://github.com/Jasmetk0/squash-tour-beta/pull/2070) [0065c8976cf63fcd952d599c356af7eb61143b4e](https://github.com/Jasmetk0/squash-tour-beta/commit/0065c8976cf63fcd952d599c356af7eb61143b4e) | PARTIAL 0002–0003 | [Saved ranking a finále](https://github.com/Jasmetk0/squash-tour-beta/blob/0065c8976cf63fcd952d599c356af7eb61143b4e/src/beta_engine/application/saved_player_profile.py#L154-L178) rozšiřují čtení, bez důkazu historické země. |
| P76 [#2076](https://github.com/Jasmetk0/squash-tour-beta/pull/2076) Draft [1a7af1e3a9670ac1bf7eefaf7812e1f7f62d8a62](https://github.com/Jasmetk0/squash-tour-beta/commit/1a7af1e3a9670ac1bf7eefaf7812e1f7f62d8a62) | NOT YET AUDITED 0002–0003 | [Integrační scénář](https://github.com/Jasmetk0/squash-tour-beta/blob/1a7af1e3a9670ac1bf7eefaf7812e1f7f62d8a62/tests/api/test_native_fork_manual_player_attribute.py#L122-L171) na jednom Forku. Samotný test neprokazuje běh na žádném ze dvou pinů. |
| P8 [#2081](https://github.com/Jasmetk0/squash-tour-beta/pull/2081) [7fa19b9fcff512856b337bd57471959353283590](https://github.com/Jasmetk0/squash-tour-beta/commit/7fa19b9fcff512856b337bd57471959353283590) | PARTIAL pro přiřazená ID kromě 0025–0028 a 0127. Pro 0025–0028 NOT YET AUDITED, 0127 NOT IMPLEMENTED v přechodu balíčku do Runu | Níže rozlišuji zdrojovou definici, import a možnosti běhu. |
| P5 [#2258](https://github.com/Jasmetk0/squash-tour-beta/pull/2258) Draft [53814bb3d563da2810004f0cb7cf44eaca27f28e](https://github.com/Jasmetk0/squash-tour-beta/commit/53814bb3d563da2810004f0cb7cf44eaca27f28e) | NOT YET AUDITED 0261–0267 | [Matice FAX](https://github.com/Jasmetk0/squash-tour-beta/blob/53814bb3d563da2810004f0cb7cf44eaca27f28e/docs/coordination/packages/PHASE9_GEN2_PACKAGE_ACCEPTANCE.md#L48-L59) popisuje rozsah akceptace. Číslo 80 překonalo D06, [ATP](https://github.com/Jasmetk0/squash-tour-beta/blob/53814bb3d563da2810004f0cb7cf44eaca27f28e/docs/coordination/packages/PHASE9_GEN2_PACKAGE_ACCEPTANCE.md#L12) odpovídá D01. |
| P6 [#2256](https://github.com/Jasmetk0/squash-tour-beta/pull/2256) Draft [a0f19c7eec16f34934017f5c7bae97e42838821e](https://github.com/Jasmetk0/squash-tour-beta/commit/a0f19c7eec16f34934017f5c7bae97e42838821e) | NOT YET AUDITED 0035 | [Nastavit později](https://github.com/Jasmetk0/squash-tour-beta/blob/a0f19c7eec16f34934017f5c7bae97e42838821e/SQUASH_ENGINE_MASTER_VISION.md#L4758-L4766) se týká turnaje, D09 zachovává validaci operace. [Historické měření](https://github.com/Jasmetk0/squash-tour-beta/blob/a0f19c7eec16f34934017f5c7bae97e42838821e/docs/coordination/PHASE9.md#L20-L30) nedokládá červenou blokaci hráče. |
| P9 [#2386](https://github.com/Jasmetk0/squash-tour-beta/pull/2386) Draft [624afd21b16f9e49d8d7bb0d870b6df7a357800e](https://github.com/Jasmetk0/squash-tour-beta/commit/624afd21b16f9e49d8d7bb0d870b6df7a357800e) | NOT YET AUDITED 0025–0028 | [Nález 8](https://github.com/Jasmetk0/squash-tour-beta/blob/624afd21b16f9e49d8d7bb0d870b6df7a357800e/docs/coordination/INDEPENDENT_ARCHITECTURE_AUDIT_2026_12_22.md#L256-L276) na jiném základu #2371 `84ddcd2d766e9634f12069e62759d7a99fd499e5` upozorňuje na růst mladých asi o bod za deset sezon proti rozdílům věkových skupin. Průřez kohortami neudává předepsanou křivku jednotlivce. [Meze](https://github.com/Jasmetk0/squash-tour-beta/blob/624afd21b16f9e49d8d7bb0d870b6df7a357800e/docs/coordination/INDEPENDENT_ARCHITECTURE_AUDIT_2026_12_22.md#L629-L634) výslovně vylučují většinu Vieweru a použitelnost. D08 trvá. |

**P8 podrobně.** [PlayerDefinitionPayload](https://github.com/Jasmetk0/squash-tour-beta/blob/7fa19b9fcff512856b337bd57471959353283590/src/beta_engine/domain/player_packages.py#L150-L165) obsahuje složky jména i nickname, narození, původ, reprezentaci, tři ruce, rozměry a baseline. [Důvod je neprázdný text bez pevného výčtu.](https://github.com/Jasmetk0/squash-tour-beta/blob/7fa19b9fcff512856b337bd57471959353283590/src/beta_engine/domain/player_packages.py#L104-L108) [Kontrola úplnosti](https://github.com/Jasmetk0/squash-tour-beta/blob/7fa19b9fcff512856b337bd57471959353283590/src/beta_engine/domain/player_packages.py#L222-L247) připouští rozpracovanost, typ a důvod pro World a FAX Neutral. [Kontrola referencí](https://github.com/Jasmetk0/squash-tour-beta/blob/7fa19b9fcff512856b337bd57471959353283590/src/beta_engine/domain/player_packages.py#L327-L340) zakazuje country_ref reprezentace pro oba typy. [Validace a složení jména](https://github.com/Jasmetk0/squash-tour-beta/blob/7fa19b9fcff512856b337bd57471959353283590/src/beta_engine/domain/players/player_package_runtime.py#L148-L204) zachovává mapování ID, imported, aktivní stav, původ a oddělenou reprezentaci, ale přijímá jen Country. [Náhled](https://github.com/Jasmetk0/squash-tour-beta/blob/7fa19b9fcff512856b337bd57471959353283590/src/beta_engine/application/player_package_runtime.py#L186-L217) uvádí výslovně vypnutý postup Tour i World/Neutral. To omezuje sílu důkazů k dlouhodobé identitě, časové platnosti i zákazům u World/Neutral.

Převzato z §9 P8, [záznam jobu z 12. 12.](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48974565683/job/150632846362) na merge `126ae1b55046caaad43bbb0d5a26b2714c823430`, Chromium Linux, české CSV a anglické XLSX. Oprava neplatné výšky na 181 při zachování váhy 74, osm po Save a restartu. Jiný strom než head P8, bez důkazu účinku fyziky v zápase nebo ve Vieweru.

## Kritické hodnocení

Můj úsudek k uvedeným ID, oddělený od rozhodnutí a počtů. Dopady nepozorované přímo označuji jako rizika.

| ID | ARCH | UX Admin | UX Viewer | Desítky sezon |
|---|---|---|---|---|
| 0001–0035, 0054–0085 | ID a Saved revize jsou použitelný základ. Odlišná jádra zápasu a populace dovolí obejít povinná pole. | Editor umí odmítnout nepovolené pole, ale u povinné ruky nenabízí cestu k opravě. Návrh světa mate při hledání osobního Draftu. | Chybí fyzické údaje platné k týdnu. Přiznání nedostupné historie je správné. | Při každé změně hráče hrozí zbytečné kopírování stejných údajů. Porovnat velikost a čtení úplných verzí a změn při stejném Replay. |
| 0036–0053, 0086–0097, 0268–0273 | Cílení podle ID drží. Formátování kolizí a věku postrádá společný zdroj. | Viditelné ID pomáhá opravě omylu. Rok narození nelze bezpečně nahradit věkem. | Čtyři totožné názvy odkazů komplikují i hlasovou navigaci. Bez portrétů je slovní rozlišení zásadní. | Rozlišení počítané jen na stránce by mohlo kolísat při stránkování. Měřit i hledání v archivu se shodou napříč ročníky. |
| 0098–0174, 0178–0196 | Řetězec země nepostačí k reprodukci historické vlajky. Čtení identity na headu vytváří riziko zpětného připsání. | Správce nemá z kódu jak odlišit pipeline, reprezentaci a příčinu neutrality. | V profilu schází historie i význam WRL a NTL. Potlačení interního OVR v C odstraňuje konkrétní omyl B. | Dávkování identit šetří velikost požadavku, počet načtení však roste. Testovat 1, 25 a 50 sezon, více větví a změny názvů. |
| 0175–0177, 0197–0260 | Chybí časový stav žádosti i prokazatelný zákaz pro první vydání. | Oprava dat, pokus o přestup a rozhodnutí FAX potřebují odlišitelný výsledek. | Předčasně oznámená změna by mohla prozradit budoucnost nebo pozměnit starý profil. | Vzácné události běžný dlouhý Run nemusí zasáhnout. Doplnit řízené případy ve větvi a nezávislou rekonstrukci. |
| 0261–0267 | Přiřazení úrovně edici zachovává jednu kariéru. | Chybí důkaz vysvětlení různých podmínek přihlášky. | Původ hráče na obrazovce U sám nevysvětluje dostupné okruhy. | Ověřit součet bez duplicit při střídání úrovní ve stejné sezoně a po archivaci. |

## Nálezy a pořadí dalšího ověření

- **FIND-10-001 · vysoká** — U a A, B předává interní OVR do veřejného seznamu, detailu i průměru země. C jej v těchto odpovědích skrylo. Prioritou jsou další trasy včetně srovnání, řazení, exportu a staré revize. Vazba na §2.
- **FIND-10-002 · vysoká** — 0007–0018, 0025, 0054–0060, F a S. Úspěšná adopce i simulace s neúplným jádrem. Doložit stejnou kontrolu před zápasem přes obyčejný Admin i Gen II a před příslušnou hromadnou operací.
- **FIND-10-003 · vysoká** — 0012–0015, 0098–0100, 0166–0167, R, A2, G a H. Text země v seznamu a nationality ve vstupu mohou označovat různé věci. C přijímá také kód bez reference. Pro historický výsledek nelze bezpečně určit typ reprezentace. Při různých jménech téhož ID navíc hrozí odmítnutí agregace.
- **FIND-10-004 · vysoká** — 0037–0043, U. Čtyři shodné popisky mají správné URL, uživatel může otevřít jinou kariéru, než zamýšlel. Opakovat v hledání, nominaci, losu a užším mobilním rozložení.
- **FIND-10-005 · vysoká důkazní mezera** — 0255–0260, Z. Chybí cílený průchod odmítnutím změny země. Nelze vyhlásit ani shodu, ani porušení na základě chyby jiné operace.
- **FIND-10-006 · střední** — 0082–0097, U. Výchozí celé roky fungují ve vzorku, problém představují chybějící režimy a časová platnost. Ověřit spolu s hranicí viditelnosti budoucích juniorů.

## Návrhy k rozhodnutí

Žádný z návrhů nemění Master, pravidla světa ani cíle kalibrace.

- **PROPOSAL-10-001.** Udržovat neměnné ID a původ, změny jména, fyziky a reprezentace ukládat v oddělených časových řadách. K účasti a výsledku připojit ověřitelný odkaz na neměnnou verzi včetně tehdejšího symbolu. Zjednoduší historické výpisy, přidá kontrolu překryvů a referencí při Forku. Stačí uzavřená verze v témže archivu, nebo má být snapshot soběstačný i po exportu?
- **PROPOSAL-10-002.** Sdílet pravidlo tvorby popisku v seznamu i v přístupném názvu odkazu. Konflikty počítat nad celou povolenou výsledkovou sadou před stránkováním. Ubyde omylů bez odhalení budoucích hráčů, přibude výpočet při filtrování. Jak vymezit seznam při živém hledání a různých filtrech?
- **PROPOSAL-10-003.** V Adminu oddělit opravu zdrojového profilu od kariérní žádosti a před operací zobrazit chybějící pole s odkazem na opravu. Zásah bude dohledatelný, přibude další uživatelský krok. Jak má správce poznat, které již uložené verze se opravou nesmějí změnit?
- **PROPOSAL-10-004.** Veřejný profil sestavovat z výslovně povolených polí stejné revize a týdne, centrálně formátovat věk a u odmítnutí vysvětlit nedostupnost bez úniku existence budoucího hráče. Cena je další údržba veřejné projekce a souběžné kontroly všech čteček. Má nepřístupná identita a neexistující ID dostat navenek stejnou odpověď?
- **PROPOSAL-10-005.** Nad uchovanými výsledky měřit čas otevření profilu, paměť a počet dotazů s odvoditelným indexem podle větve, revize, hráče a týdne. Porovnávat se čtením bez indexu, včetně úplného Replay. Přínosem je rychlejší historie bez ztráty důkazů, cenou obnova indexu. Které interaktivní čtení má mít přednost při měření 25 a 50 sezon?

## R10 · Došetření všech zbývajících evidovaných pravidel (23.12.)

**R10CORE.** Oba piny deklarují `GenerationSource` / `SourceGeneration` s hodnotou imported ([B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/initial_pool.py#L27-L37) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/initial_pool.py#L27-L37)), bootstrap přenáší provenienci; žádný skutečný import kanonického hráče s tímto zdrojem nalezen (viz §9 R09 import, neplést s manual overrides CSV). Proto P. Custom create má striktní povinné hodnoty, zvlášť nationality, ale ne úplná pole M1714–28. Nedokončený lokální formulář ani návrh generace není uložený neúplný Player Draft s lokální červenou blokací příslušné operace (§25 D09 je Edition, ne Player). A2, U, S již skutečné omezené důkazy; žádné výškové/hmotnostní vstupy v kanonickém zápasu, proto ani mechanismus nezávislých výhod/nevýhod neexistuje. Historické fyzické údaje nejsou vydávány z dnešní hodnoty v U, ale nejsou modelovány/showable; P, nikoli PASS. G konkrétní změna nationality v oddělené exhibici zachovala ID a starý zápas, ne Official změna reprezentace.

**R10REP.** Nová cílená statická kontrola obou stromů src/web: nesledují typed Sporting Representation, World Select či kariérní country-transfer authority. Country code + nationality jsou řetězce, nikoli invariant verzované identity. [Lifecyle B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_lifecycle.py#L19-L55) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_lifecycle.py#L19-L55) nese ID, narození, věk a source fingerprint; žádná časová reprezentace. A a G již konkrétně odlišily odmítnutý neznámý kód v legacy poolu a přijetí WRL/NTL/UNK jako obyčejných třípísmenných kódů v C exhibit. N pro potřebný typ a jeho zákaz country/federace/území/populace, ne tvrzení, že reálná World země již vznikla; ani nepřítomnost týmové soutěže není důkaz pravidla World Select (§26, budoucí týmová vrstva). Individuální body, tituly a kariérní high se obecně počítají podle ID (L/H, §18/19/21), nikoliv nationality. Proto P pro rovnost a pokračování bodů, generic prize money může rovněž pracovat podle ID, ale chybí skutečné typed World/Neutral, případ změny a úplný native payout. G omezeně zachová starý match context; Saved draw/Ranking immutable (§7/15/18), nikoliv starou skutečnou vlajku/symbol s verzovanou reprezentací. Country records H agregují kódy a nemají separátní World/Neutral ani origin routing; N pro tato pravidla. Absence řízeného přestupu není kalibrovaná vzácnost ani pravděpodobnost nula schválená Masterem. Zákazy a podmínky čekání, eligibility/nomination/approval nemají svůj stav ani authority; P pouze běžné pokračování individuální hry podle ID, nikoliv přechod ve stavu čekání. Nevydávat je za současné incidenty.

**R10GUARD.** §31 PAQ-143 požaduje explicitní atomické odmítnutí pozdější Country→Country v prvním vydání. C native manual roster update jen samostatná exhibice ([native_empty](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_empty.py#L296-L320)), generic legacy pool edit má oddělený `InitialPoolPlayerUpdate` povolující nationality, ne country_code a kariérní eligibility ([B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/initial_pool.py#L181-L203) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/initial_pool.py#L181-L203)). Signed population/owned Saved gates (§7/9) jsou dílčí ochrana identity/history, ne prokázaný zákaz s přesným důvodem a unchanged eligibility; P 0255/57–60, N 0256. FIND-10-005 zůstává acceptance evidence gap, nelze tvrdit skutečné porušení či V. Po zavedení typed modelu cílený odmítnutý příkaz v běžné native kariéře, porovnat ID, historii, eligibility, Saved a draft po restartu; ne opakovat G nebo A2.

**R10TOUR.** 0264/65 N kodifikace společných Challenger/Development úrovní v produkčním TourLevel (World/Elite only), ne tvrzení, že katalog nemá nižší názvy; viz §14 R14F2 a §26. D06 76 World Tour není nižší ecosystem a summary-only autorita stále chybí.

**Priorita auditora (nikoli scope decision):** Dříve než zvlášť simulovat migraci či týmové nominace, zavést minimální immutable origin + typed Country/World/Neutral + effective-week version a neměnné odkazy ve skutečné účasti a výsledku; odmítnout neúplný simulační profil ve společné authority a odlišit opravu před startem od pozdějšího přestupu. Tím zabráníme historické misattribution hned u první dlouhé kariéry. Přesná fyzická matematika otevřená; nedovozovat z absence vliv na sportovní výsledek. Žádné nové testy ani V: využity A/U/G/S/H a navazující §5/7/9/14/18/21/26.
