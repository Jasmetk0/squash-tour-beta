# FAX — pracovní poznámky a otevřené otázky

Tento soubor je lokální sešit návrhového PR. Canon zůstává v Masteru
a novějších výslovných rozhodnutích vlastníka.
Stávající pravidla odkazujeme; nekopírujeme sem druhý úplný registr.

## 1. Potvrzená organizace práce

### FAX-WORK-001 — vyhrazený návrhový prostor

- **Stav:** [DECIDED — pracovní pokyn vlastníka].
- **Datum:** 11. 12. 2026, Europe/Prague.
- **Zdroj:** přímý pokyn Radima v zakládajícím chatu.
- **Rozsah:** založit samostatný PR nebo obdobný prostor pro společný návrh
  světa FAX / FAX balíčků; ostatní Work/Codex proudy do něj nemají zasahovat.
- **Provedení:** větev `design/fax-world-radim`, dlouhodobý Draft PR
  a složka `docs/fax-world-design/` s vlastními pravidly.
- **Hranice:** potvrzuje organizaci práce, nikoli nové země,
  konkrétní hodnoty, pravidla soutěží, implementaci nebo merge.

### FAX-WORK-002 — průběžné potvrzování a zápis

- **Stav:** [DECIDED — pracovní pokyn vlastníka].
- **Datum:** 11. 12. 2026, Europe/Prague.
- **Zdroj:** přímý pokyn v tomto chatu: „Já to budu potvrzovat a ty to tam
  budeš prostě nějak zapisovat“.
- **Postup:** předkládat krátké očíslované bloky, Radim je potvrzuje nebo
  upravuje a tento chat zapíše přesné potvrzené znění do stejného návrhového PR.
- **Evidence:** u bodu uvést jeho původ, datum, platný rozsah a případnou
  výslovnou změnu oproti Masteru. Návrh asistenta není potvrzení vlastníka.
- **Hranice:** platnost již rozhodnutých pravidel v Masteru není pozastavena
  čekáním na jejich kontrolní převzetí do tohoto sešitu. Potvrzení návrhu
  neznamená automaticky naprogramování, přenos do produkčních dat ani merge.

## 2. Potvrzený kalendář FAX

### FAX-CAL-001 — první sezona a vztah Year Week / Season Week

- **Stav:** [DECIDED — FAX DEFAULT; převzato z Masteru a potvrzeno v tomto chatu].
- **Datum potvrzení:** 11. 12. 2026, Europe/Prague.
- **Zdroj:** [Master v90 §§3.2 a 6.1](https://github.com/Jasmetk0/squash-tour-beta/blob/dee78893ad3e060b6481b0d86824b666088b4d93/SQUASH_ENGINE_MASTER_VISION.md);
  Radim v navazujícím dialogu ověřil 61 weeků a přesný první rok a po
  vysvětlení sezony 2000/01 odpověděl „okej“ a požádal o další pevné body.
- **Rozsah:** výchozí FAX svět / referenční FAX sestavení; jiné vlastní Runy
  si zachovávají nastavitelnost podle Masteru.

| Údaj | Potvrzená hodnota |
| --- | --- |
| Týdnů v kalendářním roce | 61 |
| Týdnů ve sportovní sezoně | 61 |
| Year Week | Pořadí týdne v kalendářním roce, 1–61 |
| Season Week | Pořadí týdne ve sportovní sezoně, 1–61 |
| Začátek sezony | Season Week 1 = Year Week 37 |
| První sezona | 2000/01 |
| První týden první sezony | Rok 2000, Year Week 37 = Season Week 1 |
| Poslední týden první sezony | Rok 2001, Year Week 36 = Season Week 61 |
| Přechod kalendářního roku v první sezoně | SW25 / 2000 YW61 → SW26 / 2001 YW1 |
| Začátek druhé sezony | 2001/02, Season Week 1 = rok 2001, Year Week 37 |

Přechod kalendářního roku sám neukončuje sezonu.
Časový základ nadále tvoří rok a týden podle Masteru; tento zápis
neurčuje datum v pozemském civilním kalendáři.
Konkrétní turnaje ani jejich termíny nejsou tímto potvrzené.

## 3. Blok B1 — další rozhodnuté základy k převzetí

**Stav všech šesti bodů:** platná rozhodnutí podle Masteru v90,
předložená 11. 12. 2026 k výslovnému převzetí do tohoto FAX návrhu.
**Potvrzení Radima k bloku B1 zatím není zaznamenáno.**
Nejde o návrh měnit jejich dosavadní platnost ani o tvrzení, že jsou
všechny kompletně implementované.

| Bod | Přesné znění pro potvrzení | Autorita a hranice |
| --- | --- | --- |
| B1-01 — sportovní rozsah | Současný FAX/squashový produkt se soustředí na mužský squash. Individuální zápasy jsou dvouhry. Případné týmové soutěže jsou sestavené z jednotlivých dvouher. | Master §1.2. Tím není potvrzen kompletní týmový kalendář ani jeho dodání v první pre-alphě. |
| B1-02 — výchozí formát zápasu | Výchozí individuální zápas používá BO5: tři vítězné gamy/sety, každý do 11 bodů s rozdílem nejméně dvou. | Master §16.1. Je to výchozí formát; konkrétní Edition, fáze nebo kolo může mít výslovný podporovaný override celého formátu. |
| B1-03 — první rankingová policy | První sezona FAX 2000/01 používá výchozí Best 15: v běžném výpočtu nejvýše 15 nejlepších aktuálně platných turnajových výsledků hráče. Další sezona předvyplní efektivní Best N předchozí sezony a lze je pro ni samostatně změnit. | Master §18.2. Neomezuje výsledky pouze na právě probíhající sezonu. Stávající Disciplinary Zero a ostatní výjimky platí dál. |
| B1-04 — ranking v čase | Oficiální ranking vzniká každý týden při přechodu do následujícího weeku. Body z běžně dokončeného turnaje se poprvé objeví v následujícím weeku. Výchozí platnost výsledku je 61 weeků od jeho prvního zobrazení v Official Rankingu. | Master §§18.1–18.2. Zůstává výslovný turnajový override platnosti i pravidla terminálního uzavření; samotná nová sezona platné body nevynuluje. |
| B1-05 — nové generace | Pravidelně přicházející automaticky generovaný hráč vstoupí do aktivního světa v týdnu svých 15. narozenin a nejprve je juniorem/prospectem. | Master §9.2. Toto není limit věku počátečního hráčského poolu ani zákaz staršího ručně vytvořeného hráče. |
| B1-06 — přechod mezi profesionály | Prospect se stane profesionálem samostatnou událostí Turn Pro, jejíž okamžik určí hráčská AI. Teprve poté může podat přihlášku do turnaje asociace nebo získat definitivní wild card. | Master §9.2, v87. Nejde o automatický přechod v 15 letech ani o vstup spuštěný první přihláškou/WC. Žádný věk nebo délka čekání přechod nevynucuje; prakticky jistý vstup a výslovná vzácná výjimka zůstávají podle Masteru. |

Zdroj všech bodů: [Master v90](https://github.com/Jasmetk0/squash-tour-beta/blob/dee78893ad3e060b6481b0d86824b666088b4d93/SQUASH_ENGINE_MASTER_VISION.md).
Stručný blok nezrušuje další již platná pravidla v příslušných kapitolách.
Přesné číselné tabulky bodů a parametry AI tím nejsou nově potvrzené.

### Co přijde v dalších blocích

- Country Model V1: šest ratingů 1–10, časová platnost a oddělení prostředí
  od vrozeného talentu; konkrétní hodnoty zemí se potvrzují zvlášť (§5.3).
- Katalog zemí a geografické vrstvy: existující podklady versus otevřený
  úplný FAX obsah (§§4.4 a 5.5).
- Tours a kategorie: World, Elite, Challenger a Development Tour jsou
  rozhodnutým katalogem současné pracovní verze, s výslovně prozatímním
  dlouhodobým charakterem. Přesná hierarchie, body, prize money, formáty,
  kapacity a kvalifikace zůstávají k dopracování (§14.2).
- Skladba balíčků, turnajové Series a konkrétní Calendar obsah (§4).

Tyto další oblasti nejsou součástí žádosti o potvrzení bloku B1.

## 4. První doporučení k diskusi

| ID | Stav | Návrh tohoto chatu | Proč |
| --- | --- | --- | --- |
| FAX-P-001 | [PROVISIONAL] | Začít katalogem zemí a několika kartami squashového prostředí | Turnaje a parametry pak mají srozumitelný kontext |
| FAX-P-002 | [PROVISIONAL] | Nejdříve popsat odlišnosti prostředí, potom navrhovat ratingy | Každá hodnota může mít konkrétní zdůvodnění |
| FAX-P-003 | [PROVISIONAL] | U turnajů nejprve vytvořit Series, potom Edition Plans | Zachová se jasná hranice identity a sezonního rozpisu |

Tyto návrhy zatím Radim nepotvrdil. Obecné „pokračuj“ je povolením dál
rozpracovat návrh, ne automatickým rozhodnutím všech produktových otázek.

## 5. Nejbližší otevřené otázky

| ID | Otázka | Co potřebujeme získat |
| --- | --- | --- |
| FAX-Q-001 | Které země a geografické celky tvoří základní FAX svět? | Katalog s existujícími podklady a novými návrhy |
| FAX-Q-002 | Které země rozpracujeme jako první? | Malou reprezentativní skupinu a důvod výběru |
| FAX-Q-003 | V čem se jejich squashová prostředí liší? | Popisy popularity, dostupnosti, rozvoje, konkurence, podpory a tradice |
| FAX-Q-004 | Které historické údaje mají být závazné a pro jaké roky? | Časový základ, původ a potvrzené hodnoty |
| FAX-Q-005 | Jaká je konkrétní FAX cestovní a časová geografie? | Oddělené návrhy Travel Regions a Timezone Areas |
| FAX-Q-006 | Jaké turnaje mají být pro svět rozpoznatelné? | Series, jejich role, hostitelé a návaznosti |
| FAX-Q-007 | Jaký přesný obsah ponese první navržený FAX Setup? | Vymezený scope a potvrzené verze součástí |

Počty zemí, nové hranice, ratingy, nové turnajové formáty ani konkrétní
turnajové termíny nemají zatím na této stránce schválené hodnoty.
Potvrzený kalendář a začátek první sezony jsou samostatně v FAX-CAL-001.

## 6. Formát dalšího rozhodnutí

Každý návrh k potvrzení má obsahovat:

- konkrétní obsah a jeho stav;
- důvod a podstatnou alternativu, pokud existuje;
- dopad na země, balíčky, kalendář nebo existující canon;
- Radimovu přesnou odpověď, datum a rozsah případného potvrzení;
- odkaz na výsledný dokument a stav případného převodu.

U nové odpovědi neměnit starší rozhodnutí zpětně. Případné nahrazení
zaznamenat výslovně. Implementováno, otestováno a schváleno jsou různé stavy.

## 7. Pokračování

Nejbližší krok: zaznamenat Radimovu odpověď k bodům B1-01 až B1-06
v rozsahu, který skutečně potvrdí. Potom pokračovat dalším přehledným blokem
nebo zeměmi FAX-Q-001 až FAX-Q-003 podle jeho vedení.
Navázat na dosavadní podklady, nové hodnoty označit jako návrhy
a zachovat stejnou větev. Předání jinému pracovnímu proudu je samostatné
rozhodnutí Radima; tento dokument žádný takový úkol nezadává.
