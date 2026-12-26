# FAX Master — pracovní návrh

> DRAFT: neautoritativní migrační návrh. Původní Master v90 ve větvi `buuk` zůstává závazný až do schválení celé migrace. Pracovní Engine Master v tomto PR na již přesunuté pasáže odkazuje. Zdrojový blob: `d06f5a96c7dde3f322270f3f9d94c0ddfaeed15c`. Statusy a původní číslování jsou zatím zachovány. Tento dokument není úplný.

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


# 3. Kalendář a rozsah referenčního Runu

Původ: v90 §3.2; výhradně FAX část, obecný kontrakt zůstává v §3.2.

**[ROZHODNUTO — VÝCHOZÍ HODNOTY]** FAX `W = 61`. FAX zachovává Season Week 1 = Year Week 37.

Dosavadní rámec FAX 2000/01–2049/50 a 50 sezon může zůstat výchozí předvolbou, není univerzální limit.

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
