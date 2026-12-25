# FAX — historický návrh Tours: přepočet, kritika a hráčská kapacita

**[PROVISIONAL / REVIEW INPUT]** Radim 11. 12. 2026 předal vlastní dřívější tabulku všech čtyř Tours a požádal o kompletní přísnou a férovou kritiku a odhad potřebného počtu hráčů. Jde o nezávaznou variantu pro úvahu o vyspělém FAX okruhu kolem sezony 2025/26. Původní tabulka sama nestanovila konkrétní účinnou sezonu. Interpretace 2025/26 je pracovní (SW1 = 2025 YW37; SW61 = 2026 YW36). Nic zde neschvaluje nový canon ani nemění Master, runtime, release fixture či produkční Packages.

## Výběr první testovací varianty — FAX-TOUR-BASE-001

**Stav: vlastníkem zvolený první pracovní testovací návrh, kdykoliv revidovatelný.**
Radim 11. 12. 2026: „to moje tam dej jako první návrh a budeme na tom ze začátku testovat ten FAX balíček. Prostě jak moc je to fér atd.“
Použijeme jeho původních 30 kategorií, 5 248 Editions, původní počty hráčů, frekvence, prize money a body, nikoli pozdější alternativní návrh asistenta. Přepočty celkových fondů jsou odvozené; nemění řádkové hodnoty. Nevyplněné hodnoty Finals zůstávají otevřené. Strojově čitelný přepis je [TOUR_TEST_BASELINE_V1.json](TOUR_TEST_BASELINE_V1.json), nikoli produkční Category Package.

Radim také upřesnil, že Development Tour je především pro juniory a poloprofesionály, kteří zde začínají a nemusejí se prize money uživit. Nízká odměna tedy sama o sobě není chyba. Rozlišujeme mladý věk a finanční status od formálního členství Tour Player podle Masteru §9.2; výjimku pro dosud nepřestoupivší prospecty tím nezavádíme. Regionální dostupnost, náklady a skutečná obsazenost zůstávají důležité.

Budoucí testy mají porovnávat více seedů a strategií: obsazenost a neuspokojenou poptávku po turnajích; postup mezi Tours; možnosti zisku bodů z různých úrovní při srovnatelné síle hráčů; motivaci k farmení slabších turnajů; koncentraci rankingu a odměn; cestovní zátěž a přístup nových hráčů. Způsobilost a přesné kalendáře, kvalifikace, bodové tabulky ostatních kol a Finals konfiguraci je nutné doplnit před smysluplným testem. Nevyvozovat, že rozdíl ve výsledku různých hráčů sám dokazuje neférovost; sledovat sílu, vstupní podmínky, příležitosti a strategii. Žádné simulace v tomto dokumentačním kroku nespouštíme. Testovací fixture pro první pre-alpha a Master zůstávají nezměněny.

## 1. Původní vstup

Přepis čísel a kategorií z tabulky v tomto chatu; zkratky M/k normalizovány na nominální USD. Původní součty zachovány jako zvláštní sloupec, nikoli tiše opraveny. Prázdné údaje Finals zůstávají neznámé. `Hráčů` vykládáme pro analýzu jako obsazená místa Main Draw; kvalifikace není zadána. Názvy Platinium a SIlver zachovány v tomto přepisu, v Masteru jsou Platinum a Silver.

### World Tour

Původní záhlaví: 76 turnajů; souhrn 1,09B USD.

| Kategorie (původní zápis) | Hráčů | Frekvence | Prize money USD / Edition | Vítěz USD | Body vítěze | Původní Total | Přepočtený Total USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| World Championship | 128 | 1 | 100 000 000 | 16 200 000 | 5 000 | 100M | 100 000 000 |
| World Tour Finals | 8 | 1 | 37 000 000 | — | — | 37M | 37 000 000 |
| Diamond | 128 | 3 | 79 000 000 | 9 000 000 | 4 000 | 238M | 237 000 000 |
| Emerald | 96 | 5 | 51 000 000 | 6 400 000 | 3 000 | 257M | 255 000 000 |
| Platinium | 64 | 7 | 31 000 000 | 4 500 000 | 2 500 | 217M | 217 000 000 |
| Gold | 48 | 11 | 13 000 000 | 2 100 000 | 2 000 | 143M | 143 000 000 |
| SIlver | 32 | 17 | 4 900 000 | 900 000 | 1 500 | 83,3M | 83 300 000 |
| Bronze | 32 | 31 | 1 900 000 | 350 000 | 1 000 | 58,9M | 58 900 000 |

### Elite Tour

Původní záhlaví: 192 turnajů; souhrn 86,81M USD.

| Kategorie (původní zápis) | Hráčů | Frekvence | Prize money USD / Edition | Vítěz USD | Body vítěze | Původní Total | Přepočtený Total USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Copper | 64 | 13 | 1 300 000 | 190 000 | 600 | 16,9M | 16 900 000 |
| Cobalt | 48 | 19 | 900 000 | 145 000 | 500 | 17,1M | 17 100 000 |
| Iron | 32 | 23 | 600 000 | 110 000 | 400 | 13,7M | 13 800 000 |
| Nickel | 32 | 37 | 430 000 | 80 000 | 300 | 15,9M | 15 910 000 |
| Tin | 24 | 41 | 290 000 | 60 000 | 250 | 11,9M | 11 890 000 |
| Zinc | 16 | 59 | 190 000 | 45 000 | 200 | 11,2M | 11 210 000 |

### Challenger Tour

Původní záhlaví: 479 turnajů; souhrn 18,99M USD.

| Kategorie (původní zápis) | Hráčů | Frekvence | Prize money USD / Edition | Vítěz USD | Body vítěze | Původní Total | Přepočtený Total USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| MSA Challenger 100 | 48 | 37 | 130 000 | 21 000 | 100 | 4,8M | 4 810 000 |
| MSA Challenger 90 | 24 | 19 | 87 000 | 18 000 | 90 | 1,65M | 1 653 000 |
| MSA Challenger 85 | 32 | 67 | 85 000 | 15 700 | 85 | 5,7M | 5 695 000 |
| MSA Challenger 80 | 16 | 41 | 61 000 | 14 500 | 80 | 2,5M | 2 501 000 |
| MSA Challenger 70 | 24 | 23 | 57 000 | 12 000 | 70 | 1,31M | 1 311 000 |
| MSA Challenger 65 | 32 | 53 | 57 000 | 10 500 | 65 | 3,01M | 3 021 000 |
| MSA Challenger 60 | 16 | 47 | 39 000 | 9 400 | 60 | 1,84M | 1 833 000 |
| MSA Challenger 55 | 32 | 61 | 41 000 | 7 700 | 55 | 2,5M | 2 501 000 |
| MSA Challenger 50 | 24 | 29 | 33 000 | 6 900 | 50 | 960k | 957 000 |
| MSA Challenger 45 | 16 | 31 | 25 000 | 6 000 | 45 | 775k | 775 000 |
| MSA Challenger 40 | 16 | 71 | 21 000 | 5 000 | 40 | 1,5M | 1 491 000 |

### Development Tour

Původní záhlaví: 4501 turnajů; souhrn 17,09M USD.

| Kategorie (původní zápis) | Hráčů | Frekvence | Prize money USD / Edition | Vítěz USD | Body vítěze | Původní Total | Přepočtený Total USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ISD Future 25 | 32 | 587 | 11 000 | 2 000 | 25 | 6,46M | 6 457 000 |
| ISD Future 20 | 24 | 347 | 7 200 | 1 500 | 20 | 2,5M | 2 498 400 |
| ISD Future 15 | 16 | 823 | 4 200 | 1 000 | 15 | 3,47M | 3 456 600 |
| ISD Future 10 | 16 | 1021 | 2 500 | 600 | 10 | 2,59M | 2 552 500 |
| ISD Future 5 | 16 | 1723 | 1 200 | 250 | 5 | 2,05M | 2 067 600 |

## 2. Přepočet

| Tour | Editions | MD účasti | Prize money USD | Průměr Editions / 61 weeků | USD na MD místo |
| --- | ---: | ---: | ---: | ---: | ---: |
| World Tour | 76 | 3 512 | 1 131 200 000 | 1.25 | 322 096 |
| Elite Tour | 192 | 5 592 | 86 810 000 | 3.15 | 15 524 |
| Challenger Tour | 479 | 12 312 | 26 548 000 | 7.85 | 2 156 |
| Development Tour | 4 501 | 84 184 | 17 032 100 | 73.79 | 202 |
| Celkem | 5 248 | 105 600 | 1 261 590 100 | 86.03 | 11 947 |

Počítáno jako frekvence × obsazený Main Draw, resp. frekvence × prize money. Nejde o počet osob. Všechny čtyři počty Editions odpovídají záhlaví. World Tour bez Finals = 1 094 200 000 USD, což by vysvětlovalo původních 1,09B; včetně Finals = 1 131 200 000 USD. Challenger je výrazně vyšší než původních 18,99M (26 548 000); Development 17 032 100 oproti 17,09M; původní řádkové hodnoty mohou být zaokrouhlené. Počty jednotlivých vítězů či titulů na hráče nelze určit.

## 3. Odhad aktivní populace

Při plné obsazenosti: N = 105 600 × (1 + q) / a, kde q = počet dodatečných nepostupujících kvalifikačních účastí jako podíl MD účastí a a = průměr všech účastí jednoho unikátního hráče za sezonu. Kvalifikant v MD se počítá pouze jednou; q je ilustrační, nikoli zjištěný parametr. Při neúplných fieldech použít skutečné účasti místo kapacity. Počítáme aktivní osoby za celý rok, ne současně aktivní snapshot ani oddělené Tour členství.

| Aktivních osob | MD účastí na osobu | Vč. 25 % dodatečných kvalifikací | Vč. 50 % |
| ---: | ---: | ---: | ---: |
| 1 000 | 105.60 | 132.00 | 158.40 |
| 3 000 | 35.20 | 44.00 | 52.80 |
| 4 000 | 26.40 | 33.00 | 39.60 |
| 5 000 | 21.12 | 26.40 | 31.68 |
| 6 000 | 17.60 | 22.00 | 26.40 |
| 6 500 | 16.25 | 20.31 | 24.37 |
| 7 000 | 15.09 | 18.86 | 22.63 |
| 8 000 | 13.20 | 16.50 | 19.80 |
| 10 000 | 10.56 | 13.20 | 15.84 |

**Pracovní doporučení:** 6–8 tisíc unikátních aktivních účastníků napříč sezonou, pilotní střed 6 500. Při 25–50 % dodatečných kvalifikací vychází 20,3–24,4 celkových účastí na osobu. Toto není odhad množství plně finančně soběstačných profesionálů, natož všech generovaných hráčů včetně prospectů, neaktivních a historických. Ověřit obsazenost, regionální dostupnost, skutečnou aktivitu a náklady; přesná populace není schválená. Pre-alpha minimum 1 000 a 80 World Tour fixture jsou jiný scope a zůstávají nedotčeny.

## 4. Kritika návrhu

- Silná stránka: jasná cesta od regionálního rozvoje ke světové elitě, rarita nejvyšších titulů (3 Diamond, 5 Emerald), jedna vrcholná individuální MS a Finals. 76 World Tour Editions lze rozložit do 61 týdnů při soubězích. Počet 192 Elite a 479 Challenger může být pro velký squashový svět funkční, ale je nutný dostatečně široký field.
- Zásadní ekonomická nerovnováha: World Tour dostává 89,66 % prize money při 3,33 % MD míst. Development má 79,72 % MD míst, 85,77 % turnajů, ale jen 1,35 % peněz. Hrubý podíl prize money na jedno MD místo je 202 USD u Development versus 322 096 USD u World; při 20 účastech na dané úrovni je to průměrný účetní ekvivalent asi 4 046 USD versus 6,44M USD (nikoli příjem každého hráče). U Future 5 zbývá po vítězi 950 USD pro 15 dalších MD hráčů, pokud celý fond připadne MD; průměr 63,33 USD, před případným zahrnutím kvalifikace. Travel, ubytování, trénink, daně ani jiné příjmy nejsou v tabulce.
- Peníze World Championship (100M) a tří Diamond (237M dohromady) vyžadují vysvětlený velmi silný komerční model. Finals 37M / 8 = 4,625M průměr na MD místo; není známa distribuce ani body. Není nutné kopírovat pozemský tenis, ale sportovní význam musí být provázán s ekonomikou světa.
- Rebalanční příklad: 2 % World prize poolu = 22,624M USD, více než celý Development. Při plném přesměrování by Development dostal 39,6561M, přibližně 471 USD/MD místo. Zachování stejného součtu odměn neznamená jistou reálnou proveditelnost finanční redistribuce. Další možnosti: lokální hosting, klubová/stipendijní podpora, hrazené ubytování, vyšší spodní odměny. Volby neodsouhlasené.
- Body: šest běžných World tiers je přehledných, ale 31 Bronze a 1 000 bodů za titul může vytvářet motivaci k farmení. Pokud by sezona 2025/26 používala Best 15 (nepotvrzeno; 2000/01 má tento default), pět Bronze titulů = jedna MS výhra; 15 titulů Bronze = 15 000, Copper = 9 000, Challenger 100 = 1 500, Future 25 = 375. Jde o myšlenkové maximum, nikoli předpověď rankingu. Bez bodů ostatních kol, obsazení, entry pravidel a Finals bodů nelze určit žebříčkové hranice ani férovost. Otestovat více strategií hráčů a tok mezi Tours.
- 11 Challenger stupňů je velmi jemné dělení (85 vs 80, 65 vs 60 apod.). Samotný rozdíl frekvence není chyba; může odrážet pořadatele. Některá sousední čísla ale nevytvářejí zřetelně rostoucí prestiž/finanční návratnost: Challenger 70 a 65 mají oba 57k fond; Challenger 55 má vyšší fond než 60. Challenger 80 s 16 hráči má 3 812,50 USD na místo, Challenger 100 s 48 hráči 2 708,33 USD. Větší field u silnější akce může být záměr, ale rozdíly v bodech, náročnosti, penězích a vstupu vyžadují odůvodnění. Zvážit méně stupňů nebo jejich jasné odlišnosti; původní názvy nijak neměníme.
- Draw: 128 WC je dosavadní default Masteru; ostatní kapacity jsou původní návrh Radima, nikoli potvrzené šablony. Při skutečně obsazených 96/48/24 hráčích vyžaduje jednoduchý KO geometrie 128/64/32 slotů a 32/16/8 BYE; kvalifikační počty, seed, WC, LL, délky, přesná stage tabulka jsou otevřené. Kvalifikační zátěž nelze spočítat bez jejich návrhu.
- Kalendář: průměr 1,25 World, 3,15 Elite, 7,85 Challenger, 73,79 Development Editions týdně, 86,03 celkem. Při šestitýdenním volnu (jen scénář) 95,42 Editions na aktivní týden. Při 68 pracovních zemích z geografického prototypu odpovídá samotný Development v průměru 66,2 Editions na zemi a sezonu; v praxi musí být rozložení silně nerovnoměrné. Velké turnaje lze plánovat na více weeků; 76 Editions neznamená 76 odlišných weeků. Zásadní jsou regionální série, lokální infrastruktura, travel a prostor pro regeneraci.
- Hrubý objem sportovních zápasů: při single-elimination a plném MD je součet (d − 1) × frekvence 100 352; tato hodnota započítává Finals jako 7 zápasů pouze pro ilustraci. Dvě skupiny po čtyřech + SF a F by znamenaly 15 zápasů a celkově 100 360. Kvalifikace nejsou zahrnuty. World odpovídá 3 436 KO-ekvivalentům; většina objemu leží v nižších Tours. Není to runtime benchmark; Master §14.3 rozlišuje plnou World a souhrnnou nižší simulaci v pre-alpha. Designový rozsah se nesmí automaticky stát release gate.
- Doplňkové soutěže (Team WC, kontinentální, národní, olympijské a juniorské) nejsou ve vstupních 5 248 Editions; řešit odděleně podle Masteru §26 a konkrétní sezony. Stejně tak chybí kompletní Series, lokality, termíny, efektivní sezonní konfigurace, prize money podle kol a případná měna/finanční podpora.

## 5. Volba pro další diskusi (nepotvrzená)

Zachovat velkorysý čtyřúrovňový koncept a porovnat dvě pracovní varianty: A = původní 5 248 Editions s regionální, často poloprofesionální Development; B = menší Development (např. 2–3 tisíce Editions) s vyšší průměrnou odměnou a odpovídajícím menším potřebným fieldem. U obou nejdřív navrhnout soudržné body, prize money, draws a role kategorií, poté geografické clustery a 61weekový Calendar. Žádné počty ani varianty dosud nově potvrzeny.

## 6. Orientační externí benchmarky

- ATP, [2026 Challenger prize money announcement, 24. 10. 2025](https://www.atptour.com/en/news/atp-challenger-tour-prize-money-record-rise-2026): 216 akcí v 2025, plán 265 v 2026.
- ATP, [2025 Challenger prize money announcement, 11. 12. 2024](https://www.atptour.com/en/news/atp-challenger-tour-prize-money-soars-december-2024): plán 28,5M USD pro 2025.
- ITF, [2025 World Tennis Tour in numbers, 26. 12. 2025](https://www.itftennis.com/es/noticias-en-espa%C3%B1ol/noticias/11500-jugadores-1261-torneos-el-itf-world-tennis-tour-2025-en-cifras/): 638 mužských akcí a 13,08M USD. FAX Development je cca 7,05× počet akcí, ale jen 1,30× fond. ATP/ITF mají i čtyřhru; nesrovnávat finance 1:1, žádné reálné turnajové údaje neimportujeme.
- [Master v90](https://github.com/Jasmetk0/squash-tour-beta/blob/dee78893ad3e060b6481b0d86824b666088b4d93/SQUASH_ENGINE_MASTER_VISION.md) §§4.6, 14, 18, 26. Dosavadní pravidla mimo tento návrh zůstávají.

