# FAX Master

> Rozdělení nabývá účinnosti po výslovném schválení vlastníkem a začlenění do `buuk`. Do té doby platí [původní v90](SQUASH_ENGINE_MASTER_V90_ORIGINAL.md) a novější výslovná rozhodnutí vlastníka. Archiv zachovává původní znění a číslování v90. Otevřené otázky ani návrhy se převodem nemění v rozhodnutí.

> **[ROZHODNUTO 30. 12. 2026 – D4A]** Radim schválil architekturu rozdělení a dokončení kandidáta k integraci. Autorita se mění až začleněním do `buuk`. Sloučení vyžaduje samostatný souhlas vlastníka. [Rozhodnutí D4A](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8228156590)

**Rozsah a přednost:** FAX Master vymezuje konkrétní fiktivní svět, oficiální FAX balíčky a reference. Definice statusů, pravidel jejich výkladu, univerzální mechanismy a release brána jsou v [Engine Masteru](SQUASH_ENGINE_MASTER_VISION.md). Po schválení a integraci migrace je tento Master autoritou výhradně pro FAX; jiné sportovní balíčky mu nepodléhají. FAX default není automaticky globální konstanta; nemůže přepsat `ENGINE INVARIANT`. V původních citacích znamená „Official Run“ rozsah podle původního kontextu, nikoliv každý Run. Původní čísla § zůstávají stabilní.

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

Původní §28 bod 23 používal formulaci „Počáteční aktivní hráči mají 15–45 let a již retired předhistorické hráče nepotřebujeme.“ Podrobnější §9.1 výslovně připouští i dosud pre-Tour prospects v ne-retired poolu; tato poznámka zachovává původní formulaci, nikoliv nový požadavek na jejich aktivní status.

## 9.2 Pravidelný příchod nových hráčů

**[ROZHODNUTÝ SMĚR – KALIBRACE ODLOŽENA]** Při stálém Squash Levelu má ve světě FAX počet aktivních profesionálů dlouhodobě mírně růst. Model, procenta a kalibrace zůstávají odložené do testování generování hráčů, vývoje a odchodů. Například při nezměněné úrovni 5 se sleduje trend napříč sezonami. Jednotlivá sezona může vykázat pokles. Viz [#2476](https://github.com/Jasmetk0/squash-tour-beta/issues/2476) a [záznam k #2477](https://github.com/Jasmetk0/squash-tour-beta/blob/a67574fa6f28b89820ff3126b68d9f07d05cae7f/CURRENT_STATE.md#L116-L119).

**[ROZHODNUTO]** Každý nový hráč se objeví přesně v týdnu svých 15. narozenin. Původ: v90 §9.2; v FAX je to rozhodnutý generační věk. Dříve než v tomto věku se hráč nestává aktivním prospectem; předpřipravené profily jsou pouze opt-in Admin náhledem (§9.5 Engine Masteru).

**[ROZHODNUTO]** Vstup může nastat v kterémkoliv weeku od 15 let. Pro první vstup na Tour neexistuje další pevná maximální věková hranice typu 25 let. Novější obecná policy v87 určuje samostatný Turn Pro; toto není obnovení historického triggeru vstupu přihláškou nebo WC.

## 9.3 Ruční hráči

**[ROZHODNUTO V PRINCIPU]** Admin může kdykoliv během Runu ručně vytvořit hráče ve věku 15–45 let. Jeho minulost, ranking a přesný okamžik vstupu na Tour se dořeší později. Původ: v90 §9.3; konkrétní věkové rozpětí navazuje na FAX lifecycle §12, obecná schopnost ruční tvorby je v Engine Masteru §9.3.

# 10. Sportovní identita a Tour

## 10.3 Sporting Representation a MSA Tour

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI][OFFICIAL RUN DEFAULT]** Konkrétní FAX zobrazení obecných typů z Engine §10.3: `World` používá kód `WRL` a symbol zeměkoule, `FAX Neutral` kód `NTL` a neutrální znak FAX. Nejde o Country entity. Původ: v90 §10.3.

**Hranice první pre-alphy:** platí omezení `PAQ-143` v [Engine Masteru](SQUASH_ENGINE_MASTER_VISION.md), §31.25. Níže zachované plánované zásady samy neumožňují pozdější přestup země v první pre-alphě. Obecné identity a historické snapshoty zůstávají v Engine Masteru §10.3.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI][OFFICIAL RUN DEFAULT]** `World` je dobrovolná identita hráče, který se sportovně hlásí k celému světu, nikoliv vynucená neutralita. Uložený důvod používá nejméně taxonomii `Personal Global Identity / No National Affiliation / Stateless or Displaced / No Recognised Federation`. Ručně vytvořený hráč může s World začít. Hráčská AI o něj může velmi vzácně požádat; přesná pravděpodobnost a kalibrace zůstávají otevřené. Zahájení vždy schválí FAX a určí effective week.

Pokud hráč nikdy nenastoupil v závazné oficiální národní reprezentaci, může World začít ve schváleném effective weeku. Pokud už za zemi závazně nastoupil, musí před účinností uplynout zbývající část standardní 122weekové lhůty od posledního takového startu. Přechod `Country ↔ World` se počítá jako jedna běžná dobrovolná změna Sporting Representation a neslouží k obcházení limitu změn.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI][OFFICIAL RUN DEFAULT]** `FAX Neutral` používá FAX při suspendaci národní federace, sankčním či integritním opatření nebo jiné výslovně odůvodněné regulační situaci. Není osobní volbou, nesmí se zaměňovat s World a nespotřebuje hráčovu běžnou dobrovolnou změnu. Po ukončení statusu se obnoví předchozí stále platná Country či World reprezentace, není-li současně schválena jiná účinná změna.

Hráči s World i FAX Neutral mohou normálně nastupovat na individuální MSA Tour a mají stejné rankingy, body, prize money, tituly a osobní rekordy jako ostatní. Nemohou být nominováni do národního týmu a nevzniká z nich automatický světový tým. Případný budoucí `World Select` by byl pouze samostatná exhibice, nikoliv země nebo účastník Team World Championship.

Toto je týmová policy FAX. U Neutral se použije její tehdy účinná verze podle [Engine Masteru §10.3](SQUASH_ENGINE_MASTER_VISION.md#103-původ-sporting-representation-a-zařazení-do-tour) a D2A.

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

**[ROZHODNUTO PRO PRVNÍ VERZI][OFFICIAL RUN DEFAULT]** Nominální přestávka mezi gamy/sety je ve výchozím Official Runu dvě minuty a je konfigurovatelným pravidlem zápasu. Obecný recovery kontrakt (skutečně uplynulý čas, bez resetu nebo bonusu za ošetření) zůstává jediným autoritativním pravidlem Engine Masteru §11.5; výjimky a skutečné mezihrové tempo mají tam zachované statusy.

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

**[ROZHODNUTO]** Nabízeným Official Run defaultem je vestavěný `Official FAX Category Package`; Run jej však nemusí při založení ani později použít. (Původ: v90 §4.6.)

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

Rozsah simulace podle původního rozhodnutí v70. Platný počet edic hlavní reference určuje D3A v §14.4.

**[ROZHODNUTO PRO FAX PRE-ALPHA v70]** Nejvyšší **World Tour se simuluje celá**, včetně jednotlivých zápasů. **Elite Tour, Challenger Tour a Development Tour se v sezonním FAX průchodu nesimulují plně zápas po zápase.** Plná Elite Tour může přijít například v alphě; není podmínkou první pre-alpha. Původní v70 scénář obsahuje 80 skutečných World Tour Editions. D3A ho zachovává jako samostatnou regresní zátěž. Počet nižších soutěží se doplní podle potřeb testovacího světa. Elite, Challenger a Development Tour mají souhrnné výsledky a důsledky (původní §28 bod 52).

## 14.4 Referenční sezona 76 Editions — v0.3 (18. 12. 2026)

**[ROZHODNUTO 22. 12. 2026 – REFERENČNÍ FAX KALENDÁŘ]** W61/O37 se 76 World Tour Editions (75 řádných edic a Finals) je nová kanonická reference FAX. Starší 80ediční scénář zůstává samostatnou historickou evidencí. [Rozhodnutí D06](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/docs/coordination/GEN2_COORDINATION_CHECKPOINT_2026_12_22.md#L197-L199)

Verze v0.3 obsahuje WC 1, Finals 1, Diamond 3, Emerald 5, Platinum 7, Gold 11, Silver 17 a Bronze 31. Původní v0.1 je návrh. Podrobnosti této verze mají zdroj v [#2271](https://github.com/Jasmetk0/squash-tour-beta/issues/2271) a verzovaný testovací vstup v [#2272](https://github.com/Jasmetk0/squash-tour-beta/pull/2272).

- [Výslovná volba vlastníka](https://github.com/Jasmetk0/squash-tour-beta/issues/2271#issuecomment-7853121527): Finals 8 účastníků, dvě skupiny po čtyřech, z každé dva do semifinále; nikoliv univerzální geometrie. Tím se nahrazuje v0.1 návrh 16 hráčů pouze pro tuto referenci.
- [Delegované bodování Finals a harmonogram Entry v0.2](https://github.com/Jasmetk0/squash-tour-beta/issues/2271#issuecomment-7853221959): konkrétní testovací politika, nikoliv globální pravidlo.
- [Oprava v0.3 od vlastníka](https://github.com/Jasmetk0/squash-tour-beta/issues/2271#issuecomment-7853281355): Qualified nesmí převýšit první prohru MD; v tomto profilu 0,8 % hodnoty titulu proti 1 % za první prohru MD. Oznámení všech 76 edic společně před první přihláškou (v konkrétním profilu předchozí SW56), nikoliv univerzální deadline pro všechny Runy. Samostatná Entry okna.
- 5 258 plánovaných zápasů při plném obsazení (aritmetika návrhu, nikoliv tvrzení o aktuálním runtime).
- **[ROZHODNUTO 30. 12. 2026 – D3A]** Hlavní dlouhodobá reference FAX používá 76 edic za sezonu (75 + Finals), alespoň 25 celých sezon a nejméně 1 000 počátečních hráčů. Starší 80ediční scénář je samostatná regresní zátěž. W80 měří 80 týdnů. Ostatní kvalitativní brány určuje Engine Master §31.28/31.41. [Rozhodnutí D3A](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8228156590)

# 15. Přihlášky a kvalifikace FAX

## 15.1 Výchozí entry timing

**[ROZHODNUTÝ VÝCHOZÍ TIMING PRO PRE-ALPHA v70]**

- Main Entry Window trvá dva weeky,
- bezprostředně následuje jeden week dlouhý Qualification Entry Window,
- potom zbývá několik weeků na stabilizaci seznamů, odhlášení, WC a přípravu losu,
- konkrétní weeky a délky obou oken lze změnit u jednotlivého turnaje.

Příklad při první kvalifikaci ve weeku 20:

- weeky `13–14`: Main Entry Window,
- konec weeku 14: hlavní uzávěrka; výchozí snapshot je ranking po weeku 13,
- week 15: Qualification Entry Window,
- weeky `16–18`: stabilizace seznamů,
- začátek weeku 19: vytvoření losů,
- week 20: první kvalifikační zápasy.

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

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** U hráčů s nulou bodů se třetí vrstva vykládá doslovně: dříve klasifikovaný nulový hráč stojí před prvním novým Tour Playerem bez předchozí pozice. Pokud žádný ze shodných nových hráčů předchozí pozici nemá, rozhodne jejich již uložený stabilní rankingový tie-break token. Samotné technické pořadí vložení do databáze pořadí nikdy neurčuje.

Původ: v90 §18.2; výklad výchozí FAX tie-break policy výše, nikoliv předepsaná třetí vrstva všech jiných Ranking Policies.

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

## 19.1 Prize money

**[ROZHODNUTO]** Jsou-li v Official Runu prize money nakonfigurované, jejich tabulky se budou během let měnit. Původ: v90 §14.1; nejde o povinnost konfigurovat prize money v každém Runu ani o podmínku pre-alphy.

## 19.2 Financial Level

**[ROZHODNUTO PRO OFFICIAL FAX DEFAULT]** Protože je squash ve světě FAX globálním sportem s obecně širší možností profesionálního zajištění, výchozí distribuce Financial Levelu má být štědřejší než přímá kopie reálného tenisu. Hráč v TOP 1000 má mít vysokou pravděpodobnost prostředků na běžný profesionální Tour kalendář, nikoliv automatickou garanci libovolné cesty, každého turnaje nebo elitního zázemí.

Ligový squash je pouze světové vysvětlení této obecnější ekonomické situace.

# 23. Veřejné weby FAX

## 23.4 MSA navbar

**[ROZHODNUTO V PRINCIPU]** Oficiální MSA web používá klasický stálý vodorovný navbar, nikoliv Admin sidebar. Po najetí myší na hlavní kategorii se rozbalí nabídka jejích dalších stránek; stejná nabídka musí být dostupná také kliknutím a klávesnicí.

**[ODLOŽENO]** Přesné hlavní kategorie, jejich názvy, pořadí a strom podstránek MSA navbaru uživatel navrhne později. V současném bloku byly výslovně přeskočeny a žádný asistentský seznam se proto nepovažuje za rozhodnutý.

**[STARŠÍ SILNĚ ROZPRACOVANÝ NÁVRH]** Dřívější navigace používala:

`MSA | Rankings | Tour | Players | Countries | H2H | Stats | Predictions | Search | Season/Week selector`

Tato struktura je vhodný základ, ale nebyla v aktuálním dialogu kompletně znovu potvrzena.

Možné sekce z předchozího návrhu:

- Rankings a Race,
- Season Hub, Calendar, Current Week a Match Center,
- Players, Prospects a Retired Players,
- Countries a Country Ranking,
- H2H Explorer a Player Comparison,
- Records, Streaks, Awards a Era Rankings,
- Predictions,
- globální Search.

## 23.5 Veřejné weby a značky

**[ROZHODNUTO]** Pro FAX je hlavní oficiální web MSA; jako poslední Viewer fallback se použije jeho hlavní stránka, pokud je v cílovém Runu dostupná. Pokud Run nemá dostupný veřejný web, platí neutrální stav zachovávající kontext podle [Engine Masteru §3.9](SQUASH_ENGINE_MASTER_VISION.md#39-výchozí-run-a-globální-přepínání).

**[ROZHODNUTO]** MSA je oficiální sportovní web a současný hlavní předmět návrhu. Obsah, který by v reálném světě nepatřil světové sportovní organizaci, se nemá bezdůvodně schovávat do MSA. Budoucí samostatné weby mohou zahrnout například sázkový web, `FAX Game`, sportovní média nebo analytický web; jejich přesný seznam, názvy a funkce zatím nejsou rozhodnuté a budou se přidávat postupně.

## 23.6 Historická MSA homepage

**[ROZHODNUTO]** Úvodní stránka MSA je živá titulní stránka oficiální sportovní organizace, ne statický rozcestník. Její obsah se vždy skládá podle globálně vybraného season/weeku.

**[ROZHODNUTO]** Při otevření historického weeku MSA homepage ukazuje svět tak, jak byl v daném okamžiku oprávněně známý: tehdejší probíhající či nejbližší turnaje, již dostupné čerstvé výsledky, tehdejší lídry žebříčků a další veřejné souhrny. Nesmí prozradit pozdější výsledky ani budoucí změny.

**[ODLOŽENO]** Zda MSA dostane také samostatnou stránku `News`, na kterých dalších Viewer stránkách či veřejných webech se zprávy použijí, úplný archiv, filtry, layout, textové šablony, styl a přesné redakční workflow.

**[ODLOŽENO]** Přesná skladba, pořadí, velikost a vizuální provedení bloků MSA homepage.

**[ROZHODNUTO]** MSA homepage obsahuje automaticky vytvářené veřejné zprávy; obecný kontrakt World Event Logu a redakčního podání viz Engine Master §23.6.

**[OTEVŘENO — PŮVODNÍ OQ-50]** Konečné kategorie a podstránky MSA, které uživatel navrhne později; seznam, značky a funkce dalších veřejných webů; detailní MSA homepage včetně výslovně přeskočeného návrhu hlavního bloku `Current Week`, umístění automatických zpráv a hráčské profily; zda vznikne samostatná MSA stránka `News` a na kterých dalších Viewer stránkách či webech se zprávy použijí. Jde o konkrétní návrh FAX webů; obecný aplikační UX zůstává v Engine Masteru §30, OQ-50.

## 23.9 Scores

**[CÍLOVÝ ROZSAH VIEWERU, MIMO PRVNÍ PRE-ALPHU]** `Scores` pokrývá celý skutečně simulovaný veřejný rozsah: detailně simulovanou část MSA Tour, juniorské mistrovství světa, olympijské hry a případné později přidané veřejné soutěže. Běžné juniorské turnaje se tím nezačínají simulovat.

Původ: v90 §23.9; obecná funkcionalita Scores a Match Replay zůstává v Engine Masteru §23.9.

# 26. Vybrané soutěže FAX

Převzato v původním rozsahu §26: jde o obsah Official Runu, nikoliv povinný obsah každého Runu. Obecné formáty a požadavky na engine zůstávají v Engine Masteru.

## 26.1 World Tour Finals

**[ROZHODNUTO]** Výchozí Official FAX konfigurace zahrnuje jen individuální bodované soutěže nejvyšší **World Tour**, včetně World Championship zařazeného do této Tour; body z Elite, Challenger, Development a týmových soutěží se do této Race nezahrnují.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA]** World Tour Finals jsou individuální sezonní turnaj v pre-alpha Official Runu.

**[STARŠÍ NÁVRH, NAHRAZEN]** Pevná osmička, jméno `The Eight / Final Eight`, ladder se zvýhodněním pozic Race nebo dvě skupiny po čtyřech byly dřívější návrhy. Zde nejsou univerzálním ani definitivním FAX canon formátem. Novější výslovná volba vlastníka pro konkrétní referenční šablonu v0.3 (8 hráčů, dvě skupiny po čtyřech) je zaznamenána v §14.4; nejde o rozpor ani automatickou volbu všech ročníků.

**[ODLOŽENO]** Konkrétní výchozí počet účastníků a počet započítaných výsledků Official FAX sezony, definitivní značka Finals, konkrétní číselné rankingové tabulky jednotlivých fází Finals a zbývající otevřené formátové detaily dle 15.14, sankční důsledky neodůvodněného odstoupení a detailní předběžný rezervační workflow.

## 26.2 Individual World Championship

**[ROZHODNUTO PRO PRE-ALPHA v70]** Individuální MS je součástí první pre-alpha. Použije pavouk s kvalifikací a prakticky funguje jako další turnaj Tour se zvláštním významem, nikoliv jako oddělený turnajový engine.

**[ROZHODNUTÝ DEFAULT]** Main Draw má výchozí velikost **128 hráčů**. Velikost a konkrétní uspořádání kvalifikace se testují a mohou se lišit mezi ročníky. Národní kvóty se pro toto MS nezavádějí; jsou případným pozdějším tématem olympiády.

**[STARŠÍ NÁVRH]** Umístění přibližně kolem W48–W50 a velmi vysoká bodová tabulka. Konkrétní dřívější čísla nejsou canonem.

## 26.3 Team World Championship

**[CÍLOVÝ OBSAH OFFICIAL RUNU, MIMO PRVNÍ PRE-ALPHA]** Official Run má obsahovat mužský Team World Championship.

**[ROZHODNUTO]** Team World Championship se koná každý lichý kalendářní rok, tedy jednou za dva roky.

**[ROZHODNUTO]** Každý mezistátní duel obsahuje přesně šest individuálních zápasů. Každý zápas se hraje BO5 do 11 bodů o dva body.

### Rankingový snapshot, soupiska a sestava

**[ROZHODNUTO]** Celé mistrovství používá jediný pevný `Team Championship Ranking Snapshot`. Stejně jako u běžného turnaje jde o poslední dokončený Official MSA Ranking snapshot před rozhodným roster lockem. Pozdější rankingové změny během šampionátu už nominace ani pořadí pozic nemění.

**[ROZHODNUTO]** Hráč, který v tomto rozhodném snapshotu vůbec není klasifikován, nesmí být na turnajovou soupisku nominován ani později použit jako náhrada. Nestačí, že se do rankingu dostane až po roster locku.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** K národnímu týmu je způsobilý pouze hráč s typem Sporting Representation `Country` platným k rozhodnému roster locku a reprezentující právě danou zemi. `World` ani `FAX Neutral` nelze nominovat. Team World Championship neobsahuje tým World či Neutral; případný budoucí `World Select` může existovat jen jako oddělená exhibice mimo stav a statistiky tohoto šampionátu.

U Team World Championship je rozhodnuto šest pozic v duelu a možnost neúplné sestavy s technickými W/O, nikoliv univerzální minimum atributu pro každou týmovou Edition.

**[ROZHODNUTO]** Pro každý mezistátní duel země vybere ze své uzamčené turnajové soupisky až šest dostupných hráčů. Mezi jednotlivými duely lze sestavu měnit.

**[ROZHODNUTO]** Vybranou šestici engine automaticky seřadí podle pevného rankingového snapshotu celého mistrovství. Kapitán nebo výběrová AI smí rozhodnout, kdo nastoupí, ale nesmí hráče takticky přeházet mezi pozicemi. Hraje tedy národní `#1` proti `#1` až `#6` proti `#6`.

### Mimořádné náhrady po roster locku

**[ROZHODNUTO]** Po uzamčení soupisky je náhrada možná pouze kvůli doloženému zranění, nemoci nebo jiné skutečně závažné mimořádné události. Taktická výměna, reakce na formu či ranking nebo snaha zlepšit matchup nejsou povoleným důvodem.

**[ROZHODNUTO]** Každou náhradu jednotlivě schvaluje FAX. Nový hráč musí splnit běžnou reprezentační eligibility a musí být klasifikován už v původním rankingovém snapshotu mistrovství.

**[ROZHODNUTO]** Náhrada je pro danou Tournament Edition trvalá a probíhá jedna za jednoho. Nahrazený hráč je ze soupisky definitivně vyřazen, v pozdější fázi stejného mistrovství se nemůže vrátit a počet hráčů nikdy nesmí překročit `roster_capacity`.

**[ROZHODNUTO]** Počet mimořádných náhrad nemá pevný číselný strop. Každá jednotlivá výměna je však samostatně posuzovaná a má být extrémně vzácná; neomezenost nesmí vytvořit zadní cestu k průběžnému přestavování soupisky.

### Neúplná sestava a technické W/O

**[ROZHODNUTO]** Pokud země pro konkrétní duel nemá šest dostupných oprávněných hráčů, nastoupí všichni dostupní hráči v pořadí podle pevného rankingového snapshotu na nejvyšších obsazených pozicích. Chybějí nejnižší pozice sestavy; například s pěti hráči vznikne W/O na pozici `#6`.

**[ROZHODNUTO PRO TEAM TIE-BREAK]** Pouze pro výpočet výsledku mezistátního duelu, souhrnného rozdílu setů a případně míčů se toto technické W/O započítá ve prospěch soupeřovy země jako `3:0` na sety a `33:0` na míče, tedy ekvivalent tří setů `11:0`. Ve výsledku musí zůstat viditelně označeno jako `W/O`, nikoliv jako skutečně odehraný zápas.

**[POZDĚJI]** Ve fiktivním světě FAX by neschopnost země postavit plnou sestavu vedla také k vysoké pokutě. Výše, workflow ani ekonomický dopad této pokuty se nyní nesimulují a nejsou součástí současného pravidlového modelu.

**[ROZHODNUTO]** Pokud šest dvouher skončí `3:3`, vítěze země určí v tomto pořadí:

1. lepší souhrnný rozdíl vyhraných a prohraných setů ve všech šesti dvouhrách,
2. při shodě lepší souhrnný rozdíl získaných a ztracených míčů ve všech šesti dvouhrách,
3. při úplné shodě vítěz dvouhry hráčů na pozici číslo 1.

**[STARŠÍ NÁVRH]** Dříve se uvažoval dvouletý cyklus, W23–W24 a field 32 nebo 48 zemí.

**[ODLOŽENO]** Počet zemí, kvalifikace, skupinová a vyřazovací struktura, přesný turnajový formát, kalendářní weeky, konkrétní výchozí `roster_capacity` jednotlivých Editions, úplný seznam uznávaných důkazů a Admin workflow náhrad a přesné pořadí odehrání šesti dvouher. Otázka skupin a play-off byla výslovně přeskočena. Dříve navržené automatické pořadí od pozice `#6` k `#1` bylo odmítnuto; pořadí rozhodně nemá být mechanicky od nejhorších hráčů k nejlepším.

Obecné roster_capacity / roster_lock_week a technické W/O bez falešné individuální historie: [Engine Master](SQUASH_ENGINE_MASTER_VISION.md), §26.3.

## 26.4 Kontinentální mistrovství

**[ROZHODNUTO]** Official Run obsahuje individuální mistrovství pro každý kontinent.

**[ROZHODNUTO]** Official Run obsahuje také týmové mistrovství pro každý kontinent.

**[ROZHODNUTO][RUN CONFIG]** Konkrétní periodicita zde není stanovena: zda budou individuální nebo týmová kontinentální mistrovství v Official Runu každoročně, ob rok nebo jinak, určí uživatel při tvorbě obsahu Runu. Není to nevyřešená otázka funkčnosti enginu a nemá se znovu pokládat jako engine rozhodnutí.

**[ODLOŽENO]** Přesné formáty, kvalifikace, počet účastníků, soupisky, bodování, umístění v kalendáři a řešení nerozhodného týmového skóre.

## 26.5 Národní mistrovství

**[ROZHODNUTO V PRINCIPU][OFFICIAL RUN DEFAULT]** Official Run bude obsahovat národní mistrovství jednotlivých zemí. Nebudou vznikat automaticky ve všech zemích najednou; budou se přidávat postupně spolu s rozšiřováním světa, počtu hráčů a simulovaného squashového prostředí.

**[PROZATÍMNÍ][OFFICIAL RUN DEFAULT]** V první fázi budou národní mistrovství pouze u největších squashových zemí. Později se budou postupně přidávat také u menších zemí.

**[OTEVŘENO]** Přesný počáteční seznam zemí, termíny zavedení dalších mistrovství, eligibility, formáty, kapacity, bodování, prize money a umístění v kalendáři.

## 26.6 IFSL a ligový squash

**[POZDĚJI]** Ligový/klubový squash může patřit do stejného fiktivního univerza, ale není současnou prioritou Squash Enginu.

Starší ligový návrh připouštěl remízy v týmovém výsledku. To není v rozporu s pravidlem, že jednotlivá dvouhra nikdy remízou skončit nesmí.

## 26.7 Olympijské hry

**[CÍLOVÝ ROZSAH PO PRE-ALPHĚ][OFFICIAL RUN DEFAULT]** Olympijské hry jsou vedle MSA Tour a juniorského mistrovství světa součástí veřejně simulovaného rozsahu Official Runu. Jejich zápasy se simulují stejným Match Enginem a ukládají se do Scores, statistik a Match Replay.

**[ODLOŽENO]** Periodicita, sezonní a weekové umístění, eligibility, kvalifikace, počet hráčů, formát, bodování, veřejná značka a ostatní olympijská pravidla. Jde o obsah Official Runu, nikoliv o další univerzální soutěž vnucenou všem Runům.

# 31. Obsahová akceptační šablona FAX

## 31.19 Minimální FAX testovací šablona pro akceptační průchod

Původ: Engine Master v90 §31.19. Jde o obsahové otázky konkrétní FAX testovací šablony, nikoliv další globální pravidla enginu. Statusy a identifikátory PAQ jsou převzaty beze změny. Obecná release brána, kopírování verzované šablony do editovatelného Runu a PAQ-142 zůstávají v [Engine Masteru](SQUASH_ENGINE_MASTER_VISION.md), §31.19. Odkaz na §9.1 u PAQ-136 zahrnuje FAX pool v tomto dokumentu a tři předstartovní varianty v Engine Masteru §9.1; PAQ-138 níže cituje původní znění v70 o 80 edicích. Aktuální referenční a regresní scénář určuje D3A v §14.4.

135. **PAQ-135 [PA0][CONTENT] – Jaký World dataset zemí, regionů, časových pásem a populační historie je minimálně úplný?** Příklad: každá země použitá hráčem či turnajem má platnou identitu a potřebná data pro příslušný week.
136. **PAQ-136 [ČÁSTEČNĚ ROZHODNUTO v70][PA0][CONTENT] – Počáteční hráči a ranking?** Minimum a tři testovací předstartovní varianty určuje 9.1; Race začíná od nuly. Finální roster, matematika a FAX canon nejsou vybrané.
137. **PAQ-137 [PA0][CONTENT] – Jaká první hierarchie Competition Systems, Tours a Categories je pro akceptační sezonu autoritativní?** Příklad: tierové kategorie mají lokální pořadí a speciální soutěž může mít `tier_rank = null`.
138. **PAQ-138 [ČÁSTEČNĚ ROZHODNUTO v70][PA0][CONTENT] – Testovací kalendář?** Referenčních 80 skutečných World Tour Editions za sezonu, další nižší soutěže souhrnně podle potřeby. Konkrétní názvy, místa, týdny a rozdělení kategorií zůstávají obsahem šablony.
139. **PAQ-139 [PA0][CONTENT] – Jaké šablony formátů, entry, qualification, draw a lifecycle policy budou přiřazené jednotlivým kategoriím?** Příklad: Ranked turnaj má úplnou Q/Main Draw strukturu a všechny deadlines.
140. **PAQ-140 [PA0][CONTENT] – Jaké bodové tabulky, Best N, PR a disciplinární defaulty platí v první testovací sezoně?** Příklad: každý dosažitelný výsledek Ranked Edition má právě jednu konečnou hodnotu.
141. **PAQ-141 [RESOLVED v70][PA1][CONTENT] – Speciální soutěže první pre-alpha?** Individuální MS s pavoukem/kvalifikací (default Main 128, kvalifikace konfigurovatelná po Edition) a World Tour Finals. Bez národních kvót pro MS. Olympiáda, týmové soutěže a juniorské MS jsou mimo první akceptaci.

# 34. Historická definice světa FAX

[Historické znění v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6611-L6615). Původní formulace; univerzální rozsah a kalendářní omezení již byly zpřesněny v82. Padesát sezon není globální limit.

**Squash Engine má být dlouhodobý správce a simulátor mužského profesionálního squashového světa FAX, ve kterém lze od zemí, populace a narození talentů projít celými kariérami, turnaji, rankingy a padesáti sezonami, pravděpodobnostně analyzovat budoucnost, bezpečně vytvářet alternativní i podmíněné časové linie a celý výsledek prohlížet jako historicky přesné read-only prostředí několika fiktivních veřejných webů v čele s oficiálním webem MSA.**
