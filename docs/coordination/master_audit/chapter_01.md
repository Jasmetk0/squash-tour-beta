# 01 · Hlavní vize a rozsah produktu

[Rejstřík](chapter_index.md) · [Metodika](README.md) · [Piny a rozhodnutí](source_registry.md) · [M 261-L325](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L261-L325)

**Co funguje.** Na obou pinech proběhl zápas dvou ručně vytvořených hráčů, uložení a obnova. Na C navíc přes samostatný nativní proces. **Co zůstává otevřené.** Plná referenční sezona z běžného Adminu, opakovatelnost dlouhé kariéry a obecná použitelnost uložených bodů pro větvení.

93 položek, 5 otevřených. Audit B 10/88 (11,4 %), C 20/88 (22,7 %). Ověřeno B 1/88 (1,1 %), C 1/88 (1,1 %). Částečně doloženo B 9, C 19. Zbývá posoudit B 78, C 68. Jediná plně ověřená položka je úzce vymezená MA-01-0011. Nezahrnuje úplnou správnost sportovních pravidel, realistickou kalibraci ani ovládání myší.

## Čtení tabulek

M je číslo řádku Masteru v90 na B i C, čárka spojuje více výskytů. Značka a časový rozsah se dědí ze záhlaví. Zápis `B / C` v důkazech odděluje cesty. Společný klíč platí pro oba piny. `Ø` znamená bez přiřazeného důkazu, `≠` blízký důkaz, který nestačí pro závěr. Ve sloupci PR znamená `Ø` stav NOT YET AUDITED bez přiřazeného samostatného PR. R2, R6 a W mají samostatný záznam níže. Prázdná evidence není zjištěná absence. Další kontrola pro neprověřený řádek musí posoudit jeho podmínku i výjimku v odkazované části Masteru.

## 1.1 · Cílové funkce

[M 263-L276](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L263-L276). Cílový rozsah FAX. Pro první pre-alphu platí [M 6411-L6426](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6411-L6426) a D01, D06–08. Celé dějiny nejsou jednorázový výsledek. Podmínka rozšířených 50 sezon se neposuzuje jako povinných 25. Plné veřejné weby zůstávají cílem i při odkladu z první pre-alphy ([M 337](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L337)).

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-01-0001 | 265 | Dlouhodobě simulovat profesionální svět FAX · §17, §31.41 | PARTIAL | PARTIAL | T1 / F | R6 |
| MA-01-0002 | 265 | Spravovat tento svět v průběhu historie · §2–3, §25 | PARTIAL | PARTIAL | T1+T3 / G1+F | R6 |
| MA-01-0003 | 267 | Generovat země · §4.3, §5.1 | NOT YET AUDITED | NOT YET AUDITED | T1≠ | Ø |
| MA-01-0004 | 267 | Generovat populaci zemí · §5.1–2 | NOT YET AUDITED | NOT YET AUDITED | T1≠ | Ø |
| MA-01-0005 | 267 | Generovat po sobě jdoucí hráčské ročníky · §9.2, §9.8 | NOT YET AUDITED | NOT YET AUDITED | T1≠ / N1 | R2 |
| MA-01-0006 | 268 | Rozvíjet celé hráčské kariéry · §11–12, §21.5 | NOT YET AUDITED | NOT YET AUDITED | Ø / N1 | R2 |
| MA-01-0007 | 269 | Propojit turnajový kalendář se simulací · §6, §13.3 | NOT YET AUDITED | PARTIAL | Ø / F | R6 |
| MA-01-0008 | 269 | Zpracovat přihlášky do turnajů · §9.2, §15.1 | NOT YET AUDITED | PARTIAL | Ø / F+N1 | Ø |
| MA-01-0009 | 269 | Losovat startovní pole · §15.2–5 | NOT YET AUDITED | PARTIAL | Ø / F | Ø |
| MA-01-0010 | 269 | Odehrát kvalifikaci s návazností na hlavní soutěž · §15.5–8 | NOT YET AUDITED | NOT YET AUDITED | Ø / N1 | Ø |
| MA-01-0011 | 270 | Odehrát individuální zápas v Runu · §16–17, §31.41 | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | T1+T2 / T1+T2+G3 | Ø |
| MA-01-0012 | 270 | Simulovat celé kolo jako zvolený rozsah · §17.1 | NOT YET AUDITED | NOT YET AUDITED | Ø / F≠ | Ø |
| MA-01-0013 | 270 | Simulovat turnaj do uzavření · §17.2, §26.1 | NOT YET AUDITED | PARTIAL | Ø / F | R6 |
| MA-01-0014 | 270 | Simulovat týden do přechodu · §6.5–6, §17 | NOT YET AUDITED | PARTIAL | Ø / G1+F | Ø |
| MA-01-0015 | 270 | Odehrát sezonu včetně jejího uzavření · §6.8, §31.41 | NOT YET AUDITED | PARTIAL | Ø / F | R6 |
| MA-01-0016 | 270 | Simulovat celou padesátiletou historii · §31.37, §31.41 | NOT YET AUDITED | PARTIAL | Ø / F+N2 | W |
| MA-01-0017 | 271 | Vést žebříčky · §18 | NOT YET AUDITED | NOT YET AUDITED | Ø / N1 | Ø |
| MA-01-0018 | 271 | Vést statistiky · §21.1 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0019 | 271 | Vést rekordy · §21.3, §31.41 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0020 | 271 | Vést vzájemnou bilanci H2H · §21.2, §26.3 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0021 | 271 | Vést ocenění · §21.4 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0022 | 272 | Oddělit alternativní průběhy pomocí Runů · §3 | NOT YET AUDITED | PARTIAL | T3≠ / G1 | Ø |
| MA-01-0023 | 272 | Oddělit alternativní průběhy větvemi · §7.1–4 | PARTIAL | PARTIAL | T1+T3 / T1+T3 | Ø |
| MA-01-0024 | 272 | Umožnit alternativní průběh z checkpointu · §7.3, §7.7 | NOT YET AUDITED | NOT YET AUDITED | T3≠ / N1 | Ø |
| MA-01-0025 | 273 | Poskytnout pracovní prostředí Adminu · §2.3, §27 | PARTIAL | PARTIAL | T1+T3 / G1+F | R6 |
| MA-01-0026 | 274 | Zachovat ve Vieweru historickou pravdu · §6.3, §13.9 | NOT YET AUDITED | PARTIAL | Ø / G2+N1 | Ø |
| MA-01-0027 | 274 | Ve Vieweru povolit pouze čtení · §2.2, §7.2 | NOT YET AUDITED | PARTIAL | Ø / G2 | Ø |
| MA-01-0028 | 274 | Nabídnout více fiktivních veřejných webů · §23.5, §27.10 | NOT YET AUDITED | NOT YET AUDITED | Ø / G2≠ | Ø |
| MA-01-0029 | 274 | Sdílet mezi těmito weby data stejného Runu a času · §23.5, M5437 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0030 | 274 | Vést MSA jako hlavní oficiální web · §23.4–6 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0031 | 276 | Zapojit výsledek zápasu do světa a historie · §16.4, §21 | PARTIAL | PARTIAL | T1 / T1+F | Ø |

## 1.2 · Rozhodnutý sportovní rozsah a otevřená pravidla

[M 278-L294](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L278-L294). 0032–0036 platí globálně. 0037–0038 vymezují konfiguraci. 0039–0049 platí pro Official Run, od 0042 výhradně pro Team World Championship (TWC). Týmové soutěže jsou mimo první pre-alphu ([M 5878](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5878)). 0050–0054 zůstávají otevřené či odložené. Vyloučení žen, WSA a čtyřhry v §1.4 odkazuje na tatáž ID. Soutěže kontinentů nepřebírají automaticky formát TWC ani cyklus lichých let ([M 4852-L4858](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L4852-L4858)).

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-01-0032 | 280,282 | Omezit simulovaný sport na mužský squash i u převzatých světů · M5262, L7 | NOT YET AUDITED | NOT YET AUDITED | T1≠ / G3≠ | Ø |
| MA-01-0033 | 284,306 | Vyloučit ženský squash · M5262 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0034 | 284,306 | Vyloučit WSA i při rozporu se staršími dokumenty · §14 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0035 | 280,286 | Hrát jednotlivé zápasy jako dvouhru · M5262, §16 | PARTIAL | PARTIAL | T1+T2 / T1+T2+G3 | Ø |
| MA-01-0036 | 286,307 | Nepodporovat čtyřhru · M5262 | NOT YET AUDITED | NOT YET AUDITED | T2≠ / G3≠ | Ø |
| MA-01-0037 | 280 | Nenutit konkrétní soutěže Official Runu ostatním Runům · M226, M5260 | PARTIAL | PARTIAL | T2 / G1+G3 | Ø |
| MA-01-0038 | 280 | Nevnucovat ostatním Runům týmové a kontinentální formáty · M226, M5260 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0039 | 288 | V Official Runu pořádat mužský Team World Championship · M4796–98, M5878 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0040 | 288 | V Official Runu pořádat mužské týmové mistrovství každého kontinentu · M4852, M5878 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0041 | 288 | Sestavit týmové duely ze samostatných dvouher · §26.3–4 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0042 | 290 | TWC má přesně šest pozic dvouher v mezistátním duelu · M4800, M4830–34 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0043 | 290 | Každou dvouhru TWC hrát BO5 · M4800 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0044 | 290 | Hrát každý game TWC do 11 · M4800 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0045 | 290 | Game TWC vyžaduje náskok dvou bodů · M4800 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0046 | 292 | Při 3:3 nejdříve použít rozdíl setů ze všech šesti · M4834, M4838–40 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0047 | 292 | Teprve při rovnosti setů použít rozdíl míčů ze všech šesti · M4834, M4841 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0048 | 292 | Při úplné shodě rozhodne vítěz dvouhry jedniček · M4816, M4842 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0049 | 292,294 | Neodvozovat pořadí odehrání automaticky od #6 k #1 · M4846 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0050 | 294 | Formát celého týmového turnaje · M4844–46, skupiny a play-off | UNDECIDED | UNDECIDED | O | Ø |
| MA-01-0051 | 294 | Počet účastnických zemí · M4844–46, 32/48 je starší návrh | UNDECIDED | UNDECIDED | O | Ø |
| MA-01-0052 | 294 | Kvalifikace týmů · M4844–46, nevzít individuální výchozí pravidlo | UNDECIDED | UNDECIDED | O | Ø |
| MA-01-0053 | 294 | Konkrétní kalendářní týdny · M4844–46, lichý rok už určen M4798 | UNDECIDED | UNDECIDED | O | Ø |
| MA-01-0054 | 294 | Časové pořadí šesti dvouher · M4844–46, nezaměnit se sestavou M4816 | UNDECIDED | UNDECIDED | O | Ø |

**Hraniční případ pro 0042–0048.** Šest pozic neznamená šest odehraných zápasů. Z pěti způsobilých hráčů se podle původního rankingového snapshotu obsadí #1 až #5. Na #6 zbývá viditelné technické W/O. Pro tým znamená 3:0 na sety a 33:0 na míče pro soupeře. Hráči nepřibývá individuální výhra, prohra, H2H ani délka zápasu. Při 3:3 rozhoduje rozdíl setů, pak míčů, pak vítěz na #1. Nezaměnit pevné párování s pořadím odehrání. Podrobnosti náhrad, kapacity, sankcí a statistik patří samostatně §26.3 ([M 4802-L4846](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L4802-L4846)). Ověření běžné dvouhry T2 ani G3 tyto body nepokrývá.

## 1.3 · Rozhodnuto pro současný produkt

[M 296-L300](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L296-L300). Uživatelská role a režim práce jsou různé pojmy. Označení operátora, původ požadavku ani ochranný parametr zápisu nejsou samy o sobě uživatelským účtem.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-01-0055 | 298 | Cílit na jednoho uživatele · M5264 | PARTIAL | PARTIAL | T3 / G1 | Ø |
| MA-01-0056 | 300 | Nevytvářet uživatelské účty · M5264 | NOT YET AUDITED | NOT YET AUDITED | T3≠ / G1≠ | Ø |
| MA-01-0057 | 300 | Nezavádět uživatelské role · M5264, §2 | NOT YET AUDITED | NOT YET AUDITED | T3≠ / G1≠ | Ø |
| MA-01-0058 | 300 | Nevyžadovat přihlášení uživatele · M5264 | PARTIAL | PARTIAL | T3 / G1+G2 | Ø |

## 1.4 · Výluky a hranice současné verze

[M 302-L322](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L302-L322). M304 vymezuje časový rozsah celého seznamu M306–316. 0059–0070 tvoří čtyři samostatné skupiny po třech zákazech. 0071–0073 popisují dovolenou výjimku, nevytvářejí povinnost konkrétního tréninkového modelu. Platy a osobní účetnictví se liší od prize money a měny výstupu. Hodnotu 0–10 upřesňuje §19.2 pro testovací pre-alphu, přesné váhy jsou mimo tento požadavek.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-01-0059 | 308,318 | Trenér – vyloučit jako samostatnou entitu · §11, M318 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0060 | 308,318 | Trenér – vyloučit jako samostatný bonus · §11, M318 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0061 | 308,318 | Trenér – vyloučit jako simulovaný vztah · §11, M318 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0062 | 308,318 | Podpůrný tým – vyloučit jako samostatnou entitu · §11, M318 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0063 | 308,318 | Podpůrný tým – vyloučit jako samostatný bonus · §11, M318 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0064 | 308,318 | Podpůrný tým – vyloučit jako simulovaný vztah · §11, M318 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0065 | 308,318 | Agent hráče – vyloučit jako samostatnou entitu · §11, M318 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0066 | 308,318 | Agent hráče – vyloučit jako samostatný bonus · §11, M318 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0067 | 308,318 | Agent hráče – vyloučit jako simulovaný vztah · §11, M318 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0068 | 308,318 | Tréninkové centrum – vyloučit jako samostatnou entitu · §11, M318 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0069 | 308,318 | Tréninkové centrum – vyloučit jako samostatný bonus · §11, M318 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0070 | 308,318 | Tréninkové centrum – vyloučit jako simulovaný vztah · §11, M318 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0071 | 318 | Výluka připouští abstraktní vývoj bez samostatné infrastruktury · §11 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0072 | 318 | Výluka připouští abstraktní tréninkový vliv bez samostatné infrastruktury · §11 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0073 | 318 | Výluka připouští abstraktní přípravu hráče bez samostatné infrastruktury · §11 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0074 | 309 | Vyloučit osobní sponzory · §19.2 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0075 | 309 | Vyloučit smlouvy se značkami · M3922 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0076 | 310 | Nezavádět platy hráčů · M3922 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0077 | 311 | Neodečítat cestovní náklady · §5.5, M3922 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0078 | 311 | Neodečítat ubytování · §19.2 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0079 | 311 | Neodečítat náklady turnajů · §19.2 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0080 | 312,320 | Nevést přesný osobní peněžní účet · M3922 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0081 | 312 | Nevést měny na účtu hráče · §19.1, M4911 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0082 | 312 | Nevést rozpočet hráče · §19.2 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0083 | 312 | Nevést pravidelné příjmy · M3922, M3934 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0084 | 312 | Nevést položkové výdaje · M3922 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0085 | 313 | Nezobrazovat hráčské fotografie · M1835–37 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0086 | 313 | Nepřidávat AI avatary hráčů · M1835–37 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0087 | 314 | Nesimulovat návštěvnost turnajů · §13.5 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0088 | 315 | Nezavádět samostatný juniorský ranking · §18, M5383 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0089 | 316 | Nepovažovat detailní dny každého týdne za schválenou součást modelu · §6.6–7 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0090 | 320 | Připustit Financial Level 0–10 jako hrubý odhad zázemí · M3922–26, M6130 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0091 | 320 | Neinterpretovat Financial Level jako peněžní částku · M3922 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0092 | 320 | Neodvozovat z Financial Levelu simulovaný cash-flow · M3922–26 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |
| MA-01-0093 | 322 | Nevázat současný základ na možné vzdálené funkce · M318, M1837, M5383 | NOT YET AUDITED | NOT YET AUDITED | Ø | Ø |

Filtr juniorů v MSA po vstupu na Tour a oddělený přehled prospectů mohou existovat i při 0088. U 0089 odlišit pomocnou časovou značku v rozpisu od schválení každodenní simulace. U 0085–0086 je budoucí konzistence podoby hráče námětem pro vzdálenou verzi. Výluky samy neprokazují, že kód danou schopnost nemá.

## Důkazy

### Vlastní cílené kontroly · 23. 12. 2026

Samostatné kopie B a C z Git archivů, dočasná SQLite, Linux x64, Python 3.12.16, pytest 9.2.0, FastAPI 0.162.0, SQLAlchemy 2.1.6, Pydantic 2.14.2. Lokální běh bez GitHub job ID. Archiv obsahoval `src`, `tests`, `pyproject.toml`, `config/world_packages/official_fax_world` a větve `config/{balance,calendar,player_generation,points,tournament_templates}`, u G1–G3 také `tools`. Výběr `python -B -m pytest -p no:cacheprovider` s níže uvedenými uzly. T1–T3 v jedné skupině na každém pinu. B 4/4 za 11,34 s, C 4/4 za 11,33 s, oba s 179 varováními včetně zastaralého podpisu SQLAlchemy PoolEvents.reset. G1–G3 na C s `PYTHONPATH=src` 3/3 za 21,27 s. Časy slouží k identifikaci průchodu, bez závěru o výkonu. T je původní rozhraní i na C. G1 a G2 jsou skutečný Managed HTTP proces, G3 nativní interní CLI a HTTP. Lokálně neběželo GUI, dlouhá sezona ani celá regrese.

**T1 · Kalendářní dvouhra.** [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_calendar_standalone_match_flow.py#L41-L129) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_calendar_standalone_match_flow.py#L41-L129) · `test_real_calendar_match_manual_save_restart_and_exact_engine_replay`, clock0 W52 a clock1 W80. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_authoritative_simulation.py#L984-L1070) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_authoritative_simulation.py#L984-L1070) · `simulate_calendar_standalone_match` → [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_standalone_match_service.py#L138-L224) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_standalone_match_service.py#L138-L224) · `CalendarStandaloneMatchService.simulate/replay`. Uvicorn na loopbacku, skutečný HTTP Admin nad převzatým světem FAX se čtyřmi hráči. Dva vybraní hráči, seed 418, POST 201, vítěz ze dvojice, přes 20 rally, časová osa a stamina. Shodné opakování vrátí stejný výsledek, jiný seed 409. Save, kontrola otisku, restart serveru a přesná shoda Replay. Vidlice z takto uloženého zápasu vrací 409. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_player_generation_calendar_gate.py#L24-L40) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_player_generation_calendar_gate.py#L24-L40) · `_world` přebírá existující balíček službou. Neprokazuje vytvoření zemí ani ročníků.

**T2 · Dva ruční hráči.** [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_standalone_match_acceptance.py#L99-L219) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_standalone_match_acceptance.py#L99-L219) · `test_empty_run_two_manual_players_can_play_one_saved_standalone_match`. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/standalone_match_service.py#L356-L467) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/standalone_match_service.py#L283-L397) · `StandaloneMatchService.simulate`. Prázdný Run, dva hráči, seed 777, odlišný vítěz a poražený. Po uložení návrat na prázdnou revizi i zpět na dokončený stav. Skutečné služby a SQLite bez požadavku na turnaj. Bez HTTP a UI.

**T3 · Uložená větev.** [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_saved_revision_history_api.py#L93-L154) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_saved_revision_history_api.py#L93-L154) · `test_saved_revision_history_api_supports_historical_branching`. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/run_containers.py#L450-L745) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/run_containers.py#L451-L746) · `create_run_container`, `create_run_branch`, `save_working_draft`, `list_saved_revision_history`. HTTP založení jménem bez přihlášení, větev z kořene, změna Viewer Branch v draftu, uložení 201, historie sdílí první revizi a končí vlastním bodem. Revize není checkpoint ([M 1290-L1298](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1290-L1298)). Tento průchod neověřuje libovolné větvení po zápase ani absenci účtů ve všech částech aplikace.

**G1 · Katalog Adminu na C.** [Test](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_managed_admin.py#L12-L78) · `test_managed_catalogue_opens_exact_profiles_and_survives_restart`. [create_managed_admin_app](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/gen2_managed_admin.py#L117-L150), [capabilities a review](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/gen2_managed_admin.py#L208-L269). `serve-managed --api-only` vrací přesně sedm profilů, prázdný a šest syntetických. Ověřena dvě samostatná uložení kariér, oddělené cesty, odmítnutí zastaralého potvrzení, přechod týdne přes Preview → Execute → Save a restart. Přímý POST bez ochranných hlaviček vrací 403 i bez přihlašování. Neověřen běžný výběr plného FAX.

**G2 · Viewer na C.** [Test](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_managed_viewer_entries.py#L53-L80) · `test_managed_viewer_players_exact_saved_roster`. [_saved_view](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/gen2_managed_viewer.py#L194-L234) kontroluje aktuální Viewer Branch a vybranou revizi pod čtecí transakcí. Ze 72 hráčů první stránka 30, od offsetu 60 posledních 12. Přesné ID vrací jediného hráče. Neznámý hráč 404, cizí kontext 422, POST 405. Otisky SQLite i WAL shodné. Zvlášť přečtený [log Chromium](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51193126299/job/158117026201) s checkoutem C potvrzuje 2/2 včetně [test_chromium_viewer_catalog_link_scope_and_historical_pages_are_read_only](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_managed_viewer_entries.py#L331-L342) pro historickou a aktuální stránku bez zápisů. Více webů ani všechny možné úniky informací tím ověřeny nejsou.

**G3 · Prázdná nativní kariéra na C.** [Test](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_empty_standalone.py#L49-L158) · `test_name_only_native_root_plays_manual_match_after_roster_save_and_restart`. [create_empty a _apply_v1](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_empty.py#L209-L288), [ManualRuntime.execute/save](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_empty.py#L550-L588). Náhled bez souboru, nesouhlas názvu odmítnut, potvrzený kořen bez migrace. Dvojice ručně vytvořených hráčů, Save soupisky, odmítnutí chybějícího potvrzení, skutečný zápas se záznamy, Save a restart. Stejný příkaz vrátí původní potvrzení. Interní audit z kořene ověřil tři kroky bez kotvy a kontrola integrity SQLite uspěla. Obecná webová cesta Active Tour pro tento typ souboru je úmyslně odmítnuta.

### Noční měření a samostatné analýzy

**F · Skutečná zátěž na C.** [run_benchmark](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tools/bench_fax_v03_full_season.py#L457-L505) používá [build_fax_v03_multi_season_portfolio_document](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_fax_v03_season.py#L341-L365). [Smyčka](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tools/bench_fax_v03_full_season.py#L560-L671) zpracuje přihlášky a los, další slot, potvrzení a přechody pomocí [_exec_and_save](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tools/bench_fax_v03_full_season.py#L387-L427). Čtené logy [51194203175/158120678526](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51194203175/job/158120678526) a [51282481501/158413292123](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51282481501/job/158413292123) potvrzují C a agregát `EVIDENCE v2-S2`. FAX v0.3, 1 040 hráčů, seed 2030001, v2, volitelné přepínače vypnuté. S0 má 61 týdnů přípravy bez zápasů. S1 i S2 mají jednotlivě 61 týdnů, 75 běžných losů, jeden los Finals, 75 + 1 potvrzení a 5 243 + 15 zápasů. Celkem 1 201 příkazů (258 řešení vstupů, 608 slotů, 152 potvrzení, 180 přechodů týdne a tři přechody sezon). To dokládá omezený průchod kalendářem a turnaji. Neprokazuje správnost každé kvalifikace, volbu jednotlivého kola v UI, úplnost následků pro historii ani provedení přes Admin.

**N1 · Meze regrese C.** [N 16-L23](https://github.com/Jasmetk0/squash-tour-beta/blob/bb75d533845bf3863c2318c6d0d444701c3a9203/docs/coordination/GEN2_OVERNIGHT_RESULTS_2026_12_23.md#L16-L23) a [N 40-L60](https://github.com/Jasmetk0/squash-tour-beta/blob/bb75d533845bf3863c2318c6d0d444701c3a9203/docs/coordination/GEN2_OVERNIGHT_RESULTS_2026_12_23.md#L40-L60) uvádějí mimo jiné selhání [test_ai_turn_pro_and_retirement_survive_native_season_boundary](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_native_entry_lifecycle.py#L49), [test_native_slot_batch_and_reverse_match_order_have_same_sporting_outcome](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_native_slot_order.py#L146), [test_viewer_next_gen_uses_lifecycle_visibility_and_never_future_pregeneration](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_visible_prospects_api.py#L128) a [test_runner_two_finals_season_resume_and_exact_saved_totals](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/tools/test_bench_fax_v03_native_runner.py#L139). U kvalifikace viz oba případy `multi_q` ve zprávě. Zpráva není samostatně zopakovaný test a neurčuje příčinu. Důkaz F je měření konkrétního průchodu, nikoli náhrada za rozbor těchto případů.

**N2 · Rozšířený horizont.** Přímo na C spuštěno `PYTHONPATH=src python -B tools/bench_fax_v03_full_season.py --planned-seasons 50 --quiet`. Návratový kód 1, `ValueError: Benchmark planned seasons must be in 1..49`, před simulací. Dále přímo ověřeno `clock = RunCalendar.fax_default(season_count=51)` a `build_fax_v03_multi_season_portfolio_document(load_fax_v03_design(), clock, first_season_index=1, season_count=50)`. Kalendář uspěl, sestavení vrátilo `ValueError` s rozsahem 1..49. Viz [CLI](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tools/bench_fax_v03_full_season.py#L858-L884), [kontrola rozsahu](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_fax_v03_season.py#L349-L359), [identita edice](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_fax_v03_season.py#L131-L141) a [kalendář](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/calendar/run_calendar.py#L53-L84). Nespustilo se 50 sezon ani test rychlosti.

**O · Otevřené otázky.** [M 294](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L294) a [M 4846](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L4846) ponechávají pět otázek otevřených. Dřívější varianty nemají váhu rozhodnutí. Týmový formát z jednotlivé dvouhry nedovozujeme.

| PR · 23. 12. 2026 | Samostatný stav | Rozsah |
|---|---|---|
| R2 · [#2386](https://github.com/Jasmetk0/squash-tour-beta/pull/2386) o [#2371](https://github.com/Jasmetk0/squash-tour-beta/pull/2371) | NOT YET AUDITED | [Nález 2](https://github.com/Jasmetk0/squash-tour-beta/blob/624afd21b16f9e49d8d7bb0d870b6df7a357800e/docs/coordination/INDEPENDENT_ARCHITECTURE_AUDIT_2026_12_22.md#L176-L197) na `84ddcd2d766e9634f12069e62759d7a99fd499e5` popisuje chybějící přísun hráčů. Projekce není naměřená kariéra na B ani C. Zvlášť ověřit ročníky napříč sezonami. |
| R6 · [#2386](https://github.com/Jasmetk0/squash-tour-beta/pull/2386) o [#2371](https://github.com/Jasmetk0/squash-tour-beta/pull/2371) | NOT YET AUDITED | [Nález 6](https://github.com/Jasmetk0/squash-tour-beta/blob/624afd21b16f9e49d8d7bb0d870b6df7a357800e/docs/coordination/INDEPENDENT_ARCHITECTURE_AUDIT_2026_12_22.md#L238-L246) má stejný výchozí pin jako R2. Jde o dokumentační PR. Přímo na C nově ověřena hranice katalogu G1. Počet 76 již vyjasňuje D06. |
| W · [#2389](https://github.com/Jasmetk0/squash-tour-beta/pull/2389) · [20560a34cb09146e6f880b583cd6fb0ed93ef836](https://github.com/Jasmetk0/squash-tour-beta/commit/20560a34cb09146e6f880b583cd6fb0ed93ef836) | NOT YET AUDITED | [Oddělená kontrola WAL](https://github.com/Jasmetk0/squash-tour-beta/blob/20560a34cb09146e6f880b583cd6fb0ed93ef836/tests/api/test_gen2_audit_pending_wal.py#L19-L47) se týká čtení při auditu. Závěr ve sloupci platí pro 0016, nikoli pro dílčí opravu WAL z registru zdrojů. Změny oproti C jsou pouze v tomto testu a `src/beta_engine/experiment_gen2/internal.py`. Nedokládají dokončení dlouhého Replay. |

## Zjištění

- **FIND-01-001 · P0 · 0001, 0015–0016, 0031.** F končí po měření sportovní části a obnově chybou při pokusu o plný Replay bez kotvy. V agregátu `full_replay` zůstalo `null`, špička stromu procesů 8 199,96 MiB překročila mez 8 192 MiB. Dochovány pouze souhrny ([N 64-L74](https://github.com/Jasmetk0/squash-tour-beta/blob/bb75d533845bf3863c2318c6d0d444701c3a9203/docs/coordination/GEN2_OVERNIGHT_RESULTS_2026_12_23.md#L64-L74)). To brání úplnému ověření, nedokládá poškození uložené historie. Prověřit paměť po jednotlivých krocích Replay a shodu obnovených výsledků s původními.
- **FIND-01-002 · P1 · 0002, 0007, 0015, 0025.** G1 potvrzuje mezeru ve výchozích veřejných profilech. U C a #2371 jsou [managed_profiles.py](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/managed_profiles.py#L239-L252) a [native_fax_v03_season.py](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_fax_v03_season.py#L114-L126) shodné po souborech (bloby `bd993c595dae284d95170adae9d827563014ebb0` a `78f9b56a882f4c996edfc4e3a76cb1c9a314d5c9`). Měřicí zdroj leží v `tests/support`. [Skrytý W61](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/managed_profiles.py#L162-L170) je syntetický, [operátorský FAX](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/reviewed_fax_managed.py#L1-L23) pokrývá čtyři edice. Nejde o důkaz, že každá alternativní cesta je nemožná. Chybí průchod ze zabaleného Adminu přes kopii šablony, celou sezonu, Save, restart a přechod.
- **FIND-01-003 · P1 · 0023.** T3 uspěje z kořene, T1 na B i C výslovně očekává odmítnutí větve z uložené kalendářní dvouhry, protože přenos původu zápasu není podporován. Porovnat [M 1290-L1298](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1290-L1298) s [M 6175](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6175) a konkrétními typy přípustných revizí. Bez společného vymezení nelze zobecnit rozpor na všechny větve ani na nativní Gen II.
- **FIND-01-004 · P2 · 0016.** N2 dokládá, že současná cesta FAX v0.3 s přípravnou S0 nepostaví S1–S50 najednou. Limit je v měřicím nástroji a skladbě, nelze jej vztáhnout na všechny Runy. Samostatně vyhodnotit rozšíření již založené kariéry a identitu posledních Finals. Povinný rozsah 25 sezon tímto limitem přímo dotčen není.

## Kritické hodnocení

Jde o úsudek auditora nad popsanými důkazy. U ostatních ID ani u nevyzkoušených rozhraní zatím kvalitu neposuzujeme.

| ID | ARCH | UX Admin | UX Viewer | Dlouhodobý provoz |
|---|---|---|---|---|
| 0001–0002, 0007–0016, 0025, 0031 | F využívá skutečné příkazy, ale načítání výchozího návrhu z testů ztěžuje přenos do produktu. | Z katalogu G1 nelze prostým výběrem zopakovat F. T1, T2 a G3 vymezují rozdílné cesty k zápasu. | Výsledek ve skriptu sám nedokládá dostupnost ve veřejné historii. | S1 1 327,35 s a S2 1 986,07 s ve stejném běhu. Dva body nestačí k předpovědi 25 sezon. D07 vylučuje řešení mazáním historie. |
| 0022–0024 | T3 zachovává sdílený původ. Odmítnutí T1 chrání proti falešnému vlastnictví. | Uživatel potřebuje předem poznat, ze kterého bodu může pokračovat jinak. Text chyby v UI neověřen. | Přepnutí uloženého cíle z T3 neověřuje pohled po každé obnově. | Ověřit více úrovní větví, staré kořeny a obnovu bez změny režimu RNG dle D04. |
| 0026–0030 | G2 kontroluje příslušnost k historii. [Odmítnutí nepodporované linie](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/gen2_managed_viewer.py#L194-L230) omezuje podporované kombinace. | Stav vlastního draftu se nesmí vydávat za publikaci. | Doložený historický pohled má význam pro hráče. Samostatné weby i všechny hranice zveřejnění zůstávají otevřené pro audit. | Měřit čtení staré revize s rostoucí historií. Stránkování výstupu neomezuje automaticky paměť načítání. |
| 0035, 0037, 0055–0058 | Ochrana zápisu v G1 je slučitelná s režimem jednoho uživatele. | Účet nebyl potřeba ve zkoušených cestách. Nutno projít běžné spuštění celé aplikace. | G2 nevyžadoval přihlášení. Bez závěru o zbytku UI. | Oddělit dlouhodobou identitu uloženého světa od identity osoby. |

## PROPOSAL · k posouzení Radimem

- **PROPOSAL-01-001** · Zobrazit u šablony počet přípravných a sportovních sezon odděleně a před potvrzením ukázat dosažitelný poslední ročník. Snižuje riziko záměny S0 s odehranou sezonou. Vyžaduje udržet náhled ve shodě s validací balíčku.
- **PROPOSAL-01-002** · V historii vedle volby větvení zobrazit konkrétní důvod nedostupnosti a nabídnout poslední použitelnou revizi bez automatického přepnutí. Ulehčí práci při 409 v T1. Cena je validace při procházení dlouhé historie. Zachovat výslovný výběr uživatele.
