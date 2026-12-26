# FAX Master — pracovní návrh

> DRAFT: neautoritativní migrační návrh. Původní Master v90 ve větvi `buuk` zůstává závazný až do schválení celé migrace. Pracovní Engine Master v tomto PR na již přesunuté pasáže odkazuje. Zdrojový blob: `d06f5a96c7dde3f322270f3f9d94c0ddfaeed15c`. Statusy a původní číslování jsou zatím zachovány. Tento dokument není úplný.

# 3. Kalendář a rozsah referenčního Runu

Původ: v90 §3.2; výhradně FAX část, obecný kontrakt zůstává v §3.2.

**[ROZHODNUTO — VÝCHOZÍ HODNOTY]** FAX `W = 61`. FAX zachovává Season Week 1 = Year Week 37.

Dosavadní rámec FAX 2000/01–2049/50 a 50 sezon může zůstat výchozí předvolbou, není univerzální limit.

# 4. FAX World

Původ: Master v90 §4.4. Převzato beze změny; původní znění je zachováno v [archivu v90](SQUASH_ENGINE_MASTER_V90_ORIGINAL.md).

## 4.4 Official FAX World

**[ROZHODNUTO]** `Official FAX World` je nabízený Official Run default a vestavěný read-only balíček. Run jej nemusí použít.

Má postupně obsahovat celý fiktivní svět FAX, například Germanicu, Bogemii, Hungaricu, Polandii, Anglicu, Francicu, Maghiru, Amerigu, New Anglicu, New Francicu, Californicu a další státy či regiony.

Starší známé populační návrhy pro rok 2020, které je nutné před canonizací znovu ověřit:

| Země | Populace | Rozloha km² |
|---|---:|---:|
| Germanica | 169 702 055 | 870 516 |
| Bogemia | 48 566 934 | 237 528 |
| Hungarica | 32 407 718 | 368 441 |
| Polandia | 31 584 129 | 296 910 |

# 5. Země a populace

## 5.1 Populační historie

**[ROZHODNUTO]** Každá země má populační historii pro každý rok 1955–2050.

# 6. Časová identita FAX

## 6.1 Časová identita

Předvolby §3.2 použité v tomto konkrétním příkladu; univerzální převod zůstává v Engine Masteru §6.1.

**[ROZHODNUTO — FAX DEFAULT]** FAX zachovává `W = 61`, `O = 37`; nový kalendářní rok tak začíná v Season Week 26. Například sezona `2000/01`:

- Season Week 1 = Year 2000, Year Week 37,
- Season Week 25 = Year 2000, Year Week 61,
- Season Week 26 = Year 2001, Year Week 1,
- Season Week 61 = Year 2001, Year Week 36.

# 9. Generování hráčů a referenční pool

## 9.1 Počáteční hráčský pool

**[ROZHODNUTO]** Před první sezonou vznikne počáteční ne-retired hráčský pool ve věku 15–45 let. Není nutné vytvářet již retired historické hráče před startem Runu.

**[ROZHODNUTO PRO FAX TESTOVACÍ ŠABLONU v70]** Pool obsahuje nejméně **1 000 hráčů, kteří dosáhli 15 let ještě před začátkem prvního Weeku 1**. Nikdo z tohoto počátečního poolu již neukončil kariéru. Část může být Tour Players, část dosud pre-Tour prospects; 1 000 neznamená 1 000 již klasifikovaných profesionálů. Hráči, kteří dovrší 15 let při otevření prvního Weeku 1, přicházejí navíc v jeho běžném intake a neslouží ke splnění počátečního minima.

Pro start roku 2000 jde přibližně o ročníky 1955–1985.

# 10. Sportovní identita a Tour

## 10.3 Sporting Representation a MSA Tour

**Hranice první pre-alphy:** platí omezení `PAQ-143` v [Engine Masteru](SQUASH_ENGINE_MASTER_VISION.md), §31.25. Níže zachované plánované zásady samy neumožňují pozdější přestup země v první pre-alphě. Obecné identity a historické snapshoty zůstávají v Engine Masteru §10.3.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI][OFFICIAL RUN DEFAULT]** `World` je dobrovolná identita hráče, který se sportovně hlásí k celému světu, nikoliv vynucená neutralita. Uložený důvod používá nejméně taxonomii `Personal Global Identity / No National Affiliation / Stateless or Displaced / No Recognised Federation`. Ručně vytvořený hráč může s World začít. Hráčská AI o něj může velmi vzácně požádat; přesná pravděpodobnost a kalibrace zůstávají otevřené. Zahájení vždy schválí FAX a určí effective week.

Pokud hráč nikdy nenastoupil v závazné oficiální národní reprezentaci, může World začít ve schváleném effective weeku. Pokud už za zemi závazně nastoupil, musí před účinností uplynout zbývající část standardní 122weekové lhůty od posledního takového startu. Přechod `Country ↔ World` se počítá jako jedna běžná dobrovolná změna Sporting Representation a neslouží k obcházení limitu změn.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI][OFFICIAL RUN DEFAULT]** `FAX Neutral` používá FAX při suspendaci národní federace, sankčním či integritním opatření nebo jiné výslovně odůvodněné regulační situaci. Není osobní volbou, nesmí se zaměňovat s World a nespotřebuje hráčovu běžnou dobrovolnou změnu. Po ukončení statusu se obnoví předchozí stále platná Country či World reprezentace, není-li současně schválena jiná účinná změna.

Hráči s World i FAX Neutral mohou normálně nastupovat na individuální MSA Tour a mají stejné rankingy, body, prize money, tituly a osobní rekordy jako ostatní. Nemohou být nominováni do národního týmu a nevzniká z nich automatický světový tým. Případný budoucí `World Select` by byl pouze samostatná exhibice, nikoliv země nebo účastník Team World Championship.

**[ROZHODNUTO][OFFICIAL RUN DEFAULT]** Změna reprezentované země je velmi výjimečná událost.

**[PROZATÍMNÍ][OFFICIAL RUN DEFAULT]** Zbývající detaily dobrovolné změny `Country ↔ Country` používají model „historická pravda + aktuální profil“:

- změna nabývá účinnosti od konkrétního weeku dopředu a hráč si po celou kariéru zachovává stejné `player_id`,
- každý turnajový start a výsledek uchovává Sporting Representation platnou v daném weeku; staré výsledky, losy a jejich vlajky či symboly se po pozdější změně zpětně nepřepisují,
- Viewer v historicky vybraném weeku ukazuje Sporting Representation platnou právě tehdy; v nejnovějším bodu profilu ukazuje současnou reprezentaci a profil zpřístupní její historii,
- individuální zápasy, tituly, rekordy a ostatní kariérní statistiky zůstávají součástí jedné souvislé kariéry hráče; mohou se zobrazit celkem i rozděleně podle Sporting Representation platné v době jejich získání,
- platné rankingové body se při změně země nevynulují a pokračují se stejným hráčem; historické rankingové snapshoty se zpětně nemění,
- reprezentační starty, tituly a medaile zůstávají připsané zemi, za kterou byly skutečně získány,
- pokud se vytváří historická statistika individuálních výsledků podle zemí, započítá se pouze tehdejší reprezentace typu Country; World se vede odděleně a FAX Neutral se nesmí připsat dnešní ani původové zemi hráče.

**[PROZATÍMNÍ][OFFICIAL RUN DEFAULT]** Pro běžnou dobrovolnou změnu musí mít hráč občanství nové země a současně splnit alespoň jednu skutečnou vazbu: narodil se v ní, narodil se v ní alespoň jeden z jeho rodičů, nebo v ní hráč reálně žil nejméně pět let. Samotná lepší šance dostat se do reprezentace nové země nestačí. Mimořádná nesportovní situace, například uprchlictví nebo zánik státu, může založit zvláštní eligibility posouzenou FAX; sama o sobě ale neznamená automatické prominutí čekací lhůty.

**[PROZATÍMNÍ][OFFICIAL RUN DEFAULT]** Hráč smí během kariéry provést jednu běžnou dobrovolnou změnu reprezentované země. Druhá změna je možná pouze jako mimořádné individuální rozhodnutí FAX nebo vědomý ruční Admin override.

**[PROZATÍMNÍ][OFFICIAL RUN DEFAULT]** Standardní čekací lhůta pro změnu reprezentované země je dva fiktivní roky, tedy přesně `122 weeků`. Počítá se od posledního weeku, ve kterém hráč skutečně nastoupil za starou zemi v závazné oficiální reprezentační soutěži nebo mezistátním utkání. Pouhá vlajka u jména v běžném individuálním turnaji MSA Tour se za takovou reprezentaci nepovažuje.

**[PROZATÍMNÍ][OFFICIAL RUN DEFAULT]** Během čekací lhůty:

- hráč nemusí přijmout nominaci ani nastupovat za starou zemi,
- může normálně pokračovat ve všech individuálních turnajích MSA Tour a až do účinnosti změny se u něj používá dosavadní reprezentovaná země a její vlajka,
- za novou zemi ještě nesmí nastoupit v závazné oficiální reprezentační soutěži,
- pokud znovu nastoupí za starou zemi v závazné oficiální reprezentaci, rozhodný poslední reprezentační week se posune na tento start a celá lhůta `122 weeků` začne znovu od něj.

**[PROZATÍMNÍ][OFFICIAL RUN DEFAULT]** Změna nenabude účinnosti automaticky. U každého konkrétního hráče ji musí výslovně schválit hlavní světová squashová organizace FAX. I po splnění časové lhůty zůstává do schválení a stanoveného effective weeku platná stará reprezentovaná země.

**[PROZATÍMNÍ][OFFICIAL RUN DEFAULT]** Hráč může podat žádost kdykoliv poté, co získá eligibility, tedy i během běžící 122weekové lhůty. FAX ji může podmíněně schválit předem a určit budoucí effective week. Čekací lhůta se vždy počítá od poslední závazné reprezentace, nikoliv od podání žádosti. Pokud už při schválení uplynula celá lhůta, může změna s výslovným souhlasem FAX nabýt účinnosti okamžitě.

**[PROZATÍMNÍ][OFFICIAL RUN DEFAULT]** Simulace má změnu země vytvářet jako extrémně výjimečný vícestupňový jev. Velmi nízké pravděpodobnosti mají především určit, zda oprávněný hráč vůbec začne o změně uvažovat a zda podá žádost. Rozhodnutí FAX se má opírat o splnění pravidel a konkrétní důvody; nemá jít o náhodný hod, který bez vysvětlení schválí nebo zamítne jinak totožný případ.

**[OTEVŘENO]** Přesné doklady a ověřování Country eligibility, číselné pravděpodobnosti a jejich kalibrace včetně extrémně vzácné AI žádosti o World, případné juniorské výjimky, přesná taxonomie dalších mimořádných nesportovních případů, úplný automatický a ruční workflow, důvody zamítnutí, podmínky případné druhé dobrovolné změny a detailní Admin UX. U změny `Country ↔ Country` výslovně zůstává otevřeno, zda a za jakých okolností smí FAX zkrátit nebo prominout standardní 122weekovou lhůtu.

**[ROZHODNUTO]** `MSA Tour` je společný zastřešující profesionální okruh. World Tour, Elite Tour, Challenger Tour a Development Tour jsou jeho součásti, nikoliv vzájemně se vylučující kariérní kategorie hráčů. Hráč není trvale přiřazen k jedné Tour a může nastupovat napříč nimi podle pravidel konkrétních turnajů.

# 11. Potenciál, vývoj a match policy

## 11.2 Potenciál

**[ROZHODNUTO][OFFICIAL RUN DEFAULT]** Zobrazovaná škála skutečného potenciálu používá v sestupném pořadí základní třídy:

`L, S, A, B, C, D, E, F`

Každá třída má vždy tři varianty `+`, bez znaménka a `−`. Úplné pořadí tedy začíná `L+`, `L`, `L−`, pokračuje `S+`, `S`, `S−` a stejným způsobem končí `F+`, `F`, `F−`.

**[PROZATÍMNÍ][OFFICIAL RUN DEFAULT PRO PRVNÍ VERZI]** Orientační převod potenciálového labelu na skrytý `Potential OVR` je:

| Potenciál | Potential OVR | Potenciál | Potential OVR | Potenciál | Potential OVR |
|---|---:|---|---:|---|---:|
| `L+` | 194 | `L` | 193 | `L−` | 192 |
| `S+` | 191 | `S` | 190 | `S−` | 189 |
| `A+` | 188 | `A` | 187 | `A−` | 186 |
| `B+` | 185 | `B` | 184 | `B−` | 183 |
| `C+` | 182 | `C` | 181 | `C−` | 180 |
| `D+` | 179 | `D` | 178 | `D−` | 177 |
| `E+` | 176 | `E` | 175 | `E−` | 174 |
| `F+` | 173 | `F` | 172 | `F−` | 171 |

Tato číselná mapa je prozatímní, protože byla potvrzena jako orientační první odhad. Labely `L+–F−`, existence jednoho celkového měkkého Potential OVR a jeho význam jsou naproti tomu rozhodnuté.

## 11.4 Vývoj během kariéry

**[PROZATÍMNÍ][OFFICIAL RUN DEFAULT PRO PRVNÍ VERZI]** První odhad generování a věkového středu je:

| Typ | Pravděpodobnost při vytvoření | Orientační střed věkového peaku | Orientační prime pásmo |
|---|---:|---:|---:|
| `Early Bloomer` | 16 % | 26 let | 24–28 let |
| `Standard` | 68 % | 29 let | 27–31 let |
| `Late Bloomer` | 16 % | 32 let | 30–34 let |

Tyto hodnoty jsou kalibračním prvním odhadem, nikoliv definitivní distribucí. Globální konkurence ve FAX světě může ovlivnit kariérní příležitosti a ranking, ale sama mechanicky neposouvá biologickou věkovou křivku každého hráče.

## 11.5 Přestávky

**[ROZHODNUTO PRO PRVNÍ VERZI][OFFICIAL RUN DEFAULT]** Maximální délka zdravotní přestávky je ve výchozím Official Runu tři minuty a jde o konfigurovatelnou hodnotu pravidel soutěže, nikoliv globální konstantu enginu.

**[ROZHODNUTO PRO PRVNÍ VERZI][OFFICIAL RUN DEFAULT]** Nominální přestávka mezi gamy/sety je ve výchozím Official Runu dvě minuty a je konfigurovatelným pravidlem zápasu.

# 12. Věk a retirement

## 12.2 Automatický retirement

**[ROZHODNUTO PRO SOUČASNOU VERZI]** Jakmile hráč v `birth_year_week` dosáhne věku 46 let, automaticky ukončí kariéru.

To znamená, že maximální běžný aktivní věk je 45 let. Takový případ má být velmi vzácný.

Pravidlo lze někdy později změnit, ale nyní je platné.

## 12.3 Návrat z retirementu

**[ROZHODNUTO]** Hráč, který skončil dříve než ve 46 letech, se může vrátit.

**[ROZHODNUTO]** Po automatickém retirementu ve 46 letech už návrat není možný.

# 14. Turnajový katalog

Původ: v90 §14.2; převzato doslovně včetně omezení statusu.

## 14.2 Současný oficiální testovací katalog tour a kategorií

**[ROZHODNUTO PRO SOUČASNOU PRACOVNÍ VERZI]** Official Run a jeho výchozí Official FAX Category Package nyní používají tuto strukturu:

### World Tour

1. World Championship,
2. World Tour Finals,
3. Diamond,
4. Emerald,
5. Platinum,
6. Gold,
7. Silver,
8. Bronze.

### Elite Tour

1. Copper,
2. Cobalt,
3. Iron,
4. Nickel,
5. Tin,
6. Zinc.

### Challenger Tour

1. MSA Challenger 100,
2. MSA Challenger 90,
3. MSA Challenger 85,
4. MSA Challenger 80,
5. MSA Challenger 70,
6. MSA Challenger 65,
7. MSA Challenger 60,
8. MSA Challenger 55,
9. MSA Challenger 50,
10. MSA Challenger 45,
11. MSA Challenger 40.

### Development Tour

1. ISD Future 25,
2. ISD Future 20,
3. ISD Future 15,
4. ISD Future 10,
5. ISD Future 5.

**[PROZATÍMNÍ CHARAKTER KATALOGU]** Toto je pevně zvolený základ pro současné testování a vývoj, ale nikoliv slib, že stejný katalog zůstane navždy. Výsledky simulací mohou vést k přejmenování, přesunutí, přidání nebo odebrání kategorií, změně jejich posloupnosti, případně k úplnému překopání celé struktury tour.

**[OTEVŘENO]** Přesná hierarchie, bodování, prize money, formáty, velikosti pavouků, kvalifikace a další pravidla jednotlivých kategorií se budou pomocí simulací postupně ladit.

## 14.3 Rozsah detailní simulace tour

Původní rozhodnutí v70; počty referenčních Editions se při závěrečné migraci musí porovnat s novější schválenou FAX šablonou. Zde se žádný nový počet nekanonizuje.

**[ROZHODNUTO PRO FAX PRE-ALPHA v70]** Nejvyšší **World Tour se simuluje celá**, včetně jednotlivých zápasů. **Elite Tour, Challenger Tour a Development Tour se v sezonním FAX průchodu nesimulují plně zápas po zápase.** Plná Elite Tour může přijít například v alphě; není podmínkou první pre-alpha. Referenční sezona obsahuje 80 skutečných World Tour Editions, nikoliv 80 turnajů souhrnně ve všech Tours. Počet nižších soutěží se doplní podle potřeb testovacího světa.

# 18. Rankingová politika FAX

Obecné rankingové kontrakty, historie, verzování a správa PR Case zůstávají v [Engine Masteru](SQUASH_ENGINE_MASTER_VISION.md), §18. Následující hodnoty jsou Official Run defaulty, nikoli nově stanovené globální konstanty.

## 18.2 Best N a tie-break

**[ROZHODNUTO][OFFICIAL RUN DEFAULT]** První sezona Official Runu má výchozí `Best 15`: do rankingu se započítá nejvýše 15 nejlepších aktuálně platných turnajových výsledků hráče. Nejde o pevnou globální hodnotu enginu ani o hodnotu vnucenou všem sezonám.

**[ROZHODNUTO][OFFICIAL RUN DEFAULT]** Official MSA Ranking nepoužívá sdílené pořadí. I hráči se stejným součtem bodů mají vždy jedinečnou oficiální pozici; stejný počet bodů se normálně zobrazí, ale pořadí rozhodne tie-break.

Výchozí tie-break se použije postupně v tomto pořadí:

1. porovnají se bodové hodnoty všech započítávaných výsledků v aktuálním Best N, seřazené od nejvyšší k nejnižší; rozhodne první rozdílná hodnota,
2. pokud je celá skladba započítávaných bodových výsledků totožná, porovná se jejich profil stáří a přednost má hráč s novější rozhodnou skladbou výsledků,
3. pokud shoda trvá, přednost má lepší pozice v bezprostředně předchozím Official MSA Ranking snapshotu,
4. pokud neexistuje ani předchozí rozhodující pořadí nebo je stále shoda, rozhodne stabilní uložený reprodukovatelný tie-break token; nejde o nový náhodný hod při každém zobrazení.

## 18.4 Protected Ranking — FAX policy

### 18.4.1 Nárok

**[ROZHODNUTO][OFFICIAL RUN DEFAULT]** Výchozí minimum pro získání PR je 30 započitatelných weeků nedobrovolné absence. Jde o hodnotu v sezonní `Protected Ranking Policy`, nikoliv o globální konstantu enginu.

### 18.4.3 Hodnota PR

**[PROZATÍMNÍ][OFFICIAL RUN DEFAULT]** Současná výchozí hodnota PR se vypočítá z prvních 15 oficiálních rankingových snapshotů od začátku `PR Case`:

1. vezme se aritmetický průměr hráčových skutečných rankingových pozic v těchto 15 snapshotech,
2. průměr se zhorší o 10 %,
3. výsledek se vždy zaokrouhlí k horšímu pořadí.

Vzorec:

`PR = ceil(průměr prvních 15 rankingových pozic × 1,10)`

Například průměr `13,4` se změní na `14,74` a výsledkem je `PR 15`; průměr `5,0` vytvoří `PR 6`.

Původní patnáctiweekové okno se kvůli výjimečnému testovacímu návratu neposouvá. Případné skutečně dosažené výsledky se normálně projeví v oficiálních snapshotech uvnitř tohoto okna.

Tento výpočet je pracovní default určený k testování simulacemi a může být později změněn.

### 18.4.4 Použití a expirace

**[ROZHODNUTO][OFFICIAL RUN DEFAULT]** `PR Case` musí být poprvé aktivován návratem do turnaje nejpozději do tří let od svého začátku, tedy do 183 weeků. Jestli hráč do této lhůty žádný návratový turnaj nezahájí, možnost využít dané PR zanikne. Hráč se může později vrátit běžně, pouze už bez tohoto PR. Tříletá hodnota je nastavením sezonní `Protected Ranking Policy`; jiný Run či sezona ji může mít jinou.

**[PROZATÍMNÍ][OFFICIAL RUN DEFAULT]** Po prvním návratovém turnaji lze zbývající použití čerpat po dobu 61 weeků. Toto období začne prvním návratovým turnajem, i když byl hráč přijat podle skutečného rankingu nebo přes WC a PR při něm nespotřeboval. PR skončí dříve, pokud hráč vyčerpá všechna použití.

**[ROZHODNUTO][OFFICIAL RUN DEFAULT]** PR lze v současném Official Runu používat pouze pro běžné individuální turnaje World Tour a Elite Tour. Výchozími výjimkami jsou World Championship, World Tour Finals, týmové soutěže, kontinentální mistrovství, Challenger Tour a Development Tour. Seznam povolených a zakázaných soutěží je součástí `Protected Ranking Policy`, takže jiné Runy nebo sezony mohou používat jiné nastavení.

**[ROZHODNUTO][OFFICIAL RUN DEFAULT]** Výchozí počet použití závisí na počtu započitatelných weeků:

- 30–45 weeků absence: 8 použití,
- 46–60 weeků absence: 10 použití,
- 61 a více weeků absence: 12 použití.

Tyto hranice a počty jsou součástí sezonní Protected Ranking Policy a lze je v jiné sezoně změnit. Konkrétní hráč však vždy dokončí svůj `PR Case` podle snapshotu politiky uloženého při začátku případu.

# 19. Finance FAX

## 19.2 Financial Level

**[ROZHODNUTO PRO OFFICIAL FAX DEFAULT]** Protože je squash ve světě FAX globálním sportem s obecně širší možností profesionálního zajištění, výchozí distribuce Financial Levelu má být štědřejší než přímá kopie reálného tenisu. Hráč v TOP 1000 má mít vysokou pravděpodobnost prostředků na běžný profesionální Tour kalendář, nikoliv automatickou garanci libovolné cesty, každého turnaje nebo elitního zázemí.

Ligový squash je pouze světové vysvětlení této obecnější ekonomické situace.

# 26. Vybrané soutěže FAX

Převzato v původním rozsahu §26: jde o obsah Official Runu, nikoliv povinný obsah každého Runu. Obecné formáty a požadavky na engine zůstávají v Engine Masteru.

## 26.2 Individual World Championship

**[ROZHODNUTO PRO PRE-ALPHA v70]** Individuální MS je součástí první pre-alpha. Použije pavouk s kvalifikací a prakticky funguje jako další turnaj Tour se zvláštním významem, nikoliv jako oddělený turnajový engine.

**[ROZHODNUTÝ DEFAULT]** Main Draw má výchozí velikost **128 hráčů**. Velikost a konkrétní uspořádání kvalifikace se testují a mohou se lišit mezi ročníky. Národní kvóty se pro toto MS nezavádějí; jsou případným pozdějším tématem olympiády.

**[STARŠÍ NÁVRH]** Umístění přibližně kolem W48–W50 a velmi vysoká bodová tabulka. Konkrétní dřívější čísla nejsou canonem.

## 26.5 Národní mistrovství

**[ROZHODNUTO V PRINCIPU][OFFICIAL RUN DEFAULT]** Official Run bude obsahovat národní mistrovství jednotlivých zemí. Nebudou vznikat automaticky ve všech zemích najednou; budou se přidávat postupně spolu s rozšiřováním světa, počtu hráčů a simulovaného squashového prostředí.

**[PROZATÍMNÍ][OFFICIAL RUN DEFAULT]** V první fázi budou národní mistrovství pouze u největších squashových zemí. Později se budou postupně přidávat také u menších zemí.

**[OTEVŘENO]** Přesný počáteční seznam zemí, termíny zavedení dalších mistrovství, eligibility, formáty, kapacity, bodování, prize money a umístění v kalendáři.

## 26.7 Olympijské hry

**[CÍLOVÝ ROZSAH PO PRE-ALPHĚ][OFFICIAL RUN DEFAULT]** Olympijské hry jsou vedle MSA Tour a juniorského mistrovství světa součástí veřejně simulovaného rozsahu Official Runu. Jejich zápasy se simulují stejným Match Enginem a ukládají se do Scores, statistik a Match Replay.

**[ODLOŽENO]** Periodicita, sezonní a weekové umístění, eligibility, kvalifikace, počet hráčů, formát, bodování, veřejná značka a ostatní olympijská pravidla. Jde o obsah Official Runu, nikoliv o další univerzální soutěž vnucenou všem Runům.
