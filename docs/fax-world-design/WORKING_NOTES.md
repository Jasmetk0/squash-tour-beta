# FAX — pracovní poznámky a otevřené otázky

Tento soubor je lokální sešit návrhového PR. Canon zůstává v Masteru
a novějších výslovných rozhodnutích vlastníka.
Stávající pravidla odkazujeme; nekopírujeme sem druhý úplný registr.

V celém sešitu výraz „potvrzeno v tomto chatu“ znamená přijetí aktuální
pracovní varianty návrhu, nikoli definitivní schválení canonu. Značky
[DECIDED] odkazující na Master popisují jeho dosavadní autoritu; nemění ji
pouhé převzetí do sešitu. Viz FAX-WORK-004.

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

### FAX-WORK-003 — zaměření na konkrétní obsah FAX

- **Stav:** [DECIDED — upřesnění zaměření vlastníkem].
- **Datum:** 11. 12. 2026, Europe/Prague.
- **Zdroj:** Radim po bloku B1: „to souhlasí, ale něco z toho byly informace
  obecně k enginu spíš“.
- **Potvrzení:** B1-01 až B1-06 souhlasí. Současně se opravuje jejich
  zařazení: část tvoří obecný kontext enginu nebo sdílené výchozí policy,
  část jsou konkrétní výchozí hodnoty FAX.
- **Důsledek pro další práci:** bloky k potvrzení se soustředí na konkrétní
  obsah FAX balíčků — země, geografii, hodnoty, soutěže, kategorie,
  turnajové Series a jejich sezonní rozpis. Již rozhodnuté obecné
  mechanismy se používají jako podklad a nepředkládají se znovu jako
  nová rozhodnutí světa.
- **Hranice:** připomínka nemění obecná pravidla enginu ani nepředstavuje
  potvrzení dosud nepředložených kategorií, zemí nebo číselných parametrů.

### FAX-WORK-004 — vše je pracovní návrh

- **Stav:** [DECIDED — pravidlo organizace práce, nikoli sportovní canon].
- **Datum:** 11. 12. 2026, Europe/Prague.
- **Zdroj:** Radim: „a samozřejmě vše co tu děláme jsou jen návrhy“.
- **Význam potvrzení:** souhlas přijímá konkrétní variantu jako aktuální pracovní návrh. I přijaté varianty můžeme později upravit, porovnat nebo nahradit.
- **Rozlišení:** dosavadní pravidla Masteru si zachovávají svůj původní stav; zde je používáme jako výchozí podklad. Žádné zdejší potvrzení samo o sobě nemění Master ani nezakládá definitivní canon FAX.
- **Převod:** finální schválení konkrétního obsahu, povolení jeho implementace či přenosu do produkčního balíčku a merge jsou samostatné výslovné kroky. B2 nadále čeká na odpověď; tento pokyn jej nepotvrzuje.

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

## 3. Blok B1 — potvrzený kontext enginu a výchozí hodnoty FAX

**Stav všech šesti bodů:** [DECIDED — převzato z Masteru a potvrzeno v tomto chatu].
**Datum:** 11. 12. 2026, Europe/Prague.
**Potvrzení vlastníka:** „to souhlasí, ale něco z toho byly informace obecně
k enginu spíš“. Znění zůstává platné; následující rozlišení opravuje rozsah,
v jakém se používá pro návrh FAX. Nejde o nové obecné pravidlo enginu
ani o tvrzení, že je vše kompletně implementované.

| Bod | Potvrzené znění | Autorita a hranice |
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

### Rozlišení obsahu a obecných pravidel

| Záznam | Zařazení v tomto návrhu |
| --- | --- |
| FAX-CAL-001 | Konkrétní kalendářní konfigurace FAX: 61 weeků, posun 37, první sezona 2000/01 |
| B1-01 | Současný sportovní rozsah enginu: mužský squash a dvouhra |
| B1-02 | Sdílený výchozí Match Format, který přebírá také FAX; konkrétní FAX výjimka by byla samostatným obsahem |
| B1-03 | Best 15 v první sezoně je FAX/Official Run default; schopnost měnit a historicky verzovat Best N je funkce enginu |
| B1-04 | Týdenní ranking a okamžik první publikace jsou obecná pravidla; 61weeková roční platnost plyne z konkrétního kalendáře FAX |
| B1-05 | Obecný model pravidelného příchodu nových generací v 15 letech |
| B1-06 | Sdílená výchozí lifecycle policy v87, která platí také pro referenční FAX |

Stejně budeme zacházet s Country Modelem: existence šesti ratingů a jejich
význam je podklad enginu; konkrétní hodnoty Bogemie nebo jiné FAX země
pro konkrétní rok jsou obsah World Package.
Tato klasifikace nemění význam původně potvrzených bodů.

## 4. Blok B2 — konkrétní katalog FAX Tours a kategorií

**Zdrojový stav:** [DECIDED FOR CURRENT WORKING VERSION] v Masteru §14.2,
s výslovným [PROVISIONAL] dlouhodobým charakterem katalogu.
**Stav v tomto chatu:** původní katalog zvolen jako součást první pracovní testovací varianty FAX-TOUR-BASE-001 (11. 12. 2026); nikoli definitivní canon. Viz [původní návrh a jeho kritika](TOUR_ORIGINAL_PROPOSAL_REVIEW.md) a [číselný testovací podklad](TOUR_TEST_BASELINE_V1.json).
**Scope:** obsah výchozího Official FAX Category Package.

| Bod | Tour | Kategorie v současném pracovním katalogu |
| --- | --- | --- |
| B2-01 | World Tour | World Championship; World Tour Finals; Diamond; Emerald; Platinum; Gold; Silver; Bronze |
| B2-02 | Elite Tour | Copper; Cobalt; Iron; Nickel; Tin; Zinc |
| B2-03 | Challenger Tour | MSA Challenger 100; MSA Challenger 90; MSA Challenger 85; MSA Challenger 80; MSA Challenger 70; MSA Challenger 65; MSA Challenger 60; MSA Challenger 55; MSA Challenger 50; MSA Challenger 45; MSA Challenger 40 |
| B2-04 | Development Tour | ISD Future 25; ISD Future 20; ISD Future 15; ISD Future 10; ISD Future 5 |

Zdroj: [Master v90 §14.2](https://github.com/Jasmetk0/squash-tour-beta/blob/dee78893ad3e060b6481b0d86824b666088b4d93/SQUASH_ENGINE_MASTER_VISION.md).

Původní jména, příslušnost, četnosti, velikosti fieldů, prize money a známé body jsou pro první testovací návrh převzaté beze změny. Výběr testovací varianty nezavírá budoucí úpravy ani neautorizuje produkční převod.

**Samostatně otevřené:** přesná sportovní hierarchie, bodové tabulky,
prize money, formáty, kapacity pavouků, kvalifikace, počty ročníků,
konkrétní hostitelé a termíny. Potvrzení katalogu je automaticky neurčí.
Pořadí položek tabulky samo neurčuje `tier_rank`; zvláštní soutěže
jako šampionáty a Finals se nesmějí bez rozhodnutí vydávat za běžné
srovnatelné tiery. Čísla v názvech Challenger/Future zde nejsou nově
potvrzenou bodovou tabulkou.

Katalog je stále pracovní v rozsahu uvedeném v Masteru. Zjištění
při simulacích mohou vést k jeho pozdější výslovně schválené změně;
potvrzení nynějšího základu není požadavek na neměnnost navždy.

### Další obsahové bloky

- konkrétní země FAX a jejich geografické vazby;
- konkrétní populace a šest ratingů jednotlivých zemí pro zvolené roky;
- FAX Travel Regions a Timezone Areas;
- turnajové Series, jejich identity, hostitelé a prestiž;
- Edition Plans a rozpis první sezony;
- přesný obsah prvního FAX Setupu.

Tyto oblasti nejsou součástí žádosti o potvrzení B2.

## 5. První doporučení k diskusi

| ID | Stav | Návrh tohoto chatu | Proč |
| --- | --- | --- | --- |
| FAX-P-001 | [PROVISIONAL] | Začít katalogem zemí a několika kartami squashového prostředí | Turnaje a parametry pak mají srozumitelný kontext |
| FAX-P-002 | [PROVISIONAL] | Nejdříve popsat odlišnosti prostředí, potom navrhovat ratingy | Každá hodnota může mít konkrétní zdůvodnění |
| FAX-P-003 | [PROVISIONAL] | U turnajů nejprve vytvořit Series, potom Edition Plans | Zachová se jasná hranice identity a sezonního rozpisu |

Tyto návrhy zatím Radim nepotvrdil. Obecné „pokračuj“ je povolením dál
rozpracovat návrh, ne automatickým rozhodnutím všech produktových otázek.

## 6. Nejbližší otevřené otázky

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

## 7. Formát dalšího rozhodnutí

Každý návrh k potvrzení má obsahovat:

- konkrétní obsah a jeho stav;
- důvod a podstatnou alternativu, pokud existuje;
- dopad na země, balíčky, kalendář nebo existující canon;
- Radimovu přesnou odpověď, datum a rozsah případného potvrzení;
- odkaz na výsledný dokument a stav případného převodu.

U nové odpovědi neměnit starší rozhodnutí zpětně. Případné nahrazení
zaznamenat výslovně. Implementováno, otestováno a schváleno jsou různé stavy.

## 8. Pokračování

Nejbližší krok: rozpracovat [první autorský hráčský profil](CUSTOM_PLAYERS.md), Arebady Macky Jr. První turnajová varianta byla zvolena jako FAX-TOUR-BASE-001; její otevřené sportovní parametry a budoucí testování zůstávají samostatným tématem. Blok B1 už je potvrzený a obecné mechanismy
zůstávají podkladem. Další diskuse se soustředí na obsah balíčků.
Navázat na dosavadní podklady, nové hodnoty označit jako návrhy
a zachovat stejnou větev. Předání jinému pracovnímu proudu je samostatné
rozhodnutí Radima; tento dokument žádný takový úkol nezadává.
