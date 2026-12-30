# Squash Engine Master

> Rozdělení nabývá účinnosti po výslovném schválení vlastníkem a začlenění do `buuk`. Do té doby platí [původní v90](SQUASH_ENGINE_MASTER_V90_ORIGINAL.md) a novější výslovná rozhodnutí vlastníka. Archiv zachovává původní znění a číslování v90. Otevřené otázky ani návrhy se převodem nemění v rozhodnutí.

> **[ROZHODNUTO 30. 12. 2026 – D4A]** Radim schválil architekturu rozdělení a dokončení kandidáta k integraci. Autorita se mění až začleněním do `buuk`. Sloučení vyžaduje samostatný souhlas vlastníka. [Rozhodnutí D4A](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8228156590)

## Kompletní průběžná specifikace a registr rozhodnutí

**Základ specifikace** tvoří v90 z 26. 11. 2026 a následná výslovná rozhodnutí vlastníka. Převod dokumentace k 29. 12. 2026 zachovává původní identifikátory. [Matice #2479](https://github.com/Jasmetk0/squash-tour-beta/blob/afdc03a99064054372d42b963647f18a8b538162/docs/coordination/master_compliance/README.md) používají čísla řádků archivní v90. Novější rozhodnutí je nutné kontrolovat zvlášť.

**Kanonické dokumenty po schválení a integraci migrace:** [Squash Engine Master](SQUASH_ENGINE_MASTER_VISION.md) pro univerzální aplikaci, engine a projektové požadavky; [FAX Master](FAX_MASTER_VISION.md) pro konkrétní fiktivní svět, oficiální balíčky a referenční Runy. Závazné FAX nastavení využívá schopnosti enginu a nesmí měnit jeho invarianty. Kde engine výslovně umožňuje konfiguraci, konkrétní Run má vlastní účinnou policy. ATP Earth ani jiné ne-FAX balíčky nejsou podřízené FAX Masteru; jejich konkrétní pravidla vlastní příslušné schválené verzované balíčky a jejich zdrojová evidence, pod invarianty Engine Masteru. Projektové akceptační požadavky včetně FAX a ATP zůstávají v Engine Masteru §31.

**Jak dokument používat:** číst příslušnou tematickou kapitolu a platná rozhodnutí §31; registry §28–30 zachovávají stabilní čísla, statusy a unikátní produktové body; ověřené duplicity a přesunuté pasáže postupně nahrazují odkazy na autoritativní kapitoly. Slouží také jako kontrolní seznam migrace. Pro stav implementace číst [CURRENT_STATE.md](CURRENT_STATE.md), [ROADMAP.md](ROADMAP.md) a ověřit konkrétní Git strom/PR a testy. Statusem rozhodnutí se neprokazuje implementace.

**Historie a provenance:** všechny datované aktualizace včetně původních zdrojů, auditů, historických souhrnů a výslovných vlastnických potvrzení jsou beze změny v [původním úvodu v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L5-L165) a v [neměnné archivní kopii](SQUASH_ENGINE_MASTER_V90_ORIGINAL.md). Odkaz na historii nezvyšuje její status. Při kontrole úplnosti musí být každé dosud platné unikátní pravidlo z historických souhrnů dohledatelné v příslušném normativním ustanovení; cílený audit historických souhrnů §32 a §35 a registrů je popsán v PR #2466; jejich normativní působnost mají příslušné tematické kapitoly, nikoliv samotný historický checkpoint.


## Jak číst stav jednotlivých bodů

- **[ROZHODNUTO]** – současné platné pravidlo v rozsahu uvedeném u daného bodu. Neznamená automaticky, že musí být stejné ve všech Runech. Stále je lze někdy v budoucnu vědomě změnit, ale do té doby se podle něj navrhuje a programuje.
- **[PROZATÍMNÍ]** – pracovní pravidlo nebo silný směr, který lze používat při návrhu, ale před definitivním uzavřením se k němu ještě vrátíme.
- **[CÍLOVÁ FUNKCE]** – požadovaná schopnost výsledného enginu; její přesná pravidla nebo rozhraní ještě nemusí být hotová.
- **[OTEVŘENO]** – otázka zatím nemá odpověď.
- **[ODLOŽENO]** – záměrně se vyřeší později, protože je složitý nebo teď není prioritní.
- **[POZDĚJI]** – funkce plánovaná až pro některou budoucí verzi, ne pro současný rozsah.
- **[STARŠÍ NÁVRH]** – zachovaná myšlenka z dřívější dokumentace; bez nového potvrzení není canonem.

Historická implementační evidence §35 používá druhou, zcela nezávislou osu pro stav kódu:

- **[IMPLEMENTOVÁNO A OVĚŘENO]** – uvedený přesný rozsah je ve jmenovaném commitu nebo PR sloučený do evidované cílové branche a jeho relevantní chování bylo ověřeno kontrolou kódu a testy.
- **[ČÁSTEČNĚ IMPLEMENTOVÁNO]** – naprogramovaná je pouze výslovně vyjmenovaná část širšího pravidla; zbytek se nesmí domýšlet.
- **[IMPLEMENTAČNĚ OTEVŘENO]** – navazující schopnost v evidovaném řezu chybí, nebyla ověřena nebo čeká na další rozhodnutí.

Tyto značky nikdy nenahrazují `[ROZHODNUTO / PROZATÍMNÍ / OTEVŘENO]`. Kód může realizovat rozhodnutí, ale nemůže je zpětně vytvořit. Naopak nepřítomnost bodu v implementačním registru neprokazuje, že v celém repozitáři nic podobného neexistuje; znamená pouze, že pro tuto verzi Masteru nebyl jeho přesný stav auditován.

Pre-alpha backlog navíc používá dvě samostatné pracovní osy, které **nejsou stavem rozhodnutí**:

- **[PA0]** – před uzavřením behaviorální specifikace pre-alpha musí existovat jednoznačná odpověď nebo výslovně schválený minimální default; jinak může stejný vstup vést k neurčitému výsledku.
- **[PA1]** – pro použitelnou end-to-end pre-alpha musí existovat minimální funkční chování, bezpečný dočasný default nebo vědomý stub; přesná kalibrace může pokračovat nad fungujícím enginem.
- **[PRODUCT]** – viditelné produktové nebo sportovní pravidlo, které nesmí implementace sama domyslet.
- **[TECH]** – implementační kontrakt, který lze zvolit autonomně, pokud zachová všechny rozhodnuté invarianty a uživatelsky viditelné chování.
- **[CALIBRATION]** – číselný model, který potřebuje testování; před pre-alpha musí mít reprodukovatelný výchozí profil, nikoliv nutně finální realistické hodnoty.
- **[CONTENT]** – konkrétní obsah Official Runu. Engine musí umět jeho datový tvar, ale jednotlivé názvy, tabulky či kalendáře nejsou automaticky Engine invariantem.

Otázka `PAQ-072 [RESOLVED v62][PA0][PRODUCT]` o dědění formátu zápasu je vyřešená. Značka `PA0` určuje prioritu. Rozhodnutí potvrzuje `RESOLVED v62` v §31.

Přívlastky jako **„v principu“** nebo **„pro současnou verzi“** pouze zpřesňují rozsah rozhodnutí: základ funkce je potvrzený, ale její detail nebo vzdálená budoucnost může zůstat otevřená.

### Dvě nezávislé osy: stav rozhodnutí a rozsah pravidla

Stav `[ROZHODNUTO]`, `[PROZATÍMNÍ]`, `[OTEVŘENO]` atd. říká, **jak jisté rozhodnutí je**. Samostatně se musí určit, **kde pravidlo platí**:

- **[ENGINE INVARIANT]** – technická schopnost nebo kontrakt platný pro všechny Runy současné verze.
- **[RUN CONFIG]** – hodnota či pravidlo uložené v konkrétním Runu, balíčku, sezoně, kategorii, Tournament Edition nebo jiné konfigurační vrstvě.
- **[OFFICIAL RUN DEFAULT]** – canon a současné výchozí nastavení pro Official Run. Jiné Runy je smějí změnit; při tvorbě nebo editaci se tato hodnota může nabízet předvyplněná.
- **[OVERRIDE]** – vědomá výjimka na užší úrovni, například jeden turnaj nebo jedno kolo.

Rozhodnutí tedy může být současně například:

- **pevně rozhodnuté jako schopnost enginu**, že každá sezona má upravitelnou Ranking Policy;
- **pevně rozhodnuté jako Official Run default**, že první FAX sezona má konkrétní hodnotu Best N (FAX Master §18.2);
- **prozatímní jako Official Run default**, že FAX Protected Ranking má pracovní výpočet (FAX Master §18.4.3).

**[ROZHODNUTO][ENGINE INVARIANT]** Konfigurovatelná sportovní pravidla se historicky ukládají společně se stavem, ve kterém platila. Změna budoucí sezony nesmí přepsat pravidla starých sezon, turnajů, zápasů, rankingových snapshotů ani již uzamčených policy cases.

**[ROZHODNUTO][ENGINE INVARIANT]** Pokud se pravidlo může mezi Runy nebo sezonami smysluplně lišit, nesmí být bezdůvodně natvrdo zakódované jako globální konstanta. Engine musí umět načíst hodnotu z odpovídající konfigurace. Official Run default může být současně výchozí hodnotou formuláře.

Následující mapa určuje rozsah i tam, kde se značka neopakuje u každé jednotlivé věty:

| Oblast | Univerzální funkčnost enginu | Co může být jiné v jiném Runu |
|---|---|---|
| Run a čas | Runy, branche, historie, checkpointy, časové převody a pevný kalendář uvnitř rozehraného Runu | počet týdnů roku/sezony, jejich posun, počáteční rok, rozsah a obsah sezon; bezpečné prodloužení |
| Produkt | Viewer/Admin, read-only Viewer, ukládání, audit, import/export a volitelný Package mechanismus | ručně vytvořený či z Packages zkopírovaný obsah Runu a jeho konkrétní skladba |
| Hráči | identity, profily, historická data a lifecycle mechanismus | generační věk, vstup na Tour, retirement věk, comeback a další Player Lifecycle Policy |
| Turnaje | Tournament Series/Edition, kalendářový a losovací mechanismus | kalendář, kategorie, kapacity, seedy, BYE, qualification, entry a draw policy |
| Zápasy | schopnost simulovat a ukládat zápas, výsledkové statusy a historii | BO formát, bodování setu a povolené formáty podle soutěže či kola |
| Rankingy | snapshoty, historické zobrazení, Live/Official mechanismus a konfigurovatelné policy | Best N, platnost bodů, povinné výsledky, PR a ostatní rankingová pravidla |
| Soutěže | schopnost vytvářet individuální a týmové soutěže | jejich existence, cyklus, formát, kvalifikace, soupisky a bodování |
| Ekonomika a chování | mechanismy prize money, disciplíny, zranění a AI | částky, pravděpodobnosti, sankce a konkrétní sportovní chování |

**Výkladové pravidlo pro celý dokument:** číselné hodnoty, seznamy soutěží a sportovní policy uvedené pro svět MSA/FAX se považují za **Official Run defaulty**, pokud daný bod výslovně neříká, že jde o Engine invariant. Jiné Runy je mohou mít jiné, pokud engine danou variabilitu podporuje. Přesné technické umístění každé konfigurace v Runu, Category Package, Season Policy nebo Tournament Edition se ještě může zpřesnit.

### Pravidlo přednosti

**[AKTUÁLNÍ PRACOVNÍ PRAVIDLO — sjednoceno s kapitolou 36 ve v86]**
Při rozporu platí novější výslovné rozhodnutí vlastníka projektu → příslušný kanonický Master podle rozsahu (Engine Master má přednost v obecných invariantních kontraktech, FAX Master v konkrétní podporované FAX konfiguraci) → podřízená technická konstituce → relevantní specifikace. Rozdělení autority platí po schválení vlastníkem a integraci do `buuk`. Do té doby platí v90 a novější výslovná rozhodnutí vlastníka.
Starší chaty, předání, dokumenty a kód jsou historická provenance nebo důkaz
implementace, nikoliv konkurenční produktová autorita. Nedostupnost původního
chatu nebrání pokračování podle konsolidovaného Masteru. Návrh jiného chatu
ani existující implementační default sám nevytváří schválené sportovní pravidlo.

Toto zpřesnění pouze používá již platný protokol §36.1/36.2; nemění rozsah
pre-alphy ani žádné PRODUCT/PAQ rozhodnutí. Produktová rozhodnutí a merge
zůstávají vlastníku. Technické vedení a koordinace se řídí kapitolou 36.

Historické nahrazené pravidlo přednosti: [původní v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L245-L256).

Slova jako „asi“, „zatím“, „možná“ a „ještě upřesníme“ se nesmějí převádět na pevné rozhodnutí.

---

# 1. Hlavní vize a rozsah produktu

## 1.1 Co má Squash Engine být

**[CÍLOVÁ FUNKCE]** Squash Engine je dlouhodobý simulátor a správce profesionálních squashových světů. Původní fiktivní svět FAX je jedním z podporovaných světů; jiné sportovní balíčky mění strukturu, pravidla a obsah, nikoliv skutečnost, že se simuluje squash. Viz §3.10, §4.12 a [FAX Master](FAX_MASTER_VISION.md), §34. Engine má spojovat:

- generování zemí, populace a hráčských generací,
- vývoj celých hráčských kariér,
- turnajové kalendáře, přihlášky, losy a kvalifikace,
- simulaci zápasů, kol, turnajů, týdnů, sezon i dlouhodobé historie v nastaveném rozsahu Runu (§3.2; v82),
- rankingy, statistiky, rekordy, H2H a ocenění,
- alternativní časové linie přes Runy, branche a checkpointy,
- administrační pracovní prostředí,
- historicky věrný read-only Viewer jako prostředí více fiktivních veřejných webů nad stejnými daty; konkrétní weby FAX viz FAX Master §23.5.

Nejde jen o generátor jednoho výsledku. Match engine je jedna část celého simulačního světa.

## 1.2 Současný sportovní rozsah

**Rozsah kapitoly:** mužský squash a dvouhra jsou současným globálním produktovým rozsahem enginu. Konkrétní týmové a kontinentální soutěže a jejich formáty jsou naproti tomu **Official Run konfigurací**.

**[ROZHODNUTO 26. 12. 2026 – 1B]** Současný rozsah je mužský squash. Architektura musí umožnit budoucí rozšíření. Jeho obsah a termín zůstávají otevřené.

**[ROZHODNUTO]** Ženský squash a WSA nejsou součástí současného enginu. Starší dokumentace, která s WSA počítá, není v tomto bodě aktuální.

**[ROZHODNUTO]** Jednotlivé zápasy jsou pouze dvouhra. Čtyřhra se dělat nebude.

**[ROZHODNUTO]** Týmové soutěže se skládají ze samostatných dvouher; členění, soupiska a konkrétní formát jsou konfigurované podle příslušné soutěže (§26.3). FAX soutěže, šestizápasový duel, BO5/11, tie-break a otevřené parametry jsou v [FAX Masteru](FAX_MASTER_VISION.md), §26.3–26.4. Týmové soutěže nejsou povinnou součástí první pre-alphy (§31).

## 1.3 Produkt pro jednoho uživatele

**[ROZHODNUTO]** Současný engine je pro jednoho uživatele.

**[ROZHODNUTO 26. 12. 2026 – 2C]** Uživatel může svět jen pozorovat i převzít plnou administrátorskou kontrolu. Viewer zůstává pouze pro čtení. Zásahy probíhají v Adminu podle pravidel validace, Save a auditu (§2, §8 a §25).

*Příklad k 1B a 2C.* Uživatel pozoruje mužskou dvouhru ve světě ATP Earth. Před startem další soutěže zkontroluje v Adminu dopad povolené změny kalendáře a po validaci ji uloží.

**[ROZHODNUTO]** V současném rozsahu nejsou uživatelské účty, role ani přihlašování.

## 1.4 Co nyní není součástí enginu

**[ROZHODNUTO PRO SOUČASNOU VERZI]** Nyní nebudou:

- ženy a WSA,
- čtyřhra,
- trenéři, podpůrné týmy, agenti a tréninková centra jako samostatné entity, bonusy nebo simulované vztahy,
- osobní sponzoři a smlouvy se značkami,
- platy hráčů,
- odečítání cestovních, ubytovacích nebo turnajových nákladů,
- přesný osobní peněžní účet, měny, rozpočet, pravidelné příjmy a položkové výdaje hráče,
- hráčské fotografie nebo AI avatary,
- simulovaná návštěvnost turnajů,
- samostatný juniorský ranking,
- detailní rozdělení každého týdne na dny jako potvrzená součást modelu.

Trenéři, podpůrné týmy, agenti a tréninková centra jsou výslovně ignorované rozhodnutí, nikoliv pouze chybějící detail první verze. Abstraktní development, tréninkový vliv nebo hráčská příprava tím nejsou zakázané; pouze se kvůli nim nyní nevytvářejí vlastní osoby, organizace, vztahy ani infrastruktura.

Toto vyloučení přesného účetnictví není v rozporu s experimentálním `Financial Level 0–10` z kapitoly 19.2. Financial Level je pouze hrubý odhad dostupného zázemí a zdrojů, nikoliv částka peněz, účet ani simulovaný cash-flow.

Některé ostatní vyjmenované funkce mohou přijít ve velmi vzdálené verzi, ale nesmějí komplikovat současný základ.

---

# 2. Viewer a Admin mód

## 2.1 Dvě části jednoho produktu

**[ROZHODNUTO]** Engine má dvě jasně oddělené části nad stejnými daty:

1. **Viewer mód** – veřejně působící read-only prostředí několika samostatných fiktivních webů; konkrétní značky FAX viz FAX Master §23.5.
2. **Admin mód** – generování, simulace, editace a správa celého světa.

Mohou mít oddělené route prostory, například `/viewer/...` a `/admin/...`. Nemá jít jen o jednu stránku, na které se schovají editační tlačítka.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA v66]** Oba povinné uživatelské průchody se dají provést a zkontrolovat v Adminu. Samostatně funkční Viewer, jeho stránky, mapa protějšků a reveal/privacy ovladače nejsou podmínkou první pre-alpha; dosavadní kód Vieweru se nemaže. Cílové oddělení módů, pravdivost veřejných dat, hranice jejich zveřejnění a zákaz úniku budoucích informací hráčské AI zůstávají platné. „První verze Vieweru“ v dalších kapitolách znamená první vydání této vrstvy, nikoliv automaticky první pre-alpha.

## 2.2 Viewer mód

**[ROZHODNUTO]** Viewer je vždy pouze ke čtení.

Ve Vieweru nelze:

- editovat data,
- spouštět simulace,
- importovat nebo regenerovat obsah,
- měnit Run, branch nebo historii jinak než běžným přepnutím zobrazovaného kontextu,
- provádět administrační mutace.

**[ROZHODNUTO]** Viewer nesmí vymýšlet chybějící data. Pokud nejsou výsledky, ranking, H2H, rekord nebo predikce skutečně dostupné, zobrazí se prázdný či nedostupný stav.

## 2.3 Admin mód

**[CÍLOVÁ FUNKCE]** Admin slouží zejména pro:

- správu Runů, branchí a checkpointů,
- správu lokálních World, Category, Series, Calendar a Setup Packages,
- generování, editaci, zamykání a regenerování hráčů,
- přípravu sezon a kalendářů,
- správu turnajů, kategorií, přihlášek, kvalifikací a losů,
- simulaci v různých rozsazích,
- ruční opravy a přepsání budoucnosti,
- import, export, diagnostiku a audit.

**[ROZHODNUTO][ENGINE INVARIANT]** Admin může ručně zasáhnout do každého produktově modelovaného pravidla, stavu, rozhodnutí hráčské AI a autoritativního údaje enginu. Takový zásah musí respektovat zvolený Run, branch a časový bod, nést původ `Manual` nebo `Manual Override` a být dohledatelný v Audit Logu. U jednotlivých dalších systémů se proto znovu nerozhoduje, zda jejich podporovanou hodnotu Admin vůbec smí přepsat; otevřený může zůstat jen konkrétní workflow a UI.

**[ROZHODNUTO][ENGINE INVARIANT]** Admin smí vědomě vytvořit výjimku z běžného sportovního nebo sezonního pravidla, pokud je výjimka zřetelně označená a potvrzená. Nesmí však uložit vnitřně nemožný či poškozený technický stav, například dva autoritativní vítěze téhož zápasu nebo odkaz na neexistujícího hráče. Pokud změna vyžaduje úpravu souvisejících údajů, engine ukáže potřebný rozsah a celý `Manual Override` zapíše atomicky.

**[ROZHODNUTO v66 – AI zásah a výjimka]** Admin smí výslovně změnit rozhodnutí hráčské AI a vědomě udělit sportovní/policy výjimku, například umožnit přihlášku po uzávěrce. UI označí mimořádnost varováním, vysvětlí příčinu a dopady, nabídne možné řešení a požádá o výslovné potvrzení; změna nese důvod a auditní provenance. Při bezpečné výjimce jde o oranžové upozornění, při neproveditelné nebo integritu poškozující následné operaci se červeně blokuje právě dotčená operace. Engine zkontroluje návaznosti přihlášek, fieldu, losu, zápasů a rankingu a neprovede napůl platný zápis.

**[ROZHODNUTO v66 – přirozenější alternativní minulost jako volba]** U mimořádně nepravděpodobného Admin zásahu nabídne Admin také možnost vrátit se k vhodnému dřívějšímu uloženému bodu a zkoušet alternativní vývoj, ve kterém hráčova AI dospěje k požadovanému rozhodnutí přirozeněji. Nabídka musí pojmenovat původní bod, případné změny, nejistotu/naturalness a možné dopady; vyhledávání pracuje v oddělené kandidátní branchi, původní historii nemění a kandidát se stává autoritativním jen výslovnou volbou. Není zaručeno, že uskutečnitelná přirozená cesta existuje. Přesný práh „mimořádně nepravděpodobné“, metoda měření a algoritmus hledání zůstávají otevřené; nejde o tvrzení, že současný Match Reconstruction už rekonstruuje všechna AI rozhodnutí.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA v66]** V Adminu lze vybrat libovolný existující week simulace ve zvoleném Runu a branchi, včetně minulých weeků, a prohlížet tehdejší dostupný stav světa, hráče, soutěže, výsledky, losy, rankingy, historii a Replay i příslušný interní audit podle skutečně uložených dat. Změna prohlíženého weeku sama nemění autoritativní přítomnost ani historii. Historická data se čtou z časově příslušného stavu/snapshotu; nesmějí se zpětně nahrazovat dnešní hodnotou ani doplňovat smyšlenými údaji. Přesný katalog obrazovek a všech polí zůstává otevřený v `PAQ-119`, `PAQ-124` a `PAQ-144`.

**[ROZHODNUTO]** Hlavní stránka Runového Adminu se nazývá `Home`, nikoliv `Dashboard`. Je to nejvyšší souhrnná Admin stránka právě zvoleného Runu a branche a běžný vstup do jeho obsahu; není to další globální landing ani náhrada specializovaných stránek. Má poskytovat přehled o Runu a postupně také náhledy jeho hlavních oblastí. Vlastní řízení simulací patří primárně do sekce `Simulation`; úplná skladba ostatních bloků Home se doplní později.

## 2.4 Kontextové přepínání Viewer ↔ Admin

**[ROZHODNUTO V PRINCIPU]** Přepnutí režimu musí co nejpřesněji zachovat kontext.

**[ROZHODNUTO]** Přepínač `Viewer / Admin` je aktivní na všech stránkách, které mají vybraný Run. Produkt pro současnou verzi používá jedno hlavní okno aplikace; změna módu proto standardně probíhá uvnitř téhož okna, nikoliv povinným otevřením samostatného Vieweru nebo Adminu.

**[ROZHODNUTO]** Globální Admin stránky bez aktivního Runu nemají platný Viewer protějšek. Volba Vieweru na nich zůstává viditelná, ale neaktivní a vysvětluje `Nejdříve otevři Run`. Nesmí potichu použít naposledy otevřený Run. Do Vieweru se z globálního scope vstupuje přes `Runs → vybraný Run → Otevřít ve Vieweru`.

Příklad: jestli je uživatel ve Vieweru v konkrétním Runu, branchi, sezoně, turnaji, kole a zápasu, přepnutí do Adminu ho otevře na administrační stránce stejného Runu a stejného konkrétního objektu. Totéž platí opačným směrem.

Nestačí přejít pouze na obecný Players nebo Tournament hub, pokud přesný protějšek existuje.

**[ROZHODNUTO]** Běžný přepínač Admin → Viewer nikdy automaticky nezmění `Viewer Branch`. Z jiné aktivní Admin branche se pokusí otevřít odpovídající objekt a week současné `Viewer Branch`; pokud přesný protějšek neexistuje, použije již rozhodnutý vysvětlený fallback. Výslovná Admin akce pro změnu toho, kterou branch Viewer zobrazuje, zůstává samostatným workflow.

**[POZDĚJI]** Možnost otevřít Viewer také v samostatném druhém okně může být užitečná například při simulaci v Adminu a současném sledování posledního uloženého Viewer stavu. Pro současnou verzi není součástí základního workflow a její přesná synchronizace ani ovládání nejsou rozhodnuté.

## 2.5 Zobrazování skrytých informací

**[ROZHODNUTO]** Výchozí Viewer režim skrývá interní informace, například skutečný potenciál, OVR a detailní schopnosti.

**[CÍLOVÁ FUNKCE]** V navbaru nebo jiném globálním ovladači bude možné přepínat úroveň odhalení dat. Pracovní příklad:

- **Public** – vše interní skryté; vždy výchozí,
- **Ratings** – může ukázat OVR a atributy,
- **Full Reveal** – může ukázat i skutečný potenciál a další interní hodnoty.

**[OTEVŘENO]** Přesné názvy režimů a přesný obsah každé úrovně.

Tato otázka byla v navazujícím rozhodování dne 5. 8. 2026 výslovně přeskočena. Výše uvedené názvy zůstávají pouze pracovním příkladem a nesmějí být považovány za nově potvrzené režimy.

**[ROZHODNUTO PRO ZDRAVÍ]** Ani Viewer reveal režim nesmí bez jasného oddělení vydávat skutečný interní zdravotní stav za veřejně známou informaci. Viewer pracuje s veřejnou či odhadovanou zdravotní vrstvou; autoritativní pravda patří do Adminu. Přesný debug/reveal UX se může dořešit, ale obě vrstvy musí zůstat významově rozlišené.

---

# 3. Run model

## 3.1 Co je Run

**[ROZHODNUTO][ENGINE INVARIANT]** Run je kořen celé samostatné historie squashového světa a všech jejích alternativních časových linií. Není jednou sezonou ani jednou branchí: sezona je pouze časový úsek konkrétní branche uvnitř Runu a branch je jedna konkrétní časová linie téhož Runu.

Runový kontejner nese vlastní strukturální kořen a v průběhu práce může obsahovat:

- vlastní interní ID,
- název,
- volitelný popis,
- vlastní nezávislý obsah a konfiguraci, které mohou vzniknout ručně, z balíčků nebo kombinací obojího,
- provenance všech případně použitých Packages a zachované nevyřešené reference,
- vlastní nakonfigurovaný časový rámec a kalendář,
- branche a jejich historii,
- hráče, turnaje, zápasy a rankingy,
- checkpointy a metadata,
- nastavení a simulační stav.

## 3.2 Vlastní kalendář a rozsah Runu — rozhodnutí v82

**[ROZHODNUTO PRO PRE-ALPHA][RUN CONFIG]** Každý Run má vlastní kladný celočíselný počet týdnů `W`. Kalendářní rok i sportovní sezona mají v tomto Runu stejných `W` týdnů. Všechny roky a sezony mají stejnou délku; přestupné/delší roky a proměnlivá délka sezon nejsou součástí pre-alpha.

**[ROZHODNUTO — VÝCHOZÍ HODNOTY]** Earth balíčky včetně FIFA Earth a ATP Earth nabízejí `W = 52`. Earth 52 znamená simulační rok, nikoliv implementaci přesných civilních dat či 53. ISO týdne. Počátek Earth sezony není tímto rozhodnutím univerzálně předepsán; nastaví jej Run/předvolba. FAX kalendářní předvolby viz [FAX Master](FAX_MASTER_VISION.md), původ §3.2.

**[ROZHODNUTO PRO PRE-ALPHA]** Uživatel nastaví počáteční rok a přiřazení Season Week 1 k Year Week `O`, kde `1 ≤ O ≤ W`. Rozsah zadá poslední sezonou **nebo** kladným počtem sezon; obě reprezentace se vzájemně přepočítávají. Náhled první i poslední sezony ukáže skutečný počáteční a koncový rok/týden. `O = 1` dovoluje označení sezony jediným rokem; jinak sezona překračuje kalendářní rok. Zobrazovací označení není důvod přepsat technická historická ID.

Příklad: `W = 52`, `O = 35`, počáteční rok 2000 a 50 sezon znamená první sezonu **2000/2001**, od Year Week 35 roku 2000 do Year Week 34 roku 2001, a poslední **2049/2050**. Pokud `O = 1`, první sezona je **2000**, týdny 1–52 roku 2000.

**[ROZHODNUTO PRO PRE-ALPHA]** Před spuštěním prvního týdne lze kalendář upravit; engine musí zkontrolovat již připravené závislosti, ukázat konflikty a potřebné změny. Nevytváří se nová povinná globální Setup/Start brána. Po spuštění prvního týdne se počet týdnů, posun a počáteční časový základ uzamknou. Zpětný převod rozehraného kalendáře není součástí pre-alpha.

**[ROZHODNUTO PRO PRE-ALPHA]** Po spuštění lze konec Runu pouze prodlužovat, i po dosažení původního konce. Zkracování není potřeba pro kratší test: ten nastaví konečný cíl konkrétní simulace. Prodloužení zpřístupní nové sezony všem branchím Runu, zachová jejich současný čas a historii a samo nic nesimuluje, nepředgeneruje hráče ani výsledky, nepřepisuje zmrazené cíle a nespustí již skončenou úlohu. Podrobnosti jsou v 6.10.

**[ROZHODNUTO]** Mohou existovat týdny bez jediného turnaje. Turnaj může trvat více týdnů; zákaz překročení sezonní hranice v 6.8 zůstává.

## 3.3 Vytvoření a zahájení Runu

**[ROZHODNUTO][ENGINE INVARIANT]** Run lze vytvořit úplně prázdný, bez World Package, Category Package, Series Package, Calendar Package i Setup Package. Samotná nepřítomnost těchto dat je platným stavem rozpracovaného `Working` Runu, nikoliv chybou.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Jediným povinným ručně zadaným údajem při založení Runu zůstává jedinečný zobrazovaný název. Kalendář a rozsah lze při založení volitelně upravit; jinak se použijí platné výchozí hodnoty. Engine automaticky přidělí `run_id` a vytvoří prázdný časový rámec Runu z výchozího nebo výslovně zvoleného nastavení podle 3.2; popis, Packages, hráči, kalendář, pravidla i ostatní obsah lze doplnit až později. Příklad: po zadání názvu `Test Run` může Run okamžitě existovat jako platný prázdný `Working` stav, i když v něm zatím nelze spustit žádnou sportovní simulaci.

**[ROZHODNUTO][ENGINE INVARIANT]** Samotné úspěšné založení Runu je současně jeho první úspěšné uložení. V jedné atomické bootstrap operaci vznikne identita Runu, jeho počáteční `Viewer Branch`, neměnná první `Saved Revision` bez rodičovské revize a čistý `Working Draft` založený právě na ní. Pokud selže kterákoliv část, nesmí zůstat částečně vytvořený Run, branch, revize ani draft.

První `Saved Revision` zachycuje platný prázdný stav celé historie. Není samostatným simulačním stavem ani automatickým checkpointem a nevytváří neexistující Packages, hráče, kalendář nebo sezonní obsah. Počáteční branch se automaticky jmenuje `Timeline 1`; úplné pojmenovací pravidlo pokračování řady a vlastní název určuje kapitola 7.1.

**[ROZHODNUTO]** Uživatel může obsah prázdného Runu vytvářet ručně, importovat do něj jednotlivé Packages až později nebo použít volitelný Setup Package. Žádný Setup Package není podmínkou vzniku ani otevření Runu.

**[ROZHODNUTO][ENGINE INVARIANT]** Nový Run nemá povinnou globální blokující fázi `Setup/Draft → Start Run`. Uživatel jej může budovat postupně a simulovat už od prvních vytvořených hráčů, zápasů a turnajů; nemusí předem dokončit celý svět, první sezonu ani všechny budoucí systémové části.

**[ROZHODNUTO][ENGINE INVARIANT]** Spustitelnost se posuzuje podle právě požadované operace, nikoliv jedním globálním testem „je hotový celý Run“. Například platně sestavený samostatný zápas lze simulovat, i když zbytek kalendáře ještě neexistuje. Simulace celého kola, turnaje, weeku, sezony nebo Full Simulation vyžaduje postupně širší množinu vstupů potřebných právě pro daný rozsah.

**[ROZHODNUTO]** Chybějící nebo nevalidní data mimo zvolený rozsah nesmějí bezdůvodně blokovat jinou nezávislou validní operaci. Admin musí před spuštěním přesně ukázat, které povinné vstupy chybějí právě požadované operaci.

**[ODLOŽENO]** Přesná matice prerequisites jednotlivých rozsahů simulace, UX průběžného zakládání Runu a případné neblokující onboarding/checklist obrazovky.

## 3.4 Počet Runů a názvy

**[ROZHODNUTO]** Počet Runů není omezen.

**[ROZHODNUTO]** Každý Run má jedinečný zobrazovaný název napříč aktivními i archivovanými Runy. Archivovaný Run si svůj název rezervuje, aby jej bylo možné obnovit bez nového konfliktu. Skutečnou technickou identitu vždy určuje stabilní `run_id`.

**[ROZHODNUTO]** Popis Runu je volitelný.

**[ROZHODNUTO]** Kopie nebo import Runu s obsazeným názvem automaticky navrhne nový jedinečný pracovní název, například `Copy of X` nebo `X (2)`. Uživatel jej může před dokončením upravit, ale nelze uložit název, který je stále v konfliktu.

## 3.5 Lokální a vestavěné Runy

**[ROZHODNUTO]** Běžný uživatelský Run je uložen lokálně na počítači uživatele.

**[CÍLOVÁ FUNKCE]** Některé Runy mohou být zabudované v projektu/GitHubu.

Vestavěný Run:

- je viditelný ve Vieweru,
- je viditelný také v Adminu,
- nelze přímo editovat v enginu,
- upravuje se zdrojovým kódem nebo daty v GitHubu,
- Admin má vysvětlit dostupný postup, například zkopírování/export a následnou úpravu mimo vestavěný originál.

Přesný UX tohoto postupu se ještě dořeší.

### Vestavěný Match Test Lab

**[ROZHODNUTO V PRINCIPU][CÍLOVÁ FUNKCE]** Projekt bude obsahovat také vestavěný GitHub Run určený k rychlému testování jednotlivých zápasů a Match Enginu. Jeho zdrojový baseline je stejně jako jiné vestavěné GitHub položky read-only.

**[UPŘESNĚNO PRO PRE-ALPHA v69]** Tento vestavěný Run je pouze možný zdroj testovacích dat. Globální Match/Tournament/Player Test Lab z 31.25/31.28 se otevírá i bez vybraného Runu a jeho izolovaná session nevyžaduje kopii vestavěného Runu.

**[ROZHODNUTO V PRINCIPU]** Akce typu `New Test Session` vytvoří oddělenou editovatelnou testovací session/kopii, kterou lze upravovat a vrátit k baseline. Testovací změny ani výsledky nesmějí měnit vestavěný zdroj.

**[ROZHODNUTO V PRINCIPU]** Do Test Labu lze převzít hráče z jiného Runu v historickém stavu zvoleného Runu, branche a weeku. Vzniká oddělený snapshot s dohledatelnou provenance, nikoliv živé propojení. Pozdější úpravy nebo testovací zápasy nemění zdrojového hráče, jeho ranking, H2H, statistiky ani původní Run. Tentýž zdrojový hráč proto může v Test Labu existovat vícekrát jako různé historické verze.

**[ODLOŽENO]** Přesné obrazovky, importní volby, rozsah kopírovaného hráčského stavu a detaily životního cyklu sessions. Povinný funkční základ globálního Test Labu, scénářů a programového ovládání je určen v 31.25.

## 3.6 Kopírování Runu

**[ROZHODNUTO]** Kopie Runu je jednorázový nezávislý snapshot zvoleného stavu. Vždy dostane nové `run_id`; pozdější změny originálu se do kopie automaticky nepřenášejí a naopak.

**[ROZHODNUTO]** Pokud má zdrojový Run neuložené změny, engine nikdy potichu nezvolí, co kopíruje. Dialog nabídne:

1. zkopírovat poslední uložený stav,
2. nejdříve změny uložit a potom Run zkopírovat,
3. vytvořit nový Run přímo ze současného pracovního draftu, aniž by se draft uložil do originálu,
4. akci zrušit.

**[ROZHODNUTO]** Samotné kopírování nabízí dva režimy:

- `Úplná kopie` – výchozí jednoduchá volba se všemi daty, nastavením, branchemi, historií a checkpointy zvoleného zdrojového stavu,
- `Pokročilá kopie` – výběr podporovaných branchí, hloubky historie, checkpointů, nastavení a dalších bezpečně oddělitelných datových oblastí.

**[ROZHODNUTO]** Engine automaticky přidá všechny povinné závislosti, nedovolí nevalidní kombinaci a před potvrzením ukáže přesný obsah, vynechané části a odhad velikosti kopie.

**[ODLOŽENO]** Úplný konečný seznam volitelných datových skupin a nejjemnější podporovaná granularita pokročilé kopie.

## 3.7 Archivace a odstranění Runu

**[ROZHODNUTO]** Aktivní Run se nejdříve archivuje. Archivovaný Run lze kdykoliv znovu obnovit mezi aktivní Runy.

**[PROZATÍMNÍ]** Archivovaný Run je ve Vieweru skrytý, dokud není obnovený.

**[ROZHODNUTO]** Teprve z archivu lze lokální Run trvale smazat. Trvalé smazání musí být výslovně potvrzené. Lokální soubor lze také odstranit ručně mimo engine.

**[PROZATÍMNÍ]** Vestavěné GitHub Runy a balíčky zatím nepůjde skrývat ani archivovat, protože k tomu nebyl nalezen důvod.

## 3.8 Dokončený Run

**[ROZHODNUTO — UPŘESNĚNO v82]** Po dokončení posledního týdne aktuálně nastavené poslední sezony Run bez výslovného prodloužení dál nepokračuje, ale zůstává dostupný v Adminu a podle samostatného rozsahu Vieweru. Dokončení Run automaticky nearchivuje. Prodloužení podle 6.10 dovolí explicitní pokračování i po původním konci.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Poslední sezonní uzávěrka vytvoří `Season Closing Ranking`, sezonní souhrn a `Season Closure Marker` a potom označí Run jako `Completed`. Nevytváří další Week 1 ani jeho Official Ranking za právě nastaveným koncem Runu. Pozdější explicitní prodloužení nepopírá ani nepřepisuje původní uloženou uzávěrku.

**[ROZHODNUTO]** Z dokončeného Runu lze stále vytvářet nové branche z dřívějších uložených bodů a znovu simulovat alternativní historii.

**[ROZHODNUTO]** Lifecycle Runu používá tři neblokující stavy:

- `Working` – Run je od založení průběžně vytvářený nebo simulovaný a smí být obsahově neúplný,
- `Completed` – dosáhl konce posledního týdne právě nastavené poslední sezony, zůstává dostupný a lze z jeho historie vytvářet další branche,
- `Archived` – byl výslovně odložen mimo běžné aktivní nabídky a lze jej obnovit.

Samostatný blokující lifecycle přechod `Setup → Active` neexistuje. Trvalé smazání není stav Runu, ale potvrzená operace dostupná až nad archivovaným lokálním Runem.

**[ROZHODNUTO]** `Built-in / Local`, `Read-only / Editable` a `Valid / Warnings / Errors` jsou nezávislé vlastnosti či osy Runu, nikoliv další lifecycle stavy.

## 3.9 Výchozí Run a globální přepínání

**[ROZHODNUTO]** Výchozí úvodní stránkou po běžném spuštění celé aplikace je neutrální `Squash Engine Home`. Pro první pre-alpha od v75 nabízí vstupy `Runs`, `Packages` a globální `Test Lab`, stručné souhrny a nedávno otevřené Runy podle 27.17. Nejde o dříve odmítnutý rozcestník `Viewer / Admin` a automaticky se neotevírá žádný Run.

**[ROZHODNUTO]** `Runs` otevře stránku `Všechny Runy`. Ta zůstává neutrální globální stránkou mimo Viewer i Runový Admin: její obsah, filtrování ani základní layout se nemění podle naposledy aktivního módu.

**[ROZHODNUTO]** Viewer a Runový Admin mají na svých Run-scoped stránkách vpravo nahoře stále dostupný globální Run switcher. Zobrazuje Runy dostupné v daném módu a dovoluje mezi nimi přepínat. Na `Squash Engine Home`, globálních Package stránkách a dalších stránkách bez aktivního Runu se Run switcher, branch selector ani season/week ovladač nezobrazují.

**[ROZHODNUTO V PRINCIPU]** Rychlý Run switcher je kompaktní: ukáže nejvýše pět Runů včetně právě vybraného. Aktuální Run je jednoznačně označený, přednost mají Runy označené hvězdičkou a zbývající místa doplní naposledy otevřené Runy. Tlačítko `Všechny Runy` otevře úplnou globální Runs stránku; vytváření, import, mazání a složitá správa se neprovádějí v malém rychlém panelu.

**[ROZHODNUTO]** Úplná stránka `Všechny Runy` používá široké řádky pod sebou, nikoliv mřížku velkých dlaždic. Kliknutí na řádek Runu nabídne tři odlišné vstupy:

- `Otevřít v Adminu` – nastaví zvolený Run, vybere jeho současnou `Viewer Branch` a otevře `Home` tohoto Runu; nevkládá se před ni žádný další mezilehlý rozcestník,
- `Otevřít branche` – otevře úplnou Admin stránku branchí a jejich mapu pro daný Run,
- `Otevřít ve Vieweru` – otevře tento Run ve Vieweru nad jeho `Viewer Branch`.

Přesná grafická podoba této nabídky se může doladit; nesmí však dojít k neoznámenému automatickému výběru jedné z těchto tří odlišných akcí.

**[ROZHODNUTO]** Ve Vieweru se vždy zobrazí `Viewer Branch` vybraného Runu. Jinou branch lze jako `Viewer Branch` zvolit pouze v Adminu.

**[ROZHODNUTO]** Přepnutí Viewer ↔ Admin se nejprve pokusí otevřít protějšek právě zobrazené stránky nebo objektu v druhém módu. Přenáší Run, sezonu/week, vybraný objekt a pokud možno také konkrétní podstránku či záložku. Typickými vazbami jsou stejný hráč, turnaj, zápas, země nebo rankingový pohled.

**[ROZHODNUTO]** Při přepnutí Admin → Viewer se nikdy automaticky nemění `Viewer Branch`. Pokud byl Admin v jiné branchi, Viewer použije současnou `Viewer Branch` daného Runu a pokusí se v ní nalézt tentýž objekt a odpovídající časový kontext.

**[ROZHODNUTO]** Pokud přesný protějšek v cílovém módu neexistuje nebo není v daném weeku veřejně dostupný, otevře se nejbližší smysluplná nadřazená či související stránka a aplikace jasně vysvětlí, co nešlo přenést. Teprve bez jakéhokoliv smysluplného protějšku se použije hlavní stránka veřejného webu cílového Runu, pokud je dostupná, nebo hlavní stránka Adminu při přepnutí do Adminu. Výchozí FAX web určuje [FAX Master §23.5](FAX_MASTER_VISION.md#235-veřejné-weby-a-značky). Nesmí dojít k tichému zobrazení neodpovídajících dat.

**[ROZHODNUTO 30. 12. 2026 – D1A]** Pokud cílový Run nemá dostupný veřejný web, Viewer zobrazí neutrální rozcestník nebo výslovný stav nedostupnosti. Zachová Run, čas a kontext. Případná změna Runu vyžaduje výslovnou volbu uživatele. Nadále platí pořadí smysluplných stránek a dostupný FAX MSA fallback podle předchozího odstavce. [Rozhodnutí D1A](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8228156590)

**[ROZHODNUTO V PRINCIPU]** Při přepnutí mezi Runy se engine pokusí zachovat stejný typ stránky i zvolenou sezonu/week, pokud jsou v cílovém Runu dostupné a v daném módu povolené. Pokud odpovídající objekt nebo časový bod neexistuje, otevře nejbližší logický přehled či dostupný bod a změnu kontextu viditelně vysvětlí; nesmí tiše ukázat neodpovídající data.

## 3.10 Konfigurace Runu a Official Run defaulty

**[ROZHODNUTO][ENGINE INVARIANT]** Každý Run si nese vlastní stav všech podporovaných sportovních policy a konfigurovatelných hodnot. Proto mohou mít dva Runy nad stejným enginem například jiný retirement věk, Best N, platnost bodů, kategorie, kalendář, formát zápasu nebo Protected Ranking Policy.

**[ROZHODNUTO][ENGINE INVARIANT]** Hodnoty označené v tomto dokumentu jako `Official Run default` se mohou při tvorbě Runu, sezony, kategorie, turnaje nebo jiné konfigurace nabídnout jako předvyplněná výchozí volba. Nejsou však univerzálním omezením jiného Runu a Admin je může v podporovaném rozsahu změnit.

**[ROZHODNUTO][ENGINE INVARIANT]** Uložený Run musí obsahovat skutečně použité hodnoty a jejich historické verze; nesmí se při načtení skrytě dopočítávat z nejnovějšího Official defaultu.

**[ROZHODNUTO][ENGINE INVARIANT]** Po odvětvení je časově platná sportovní konfigurace součástí stavu konkrétní branche. Změna pravidla, kalendáře nebo hodnoty v jedné branchi od zvoleného weeku nesmí automaticky přepsat jinou branch. Výslovné použití stejné změny ve více branchích je samostatná validovaná operace.

**[ROZHODNUTO][ENGINE INVARIANT]** Každá podporovaná konfigurovatelná hodnota má dva režimy:

- `Inherited` – efektivní hodnota se přebírá z nadřazené konfigurační úrovně,
- `Override` – pro konkrétní objekt je hodnota výslovně nastavena ručně.

Admin vždy ukáže efektivní hodnotu, její režim a přesný zdroj, ze kterého se zdědila.

**[ROZHODNUTO]** Změna nadřazené hodnoty automaticky aktualizuje pouze závislé `Inherited` hodnoty. Výslovné overrides zůstávají beze změny.

**[ROZHODNUTO]** Override zůstává overridem i tehdy, když se jeho hodnota právě shoduje se zděděnou hodnotou. Na dědění se vrátí pouze výslovnou akcí `Obnovit dědění`.

Před obnovením dědění se zobrazí rychlé preview:

- současná hodnota → nově zděděná hodnota,
- zdroj nové hodnoty,
- případné navazující dopady.

**[ROZHODNUTO]** Také změna nadřazeného nastavení před uložením ukáže dopad na všechny zděděné objekty a výslovně označí overrides, kterých se změna nedotkne.

**[ROZHODNUTO]** Admin obsahuje centrální přehled všech aktivních overrides v daném Runu. Lze je filtrovat například podle sezony, kategorie, Tournament Series a Tournament Edition; kliknutí otevře přesně příslušné nastavení.

**[ROZHODNUTO]** Každý override je viditelně označený, ale samotná existence platného override není varováním. Oranžový nebo červený vykřičník se používá pouze pro neobvyklou, rizikovou nebo neplatnou hodnotu a zachovává jednotný význam z kapitoly 25.6.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI][ENGINE CONTRACT]** Obecné pořadí konfigurační dědičnosti je:

`Official engine default → relevantní hodnota Package → Run → sezona → Competition System → volitelný Tour → Category → Tournament Series → Edition Plan → Tournament Edition → fáze → kolo → konkrétní zápas`

Na každém poli vítězí nejbližší **povolený** explicitní override. Ne každé nastavení je dostupné na každé úrovni: engine udržuje field-specific scope registry, který určuje, kde lze danou hodnotu zadat, dědit, uzamknout nebo pouze číst. Úplný katalog polí se může implementačně doplňovat, ale nesmí měnit výše uvedené pořadí ani si vytvořit skrytou úroveň.

Příklady povoleného scope:

- sezonní bodová tabulka vychází z `Category × season` a výjimka může patřit Tournament Edition, nikoliv jednotlivému zápasu,
- dlouhodobý název či typické místo může vycházet z Tournament Series a změnit se v Edition Planu nebo Tournament Edition,
- Match Format používá užší samostatný kontrakt kapitoly 16.1: v první pre-alpha se neprotahuje celou touto obecnou hierarchií,
- čistě uživatelské nastavení rychlosti zobrazení není sportovní konfigurace a do této hierarchie vůbec nevstupuje.

Admin vždy ukáže efektivní hodnotu, `Inherited / Override`, přesný zdroj a dopad `Obnovit dědění`. Výslovný override zůstává overridem i při shodné hodnotě. Zděděná hodnota sleduje časově platný zdroj jen do svého příslušného provozního locku; již uzamčený nebo odehraný historický stav se změnou rodiče zpětně nepřepisuje.

---

# 4. Packages a jejich skládání

**Rozsah kapitoly:** mechanismus vytváření, editace, skládání, kopírování a importu/exportu balíčků je funkčnost enginu. `Official FAX World`, `Official FAX Category Package` a další oficiální balíčky jsou **Official Run defaulty**, nikoliv povinný obsah jiných Runů.

## 4.1 Princip

**[ROZHODNUTO][ENGINE INVARIANT]** Packages jsou volitelné přenositelné zdroje obsahu. Run může vzniknout bez nich, může být celý vytvořen ručně a může přijmout jeden či více balíčků až později.

**[ROZHODNUTO][ENGINE INVARIANT]** Použití nebo import Package zkopíruje jeho vybraný obsah do nezávislého stavu Runu. Run uloží identitu a verzi zdroje jako provenance, ale mezi globálním balíčkem a Runem potom neexistuje živé datové propojení.

**[ROZHODNUTO][ENGINE INVARIANT]** Úprava zdrojového balíčku sama nezmění žádný existující Run. Úprava zkopírovaného obsahu uvnitř editovatelného Runu naopak nemění zdrojový Package ani jiné Runy. Pozdější převzetí novější verze zdroje musí být výslovná operace s preview, validací a řešením konfliktů.

**[ROZHODNUTO][ENGINE INVARIANT]** Jakmile se historie Runu rozdělí do branchí, změna časově platného importovaného či ručně vytvořeného obsahu je součástí právě upravované branche. Ostatní branche automaticky nemění; použití stejné změny ve více branchích je samostatná kontrolovaná operace.

**[ROZHODNUTO]** Absence Package ani neúplná skladba balíčků sama o sobě není globální hard error. Blokuje se pouze operace, která chybějící data skutečně potřebuje.

**[OTEVŘENO]** Přesná pravidla současného použití více balíčků stejného typu, jejich priority, merge/replacement konflikty a nejjemnější podporovaný rozsah importu. Nic z toho se nesmí řešit tichým přepsáním.

## 4.2 Potvrzené typy, vestavěné a lokální balíčky

**[ROZHODNUTO; ROZŠÍŘENO PRO PRE-ALPHA v75]** Packages zahrnují `World Package`, `Category Package`, `Series Package`, `Calendar Package`, `Setup Package` a nově hráče jako `Player Package`. Zahrnutí hráčů je výslovně schválený produktový rozsah; přesné schéma a obsah Player Package zůstávají k návrhu.

**[ROZHODNUTO]** Vestavěné Packages uložené v projektu/GitHubu jsou jako zdrojové šablony v enginu read-only.

**[ROZHODNUTO]** Vestavěnou zdrojovou šablonu lze měnit pouze mimo engine přímo ve zdrojových datech nebo kódu.

**[ROZHODNUTO]** Lokální/custom Packages jsou v enginu editovatelné.

**[ROZHODNUTO]** Vestavěný read-only Package lze v enginu upravovat pouze nepřímo akcí `Duplikovat`, která vytvoří nový nezávislý lokální Package s novým `package_id` a vlastní verzí 1. Vestavěný zdroj zůstane beze změny.

**[ROZHODNUTO]** Snapshot vytvořený z vestavěného balíčku uvnitř běžného editovatelného lokálního Runu lze upravovat pouze pro tento Run. Samotný vestavěný zdroj ani jiné Runy se tím nezmění. Pokud je read-only celý vestavěný GitHub Run, zůstává read-only také jeho vložený obsah.

**[ROZHODNUTO V PRINCIPU]** Každý potvrzený typ Package lze samostatně exportovat a importovat. Přesný souborový formát se dořeší.

**[ROZHODNUTO]** Zdrojové Packages mají vlastní správu v globálním Adminu mimo Run. Editor vždy jednoznačně rozlišuje globální zdroj od nezávislého obsahu konkrétního Runu.

**[ROZHODNUTO PRO PRE-ALPHA v75]** Hráči již nejsou pouze možným budoucím Package typem. Správa Packages je zahrnuje; přesné přenášené profilové/sportovní údaje, časový základ, identity, závislosti a případná skladba se Setupem se musí upřesnit bez kopírování falešné kariérní historie. Existující pravidla nezávislých Runových kopií, read-only vestavěných zdrojů, preview, validace a provenance trvají. **[OTEVŘENO]** Schémata a katalog dalších budoucích typů.

**[UPŘESNĚNÍ v70]** Uživatel označuje zdroj zemí také jako „Countries Package“. Rozhodnutý je přenos zemí a jejich parametrů do nezávislé editovatelné Runové kopie, v níž lze země měnit i přidávat. Samostatné schéma šestého typu tím není uzavřené; dosavadní World Package a jeho country scope tento princip pokrývají. Není požadováno přímé propojení s aplikací Woorld FAX. Ani shodný název země není automatický důkaz shodné identity. Poslední návrh konkrétních tlačítek pro kolize nebyl potvrzen; platí již rozhodnuté bezpečné identity, diff a zákaz tichého přepsání z 4.11.

## 4.3 Obsah World Package

World Package má určovat minimálně:

- země a území,
- jejich vnitřní oblasti používané podporovanou geografickou abstrakcí,
- `Travel Regions`, `Timezone Areas` a jejich přiřazení,
- jejich kódy a názvy,
- populační historii,
- faktická country data podle podporovaného modelu, například rozlohu a Region; počet kurtů je mimo první pre-alpha,
- šest ručně authorovaných squashových ratingů Country Modelu V1,
- parametry a verzovanou logiku produkční pipeline hráčů,
- případná world-specific pravidla,
- stabilní zdrojovou identitu.

## 4.4 Official FAX World

> FAX-specific nastavení: [FAX Master](FAX_MASTER_VISION.md), §4.4. Původní číslo zachováno pro dohledatelnost.

## 4.5 Real World

**[STARŠÍ SILNĚ ROZPRACOVANÝ ZÁKLAD]** Existuje záměr druhého vestavěného read-only balíčku `Real World` se všemi současnými zeměmi a územími, ISO-3 kódy a populací 1955–2050.

Tento bod se v aktuálním dialogu znovu nepotvrzoval, proto se jeho přesný rozsah nesmí rozšiřovat bez ověření.

## 4.6 Category Package

**[ROZHODNUTO V PRINCIPU]** Vedle World Package existuje samostatný `Category Package`, který funguje stejným základním stylem.

**[ROZHODNUTO]** Zdrojový lokální Category Package lze upravovat. Vestavěný GitHub Category Package je jako zdrojová šablona zamčený a v enginu read-only. Jeho snapshot uvnitř editovatelného lokálního Runu však lze upravovat pouze pro tento Run podle obecného snapshotového pravidla z kapitoly 4.1.

> Vestavěný FAX Category Package a jeho volitelnost viz [FAX Master](FAX_MASTER_VISION.md), §14.2.

**[ROZHODNUTO]** Vestavěný balíček lze zkopírovat nebo duplikovat do nové nezávislé lokální editovatelné kopie.

**[ROZHODNUTO]** Category Package lze samostatně exportovat a importovat.

**[ROZHODNUTO][ENGINE INVARIANT]** Základní sportovní taxonomie Category Package je obsahově nezávislá na World Package. Samotné kategorie nesmějí vyžadovat konkrétní země či regiony. Případné reference navazujících Series nebo Calendar dat na objekty světa se řeší jako měkké závislosti podle kapitoly 4.8.

**[ROZHODNUTO V PRINCIPU]** Vnitřní hierarchie je:

`Category Package → Competition System → volitelný Tour → Category`

Kategorie tedy může patřit pod Tour, ale také přímo pod Competition System. Tour není povinná mezivrstva.

**[ROZHODNUTO]** V jedné konkrétní sezoně patří každá Category právě do jednoho Competition Systemu a nejvýše do jedné Tour. Mezi sezonami se může přesunout pod jinou Tour nebo do jinak uspořádaného Competition Systemu při zachování stejného `category_id` a celé předchozí historie.

**[ROZHODNUTO V PRINCIPU]** `Competition System`, `Tour` a `Category` jsou historické entity se stabilními číselnými ID v rámci příslušného Category Package. Pracovní názvy polí jsou `competition_system_id`, `tour_id` a `category_id`. ID se znovu nepoužívají a nevyjadřují sportovní pořadí ani pozici v UI.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI][MINIMUM ENTITY CONTRACT]** Všechny uložené doménové entity používají stabilní číselné Run-local ID, které se nikdy znovu nepoužije, a společný technický envelope se schema verzí a provenance. Minimální věcná pole turnajové hierarchie jsou:

| Entita | Povinné minimum |
|---|---|
| `Competition System` | `competition_system_id`, časově platný název, období platnosti/aktivita a `display_order` |
| `Tour` | `tour_id`, rodičovské `competition_system_id`, časově platný název, období platnosti/aktivita a `display_order` |
| `Category` | `category_id`, `competition_system_id`, volitelné `tour_id`, časově platný název, sezonní platnost, `display_order` a volitelné `tier_rank` |
| `Tournament Series` | `series_id`, současný a historické názvy, dlouhodobé defaulty a aktivita; neobsahuje konkrétní sezonu, week ani výsledek |
| `Edition Plan` | vazba na Series, cílová sezona, occurrence/order key, plánovaný week či rozsah a explicitní overrides; virtuální plán je před materializací adresovaný deterministickým klíčem `Series + season + occurrence` a vlastní uložené ID ještě nemá |
| `Tournament Edition` | `edition_id`, `series_id`, plan provenance, sezona, skutečné weeky, efektivní Category a místo, lifecycle/public state a efektivní sportovní konfigurace; entries, draw a výsledky jsou povinné až od lifecycle fáze, která je skutečně vyžaduje |

Povinná reference je buď platně vyřešená, nebo výslovně `Unresolved`; nesmí se ztratit jako nejednoznačné `null`. Skutečně volitelná reference smí být `null`. Neúplný Draft lze uložit a pole se stávají povinnými postupně podle operation-scoped prerequisites. Finance, marketing, budovy, kurty a detailní venue nejsou součástí tohoto minimálního entity kontraktu; tím se neruší samostatná volitelná prize-money konfigurace ani pozdější rozšíření.

**[ROZHODNUTO]** Pro pořadí slouží oddělené volitelné hodnoty: `display_order` pro zobrazení a `tier_rank` pro sportovní hierarchii síly. Obě hodnoty jsou časově platné pro konkrétní sezonu, standardně se dědí do následující sezony a při reorganizaci se mohou změnit bez přepsání starší historie.

**[ROZHODNUTO]** Engine rozlišuje srovnatelné tierové entity a speciální nesrovnatelné entity:

- běžná srovnatelná Tour nebo Category může mít `tier_rank`,
- Finals, olympijská, týmová, šampionátová nebo jiná speciální struktura může mít `tier_rank = null`,
- význam speciální soutěže se vyjadřuje odděleně zejména bodováním, prestiží, typem titulu, periodicitou a kvalifikačními pravidly.

Konkrétní zařazení jednotlivých soutěží je obsah Runu. `tier_rank` se porovnává pouze mezi sourozenci pod stejným rodičem, nikdy globálně mezi nesouvisejícími Tours nebo Categories.

**[ROZHODNUTO]** Zobrazovaný název musí být v jedné sezoně unikátní pouze mezi sourozenci pod stejným nadřazeným objektem. Stejný název může existovat pod jinou Tour nebo Competition Systemem. Přejmenování zachovává ID i historii.

**[ROZHODNUTO V PRINCIPU]** Tour může pod stejným `tour_id` měnit název a další časově platné údaje, být deaktivována a později znovu aktivována. Skutečně nová Tour dostane nové ID. Hráč se nadále nepřiřazuje k Tour jako člen; Tour organizuje soutěže a kategorie.

**[ROZHODNUTO V PRINCIPU]** Category konfigurace uvnitř Run snapshotu musí podporovat sezonní bodové tabulky a další časově platné parametry kategorií; Ranked Tournament Edition používá tabulku své kategorie a sezony podle kapitoly 14.1.

**[PROZATÍMNÍ]** Přesné rozdělení authoringu těchto sezonních tabulek mezi zdrojový Category Package, jeho Run snapshot a pozdější Runové změny zůstává součástí dosud nepotvrzené technické konfigurační hierarchie.

**[ROZHODNUTO V PRINCIPU]** Category Package a jeho Run snapshot musí umět historicky popsat vznik, změnu, deaktivaci a případné nahrazení kategorií i celého kategoriálního systému. Běžné změny platí od začátku nové sezony; podrobnosti jsou v kapitole 14.1.

**[OTEVŘENO]** Přesný datový formát sezonních pravidel, slučování při výslovném přenosu novějšího zdrojového balíčku a úplné UX Run-specific overrides.

**[ODLOŽENO]** Přesné diagnostické UX individuální nekompatibility balíčku s příliš starou nebo novou verzí enginu a migrace jeho samostatného schématu. Nejde o kompatibilitu World Package vůči Category Package.

**[ODLOŽENO DO DALŠÍCH VERZÍ]** Zda a jak mohou dvě srovnatelné sesterské entity sdílet stejný `tier_rank`. Toto téma nebylo pro první verzi uzavřeno; nesmí se z výše rozhodnutého lokálního významu `tier_rank` odvodit povinná unikátnost ani povinné remízy.

## 4.7 Series Package a Calendar Package

**[ROZHODNUTO]** `Series Package` a `Calendar Package` jsou samostatné importovatelné a exportovatelné typy. Calendar Package může odkazovat na Series a Series Package může odkazovat na Category nebo World objekty, ale chybějící reference nebrání samotnému importu.

**[ROZHODNUTO]** Hranice obsahu je:

- `Series Package` nese stabilní Tournament Series a jejich dlouhodobé výchozí vlastnosti,
- `Calendar Package` nese sezonní/weekové plánování a konkrétní Edition Plans.

Konkrétní sezonní weeky a explicitní overrides tedy patří do Calendar Package, nikoliv do dlouhodobé identity Series. Jemný katalog jednotlivých polí a jejich souborové schéma se může technicky dopracovat, aniž by se tato významová hranice znovu otevírala.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI][ENGINE INVARIANT]** Dosavadní typy `World / Category / Series / Calendar / Setup Package` mohou vedle úplného obsahu deklarovat výslovně vybraný dílčí scope. Každý partial-scope import je ve výchozím stavu nedestruktivní: upraví pouze výslovně obsažené entity a neuvedený objekt sám o sobě nic nemaže ani nenahrazuje. Úplné nahrazení nebo odstranění musí být samostatná operace pro přesně označený scope, s preview dopadu a výslovným potvrzením. Příklad: Category Package obsahující jedinou Tour nepřímo nesmaže ostatní Tours ani neuvedené kategorie téže Tour.

**[ROZHODNUTO]** Calendar Package může pokrýt právě jednu sezonu, libovolný výběr více sezon nebo všechny sezony nastaveného rozsahu Runu. Smí pokrývat také jen vymezenou část sezony, například olympijské hry, jednu Tour nebo jednu Tournament Series.

**[ROZHODNUTO][ENGINE INVARIANT]** Sezona nebo věcný scope, který Calendar Package vůbec nezmiňuje, je `mimo rozsah balíčku`. Neznamená prázdný kalendář ani příkaz ke smazání existujících dat.

**[ROZHODNUTO]** Výchozí import Calendar Package slučuje jeho vymezený obsah s existujícím kalendářem přes preview. Úplné nahrazení je možné pouze jako výslovně zvolená operace pro přesně označený scope; nic mimo něj se nesmí tiše odstranit.

## 4.8 Měkké závislosti a neúplné skladby

**[ROZHODNUTO][ENGINE INVARIANT]** Závislosti mezi Packages jsou měkké importní vazby, nikoliv globální blokátory. Category, Series nebo Calendar Package lze importovat i tehdy, když v Runu chybí World, Category, Series nebo jiný odkazovaný objekt.

**[ROZHODNUTO][ENGINE INVARIANT]** Chybějící cíl reference se nesmí potichu změnit na obyčejné `null`. Engine zachová očekávanou původní identitu a označí vazbu jako `Unresolved`, aby ji bylo možné později automaticky či ručně namapovat.

**[ROZHODNUTO V PRINCIPU]** Validace rozlišuje alespoň tři odlišné významy:

- `Not included` – objekt nebo oblast nebyly součástí daného Package či Setupu,
- `Unresolved` – balíček zachoval referenci, jejíž cíl zatím v Runu chybí nebo není namapovaný,
- `Invalid` – přítomná data porušují podporované pravidlo nebo schéma.

Neúplná skladba používá informační nebo oranžové upozornění. Červený problém vzniká pouze u operace, která bez dané závislosti nemůže korektně proběhnout.

**[ROZHODNUTO]** Pozdější import chybějícího Package nebo ruční mapování může `Unresolved` vazbu vyřešit se zachováním provenance.

**[ROZHODNUTO][ENGINE INVARIANT]** Pokud později dorazí přesně hledaná dvojice `source_package_id + source_entity_id`, importní preview oznámí očekávané propojení a po potvrzení importu se vazba automaticky vyřeší. Pouhá shoda názvu nikdy k automatickému mapování nestačí. Ostatní heuristický matching, konfliktní priority a podoba pozdějšího ručního mapovacího UI zůstávají otevřené.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Importní preview používá pro chybějící nebo nekompatibilní závislost jedno bezpečné minimum:

- přesnou známou source identitu připojí pouze při shodě `source_package_id + source_entity_id` a ověřené typové i schématické kompatibilitě; navržené propojení je před potvrzením viditelné,
- bezpečně uložitelná data s chybějícím cílem lze importovat se zachovanou referencí `Unresolved`; objekt dostane oranžové upozornění a zbytek Runu může dál fungovat,
- nekompatibilní či nevalidní závislý logický balíček nelze vynutit: musí se z vybraného importu vynechat, nebo se import zruší; nezávislé validní balíčky mohou pokračovat,
- červený blok vznikne teprve při operaci, která danou závislost skutečně potřebuje, a musí obsahovat příčinu, dopad i přímou cestu k opravě.

Libovolné mapování pouze podle názvu ani neomezené ruční připojení k jiné entitě nepatří do základního pre-alpha importního preview. Bezpečný pozdější ruční mapping zůstává samostatným workflow, které nesmí obcházet kompatibilitu ani provenance.

## 4.9 Setup Package

**[ROZHODNUTO]** `Setup Package` je volitelný kompoziční balíček, který může spojit vybrané World, Category, Series a Calendar Packages, jejich payloady, mapování, validaci a provenance do jednoho přenositelného celku.

**[ROZHODNUTO][ENGINE INVARIANT]** Setup Package sám nepřidává nový druh sportovních pravidel. Pouze skládá obsah a vazby jiných Packages.

**[ROZHODNUTO]** Setup Package může být neúplný: může v něm chybět World, Category, Series, Calendar nebo libovolná jejich část. Smí také zachovat očekávanou, ale unresolved závislost.

**[ROZHODNUTO]** Přenositelný export Setup Package obsahuje skutečné payloady balíčků, které do něj uživatel zahrnul, nikoliv pouze lokální odkazy na zdroje v jednom počítači.

**[ROZHODNUTO][ENGINE INVARIANT]** Každá verze Setup Package je přesný reprodukovatelný snapshot konkrétních verzí zahrnutých Packages. Novější verze některé součásti sama existující Setup nezmění; vědomě změněné složení vytvoří novou verzi stejného Setup Package a starší verze zůstane dostupná.

**[ROZHODNUTO]** Dostupná novější verze zahrnutého Package se označí modrou informací. Oranžové varování vznikne až při skutečném problému s kompatibilitou nebo závislostmi a červený stav pouze tehdy, když kvůli němu nelze provést konkrétní operaci.

**[ROZHODNUTO]** Run nemusí Setup Package použít. Může vzniknout prázdný, být sestaven ručně nebo importovat jednotlivé Packages samostatně.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Aplikace neúplného Setup Package do prázdného nebo rozpracovaného Runu pracuje výhradně s obsahem, který Setup skutečně nese. Preview rozliší přidávané či aktualizované validní komponenty, zcela nezahrnuté části, `Unresolved` vazby a nevalidní logické balíčky. Vybraná validní data se nedestruktivně připraví do Working Draftu; chybějící Packages, prázdný kalendář ani jiné placeholdery se nevytvářejí a nic mimo scope se nemaže. Nezahrnutá nebo unresolved část nezablokuje vznik Runu ani nesouvisející práci, ale operace, která ji skutečně potřebuje, zobrazí přesný červený prerequisite problém. Příklad: Setup obsahující World a Category bez Series a Calendar vytvoří použitelný dílčí stav, ale simulace turnaje zůstane zablokovaná, dokud potřebné závislosti nevzniknou nebo se bezpečně nevyřeší.

## 4.10 Vytvoření balíčku z Runu

**[ROZHODNUTO]** World, kategoriální systém, Tournament Series i kalendář vytvořené ručně uvnitř Runu lze později vyexportovat jako nové nezávislé Packages odpovídajících typů.

**[ROZHODNUTO][ENGINE INVARIANT]** Nový Package si uchová provenance svého vzniku, ale po exportu není živě propojen s Runem. Pozdější změny Package nemění zdrojový Run a změny Runu nemění Package bez další výslovné exportní/importní operace.

**[ROZHODNUTO][ENGINE INVARIANT]** Entita vyexportovaná z Runu do nového Package dostane vlastní stabilní ID v rámci tohoto Package. Původní Runové ID zůstane pouze v provenance; nestane se zdrojovým ID nového balíčku.

**[ROZHODNUTO][ENGINE INVARIANT]** Package exportní soubor obsahuje přesně ten rozsah a ty komponenty, které uživatel výslovně vybral. Engine v preview označí vynechané závislosti a zachová příslušné externí či unresolved reference, ale žádný další objekt, Package ani payload do souboru nepřidá potichu.

## 4.11 Identity, verze a bezpečné aktualizace Packages

**[ROZHODNUTO][ENGINE INVARIANT]** Identitu Package určuje stabilní `package_id`. Běžné uložení editovatelného Package vytvoří novou verzi pod stejným `package_id`; akce `Duplikovat` vytvoří nový Package s novým `package_id` a vlastní verzí 1.

**[ROZHODNUTO]** Všechny předchozí verze Package zůstávají read-only dostupné k prohlížení, porovnání a importu. Výchozím zdrojem je nejnovější verze. Obnovení obsahu starší verze ji nepřepíše ani nevymaže mezilehlou historii: vytvoří novou nejnovější verzi téhož Package.

**[ROZHODNUTO]** Lokální Package se nejprve archivuje a lze jej obnovit. Trvalé smazání je dostupné až z archivu po výslovném potvrzení. Existující Runy se tím nezmění, protože již obsahují vlastní nezávislé kopie importovaného payloadu.

**[ROZHODNUTO][ENGINE INVARIANT]** Export a import téhož Package mezi počítači zachovává jeho `package_id` i číslo konkrétní verze. Novou identitu vytváří pouze výslovná duplikace, nikoliv samotný přenos souboru.

**[ROZHODNUTO][ENGINE INVARIANT]** Zdrojovou identitu entity určuje dvojice `source_package_id + source_entity_id`:

- stejná dvojice označuje tutéž zdrojovou entitu napříč verzemi Package,
- stejné číselné `source_entity_id` v různých Packages označuje ve výchozím stavu různé entity,
- Admin může dvě skutečně totožné entity výslovně ručně namapovat, ale engine je nesmí spojit pouze podle názvu.

Po importu dostane entita vlastní stabilní číselné ID uvnitř Runu a zdrojová dvojice zůstane uložená jako provenance.

**[ODLOŽENO MIMO PRE-ALPHA][PROZATÍMNÍ, SILNÝ SMĚR PRO POZDĚJI]** Pokud už v Runu vznikly dvě skutečně totožné entity, má je jít ručně sloučit pod jedno kanonické Run ID, druhé ID zachovat jako historický alias, bezpečně převést všechny vazby a ponechat provenance všech zdrojů. Přesný merge workflow ještě není pevně rozhodnutý a automatické sloučení jen podle názvu je vyloučené.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI][ENGINE INVARIANT]** Dvě rozdílně pokračující historie se stejným `package_id` engine rozpozná podle verzové ancestry a obsahových identifikátorů a nikdy jednu automaticky ani ručně nepřepíše druhou. Příchozí divergentní historie se odmítne jako aktualizace stávajícího Package. Chce-li ji Admin zachovat, jediným bezpečným pre-alpha workflow je výslovný import jako samostatný nový Package s novým `package_id`, odlišeným názvem a uloženou provenance původní identity a bodu divergence. Stávající Package i všechny jeho Runové kopie zůstanou beze změny.

**[ODLOŽENO MIMO PRE-ALPHA][PROZATÍMNÍ SMĚR]** Pokročilé porovnání a vědomé slučování divergentních Package historií může vzniknout později až s úplným převodem referencí, aliasů, konfliktů a auditní provenance. Pre-alpha raději bezpečně zachová dvě identity, než aby vytvořila zdánlivě sloučený, ale vnitřně poškozený stav.

**[ROZHODNUTO][ENGINE INVARIANT]** Žádný Package konflikt se nevyřeší tichým přepsáním nebo skrytým výběrem. Engine ukáže všechny právě proveditelné logické a datově bezpečné možnosti; jejich konkrétní sada se odvodí z typu konfliktu. Přesné názvy akcí, layout a jemné field-level workflow zůstávají otevřené.

**[ROZHODNUTO]** Opakovaný import přesně stejného Package a verze nikdy nevytvoří duplicity:

- nezměněný obsah se označí `Already imported` a operace je no-op,
- obsah mezitím změněný v Runu se zobrazí v diffu a Admin zvolí některou z datově bezpečných možností, například ponechat Runovou hodnotu, obnovit zdrojovou hodnotu nebo provést podporované výběrové sloučení.

**[ROZHODNUTO]** Při převzetí novější Package verze lze přijmout pouze bezpečně vybranou část změn. Engine znovu ověří všechny její závislosti. Potřebuje-li vybraná změna nevybraná data, preview ukáže vazbu a všechny proveditelné možnosti, například doplnit závislý objekt, ponechat platné `Unresolved`, zachovat starou vazbu nebo operaci zrušit. Nic se nesmí přidat ani změnit potichu.

---

## 4.12 ATP Earth a Grand Slamy — rozhodnutí v90 (26. 11. 2026)

**[ROZHODNUTO v90 – OBSAH]** Plný ATP Earth Run zahrnuje mužskou dvouhru ATP Tour a čtyř Grand Slamů: Australian Open, Roland Garros, Wimbledon a US Open. Historický rozsah Grand Slamů začíná rokem 1990 a pokračuje po doložené ročníky ve stejném časovém rozsahu jako ATP Earth. Zrušený ročník se eviduje jako nekonaný. Neúplný nebo budoucí ročník se označí podle stavu zdrojů. Challenger, ITF nižší okruh, olympijské a týmové soutěže, čtyřhra a samostatný Grand Slam Cup jsou mimo tuto skladbu.

**[TECHNICKÝ NÁVRH v90]** Oddělený verzovaný zdroj Grand Slamů používá existující Category, Series a Calendar dokumenty a sportovní profily. Plná předvolba ATP Earth nabídne ATP Tour a Grand Slamy v témže průchodu zakládání Runu. Složený Setup může připnout listové dokumenty obou zdrojů přímo. Oddělená provenience, stabilní identity, explicitní import a zmrazení verzí se řídí 4.1, 4.7–4.9 a 4.11. Stávající ATP Tour zdroj pokrývá svůj dosavadní rozsah a jeho uložené kopie se novým zdrojem nemění.

**[ROZHODNUTO v90 – HISTORICKÉ PODKLADY]** Podklady každého ročníku zachovávají původní data a průběh kvalifikace a hlavní soutěže, formát, velikost losů, nasazení, body a doložené změny pravidel. Zdrojový ročník, původní fáze a termíny se zachovávají vedle odvozené projekce do W52 a skutečného offsetu Runu. U překryvů, posunů, hranice sezony nebo nekompatibilního formátu musí být náhrada nebo blokace výslovně vidět v náhledu podle 6.8 a 6.11.

**[ROZHODNUTO v90 – SIMULACE]** Grand Slamy používají společné squashové přihlášky, los, Match Engine, Simulation Slots, Official Ranking, historii a Save. Hráče, výsledky a kariéry vytváří engine. Dobová pravidla tenisu se vedou se zdrojem. Jakékoli sportovní pravidlo, které současný squashový model neumí vyjádřit, potřebuje výslovně doloženou a odsouhlasenou adaptaci. Zobrazení historického termínu ani import profilu samy o sobě nedokládají hratelnost.

**[ROZHODNUTO 22. 12. 2026 – SCHVALOVÁNÍ ATP]** Historické edice lze schválit společně: Radim schvaluje přesnou verzi sportovní šablony a výslovný seznam edic, na něž se vztahuje. Výjimky a následné změny vyžadují samostatné schválení. Individuální schválení zůstává možné. Nasazování kvalifikací používá verzované pravidlo podle schválené šablony. Před rozhodnutím o využití historických dat s nejasnými právy se provede inventura veřejně dostupných podkladů; do omezeného Preview vstupují pouze schválená data. Schválení sportovního mapování není oprávněním k distribuci dat. Viz [rozhodnutí vlastníka #2258](https://github.com/Jasmetk0/squash-tour-beta/pull/2258#issuecomment-8007052064), §31.41 (vydání a compliance).

# 5. Země, populace a generování talentu

**Rozsah kapitoly:** datový a generační mechanismus je funkčnost enginu, včetně schématu šesti country ratingů. Konkrétní populační řady, faktická country data a hodnoty ratingů patří k World Package; Official FAX World předvolby viz [FAX Master](FAX_MASTER_VISION.md), §5.

## 5.1 Populační historie

> Předvolby a sportovní pravidla FAX viz [FAX Master](FAX_MASTER_VISION.md), §5.1.

**[ROZHODNUTO]** Při generování hráče se používá populace jeho země v roce jeho narození, nikoliv populace v aktuálním roce simulace.

**[ROZHODNUTO]** Každá země má vlastní vlajku. Vlajka se používá u země a u souvisejících hráčských či soutěžních zobrazení ve Vieweru i Adminu. Přesný grafický styl a zacházení s historickými změnami vlajek se ještě mohou dořešit.

**[ROZHODNUTO PRO PRE-ALPHA v72]** Engine používá zadané populační řady z Package/Runu, nikoliv vlastní demografickou simulaci. Pokud přesný rok narození chybí, použije nejbližší dostupný rok a výslovně uvede zdrojový rok i náhradní použití. Chybějící rok není nula a nezakládá vymyšlený růst. Bez jakékoli použitelné populace dané země vyžaduje doplnění dat pouze operace, která populaci potřebuje. Při stejně vzdálených rocích není tímto rozhodnutím zvolen nový produktový tie-break; technické řešení musí být deterministické a dohledatelné.

## 5.2 Změny populačních dat

**[ROZHODNUTO]** Když admin upraví populaci nebo generační parametry, už existující vygenerovaní hráči se zpětně nemění.

Změna ovlivní pouze budoucí generování.

**[ROZHODNUTO V PRINCIPU]** Engine na nesoulad po takové změně výrazně upozorní. Přesné typy varování, jejich počet a možnost přepočtu se ještě doladí.

## 5.3 Country Model V1: sampling a conversion

**[ROZHODNUTO PRO PRVNÍ VERZI][RUN CONFIG]** Každá země má šest vzájemně významově odlišených ručně authorovaných ratingů na společné škále `1–10`, už pro pre-alpha s nejvýše jedním desetinným místem (krok `0,1`; například `7,4`):

1. `Squash Popularity` — pravděpodobnost či tendence, že člověk v dané zemi začne squash aktivně hrát; nejde o fanouškovskou sledovanost.
2. `Squash Access` — praktická možnost hrát pravidelně: dostupnost kurtů, geografická a cenová dostupnost, kluby a možnost trénovat.
3. `Development Quality` — jak efektivně země hráče rozpozná a rozvíjí: coaching, metodika, talent identification, junior pathway, tréninková centra, sport science a základní fungování federace.
4. `Competition Quality` — kvalita a dostupnost přiměřených soutěží a zápasových příležitostí, včetně možnosti potkávat kvalitní soupeře a získat mezinárodní zkušenost.
5. `Elite Support` — jak dobře země umožní elitnímu juniorovi přejít k profesionálnímu sportu: finance, cestování, zahraniční turnaje, fyzio, kondiční příprava, sportovní medicína a případná stipendia.
6. `Squash Tradition` — dlouhodobá kultura, know-how a kontinuita: bývalí hráči a trenéři, role models, historické kluby a generačně předávaná znalost cesty sportem.

**[ROZHODNUTO PRO PRE-ALPHA v74]** Nová škála nemění význam atributů ani sama o sobě nezaručuje realističtější výsledky. API, import/export, editory, validace a výpočty musí používat tutéž verzovanou interpretaci. Staré hodnoty `1–5` se nesmějí tiše interpretovat jako nové `1–10` ani hromadně přepsat v historických balíčcích či Run snapshotech. Konkrétní převod a normalizace musí být explicitní, testované a zachovat reprodukovatelnost starších simulací; kalibrace účinků zůstává otevřená.

**[ROZHODNUTO PRO PRE-ALPHA v77]** Chybějící rok každého ze šesti country ratingů se uvnitř dvou nejbližších známých časových bodů dopočítá lineární interpolací. Pro roky `y0 < y < y1` platí `v(y) = v0 + (v1 − v0) × (y − y0)/(y1 − y0)`. Například `1990: 4,0` a `2000: 6,0` dávají `1995: 5,0`. Mimo známý interval se použije nejbližší známá hodnota, bez extrapolovaného trendu. UI a provenance odliší explicitní vstup, interpolaci i jednostranný fallback a uvedou zdrojové roky/hodnoty. Ruční zadání v dopočítaném roce vytvoří nový explicitní kotvící bod. Rozhodnutí platí pro ratingy, nikoliv populační historii: populace nadále používá nejbližší dostupný rok podle 5.1. Autorské ratingy zůstávají `1–10` s nejvýše jedním desetinným místem; konkrétní numerická reprezentace a zaokrouhlení odvozeného mezivýsledku vyžadují explicitní verzovaný technický kontrakt, nikoliv tiché zaokrouhlení vstupu. Staré uložené snapshoty a replay se nepřepisují.

`Squash Tradition` může ostatní části pipeline mírně podporovat, ale v první verzi nesmí fungovat jako silný přímý bonus k hráčovým schopnostem nebo OVR. Přesné relativní váhy všech šesti ratingů zůstávají otevřené.

**[ROZHODNUTO PRO PRVNÍ VERZI]** `Competition Quality` není totéž co `Competitive Depth`. První je authorovaný popis soutěžních příležitostí země. Druhá musí být odvozena z hráčů a konkurence, kteří v daném čase skutečně existují v konkrétní branchi Runu; Egypt ani jiná země proto nedostane hloubku pouze ručně zadaným labelem.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Vedle ratingů zůstávají oddělená faktická data, nikoliv další ratingy: `Population Timeline`, `Area`, `Region`, `Travel Region`, `Timezone Area` (bez `Court Count` v pre-alpha). `Travel Region` a `Timezone Area` se řídí geografickým modelem kapitoly 5.5. **[POZDĚJI, MIMO PRE-ALPHA v74]** Konkrétní počet kurtů (`Court Count`) není pre-alpha vstupem, editovatelným polem ani požadovaným obsahem nových balíčků. Dostupnost se v pre-alpha vyjadřuje přímo ratingem `Squash Access`. Případné budoucí využití počtu kurtů k odvození či validaci dostupnosti vyžaduje pozdější návrh; starší uložený údaj může zůstat pouze pro kompatibilitu, bez simulačního účinku.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Engine z autoritativního stavu dopočítává hodnoty, které se nemají ručně ukládat jako další pevné country ratingy: minimálně `Effective Squash Pool`, `Competitive Depth`, `Talent Discovery Rate`, `Professional Conversion Rate` a `Current Country Strength`. Každá odvozená hodnota musí respektovat čas, branch a použitou verzi modelu.

**[ROZHODNUTO V PRINCIPU]** Země přímo neurčuje vrozenou distribuci talentu, potenciálový strop, technický či mentální bias ani národní `style_dna`. Vrozený talent je na úrovni jednotlivce globálně možný: i malá nebo systémově slabší země má nenulovou šanci na generační `L+` talent. Země ovlivňuje především sampling a conversion — kolik lidí začne hrát, zda jsou objeveni, jak se rozvinou, jakou získají soutěžní zkušenost a zda dostanou možnost přejít k profesionálům. Silná squashová země proto opakovaně vytváří více kvalitních hráčů díky hlubší pipeline, nikoliv genetickou nebo národní předurčeností.

Základní logická posloupnost první verze je:

`Population → Squash Popularity → Squash Access → Effective Squash Pool → náhodné vrozené talenty → Talent Discovery → Development Quality → Competition Quality → Elite Support → Professional Players`

`Squash Tradition` tuto pipeline pouze mírně moduluje. Velká populace sama o sobě nesmí automaticky vytvořit nejlepší hráče a velký aktivní pool zvyšuje počet příležitostí mimořádný talent nalézt, nikoliv talent každého jednotlivce.

**[ODLOŽENO]** Přesné váhy, vzorce, konverzní poměry, význam hodnot škály `1–10`, roční velikost světového poolu, kalibrace jednotlivých zemí, dynamické změny ratingů v průběhu historie a jejich zpětné vazby. Národní `style_dna` se nebude zavádět, dokud nebudou dostatečně zralé individuální atributy, styly a jejich simulační logika; případný budoucí návrh nesmí porušit výše rozhodnutou hranici vrozeného talentu.

**[ROZHODNUTO PRO PRE-ALPHA v70]** Talent Preview/Intake pro zvolený rok ukáže podle zemí očekávaný počet hráčů a rozdělení potenciálu/kvality, pravděpodobnosti a variabilitu. Skutečný ročník se může výrazně lišit; ani malá země nemá zaručeného jednoho hráče každý rok. Po dokončení generování ročníku se očekávání porovná se skutečností. Očekávání nesmí být pouze přejmenovaným známým výsledkem téhož seedu. Základ je populace roku narození a Country Model V1; šest ratingů ovlivňuje sampling a development/conversion, nikoliv národnostní vrozený potenciál. Přesné distribuce, rozsahy a vazba pomocných quality bands na Potential OVR se ladí empiricky nad fungujícím enginem; současné implementační váhy nejsou finální canon.

**[ROZHODNUTO PRO PRE-ALPHA v72]** Šest Country Model V1 ratingů se během simulace autonomně nemění podle úspěchů hráčů nebo jiných událostí. Použijí se zadané/importované a historicky účinné hodnoty, včetně explicitních Admin změn. Roční intake a skutečná country strength se přesto mění podle tehdejších dat, vývoje a reprodukovatelné náhodnosti. Automatický vývoj ratingů je pozdější rozsah; kalibrace sampling/development modelu zůstává otevřená.

## 5.4 CSV/XLSX import zemí a populace

**[ROZHODNUTO]** Hromadný import zemí a populačních dat přes CSV/XLSX je možný pouze u editovatelných lokálních Runů/balíčků.

**[ROZHODNUTO]** Import nelze použít k přímé změně vestavěných GitHub Runů nebo read-only World Packages.

**[ROZHODNUTO]** Každý import nejdříve zobrazí preview:

- plánované změny,
- nalezené chyby,
- varování a problematické řádky.

Data se skutečně zapíší až po výslovném potvrzení uživatele.

**[ROZHODNUTO]** Import se nejprve zpracuje v oddělené staging vrstvě a před potvrzením nesmí změnit Run ani balíček. Preview rozdělí řádky minimálně na platné, platné s varováním a chybné.

**[ROZHODNUTO]** Každá chyba ukáže:

- přesný řádek a sloupec,
- zadanou problematickou hodnotu,
- proč je neplatná,
- očekávaný formát, rozsah nebo vazbu,
- příklad správného zápisu,
- doporučený způsob opravy.

Hodnotu lze opravit přímo v preview a znovu validovat bez povinného nového nahrání souboru.

**[ROZHODNUTO]** Jednoznačné technické opravy může Admin nabídnout jednotlivě nebo hromadně. Oprava, která může změnit význam dat, se nikdy neprovede tiše a vyžaduje výslovné potvrzení.

**[ROZHODNUTO]** Hard errors standardní import blokují. Uživatel však může výslovně zvolit `Importovat pouze platné řádky`, pokud engine ověří, že přeskočení chybných řádků neporuší referenční vazby ani konzistenci výsledku. V opačném případě je částečný import zakázán a preview přesně vysvětlí proč.

**[ROZHODNUTO]** Potvrzený zápis je atomický: buď se zapíše celý schválený výsledek, nebo nic. Jedna potvrzená importní dávka tvoří jeden auditní záznam a jeden krok v Undo; odmítnuté či přeskočené řádky zůstávají v přehledu chyb.

**[ODLOŽENO]** Přesné mapování libovolně pojmenovaných sloupců, úplná sada doménových validačních pravidel a konkrétní vzhled importního editoru.

## 5.5 Zjednodušená geografie, cestování a časová pásma

**[ROZHODNUTO V PRINCIPU]** World Package může přiřadit země a jejich podporované vnitřní oblasti současně do dvou nezávislých geografických vrstev:

- `Travel Region` představuje hrubou fyzickou cestovní vzdálenost nebo náročnost přesunu,
- `Timezone Area` představuje posun biologického času a vstup pro jet lag.

Stejná dvojice míst proto může být fyzicky vzdálená bez velkého časového posunu nebo naopak překročit více Timezone Areas při odlišné cestovní topologii. Turnaj přebírá obě hodnoty z konkrétní hostitelské oblasti či venue, nikoliv nutně pouze ze země.

**[ROZHODNUTO PRO PRVNÍ ZJEDNODUŠENOU VERZI]** Fyzická vzdálenost se nepočítá v kilometrech. Pracuje se jen s hrubým počtem podporovaných přechodů mezi Travel Regions a Timezone Areas. Počet těchto oblastí není globální neměnná konstanta a může jej určit World Package.

**[ROZHODNUTO V PRINCIPU]** Timezone Areas tvoří kruh: první a poslední oblast spolu sousedí. Engine používá nejkratší podporovaný posun po kruhu a uchovává také směr cesty. Směr na východ a na západ nejsou biologicky totožné; v základním modelu může cesta na východ vytvářet vyšší jet-lag zátěž než stejně velký posun na západ.

**[ROZHODNUTO PRO PRVNÍ ZJEDNODUŠENOU VERZI]** Dokud se nesimuluje přesný pobyt a okamžik příjezdu hráče, jet lag se odvozuje z poslední známé turnajové či zápasové Timezone Area a časového odstupu do dalšího zápasu. Čím více weeků oba zápasy odděluje, tím menší je účinek a po dostatečně dlouhé mezeře se neuplatní. Pokud předchozí použitelná poloha není známá, hráč se považuje za aklimatizovaného. Přesný počet weeků, při kterém účinek zeslábne nebo zanikne, není rozhodnutý.

**[ROZHODNUTO PRO PRVNÍ ZJEDNODUŠENOU VERZI]** Každý proveditelný přesun mezi dvěma navazujícími turnajovými závazky automaticky dostane krátkodobou úroveň `Low / Medium / High Travel Load`. Určí ji hrubá vzdálenost podle podporovaných Travel Regions a abstraktní čas dostupný mezi posledním relevantním slotem předchozí akce a prvním slotem následující akce. Nejde o nový hráčský atribut ani o čtvrtý fyzický bar a první verze nesimuluje jednotlivé lety.

`Travel Load` dočasně:

- přidává obecnou `Fatigue`,
- omezuje recovery,
- snižuje počáteční naplnění tří fyzických stamina barů v následujícím zápase,
- postupně odeznívá odpočinkem,
- nikdy sám nemění trvalé hráčské atributy.

Fyzický `Travel Load` a biologický jet lag z Timezone Areas zůstávají významově oddělené vrstvy téhož přesunu. Přesné hodnoty, hranice úrovní, rychlost odeznívání a síla dopadu se musí kalibrovat později.

**[PROZATÍMNÍ]** Už první verze může každému hráči generovat dvě oddělené individuální predispozice:

- `Jet Lag Resistance` – odolnost vůči změně časových pásem a rychlost aklimatizace,
- `Travel Resilience` – odolnost vůči fyzické cestovní zátěži.

Nejde o jednu společnou vlastnost a vysoká hodnota nemá zaručit bezchybnou reakci při každém přesunu. Přesná veřejnost hodnot, náhodnost a vztah k formě, únavě a recovery se rozhodnou později.

**[ODLOŽENO]** Přesné vzorce a prahy `Travel Load`, křivky odeznívání, směrové koeficienty, síť a sousednost Travel Regions, přesná síla vlivu na Fatigue, recovery a počáteční stamina i případný detailní model letů, tras, příjezdů, víz a postupné aklimatizace.

**[VÝSLOVNĚ PŘESKOČENO]** Hráčův `Origin Area`, `Home Base`, přesné současné místo pobytu, návraty domů, více základen a rozhodovací AI pobytu se nyní nezavádějí. Případný pozdější model nesmí být zpětně vydáván za již rozhodnutou součást první verze.

**[PROZATÍMNÍ]** Dokud neexistuje spolehlivý model bydliště, tréninkové základny, místa utkání a publika, první verze nemá přidávat automatický domácí bonus pouze podle shody národnosti hráče a hostitelské země. Pozdější domácí efekt může podle konkrétního hráče pomáhat i škodit, ale nyní nebyl rozhodnut.

---

# 6. Čas, sezony a aktuální bod historie

**Rozsah kapitoly:** časový model, historický Viewer a pořadí událostí jsou funkčnost enginu. Délka roku/sezony, posun a rozsah jsou Run config podle 3.2; pevná délka uvnitř rozehraného Runu je invariant. Původní univerzální rámec 50 × 61 výslovně nahrazuje v82.

## 6.1 Časová identita

**[ROZHODNUTO PRO PRE-ALPHA]** Čas se nadále vyjadřuje rokem a týdnem; přesná civilní data ani jednotlivé kalendářní dny tímto nevznikají. `Year Week` i `Season Week` mají rozsah `1–W` podle kalendáře konkrétního Runu.

**[TECHNICKÝ DŮSLEDEK ROZHODNUTÉHO PŘEVODU]** Pro sezonu začínající v roce `Y`, Season Week `s` a nastavený počátek `O` platí: `k = O − 1 + s − 1`, `year = Y + floor(k / W)`, `year_week = 1 + (k mod W)`. Inverzní převod i absolutní týdenní vzdálenost používají tentýž kalendář; nelze je počítat různými globálními konstantami. Nejde o novou simulační náhodnost.

> Předvolby a sportovní pravidla FAX viz [FAX Master](FAX_MASTER_VISION.md), §6.1.

**[ROZHODNUTO]** Narození hráče se ukládá jako `birth_year` a `birth_year_week`, platné podle příslušného kalendáře. Sezona a Season Week se dopočítávají z těchto údajů a nastavení Runu. Přesné datum narození neexistuje. Import identity z jiného kalendáře nesmí potichu změnit datum/pořadí narození ani věk; potřebná transformace musí být viditelná v náhledu a výslovně potvrzená, nebo je postižená položka nekompatibilní.

## 6.2 Dokončený týden

**[ROZHODNUTO]** Historický Viewer stav lze zvolit pro kterýkoliv dokončený a vygenerovaný week.

**[ROZHODNUTO]** Viewer však zároveň ukazuje i právě probíhající aktuální week. V něm zobrazí všechny dokončené a uložené zápasy, kola, turnaje a další již platná data. Nedokončené části jsou označené jako probíhající nebo čekající.

**[ROZHODNUTO]** Budoucí dosud nezahájený week nelze otevřít jako Viewer stav.

**[ROZHODNUTO]** Stav týdne se zobrazuje po jeho dokončení a před začátkem dalšího týdne. Zahrnuje všechny výsledky, rankingy, statistiky a záznamy vzniklé do konce tohoto týdne včetně.

**[ROZHODNUTO]** I week bez jediného naplánovaného turnaje nebo zápasu se musí normálně zpracovat a dokončit. Proběhne zejména stárnutí podle `birth_year_week`, příchod nových prospectů při dosažení generačního věku (§9.2), vývoj hráčů a vytvoření dalšího oficiálního rankingového snapshotu, i když se jeho pořadí a body nezmění.

## 6.3 Viewer time machine

**[ROZHODNUTO]** Ve Vieweru se lze přepnout na libovolný dokončený a vygenerovaný week.

Celý Viewer se potom chová, jako by právě nastal konec vybraného týdne:

- ukáže pouze výsledky a informace známé do tohoto bodu,
- ranking, statistiky, H2H a profily odpovídají tomuto bodu,
- pozdější výsledky se nezobrazí,
- ani data již vygenerovaná několik let dopředu nesmějí uniknout do staršího pohledu.

**[ROZHODNUTO]** Budoucí výsledky vůči vybranému weeku nejsou ve Vieweru viditelné.

**[ROZHODNUTO]** Při běžném otevření Vieweru se automaticky zobrazí nejnovější uložený bod `Viewer Branch` vybraného Runu. Historický week se volí ručně.

**[ROZHODNUTO V PRINCIPU]** Viewer smí v historickém weeku zobrazit pouze tehdy už veřejně oznámené budoucí Tournament Editions a jejich poslední veřejně známé údaje podle kapitoly 13.9. Interní plán, neoznámené změny, budoucí výsledky ani data odvozená z pozdějšího stavu se nesmějí prozradit. **[ODLOŽENO]** Přesný layout a rozsah veřejných detailů budoucího turnaje.

## 6.4 Zobrazení současného časového bodu

**[ROZHODNUTO]** Vedle globální volby Runu a přepínače Viewer/Admin je na každé stránce s aktivním Runem jeden společný ovladač pro výběr prohlížené sezony a weeku. Nejde o dvě nesouvisející globální volby. Jeho kompaktní popisek respektuje níže zvolený roční, sezonní nebo kombinovaný formát zobrazení. Globální stránky bez Runu tento ovladač nemají.

**[ROZHODNUTO]** Změna globální sezony/weeku pouze mění prohlížený časový kontext. Sama nikdy neposune, nevrátí, nepřepočítá ani jinak nezmění skutečný stav simulace.

**[ROZHODNUTO V PRINCIPU]** Po otevření ovladač nabídne výběr sezony a Weeků 1–W podle kalendáře Runu, označí skutečný aktuální bod simulace a významové stavy dostupných weeků. Viewer dovolí pouze časové body, které smí podle kapitol 6.2 a 6.3 skutečně zobrazit; Admin může stejným ovladačem přejít také do podporovaného budoucího weeku kvůli plánování, aniž by jej vydával za již simulovanou současnost. Přesný grafický layout panelu se ještě může změnit.

**[ROZHODNUTO]** Pod kompaktním season/week ovladačem je přímo viditelný stav jeho vztahu k současnému bodu:

- Viewer používá `PRESENT` pro nejnovější dostupný stav `Viewer Branch` a `PAST` pro starší zvolený week,
- Admin používá `PRESENT` pro současný bod aktivní branche, `PAST` pro její starší stav a `FUTURE` pro podporovaný budoucí plánovací week.

Kliknutí na `PAST` ve Vieweru nebo na `PAST` či `FUTURE` v Adminu okamžitě vrátí pouze prohlížený kontext do `PRESENT`. Samo nikdy neposune, nevrátí ani jinak nezmění simulaci.

**[ROZHODNUTO]** Globální Viewer ovladač současnosti umožňuje přepínat tři způsoby zobrazení téhož časového bodu:

- `Roční` – například `Year 2001 · Week 1`,
- `Sezonní` – například `Season 2000/01 · Week 26`,
- `Obojí` – současně zobrazí Year Week i Season Week.

Přepnutí režimu nijak nemění vybraný historický bod ani data; mění pouze jeho formát zobrazení.

**[ROZHODNUTO]** Výchozí režim je `Roční`. Uživatelova zvolená varianta se ukládá jako globální zobrazovací preference.

**[ROZHODNUTO PRO PRE-ALPHA v82 — ADMIN]** Hlavní časový údaj je sezona + Season Week, vedle/pod ním je méně výrazný kalendářní rok + Year Week. Pokud jsou údaje totožné, není třeba je duplikovat. Kalendář/plánování nabízí sezonní a roční pohled na tentýž termín. Příklad Earth `W=52, O=35`: **Sezona 2000/2001 · týden 19**, doplňkově **Rok 2001 · týden 1**. Toto upřesňuje výchozí pre-alpha Admin zobrazení; samostatná dřívější preference Roční/Sezonní/Obojí budoucího Vieweru se neruší.

## 6.5 Week Transition

**[ROZHODNUTO PRO PRVNÍ VERZI]** Přechod z právě dokončeného weeku do následujícího weeku tvoří samostatný automatický `Week Transition`. Nejde o běžný interní Simulation Slot a nezapočítává se do jejich počtu.

**[ROZHODNUTO PRO PRVNÍ VERZI][ENGINE INVARIANT]** Celý Week Transition je atomický: nejprve vznikne staging výsledek všech kroků, potom proběhne validace a teprve úspěšný celek se jedním commitem stane stavem nového weeku. Chyba v pozdějším kroku nesmí ponechat napůl zapsaný development, recovery, narozeniny, body ani ranking.

Při přechodu například `Week 20 → Week 21` platí toto úplné hlavní pořadí:

1. `Preflight & Staging` ověří uzavření Weeku 20, prerequisites a připraví izolovaný kandidátní stav.
2. `Weekly Player Development Update` zpracuje celý dokončený Week 20 podle policy platné pro Week 20. Použije jeho konečnou Form ještě před týdenním návratem k normálu.
3. `Between-Week State Update` podle policy dokončeného Weeku provede zejména návrat Form, případný decay Match Sharpness, recovery Fatigue a průběžné hojení zdravotních stavů; nic z toho se neresetuje.
4. Aktivují se konfigurace a policy účinné od Weeku 21.
5. Proběhnou narozeniny, vznik nových prospectů při dosažení generačního věku (§9.2) a ostatní podporované lifecycle změny při otevření Weeku 21.
6. Atomicky se vyhodnotí expirace starých výsledků, aktivace nově splatných výsledků, účinné disciplinární zásahy a pozdější korekční události.
7. Z autoritativních vstupů se právě jednou přepočítá `Official Ranking – Week 21` (v FAX Official MSA Ranking) podle rankingové policy účinné ve Weeku 21.
8. Vzniknou veřejné události a počáteční veřejný stav Weeku 21.
9. Celý staging stav projde závěrečnou validací a buď se atomicky commitne, nebo se nezapíše nic.

Veřejné události z kroku 8 se publikují až spolu s úspěšným commitem kroku 9; neúspěšný transition nesmí do Vieweru ani World Event Logu propustit kandidátní nový-week stav.

Do Week Transitionu patří také jediné týdenní vyhodnocení Financial Levelu. Jeho přesné umístění mezi kompatibilními podkroky ještě není rozhodnuté; nesmí však porušit výše uzavřené kauzální pořadí ani způsobit více nezávislých přepočtů v jednom weeku.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Weekly Player Development Update vyhodnotí u všech evidovaných hráčů podporované měnitelné sportovní hodnoty. Vyhodnocení neznamená povinnou číselnou změnu každého atributu: schopnost se může zlepšit, zhoršit nebo zůstat stejná. Model může zohlednit zejména věk, potenciál, predispozice, abstraktní trénink a přípravu, zápasové vytížení, zdraví, dosavadní vývoj a náhodnost.

**[ROZHODNUTO PRO PRVNÍ VERZI][ENGINE INVARIANT]** Transition `Week 20 → Week 21` smí development vypočítat pouze z informací a událostí známých nejpozději do konce Weeku 20. Nové hodnoty začnou platit otevřením Weeku 21 a všechny jeho první současné události je čtou ze stejného počátečního stavu. Budoucí naplánované události Weeku 21 nesmějí zpětně ovlivnit tento výpočet.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Nová development policy účinná od Weeku 21 neovlivní vývoj za Week 20; poprvé řídí development událostí Weeku 21, jehož výsledek se projeví při otevření Weeku 22. Naproti tomu nová rankingová policy účinná od Weeku 21 se použije už pro Official Ranking Weeku 21. Dříve získaný turnajový výsledek si zachovává bodovou hodnotu podle pravidel svého vzniku, dokud výslovné pravidlo neříká jinak.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Před vytvořením každého Official Rankingu se ranking povinně znovu vypočítá z autoritativních výsledků, jejich platnosti, disciplinárních a korekčních událostí a právě účinné Ranking Policy. Rozpor mezi takto vypočteným výsledkem a kandidátním snapshotem je červená chyba a zablokuje celý atomický Week Transition; rankingový snapshot ani vypočtené body nelze ručně přepsat jako primární data.

Aktuální forma, únava, zdraví a další krátkodobé stavy se mohou měnit také uvnitř weeku podle zápasů a jiných událostí. Week Transition je automaticky nevynuluje; pouze na ně aplikuje podporovaný týdenní recovery či další časový vývoj. **[ODLOŽENO]** Development a recovery matematika, přesné pořadí navzájem nezávislých podkroků uvnitř výše uzavřených vrstev a úplný katalog dalších týdenních změn. Hlavní devítikrokové pořadí už otevřené není.

## 6.6 Globální časová osa a Simulation Slots

**[ROZHODNUTO PRO PRVNÍ VERZI]** Week není jeden nedělitelný okamžik. Uvnitř obsahuje chronologicky uspořádanou, pro celý svět a aktivní branch společnou časovou osu `Simulation Slots`. Počet slotů není pevný; vznikne jich tolik, kolik daný week potřebuje podle svého skutečného obsahu a návazností.

`Simulation Slot` je časová jednotka a nesmí se plést s fyzickým slotem hráče v turnajovém pavouku, Q slotem ani idealizovaným seed slotem z kapitoly 15.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Jeden slot může obsahovat více logicky současných událostí z různých turnajů a částí světa. Všechny současné události vycházejí ze stejného zmrazeného vstupního snapshotu na začátku slotu. Výsledek jedné proto nesmí změnit vstupy jiné události téhož slotu a technické pořadí jejich výpočtu nesmí nikoho zvýhodnit.

Jednotlivé události mají návaznosti a prerequisites. Los musí předcházet svým zápasům, feeder zápasy příslušnému dalšímu kolu, kvalifikace potřebné části Main Draw a dokončení turnaje jeho navazujícím operacím. Engine podle těchto vazeb sestaví platné pořadí; přesný scheduler a katalog všech typů závislostí zůstávají otevřené.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Do následujícího slotu nelze postoupit, dokud nejsou všechny povinné události současného slotu vyřešené. Vyřešení nemusí znamenat odehrání: příslušná událost může mít také platný konečný stav typu W/O, zrušení nebo přesunutí. Nesmí však zůstat bez výsledného technického stavu.

**[ROZHODNUTO PRO PRVNÍ VERZI][ENGINE INVARIANT]** Atomickou jednotkou uvnitř slotu není automaticky celý slot, ale jedna nezávislá událost nebo jedna kauzálně či konfliktně propojená skupina událostí. Nezávislou dokončenou skupinu lze platně uložit a po uložení zobrazit ve Vieweru, aniž by technická chyba jiné skupiny její výsledek zrušila. Nevyřešené skupiny téhož slotu však stále používají původní společný `slot-start snapshot`; dříve uložený souběžný výsledek nesmí potichu změnit jejich vstupy.

Každá taková skupina používá stejnou šestivrstvou procesní kostru: načíst zmrazené slotové vstupy → vypočítat kandidátní výsledky do stagingu bez autoritativního zápisu → uvnitř skupiny společně vyřešit konflikty → zvalidovat celý její batch → atomicky jej commitnout → zveřejnit pouze výstupy, které už smějí z tohoto commitu vzniknout. Pozdější rozdělení atomické hranice na skupiny tedy neruší dříve potvrzenou procesní kostru; pouze ji nevztahuje bezdůvodně na celý globální slot.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI][ENGINE INVARIANT]** Celý globální Simulation Slot používá toto jednotné hlavní pořadí:

1. `Slot-Start Activation` aktivuje pouze změny, které už mají být účinné na začátku slotu; událost, jejíž výsledek má ovlivnit jiné rozhodnutí, musí být účinná před jeho snapshotem nebo ležet v předchozím slotu.
2. `Freeze Slot-Start Snapshot` ověří prerequisites, sestaví množinu právě splatných událostí a zmrazí jejich společný autoritativní vstup.
3. `Calculate to Staging` vypočítá všechny události a kandidátní změny bez přímého zápisu do autoritativní historie.
4. `Resolve Conflicts` společně vyřeší každou kauzálně či konfliktně propojenou skupinu; nezávislé skupiny se navzájem neovlivní.
5. `Validate and Commit` zvaliduje celý batch každé skupiny a atomicky jej uloží, nebo z něj neuloží nic; hotové nezávislé skupiny se kvůli chybě jiné skupiny nevracejí.
6. `Publish Committed Outputs` zveřejní pouze data odvozená z úspěšného commitu, například výsledek zápasu, H2H, entry list nebo World Event; kandidátní staging data se nikdy nezveřejní.
7. `Close Slot` dovolí vytvořit snapshot následujícího slotu až poté, co všechny povinné události současného slotu mají platný terminální stav.

Toto pořadí je testovatelný kontrakt první pre-alpha verze, nikoliv zákaz jeho pozdějšího vědomého zlepšení podle výsledků skutečné simulace. Neurčuje pevný katalog obsahu každého slotu: scheduler stále volí splatné události podle jejich času a závislostí. Příklad: všichni hráči nejprve ze společného snapshotu provedou entry rozhodnutí, celý konfliktní entry batch se vyřeší a uloží a teprve potom se zveřejní nový entry list. Los, který tento list používá jako vstup, patří až do navazujícího slotu.

Události sdílející rozhodný zdroj nebo vzájemný konflikt tvoří jeden atomický batch. Příklad: všechna současná entry rozhodnutí měnící tentýž field se zvalidují a publikují společně, zatímco deset navzájem nezávislých zápasů může být dokončeno a uloženo po jednotlivých zápasech.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Po dokončení skupiny se mohou ihned aktualizovat pouze výstupy závislé výhradně na ní, například výsledek zápasu a H2H. Agregát vyžadující úplný relevantní batch čeká na jeho uzavření. Známý feeder se do navazujícího zápasu doplní okamžitě; neznámá strana zůstane placeholderem. Navazující zápas se nesmí spustit, dokud nemá všechny prerequisites a není uzavřen předchozí globální slot.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Retry neúspěšné skupiny se stejnými vstupy a stejnou verzí modelu zachová její seed i kandidátní výsledek. Nový náhodný průběh smí vzniknout až po relevantní změně vstupu nebo výslovné akci `Resimulate`; dokončené nezávislé skupiny se při retry znovu nehází.

Globální model první verze nepředstírá přesné hodiny. `Simulation Slot` je jediná autoritativní časová osa celé aktivní branche. Procesní okna ani turnajové `Match Day Slots` nejsou dalšími hodinami: pouze popisují význam nebo seskupení konkrétních globálních slotů.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Procesní okno nabývá účinnosti na hranici konkrétního globálního slotu. Například `Draw Freeze` nezačne neurčitě „během weeku“, ale od určeného `Simulation Slotu`; všechny následující operace už čtou zmrazený stav.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Turnajový `Match Day Slot` z kapitoly 13.4 představuje hrací den bez přesných hodin a mapuje se na jeden nebo více po sobě jdoucích globálních Simulation Slots. Uložené pořadí zápasů jednoho dne vytváří chronologické závislosti. Pozdější zápas stejného hráče musí být v pozdějším globálním slotu, aby četl únavu, zdraví a ostatní následky dřívějšího zápasu. Následující Match Day Slot smí začít teprve po terminálním vyřešení všech předchozích zápasů, které jeho obsah skutečně potřebuje.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Scheduler skládá společnou globální osu topologicky podle časových a kauzálních závislostí. Nezávislé události z různých turnajů mohou sdílet jeden Simulation Slot; závislá událost musí ležet později. Příklad: globální slot `14` aktivuje Draw Freeze, sloty `15–17` mohou nést postupné pondělní zápasy turnajů A a B a slot `18` otevře jejich úterní Match Day Slot, pokud jsou jeho prerequisites splněné. Přesný optimalizační algoritmus scheduleru zůstává technickým detailem, ale jedna globální osa a dependency pravidla už otevřené nejsou.

## 6.7 Vnitřní procesní okna weeku

**[ROZHODNUTO PRO PRVNÍ VERZI]** Některé Simulation Slots nebo jejich skupiny mohou plnit roli interních procesních oken, aniž by se celý engine musel standardně dělit na jednotlivé kalendářní dny. V jednotlivých oknech mohou například nastávat přihlášení, odhlášení a další změny dostupnosti hráčů. Pro každý Qualification a Main Draw samostatně platí:

- dřívější okna před `Redraw Cutoff` dovolují úplné přelosování dotčeného losu,
- předposlední okno začíná `Redraw Cutoff` a používá případný seed cascade,
- poslední okno začíná `Draw Freeze` a dovoluje už jen přímé doplnění konkrétního fyzického slotu.

`Main Entry Window` a `Qualification Entry Window` z kapitoly 15 jsou vícerozsažné přihlašovací fáze měřené ve weecích. Nejsou totožné s jedním interním procesním oknem; uvnitř každého jejich weeku může proběhnout několik menších příležitostí k rozhodnutím hráčů.

**[ROZHODNUTO PRO PRVNÍ VERZI]** V každém skutečně nakonfigurovaném entry decision slotu smí hráčská AI znovu vyhodnotit a změnit své dosavadní přihlášky podle kapitoly 15.1. Toto rozhoduje chování existujícího slotu, nikoliv jejich pevný počet. Každé procesní okno se mapuje na hranici konkrétního globálního Simulation Slotu podle kapitoly 6.6.

**[ODLOŽENO]** Celkový počet, přesné názvy a délka časných procesních oken, pravděpodobnosti jejich událostí, výchozí rozložení a optimalizační detaily jejich skládání s více souběžnými turnaji. Dřívější dialog žádný pevný počet neuzavřel; zejména minimum sedmi oken není rozhodnuté pravidlo. Funkce předposledního a posledního okna i jejich vztah k jediné globální slotové ose již otevřené nejsou.

## 6.8 Season Transition

**[ROZHODNUTO PRO PRVNÍ VERZI]** Přechod z posledního `Season Weeku W` do `Season Weeku 1` následující sezony používá `Season Transition`. Nejde o druhé nezávislé hodiny ani o běžný Simulation Slot, ale o speciální sezonní rozšíření standardního Week Transitionu. Provede všechny běžné týdenní operace a navíc kontrolovaně uzavře starou a otevře novou sezonu.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Season Transition lze dokončit pouze tehdy, když všechny povinné události uzavírané sezony a jejich závislosti mají platný konečný stav. Nevyřešené finále, chybějící technické ukončení nebo jiný skutečný prerequisite vyvolá červený operation-scoped problém, který přesně označí blokující objekt a zastaví pouze přechod do nové sezony. Turnaj ani jinou povinnou událost nelze jen přeskočit.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Jedna Tournament Edition nesmí překročit hranici `Season Week W → Season Week 1`. Plán, který by ji překračoval, je okamžitě červeně neplatný a nelze jej potvrdit ani uložit. Pokročilejší podpora přeshraničních Editions je mimo první verzi.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Při otevření nové sezony se atomicky aktivují všechny časově verzované policy, kategorie, formáty a další změny naplánované s účinností od této sezony. Dokončená sezona zůstává navždy vyhodnocená podle tehdy platných pravidel; pozdější aktivace ji potichu nepřepočítá. Zpětná vědomá změna používá obecný history/branch workflow z kapitoly 7.

**[ROZHODNUTO]** Součástí přípravy nové sezony je předvyplnění bodové tabulky každé pokračující kategorie efektivní tabulkou bezprostředně předchozí sezony. Jde o upravitelný výchozí stav nové sezony, nikoliv zpětnou změnu staré tabulky; podrobnosti jsou v kapitole 14.1.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Na sezonní hranici neexistuje univerzální reset světa nebo hráčů. Vynulují či znovu inicializují se pouze hodnoty výslovně definované jako season-scoped, například příslušná sezonní Race nebo sezonní čítače. Rankingové výsledky a jejich platnost, atributy, forma, únava, zdraví, lifecycle hráčů, rivality a ostatní kontinuální stavy se přenesou dál a případně se změní pouze svými běžnými časovými pravidly.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Konečné season-scoped statistiky se před resetem zmrazí do sezonního souhrnu; kariérní statistiky pokračují bez resetu. Stejně tak disciplinární postih trvající ještě `X` weeků pokračuje přes sezonní hranici podle zbývající doby a nezačíná znovu ani nezaniká pouze změnou sezony.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Úspěšné uzavření vytvoří lehký `Season Closure Marker`, nikoliv další úplnou kopii světa. Marker označí dokončenou sezonu, branch a její konečný uložený bod, přímo odkazuje na samostatný `Season Closing Ranking` z kapitoly 18.5.1 a uchovává verze pravidel použité při uzavření. Výsledky, statistiky, hráčské stavy a ostatní obsah se nadále čtou z již existující autoritativní historie.

**[ROZHODNUTO PRO PRVNÍ VERZI][ENGINE INVARIANT]** Season Transition je jeden atomický staging proces v tomto hlavním pořadí:

1. ověřit úplnost posledního Season Weeku W a zákaz Edition překračující sezonní hranici,
2. podle odcházejících pravidel vytvořit `Season Closing Ranking` zahrnující i výsledky dokončené v posledním Weeku W,
3. zmrazit season-scoped statistiky do sezonního souhrnu a vytvořit `Season Closure Marker`,
4. provést development za dokončený poslední Week W a navazující Between-Week State Update podle odcházejících pravidel,
5. aktivovat pravidla nové sezony a vynulovat nebo znovu inicializovat pouze výslovně season-scoped hodnoty,
6. provést narozeniny, lifecycle a vznik prospectů při otevření Weeku 1,
7. vytvořit `Official Ranking – Week 1` (v FAX Official MSA Ranking) podle nové Ranking Policy,
8. vytvořit veřejné události a počáteční stav nové sezony,
9. celý kandidátní stav zvalidovat a atomicky commitnout; při chybě se nezapíše žádná jeho část.

U právě nastavené poslední sezony Runu se po kroku 3 Run uzavře jako `Completed`: kroky 4–8 určené k otevření dalšího weeku se neprovedou a nevytváří se další sezona, její Week 1 ani nový Official Ranking. Krok 9 pouze zvaliduje a atomicky uloží toto konečné uzavření.

Season Transition nevyžaduje kompletně ručně připravený kalendář všech budoucích sezon. Validuje uzavíranou sezonu a právě otevíraný rozsah podle skutečných operation-scoped prerequisites; neúplná vzdálená budoucnost nesmí bezdůvodně blokovat přechod. Materializaci plánů a Tournament Editions nové sezony popisuje kapitola 13.3.

**[ODLOŽENO]** Datové schéma Closure Markeru, podrobný katalog season-scoped hodnot, přesné pořadí navzájem nezávislých podkroků uvnitř výše uzavřených vrstev a konečný Season Transition UX. Hlavní devítikrokové pořadí už otevřené není.

---

## 6.9 Věk, dlouhodobý vývoj a jednotky pravidel — v82

**[ROZHODNUTO PRO PRE-ALPHA]** Jeden týden znamená pro stárnutí a dlouhodobou vývojovou křivku `1/W` roku. Earth 52 týdnů i FAX 61 týdnů představuje jeden rok věku. Samotný větší počet týdenních update příležitostí nesmí z FAX osmnáctiletého hráče udělat vývojový ekvivalent Earth dvaadvacetiletého.

**[ROZHODNUTO]** Základ vývoje podle věku je společný; individuální potenciál, časné/pozdní dospívání a skutečné životní podmínky mohou vytvářet odlišnosti. Roční složka abstraktního tréninku se nesmí nechtěně násobit počtem update kroků. Použije se historicky verzovaný model s korektními jednotkami, nikoliv plošné dělení všech změn číslem W. Zápasová zátěž, akutní únava a pravidlo výslovně určené v týdnech nejsou automaticky roční koeficienty. Stejné roční podmínky neznamenají povinnost identických náhodných cest nebo identických atributů všech stejně starých hráčů.

**[ROZHODNUTO — VÝCHOZÍ PRAVIDLA]** Platnost rankingových bodů je jeden rok daného Runu, tedy W týdnů, s již existujícím výslovným turnajovým override a historickou evidencí. Výchozí lhůty přihlášek a délky disciplinárních trestů v týdnech zůstávají stejné napříč kalendáři, pokud konkrétní policy neurčuje jinak. Přidělení bodů a okamžik jejich první publikace se nemění. PR a jiné zvláštní policy nejsou tímto plošně přepsané: rozlišit roční jednotku a explicitní počet týdnů.

**[ODLOŽENO / K TESTOVÁNÍ]** Přesné vývojové křivky, koeficienty, statistická kalibrace a podrobné plánování tréninků/deloadů pro využití delšího kalendáře. Dosavadní abstraktní trénink ani existující zdravotní/recovery mechanismy se tím neruší. Kalendář nemůže přidávat vrozenou národní DNA ani obcházet individuální potenciál.

## 6.10 Prodloužení Runu, branche a cíle simulace — v82

**[ROZHODNUTO PRO PRE-ALPHA]** Výslovné prodloužení přidá možnost dalších sezon všem branchím stejného Runu. Nemění jejich současný bod, minulost ani pevný kalendář. Samo nevytváří budoucí hráče, výsledky ani plně materializované Tournament Editions; plánování nadále používá dosavadní lazy Inherited Plans.

**[ROZHODNUTO]** Běžící a pozastavené úlohy zachovají svůj původně potvrzený cíl i tehdy, pokud jej uživatel zadal jako tehdejší konec Runu. Změna cíle je samostatná již podporovaná výslovná akce. Terminální úloha zůstává terminální, nesmí se znovu otevřít ani automaticky spustit; pokračování po jejím cíli použije nový příkaz. Neterminální pozastavená úloha se obnovuje pouze svým existujícím explicitním workflow.

**[TECHNICKÁ BEZPEČNOST A AKCEPTACE]** Prodloužení je validovaný auditovaný zásah do Run metadat, chrání read-only zdroje, používá přesnou očekávanou verzi a nesmí závodit se zápisem simulace. Staré Saved Revisions, Closure Markers, rankingy, příkazy, jejich fingerprinty a tehdejší rozsah zůstanou neměnné. Prodloužení Completed Runu dovolí explicitní otevření nové sezony; návazné boundary kroky se provedou právě jednou bez opakované uzávěrky, duplicitních bodů, vývoje nebo recovery. Přesná implementace a schéma jsou technická práce, nikoliv hotový důkaz této schopnosti. Změna metadat neznamená implicitní sportovní Save nebo pokračování workeru.

## 6.11 Balíčky a konfliktní kalendáře — v82

**[ROZHODNUTO PRO PRE-ALPHA]** Balíček poskytuje výchozí kalendář/předvolbu pro nový Run. Po zkopírování zůstává nezávislý Run snapshot s provenance, nikoliv živé propojení. Pozdější použití Earth balíčku v rozehraném FAX Runu nepřepne kalendář na 52.

**[ROZHODNUTO]** Při importu se před potvrzením zobrazí konfliktní termíny a návaznosti. Například FAX turnaj ve Weeku 58 nemá přímý slot v Earth roce s 52 týdny. Admin vybere platný nový termín nebo postiženou položku vynechá; závislosti přihlášek/kvalifikace se znovu validují. Ostatní nezávislé vybrané položky lze převzít podle již rozhodnutého partial importu. Žádný skrytý modulo převod, oříznutí nebo poměrové roztažení celého kalendáře. Nevyřešené konflikty blokují pouze dotčenou operaci/skupinu; provázaný batch zachová atomicitu. Přesný původní → nový náhled a výslovný souhlas zůstávají povinné.

## 6.12 Kompatibilita starých Runů a implementační hranice — v82

**[ROZHODNUTO / DŮSLEDEK HISTORICKÉ INTEGRITY]** Stávající Runy zachovají původní časový význam; dosavadní schéma používá 61 týdnů, FAX posun 37 a historicky uložený rozsah. Jejich načtení nesmí používat nové Earth defaulty ani přepsat původní data, revize či replay. Chybějící legacy metadata se interpretují explicitní verzovanou kompatibilní cestou, nikoliv tichým doplněním podle aktuálního balíčku. Chybná již přítomná metadata se nevydávají za chybějící.

**[IMPLEMENTAČNÍ POŽADAVEK]** Prověřit časové výpočty v domain, persistence, Run bootstrapu/revizích, birth/age/generation/development, ročních podkladech zemí, termínech/entries, rankingových expiracích, přechodech, cílech Full Simulation, historii, importech a UI. Rok ročních world dat se bere z mapovaného Year, ne prostým přičtením season_index k 2000. Beze změny zůstává interpolation/fallback politika ratingů a populace. Zakázaná je pouhá globální náhrada čísla 61 nebo zpřístupnění nefunkčního 52týdenního přepínače.

**[OTEVŘENO — TECHNICKÉ/KALIBRAČNÍ]** Přesné schéma/verze migrace, reprezentace časových jednotek a efektivní modelové koeficienty se vyřeší implementací a testy. Univerzální minimum/maximum nad rámec validních kladných hodnot nebylo produktově určeno; nepřebírat limit 50 nebo 61 jako údajně rozhodnutou horní hranici. Backend musí bezpečně validovat podporovaný rozsah bez falešného příslibu nekonečné simulace.

# 7. Branch a checkpoint model

## 7.1 Branch

**[ROZHODNUTO]** Branch je samostatná časová linie uvnitř Runu.

**[ROZHODNUTO][ENGINE INVARIANT]** Od bodu odvětvení může mít každá branch vlastní časově platný stav prakticky všech simulovaných dat: kalendář a Tournament Editions, účastníky a losy, výsledky, rankingy a statistiky, stav hráčů včetně atributů, formy, únavy a zdraví i pozdější změny pravidel a konfigurace. Kvůli alternativnímu kalendáři, atributům hráče nebo jinému vývoji světa není nutné zakládat nový Run.

**[ROZHODNUTO][ENGINE INVARIANT]** Branche téhož Runu sdílejí `run_id`, ale každá má vlastní `branch_id`. Společná minulost před bodem odvětvení se fyzicky ukládá pouze jednou a branch uchovává vlastní rozdíly od společného základu. Tentýž hráč si napříč branchemi zachovává `player_id`, zatímco jeho časově proměnlivý stav je verzovaný podle branche a weeku.

**[ROZHODNUTO]** Všechny běžné branche jsou z hlediska historie a další simulace rovnocenné. Označení, kterou z nich ukazuje Viewer, neznamená vyšší sportovní, simulační ani technickou důležitost.

**[PROZATÍMNÍ]** Počet branchí pravděpodobně nebude omezen.

**[ROZHODNUTO]** Názvy branchí musí být v rámci jednoho Runu jedinečné.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Počáteční branch se automaticky pojmenuje `Timeline 1`. Při vytvoření každé další běžné branche engine předvyplní první právě nepoužitý název řady `Timeline N` v daném Runu. Uživatel může tento návrh před vytvořením nahradit vlastním jedinečným názvem; pokud jej nenahradí, uloží se nabídnutý název. Přesná pravidla porovnávání velikosti písmen a pozdější UX přejmenování nejsou tímto rozhodnutím určena.

**[ROZHODNUTO]** Popis branche je volitelný.

## 7.2 Viewer Branch

**[ROZHODNUTO]** Každý Run musí mít neustále právě jednu `Viewer Branch`.

Při atomickém založení Runu se jeho jediná počáteční branch rovnou nastaví jako `Viewer Branch` a ukazuje na první `Saved Revision` podle kapitoly 3.3. Pozdější změna tohoto označení se řídí běžným Draft/Save workflow níže.

**[ROZHODNUTO]** `Viewer Branch` pouze určuje, kterou uloženou časovou linii daného Runu zobrazuje read-only Viewer. Není to `Official Branch`, vítězná větev ani větev s vyšší prioritou. Porovnávání, pokračování, archivní historie a ostatní Admin operace zůstávají dostupné pro všechny branche nezávisle na tomto označení.

**[ROZHODNUTO]** `Viewer Branch` nelze archivovat, dokud se pro Viewer nezvolí jiná aktivní branch. Technický ukazatel se označuje `viewer_branch_id`, nikoliv `official_branch_id`.

**[ROZHODNUTO]** Změna označení `Viewer Branch` je běžná neuložená Admin změna. Viewer se na novou branch přepne až po potvrzeném `Uložit` a vždy zobrazí pouze její poslední skutečně uložený a pro zobrazení platný stav; samotné rozpracované označení ani ostatní Working Draft data se do Vieweru nepropíší.

## 7.3 Vytvoření branche

**[ROZHODNUTO]** Branch lze vytvořit z kteréhokoliv uloženého bodu historie.

**[ROZHODNUTO][ENGINE INVARIANT]** Nová běžná branch vytvořená přímo z uložené `Saved Revision` sdílí neměnnou minulost až po tento zvolený bod, používá jej jako svůj počáteční uložený head a dostane vlastní čistý `Working Draft` založený právě na něm. Tento způsob vytvoření branche neduplikuje společnou minulost, nevytváří nový checkpoint ani automaticky nemění dosavadní `Viewer Branch`. Odlišná akce `Nová branch z Working Draftu` zachovává své rozpracované změny podle pravidla níže.

**[ROZHODNUTO]** Může vzniknout i uprostřed turnaje, například po konkrétním zápase.

**[ROZHODNUTO]** Checkpoint je pojmenovaná uživatelská záložka nebo automaticky technicky připravený bod obnovy. Není podmínkou pro návrat ani vytvoření branche: každý uložený platný bod historie lze otevřít, obnovit nebo použít jako počátek nové branche.

Mezi platné body patří podporované hranice uložených událostí, například stav před či po zápase, kole, turnaji, weeku, sezoně, importu nebo ruční změně. Engine může potřebný technický checkpoint vytvořit či stav z autoritativní historie zrekonstruovat na vyžádání. Návrat doprostřed právě počítané a neuložené události je možný pouze tehdy, pokud příslušná úroveň detailu její mezistav skutečně ukládá.

**[ROZHODNUTO]** Ruční pojmenovaný checkpoint lze vytvořit kdykoliv v podporovaném uloženém bodě. Automatické checkpointy nevznikají periodicky po každém zápase, weeku či sezoně jen kvůli kalendáři; každý úspěšný Save už vytváří obnovitelnou verzi.

**[ROZHODNUTO]** Automatický bezpečnostní checkpoint vznikne před rizikovou operací, která může nahradit nebo odstranit uloženou budoucnost či současný stav, například před obnovením starší verze, přegenerováním minulosti, tvrdým přelosováním nebo obnovením importované verze existujícího Runu.

**[ROZHODNUTO]** Akce `Nová branch z Working Draftu` převede právě rozpracované neuložené změny do nové branche. Původní branch zůstane na své poslední Saved Revision; nová branch začne ze stejného uloženého základu a ponese oddělený Working Draft, který se stane její historií až potvrzeným uložením.

**[ODLOŽENO]** Úplný konečný katalog operací vyžadujících automatický checkpoint a technický formát fork-safe bodů. Základní pravidlo „pouze před rizikovou operací, nikoliv periodicky“ je rozhodnuté.

## 7.4 Změna minulosti

**[ROZHODNUTO V PRINCIPU]** Při zásahu do už odehrané minulosti se před provedením zobrazí potvrzení s možnostmi:

1. vytvořit z daného bodu novou branch a zachovat původní budoucnost,
2. smazat budoucnost současné branche od tohoto bodu a přegenerovat ji,
3. akci zrušit.

Budoucnost se nesmí potichu tvářit jako stále platná.

**[ROZHODNUTO PRO TVRDÉ RUČNÍ ÚPRAVY LOSU]** Při ruční změně hráče v již odehraném zápase Admin nabídne dvě varianty:

1. vynulovat dotčené zápasy a odstranit nebo přegenerovat navazující budoucnost,
2. vědomě zachovat existující skóre, výhry, prohry a postup a převést je na nového hráče.

Při druhé variantě se změna hráče automaticky propíše do všech jeho následujících zápasů v daném turnaji a přepočítají se H2H, statistiky, rankingové dopady, prize money a další odvozená data.

Jde o mimořádný tvrdý Admin override. Dokud Admin vědomě nezvolí dovolený způsob řešení, zobrazí se červený kritický stav, seznam všech dopadů a silné doporučení přegenerovat budoucnost od změněného bodu. Vytvoření nové branche se vždy nabídne, ale není povinné; po výslovném potvrzení podporované strategie a úspěšné validaci výsledku lze dotčenou operaci dokončit.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Při velké ruční změně atributu nabídne Admin vedle okamžité změny s odpovídajícím oranžovým varováním také `Dopočítat historický vývoj`. Engine vytvoří novou branch nebo přegeneruje současnou branch od zvoleného dřívějšího bodu a rozloží změnu do uvěřitelné vývojové cesty, která v cílovém weeku dosáhne požadované hodnoty.

Pre-alpha nabízí tři významové režimy:

1. `Přirozeně přegenerovat` – kauzálně navazující výsledky a historie se mohou změnit,
2. `Zachovat přesné výsledky` – celý potřebný soutěžní skelet a oficiální výsledková fakta zůstávají uzamčené,
3. `Zachovat podobnou historii` – engine chrání zvolená základní fakta a minimalizuje odchylky v povolených měkkých cílech.

V přesném režimu jsou tvrdými fakty minimálně přihlášky, účast a odhlášení, los a soupeři, vítěz, `RET / W/O / ABN`, celkové skóre, přesná skóre gamů, postup turnajem, body a z nich odvozené rankingy. Délka zápasu, odhad rally a úderů, Form, tři stamina bary, Fatigue, Health a další navazující stavy jsou cíle podobnosti: oficiální fakta mají absolutní prioritu, engine minimalizuje jejich souhrnnou odchylku a každou skutečnou odchylku vypíše.

Engine nabídne více kandidátních vývojových cest s různým počátečním weekem a průběhem, seřadí je podle realističnosti a zachování historie a dovolí Adminovi zadat pevný počáteční week nebo rozsah. Před potvrzením zobrazí proveditelnost, odhad realističnosti včetně dostupného `p / α`, počet vzorků či nejistotu a nejproblematičtější zápasy. Přesné vzorce a kalibrace zůstávají otevřené.

**[ROZHODNUTO][ENGINE INVARIANT]** Solver nesmí bez sportovní příčiny účelově kličkovat s atributy mezi zápasy. Přirozený růst, pokles nebo plateau jsou možné podle věku, tréninku, vytížení, zdraví a náhodnosti. Stejná vývojová ochrana platí pro běžnou simulaci i rekonstrukci: oranžová označí extrémně rychlý, ale ještě možný vývoj; červená znamená překročení absolutního limitu development modelu a změnu zablokuje i proti ručnímu vynucení. Přesná čísla jsou kalibrací.

**[ODLOŽENO DO DALŠÍCH VERZÍ]** Samostatné nastavitelné osy `rozsah regenerace × míra zachování`, jejich úplný katalog a výchozí kombinace. Toto odložení neruší výše rozhodnuté tři pre-alpha režimy.

## 7.5 Archivace branche

**[ROZHODNUTO]** Branch lze archivovat se zachováním její historie a checkpointů.

**[ROZHODNUTO]** Cokoliv archivované lze znovu obnovit do aktivního stavu.

**[ROZHODNUTO]** Aktivní důležitý objekt se nejdříve archivuje. Teprve z archivu jej lze trvale smazat po výslovném potvrzení.

## 7.6 Více alternativních simulací

**[ROZHODNUTO]** Z libovolného uloženého platného bodu historie lze spustit více alternativních simulací stejného výchozího stavu. Engine podle potřeby připraví technický checkpoint automaticky; uživatel jej nemusí mít předem pojmenovaný. Každá simulace používá jiný náhodný seed a vzniká jako samostatná `Candidate Branch` uvnitř téhož Runu; zdrojová branch zůstává beze změny.

**[ROZHODNUTO]** Uživatel zvolí počet kandidátů a engine před spuštěním odhadne čas a potřebné úložiště.

**[ROZHODNUTO]** Po dokončení se žádný kandidát automaticky nevybere ani nesmaže. U každého lze:

- zachovat jej jako běžnou branch,
- nastavit jej jako `Viewer Branch`,
- pokračovat v jeho simulaci,
- archivovat jej,
- odstranit jej.

**[ROZHODNUTO]** Dokončené Candidate Branches se nejdříve uchovávají v dočasném obnovitelném stavu odolném proti běžnému pádu nebo zavření aplikace. Nejsou tím automaticky publikované do Vieweru ani uložené jako běžná kanonická změna Runu. Běžnou branchí se stanou až po výslovném zachování a uložení.

Tato technická recovery vrstva je úzkou výjimkou z pravidla ručního ukládání: chrání výsledek náročného výpočtu, ale sama nenahrazuje uživatelské `Uložit`.

## 7.7 Obnovitelné verze po uložení

**[ROZHODNUTO]** Každé úspěšné stisknutí `Uložit` automaticky vytvoří obnovitelnou verzi dotčeného Runu a branchového stavu, i když šlo pouze o malou úpravu.

**[ROZHODNUTO]** Engine k verzi automaticky vytvoří stručný souhrn uložených změn. Uživatel může nepovinně přidat vlastní název nebo poznámku; jejich nevyplnění uložení neblokuje.

**[ROZHODNUTO]** Výběr starší uložené verze ji nejprve otevře pouze v read-only preview. Admin potom nabídne:

1. pouze ji prohlédnout,
2. vytvořit z ní novou branch,
3. po výrazném potvrzení jí obnovit současnou branch.

Samotné otevření verze nikdy nic nepřepíše.

**[ROZHODNUTO]** Před obnovením současné branche starší verzí engine automaticky vytvoří samostatný obnovitelný checkpoint jejího aktuálního stavu. Návrat ke starší verzi proto definitivně nezničí stav existující těsně před obnovením.

**[ROZHODNUTO V PRINCIPU]** Obnovitelné verze nemají vznikat jako úplné fyzické kopie celého Runu. Používají sdílenou minulost, rozdílové ukládání, deduplikaci a bezztrátovou kompresi podle kapitoly 25.3. Přesný datový algoritmus se zvolí a bude kalibrovat až podle skutečné velikosti a rychlosti fungujícího enginu.

## 7.8 Compare States

**[ROZHODNUTO V PRINCIPU]** Admin obsahuje nástroj `Compare States`, který dokáže porovnat libovolné dvě podporované branche, uložené verze nebo checkpointy a zobrazit pouze jejich rozdíly.

Porovnání může zahrnout zejména hráče, výsledky, rankingy, turnaje, nastavení a další změněné objekty.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Při porovnání stavů z různých weeků má Compare States nabídnout dva režimy:

- `Stejný week` – výchozí doporučené porovnání obou historií ve společném vybraném weeku,
- `Přesně vybrané body` – porovnání každého snapshotu v jeho skutečném weeku s výrazným označením časového rozdílu a oddělením změn způsobených pouhým uplynutím času od skutečné divergence branchí.

Tento dvourežimový model je silný směr, ale není ještě pevně rozhodnutý.

**[ODLOŽENO]** Přesné filtry, agregace, pravidla rozlišení časového vývoje od divergence a detailní podoba obrazovky.

**[ROZHODNUTO PRO PRE-ALPHA v71]** Minimální Compare States ukáže rozdíly hráčských atributů/potenciálu/formy/únavy/zdraví/kariérního stavu, turnajů a účastníků/výsledků/vítězů, rankingových bodů/pozic a účinných pravidel/nastavení. Standardně ukazuje rozdíly a umožní otevřít podklad. Lze vybrat různé weeky s jasným označením času; automatické kauzální vysvětlení odchylek není povinné. Přesné úrovně, položky a ovládání se doladí nad funkčním porovnáním; návrh tří úrovní nebyl schválen jako pevný katalog.

**[ROZHODNUTO PRO PRE-ALPHA v71]** Porovnání podporovaných uložených stavů funguje i mezi různými Runy. Podobné jméno není totožná identita: Runový původ, čas a rozdíly konfigurace zůstanou viditelné; nezmapovatelné objekty se ukážou jako nesrovnatelné či přítomné jen na jedné straně, nikoliv potichu spárované. Technické mapování určí implementace bez změny uložených ID.

## 7.9 Mapa branchí a Historie Runu

**[ROZHODNUTO V PRINCIPU][CÍLOVÁ FUNKCE]** Admin obsahuje centrální interaktivní obrazovku `Historie Runu`, která propojuje:

- mapu všech branchí se zobrazenými body jejich vzniku a označením právě zvolené `Viewer Branch`,
- detailní časovou osu právě vybrané branche.

Mapa ukazuje minimálně název branche, její vztah k ostatním větvím, bod odvětvení, aktuální dosažený week a relevantní stav. `Viewer Branch` dostane jasný Viewer badge, ale mapa ji nesmí vydávat za hodnotnější nebo sportovně významnější větev; topologie vychází ze skutečného původu a bodů divergence.

**[ROZHODNUTO]** Detail vybrané branche umožní procházet sezony, weeky, turnaje, kola, zápasy, simulace, importy, ruční změny a checkpointy. Kliknutí na uložený bod otevře jeho read-only náhled a podle kontextu nabídne porovnání, vytvoření nové branche nebo bezpečné obnovení současné branche.

**[ROZHODNUTO]** Celková mapa nesmí zobrazit všechny zápasy naráz. Používá úrovně přiblížení, sbalení a detail vybrané branche, aby zůstala čitelná i u dlouhého Runu s mnoha větvemi.

**[ODLOŽENO]** Přesný layout grafu, orientace, zoom, seskupování technických bodů, filtry, barevný systém a výkon u extrémně velkého počtu branchí.

## 7.10 Bez slučování rozdílných simulovaných historií

**[ROZHODNUTO][ENGINE INVARIANT]** Dvě branche, které po společném bodu vytvořily rozdílné simulované historie, nelze automaticky sloučit zpět do jedné historie. Výsledky, rankingy, stav hráčů, únava, zdraví a navazující události tvoří kauzálně odlišné časové linie a engine je nesmí smíchat.

Uživatel může branche porovnat, jednu zvolit jako `Viewer Branch` nebo z ní pokračovat. Vybrané kompatibilní nastavení či jednotlivou ruční změnu lze v principu přenést jako novou výslovnou operaci s preview a validací; nikdy tím však nevznikne automatický merge odehraných zápasů, statistik nebo simulované budoucnosti.

---

# 8. Ukládání a ochrana neuložené práce

## 8.1 Ruční ukládání

**[ROZHODNUTO]** Engine používá ruční tlačítko `Uložit`.

**[ROZHODNUTO][ENGINE INVARIANT]** Jedinou bootstrap výjimkou je vznik nového Runu podle kapitoly 3.3: jeho úspěšné vytvoření samo atomicky založí první `Saved Revision` a čistý `Working Draft`. Nejde o automatické ukládání pozdější práce; každá následná změna, editace nebo simulace zůstává v draftu až do výslovného `Uložit`.

**[ROZHODNUTO]** Ani dokončená simulace se automaticky neuloží. Výsledky simulace zůstávají neuloženými změnami, dokud uživatel nestiskne `Uložit`.

**[ROZHODNUTO]** Viewer vždy čte pouze poslední uložený stav. Neuložené změny ani neuložené výsledky simulace se ve Vieweru neprojeví.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Validní simulace smí vycházet také z neuloženého `Working Draftu` aktivní branche. Její výsledky zůstanou součástí téhož draftu a Viewer dál ukazuje poslední Saved Revision. Zahození draftu proto zahodí i všechny simulované následky, které z jeho neuložených vstupů vznikly.

**[ROZHODNUTO]** Uložení právě zvolené `Viewer Branch` automaticky aktualizuje Viewer bez samostatného tlačítka `Publikovat`. Také změna, která jinou branch označí jako `Viewer Branch`, začne pro Viewer platit až po potvrzeném Save podle kapitoly 7.2.

**[ROZHODNUTO V PRINCIPU]** Admin má trvale dostupné tlačítko `SAVE`. Bez změn je neaktivní; při existenci změn se aktivuje a zvýrazní. Kliknutí nejprve ukáže krátký srozumitelný diff, po potvrzení vytvoří Saved Revision a auditní událost. Přesný vizuální styl, umístění a frontendová animace se navrhnou později.

**[ROZHODNUTO]** Hlavní akce `Uložit` výchozím způsobem uloží všechny neuložené změny aktuální pracovní relace, které lze společně bezpečně zapsat.

**[ROZHODNUTO]** Pokročilá akce `Uložit vybrané změny` dovolí vybrat celé srozumitelné logické balíčky změn, nikoliv jednotlivé interní databázové řádky. Engine předem ukáže jejich obsah a dopad.

**[ROZHODNUTO]** Pokud vybraný balíček závisí na jiné neuložené změně, engine povinnou závislost automaticky přidá, nebo přesně vysvětlí, proč nelze skupiny bezpečně oddělit. Nevalidní částečné uložení nepovolí. Nevybrané změny zůstanou dál jako neuložený pracovní draft.

**[ROZHODNUTO][ENGINE INVARIANT]** Běžné `Uložit` je při jakékoliv červené validační chybě v zamýšleném ukládaném celku zablokované. `Uložit vybrané změny` však smí potvrdit nezávislé validní logické balíčky; nevalidní balíček a vše, co na něm závisí, zůstane neuložené. Červená chyba proto nesmí být obcházena, ale ani bezdůvodně zadržet prokazatelně nezávislou validní práci.

**[ROZHODNUTO]** Každé potvrzené úplné i částečné uložení je atomické, vytvoří jednu obnovitelnou verzi a odpovídající auditní událost pro skutečně uložený rozsah.

## 8.2 Varování při odchodu

**[ROZHODNUTO]** Pokud existují neuložené změny a uživatel se pokusí odejít, přepnout Run, změnit kontext nebo zavřít stránku, engine ho upozorní a nabídne například:

- uložit změny a pokračovat,
- odejít bez uložení,
- zůstat na stránce.

**[ROZHODNUTO]** Při pádu nebo nechtěném zavření aplikace se neuložené změny automaticky zachovají v odděleném dočasném `Recovery Draftu`. Recovery Draft není skutečné uložení Runu, nepřepisuje poslední uložený stav a nikdy se sám nepublikuje do Vieweru.

**[ROZHODNUTO]** Při dalším spuštění engine nabídne:

1. obnovit rozpracovanou práci jako neuložené změny,
2. nejprve ji otevřít v read-only náhledu,
3. recovery draft vědomě zahodit.

Samotná existence recovery dat nesmí změnit kanonický stav Runu. Viewer dál čte poslední skutečně uložený stav.

**[ODLOŽENO]** Přesná retence recovery draftů, jejich velikost, chování při více pádech nebo novější pracovní relaci a technické slučování s dočasnými Candidate Branches.

## 8.3 Undo potvrzených neuložených změn

**[ROZHODNUTO]** Potvrzená hromadná operace zůstává až do uložení jedním společným krokem v `Undo`. Například hromadnou úpravu několika Tournament Editions lze vrátit jedinou akcí; není nutné vracet každou dílčí změnu zvlášť.

**[ROZHODNUTO]** Admin podporuje běžnou více-krokovou historii `Undo/Redo` během aktuální pracovní relace. Slouží k vracení editací a operací v rozpracovaném stavu, nikoliv jako trvalá historie celého Runu.

**[ROZHODNUTO]** Po ukončení pracovní relace nebo po návratu ke staršímu uloženému stavu se negarantuje „nekonečné Ctrl+Z“. Dlouhodobé návraty, prohlížení starší historie a obnova používají uložené verze a checkpointy podle kapitoly 7.

**[ODLOŽENO]** Přesný počet a retence kroků v jedné relaci, klávesové zkratky, slučování rychlých editací a chování Undo/Redo při případném částečném uložení.

---

# 9. Generování hráčů

**Rozsah kapitoly:** engine musí umět hráče generovat, zveřejňovat v určeném weeku, zamykat, ručně vytvářet a regenerovat. Konkrétní věkové hranice, velikosti generací a pravidla vstupu na Tour jsou konfigurovatelná `Player Generation/Lifecycle Policy`; zde uvedené hodnoty jsou **Official Run defaulty**, pokud nejsou označeny jako čisté UI či datové chování.

## 9.1 Počáteční hráčský pool

**[ROZHODNUTO]** Před první sezonou vznikne počáteční ne-retired hráčský pool podle `Player Generation/Lifecycle Policy`. Není nutné vytvářet již retired historické hráče před startem Runu. Předvolby a sportovní pravidla FAX viz [FAX Master](FAX_MASTER_VISION.md), §9.1.

Počáteční kohorty se odvozují ze stejného Country Modelu V1 jako pozdější intake, z populace jejich roku narození a odpovídajících generačních vstupů. Rozložení věků, zemí, potenciálu, okamžik vstupu na Tour a dopočet dosavadního vývoje se kalibrují při testování; nesmějí se potichu odvozovat jen z dnešní populace země.

**[ROZHODNUTO K TESTOVÁNÍ, NIKOLIV VOLBA FAX CANONU]** Před spuštěním prvního Weeku 1 lze nad stejným rosterem porovnat tři varianty počátečního Official Rankingu:

1. **Výchozí přenesené body:** explicitní seed/baseline bodů a pořadí s vlastní provenance a pravidly jejich platnosti; bez vymyšlených turnajových výsledků.
2. **Zjednodušená předsezona:** jednorázově vytvořená/simulovaná předhistorie turnajů, umístění a bodů. První vstupy se mohou založit na tehdejší síle hráčů, takže není nutné rekurzivně simulovat další a další předchozí sezony. Předhistorie je viditelně označená a není další sezonou v nastaveném rozsahu Runu.
3. **Světová herní přestávka:** testovací scénář typu pandemie s mimořádnou společnou policy pro zmrazené pořadí/body a jejich přechod do běžného systému. Nejde o automatické individuální zdravotní PR pro každého hráče ani o rozhodnutou oficiální historii FAX.

Výběr a regenerace těchto variant patří před start prvního Weeku 1. Po zahájení se pro jiné porovnání použije branch z předstartovního uloženého bodu. Finals Race začíná novou sezonu od nuly; předsezonní podklad Official Rankingu se do ní automaticky nepřevádí. Přesné body, expirace a přechodová matematika jednotlivých variant zůstávají kalibrací a konfigurovanou policy.

**[ROZHODNUTO PRO PRE-ALPHA v72; UPŘESNĚNO v83/9.8]** Před prvním Weekem 1 není povinné simulovat detailní sportovní minulost. Zjednodušená příprava generací a jejich současného stavu podle 9.8 není simulací kompletních minulých zápasů a sezon. Počátečnímu hráči lze zadat dřívější zranění, zhojený stav, trvalé omezení či zvýšené riziko recidivy jako označený předstartovní vstup se zdrojem. Nejde o důkaz odehraných zápasů nebo proběhlé simulace. Volitelné rankingové varianty výše zůstávají k testování. Samostatná ručně zadaná kariérní souhrnná minulost typu počet titulů či nejlepší ranking bez výsledkového podkladu není požadavkem pre-alpha; statistiky rozlišují doloženou historii od startu Runu a případný explicitní předstartovní podklad.

## 9.2 Pravidelný příchod nových hráčů

**[ROZHODNUTO]** Každý nový hráč se objeví přesně v týdnu narozenin při dosažení generačního věku dle účinné `Player Generation/Lifecycle Policy`; výchozí FAX věk je v [FAX Masteru](FAX_MASTER_VISION.md), §9.2.

**[ROZHODNUTO]** Nejprve existuje jako junior/prospect.

**[NAHRAZENO v87 – PLATÍ PRO HISTORII PODLE DŘÍVĚJŠÍ POLICY]** Prospect se formálně zaregistruje na MSA Tour a získá kariérní status `Tour Player` okamžikem prvního platného podání přihlášky do kteréhokoliv turnaje MSA Tour. Přijetí do Main Draw nebo kvalifikace není podmínkou: i když je hráč pod cutem nebo je přihláška později odmítnuta z kapacitního důvodu, status Tour Player mu zůstane.

**[NAHRAZENO v87 JAKO TRIGGER VSTUPU; IMPLICITNÍ PŘIJETÍ WC TRVÁ]** U wild card nastane vstup na Tour až definitivním přidělením platné WC do fieldu. Samostatná akce výslovného přijetí se nepoužívá: finální přidělení se považuje za implicitně přijaté, dokud hráč neodstoupí. Pouhá předběžná nabídka nebo vedení mezi WC rezervami vstup nespouští. Účast na juniorském mistrovství světa sama o sobě vstupem na MSA Tour není.

### Přechod mezi profesionály — rozhodnutí v87

**[ROZHODNUTO v87][OFFICIAL RUN DEFAULT]** Prospect se stává profesionálem, tedy získá kariérní status `Tour Player`, samostatnou lifecycle událostí **Přechod mezi profesionály** (`turn_pro`). Week této události určí hráčská AI. Teprve od tohoto weeku včetně může hráč podat první přihlášku do kteréhokoliv turnaje MSA Tour nebo mu může být definitivně přidělena wild card. Prospect, který dosud profesionálem není, se do turnaje MSA Tour přihlásit nemůže a WC do MSA Tour fieldu nedostane.

**[ROZHODNUTO v87]** První platná přihláška ani definitivní přidělení WC už vstup na Tour nespouštějí; jsou až jeho důsledkem. Dva předchozí odstavce označené `NAHRAZENO v87` zůstávají jako pravidlo historie vzniklé podle dřívější policy. Implicitní přijetí definitivně přidělené WC bez samostatné accept akce a trvalost statusu po neúspěchu pod cutem platí dál. Přechod mezi profesionály není licencí ve smyslu 12.5: nemá poplatek, schválení ani obnovu.

**[ROZHODNUTO v87 – HISTORICKÁ KONTINUITA]** Pravidlo v87 je nová verze Player Lifecycle Policy. Historie zaznamenaná podle dřívějšího pravidla (vstup první platnou přihláškou nebo definitivní WC) se nepřepočítává: zaznamenaný trigger zůstává vstupem na Tour v původním weeku a decision slotu. Současné defaulty nesmějí zpětně měnit starší snapshoty, replay ani uložené revize.

**[PROZATÍMNÍ v87]** Přechod se rozhoduje při Week Transition do daného weeku pouze z informací známých do konce předchozího weeku a platí od začátku weeku. První přihláška nebo WC proto může nastat už ve stejném weeku. Rozhodnutí je deterministické vůči stavu světa a injektovanému RNG.

**[PROZATÍMNÍ v87]** Rankingové postavení se řídí stejnými zásadami jako dosud, jen od weeku přechodu: profesionál vstupuje s 0 body, do již publikovaného Official snapshotu se zpětně nevkládá, do dalšího je `NR` a v následujícím snapshotu se zařadí i s 0 body, i když ještě nehrál žádný turnaj.

**[PROZATÍMNÍ v87]** Přechod je veřejná World Event účinná v tomto weeku. Viewer ani AI ostatních hráčů jej předem neznají; pravidlo, že Viewer před vstupem neukazuje plánovaný week vstupu (23.3), platí beze změny.

**[ROZHODNUTO v87 PRO PRE-ALPHA; V POZDĚJŠÍCH VERZÍCH SE MŮŽE ZMĚNIT]** Pravidlo budoucího vstupu se vztahuje na přechod: automaticky vygenerovaný prospect se stane profesionálem prakticky vždy, bez matematické záruky a bez vynucení. Vzácná kariéra bez přechodu a zdravotní výjimka v72 jsou upravené níže. Kumulativní tlak proti absurdnímu odkládání podle odstavců níže se uplatní na rozhodnutí o přechodu. Po přechodu volí turnaje běžné turnajové rozhodování AI; povinná první přihláška se nezavádí.

**[ROZHODNUTO v87]** Hráče ručně vytvořeného Adminem (9.3) řídí stejně jako všechny ostatní jeho hráčská AI. Ruční vytvoření neznamená, že ho Admin trvale ovládá. Pokud dosud není profesionálem, week přechodu určí jeho AI. Výchozí stav a historie zadané při vytvoření podle 9.2/9.3 zůstávají; další rozhodnutí patří AI. Admin může rozhodnutí konkrétního hráče převzít jen tehdy, když to výslovně chce, a to obecným režimem se zásahy (17.6.1), nikoliv trvalým ručním řízením.

**[ROZHODNUTO v87 PRO PRE-ALPHA]** Přechod mezi profesionály znamená, že se hráč stane členem profesionální asociace daného Runu (např. MSA, PSA) a od tohoto weeku smí hrát její turnaje. Samostatný pozdější stav „přechod na plný úvazek“ se v pre-alpha nezavádí; intenzitu profesionální dráhy vyjadřuje jen to, jak často hráčská AI podává přihlášky.

**[ROZHODNUTO v87 – 11. 11. 2026]** Pravidlo v87 platí i pro referenční FAX Run a pro převzetí uloženého losu FAX do nativní Tour: hráč se nejdřív musí stát profesionálem a teprve potom se smí přihlásit do turnaje nebo dostat wild card. Uložená přihláška, WC, nasazení ani místo v losu nikoho profesionálem neudělá; los, v němž je hráč, který profesionálem není, se nepřevezme (Ranked i Unranked, protože přechod je podmínkou hraní turnajů asociace). Mezikrok „první platná přihláška jako vstup“ se pro tuto cestu nezavádí. Nové Runy vytvořené v Adminu mají v87 jako výchozí pravidlo vstupu; historické pravidlo zůstává výslovnou volbou a existující Runy se nepřepisují.

**[ROZHODNUTO v87 – POTVRZENO VLASTNÍKEM 12. 11. 2026; UPŘESNĚNÍ PRAVIDLA BUDOUCÍHO VSTUPU]** Pravidlo „každý automaticky vygenerovaný prospect se nakonec stane profesionálem“ je pro přechod cílem, který model splní prakticky vždy, nikoliv matematickou zárukou. Engine přechod nevynucuje žádným věkem ani dobou odkládání. Extrémně vzácně se může stát, že hráč odejde do důchodu (nebo jinak ukončí kariéru), aniž by se profesionálem kdy stal; taková kariéra se v historii a auditu zaznamená a zobrazí jako výslovná výjimka, nikoliv jako chyba ani tichý případ. Zdravotní výjimka v72 platí dál.

**[ROZHODNUTO v87 PRO PRE-ALPHA]** Pro přechod neexistuje další pevná věková podmínka ani věk, kdy by hráč musel přejít povinně. Hráči se do aktivního světa objevují při dosažení generačního věku podle úvodu 9.2. Týdenní šance vytváří rostoucí kumulativní pravděpodobnost přechodu, nikdy povinný přechod po dosažení věku nebo délky odkládání.

**[ROZHODNUTO v87 PRO PRE-ALPHA – PRINCIP]** První model hráčské AI je **týdenní šance** přechodu. Zvyšuje ji zejména věk (a s ním délka odkládání), vlastní nepřesně vnímaná připravenost a příležitost, například blízký menší turnaj asociace v jeho zemi. Hráč přitom nečte skrytou skutečnou sílu ostatních. Další proměnné lze přidat později. Výpočet je deterministický z hierarchie seedů a pro stejný stav dává stejný výsledek; roční základ se na týden převádí podle počtu týdnů Runu `W`, aby Runy s různým `W` nepřecházely různě rychle. Realističnost se bude zlepšovat v dalších verzích; podklady jsou ve výzkumu „Přechod mezi profesionály ve sportu“ (11. 11. 2026).

**[ROZHODNUTO v87 – POTVRZENO VLASTNÍKEM 12. 11. 2026; INFORMACE HRÁČSKÉ AI]** Při rozhodování o přechodu hráčská AI nečte skutečnou skrytou sílu soupeřů ani profesionálů. Vychází z vlastního nepřesného vnímání: může svou připravenost přecenit nebo podcenit. Neznámé vstupy se nevydávají za známé. Historicky zaznamenané rozhodnutí musí zůstat doložitelné z tehdejších vstupů a tehdy platného modelu, nikoliv z dnešních defaultů.

**[PROZATÍMNÍ v87 – ODHAD A VSTUPY MODELU]** Kandidát modelu odhaduje vlastní atributy po skupinách i jednotlivě a relativní srovnání zná lépe než celkovou úroveň. Přesnost mohou ovlivňovat sebereflexe, sebevědomí, nejsilnější stránka, druh atributu a dostupné zázemí. Vnímanou úroveň porovnává s pevnou profesionální hranicí v zaznamenané policy; počítá s věkem, povahou a příležitostí. Číselná hranice, rozptyl chyb, váhy i přesné zastoupení těchto faktorů zůstávají kalibrací, nikoliv samostatně potvrzenými hodnotami. Financial Level (19.2), dokud jej engine nemodeluje, zůstává výslovně neznámý a nic nemění.

**[PROZATÍMNÍ v87 – KALIBRACE]** Konkrétní roční základy podle věku, váhy síly a příležitosti a jejich převod jsou výchozí hodnoty k doladění testováním. Výchozí cíl kalibrace: medián věku přechodu přibližně 17,5–19 let, většina hráčů přejde do 19. narozenin a téměř všichni do 22.

**[OTEVŘENO v87]** Přesné váhy a další proměnné modelu, případný budoucí odhad soupeřů z tehdy dostupných veřejných informací; zda a od kdy může již existující Run přejít na policy v87; zda bude přechod mezi profesionály v pre-alpha podporovaným typem rozhodnutí v režimu se zásahy (17.6.1), a to pro automaticky generované i ručně vytvořené hráče; závisí na tom, zda k tomu budou podmínky.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI][OFFICIAL RUN DEFAULT]** Nový Tour Player vstupuje s nulou rankingových bodů a zpětně se nevkládá do již publikovaného současného Official MSA Ranking snapshotu. Do vytvoření následujícího Official snapshotu se zobrazuje jako `NR`. V následujícím snapshotu se objeví stejně jako všichni ostatní Tour Players, i kdyby stále měl 0 bodů.

Dokončený Ranked turnajový výsledek se stane autoritativním vstupem pro další rankingový výpočet. Hráči se však nevytváří žádný zvláštní mezikrok, ve kterém by „dostal body před rankingem“: jeho započitatelné body a pozice se materializují až v následujícím Official Ranking snapshotu, přesně stejně jako u všech ostatních hráčů.

Pokud Tournament Ranking Snapshot předchází jeho vstupu na Tour, je pro danou přihlášku `NR` a stojí pod všemi hráči, kteří v tomto snapshotu pozici mají. Více takových `NR` uchazečů se seřadí nejprve podle dřívějšího entry decision slotu a při vstupu ve stejném slotu stabilním reprodukovatelným tie-break tokenem uloženým pro daný turnaj; technické pořadí zpracování nesmí rozhodnout. Neúspěch pod cutem status Tour Playera neruší.

**[ROZHODNUTO]** Vstup může nastat v kterémkoliv weeku od dosažení generačního věku. Kariérní status `Tour Player` nevylučuje, že je hráč podle věku současně stále juniorem.

**[ROZHODNUTO][OFFICIAL RUN DEFAULT; ZDRAVOTNÍ VÝJIMKA v72; UPŘESNĚNO v87]** Každý automaticky vygenerovaný prospect je zamýšlený budoucí hráč MSA Tour. Od v87 je vstup prakticky jistý, ale nevynucený: extrémně vzácná kariéra bez přechodu je výslovně zaznamenaná výjimka podle výše uvedeného rozhodnutí, nikoliv matematicky vyloučený případ. Výjimečně však závažné zdravotní následky mohou zabránit soutěžení a ukončit kariéru ještě před vstupem na Tour; engine kvůli tomu nevytvoří falešnou přihlášku, WC ani formální vstup. Profil, identita a zdravotní/kariérní historie zůstanou zachované. Četnost a zdravotní prahy se kalibrují testováním. Toto pravidlo se vztahuje na automaticky generované prospecty; zvláštní ručně vytvořený hráč může mít Adminem zadanou odlišnou historii nebo stav. Počáteční minimum ne-retired hráčů v 9.1 se nemění.

**[ROZHODNUTO]** Pro první vstup na Tour neexistuje další pevná maximální věková hranice typu 25 let. Od dosažení generačního věku může nastat v kterémkoliv weeku; konkrétní okamžik určí hráčské rozhodování a okolnosti.

**[PROZATÍMNÍ SMĚR; OD v87 PRO PŘECHOD MEZI PROFESIONÁLY]** Hráčská AI má okamžik první přihlášky nebo získání wild card (od v87 week Přechodu mezi profesionály) odvozovat zejména z aktuálních schopností, věku, osobnosti, ambicí, dostupných příležitostí, očekávané šance na přidělení a předchozího odkládání. S postupem času se má kumulativně zvyšovat tlak na vstup, aby vznikaly přirozené rozdíly mezi hráči, ale nikdo neodkládal vstup absurdně dlouho. První verze může použít jednoduchý model; pravděpodobnosti a inteligence se budou po rozběhnutí aplikace postupně zpřesňovat.

**[OTEVŘENO]** Přesný vzorec hráčské AI, váhy faktorů, minimální a typické věky, způsob kalibrace a volba prvního konkrétního turnaje. Od v87 je formálním vstupem Přechod mezi profesionály (viz výše). Formální trigger vstupu i pravidlo prakticky jistého, nevynuceného přechodu s evidencí vzácné výjimky podle v87 a zdravotní výjimkou v72 jsou již rozhodnuté a samostatná hráčská licence se nezavádí.

**[PROZATÍMNÍ]** Na začátku sezony se mohou technicky předgenerovat všichni hráči, kteří v ní dosáhnou generačního věku, ale do aktivního světa vstoupí až ve svém `birth_year_week`. Definitivní implementace se ještě dohodne.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Samotné zpřístupnění hráče v jeho `birth_year_week` proběhne při otevření tohoto weeku v samostatném Week Transitionu podle kapitoly 6.5, ještě před jeho prvním Simulation Slotem. Případné technické předgenerování nesmí hráče prozradit ve starším Viewer čase.

**[ROZHODNUTO; UPŘESNĚNO v77]** V běžném seznamu Adminu je prospect výchozí viditelný od týdne dosažení generačního věku. Výslovný přepínač budoucích připravených profilů podle 9.5 dovolí dřívější Admin náhled; nejde o aktivaci hráče ani veřejnou/AI znalost.

**[ROZHODNUTO]** Ve Vieweru je před vstupem na Tour viditelný v samostatné juniorské/prospect sekci, má vlastní omezený profil a lze ho najít globálním vyhledáváním.

**[ROZHODNUTO]** Do běžného seznamu profesionálních hráčů a Tour se dostane až při připojení k Tour. Po vstupu pokračuje stejný profil a nevytváří se nový hráčský profil.

**[ROZHODNUTO PRO SOUČASNOU VERZI]** Běžná juniorská zápasová historie se nesimuluje.

**[CÍLOVÝ ROZSAH, MIMO PRVNÍ PRE-ALPHA v70]** Juniorské mistrovství světa zůstává plánovanou výjimkou z absence běžné juniorské zápasové historie; první pre-alpha je nemusí simulovat.

**[PROZATÍMNÍ]** Juniorské mistrovství světa bude pravděpodobně jediným simulovaným juniorským turnajem. Celý juniorský okruh ani běžná juniorská kariéra se simulovat nebudou.

**[ROZHODNUTO PRO PRE-ALPHA v70; VÝJIMKA v77]** Technické předgenerování neodhaluje budoucí hráče ve výchozím Runovém přehledu. Admin je může výslovně zobrazit v oddělené budoucí vrstvě podle 9.5; Viewer a hráčská AI tuto výjimku nemají. Pravděpodobnostní Talent Preview a skutečně vzniklí hráči jsou oddělené. Uzavřený ročník dovolí finální Expected vs Generated srovnání; průběžný stav musí být označen jako neúplný.

## 9.3 Ruční hráči, lock a regenerace

**[ROZHODNUTO PRO PRE-ALPHA v70]** Hráče lze vedle ruční tvorby a generování také importovat, včetně CSV/XLSX staging workflow. Preview, validace, identity, provenance a bezpečné řešení kolizí platí stejně jako pro ostatní importy. Konkrétní mapování sloupců a jemný UI návrh jsou implementační detail; import nedává právo přepsat uloženou historii.

**[ROZHODNUTO]** Engine obsahuje `Locked Players`.

**[ROZHODNUTO]** Ručně vytvořený hráč je automaticky locked.

**[ROZHODNUTO]** Locked hráče lze ručně odemknout.

**[ROZHODNUTO]** Regenerace bude dostupná v mnoha rozsazích, například:

- jeden hráč,
- ročník narození,
- země,
- region,
- sezona/generace,
- celý odemčený hráčský pool.

**[CÍLOVÁ FUNKCE]** Před regenerací má existovat bezpečný preview/edit/lock workflow. Přesné UX se dořeší.

**[ROZHODNUTO V PRINCIPU]** Admin může kdykoliv během Runu ručně vytvořit hráče v povoleném věkovém rozsahu. Jeho minulost, ranking a přesný okamžik vstupu na Tour se dořeší později. FAX věkové rozpětí viz [FAX Master](FAX_MASTER_VISION.md), §9.3.

---
## 9.4 Jednotné generování a podmínky — schválený pre-alpha kontrakt v77

**[ROZHODNUTO PRO PRE-ALPHA]** Jedno tlačítko `Generovat / Generate` otevírá jeden generátor. Bez zásahů pracuje podle světa; zadávané podmínky postupně omezují jeho výsledek. Neexistují dvě oddělené volby World/Custom. Každé nastavení lze vrátit na `Automaticky podle světa`. Přirozený automatický roční intake pokračuje při simulaci bez nutnosti ručního schvalování každého ročníku; ruční generační náhled je jiný workflow.

**[ROZHODNUTO PRO PRE-ALPHA]** Podmínky jsou závazné. Proveditelné neobvyklé zadání dostane vysvětlené varování realističnosti; nemožné nebo rozporné zadání vrátí konkrétní konflikt. Engine podmínky tiše neignoruje, nenahrazuje jinými hodnotami ani nepředstírá statistický důkaz přirozené distribuce z ručně vynucených výsledků. Ostatní vlastnosti mají dál individuální variabilitu a společně konzistentní vztahy.

**[ROZHODNUTO PRO PRE-ALPHA]** Společné podmínky platí pro celou dávku; volitelné `Přidat skupinu` vytvoří skupinu, která je dědí. Rozpor skupinové a společné podmínky je viditelný; uživatel může vědomě vytvořit explicitní výjimku pro skupinu. V základu jsou počet, země/region, věk nebo ročník narození, potenciál a vývojový typ; `Přidat další podmínku` dovolí vyhledat podporovanou vlastnost a zadat pevnou hodnotu či rozsah, například atribut, výšku, hmotnost nebo rukovost. Podmínka OVR je cíl dosažený konzistentními atributy, nikoliv nezávisle napsaná druhá pravda o hráči.

**[ROZHODNUTO PRO PRE-ALPHA]** Interval má výchozí přirozenou podmíněnou distribuci modelu, nikoliv automaticky rovnoměrnou. U konkrétní podmínky lze výslovně zvolit rovnoměrné rozdělení či vlastní poměry. Vlastní poměry rozlišují `Pravděpodobnost` a `Přesné zastoupení`: 20 % leváků ve 100 hráčích znamená v prvním režimu náhodný výsledek, ve druhém přesně 20. Jednotlivé podmínky mohou tyto volby kombinovat. Pokud přesný poměr nemá celočíselné řešení, například 3 hráči 50:50, engine nabídne proveditelné počty k výslovnému potvrzení; nezaokrouhlí zadání tiše. Matematika společného vzorkování a kalibrace vztahů/distribucí zůstává otevřená.

**[ROZHODNUTO PRO PRE-ALPHA]** Nejprve vznikne náhled; Run se změní až výslovným přidáním/potvrzením, potom se použije běžný ruční Save. V náhledu lze ponechat hráče, přegenerovat vybrané nebo zbytek a jednotlivce upravit. Zachovají se závazné podmínky a počty. Konfliktní úprava vyžaduje opravu hráče nebo podmínky. `Ponechat v náhledu` chrání hráče jen při dalších pokusech této session a není trvalý `Locked Player`.

**[ROZHODNUTO PRO PRE-ALPHA]** Náhled obsahuje hráčskou tabulku a shrnutí podle zemí, věku, OVR/potenciálu a vývojových typů, splnění podmínek a konkrétní vysvětlená varování. Přepíná se celá dávka/jednotlivá skupina; klik na souhrnnou položku filtruje tabulku. Tam, kde model poskytuje nezávislé očekávání, je oddělené od realizace. Vynucené hodnoty jsou označené, nikoliv vydávané za přirozenou frekvenci. Náhled/commit zůstávají navázané na konkrétní Run, branch, čas, vstupy, model a seed s provenance a ochranou proti zastaralému náhledu.

**[ROZHODNUTO PRO PRE-ALPHA]** Volitelné jednoduché pojmenované předvolby uchovávají společné/skupinové podmínky, explicitní hodnoty a volby Automatic. Automatické hodnoty se vyhodnotí v cílovém světě a čase, takže stejné zadání lze porovnat mezi FAX/FIFA/ATP. Přesné zopakování výsledku vyžaduje uložené konkrétní vstupy, seed a verzi modelu; předvolba sama není totožný světový snapshot. Toto rozhodnutí neuzavírá Player Package schema.

**[ROZHODNUTO PRO PRE-ALPHA]** Staršímu generovanému hráči engine dopočítá zjednodušený vývoj do požadovaného věku: nejprve talentové předpoklady, vývojový typ a individuální vlastnosti, potom zjednodušenou aplikaci stejného vývojového modelu jako v normální simulaci. Zachová manuální podmínky a označí nepravděpodobné kombinace. Jde o označenou generační předhistorii, nikoliv důkaz odehraných zápasů, titulů, rankingové pozice nebo celých minulých sezon. Předstartovní výsledkový podklad vzniká pouze ve výslovně zvolené odpovídající variantě 9.1; plná rekurzivní simulace minulosti není povinná. Přesné křivky, startovní stavy a kalibrace zůstávají otevřené.

**[AKTUALIZOVÁNO v78]** Automatické doplnění při explicitním celkovém počtu a současné podmínky pro část téže skupiny jsou nyní rozhodnuté v 9.6. Otevřené zůstávají Automatic total s částečnými přesnými kvótami a obecné vnořené/překrývající se populační skupiny nad tento schválený případ.

## 9.5 Budoucí profily — výslovná opt-in vrstva Adminu v77

**[ROZHODNUTO PRO PRE-ALPHA; NOVĚJŠÍ VÝJIMKA Z v70]** Běžný seznam Players nadále výchozí zobrazuje pouze časově zpřístupněné hráče. Admin může zapnout `Zobrazit budoucí hráče` a uvidí všechny již skutečně vygenerované budoucí profily v dané branchi, i před dosažením generačního věku nebo před narozením. Není tím povinné předgenerování všech sezon Runu ani generování dosud neexistujících dat při pouhém čtení.

**[ROZHODNUTO PRO PRE-ALPHA]** Rozlišují se `Budoucí profil — ještě nenarozen`, `Budoucí prospect — ještě nezpřístupněn` a běžný Prospect/Tour stav po zpřístupnění. Profil ukáže datum/rok-week narození, plánované zpřístupnění, původ a skutečně dostupná generační data. Nenarozený hráč nedostane smyšlený současný OVR, únavu, výsledky ani jistou budoucí kariéru. Předpřipravené hodnoty pro generační věk jsou výslovně označené svým budoucím časem. Aktivace do světa zůstává na otevření týdne dosažení generačního věku před prvními sloty; opt-in viditelnost toto datum neposouvá.

**[ROZHODNUTO PRO PRE-ALPHA]** Viewer, hráčská AI a veřejné projekce nesmí před zpřístupněním znát budoucí profily. Připravená budoucí vrstva nesmí být započítaná jako skutečný průběžný intake, dnešní populace hráčů nebo historie. Změna světa či generační konfigurace označí dotčené předpřipravené profily a nabídne explicitní regeneraci; neproběhne tichá retroaktivní změna existujících hráčů ani skryté vynucení nekompatibilní budoucnosti.


## 9.6 Doplňky jednotného generátoru — rozhodnutí v78

**[ROZHODNUTO PRO PRE-ALPHA]** `Přidat podmínku pro část hráčů` může zadat více současně platných podmínek uvnitř stejné dávky/skupiny. Jeden hráč může splňovat více z nich a do celkového počtu hráčů se započítá jednou. Příklad: 20 českých hráčů, přesně 2 s potenciálem S a přesně 5 leváků; některý z těchto dvou může být zároveň jedním z pěti leváků. Nejde automaticky o 27 hráčů ani o disjunktní podskupiny. Náhled ukazuje, kteří hráči plní kterou podmínku; nemožná společná kombinace vrátí konkrétní konflikt. Toto rozhodnutí neuzavírá libovolně hluboký strom vnořených skupin ani sémantiku několika nezávisle zadaných překrývajících se populačních skupin.

**[ROZHODNUTO PRO PRE-ALPHA]** Je-li celkový počet výslovně zadaný a podmínky určují jen část dávky, engine automaticky doplní zbývající hráče podle cílového světa a platných společných podmínek. Příklad: celkem 100, přesně 20 CZE a přesně 10 SVK v celé dávce → 70 zbývajících hráčů z ostatních způsobilých zemí. Doplnění nesmí přidat další CZE/SVK a porušit přesné celkové kvóty. UI ukazuje `100 celkem · 30 výslovně určených · 70 automaticky`. U překrývajících se podmínek se nesčítají jejich počty bez znalosti společných členů. Pokud zbývající způsobilá populace neexistuje nebo jsou kvóty rozporné, vznikne konflikt, nikoliv tichá změna zadání.

**[ROZHODNUTO PRO PRE-ALPHA v84]** Při částečných přesných kvótách a celkovém počtu Automatic platí 9.9: změní se dotčená část a skutečný celkový počet se může změnit; nedotčené země se kvůli zachování původního součtu nepřerozdělují. Konkrétní společný solver, algoritmus podmíněné distribuce a numerická kalibrace zůstávají implementačním/kalibračním úkolem v mezích schváleného chování. UI nemá předstírat podporu dosud nepodporovaných podmínek.

**[ROZHODNUTO — DOČASNÝ DEFAULT PRO VÝVOJ PRE-ALPHA]** Nově generovaní hráči se zatím pojmenovávají názvem země a pořadovým číslem generování, například `Česko 1`, `Česko 2`, `Slovensko 1`. Číslování je nezávislé na řazení tabulky a navazuje při další dávce; Ponechat nezmění jméno již ponechaného hráče. Jde o dočasnou konvenci, která se může změnit ještě před vydáním pre-alpha. Nyní se nevyvíjejí ani nerešeršují realistické osobní jmenné databáze. Zobrazované jméno nenahrazuje stabilní `player_id`. Technická serializace do existujících jmenných polí, scope čítače, kolize a deterministické větvení se musí explicitně dokumentovat a ověřit; tento souhlas nepředepisuje nový globální identitní registr ani nepřepisuje importovaná/existující jména.

**[ROZHODNUTO PRO PRE-ALPHA]** V generačním náhledu lze u konkrétního hráče zamknout jednotlivé vlastnosti a atributy, například ručně zadanou výšku 185 cm, a regenerovat zbytek jeho profilu. Zamčená pole jsou viditelně označena a lze je jednotlivě odemknout/vrátit na Automatic. Zůstávají zachovány závazné podmínky, konzistence profilu i přesné počty. Konflikt se zobrazí a vyžaduje výslovnou opravu; engine pole tiše neodemkne ani nepřepíše. Odlišují se (a) zamčené pole náhledu, (b) Ponechat celý hráčský profil v session a (c) trvalý Locked Player. První dvě volby chrání generační návrh, nikoliv atributy po zbytek kariéry v běžné simulaci.

**[ROZHODNUTO PRO PRE-ALPHA]** Nedokončený generační návrh lze uložit a později otevřít se stejnými konkrétními hráči, podmínkami, seedem, celými ponechanými profily i jednotlivými zamčenými poli, včetně provenance cílového Runu/branche, času, vstupů a modelu. Otevření uloženého návrhu samo znovu negeneruje hráče. Uložit návrh nepřidává hráče do Runu; explicitní `Přidat do Runu` a běžný ruční Save jsou samostatné kroky. Změněný cílový svět/branch/HEAD vyvolá upozornění a novou validaci před přidáním, nikoliv tichou regeneraci. Návrh s konkrétními výsledky je odlišný od pojmenované předvolby, která uchovává zadání. Technické úložiště může využít kompatibilní existující draft/session mechanismus; tímto není schváleno Player/Hybrid Package schema.


## 9.7 Práce s celou dávkou a výběrem — rozhodnutí v79

**[ROZHODNUTO PRO PRE-ALPHA]** Hráčská tabulka generačního náhledu nabízí volbu sloupců a pamatuje uživatelovu volbu. Cílový základ je jméno, země, věk, OVR, Potential OVR, vývojový typ a session Ponechat; další dostupné sloupce zahrnují rukovost, výšku a konkrétní atributy. Ručně upravené/zamčené hodnoty mají rozpoznatelný indikátor s rozpisem po kliknutí. Jde o hodnoty skutečného modelu: legacy schopnost 1–99 se nesmí přeznačit na kanonický OVR 0–200 a chybějící vlastnosti se nevymýšlejí. Klik na hráče otevře existující postranní editor a zachová filtry, stránku a pozici seznamu. Počet na stránce, počet odpovídající filtrům a celková dávka jsou odlišeny.

**[ROZHODNUTO PRO PRE-ALPHA]** Hromadná úprava náhledu pracuje s explicitním výběrem hráčů. `Vybrat zobrazené` a `Vybrat všechny odpovídající filtru` jsou odlišné akce s počty; filtrace není sama výběrem. Pro podporovaná pole lze hromadně nastavit hodnotu, vrátit ji na Automatic a zamknout/odemknout. Před potvrzením je viditelná množina zasažených hráčů, před/po a dostupné odvozené dopady. Zachovají se závazné podmínky, přesné kvóty a konzistence profilů; konflikt vyžaduje výslovnou opravu. Celá potvrzená hromadná operace je jeden krok Undo v generační session. Nejde o rollback již uloženého Runu ani přepis historie.

**[ROZHODNUTO PRO PRE-ALPHA]** Přidání nabízí explicitní `Přidat celou dávku` a `Přidat vybrané hráče`, vždy s přesným počtem a konkrétní množinou v potvrzení. Pouhá stránka/filtr neurčuje přidávané hráče. Nevybraný zbytek zůstává v návrhu. Pokud výběr neplní závazné počty/podmínky původní dávky, uživatel musí před přidáním výslovně upravit zadání tohoto dílčího přidání a znovu je validovat; původní kvóty se nesmějí tiše ignorovat. Přidání zachovává stabilní identity a ochranu proti duplicitnímu přidání; náhled ani výběr sám Run nemění. Výslovné přidání vytvoří Working Draft změnu, běžný ruční Save následuje samostatně. Dílčí přidání není automatickým potvrzením připravenosti celého počátečního světa ke všem simulačním operacím.

**[IMPLEMENTAČNÍ HRANICE]** Schválený cíl je obecný. Současná první-cohort implementace přidává pouze celý InitialWorld a není tímto zápisem změněna na obecný append ani na částečné nahrazení autoritativního světa. Rozšiřující transakční kontrakt musí být verzovaný, zdokumentovaný a ověřený; nerozhoduje nové sportovní mechaniky.


## 9.8 Počáteční svět ze stejných generací jako Run — rozhodnutí v83

**[ROZHODNUTO PRO PRE-ALPHA]** Výchozí počáteční populace používá stejný generační model hráčů při dosažení generačního věku jako běžný intake v 9.2. Engine připraví potřebné předchozí generační ročníky a zjednodušeně dopočítá jejich individuální vývoj do přesného okamžiku startu Runu. Nejde o nezávislé náhodné přiřazení věku a atributů ani o plnou simulaci všech minulých sezon. Roční stáří a vývoj respektují skutečné W Runu podle v82.

**[ROZHODNUTO]** Model používá historicky odpovídající populace a Country atributy, včetně dosavadního pravidla populace roku narození a podmínek vývoje v příslušných letech. Stejný model pro počáteční a nové generace neznamená použití dnešních podmínek pro všechny staré ročníky. Šest Country ratingů nadále ovlivňuje příležitosti/objevení/vývoj podle 5.3 a Country Model V1; nezavádí národní vrozený potenciál ani národní technickou či osobnostní DNA. Chybějící roky se řeší dosavadním interpolovaným modelem s provenance, ne vymyšlenou historií.

**[ROZHODNUTO]** Generační příprava zohlední, kdo již do startu ukončil kariéru. Takoví hráči se do výchozího počátečního světa neuloží; lze ukázat agregované počty vyřazených. U současných hráčů zůstane jejich výchozí stav, identita a reprodukovatelné vstupy/seed/verze modelu. Detailní minulá data a profily vyřazených není nutné uchovávat. Hráči, kteří skončí až během Runu, z jeho historie nezmizí. Někteří počáteční ne-retired hráči ještě nemuseli vstoupit na Tour. Platí hranice dovršení generačního věku před prvním týdnem v 9.1 (FAX §9.1); intake prvního týdne se započítá zvlášť.

**[ROZHODNUTO]** Engine z populací a historických Country podmínek doporučí očekávaný počet současných hráčů. Ve výchozí přirozené variantě konkrétní počet vyplyne z generací, variability a kariér do startu. Přesný počet lze výslovně zadat jako ruční podmínku dle 9.4; nesmí být vydáván za přirozený statistický výsledek. Minimum 1 000 v 9.1 zůstává požadavkem referenční FAX testovací šablony, není univerzálním počtem ani minimem každého Runu. Nedostatek vůči testovacímu cíli se přizná a řeší konfigurací/kalibrací; nejde o souhlas s tichým doplněním umělých hráčů.

**[ROZHODNUTO]** Před začátkem prvního týdne lze opakovaně upravovat generační podmínky a regenerovat celý výchozí svět nebo vybrané země, generace a hráče. Zámky profilů a jednotlivých vlastností, práce se skupinami i stávající session mechanismy 9.3–9.7 zůstávají. Vybraná regenerace zachová nezahrnuté a zamčené části; rozpor nebo neproveditelná vazba se ukáže, nikoliv tiše poruší. Dopady na ranking, přihlášky a další obsah řeší dosavadní společný dependency/diff/review mechanismus. Toto je předstartovní příprava; pozdější změny patří do běžných auditovaných Admin zásahů.

**[ROZHODNUTO]** Náhled ukazuje konkrétní hráče a jejich současný stav i souhrny podle zemí, věku a síly. Výslovné přijetí použije přesně tento zkontrolovaný výsledek bez nového losování; poté následuje ruční Save. Odmítnutý náhled není autoritativním světem. Nová varianta nebo změna podmínek je explicitní a ruší neplatný starý souhlas. Přirozený běžný intake během simulace nevyžaduje toto ruční schvalování každého ročníku.

**[OTEVŘENO / NEJDŘÍV ZMĚŘIT]** Doba odhadu i přípravy konkrétní populace, paměť, správnost předgeneračního odhadu, přirozené kolísání, shoda historických ročníků a cena případného předgenerování. Automatický výpočet odhadu, jeho interval a technické spouštění/cache se nerozhodují před měřením; nevzniká druhý odlišný World/Custom generátor. Detailní kalibrace vývoje a retirementu zůstává k testování. Schválení společného modelu není důkaz, že výpočet už existuje nebo je realistický.

**[ODLOŽENO NA VÝSLOVNOU ŽÁDOST UŽIVATELE]** Zda a jak se ručně upravená pravidla při počáteční přípravě použijí pro budoucí intake během Runu. Není schválený automatický přenos ani výchozí oddělení. Návrh balit konkrétní hráče nebo generační recept jako alternativní výchozí volby nebyl v této debatě potvrzen; obecná versionovaná konfigurace/Package provenance zůstává.

## 9.9 Přesné kvóty, odchylky a místní regenerace — rozhodnutí v84

**[ROZHODNUTO PRO PRE-ALPHA]** Přesná podmínka pro část světa při celkovém počtu `Automatic` mění tuto část; celkový počet se přizpůsobí. Příklad: přirozeně 40 hráčů Bogemie, požadavek 80 → ostatní země zůstanou podle svého přirozeného zadání a součet může vzrůst o 40. Výslovný pevný celkový počet je jiná společná podmínka. Rozpor pevného součtu, dílčích kvót, zámků či dalších podmínek vyžaduje zobrazené řešení; žádná kvóta se potichu nezmění.

**[ROZHODNUTO]** Při změně podmínek pouze pro zemi/generaci/vybranou část zůstanou konkrétní hráči a atributy mimo dotčenou oblast přesně stejní. Regenerují se jen dotčená část a nezbytné návaznosti. Závislosti a dopady na ranking/přihlášky se řeší stávajícím náhledem, diffem a potvrzením, nikoli skrytým přelosováním světa. Brání-li zachování ostatních společná podmínka, engine nejprve ukáže konflikt a nabídne explicitní řešení. Nejde o nově uloženou povinnost měnit nedotčené hráče ani o automatický zásah do existující sportovní historie.

**[ROZHODNUTO]** Náhled porovná očekávané přirozené rozložení podle téhož světa/modelu se skutečným návrhem; velké odchylky zvýrazní. Přirozený modelový základ není zaručená empirická pravda ani povinný idealizovaný výsledek. Rozlišují se přímo zadané odchylky (`Vynuceno zadáním`) a další neobvyklosti výsledku. Pouhá neobvyklost není automatická chyba nebo nesplněná podmínka; dosavadní varování realističnosti a tvrdá validace zůstávají odlišné.

**[ROZHODNUTO]** Větší počet současných hráčů může souviset s většími minulými ročníky a/nebo menším počtem individuálních retirementů. Přesná kvóta sama nezmění retirement pravidla pro danou národnost. Engine hledá přípustnou zjednodušenou realizaci minulosti při platném modelu a podmínkách; doložené atypické znaky umí vysvětlit. Konkrétní příčinu smí tvrdit jen tehdy, když ji dokládá výpočet. Výslovná změna generačních/kariérních pravidel je samostatný vstup a nezavádí národní vrozený potenciál.

**[ROZHODNUTO]** Dlouhý výpočet vzácných podmínek lze zastavit a prohlédnout dosavadní nejlepší návrhy. Požadavek 80 a dosažených 73 zůstává nesplněným požadavkem; takový návrh nelze přijmout jako splňující 80. Pokračování s menším počtem vyžaduje výslovnou změnu zadání a novou validaci/přijetí. Zobrazený částečný výsledek není autoritativní svět a samotné zastavení nic nepřidá ani neuloží.

**[OTEVŘENO / K TESTOVÁNÍ]** Efektivní solver, způsob měření neobvyklosti, limity výpočtu, statistická nejistota, konkrétní barevné prahy a číselné koeficienty. Nejde o schválení drahého rejection samplingu, přesných pravděpodobností vzácných světů ani povinného počtu pokusů. Odklad vztahu počátečních vlastních pravidel k budoucímu intake v 9.8 zůstává beze změny.

# 10. Hráčský profil a identita

**Rozsah kapitoly:** stabilní identita hráče, jedinečné ID, historicky správný profil a schopnost ukládat časově proměnlivé údaje jsou funkčnost enginu. Povinná či volitelná profilová pole, fyzické rozsahy, národnostní pravidla a jiné sportovní hodnoty mohou patřit k Player Policy konkrétního Runu; zde uvedený obsah popisuje současný Official Run základ, pokud není výslovně označen jako Engine invariant.

## 10.1 Identita

**[ROZHODNUTO]** Dva hráči mohou mít stejné jméno.

**[ROZHODNUTO]** Rozlišuje je jedinečné interní ID.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Simulačně validní hráčské jádro obsahuje:

- neměnné systémové `player_id`,
- `given_name` a `family_name`, ze kterých vzniká zobrazované jméno,
- `birth_year` a existující přesnost `birth_year_week`,
- stabilní `origin_country_id` jako původ hráčské populační pipeline, oddělený od sportovní reprezentace,
- neprázdnou časově verzovanou `Sporting Representation`,
- handedness,
- časově platnou výšku a hmotnost,
- lifecycle status a jeho effective week,
- původ vytvoření `Generated / Manual / Imported`,
- stabilní rankingový tie-break token,
- všech 57 aktivních atributů, Potential OVR, development type a všechny současné sportovní stavy, které potřebuje požadovaná simulace.

Přezdívka, fotografie a další mediální či profilové údaje povinné nejsou. Hometown zůstává v současné verzi výslovně vyloučené. Neúplného hráče lze uložit jako `Draft`; červeně zablokuje pouze operaci, která některý chybějící údaj skutečně potřebuje.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Běžně se zobrazuje jen jméno, například `Jan Novák`. Pokud v daném seznamu existuje stejné zobrazované jméno, oba profily se rozliší v tomto stabilním pořadí:

1. `Jan Novák · CZE · 2005`, tedy Sporting Representation a rok narození,
2. při shodě také `Jan Novák · CZE · 2005/W17`,
3. při další shodě krátkým stabilním veřejným diskriminátorem odvozeným z `player_id`.

Globální vyhledávání vždy ukáže Sporting Representation a rok narození. Admin může zobrazit celé `player_id`; Viewer jej běžně nepotřebuje. Profil, odkazy a trvalá URL vždy používají `player_id`, takže změna jména ani reprezentace nevytvoří nového hráče.

**[ROZHODNUTO]** Hráči mohou dostávat přezdívky.

**[ODLOŽENO]** Pravidla generování přezdívek a jejich zobrazování.

## 10.2 Základní fyzické údaje

**[ROZHODNUTO]** U hráče se ukládá handedness:

- pravák,
- levák,
- obouruký/ambidextrous.

**[ROZHODNUTO]** Hráč bude mít výšku a hmotnost.

**[ROZHODNUTO]** Výška i hmotnost jsou časově proměnlivé. Výška se mění především během juniorského růstu a dospívání; hmotnost se může měnit během celé kariéry.

**[OTEVŘENO]** Přesné růstové a hmotnostní křivky, intervaly změn, rozsahy a vazba na věk, vývoj, zdraví a trénink.

**[PROZATÍMNÍ]** Výška i hmotnost budou ovlivňovat schopnosti, herní styl a gameplan hráče, například dosah, sílu, stabilitu, pohyb, výdrž nebo únavu. Vyšší ani těžší hráč nemá být automaticky lepší; přesné výhody, nevýhody a matematické vazby se rozhodnou později.

**[ROZHODNUTO]** Viewer musí vždy ukázat fyzické údaje platné k právě vybranému týdnu, ne dnešní nebo budoucí hodnotu.

**[ROZHODNUTO PRO SOUČASNOU VERZI]** Hráč nebude mít uložené rodné město/hometown. Později se to může změnit.

**[ROZHODNUTO]** Viewer nabízí tři globální režimy zobrazení věku hráče:

- pouze celé roky, například `17 let`,
- roky a weeky od posledních narozenin, například `17 let, 28 weeků`,
- desetinný věk, například `17,459 let`.

Výchozí režim je pouze celý věk. Zvolený režim se ukládá jako globální zobrazovací preference a používá se konzistentně všude, kde Viewer věk zobrazuje.

**[ROZHODNUTO]** Desetinný věk se počítá jako celé roky plus počet weeků od posledních narozenin dělený počtem týdnů roku `W` daného Runu. Zobrazuje pouze tolik desetinných míst, kolik je potřeba, nejvýše však tři; zbytečné koncové nuly se nezobrazují a hodnota se zaokrouhluje na nejbližší tisícinu.

## 10.3 Původ, Sporting Representation a zařazení do Tour

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI][ENGINE INVARIANT]** Biografický či generační původ hráče a jeho veřejná sportovní reprezentace jsou dvě oddělené veličiny. `origin_country_id` zůstává stabilní provenance populační pipeline. `Sporting Representation` je neprázdná, časově verzovaná sportovní identita platná od konkrétního effective weeku a má právě jeden z těchto typů:

| Typ | Kód a zobrazení | Význam |
|---|---|---|
| `Country` | kód a vlajka skutečné země, například `CZE` | standardní reprezentace existující Country entity |
| `World` | kód a symbol globální identity podle světa | dobrovolná globální sportovní identita bez reprezentace konkrétní země |
| Neutral (obecný význam) | kód a neutrální symbol podle světa | dočasný regulátorem uložený nebo schválený neutrální status |

`World` není země a nesmí získat populaci, území, Country Model, národní federaci ani `country_id`. Neutral rovněž není země. Jméno `FAX Neutral` označuje konkrétní FAX variantu (§10.3 FAX Masteru); nejde o nové datové enum ani povinné přejmenování existujících uložených identit či API. Historické kódy a snapshoty se zachovají. Chybějící nebo `Unknown` hodnota není ani World, ani Neutral a u simulačně potřebného hráče zůstává validační chybou.

**[ROZHODNUTO 30. 12. 2026 – D2A][ENGINE INVARIANT]** Týmová způsobilost hráče se statusem Neutral se vyhodnotí podle tehdy účinné schválené verzované policy konkrétního balíčku. Bez schválené policy engine způsobilost neodvozuje. Platná FAX pravidla zůstávají v [FAX Masteru §10.3](FAX_MASTER_VISION.md#103-sporting-representation-a-msa-tour) a platí jen pro FAX. Historická atribuce vychází z reprezentace zaznamenané při startu či výsledku. [Rozhodnutí D2A](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8228156590)

> Předvolby a sportovní pravidla FAX viz [FAX Master](FAX_MASTER_VISION.md), §10.3.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI][ENGINE INVARIANT]** Každý start a výsledek uloží snapshot Sporting Representation platný v daném okamžiku. Pozdější změna nikdy nepřepíše staré vlajky, symboly, výsledky ani statistiky. Výsledky pod World se nezapočtou žádné zemi a mohou se agregovat pod World; původová analytika je může současně přiřadit k `origin_country_id`. Hráč tedy může například pocházet z anglické pipeline, ale sportovně reprezentovat World.

**[ROZHODNUTO][ENGINE INVARIANT]** Engine umožňuje, aby hráč v průběhu kariéry změnil reprezentovanou zemi a aby se tato změna ukládala historicky.

> Předvolby a sportovní pravidla FAX viz [FAX Master](FAX_MASTER_VISION.md), §10.3.

**Rozsah vydání:** viz `PAQ-143` a §31.25: první pre-alpha nepodporuje pozdější přestup hráče do jiné země; odmítnutí musí být srozumitelné a atomické.

**[ROZHODNUTO PRO SOUČASNOU VERZI]** Engine nyní nebude do hloubky simulovat stěhování, rodiče, pobytovou historii ani pasové řízení. Velmi vzácně vytvoří abstraktní událost získání eligibility či občanství a uloží minimálně její důvod a week. Bohatší model migrace a životní historie lze doplnit v budoucnu.

> Předvolby a sportovní pravidla FAX viz [FAX Master](FAX_MASTER_VISION.md), §10.3.

**[ROZHODNUTO]** Hráč není trvale přiřazen k jedné Tour a může nastupovat napříč nimi podle pravidel konkrétních turnajů. Předvolby a sportovní pravidla FAX viz [FAX Master](FAX_MASTER_VISION.md), §10.3.

## 10.4 Fotografie a média

**[ROZHODNUTO PRO SOUČASNOU VERZI]** Hráči nemají fotografie ani AI avatary.

Mohou přijít později, až bude AI umět dlouhodobě vytvářet opravdu konzistentní podobu stejného hráče.

---

# 11. Schopnosti, potenciál, vývoj a hráčská AI

**Rozsah kapitoly:** engine musí podporovat skryté schopnosti, vývoj, formu, únavu, zdravotní stav, styl, gameplan a hráčské rozhodování. Jednotlivé vrstvy nesmějí být sloučeny do jediného OVR. Pro pre-alpha je rozhodnutý aktivní katalog 57 atributů a jejich škála `0–200`; konkrétní váhy, vzorce, rychlost vývoje, pravděpodobnosti, AI chování a budoucí změny taxonomie zůstávají verzovanou simulační politikou. První verze může být jednoduchá, dlouhodobým cílem je extrémně podrobný model.

**[ROZHODNUTO V PRINCIPU]** Každý hráč funguje jako individuální AI a může se ve stejné vnější situaci rozhodovat jinak podle vlastních charakteristik, stavu, informací a historie. Neexistuje jedna všem hráčům společná mechanická osobnost. První funkční verze může používat podstatně jednodušší rozdíly; konkrétní inteligence, chování a pravděpodobnosti se budou systematicky kalibrovat až nad fungující simulací.

## 11.1 Interní schopnosti a skutečný stav

**[ROZHODNUTO]** Každý hráč má v každém časovém bodě své aktuální schopnosti. Match Engine používá skutečné aktuální hodnoty, nikoliv pouze jméno, ranking nebo jedno souhrnné číslo.

**[ROZHODNUTO]** Aktuální schopnosti, aktuální forma, únava a zdravotní stav jsou odlišné vrstvy. Postupně se k nim mohou přidávat další krátkodobé i dlouhodobé stavy. Jedna vrstva nesmí skrytě přepisovat význam jiné.

**[ROZHODNUTO][ENGINE INVARIANT]** Tentýž hráč může mít od bodu divergence v různých branchích rozdílné atributy a další časově proměnlivé stavy, aniž by se změnila jeho trvalá identita `player_id`. Ruční změna v jedné branchi nesmí automaticky změnit stejný week v jiné branchi.

**[ROZHODNUTO]** Admin nabízí pro ruční zásah do podporovaného atributu dvě významově odlišné akce:

- `Nastavit od tohoto weeku` – od zvoleného bodu nastaví novou hodnotu, ze které potom dál pokračuje běžný development a ostatní simulované vlivy,
- `Uzamknout hodnotu` – drží konkrétní atribut na výslovně nastavené hodnotě, dokud uživatel tento field-level lock znovu neodemkne.

Změna přepočítá všechny odvozené hodnoty včetně OVR podle právě platného modelu, nese původ `Manual` a při zásahu do již simulované minulosti používá obecný branch/regeneration workflow. Field-level zámek atributu je odlišný od celkového statusu `Locked Player` z kapitoly 9.3.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Každý aktivní atribut používá interní číselnou škálu `0–200`. Jde o škálu jednotlivých schopností, nikoliv o převod na potenciálové labely `L+–F−`.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Aktivní atributový katalog používá šest organizačních kategorií a celkem 57 jednotlivých atributů:

- `Technical` — Forehand, Backhand, Volley, Drop Shot, Lob, Boast, Precision, Variability, Power, Control,
- `Move` — Footwork, Range, Positioning, Efficiency, Balance, Explosiveness, Hustle, Court Dominance, Blocking,
- `Tactics` — Anticipation, Shot Selection, Pace, Adaptability, Analysis, Offense, Defense, Listening, Vision,
- `Mental` — Focus, Composure, Consistency, Patience, Aggressiveness, Confidence, Self Control, Discipline, Motivation, Toughness,
- `Physical` — Speed, Stamina, Endurance, Strength, Flexibility, Reflexes, Coordination, Agility, Durability,
- `Creativity` — Improvisation, Risk Taking, Unpredictability, Flair, Winner, Deception, Trick shots, Racket skill, Spin, Touch.

Každý z těchto 57 atributů je samostatně uložená aktuální hodnota hráče. Match Engine z nich v konkrétní situaci používá pouze relevantní podmnožinu; například `Drop Shot` nevytváří konstantní bonus v rally, ve které pro něj nevznikla odpovídající sportovní situace.

Tento katalog je rozhodnutým funkčním základem pre-alpha, ale není definitivní taxonomií budoucího enginu. V dalších verzích se má výrazně testovat, rozšiřovat, slučovat nebo zpřesňovat společně se styly a gameplany.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Kategorie jsou pouze organizační skupiny pro obrazovku a práci s daty. Samy nevytvářejí další souhrnný atribut ani jednotný vstup Match Enginu; simulace používá jednotlivé relevantní atributy a samostatné aktuální stavy.

**[ROZHODNUTO][ENGINE INVARIANT]** Každý historický zápas musí zachovat identitu a verzi atributového i simulačního modelu, který jej vytvořil. Pozdější vylepšení katalogu nebo vah nesmí potichu přepsat jeho uložený průběh či význam tehdejších hodnot.

**[OTEVŘENO]** Konečný katalog po pre-alpha, případné budoucí změny škály, definitivní názvy a seskupení, vzájemné vazby, přesné kontextové váhy, frekvence jednotlivých aktualizací a migrace mezi budoucími verzemi katalogu. Tyto otevřené detaily nemění rozhodnutý pre-alpha základ `57 samostatných hodnot na škále 0–200`.

**[ROZHODNUTO PRO PRE-ALPHA v72 – UNIVERZÁLNÍ ZNALOST HRÁČSKÉ AI]** Hráčská AI zná jako fakta jen informace, které jsou pro ni v daném čase jasně stanovené a dostupné: například zveřejněná pravidla, známý ranking nebo vlastní doloženou historii. Vše ostatní odhaduje z tehdy dostupných signálů a své zkušenosti. Platí to obecně pro vlastní i soupeřovy schopnosti, potenciál, formu, únavu, zdraví, příležitosti a budoucnost; engine truth ani Admin Forecast není automaticky její znalostí. Odhad může být nepřesný, opožděný nebo chybný. Match Engine dál používá skutečný stav; hráčské rozhodování jeho omezené vnímání. Konkrétní chyby, confidence a váhy odhadu se kalibrují, nikoliv znovu rozhodují pro každé pole.

## 11.2 Potenciál

> Předvolby a sportovní pravidla FAX viz [FAX Master](FAX_MASTER_VISION.md), §11.2.

**[ROZHODNUTO]** Skutečný potenciál je ve výchozím Viewer režimu skrytý.

**[ROZHODNUTO V PRINCIPU]** Potenciál není záruka jediného předem určeného vrcholu ani přesného budoucího OVR. Vymezuje talentové předpoklady a možnosti vývoje, které se mohou naplnit různě podle kariéry, zdraví, příležitostí, tréninku, osobnosti a dalších budoucích vlivů.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Skutečný potenciál se hráči přidělí při jeho vytvoření a běžná simulace jej během kariéry nemění. Příležitosti, zdraví, trénink a průběh kariéry určují, nakolik se potenciál naplní, nikoliv zpětně to, jaký talent hráč při vzniku dostal. Vědomý ruční Admin zásah do minulosti zůstává možný přes obecný branch/regeneration workflow.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Každý hráč má jeden skrytý celkový `Potential OVR`. První verze nepoužívá samostatné pevné potenciálové stropy pro každý atribut. `Potential OVR` je měkký dlouhodobý orientační strop vývoje, nikoliv očekávaný ani zaručený vrchol.

> Předvolby a sportovní pravidla FAX viz [FAX Master](FAX_MASTER_VISION.md), §11.2. Existence jednoho celkového měkkého Potential OVR a jeho význam jsou rozhodnuté; číselné přiřazení labelů v FAX je prozatímní.

**[ROZHODNUTO V PRINCIPU]** Hráč může svůj `Potential OVR` překročit, ale pouze velmi výjimečně a se strmě klesající pravděpodobností dalšího růstu nad něj. Vedle toho nevzniká samostatný tvrdý limit typu `potential + 2`; jediným absolutním stropem současné OVR škály je `200`.

**[CÍLOVÁ FUNKCE]** Reveal režimy mohou ukázat OVR, atributy a skutečný potenciál podle zvolené úrovně zobrazení.

**[ODLOŽENO]** Přesná matematická křivka růstu v okolí a nad `Potential OVR`, četnost výjimečného překročení, distribuce labelů, skrytá granularita uvnitř stejného labelu a pokročilý vliv potenciálu na jednotlivé atributy. První verze bude jednodušší; pozdější verze mohou systém výrazně prohloubit bez změny základního pořadí labelů.

## 11.3 OVR

**[ROZHODNUTO]** OVR je odvozené celkové přepočítání hráčových aktuálních schopností. Není samostatnou schopností a není přímým vstupem, který by sám určoval vítěze zápasu.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** OVR používá rozsah `0–200` a vzniká jako normalizovaný vážený průměr právě platných atributů. Do samotného Match Enginu nadále vstupují relevantní atributy a aktuální stavy, nikoliv výsledné OVR.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** První funkční výpočet může používat jeden společný verzovaný profil vah pro všechny hráče. Dlouhodobým rozhodnutým cílem jsou individuální váhové profily podle predispozic, herního stylu a role jednotlivých schopností v hráčově hře; dva hráči se stejnými atributy potom nemusí mít naprosto stejné OVR, pokud jejich hra stojí na jiných přednostech.

**[ROZHODNUTO][ENGINE INVARIANT]** U historicky uloženého OVR musí být dohledatelné, z jakého stavu a jaké verze hodnoticího modelu vzniklo. Pozdější vylepšení OVR algoritmu nesmí potichu přepsat dříve zobrazenou historickou hodnotu; vědomý zpětný přepočet používá workflow změny minulosti.

**[ODLOŽENO]** Konkrétní první váhy, přesný normalizační vzorec, pozdější rozsah individualizace, zobrazované zaokrouhlení a vztah OVR k různým rolím a stylům. Model se bude zpřesňovat v dalších verzích enginu.

## 11.4 Vývoj během kariéry a historický stav

**[ROZHODNUTO PRO PRVNÍ VERZI]** Schopnosti hráčů se vyhodnotí a případně změní jednou za week v `Weekly Player Development Update` během Week Transitionu podle kapitoly 6.5. Výpočet smí použít hráčův stav a historii známé nejpozději do konce právě skončeného weeku, nikdy však informace z nově otevíraného nebo budoucího weeku. Nové hodnoty platí od otevření následujícího weeku. Každý atribut se nemusí při každém vyhodnocení skutečně změnit.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Development za dokončený week používá konečnou Form tohoto weeku ještě před jejím meziweekovým návratem k normálu. Teprve po developmentu proběhne `Between-Week State Update` s Form regression, případným Match Sharpness decay, Fatigue recovery a hojením; přesné pořadí je v kapitole 6.5.

**[ROZHODNUTO]** Engine neukládá jeden povinný pevný `peak_week`, ke kterému by se celá kariéra mechanicky blížila. Kariéra může mít více lokálních vrcholů, plateau, návrat po poklesu i nevyužitý potenciál; skutečný průběh vzniká dynamicky.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Každý hráč při vytvoření dostane právě jeden typ načasování vývoje: `Early Bloomer`, `Standard` nebo `Late Bloomer`. Typ je nezávislý na potenciálu, určuje především časování růstu a poklesu a běžná simulace jej během kariéry nemění. Early Bloomer proto nemusí mít vyšší potenciál než Late Bloomer; pouze typicky rozvíjí a ztrácí schopnosti dříve.

**[ROZHODNUTO PRO ZJEDNODUŠENOU PRVNÍ VERZI]** Všechny tři typy vycházejí ze společné základní věkové křivky, kterou Early Bloomer posune přibližně o tři roky dříve a Late Bloomer přibližně o tři roky později. Nejde o pevný skutečný week osobního maxima ani rankingového vrcholu.

> Předvolby a sportovní pravidla FAX viz [FAX Master](FAX_MASTER_VISION.md), §11.4.

**[ROZHODNUTO V PRINCIPU]** Věk nepůsobí na všechny schopnosti stejně. Fyzické schopnosti mohou začít klesat dříve, zatímco technické, taktické a mentální schopnosti se mohou ještě později zlepšovat nebo držet. Přesné přiřazení atributů a samostatné křivky zůstávají kalibrací dalších verzí.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** `Experience` není atribut, OVR ani omezený bar. Je to z kariérní historie odvozený profil se dvěma složkami:

- `General Experience` vzniká ze všech skutečně odehraných soutěžních zápasů,
- `High-Pressure Experience` vzniká zejména z významných kol, finále, rozhodujících stavů a dalších tlakových situací.

Obě složky jsou celoživotně kumulativní, nemají pevné maximum a běžnou simulací neklesají; jejich další přínos však používá klesající mezní efekt. Hráč se stovkami menších zápasů proto může mít vyšší General Experience, ale nižší High-Pressure Experience než hráč s menším počtem zápasů a mnoha světovými finále.

**[ROZHODNUTO][ENGINE INVARIANT]** Časově proměnlivé hráčské hodnoty se ukládají historicky. Při otevření starého weeku Viewer i Admin pracují se stavem platným tehdy — včetně schopností, formy, únavy, zdraví, výšky, hmotnosti, stylu a dalších podporovaných vrstev — nikoliv s dnešní hodnotou ani s tichým přepočtem podle nejnovějšího modelu.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Velkou ruční změnu atributu lze vedle okamžité změny od zvoleného weeku převést na historicky dopočítanou vývojovou cestu podle kapitoly 7.4. Běžný development i tento solver sdílejí stejnou oranžovou hranici extrémního, ale možného vývoje a červený nepřekročitelný absolutní limit; solver nesmí vytvářet nevysvětlené účelové oscilace jen kvůli zachování výsledků.

**[ROZHODNUTO PRO PRVNÍ VERZI]** `Explosive Stamina`, `Rally Stamina` a `Match Stamina` nejsou tři samostatně authorované dlouhodobé schopnosti vedle hráčových atributů. Jsou to dynamické zápasové fyzické rozměry odvozené z podkladových atributů a aktuálního stavu podle kapitoly 11.5. Tímto novější rozhodnutí nahrazuje starší formulaci o jejich samostatné trénovatelnosti.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Minimální obecný týdenní trénink používá jedinou agregovanou volbu `General Training Load` se čtyřmi úrovněmi `Recovery / Light / Normal / Heavy`. General Training, `Opponent Study` a `Match-specific Court Training` čerpají ze společné omezené týdenní kapacity; Opponent Study z ní spotřebovává hlavně čas a soustředění, zatímco oba fyzické druhy tréninku vytvářejí zátěž. Vyšší obecný load může zvýšit development, ale zhoršit recovery a zvýšit Fatigue i riziko přetížení či zranění. Hráčská AI volí load podle vlastního nedokonalého odhadu zdraví a únavy, zápasového vytížení, kalendáře a důležitosti nejbližších soutěží; Admin jej může pro konkrétní week vědomě přepsat. Stejný minimální choice uzavírá `PAQ-051` i `PAQ-115`.

**[ODLOŽENO]** Detailní tréninkový systém se vyřeší až tehdy, kdy bude naprogramovaná podstatně větší část enginu. Úplný denní či jednotkový plán, detailní rozdělení focusu mezi atributy, pokročilá automatická periodizace, burnout a hluboký Admin editor se nyní nepovažují za uzavřený kontrakt první verze. Přesné číselné development, fatigue, recovery a injury účinky čtyř úrovní zůstávají kalibrací.

**[OTEVŘENO]** Přesný development model, růst, plateau, pokles, návraty, výchozí křivky jednotlivých skupin atributů, vliv potenciálu, Experience, tréninku, zápasového vytížení, zdraví, osobnosti a náhody. Otevřené zůstávají také přesné váhy a klasifikace high-pressure událostí, matematika klesajícího přínosu Experience a její konkrétní účinky. Trénink má rozvíjet podkladové atributy; přesné mapování jejich změn do tří fyzických barů, krátkodobé zátěže a recovery i to, zda bude některý bar mít samostatný tréninkový cíl, rozhodnuté není.

## 11.5 Forma, Match Sharpness, únava, zdraví a rozhodnutí nastoupit

**[ROZHODNUTO]** Aktuální forma existuje odděleně od dlouhodobých schopností. Stejně tak okamžitý stav stamina, dlouhodobá fatigue/únava a zdraví nejsou pouhou součástí OVR; Match Engine je vyhodnocuje jako samostatné aktuální vstupy.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Každý hráč má jednu společnou aktuální `Form`, nikoliv samostatnou formu podle Tour, kategorie, soutěže nebo soupeře. Kontext konkrétního zápasu zohledňují matchup, tlak, gameplan a ostatní samostatné systémy.

**[ROZHODNUTO PRO PRVNÍ VERZI]** `Form` se aktualizuje po každém skutečně odehraném zápase a nový stav ovlivní už případný další zápas ve stejném turnaji. Změnu určuje kvalita skutečného výkonu vzhledem k soupeři a očekávání, nikoliv pouze výhra či prohra: výborná těsná prohra může formu zlepšit a slabá výhra nad výrazně horším soupeřem ji může zhoršit.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Při každém Week Transitionu se forma postupně vrací k hráčovu individuálnímu dlouhodobému normálu, pokud ji další výkony nepotvrzují. Nikdy se skokově neresetuje; přesný normál, rychlost návratu a výpočet výkonu zůstávají otevřené.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Forma ovlivňuje krátkodobé využití existujících schopností, například přesnost, načasování, provedení a konzistenci. Nepřepisuje dlouhodobé atributy ani z nich odvozenou fyzickou kapacitu. První verze zároveň nepoužívá samostatný atribut nebo bonus `Match Momentum`; zdánlivé momentum vzniká ze skóre, tlaku, stamina, formy, gameplanu a průběžné adaptace.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Match Engine zná skutečnou aktuální formu. Hráčská AI svou vlastní formu pouze odhaduje z posledních výkonů a soupeřovu formu odhaduje ještě méně přesně z výsledků, pozorování a dalších oprávněně dostupných informací; nemá přístup ke skrytému přesnému číslu.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Zvláštní výsledkové statusy mění formu takto:

- `W/O` nebo `DQ` před začátkem neposkytuje žádný zápasový výkon a formu nemění,
- u `RET` nebo `DQ` po začátku se hodnotí pouze skutečně odehraný výkon; samotné odstoupení ani disciplinární důvod nepřidávají automatický sportovní postih do formy,
- síla změny u nedokončeného zápasu odpovídá množství skutečně odehraných dat,
- u dočasně `Suspended` zápasu se přepočet odloží do obnovení nebo definitivního ukončení; po dohrání či terminálním `ABN / No Contest` se skutečně odehraný výkon započítá právě jednou s vahou podle množství dat.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** `Match Sharpness` je samostatný dynamický bar `0–100 %`, který vyjadřuje obecnou soutěžní rozehranost. Není součástí atributů ani OVR a nesmí se zaměnit za Form, Fatigue nebo Health. Příklad: zdravý a plně odpočatý hráč po osmitýdenní pauze může mít dobrou dlouhodobou kvalitu, ale nízký Match Sharpness.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Match Sharpness se po každém skutečně odehraném soutěžním zápase zvýší podle jeho délky a intenzity a za každý week bez soutěžního zápasu postupně klesá. Nikdy se automaticky neresetuje. Dlouhý zápas `3:2` proto může rozehranost zvýšit více než velmi krátký zápas `3:0`, zatímco delší absence ji postupně snižuje.

**[ROZHODNUTO]** Vyšší Match Sharpness je vždy výhodnější než nižší. Negativní důsledky přetížení se nezdvojují obrácením Sharpness křivky, ale řeší je Fatigue, tři stamina systémy, recovery a Health/Injury State. Hráč proto může být současně velmi rozehraný a příliš unavený.

**[POZDĚJI, POTVRZENÝ SMĚR PRO VERZI 3+]** Nízká rozehranost se má nejsilněji projevit na začátku zápasu a její bezprostřední vliv se může v průběhu odehraných gamů částečně zmenšovat. Uložený kariérní Match Sharpness se přesto autoritativně přepočítá až po zápase. Přesný intra-match průběh a konkrétní ovlivněné výkonnostní složky nejsou požadavkem první pre-alpha.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Zápas používá dva dynamické mentální bary `Current Focus` a `Current Confidence`. Oba se aktualizují po každé rally, ale `Current Focus` reaguje rychleji rally od rally, zatímco `Current Confidence` se mění pomaleji podle průběhu gamu a zápasu.

Na začátku každého zápasu se oba mentální bary nově odvodí z tehdy aktuálního hráčova stavu a podkladových atributů. Jejich konečné číselné hodnoty z předchozího zápasu se přímo nepřenášejí; historické zkušenosti nebo události je mohou ovlivnit pouze prostřednictvím podporovaných dlouhodobějších stavů. `Current Focus` a `Current Confidence` se nesmějí zaměnit za dlouhodobé atributy `Focus` a `Confidence` z pracovního katalogu kapitoly 11.1.

**[PROZATÍMNÍ, SLABÝ SMĚR]** Před zápasem může existovat skrytá `Match-Day Baseline`, která vyjadřuje lepší či horší den hráče. Výsledná `Match Performance` by přesto vznikala až z konkrétních rally, soupeře, atributů, formy, fyzického a zdravotního stavu a rozhodování. Tento vstup není rozhodnutou podmínkou první verze.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Fyzický stav zápasu zobrazují tři navzájem odlišné dynamické bary:

- `Explosive Stamina` – krátké explozivní pohyby, první krok, dosažení míče a opakování intenzivních výpadů,
- `Rally Stamina` – udržení vysoké intenzity a kvality během náročné rally,
- `Match Stamina` – aerobní základ, dlouhodobá výdrž, recovery mezi rally a kumulativní odolnost v průběhu zápasu.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Kapacita, aktuální naplnění a recovery každého baru se odvozují z individuální kombinace podkladových atributů — například Stamina, Endurance a Explosiveness — a z právě platného fyzického stavu. Bary zůstávají oddělené, mají vlastní průběh čerpání a recovery a nesmějí se nahradit jedinou průměrnou energií. Recovery není čtvrtou stamina; je to proces závislý zejména na Match Stamina, vlastnostech daného systému, skutečném čase odpočinku a ostatním fyzickém stavu.

**[ROZHODNUTO PRO PRVNÍ VERZI]** `Fatigue` je dlouhodobější stav mezi zápasy, který ovlivňuje dostupné výchozí hodnoty tří fyzických barů. Není čtvrtým barem uvnitř zápasu. `Health / Injury State` je další samostatná zdravotní vrstva a rovněž není stamina.

**[ROZHODNUTO][ENGINE INVARIANT]** Aktuální fyzická energie i dlouhodobá únava jsou kontinuální časové stavy. Přenášejí se mezi zápasy téhož turnaje, mezi různými turnaji i přes hranice weeků a nesmějí se automaticky vynulovat začátkem nového zápasu, turnaje nebo weeku. Při nástupu se tři bary znovu vyjádří podle právě platných atributů, nesené fyzické rezervy, fatigue, zdraví, předchozích zápasů, recovery času a cestování; toto odvození není reset.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Stavy všech tří stamina systémů se přepočítají po každé rally, nikoliv až po skončení setu. Krátká recovery používá skutečně uplynulý čas mezi rally; během klidnější části živé rally může Explosive Stamina nepatrně obnovovat rezervu, zatímco Match Stamina se během aktivní hry prakticky neobnovuje. Přesný model vzniku a délky běžné mezery mezi rally zůstává otevřený.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Fyzická zátěž je individuální a asymetrická. Krátká explozivní rally může jednoho hráče zatížit více než delší klidná rally a hráč pod tlakem může vydat výrazně více energie než soupeř kontrolující T. Match Engine proto počítá zatížení každého hráče odděleně v každém abstraktním úseku rally.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Dopad vyčerpání je spojitý a nelineární, nikoliv sada tvrdých prahů. Vysoká rezerva způsobuje malý nebo žádný postih, střední stav postupné zhoršování a nízký stav prudší propad; nulová hodnota sama o sobě neznamená automatickou prohru. Nízká Explosive Stamina zhoršuje zejména start, dosah a návrat na T, nízká Rally Stamina udržení intenzity a přesnosti a nízká Match Stamina recovery a kumulativní pokles.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Minimální zdravotní model rozlišuje dva základní typy záznamu:

- `Injury` – zranění s konkrétně zasaženou oblastí a profilem omezení,
- `Illness` – nemoc s celkovým nebo jinak typově odvozeným profilem dopadu.

Podrobná taxonomie diagnóz se přidá později. Jeden hráč může mít současně více samostatných zdravotních záznamů; každý se vyvíjí a léčí odděleně a nesmí být sloučen do jediného univerzálního Health baru.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Každý zdravotní záznam má `Severity 0–100`, kde `0` znamená vyléčený stav a `100` krajní závažnost, a samostatný typově odvozený profil omezení. Stejná Severity proto nesnižuje všechny schopnosti stejně: například kotník může zasáhnout hlavně movement a energetickou náročnost, zatímco nemoc zejména stamina, recovery a Focus.

Souběžné účinky se kombinují podle zasažených domén s klesajícím dodatečným dopadem a bezpečným maximem, nikoliv prostým součtem procent. Přesný skládací vzorec zůstává kalibrací.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Zdravotní záznam používá lifecycle `At Risk → Active → Recovering → Recovered`:

- `At Risk` je latentní přetížení, varovný signál nebo raný příznak, nikoliv ještě aktivní Injury/Illness,
- `Active` právě trvá nebo se může zhoršovat,
- `Recovering` se postupně léčí, ale může stále omezovat,
- `Recovered` má nulovou Severity a bez dalšího účinku zůstává v historii.

Pokud se včas odhalený signál po omezení zátěže upraví dříve, než vznikne aktivní problém, je povolen také přímý přechod `At Risk → Recovered`; engine kvůli tomu nevymýšlí mezilehlou aktivní Injury/Illness. Opakování nebo návrat problému se historicky zaznamená a původní zdravotní stopa se nemaže.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Doba zotavení je nejisté odhadované rozmezí, nikoliv garantované budoucí datum. Skutečný průběh Severity se simuluje postupně a podle odpočinku, zátěže, léčby a náhody může skončit dříve, později nebo se zhoršit. Hráčská AI ani Viewer proto neznají jistý budoucí termín uzdravení.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Hráči mají oddělené individuální predispozice k Injury a Illness, případnou náchylnost ke konkrétním typům nebo oblastem a vlastní rychlosti zotavení z obou druhů stavů. Tyto vrozené či dlouhodobé predispozice jsou samostatné od malého finančního modifikátoru z kapitoly 19.2.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Jeden kontextový `Health Check` vyhodnocuje vznik, aktivaci a zhoršení zdravotních stavů podle skutečného kontextu a uplynulé zátěže:

- na hranici Simulation Slotu zachytí běžné události mezi soutěžními událostmi,
- při abstraktním týdenním tréninku zohlední jeho load,
- během rally zachytí akutní zápasové zranění nebo zhoršení.

Základní riziko se škáluje podle uplynulého času a skutečné zátěže, aby se jedna náchylnost nezapočítala jako tři nezávislé plné pravděpodobnosti. Injury může vzniknout v zápase, při týdenním tréninku i mezi sloty; Illness může mezi sloty vzniknout nebo se zhoršit. Přesné pravděpodobnosti zůstávají kalibrací.

**[ROZHODNUTO V PRINCIPU]** Hráč může nastoupit s lehčím nebo zvládnutelným zraněním či nemocí. Stav ovlivní výkon, gameplan, výdrž, riziko zhoršení a možnost pozdějšího `RET`; rozhodnutí nastoupit může záviset na důležitosti zápasu, osobnosti hráče a dalších okolnostech.

**[ROZHODNUTO]** Pokud je hráč před zápasem objektivně neschopen nastoupit, vznikne `W/O`. Turnajový lékař nebo jiná oprávněná autorita soutěže (například FAX v balíčku FAX) může v krajním případě start zdravotně nezpůsobilého hráče nepovolit.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Rally-context Health Check se provede po každé rally a zjištěný stav se projeví před další rally. Nejde o další nezávislé plné riziko, ale o zápasový kontext jednotného systému výše.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Zdravotní vyhodnocení během rozehraného zápasu podporuje tři základní výsledky: `pokračovat / zdravotní přestávka / RET`. Po zdravotní přestávce se zdravotní stav a účinek ošetření znovu vyhodnotí a teprve potom hráčská AI rozhodne mezi pokračováním a `RET`.

**[PROZATÍMNÍ, SILNÝ SMĚR]** První verze používá jednu obecnou zdravotní přestávku bez detailního rozlišení původu a zavinění zranění. Stejný základ `pokračovat / zdravotní přestávka / RET` se pracovně použije také při náhlém zhoršení nemoci během zápasu.

**[ROZHODNUTO PRO PRVNÍ VERZI][ENGINE INVARIANT]** Maximální délka zdravotní přestávky je konfigurovatelnou hodnotou pravidel soutěže, nikoliv globální konstantou enginu. Po skutečně uplynulou dobu získávají oba hráči svou běžnou individuální stamina recovery. Ošetřovaný hráč nedostává automatický bonus ke stamina recovery; ošetření působí na samostatný `Injury State`. Přesný zdravotní účinek ošetření zůstává otevřený a dlouhodobé zranění se přestávkou automaticky nevyléčí. Předvolby a sportovní pravidla FAX viz [FAX Master](FAX_MASTER_VISION.md), §11.5.

**[ROZHODNUTO PRO PRVNÍ VERZI][ENGINE INVARIANT]** Nominální přestávka mezi gamy/sety je konfigurovatelným pravidlem zápasu. Všechny tři stamina se po skutečně uplynulou dobu pouze průběžně obnovují podle individuální recovery a nikdy se neresetují; stejně tak se automaticky neresetuje zranění ani dlouhodobá fatigue. Předvolby a sportovní pravidla FAX viz [FAX Master](FAX_MASTER_VISION.md), §11.5.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Skutečná přestávka mezi gamy nemusí vždy trvat přesně nominální délku, protože se může odvíjet od reálné připravenosti a objektivních událostí. Taktické tempo mezi běžnými rally už patří do pre-alpha podle kapitoly 17.8.3; otevřené zde zůstává konkrétní chování při vypršení nominální mezihrové přestávky a detailní pravidlové vynucování zdržování mezi gamy.

**[ROZHODNUTO PRO SOUČASNÝ ROZSAH]** Za samotné rozhodnutí nastoupit zraněný či nemocný se v enginu neřeší žádný automatický disciplinární postih, ani když se stav později zveřejní. Simulují se sportovní a zdravotní následky. Podvod, úmyslné nevynaložení nejlepšího úsilí, porušení bezpečnostního protokolu nebo sázková manipulace patří do případného budoucího disciplinárního systému, nikoliv do základního zdravotního modelu.

**[ROZHODNUTO]** Admin pracuje se skutečným interním zdravotním stavem hráče. Viewer smí zobrazit pouze zdravotní informaci, která je k vybranému historickému weeku veřejně známá, oficiálně oznámená nebo oprávněně odhadovaná z veřejných signálů. Skryté lehčí zranění či nemoc se proto ve Vieweru nemusí objevit vůbec; veřejný odhad nesmí být vydáván za interní jistotu.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Ani hráčská AI nemá přímý přístup k interní zdravotní pravdě enginu. Rozhoduje podle vlastního nedokonalého vnímání typu, Severity a rizika; může stav přehlédnout nebo jej podcenit. Abstraktní hráčovo zázemí může stav `At Risk` odhalit, ale odhalení není garantované a vyšší Financial Level pouze mírně zvyšuje jeho pravděpodobnost a přesnost odhadu.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Odhalený `At Risk` automaticky nevynutí odpočinek. AI zvažuje vnímanou závažnost, osobnost, význam nadcházející soutěže a kalendář a může snížit trénink, změnit přípravu nebo vědomě riskovat. Preventivní snížení loadu zmenšuje riziko aktivace problému a podporuje recovery, ale současně snižuje týdenní development a Match Preparation. „Tým“ zde zůstává pouze abstraktní součástí hráčova zázemí, nikoliv samostatnou entitou.

**[POZDĚJŠÍ POKROČILÁ VERZE]** Detailní squashové kategorie zdravotních přestávek, rozlišení původu či zavinění zranění, počty přestávek, podrobná léčba a další okrajová zdravotní pravidla. První verze zachovává pouze výše uvedený zjednodušený základ.

**[ODLOŽENO]** Podrobná taxonomie diagnóz, přesné profily omezení, pravděpodobnosti a křivky Health Checku, skládání více stavů, detekce, léčba, healing a rozhodovací prahy pro start/RET/W/O; nakažlivost; číselné vzorce tří fyzických i dvou mentálních barů, mapování atributů, čerpání a recovery; dlouhodobá fatigue; vstupy a kalibrace počátečního odvození; a podrobný travel model nad základem kapitoly 5.5. Rozhodnuté typy Injury/Illness, škála Severity, lifecycle, souběh, nejisté rozmezí zotavení, individuální predispozice, jednotný kontextový Health Check a hranice interní pravdy už otevřené nejsou. U formy zůstávají otevřené číselná škála, individuální dlouhodobý normál, očekávací model, váha množství odehraných dat a rychlost návratu při Week Transitionu. U Match Sharpness zůstávají otevřené inicializace, konkrétní přírůstky podle zápasu, týdenní decay, vliv match-specific tréninku a přesná výkonnostní křivka.

**[ROZHODNUTO PRO PRE-ALPHA v72 – DLOUHODOBÉ ZDRAVÍ]** Zranění může po odeznění akutního stavu zanechat trvalé omezení relevantních schopností a/nebo zvýšenou náchylnost k opakování. Tyto dvě věci jsou oddělené: mohou nastat obě, pouze jedna nebo žádná. Typ, závažnost a skutečná zdravotní historie ovlivňují recidivu; původní záznam se nemaže. `Recovered` dál znamená nulovou akutní Severity daného záznamu, zatímco případné přetrvávající následky musí být samostatně dohledatelné. Vrozený pevný potenciál se běžnou simulací nepřepisuje; zdraví mění aktuální schopnosti a možnost jej naplnit. Přesné křivky, síla, trvání, četnost a zdravotní prahy zůstávají k testování.

**[ROZHODNUTO PRO PRE-ALPHA v72]** Hráčská AI při návratu zohlední dostupný odhad zdraví, osobnost a vlastní zkušenost, včetně předchozího příliš brzkého návratu a obnovení zranění. Tato zkušenost ovlivňuje ochotu riskovat, nikoliv povinně vždy bezpečnější volbu. Volba zátěže, odpočinku, návratu a dobrovolného odhlášení kvůli únavě/recovery či změně programu patří do pre-alpha; pozdní odhlášení dál podléhá tehdejší policy. Detailní nabídka léčebných postupů (operace versus konzervativní léčba apod.) je odložena. Základní zdravotní model zpracuje zotavení a následky, Admin může explicitně upravit stav; tím nevzniká nový detailní lékařský management.

## 11.6 Herní styl, gameplan, znalost soupeře a Match Preparation

**[ROZHODNUTO]** Herní styl hráče se může během kariéry vyvíjet. Není navždy uzamčený při generování hráče.

**[ROZHODNUTO]** Hráč a jeho AI mohou měnit gameplan také během konkrétního zápasu. Pokus o adaptaci nemusí být správný ani úspěšný; závisí na schopnostech, inteligenci, dostupných informacích, fyzickém stavu a průběhu zápasu.

**[ROZHODNUTO]** Match Engine zná skutečný interní stav obou hráčů. Samotný hráč ani jeho rozhodovací AI však soupeřův skutečný stav automaticky neznají. Vytvářejí si odhad ze scoutingu, veřejných výsledků, H2H, předchozích pozorování, aktuálně dostupných signálů a dalších oprávněných informací.

**[ROZHODNUTO]** Odhad soupeře obsahuje nejistotu a může být chybný. Gameplan proto vychází z toho, co si hráč rozumně myslí, nikoliv z vševědoucího přístupu ke skrytým atributům Match Enginu.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Hráčská AI vnímá vlastní únavu poměrně dobře, ale ne jako přesné interní číslo. Soupeřovu únavu pouze odhaduje z pohybu, chyb, průběhu rally, známých predispozic a ostatních dostupných signálů; tento odhad může být opožděný nebo chybný.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Před každou rally AI volí základní míru úsilí, pracovně `conserve / normal / increased / maximum`, a během skrytých změn kontroly a tlaku ji může změnit. Může šetřit síly, zvýšit úsilí při šanci získat převahu, stabilizovat se, riskovat rychlé ukončení, přestat plýtvat energií na téměř nedosažitelný míč nebo reagovat na domnělou únavu soupeře. Rozhodnutí může být nesprávné a ani správné rozhodnutí se nemusí fyzicky podařit provést.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Aktivní herní styl a gameplan používají čtyři souběžné osy `Risk / Tempo / Court Positioning / Variation`. Každý hráč má dlouhodobě se vyvíjející `Natural Style Profile` a pro různé kombinace stylu vlastní odlišnou `Style Familiarity`; ne každý tedy umí stejně dobře provést každý přípustný plán. Skutečná `Style Execution` v rally vzniká z právě relevantních atributů z katalogu 57 schopností, Style Familiarity, Adaptability, Match Preparation a aktuálních fyzických i mentálních stavů. AI se může podle nedokonalého odhadu soupeře pokoušet jeho hru counterovat, ale counter není povinný: může vědomě zůstat u vlastní silné hry, zachovat plán s očekávaným pozdějším efektem nebo u nefunkčního plánu setrvat kvůli nízké adaptabilitě, chybné interpretaci či tvrdohlavosti. Gameplan proto uchovává zamýšlený mechanismus, časový horizont, confidence a reassessment threshold a během zápasu se může po dosažení prahu přehodnotit; krátkodobě špatný výsledek sám o sobě automaticky neznamená změnu.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** `Match Preparation` je samostatný dočasný stav navázaný na konkrétní plánovaný zápas nebo přípravu na nejbližší zápas. Zobrazuje se jedním výsledným barem `0–100 %`, ale engine odděleně uchovává, kolik přípravy vzniklo ze dvou zdrojů:

- `Opponent Study` – sledování zápasů, statistik, návyků a dostupných informací o soupeři,
- `Match-specific Court Training` – praktický nácvik konkrétní taktiky, situací a provedení na kurtu.

**[ROZHODNUTO]** Oba zdroje používají jiné náklady. Opponent Study spotřebovává čas a soustředění, ale vytváří jen zanedbatelnou přímou fyzickou únavu. Match-specific Court Training spotřebovává část běžné tréninkové kapacity, vytváří fyzickou zátěž a může přidat malé riziko přetížení či zranění. Match Preparation proto není bezplatný bonus nad běžný týden.

**[ROZHODNUTO]** Stejná doba přípravy nemá u všech hráčů stejný efekt. Přínos závisí na relevantních schopnostech, například `Analysis`, `Focus`, `Adaptability`, `Shot Selection` nebo schopnosti prakticky provést připravený plán. Výborné studium může odhalit správnou taktiku, ale hráči automaticky nedá elitní úder, který neumí.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Není-li soupeř známý, hráč může zvolit obecnou přípravu na nadcházející zápas, nebo cílit na jednoho pravděpodobného soupeře a přijmout riziko, že postoupí někdo jiný. První verze nepotřebuje současnou optimalizaci samostatných příprav na mnoho možných soupeřů.

**[ROZHODNUTO]** Aktuální Match Preparation se po cílovém zápase uzavře. Předchozí vzájemné zápasy, studium a získaná zkušenost však zůstávají v autoritativní historii a mohou zjednodušeně usnadnit budoucí přípravu na stejného soupeře; nevzniká tím navždy platný bonus původního baru.

**[ROZHODNUTO]** Příprava má dva významově oddělené následky:

- okamžitě zlepšuje kontextové využití existujících schopností a gameplanu v cílovém zápase,
- vytváří malý dlouhodobý rozvojový příspěvek pro relevantní atributy, který se zpracuje běžným Weekly Player Development Update.

Nevzniká okamžitý dočasný skok základního atributu. Příklad: dvě hodiny studia mohou okamžitě zvýšit připravenost proti konkrétnímu soupeři a opakovaně v čase přispět k růstu `Analysis`, ale nezmění před jedním zápasem atribut skokově ze 112 na 120.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Hráčská AI nemá přístup k Admin `Absolute Forecastu`, k miliardám virtuálních budoucností ani k jejich skutečným pravděpodobnostem. Vlastní rozhodnutí musí odhadovat z omezených informací, scoutingu, osobnosti, inteligence, zkušeností a vnímaného rizika. Forecast může později sloužit Adminovi k nezávislé analýze kvality rozhodnutí AI, nikdy však jako její skrytá vševědoucí pomůcka.

**[ODLOŽENO]** Přesný scouting model, dostupnost a kvalita záznamů, paměť hráčů, váhy obou zdrojů Match Preparation, její inicializace a decay, přesné náklady, vztah k Match Sharpness, výpočet usnadnění opakované přípravy, abstraktní analytika, číselná tvorba a změna gameplanu, rozhodovací matematika míry úsilí, rychlost adaptace a pravděpodobnost správného odhadu. Samostatné entity trenérů a podpůrných týmů jsou rozhodnutě vyloučené v kapitole 1.4. Pre-alpha už musí používat výše rozhodnuté čtyři stylové osy, familiarity, counterování a možnost vědomého či chybného setrvání; jemnější taktické projevy, podrobné shot patterns a jejich kalibrace patří do dalších verzí.

---

# 12. Věk, stárnutí a retirement

**Rozsah kapitoly:** stárnutí, stavy `Inactive`/`retired`, automatický i dobrovolný retirement a comeback jsou schopnosti enginu. Konkrétní věková hranice, návratová pravidla a jejich pravděpodobnosti jsou součástí `Player Lifecycle Policy`; Předvolby a sportovní pravidla FAX viz [FAX Master](FAX_MASTER_VISION.md), §12.

## 12.1 Stárnutí

**[ROZHODNUTO]** Hráč zestárne ve svém `birth_year_week`, nikoliv hromadně na konci sezony.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Změna věku se provede při Week Transitionu, který daný `birth_year_week` otevře, a nový věk proto platí už pro všechny jeho první sloty.

## 12.2 Automatický retirement

**[ROZHODNUTO PRO SOUČASNOU VERZI]** Automatický retirement ve stanoveném věku nastane v `birth_year_week` podle `Player Lifecycle Policy`. Předvolby a sportovní pravidla FAX viz [FAX Master](FAX_MASTER_VISION.md), §12.2.

## 12.3 Návrat z retirementu

**[ROZHODNUTO]** Hráč, který skončil dříve než při automatickém věkovém retirementu, se může vrátit. Předvolby a sportovní pravidla FAX viz [FAX Master](FAX_MASTER_VISION.md), §12.3.

**[ROZHODNUTO]** Takový návrat může výjimečně vytvořit samotná simulace a zároveň jej může Admin provést ručně.

**[ROZHODNUTO]** Po automatickém věkovém retirementu už návrat není možný.

**[ROZHODNUTO]** Dobrovolně retired hráč v aktuálním oficiálním rankingu není, ale jeho jednotlivé turnajové výsledky se nemažou. Během retirementu dál normálně stárnou a propadají podle své původní platnosti.

**[ROZHODNUTO]** Při comebacku se do skutečného rankingu znovu započítají všechny jeho výsledky, které jsou v daném weeku stále platné a vejdou se do aktuálního Best N. Výsledky, jejichž platnost už skončila, se nikdy neobnovují.

**[ODLOŽENO]** Přesné načasování comebacku uvnitř weeku, jeho vztah k již otevřeným přihláškám a jeho AI pravděpodobnost.

## 12.4 Inactive stav a dobrovolný retirement

**[ROZHODNUTO]** `Inactive` a `retired` jsou dva odlišné stavy. Hráč může dočasně opustit Tour a později se vrátit bez ukončení kariéry.

**[ROZHODNUTO]** Hráč, který už vstoupil na Tour, zůstává v příslušném Official Rankingu i jako `Inactive` a po poklesu na 0 bodů, dokud oficiálně neukončí kariéru.

**[ROZHODNUTO]** `Inactive` nevzniká automaticky jen proto, že hráč určitý počet weeků neodehrál zápas nebo turnaj. Musí jít o skutečné rozhodnutí hráče/jeho AI dočasně Tour opustit, případně o výslovnou ruční změnu v Adminu.

**[ROZHODNUTO]** Dlouhá doba bez zápasu je pouze historický údaj a může být ve Vieweru či Adminu vizuálně zvýrazněna. Sama o sobě nemění lifecycle status hráče.

**[ROZHODNUTO]** `Inactive` hráč se stává znovu `Active` okamžikem první platné přihlášky do turnaje příslušné Tour (MSA Tour ve FAX) nebo definitivního přidělení platné wild card do fieldu. Samostatné výslovné přijetí WC se nevyžaduje. U běžné přihlášky není podmínkou, aby se následně vešel přes cut do Main Draw či kvalifikace; rozhodující je platný návrat do entry procesu.

**[ROZHODNUTO V PRINCIPU]** Hráč může dobrovolně ukončit kariéru v kterémkoliv weeku; nejčastěji to pravděpodobně bude po sezoně.

**[PROZATÍMNÍ SMĚR]** Dobrovolný retirement nemá vznikat pouze jedním věkovým procentem nebo izolovaným náhodným hodem. Hráčská AI má průběžně vytvářet individuální ochotu pokračovat podle kombinace věku a zdraví, současné výkonnosti a trendu, rozdílu mezi ambicemi a výsledky, motivace a osobnosti, očekávané budoucnosti, dlouhé neaktivity, zranění, významných neúspěchů, úspěchů, návratu formy a blízkosti důležitého cíle. Rozhodnutí zůstává částečně pravděpodobnostní a při stejném výchozím stavu může v různých branchích dopadnout jinak. Hlavní vyhodnocení se očekává zejména po sezoně, mimořádná událost jej však může vyvolat v libovolném weeku.

**[PROZATÍMNÍ, SLABÝ SMĚR]** Při kariérní krizi může AI porovnat pokračování jako `Active`, dočasný přechod do `Inactive` a dobrovolný retirement. `Inactive` by měl být přirozenější při dočasném zranění, vyhoření, osobní pauze nebo přechodné ztrátě motivace; retirement při dlouhodobém přesvědčení, že pokračování nebo dosažení podstatných cílů nedává smysl. Jde pouze o slabý směr, nikoliv uzavřený rozhodovací algoritmus.

**[ODLOŽENO]** Přesné AI chování hráčů, důvody neaktivity, retirementu a comebacku, jejich pravděpodobnosti, kalibrace a konkrétní přechody mezi stavy. Tyto detaily se mají dolaďovat až nad alespoň první funkční verzí enginu.

## 12.5 Bez hráčských licencí

**[ROZHODNUTO]** Squash Engine nebude obsahovat systém hráčských licencí. Způsobilost hráče pro Tour, turnaje a ranking se určuje přímo podle jeho lifecycle stavu, vstupu na Tour, věku, případných trestů a dalších konkrétních pravidel. Při comebacku se žádná licence nezískává ani neobnovuje. Přechod mezi profesionály (v87, 9.2) je lifecycle událost, nikoliv licence.

---

# 13. Turnaje, identity a kalendář

**Rozsah kapitoly:** `Tournament Series`, `Tournament Edition`, historická identita, kalendářový editor a víceweekové fáze jsou funkčnost enginu. Konkrétní kalendář, týdny, fáze a soutěže každého Runu jsou jeho konfigurací.

## 13.1 Trvalá identita turnaje

**[ROZHODNUTO]** Opakující se turnaj si mezi sezonami zachovává stejnou interní identitu a společnou historii prostřednictvím objektu `Tournament Series` a jeho trvalého `series_id`.

**[ROZHODNUTO]** Turnaj může změnit název a přesto zůstat stejným historickým turnajem.

**[ROZHODNUTO]** Turnaj může změnit kategorii a přesto zůstat stejným historickým turnajem.

**[ROZHODNUTO]** Změna názvu, kategorie, hostitelského města či země, weeku, formátu nebo jiného sezonního parametru sama o sobě nevytváří nový historický turnaj. O pokračování společné historie rozhoduje přiřazení ke stejnému `series_id`, nikoliv shoda názvu nebo ostatních vlastností.

**[ROZHODNUTO][ENGINE INVARIANT]** Tournament Series nemá vlastní přímou vazbu na Tour. Každá Edition používá kategorii platnou pro svůj konkrétní sezonní výskyt a z ní se odvodí tehdejší Tour a Competition System. Series si proto zachová identitu i tehdy, když mezi sezonami změní kategorii, Tour nebo se celý Competition System reorganizuje; starší Editions zůstávají pod tehdy platnou hierarchií.

**[ROZHODNUTO]** Každý konkrétně uložený plánovaný výskyt Tournament Series používá objekt `Edition Plan` se stabilním `edition_plan_id`. Před materializací jej může nahrazovat virtuální Inherited Plan adresovaný deterministickým klíčem `series_id + season_id + occurrence_key`; ten vlastní uložené ID ještě nemá. Plán lze před vznikem Edition měnit, přesunout nebo zrušit; sám ještě není odehranou Tournament Edition.

**[ROZHODNUTO]** Zhmotněná Tournament Edition dostane vlastní odlišné `edition_id` a zachová odkaz na původní `edition_plan_id` jako provenance. `edition_plan_id` a `edition_id` tedy nejsou dvě jména stejného identifikátoru.

**[ROZHODNUTO][ENGINE INVARIANT]** Z jednoho Edition Planu může vzniknout nejvýše jedna Tournament Edition. Má-li tatáž Series ve stejné sezoně více uskutečnění, každé používá vlastní `edition_plan_id` a vlastní `edition_id`. Postponement pouze mění termín téhož plánu a Edition; nevytváří druhé uskutečnění.

**[ROZHODNUTO]** Každé konkrétní uskutečnění turnaje v kalendáři je samostatná `Tournament Edition`. Uživatel ji běžně vnímá pouze jako daný ročník turnaje; technicky obsahuje zejména:

- jedinečné `edition_id`,
- odkaz na zdrojový `edition_plan_id`, pokud Edition vznikla z plánu,
- odkaz na `series_id`,
- přiřazenou sezonu přes `season_id`,
- Qualification Weeks a Main Draw Weeks,
- provisional pořadí před startem a od první skutečné rally uzamčené oficiální `edition_number`,
- rankingový status `Ranked / Unranked`, původ jeho výchozího nastavení či override a u Ranked Edition provenance efektivní bodové tabulky její kategorie a sezony,
- případnou úplnou, částečnou nebo chybějící prize-money konfiguraci,
- všechny parametry platné pouze pro tento konkrétní ročník.

Rok ani označení sezony není nutné zadávat podruhé ručně, protože je Edition získá ze svého umístění v sezonním kalendáři.

**[ROZHODNUTO]** `edition_number` říká, kolikátý ročník dané Tournament Series se skutečně uskutečnil. Engine jej generuje automaticky. Před startem smí UI ukazovat jen zřetelně `provisional edition number`; oficiální číslo se přidělí a uzamkne teprve při zahájení prvního skutečně odehraného zápasu celé Edition, podle reálného pořadí startu. Plánovaný termín ani dřívější announcement sám číslo nezamyká.

**[ROZHODNUTO]** Má-li jedna Series více Editions v téže sezoně, každá používá vlastní `edition_plan_id` a `edition_id` a aktivní termíny se v první pre-alpha nesmějí překrývat. Zrušení, W/O, DQ před zápasem ani technický postup bez skutečně zahájeného zápasu číslo nespotřebují. Jakmile však první rally skutečně začne, číslo zůstane navždy uzamčené i při pozdějším `RET`, `DQ`, `Suspended` nebo `Abandoned`.

**[ROZHODNUTO]** Předstartovní odklad může způsobit, že jiná Edition stejné Series začne dříve a získá nižší číslo; odložená Edition zachová identitu, ale její provisional pořadí se smí změnit. Po startu už odklad pokračování používá `Suspended` a uzamčené číslo se nemění. Admin může historické číslo opravit pouze výslovnou auditovanou akcí; výsledná hodnota musí být kladná a unikátní mezi započítanými Editions Series. Pozdní import historických dat vytvoří viditelný konflikt k ručnímu vyřešení, nikdy tiché automatické přečíslování.

**[ROZHODNUTO]** Každá Tournament Edition zobrazuje a uchovává název, který turnaj skutečně používal v dané sezoně. Souhrnná stránka Tournament Series může pracovat se současným názvem, ale její historické ročníky se zpětně nepřejmenovávají.

**[ROZHODNUTO]** Globální vyhledávání umí Tournament Series najít podle současného i historických názvů. Vždy však otevře tutéž společnou historii identifikovanou přes `series_id`.

## 13.2 Přerušení, návrat a zrušení

**[ROZHODNUTO]** Turnaj může jednu nebo více sezon vynechat a později se vrátit se stejnou identitou.

**[ROZHODNUTO]** Naplánovaný turnaj může být ve fiktivním světě zrušen například kvůli válce, epidemii, katastrofě, bezpečnosti, financím nebo rozhodnutí pořadatelů.

**[ROZHODNUTO]** Zrušení zůstane v historii spolu s důvodem.

**[ROZHODNUTO]** Vynechaná sezona ani zrušený turnaj, ve kterém nezačal žádný zápas, nezvýší `edition_number`.

**[ROZHODNUTO]** Jakmile začne alespoň jeden zápas turnaje, daná Tournament Edition se už započítá do pořadí ročníků. To platí i tehdy, když je turnaj následně nedokončen nebo formálně `Abandoned`; v historii zůstane například jako `75. ročník – nedokončeno`.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Hlavní mimořádný stav se určí jednoduchou maticí podle toho, zda už skutečně začal alespoň jeden zápas a zda má Edition později pokračovat:

| Skutečný stav | Má pokračovat | Definitivně nepokračuje |
|---|---|---|
| žádný zápas nezačal | `Postponed` | `Cancelled` |
| alespoň jeden zápas začal | `Suspended` | `Abandoned` |

Terminální `Completed / Cancelled / Abandoned` se v současné historii znovu neotevírají; oprava minulosti používá branch/historical workflow.

### Cancelled před zahájením

**[ROZHODNUTO PRO PRVNÍ VERZI]** Je-li Tournament Edition definitivně zrušena před prvním skutečně zahájeným zápasem kvalifikace nebo Main Draw, získá historický stav `Cancelled` a důvod zůstane uložený. Nevzniknou žádné rankingové body, prize money ani titul.

Všechny její přihlášky a dotčené časové závazky se uvolní bez disciplinární sankce. Tato nově vzniklá dostupnost však neobchází deadline, freeze ani replacement pravidla jiného turnaje: hráč do něj smí vstoupit jen tehdy, pokud jej jeho normální entry nebo replacement workflow ještě dovoluje.

### Postponed

**[ROZHODNUTO PRO PRVNÍ VERZI]** Odložený turnaj zůstává toutéž Tournament Edition se stejným `edition_id` a společnou historií. Pokud už má podle pravidel výše uzamčené oficiální `edition_number`, zachová je; před prvním skutečným zápasem má jen provisional číslo, které se může změnit podle pozdějšího reálného pořadí zahájení. Změna weeků a schedule se uloží jako časově verzovaná změna a nevytváří nový ročník.

Dosavadní přihlášky se automaticky nemažou, ale kvůli novému termínu a možným konfliktům smí všichni hráči své rozhodnutí znovu přehodnotit nebo bez sankce odstoupit.

FAX/Admin při odkladu výslovně zvolí jeden ze dvou režimů a před potvrzením uvidí dopad:

1. `Preserve Field & Draw` — pro kratší či jinak stabilní odklad se zachová původní field, los a Tournament Ranking Snapshot; odhlášení se řeší běžným replacement workflow.
2. `Reopen Entry Process` — při zásadní změně se zruší ještě neodehraná budoucí podoba losu, nastaví nové entry deadlines, vytvoří nový Tournament Ranking Snapshot a turnaj se znovu vylosuje; identita Edition zůstává stejná.

**[ROZHODNUTO]** Mezi těmito režimy není pevná hranice počtu weeků. Jde o výslovné rozhodnutí FAX/Admina podle konkrétní situace, nikoliv automatický přechod po univerzálním časovém prahu.

### Suspended

**[ROZHODNUTO PRO PRVNÍ VERZI]** Již zahájený turnaj, u kterého je reálné pozdější pokračování, může přejít do dočasného stavu `Suspended` místo terminálního `Abandoned`. Dosavadní výsledky i přesný stav právě rozpracovaných zápasů se zachovají a další turnajová simulace se zastaví do formálního obnovení.

Při obnovení pokračuje rozpracovaný zápas ze stejného skóre a zachovaného match/rally logu. Aktuální stamina, focus, fatigue a health se před pokračováním znovu odvodí podle skutečné délky přerušení a průběžných událostí; nic se automaticky neresetuje.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Dlouhé `Suspended` období nezamkne hráčům automaticky všechny mezilehlé weeky. Mohou v nich při splnění běžných pravidel hrát jiné turnaje; po obnovení se znovu vyhodnotí skutečný časový závazek a dostupnost podle 13.6.

Pokud konkrétní hráč při obnovení nemůže pokračovat kvůli zdraví, jeho zápas skončí `RET`. Neodůvodněné odmítnutí nebo nenastoupení se řeší jako `Default`, nikoliv `ABN`; `ABN` je vyhrazen pro vnější příčinu bez zavinění hráčů.

### Abandoned po zahájení

**[ROZHODNUTO PRO PRVNÍ VERZI]** Jestli už zahájenou Tournament Edition nelze dokončit a FAX ji formálně ukončí jako `Abandoned`, všechny dokončené zápasy zůstávají oficiální ve statistikách i H2H. Bez platně dokončeného finále nevznikne automatický šampion ani titul; pouze FAX může výslovným mimořádným rozhodnutím přiznat jiný konečný výsledek nebo titul.

Každý hráč získá nejvyšší rankingovou hodnotu, kterou do okamžiku ukončení skutečně odemkl podle běžného win/BYE/W/O kontraktu. Bez platného finále nikdo automaticky nedostane champion points. Jsou-li prize money nakonfigurované, aktivní hráči dostanou loser payout nejvyššího fyzického stage, kterého skutečně dosáhli; winner payout se bez platného vítěze nevyplatí.

Zahájený zápas, který už nebude obnoven ani dohrán, se uzavře jako `ABN`: zachová částečné skóre, skutečný čas, rally log a vzniklé fyzické následky, ale nemá vítěze, poraženého ani H2H výsledek. Ještě nezahájené zápasy nebo prázdné budoucí sloty nejsou `ABN` zápasovými výsledky; zůstávají pouze neodehrané či zrušené.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Hranici krátkého vnějšího přerušení určuje produktová časová abstrakce, nikoliv reálný počet minut. Přerušení, po němž hra pokračuje ve stejném `Match Day Slotu`, zůstává součástí `In Progress` zápasu a podle situace použije `External Interruption → Yes Let / replay`. Pokračování přesunuté do pozdějšího Match Day Slotu nebo weeku vyžaduje `Suspended`.

**[OTEVŘENO]** Detailní Admin UI, další mimořádné kompenzace a složité přesuny přes hranici sezony. Potvrzené přechody a důsledky `Cancelled / Postponed / Suspended / Abandoned` se tím znovu neotevírají.

**[ROZHODNUTO PRO PRE-ALPHA v72 – HRANICE TURNAJOVÉHO LIFECYCLE]** V první pre-alpha není nutné přerušení či mimořádné nedokončení turnaje, přesun/odklad již oznámené Edition ani její zrušení před startem (`Suspended / Abandoned / Postponed / Cancelled`). Platí i pro ruční akci; starší budoucí kontrakty a historie podpory zůstávají zachované v 13.2 a PAQ-080. Před zveřejněním se kalendář dál může editovat. Krátké zápasové intervaly, zdravotní přestávka, RET, W/O a DQ jednotlivce tím nejsou odloženy. Vnější mimořádné události se v pre-alpha náhodně negenerují; jejich pozdější zavedení může začít explicitní Admin akcí.

**[ROZHODNUTO PRO PRE-ALPHA v72]** Kalendář vychází ze zadaných plánů, opakování Series a explicitních Admin změn. Automatický vznik/zánik turnajů nebo změna kategorií podle úspěšnosti není nutná. Nezavádí se další samostatný mechanismus minimálního počtu přihlášených; platné stávající field/BYE/kapacitní validace trvají a potřeba nové funkce se ověří při testování.

## 13.3 Sezonní kalendář

**[ROZHODNUTO]** Sezonní kalendář lze vytvořit více způsoby:

- ručně,
- ze šablony,
- zkopírováním jiné sezony.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Uživatel může plánovat všechny sezony nastaveného rozsahu Runu, i když je nasimulovaný teprve Season 1 Week 1. Vzdálená budoucnost však nemusí být předem uložena jako desítky plných kopií stejného kalendáře.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Opakující se Tournament Series se do budoucích sezon promítají jako úsporné virtuální `Inherited Plans`. Kalendářový pohled je může zobrazit ve stejných weecích jako předchozí aktivní ročník pomocí průhledného návrhu s odlišným, například přerušovaným, okrajem. Inherited Plan ještě není samostatnou fyzicky uloženou Tournament Edition, nemá vlastní stabilní `edition_plan_id` a nedědí výsledky, přihlášky, los ani odehrané zápasy.

Konkrétní Edition Plan se stabilním `edition_plan_id` z virtuálního návrhu zhmotní teprve při první operaci, která potřebuje vlastní trvalý stav:

- individuální editace či override,
- výslovné samostatné nebo hromadné potvrzení,
- import,
- announcement/publication nebo jiná první operace vyžadující trvalou veřejnou identitu,
- vstup do entries, rozhodování hráčské AI, jiná trvalá reference, simulace nebo Season Transition.

Pouhé prohlížení, filtrování, vyhledávání či preview vzdálené budoucnosti žádný objekt ani ID nevytváří. Bezprostředně před materializací engine znovu vyřeší aktuální dědičnost a validaci. Jedna materializace je atomická: vznikne buď celý platný Edition Plan, nebo nic; chyba nespotřebuje ID ani číslo ročníku a přesně vysvětlí opravu. Následná Tournament Edition se materializuje podle vlastních lifecycle prerequisites a používá odlišné `edition_id`.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Hromadná materializace nejprve provede preflight a oddělí platné návrhy od konfliktů. Po výslovném potvrzení se nezávislé platné návrhy materializují atomicky každý za sebe; konfliktní zůstanou virtuální a viditelně se vypíšou, nic se tiše nepřeskočí. Změní-li se zdroj dědičnosti mezi preview a commitem, engine efektivní hodnoty znovu spočítá, ukáže rozdíl a vyžádá nové potvrzení.

**[ROZHODNUTO][ENGINE INVARIANT]** Samotná materializace nezamyká všechny zděděné sportovní hodnoty. Každé pole sleduje dědičnost až do svého vlastního provozního locku; přesné historické snapshoty se vytvoří v okamžicích určených příslušným kontraktem.

**[ROZHODNUTO]** Konkrétní `Edition Plan` ukládá cílovou sezonu, plánovaný week nebo rozsah weeků a pouze výslovné overrides. Nezměněné hodnoty se dědí; plán nemusí duplikovat celý efektivní objekt předchozího ročníku.

**[ROZHODNUTO]** Běžný plán další sezony vychází z posledního existujícího efektivního ročníku či plánu stejné Series. Pokud Series jednu nebo více sezon vynechala, návrat dědí z posledního skutečně existujícího ročníku, nikoliv z prázdné mezery.

**[ROZHODNUTO]** Pravidla vázaná na cílovou sezonu, zejména bodová tabulka, se vždy vyřeší z `Category × target season`. Nekopírují se slepě z minulé Edition ani z Calendar Package pro jinou sezonu.

Zhmotněná Edition:

- převezme příslušné konfigurační parametry předchozího ročníku nebo časově platné šablony,
- bodovou tabulku Ranked Edition však vždy čte z konfigurace přiřazené kategorie pro cílovou sezonu podle kapitoly 14.1, nikoliv slepě z předchozí Edition,
- dostane sezonu a rok odpovídající cílové sezoně,
- pokračuje pod stejným `series_id`, ale má nové vlastní `edition_id`,
- nezačne se starými přihláškami, losy ani výsledky.

**[ROZHODNUTO]** Jedna Tournament Series může mít v téže sezoně více samostatných Edition Plans a Editions. Každý plán a každá Edition mají vlastní identity podle kapitoly 13.1; přesné validační edge cases a typické použití se mohou dále dopracovat.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Season Transition nepotřebuje ručně připravenou kopii celého budoucího kalendáře. Pokud konkrétní potřebná Edition ještě není zhmotněná, vytvoří ji z tehdy platného Inherited Planu aktivní opakující se Tournament Series. Jednorázové, ukončené nebo pro danou sezonu neaktivní Series se automaticky nevytvářejí.

Admin může u jednoho návrhu zvolit například:

1. `Vytvořit beze změn`,
2. `Upravit a vytvořit`,
3. `Přesunout do jiného weeku`,
4. `Tuto sezonu nepořádat`,
5. `Rozhodnout později`.

**[ROZHODNUTO]** Season Builder nabídne také bezpečné hromadné `Vytvořit všechny nezměněné návrhy`. Před potvrzením ukáže společné preview a případné konflikty.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Změna budoucího kalendáře má dva výslovné scopes:

1. `Only this Edition` – změna platí pouze pro konkrétní ročník,
2. `From this season onward` – změna upraví děděný plán od zvolené sezony dál.

Změna `From this season onward` přepíše pouze dosud děděné budoucí hodnoty. Již existující individuální override konkrétní Edition se tiše neztratí. Impact preview ukáže, které sezony se změní, které explicitní overrides zůstanou zachované a kde vzniká konflikt vyžadující rozhodnutí Admina.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Budoucí část aktivní sezony zůstává editovatelná. Změny již nasimulované minulosti používají obecný branchový a historický workflow z kapitoly 7; nevzniká kvůli nim druhý zvláštní systém.

**[ODLOŽENO]** Zbývající přesné workflow Season Builderu, verzování šablon, detailní texty konfliktních hlášení, UI vzdálených Inherited Plans a opravy už vytvořeného kalendáře. Spouštěče, atomicita a conflict behavior materializace jsou již rozhodnuté výše.

### 13.3.1 Hromadná práce s Tournament Series

**[ROZHODNUTO]** Běžná úprava právě otevřeného turnaje výchozím způsobem mění pouze konkrétní `Tournament Edition`. Změna se automaticky nepropíše do ostatních ročníků stejné Tournament Series.

**[ROZHODNUTO]** Tournament Series lze v Adminu rozbalit do přehledu jejích Editions. V tomto přehledu lze:

- vybrat a hromadně upravit více ročníků,
- kopírovat zvolené vlastnosti z jedné Edition do jiných,
- vybrat přesné cílové Editions i přesné přenášené vlastnosti.

**[ROZHODNUTO]** Každá taková operace nejprve vytvoří editovatelný preview. V něm lze ještě změnit jednotlivé hodnoty, některé cíle vyřadit nebo upravit samostatně a znovu přepočítat validaci. Skutečná data se změní až finálním potvrzením.

**[ROZHODNUTO]** Kopírování vlastností mezi Editions je jednorázový snapshot aktuálních hodnot, nikoliv trvalé propojení. Pozdější změna zdrojové Edition již cílové Editions nezmění.

## 13.4 Délka a fáze turnaje

**[ROZHODNUTO]** Turnaj může přesahovat do více týdnů.

**[ROZHODNUTO]** Každý turnaj má samostatně přiřazené:

- jeden nebo více `Qualification Weeks`,
- jeden nebo více `Main Draw Weeks`.

Main Draw má běžně jeden nebo dva weeky; výjimečně může mít více, například u Team World Championship.

**[ROZHODNUTO]** Turnaj ani Main Draw nemají pevnou maximální délku. Pokud `Main Draw` trvá více než dva weeky, Admin zobrazí neblokující varování s oranžovým vykřičníkem; nejde však o chybu a uložení ani simulace se nezablokují. Qualification Weeks se do tohoto dvouweekového upozornění nepočítají.

**[ROZHODNUTO]** Kvalifikace musí být vždy dokončena před začátkem Main Draw. Qualification Weeks a Main Draw Weeks se však smějí překrývat. Pokud se překrývají, uvnitř společného weeku se nejprve dokončí kvalifikace, určí kvalifikanti a LL a teprve potom začne Main Draw.

Platná je tedy například konfigurace:

- kvalifikace: weeky `10–11`,
- Main Draw: weeky `11–12`.

V překrývajícím se weeku 11 proběhne nejprve zbývající kvalifikace a následně Main Draw.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Kvůli překryvu není nutné rozdělit celý světový engine na přesné hodiny. Turnajový `Match Schedule` však používá zjednodušené denní sloty: jeden `Match Day Slot` představuje jeden hrací den bez konkrétních časů začátku. Pevný počet sedmi slotů pro každý week nebyl rozhodnutý.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Každá Tournament Edition má `Round Schedule` a navazující `Match Schedule`:

- každé kvalifikační i Main Draw kolo dostane jeden denní slot nebo souvislý rozsah denních slotů,
- jedno kolo smí podle velikosti fieldu zabírat více dnů,
- konkrétní zápasy se přiřadí do hracích dnů a uvnitř každého dne dostanou pevné zveřejněné pořadí,
- schedule musí zachovat feeder návaznosti, dokončení potřebné kvalifikace před Main Draw, minimální potřebný odpočinek a ostatní technické prerequisites,
- výchozí schedule engine vytvoří automaticky podle velikosti pavouku, počtu kol, Qualification/Main Draw Weeks a plánované délky turnaje,
- Admin může celý návrh ručně upravit; nevalidní pořadí nelze potvrdit, dokud je neopraví nebo výslovným konzistentním Manual Overridem neupraví všechny dotčené vazby.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Zápasy jednoho dne se simulují postupně ve svém uloženém pořadí. Pozdější zápas proto používá aktuální fatigue, stamina, health a další následky po dřívějších zápasech daného hráče; nejde o množinu současných zápasů se společným slot-start snapshotem.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Automatický scheduler hledá logicky platné a co nejférovější rozložení. Prioritně respektuje feeder vazby, potřebný odpočinek a srovnatelnou recovery obou soupeřů. Bere v úvahu také carryover z předchozího weeku: hráči, který v minulém weeku došel například do finále a hned v dalším weeku začíná jiný turnaj, přidělí první zápas co nejpozději, pokud tím neporuší důležitější vazby. Náhodnost slouží pouze jako tie-break mezi stejně vhodnými platnými variantami.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI][SCHEDULER CONTRACT]** Tvrdé podmínky jsou, v tomto významu, nepřekročitelné:

1. feedery a potřebné výsledky musí být známé; před rozuzlením lze plánovat placeholder, ale skutečný zápas nelze spustit bez obou hráčů,
2. hráč smí standardně odehrát nejvýše jeden zápas v jednom Match Day Slotu,
3. jeho další zápas může začít nejdříve v následujícím Match Day Slotu,
4. kvalifikace musí být dokončená před startem Main Draw,
5. všechna kola se musí vejít do nakonfigurovaných weeků a Round Schedule.

Je-li konfigurace neproveditelná, scheduler nesmí potají vytvořit nespravedlivé pořadí ani porušit tvrdé pravidlo. Vrátí konkrétní chybu a návrh opravy, například prodloužit kolo nebo přidat slot; Admin může změnit konfiguraci, ale ne potvrdit skryté porušení.

Mezi platnými variantami používá scheduler lexikografické fair-rest priority v tomto přesném pořadí:

1. maximalizovat odpočinek hráče, který ho má méně,
2. minimalizovat rozdíl recovery obou soupeřů,
3. zohlednit, kdo odehrál předchozí zápas později,
4. dát kvalifikantovi nebo LL maximální rozumný odpočinek před Main Draw,
5. dát hráči po pozdním kole či finále předchozího weeku co nejpozdější rozumný první zápas,
6. zachovat již publikovaný schedule a měnit nejmenší nutný rozsah,
7. použít uloženou deterministickou náhodnost jen jako tie-break mezi jinak stejně vhodnými platnými variantami.

Ranking, seed, národnost ani popularita nesmějí samy vytvářet odpočinkovou výhodu.

**[ROZHODNUTO]** Vygenerované pořadí se uloží při potvrzení schedule a při spuštění simulace se znovu náhodně nehází. Viewer ukazuje pevné pořadí zápasů uvnitř dne bez slibovaných přesných časů.

**[ROZHODNUTO]** Schedule se zveřejní po potvrzení. Pozdější změny se viditelně označí a engine při odhlášení, náhradě nebo jiné změně zachová co největší část již publikovaného pořadí; přepočítá pouze nejmenší nutný dotčený rozsah.

**[ROZHODNUTO]** Budoucí zápasy lze plánovat pomocí feeder placeholderů, například `vítěz zápasu 12` proti `vítězi zápasu 13`. Takový zápas je do určení hráčů provisional; po jejich určení se potvrdí, nebo se minimálně přesune, pokud to vyžaduje odpočinek či jiná platná vazba.

`Match Day Slot` je turnajová plánovací jednotka a není totožný s globálním `Simulation Slot` z kapitoly 6.6 ani s interním procesním oknem entries či losu z kapitoly 6.7.

**[ODLOŽENO]** Přesné hodiny, číselná délka či kapacita slotů, složité odklady a přeložení, venue logistika, paralelní kurty, mimořádné změny schedule a číselné kvalifikační bodové tabulky. Tvrdé podmínky a pořadí fair-rest priorit jsou již rozhodnuté; základ jedné Q stage hodnoty a jejího přičtení k Main Draw složce je rozhodnutý v kapitole 18.1.

## 13.5 Kurty a venues

**[POZDĚJI]** První verze nebude rozlišovat herní podmínky kurtů ani jejich vliv na stylový matchup. Rychlost či pomalost prostředí, odskok, glass/classic court, arenas, kapacity a další venue charakteristiky mohou přijít v některé pokročilejší verzi enginu.

## 13.6 Paralelní turnaje

**[ROZHODNUTO]** V jednom weeku může současně probíhat více turnajů; počet souběžných turnajů nemá pevný maximální limit.

**[NOVĚ ROZHODNUTO PRO PRE-ALPHA v70 – NAHRAZUJE PLOŠNÝ WEEK TOURNAMENT LOCK]** Engine automaticky nezakáže přihlášku či další start jen proto, že jde o dva turnaje téhož weeku. Rozhoduje skutečná časová dostupnost hráče, návaznost jeho zápasů a proveditelnost přesunu. Nikdo nemůže řádně odehrát dva skutečně kolidující zápasy. Nedořešené vícenásobné závazky jsou současně disciplinární problém podle 15.1 a 20.1; fyzická proveditelnost sama neruší pozdní odhlášení ani vzniklé podezření.

Příklad potvrzený uživatelem: hráč první den v turnaji A prohraje a stihne cestu i svůj první zápas druhý den v B. Druhý start se plošně nezablokuje, ale rychlé vyřazení následované druhým turnajem se automaticky prověří jako podezřelá situace a může dostat menší postih podle účinné policy. Nenastoupení kvůli jinému turnaji je závažnější. Prověření není automatický důkaz úmyslné prohry.

**[ROZHODNUTO]** Entry objekt může používat podmíněný stav `Still Competing`. Pokud hráč skutečně pokračuje v původní akci a další závazek nemůže splnit, včas a správně označené podmíněné odstoupení zůstává omluvenou cestou; dřívější předpoklad zákazu celého weeku se nepřenáší do nové dostupnosti.

**[ROZHODNUTO]** Zjednodušená kontrola přesunu používá místa a dostupné Match Day/Simulation Slots. Stejná země sama proveditelnost nezaručuje a jiná ji nevylučuje. Detailní lety, trasy a víza se nesimulují; proveditelný přesun vytváří Travel Load podle 5.5. Turnaj kvůli individuálnímu programu automaticky nepřesouvá kola; explicitní konzistentní Admin/FAX výjimka se audituje.

**[OTEVŘENO / K TESTOVÁNÍ]** Přesné prahy dostupnosti a travel, sankční sazby, důkazní pravidla podezřelé prohry a jemné výjimky se kalibrují. Starší Week Tournament Lock je historická policy, nikoliv nynější povinný plošný zákaz. Migrace implementace nesmí zpětně přepsat starší uložené výsledky a tehdy použitá pravidla.

## 13.7 Prestiž turnaje

**[PROZATÍMNÍ]** Každá Tournament Series může mít vlastní časově proměnlivé `Prestige Score`, které vyjadřuje dlouhodobou reputaci turnaje odděleně od jeho formální kategorie, rankingových bodů, prize money a momentální síly startovního pole. Dva turnaje stejné kategorie, například dva Silvery, tak mohou mít rozdílnou prestiž a rozdílnou schopnost přilákat hráče.

**[PROZATÍMNÍ]** Category Package může pro každou kategorii dodat typickou výchozí hodnotu. Pokud Admin při založení Tournament Series vlastní prestiž nezadá, použije se tato hodnota jako počáteční default; nejde o trvalé živé propojení ani o povinně stejnou prestiž všech turnajů kategorie.

**[PROZATÍMNÍ]** Prestiž se má v čase měnit postupně podle historie a významu turnaje. Admin ji může ručně upravit nebo zamknout. Změna kategorie Tournament Series prestiž okamžitě neresetuje: povýšení ani sestup nemažou vybudovanou reputaci a nová kategorie ji může ovlivňovat pouze postupně.

**[PROZATÍMNÍ]** Konkrétní Tournament Edition může vedle dlouhodobé prestiže Series získat dočasný kontextový bonus nebo postih, aniž by se jednorázová mimořádná Edition automaticky stala novou trvalou reputací celé Series.

**[PROZATÍMNÍ, SLABÝ SMĚR]** Vedle obecného Prestige Score může později vzniknout individuální `Tournament Appeal`, který pro konkrétního hráče skládá prestiž, body, prize money, kalendář, únavu, cestování, domácí prostředí a další osobní priority. Tento název, existence jedné souhrnné hodnoty i její matematika zatím nejsou pevně rozhodnuté.

**[PROZATÍMNÍ]** Admin má pracovně vidět přesnou interní hodnotu prestiže. Viewer ji má spíše vyjadřovat slovní úrovní, pořadím turnajů a historickým vývojem než vydávat interní číslo za oficiální veřejnou veličinu.

**[ODLOŽENO]** Číselná škála, defaulty kategorií, vstupní faktory, tempo růstu a poklesu, ochrana před samoposilující smyčkou silné pole → prestiž → silné pole, pravidla Edition modifieru, dopad na entry AI a přesný Admin/Viewer layout.

## 13.8 Lifecycle Tournament Edition

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI][LIFECYCLE CONTRACT]** Stav Tournament Edition se odvozuje z její skutečné historie a dokončených událostí; není to libovolný štítek. Edition má současně tři autoritativně provázané vrstvy.

1. **Hlavní lifecycle:** `Draft → Scheduled → In Progress → Completed` s výjimečnými větvemi. Nepoužitý soukromý Draft lze odstranit; soukromý nepoužitý `Scheduled` se smí vrátit do Draftu, pokud ztratí prerequisites. `Scheduled → Postponed / Cancelled`, `Postponed → Scheduled / Cancelled`, `In Progress → Suspended / Abandoned` a `Suspended → In Progress / Abandoned`. `Completed / Cancelled / Abandoned` jsou terminální. Veřejná nebo datově použitá Edition se nesmí vrátit do Draftu; změna terminální minulosti vyžaduje branch/historical workflow.
2. **Komponentní stavy:** Entries používají přesně `Not Open → Main Entry Window Open → Qualification Entry Window Open → All Entries Closed → Finalized`; Entry List `Not Published → Published`; Draw `Not Created → Draft → Published → Locked`; Qualification `Not Applicable / Not Started → In Progress → Completed`; Main Draw `Not Started → In Progress → Completed`. Fáze, kola a zápasy mají vlastní stav. Auditované `Reopen Entry Process` po Postponed smí znovu otevřít entry workflow v nové veřejné verzi.
3. **Public Stage:** `Hidden → Announced → Entries Open → Entries Closed → Entry List Published → Draw Published → Qualification → Main Draw → Completed`; nepoužitelné kroky se přeskočí. Výjimečně se zobrazí `Postponed / Suspended / Cancelled / Abandoned`.

Ve fázi Qualification Entry Window Viewer ukazuje srozumitelné `Entries Open` a doplněk `Qualification entries only`; Admin vidí přesný komponentní stav. Viewer vždy vidí jen veřejný stav platný v prohlíženém historickém bodě. Admin navíc vidí deadlines, freezes, závislosti, chybějící prerequisites a varování. Stav se mění výslovnou doménovou akcí, například `Publish Draw`, `Postpone`, `Cancel` nebo `Resume`, která provede odpovídající data a audit; ne prostým raw dropdownem. Přesné délky obou entry oken tím nejsou rozhodnuté a zůstávají v `PAQ-083`.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Neúplný Draft lze uložit. Chybějící údaje jsou zřetelně označené, ale neblokují nesouvisející práci. Přechod do `Scheduled`, otevření přihlášek, vytvoření losu nebo simulace se povolí teprve tehdy, když jsou platné všechny prerequisites relevantní pro právě prováděnou operaci. Chyba používá červený operation-scoped vykřičník, přesně vysvětlí, co chybí a jak to opravit, a neblokuje jiné nezávislé části Runu.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Čistě interní nepoužitý Edition Plan nebo Draft lze odstranit z aktivního kalendáře. Samotná potvrzená změna zůstane dohledatelná v Audit Logu a historii verzí. Jakmile však byla Edition veřejně oznámena nebo už má přihlášky, los či zápasy, nesmí z aktuální historie beze stopy zmizet; musí se vyřešit odpovídající lifecycle akcí, například `Cancelled`, `Postponed`, `Suspended` nebo `Abandoned` podle skutečného stavu.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Každá Tournament Edition je výslovně `Ranked` nebo `Unranked`. Běžná nová Edition má výchozí status `Ranked`; Admin ji musí výslovně označit jako `Unranked`. Bodová kategorie sama tento status neurčuje. Category/World Package však může určit konkrétní typ soutěže jako předem `Unranked Only`; takovou Edition nelze v žádném ročníku změnit na Ranked. Všechny ostatní typy používají běžný Ranked default a jejich konkrétní Edition může mít povolený override podle následujících pravidel.

`Ranked` Edition musí mít před oznámením, zveřejněním hráčům, otevřením entry rozhodování a simulací kompletní bodovou tabulku všech relevantních kvalifikačních a Main Draw výsledků. Neúplná Ranked Edition může existovat pouze jako interní Admin Draft; Viewer ani hráčská AI ji nesmějí vidět nebo použít při volbě turnaje. Prize money v první verzi povinným prerequisite nejsou.

**[ROZHODNUTO PRO PRVNÍ VERZI]** U běžné neveřejné Draft Edition lze status před announcementem opravit oběma směry. Jakmile byla Edition veřejně oznámena jako Unranked, nesmí být změněna na Ranked. Oznámenou Ranked Edition lze před prvním zápasem změnit na Unranked pouze výslovným veřejným `Tournament Update` nebo rozhodnutím FAX/Admina s impact preview a přepočtem všech relevantních dopadů.

Od prvního skutečně zahájeného zápasu včetně kvalifikace je normální změna statusu uzamčená. Povoleno je už jen mimořádné odebrání statusu `Ranked → Unranked` rozhodnutím FAX; vyžaduje důvod, veřejný update, Audit Log a přepočet bodových dopadů. Opačná změna `Unranked → Ranked` je po zahájení zakázaná.

Pokud FAX odebere Ranked status až po skončení turnaje, dřívější historické rankingové snapshoty, losy, rozhodnutí hráčů a odehrané události zůstávají tak, jak byly v daném čase skutečně známé. Od účinného bodu rozhodnutí se turnajové body odstraní z nových rankingových výpočtů; minulá simulovaná historie se zpětně nepřepisuje.

**[ROZHODNUTO]** `Unranked` Edition bodovou tabulku nepotřebuje a její výsledek nevstupuje do MSA rankingu ani Best N. Všechny ostatní sportovní následky jsou plnohodnotné: zápasy ovlivní stamina, fatigue, health/injuries, formu a development a zapisují se do statistik, titulů, rekordů, H2H a historie.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Admin mění lifecycle pouze explicitní doménovou akcí, například `Cancel`, `Postpone`, `Resume`, `Publish Draw`, `Edit Result` nebo `Force Resolve`. Akce ověří povolený přechod, u výjimek vyžádá důvod, ukáže dopad a zapíše Audit Log; raw dropdown nesmí obcházet stavový kontrakt.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Rozběhnutý turnaj nelze jednoduše přeskočit a pokračovat, jako by neexistoval. Musí být buď dočasně `Suspended` a později obnoven, nebo formálně ukončen jako `Abandoned`; předstartovní zrušení používá `Cancelled` a přesun termínu `Postponed`. Odehrané výsledky, nedokončené zápasy, body, prize money, tituly, hráčské locky a historie se vyřeší podle kapitoly 13.2 a změna vytvoří odpovídající World Event i Audit Log.

## 13.9 Veřejná znalost turnaje a announcement

**[ROZHODNUTO PRO PRVNÍ VERZI]** Každá Tournament Edition má uložený přesný efektivní `announcement_week`, tedy historický bod, od kterého je její existence veřejně známá současně Vieweru i hráčské AI. Admin může interní Draft vidět a upravovat dříve, ale Viewer ani AI hráčů před zveřejněním nesmějí využít skrytou Admin informaci.

V první verzi používají Viewer i všichni hráči stejné veřejné datum. Případné budoucí oddělení soukromého oznámení hráčům od veřejného announcementu je až pozdější rozšíření.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Prvotní oznámení se zveřejní při Week Transitionu, který otevře určený week. Vznikne autoritativní veřejný World Event a teprve od tohoto bodu může Viewer Edition zobrazit a hráčská AI s ní počítat.

Přesný `announcement_week` se předvyplní v tomto pořadí:

1. explicitní override konkrétní Tournament Edition,
2. výchozí announcement week nebo lead time její Tournament Series,
3. typický fallback příslušné kategorie.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Announcement musí být nejméně jeden celý week před nejčasnější skutečnou provozní událostí dané Edition. Počítá se zejména otevření kteréhokoli Entry Window, nabídka wildcard, veřejná deadline nebo publikace entry listu, los a první zápas. Samotné interní vytvoření či editace Admin Draftu se za provozní událost nepočítá. Neplatná kombinace používá červený operation-scoped problém a vysvětlí nejbližší povolený week.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI][PUBLIC VERSION CONTRACT]** Každá pozdější veřejně podstatná editace dostane vlastní public timing:

- `Before Announcement` znamená, že změna je součástí prvního zveřejněného stavu a veřejnost nikdy neuvidí předchozí interní hodnotu,
- konkrétní publication week znamená, že od začátku tohoto weeku vznikne nová veřejná verze a `Tournament Update`; do té doby Viewer i hráčská AI znají pouze poslední zveřejněnou verzi.

Naplánované budoucí změny vidí před účinností pouze Admin. Více veřejných změn se stejným publication weekem lze sloučit do jednoho srozumitelného Tournament Update, ale jednotlivé editace zůstávají oddělené v Audit Logu. Čistě interní technická oprava bez veřejného dopadu potřebuje audit, nikoliv Tournament Update.

**[ROZHODNUTO][ENGINE INVARIANT]** Po skutečném announcementu už nelze v současné historii zvolit `Before Announcement`; taková alternativa vyžaduje návrat před veřejnou událost a branch/regeneraci. Změna přiřazená do již běžícího weeku po jeho začátku se stává `Emergency Update`, účinným na nejbližší bezpečné hranici simulace, a vyžaduje důvod. Nikdy zpětně nepřepočítá dřívější rozhodnutí ani historii; hráčská AI reaguje až od okamžiku veřejné znalosti.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Historický Viewer vždy čte právě tu veřejnou verzi Edition, která byla v daném weeku skutečně známá. Admin současně umí dohledat interní pending verze, public timing, World Event a jednotlivé auditované změny.

**[ROZHODNUTO][ENGINE INVARIANT]** Chce-li Admin po první veřejné události vytvořit alternativní historii, ve které turnaj nikdy nevznikl, nejde o obyčejné smazání. Engine použije obecný branch/historical workflow: vrátí se do bodu před první veřejnou událostí, odstraní plán v této časové linii a znovu nasimuluje všechny kauzálně navazující následky. Původní branch zůstane zachovaná nebo jinak bezpečně obnovitelná. V současné historii se bez takového návratu používá pravdivý stav `Cancelled` nebo jiný odpovídající lifecycle výsledek.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Hráčská AI plánuje pouze podle turnajů a změn, které už byly v jejím historickém bodě skutečně veřejně potvrzené. Nesmí číst skryté Edition Plans ani budoucí announcement nastavený pouze v Adminu.

**[POZDĚJŠÍ VERZE, SMĚR]** Pokročilejší hráčská AI může z veřejné historie, pravidelnosti, stability termínu a významu Tournament Series vytvářet vlastní pravděpodobné očekávání, že se turnaj uskuteční v podobném období i další sezonu. Větší tradiční akce mohou být očekávány silněji a pravidelné menší akce s menší jistotou. Nejde o potvrzenou znalost ani přístup ke skrytému plánu; přesná inteligence, matematika a dopad na program se budou rozvíjet až v dalších verzích.

---

# 14. Turnajové kategorie a sezonní pravidla

**Rozsah kapitoly:** schopnost definovat tour, kategorie a sezonní parametry je funkčnost enginu. Veškeré konkrétní názvy, hierarchie a hodnoty v této kapitole jsou pouze **Official Run default/test configuration** a mohou se mezi Runy i sezonami změnit.

## 14.1 Kategorie řízené balíčkem

**[ROZHODNUTO V PRINCIPU]** Seznam a identity Competition Systems, volitelných Tours a kategorií může do Runu dodat Category Package nebo je může Admin vytvořit ručně. Jejich hierarchie a stabilní číselné identity se řídí kapitolou 4.6.

**[ROZHODNUTO][ENGINE INVARIANT]** Kategorie mohou v průběhu historie vznikat, měnit se, být deaktivovány nebo nahrazeny. Od určité sezony se může změnit i celý kategoriální systém. Kategorie, která už byla použita, se nesmí tvrdě smazat ani odstranit z historie.

**[ROZHODNUTO][ENGINE INVARIANT]** Každá kategorie má stabilní `category_id`. Pokud se po přestávce vrátí skutečně tatáž historická kategorie, může se znovu aktivovat pod stejným ID; pokud jde o novou kategorii pouze se stejným nebo podobným názvem, dostane nové ID.

**[ROZHODNUTO]** Sezonní stav kategorie určuje právě jeden Competition System, nejvýše jednu Tour, `display_order` a případný `tier_rank`. Tyto hodnoty se do další sezony standardně dědí, ale reorganizace je smí změnit bez přepsání minulosti. Tier se porovnává jen mezi sourozenci; speciální nesrovnatelná kategorie může používat `tier_rank = null`. Podrobnosti a odložená otázka shodných tierů jsou v kapitole 4.6.

**[ROZHODNUTO]** Běžná změna kategorií nebo celého systému nabývá účinnosti od začátku nové sezony. Simulace smí takovou systémovou změnu provést pouze mezi sezonami.

**[ROZHODNUTO][ENGINE INVARIANT]** Admin může výjimečně vynutit změnu od konkrétního weeku uprostřed sezony. Operace musí mít silné varování, preview dopadů, zachovat již vzniklou historii a řídit se obecnými pravidly pro změnu minulosti a regeneraci dotčené budoucnosti.

**[ROZHODNUTO V PRINCIPU]** Pravidla konkrétní kategorie se mohou mezi sezonami měnit.

Měnit se mohou zejména:

- bodové tabulky,
- prize money,
- velikost hlavního pavouku,
- velikost a formát kvalifikace,
- další sezonní parametry.

**[ROZHODNUTO]** Bodová tabulka kategorie je vždy konfigurací konkrétní kategorie v konkrétní sezoně, nikoliv jednou bezčasou hodnotou kategorie. Ranked Tournament Edition přiřazená této kategorii převezme tabulku platnou pro svou sezonu.

**[ROZHODNUTO]** Při vytvoření nové sezony se sezonní bodová tabulka každé pokračující kategorie předvyplní efektivní tabulkou bezprostředně předchozí sezony. Admin ji může pro novou sezonu samostatně změnit; změna nesmí zpětně přepsat tabulku, výsledky ani rankingové snapshoty starší sezony.

**[ROZHODNUTO]** Jsou-li prize money v daném Runu nakonfigurované, jejich tabulky se mohou během let měnit. FAX koncepce viz FAX Master §19.1.

**[ROZHODNUTO]** Velikost hlavního pavouku nebo kvalifikace se může mezi sezonami výjimečně změnit.

**[PROZATÍMNÍ]** Kategorie mohou mít vlastní barvy, badges nebo stickery. Vizuální systém se ještě potvrdí.

**[ROZHODNUTO PRO SOUČASNOU VERZI]** Turnajová loga nejsou potřeba; mohou přijít později.

**[OTEVŘENO]** Přesná datová reprezentace deaktivace a reaktivace, Admin UX, validace kompatibility a hranice toho, kdy je návrat ještě tatáž kategorie a kdy už nová identita.

## 14.2 Současný oficiální testovací katalog tour a kategorií

> FAX-specific nastavení: [FAX Master](FAX_MASTER_VISION.md), §14.2. Původní číslo zachováno pro dohledatelnost.

## 14.3 Rozsah detailní simulace tour

> Předvolby a sportovní pravidla FAX viz [FAX Master](FAX_MASTER_VISION.md), §14.3. Rozsah referenční FAX sezony v rozhodnutí v70 je historicky označená předvolba; případné novější rozhodnutí o fixture se musí ověřit, nejde o obecný limit.

**[ROZHODNUTO V PRINCIPU PRO PRE-ALPHA]** Nižší soutěže mají automaticky generovaný souhrnný výsledek: účastníky, konečné umístění/stage, body, titul a případné prize money. Výsledky vstupují do společného rankingu a hráčské historie; souhrnná simulace vytváří přiměřené zatížení a cestovní/časové důsledky. Obsazenost se odvíjí od skutečně dosažených kol a jejich dnů, nikoliv od fiktivního kompletního zápasového logu. Admin smí výsledky auditovaně upravit. Přesná matematika, datové schéma a podoba souhrnů se doladí při testování.

**[ENGINE INVARIANT]** Souhrnný výsledek je označený svým původem. Nevytváří smyšlené jednotlivé zápasy, rally, skóre ani H2H soupeřů. V rámci jedné Edition se sportovní, bodové a finanční následky nezapočtou dvakrát. Rozsah plné/souhrnné simulace je konfigurovaný; FAX pre-alpha volba není univerzální zákaz jiným Runům.

**[ROZHODNUTO]** Tournament Test Lab umí plně zkoušet i soutěž z nižší Tour, vymyšlenou soutěž a nestandardní formát. Tato schopnost Labu není závazkem plně simulovat celou nižší Tour v FAX Runu. Konkrétní rozsah FAX akceptačního průchodu viz §31.1 a FAX Master §14.3/26.

---

# 15. Přihlášky, kvalifikace a losy

**Rozsah kapitoly:** entry, qualification a draw engine, stabilní sloty, validace, preview a audit jsou funkčnost enginu. Konkrétní timing, kapacity, počty seedů, rozmístění, BYE, qualification formáty a automatické replacement policy jsou **Official Run defaulty**, které lze podle podporované konfigurace změnit v Category/Season/Tournament nastavení. Bezpečnostní a historické invarianty Adminu zůstávají globální.

## 15.1 Entry systém

**[ROZHODNUTO – GEN II, pravidla z #2471 a #2477]** Po přidělení Main a kvalifikačních divokých karet se ověří skutečná obsaditelnost podle pravidel BYE dané edice. Pokud po platných přesunech nestačí uchazeči, edice skončí s doloženým výsledkem `insufficient_applications`. Chybná nominace, duplicitní hráč nebo porušení povinné rezervy v1 zůstává chybou. Jde o ověření obsaditelnosti po zohlednění povolených BYE (§15.2). Nevzniká tím další minimální kvóta přihlášek ani obecný mimořádný postup `Cancelled` (§13.2 a §31.28, body 18–19). Důsledky pro Finals a Season Transition určuje §26.1.

U nominací podle pozic ve startovním poli Main i kvalifikace je výchozí `reviewed_initial_wc_field_positions.v1`. Pouze při výslovné volbě `reviewed_initial_wc_field_positions.v2` se ze schváleného pořadí vyberou dostupné rezervy do stanoveného maxima. Verze pozičních nominací neurčuje verzi jmenovitých nominací. Při losu se uloží neměnný historický doklad o výchozím seznamu a jeho původu. Pozdější výslovná a auditovaná změna pořadí rezerv podle §15.1 původní doklad nepřepíše. Dříve uložené volby se nemění. Viz [#2471](https://github.com/Jasmetk0/squash-tour-beta/pull/2471) a [#2477](https://github.com/Jasmetk0/squash-tour-beta/pull/2477).

*Příklad.* Při plně obsazené Q192 bez další dostupné rezervy může v2 potvrdit prázdný seznam rezerv. V1 se 32 povinnými pozicemi tutéž volbu odmítne.

**[CÍLOVÁ FUNKCE]** Turnaje mají vlastní entry pravidla, uzávěrky, priority listy, kvalifikace, main draw a případné náhrady.

**[ROZHODNUTO]** Turnaj používá dvě navazující přihlašovací fáze:

1. `Main Entry Window` – hlavní přihlašovací okno, do něhož se hlásí naprostá většina hráčů; přihláška platí pro turnaj jako celek,
2. `Qualification Entry Window` – následné kvalifikační přihlašovací okno, v němž se mohou přihlásit další hráči a již zařazení hráči se mohou odhlásit.

Hráč z hlavního okna, který se nevejde přímo do Main Draw, automaticky zůstává v kvalifikačním seznamu nebo pod jeho čarou. Nemusí kvalifikaci znovu potvrzovat; pokud ji nechce hrát, musí se odhlásit.

**[ROZHODNUTO]** Po uzavření Qualification Entry Window tvoří všichni přihlášení jeden souvislý prioritní seznam seřazený podle Tournament Ranking Snapshotu:

1. přímí účastníci Main Draw,
2. účastníci kvalifikace,
3. hráči pod kvalifikační čarou.

Horní část kvalifikačního seznamu zároveň funguje jako pořadí pro případný posun do Main Draw. Pokud se před příslušným cut-offem uvolní místo, postupuje nejvýše postavený oprávněný hráč kvalifikačního seznamu.

**[ROZHODNUTO]** Hráč přihlášený až v Qualification Entry Window může být podle svého rankingu zařazen na libovolné odpovídající místo kvalifikačního seznamu. Pokud je například světová desítka nejvýše postaveným hráčem kvalifikace a následně se uvolní Main Draw místo, má přednost před hráčem číslo 70. Hlavní uzávěrka mu nezaručila původní Direct Acceptance, ale pozdní kvalifikační přihláška mu neodebírá rankingovou prioritu pro pozdější posun.

**[ROZHODNUTO]** Každý turnaj má právě jeden `Tournament Ranking Snapshot`, který platí pro celý jeho entry a draw proces, zejména pro:

- rozdělení Main Draw / Qualification / Reserves,
- pořadí všech přihlášených včetně hráčů z Qualification Entry Window,
- posouvání náhradníků,
- nasazení Main Draw i kvalifikace,
- rankingová kritéria LL.

Novější ranking vydaný během procesu tento snapshot automaticky nenahrazuje. Výslovný postpone režim `Reopen Entry Process` původní proces uzavře a vytvoří pro celý nový entry/draw proces jeden nový efektivní snapshot; starý se zachová pouze v historii a oba se nikdy současně nepoužívají pro tutéž aktivní verzi fieldu či losu.

**[ROZHODNUTO]** Výchozím Tournament Ranking Snapshotem je oficiální ranking po dokončení weeku bezprostředně před weekem, ve kterém končí Main Entry Window, tedy `Main Entry Closing Week − 1`. V Adminu lze pro konkrétní turnaj nastavit jiný existující rankingový snapshot.

**[ROZHODNUTÝ VÝCHOZÍ TIMING PRO PRE-ALPHA v70]** Konkrétní weeky a délky Main a Qualification Entry Window lze změnit u jednotlivého turnaje. Výchozí hodnoty a příklad Official FAX viz [FAX Master](FAX_MASTER_VISION.md), §15.1. Navazující stabilizace, odhlášení, WC a příprava losu zůstávají součástí tohoto workflow.

**[ROZHODNUTO PRO NÁHRADNÍKY]** Po vyčerpání všech lucky loserů se oslovují dostupní hráči, kteří byli do turnaje přihlášení, ale nevešli se ani do kvalifikace. Jejich pořadí určuje stejný rankingový snapshot jako vstup a nasazení turnaje. Nedostupný hráč nebo hráč odmítající účast se přeskočí.

**[ROZHODNUTO V PRINCIPU]** Hráč, který splňuje přímý vstup podle rankingu, není vedený jako wildcard. Nepotřebovaná WC se může přidělit jinému hráči nebo zůstat nevyužitá.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Uvolněné nebo nově nepotřebné místo vyhrazené pro WC se nejprve přidělí příslušné dostupné `Reserve Wild Card` (`RWC`) podle uloženého pořadí rezerv. Rezerva zůstává ve stavu `Available`, dokud ji skutečně nevyužije, neodstoupí nebo neztratí eligibility; nejde o jednorázovou nabídku, jejíž nepoužití by ji automaticky vyřadilo. Teprve po vyčerpání dostupných WC rezerv se slot řeší běžným zdrojem náhrady platným pro danou fázi.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Dostane-li se původní držitel WC do fieldu přímo podle Tournament Ranking Snapshotu, WC se mu automaticky odebere a může přejít na další dostupnou WC rezervu. Aktivní draw badge už ukazuje jeho skutečný přímý status, ale historický entry objekt trvale uchová, že mu byla WC dříve přidělena. Samostatná akce výslovného přijetí WC ani RWC se nepoužívá; definitivní přidělení do fieldu je implicitním přijetím a hráč může následně použít běžné odstoupení.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Více změn WC, RWC, přímých přijetí a navazujících posunů vzniklých v jednom procesním okně se přepočítá atomicky ze společného stavu před oknem. Technické pořadí jednotlivých záznamů nesmí změnit, kdo získá přímé místo, WC nebo rezervní prioritu.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Každá přihláška je samostatný historický objekt `Tournament Entry/Application`; nepřepisuje se pouze aktuální buňka na hráči ani se starý záznam nemaže. Objekt uchovává identitu hráče a Edition, čas vzniku, původ rozhodnutí a historii změn stavu, pracovně například `Submitted → Main Draw / Qualification / Reserve / Outside Cut → Withdrawn`. Přesný konečný katalog názvů se ještě dořeší.

Viewer v každém historickém weeku vidí pouze tehdy veřejné stavy přihlášek a entry listů. Admin navíc vidí interní stav, celý status history a Audit Log.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Po úspěšném dokončení každého entry decision slotu se aktuální předběžný entry list zveřejní hráčským AI i Vieweru. Kandidátní rozhodnutí vznikající uvnitř právě běžícího slotu zůstávají skrytá až do společného dokončení; nikdo nesmí reagovat na částečný technický mezistav. Zveřejnění seznamu nemění předběžnou přihlášku na neodvolatelný závazek a Viewer musí její stav označit pravdivě.

**[ROZHODNUTO PRO PRVNÍ VERZI]** V jednom entry decision slotu vyhodnotí všechny hráčské AI své rozhodnutí nad stejným zmrazeným snapshotem ze začátku slotu. Později technicky zpracovaný hráč proto nevidí přihlášky dříve zpracovaných hráčů z téhož slotu. Kandidátní rozhodnutí se použijí společně až na konci slotu; až následující slot může reagovat na nový veřejný či interně dostupný stav entry listu.

**[ROZHODNUTO PRO PRVNÍ VERZI]** V každém nakonfigurovaném entry decision slotu hráčská AI společně přehodnotí všechny tehdy veřejně známé možnosti příslušných weeků. Může ponechat, přidat nebo odebrat předběžnou přihlášku a změnit priority; jednotlivé turnaje nesmí být rozhodovány izolovaně v náhodném technickém pořadí. První verze smí používat jednoduchou rozumnou AI a její přesné faktory, váhy, náhodnost i celková chytrost se budou v dalších verzích kalibrovat a zlepšovat.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Hráčská AI při tomto porovnávání neopomíjí Unranked turnaje. Jejich bodový přínos je přesně nula, ale mohou být atraktivní prestiží, prize money, možností získat titul, reprezentovat zemi nebo jinou hráčovou motivací. Přesné váhy těchto důvodů a individuální chování AI zůstávají otevřené pro pozdější kalibraci.

**[ROZHODNUTO]** Engine nemá pevný početní limit souběžných předběžných nebo podmíněných přihlášek jednoho hráče. AI je omezuje jejich smysluplností, eligibility a konflikty; skutečné závazky musí vyřešit podle dostupnosti, cestování a disciplinární policy v 13.6 a 20.1.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Více kolidujících přihlášek lze během otevřeného procesu dočasně ponechat. Okamžik, od kterého je nevyřešený konflikt sankcionovaný, se řídí skutečným stavem hráče v obou fieldech:

- pokud je přijatý do Main Draw obou akcí téhož weeku, nevyřešený konflikt je po uzavření Main Entry Window už pozdní a sankce může s dalším prodlením růst,
- pokud není přijatý do Main Draw ani jedné akce, může konfliktní volbu dál řešit v navazujícím Qualification Entry Window,
- pokud je v Main Draw jedné akce a mimo Main Draw druhé, může během Qualification Entry Window opustit tu, do jejíhož Main Draw se nedostal,
- po příslušné uzávěrce roste závažnost podle délky prodlení a škody způsobené dotčeným turnajům.

Po relevantní uzávěrce engine na konfliktní závazky automaticky upozorní a vyzve k jejich vyřešení. Rozhoduje skutečný průběh, čas a travel podle 13.6, nikoliv plošný zákaz dvou turnajů téhož weeku. Rychlé pozdní odhlášení znamená menší závažnost než no-show kvůli druhé akci; lze vytvořit i více samostatných provinění. Engine automaticky nezachraňuje předem zvolený „prioritnější“ turnaj. Přesné sankce jsou historicky verzovanou policy podle kapitoly 20.

**[ROZHODNUTO PRO PRE-ALPHA v70]** `Final Commitment Deadline` nadále odlišuje předběžný a potvrzený závazek, ale nezavádí automatický zákaz celého weeku po odstoupení. Dostupnost a skutečné kolize řeší 13.6; pozdní změny, omluvy a následky se vyhodnotí podle účinné disciplinární policy. Přesné umístění deadline a výjimky zůstávají otevřené. Zrušení, odklad a dlouhé přerušení uvolňují dotčené skutečné závazky bez automatické sankce.

**[ROZHODNUTO PRO PRE-ALPHA v73 – FINAL COMMITMENT]** Výchozí `Final Commitment Deadline` je konec Qualification Entry Window; Admin jej může u konkrétní Tournament Edition změnit. Předběžná účast se tím stává potvrzeným závazkem. Odhlášení zůstává možné i později: závažnost a případný trest rostou s prodlením a skutečným dopadem, zatímco dobře odůvodněné a uznané odhlášení může být zcela bez trestu. Přesné sazby a posouzení se kalibrují podle disciplinární policy. Tento deadline neposouvá dřívější okamžik posuzování konfliktu dvou Main Draw přihlášek po Main Entry Closing. Nezavádí plošný week lock; dostupnost a kolize řeší 13.6.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Ruční Admin změna přihlášky má dvě varianty:

- `Jednorázová změna` – v následujícím entry decision slotu ji hráčská AI smí znovu přehodnotit,
- `Uzamknout rozhodnutí` – AI ji nesmí změnit do ručního odemčení nebo do předem nastaveného konce platnosti zámku.

Obě varianty nesou Manual provenance, správný historický čas a Audit Log.

**[ODLOŽENO / K TESTOVÁNÍ]** Přesná eligibility, další povinné turnaje, číselné sankční prahy, detailní AI optimalizace a zbývající obecné cut-offy posunů. Final Commitment default i možnost Edition změny jsou rozhodnuté v73. RWC pořadí navrhuje turnajová AI s možností explicitní Admin změny podle pravidla níže; AI váhy se kalibrují. Priorita dostupné RWC, její trvající dostupnost, odebrání WC při přímém vstupu, historie a atomicita trvají.

**[ROZHODNUTO PRO PRE-ALPHA v70 – WILD CARDS]** Admin může WC přidělit libovolnému hráči jako výslovný zásah a engine vysvětlí důvody pro a proti v daném kontextu. Široká Admin pravomoc neobchází technickou integritu dat, kapacitu fieldu ani platný match input. V simulaci WC přiděluje turnajová AI v rámci nastavených pravidel; její přesné váhy se kalibrují. Aktivní žádosti hráčské AI o WC jsou volitelný pozdější směr. Dosavadní pravidla WC/RWC historie a náhrad zůstávají.

**[ROZHODNUTO PRO PRE-ALPHA v73 – POŘADÍ RWC]** Turnajová AI navrhne pořadí Reserve Wild Cards s vysvětlením důvodů. Admin ho může upravit. Při uvolnění WC slotu se postupuje podle uloženého pořadí a tehdejší dostupnosti/eligibility; engine pokaždé nevybírá pořadí znovu. Změna pořadí je výslovná, historicky dohledatelná a auditovaná. Přesné faktory a váhy návrhu se doladí testováním. Implicitní přijetí definitivně přidělené WC/RWC a dosavadní priorita RWC se nemění.

## 15.2 Kapacita pavouku a počet nasazených

**[ROZHODNUTO]** Každý klasický eliminační pavouk má kapacitu rovnou mocnině dvou: `2, 4, 8, 16, 32, 64, 128`.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Maximální podporovaná kapacita jednoho klasického pavouku je **128 slotů**. Pavouky 256 a větší se zatím nevytvářejí ani nesimulují. Běžný automatický workflow proto přijme nejvýše 128 skutečných účastníků Main Draw; požadavek na 129 a více účastníků je v této verzi blokující nepodporovaná konfigurace, nikoliv advisory warning. Budoucí rozšíření nad 128 lze doplnit samostatným rozhodnutím bez změny současného sportovního významu menších pavouků.

**[ROZHODNUTO]** Běžný workflow při vytváření nové Tournament Edition nevyžaduje, aby Admin ručně počítal velikost klasického pavouku. Z plánovaného skutečného počtu účastníků Main Draw engine automaticky zvolí nejmenší kapacitu rovnou mocnině dvou, do které se celý field vejde; rozdíl mezi kapacitou a skutečným počtem účastníků vznikne jako explicitní BYE. Například 13 účastníků automaticky vytvoří kapacitu 16 a tři BYE, 28 účastníků kapacitu 32 a čtyři BYE.

**[ROZHODNUTO]** Takto odvozená kapacita se při založení Tournament Edition stává její pevnou vlastností. Pozdější odhlášení, nenaplnění field nebo jiné změny počtu hráčů již existující pavouk automaticky nezmenšují ani nezvětšují; neobsazená místa jsou datově vedena jako BYE.

**[ROZHODNUTO]** Počet nasazených se v běžném workflow také nezadává ručně. Engine jej pro klasický pavouk automaticky vypočítá:

> `seed_count = min(počet skutečných hráčů, max(1, kapacita pavouku ÷ 4))`

Ruční override velikosti pavouku nebo počtu nasazených není standardní cesta první pre-alpha verze; případný budoucí Admin override musí být výslovný, auditovatelný a nesmí tiše přepsat automatický výpočet.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Engine vytváří nad automaticky odvozeným klasickým pavoukem neblokující diagnostická upozornění. Upozornění nesmí samo zabránit vytvoření technicky validního pavouku; jeho účelem je upozornit Admina na nezvyklou sportovní strukturu a uvést konkrétní důvod. Blokující chybou zůstává pouze technicky neplatná konfigurace.

Minimální diagnostika první pre-alpha verze:

- **lichý skutečný počet účastníků Main Draw vždy vytvoří warning s vykřičníkem a vysvětlením**, i když je jinak pavouk technicky validní,
- warning vznikne, pokud **více než polovina zápasů prvního kola obsahuje BYE**,
- warning vznikne, pokud **skutečný počet účastníků Main Draw přesáhne 64**; více než 64 hráčů v jednom Main Draw má být považováno za výjimečné použití, nikoliv běžný standard,
- více warningů může platit současně a každý musí mít vlastní stabilní důvod/kód,
- tyto warningy jsou odvozená Admin diagnostika, nikoliv sportovní autorita; změna textu nebo budoucí doladění hranic nesmí měnit Draw fingerprint ani historickou sportovní pravdu.

**[ROZHODNUTO, DETAIL ODLOŽEN]** Pozdější promakaná verze diagnostiky má navíc vyhodnocovat asymetrii prvního kola, rozdělení BYE mezi idealizované seed bands a jednotlivé části pavouku, případně další nezvyklé kombinace. Přesné metriky, hranice a více úrovní závažnosti těchto rozšířených warningů se doladí podle modelových pavouků a zkušeností z pre-alphy; nesmí se doplnit jako skrytý blokující zákaz.

Referenční hodnoty automatického výpočtu nasazení před omezením skutečným počtem hráčů:

| Kapacita pavouku | Počet nasazených před omezením počtem hráčů |
|---:|---:|
| 2 | 1 |
| 4 | 1 |
| 8 | 2 |
| 16 | 4 |
| 32 | 8 |
| 64 | 16 |
| 128 | 32 |

## 15.3 Idealizované sloty a rozmístění hráčů

**[ROZHODNUTO]** Každá fyzická pozice v pavouku má také idealizované číslo slotu. To popisuje její místo v dokonale vyváženém nasazovacím systému, nikoliv automaticky skutečný seed hráče.

Pro osm slotů je pořadí shora dolů:

```text
1
8
5
4
3
6
7
2
```

Stejný rekurzivní princip pokračuje pro kapacity 16, 32, 64, 128 a další.

**[ROZHODNUTO]**

- seed 1 má pevný horní slot,
- seed 2 má pevný protilehlý slot, pokud turnaj skutečně má alespoň dva nasazené,
- skuteční hráči skupiny `3–4` se náhodně rozdělí mezi dva idealizované sloty této skupiny,
- skupina `5–8` se náhodně rozdělí mezi své čtyři sloty,
- skupina `9–16` a další vrstvy pokračují stejným zdvojovacím principem.

**[ROZHODNUTO]** Nenasazení hráči se losují náhodně mezi všechny zbývající nenasazené sloty.

**[ROZHODNUTO]** Standardní los nepoužívá ochranu podle země, klubu, předchozího H2H ani rivality. Případná výjimka pro konkrétní budoucí soutěž musí být rozhodnuta samostatně.

## 15.4 BYE

**[ROZHODNUTO – GEN II, #2477]** Jestliže po losu postoupí držitel rezervní divoké karty z kvalifikace do Main a pod čarou již není způsobilá náhrada, uvolněné místo v kvalifikaci připadne na BYE. Postup respektuje příslušnou fázi opravy losu. V uzamčeném losu zůstává BYE přesně v uvolněném slotu. Samotné BYE nezakládá nárok na body za vyšší kolo při první skutečné prohře. Starší uložené losy si zachovávají původní pravidla. Například po přesunu hráče z kvalifikace do Main na rezervní divokou kartu bez dostupné náhrady získá jeho dosavadní soupeř v uzamčeném losu volný postup.

**[ROZHODNUTO]** Při prvotním vytvoření losu obsazují BYE idealizované sloty s nejvyššími čísly. Tím dostávají volné první kolo nejvýše postavené idealizované seed pozice.

Příklad pro 28 hráčů v pavouku pro 32:

- osm nasazených,
- čtyři BYE,
- BYE obsadí idealizované sloty `29–32`,
- volné první kolo tím dostanou skuteční seedy 1–4.

**[ROZHODNUTO]** BYE vzniklé dodatečně po odhlášení a vyčerpání všech povolených náhrad zůstane přesně v uvolněném fyzickém slotu. Již existující los se kvůli němu nepřeskupuje.

**[ROZHODNUTO]** Viewer i Admin nabídnou dva způsoby zobrazení:

1. úplný/technický pohled se všemi BYE sloty,
2. kompaktní pohled, který prázdné zápasy skryje a hráče s BYE vizuálně ukáže až v následujícím kole.

Přesný vzhled a ovládání se dopracují později.

**[ROZHODNUTO]** Samotný BYE ani pozdní vložení náhradníka přímo do vyššího kola nejsou skutečnou zápasovou výhrou a neodemknou vyšší rankingovou hodnotu kola. Prohraje-li hráč svůj první skutečně zahájený zápas, získá v dané draw složce body pouze za první kolo, i kdyby kvůli jednomu či více BYE nebo pozdnímu LL/replacement placementu začínal až ve druhém či pozdějším kole. Jakmile první skutečný zápas vyhraje, vyšší bodová hodnota se dále řídí jeho konečným výsledkem. Pravidlo platí pro všechny entry statusy v Main Draw i kvalifikaci; RET po zahájení prvního skutečného zápasu se pro tento účel počítá jako prohra. Samostatný W/O postup se řídí výslovnou výjimkou kapitoly 16.3.

**[ROZHODNUTO]** Prize money se u startu po BYE nebo přímém pozdním placementu řídí skutečně dosaženým finishing stage, nikoliv výše popsaným rankingovým unlockem. Hráč, který začne až ve druhém kole a svůj první skutečný zápas prohraje nebo ukončí RET, proto dostane bodovou hodnotu prvního kola, ale prize money druhého kola, pokud jsou pro Edition nakonfigurované.

## 15.5 Q sloty v hlavním pavouku

**[ROZHODNUTO]** Hlavní pavouk lze vylosovat před dokončením kvalifikace. Budoucí kvalifikanti jsou dočasně reprezentováni objekty `Q1`, `Q2`, `Q3` atd.

**[ROZHODNUTO]** Každý Q slot je trvale propojený s jednou konkrétní kvalifikační větví nebo skupinou. Přesun slotu `Q3` v Adminu přesune celý objekt včetně propojení s kvalifikací Q3.

**[ROZHODNUTO]** Q sloty se náhodně losují pouze mezi sloty určené pro nenasazené hráče. Dva Q sloty mohou být v prvním kole proti sobě.

**[ROZHODNUTO]** Počet Q slotů v hlavním pavouku se rovná počtu kvalifikačních pavouků nebo skupin. Každá kvalifikace vytváří právě jednoho postupujícího do svého Q slotu.

## 15.6 Pavoukové kvalifikace

**[ROZHODNUTO]** Pavouková kvalifikace je výchozí a primárně nabízený kvalifikační formát.

**[ROZHODNUTO]** Turnaj nastavuje počet kvalifikačních pavouků a jejich společnou kapacitu. Všechny kvalifikační pavouky jednoho turnaje jsou stejně velké a každý vede k jednomu konkrétnímu Q slotu.

**[ROZHODNUTO]** Počet nasazených uvnitř každého Q pavouku používá stejný vzorec jako hlavní pavouk.

Při `m` souběžných kvalifikačních pavoucích:

- první globální seed vrstva obsahuje seedy `1–m`, pevně po jednom do Q1 až Qm,
- každá další seed vrstva o velikosti `m` se náhodně rozdělí po jednom mezi příslušné sloty všech Q pavouků,
- všichni nenasazení se náhodně losují napříč všemi kvalifikačními pavouky.

Příklad tří Q pavouků pro osm hráčů:

- seed 1 je pevně v Q1, seed 2 v Q2 a seed 3 v Q3,
- seedy 4–6 se náhodně rozdělí jako druhé nasazení po jednom do všech tří Q,
- ostatních 18 hráčů se náhodně rozdělí napříč Q1–Q3.

**[ROZHODNUTO]** BYE se při několika Q pavoucích přidělují po idealizovaných vrstvách:

1. nejprve nejvyšší idealizovaný slot ve všech kvalifikacích,
2. potom další nejvyšší vrstva,
3. neúplná vrstva se mezi Q pavouky rozdělí náhodně.

## 15.7 Skupinové kvalifikace

**[ROZHODNUTO PRO PRVNÍ VERZI]** První verze podporuje dva kvalifikační formáty: pavouk a skupiny. Další formáty mohou případně vzniknout ve vzdálené budoucnosti, ale nejsou součástí současného plánu.

**[ROZHODNUTO]**

- skupinový formát lze zvolit v nastavení turnaje,
- všechny skupiny jednoho turnaje musí být stejně velké,
- minimální velikost skupiny jsou tři hráči,
- z každé skupiny postupuje právě jeden hráč do jednoho odpovídajícího Q slotu,
- ve skupině hraje každý s každým právě jednou.

**[ROZHODNUTO]** První seed vrstva se pevně rozdělí po jednom do jednotlivých skupin. Každá další seed vrstva se mezi skupiny rozdělí náhodně; nepoužívá se snake systém. Nenasazení hráči se poté náhodně rozdělí mezi všechna volná místa.

**[ROZHODNUTO]** Počet seed vrstev je nastavitelný, ale v každé skupině musí zůstat alespoň dva nenasazení hráči:

> `seed_layers ≤ velikost skupiny − 2`

**[AKTUALIZOVÁNO v69]** Společná pravidla pořadí, bodování, úplné shody a odstoupení ze skupiny určuje 15.14. Zvláštní skupinové vyhodnocení RET a základní srovnání stejných míst napříč srovnatelnými skupinami již mají pre-alpha default; mimořádné případy a samostatné pořadí LL zůstávají otevřené. Zdejší konkrétní Q pravidla (jeden postupující, jedno vzájemné utkání, minimální velikost a omezení seed vrstev) nejsou obecným skupinovým kontraktem zrušena.

## 15.8 Lucky loseři

**[ROZHODNUTO]** Dokud kvalifikace nezačala, neexistuje skutečný lucky loser, protože ještě nikdo neprohrál.

**[ROZHODNUTO]** Když se po začátku kvalifikace uvolní místo v hlavním pavouku, vytvoří se anonymní slot `LL1`; další místa vytvářejí `LL2`, `LL3` atd. Číslo určuje pořadí vzniku volných míst, nikoliv jejich pozici shora dolů.

**[ROZHODNUTO]** Po dokončení kvalifikace se LL sloty automaticky zaplní podle LL pořadí. Pokud kvalifikace skončila už před vznikem volného místa, slot přesto dostane další LL číslo a může se okamžitě zaplnit konkrétním hráčem.

**[ROZHODNUTO PRO PRE-ALPHA v72 – LL ZPŮSOBILOST A DOSTUPNOST]** Výchozí LL pool obsahuje hráče vyřazené porážkou v dokončeném kvalifikačním zápase. Vyřazení přes RET, nenastoupení/W/O nebo DQ samo LL způsobilost nezakládá. Jiný Run/sezona může mít explicitní historicky účinnou policy; přesné číselné ladění a speciální případy se testují. Hráčská AI rozhoduje, zda po vyřazení zůstane ochotná a skutečně dostupná jako LL rezerva. Nedostupný či odmítající hráč se přeskočí a osloví se další způsobilý podle pořadí; pouhá neochota zůstat není totéž jako no-show po potvrzení účasti. Po potvrzení účasti se nenastoupení posuzuje podle běžné disciplinární policy. LL pořadí ani nabídka mu sama nevytváří odehraný zápas.

**[ROZHODNUTO PRO PAVOUKOVOU KVALIFIKACI]** LL pořadí určuje:

1. nejdříve dosažené kolo – finalisté kvalifikace, potom semifinalisté, čtvrtfinalisté a další,
2. mezi hráči vyřazenými ve stejném kole rozhoduje skutečné pořadí v Tournament Ranking Snapshotu použitém pro turnaj; Protected Ranking se pro LL pořadí nepoužije (upřesnění v72).

**[ROZHODNUTO V PRINCIPU PRO SKUPINY]** Nejdříve se porovnávají hráči na nejvyšším nepostupovém místě ze všech skupin, potom další nepostupové místo atd. Přesné pořadí hráčů se stejným umístěním z různých skupin se rozhodne později.

**[ROZHODNUTO]** Po vyčerpání všech LL následují dostupné externí rezervy podle pravidla v kapitole 15.1. Pokud už není nikdo dostupný:

- před začátkem hlavního turnaje vznikne BYE,
- po uzavření možnosti náhrad postupuje soupeř přes W/O.

**[ROZHODNUTO]** Když se odhlásí vítěz například Q3, jeho fyzický slot se nepřelosuje. Změní se na další LL slot podle pořadí vzniku, například `Q3 → LL2`; ostatní Q sloty zůstávají beze změny.

**[ROZHODNUTO]** Lucky loser vložený do slotu odhlášeného nasazeného hráče nepřebírá jeho seed číslo ani seed status. V aktivním losu zůstává označený svým vlastním `[LLx]`; historie zároveň uchová, který původní seed slot nahradil. Stejně se zachová jeho vlastní kvalifikační původ a rankingový i prize-money výsledek se určí podle kapitol 18 a 19, nikoliv podle statusu původního držitele slotu.

## 15.9 Odhlášení a náhrady – již rozhodnuté části

**[ROZHODNUTO]** Pokud se před vytvořením losů někdo odhlásí, pouze se aktualizují seznamy. Všichni dotčení hráči se automaticky posunou podle Tournament Ranking Snapshotu: nejlepší oprávněný hráč kvalifikačního seznamu může postoupit do Main Draw a nejlepší hráč pod kvalifikační čarou do kvalifikace. Protože los ještě neexistuje, nic se nepřelosovává.

**[ROZHODNUTO]** Pokud se v hlavním pavouku uvolní místo před začátkem kvalifikace a stále je povolený přesun z kvalifikace, postoupí do něj nejvýše postavený oprávněný účastník kvalifikace podle Tournament Ranking Snapshotu.

Pokud už existuje kvalifikační los:

- před `Qualification Redraw Cutoff` se po přesunu kompletně přelosují všechny dotčené Q pavouky; propojení Q1, Q2 atd. s Main Draw zůstává,
- od `Qualification Redraw Cutoff` do `Qualification Draw Freeze` se použije tier-aware seed cascade pouze tehdy, pokud přesun skutečně zasáhl seed strukturu; jinak se doplní konkrétní fyzický slot,
- od `Qualification Draw Freeze` se Q los už nepřelosuje ani necascaduje a konkrétní fyzický slot přesunutého hráče zaplní nejlepší dostupný hráč pod kvalifikační čarou podle Tournament Ranking Snapshotu.

**[ROZHODNUTO]** Při běžném odhlášení nenasazeného hráče po vytvoření losu se pouze zaplní jeho fyzický slot náhradníkem povoleným aktuální fází. To platí i v prostřední cascade fázi: odchod obyčejného nenasazeného hráče sám o sobě nespouští seed cascade ani úplné přelosování.

**[ROZHODNUTO]** Cut-off náhrady se posuzuje zvlášť pro každého hráče. Jeho fyzický slot lze obsadit náhradníkem až do okamžiku zahájení jeho prvního skutečného zápasu; jeden nebo více předchozích BYE tento okamžik neposouvá do minulosti. Jakmile jeho první skutečný zápas začne, při běžném pozdějším odstoupení jej už nemůže nahradit LL, WC rezerva ani jiná rezerva a jeho následující soupeř postoupí přes W/O.

**[ROZHODNUTO]** Původní hráč, který před svým prvním skutečným zápasem odstoupí a je ve slotu skutečně nahrazen, nezíská z dané Tournament Edition žádné rankingové body ani prize money. Historie odstoupení a nahrazení se přesto zachová.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Všechny odchody, posuny, WC/RWC změny, LL sloty a náhrady vzniklé v témže procesním okně se vypočítají atomicky ze společného pre-window stavu. Výsledek nesmí záviset na technickém pořadí, v jakém engine jednotlivé změny zpracoval.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Prokázané skutečné zranění nebo nemoc může omluvit pozdní odhlášení či nenastoupení a odstranit disciplinární sankci. Skutečnou dostupnost pro jinou akci po odstoupení určuje schedule a travel podle 13.6, nikoliv automatický lock celého weeku. Zrušení turnaje, chyba organizátora nebo výslovné uvolnění FAX/Adminem se řeší samostatně podle kapitoly 15.1.

**[ODLOŽENO]** Konečný katalog všech mimořádných edge cases, detailní UI atomického preview a pravidla vědomého ručního porušení automatického repair workflow. Základ tří fází, seed cascade, přímé doplnění nenasazeného slotu a hráčský replacement cut-off jsou již rozhodnuté.

## 15.10 Qualification/Main Draw Freeze a procesní okna

**[ROZHODNUTO]** Všechny losy jednoho turnaje se výchozím způsobem vytvoří naráz:

- Main Draw,
- všechny kvalifikační pavouky nebo skupiny,
- objekty a propojení Q1, Q2 atd. mezi kvalifikacemi a Main Draw.

**[ROZHODNUTO]** Výchozí `Draw Week` je week bezprostředně před prvním Qualification Weekem. Pokud turnaj kvalifikaci nemá, je to week bezprostředně před prvním Main Draw Weekem.

**[ROZHODNUTO]** Losy se vytvoří na začátku Draw Weeku, takže jsou hráčům i Vieweru dostupné přibližně jeden týden před prvním zápasem. Konkrétní Draw Week lze u turnaje v Adminu změnit.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Qualification a Main Draw mají každá vlastní dvojici hranic a vlastní tři repair fáze. Jejich hranice se neposuzují společně jen proto, že se oba losy výchozím způsobem vytvořily ve stejném okamžiku:

1. `Redraw Cutoff` nastane na začátku předposledního nakonfigurovaného procesního okna příslušného losu.
2. `Draw Freeze` nastane na začátku posledního nakonfigurovaného procesního okna příslušného losu.

Celkový počet a rozmístění dřívějších procesních oken zůstávají konfigurovatelné a jejich výchozí katalog se ještě dořeší; role posledních dvou oken je však pevná.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Před `Redraw Cutoff` se při změně oprávněného fieldu po vytvoření losu znovu kompletně vylosuje celý dotčený Qualification nebo Main Draw. Použije se stále tentýž Tournament Ranking Snapshot a nový draw seed/verze se uloží do historie.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Od `Redraw Cutoff` včetně do `Draw Freeze` se úplné automatické přelosování nepoužije. Odchod nasazeného hráče opraví tier-aware `seed cascade`, která zachová vyváženost povolených seed sektorů:

- seed 2 se po odchodu seedu 1 nepřejmenuje na seed 1,
- již nasazení hráči si při přesunu ponechají původní seed čísla,
- cascade přesouvá jen hráče a seed vrstvy skutečně potřebné k opravě vzniklé mezery,
- na jejím konci se nejvýše postavený oprávněný nenasazený hráč podle Tournament Ranking Snapshotu povýší do uvolněné seed struktury a běžný náhradník zaplní jeho původní fyzický slot,
- běžný odchod nenasazeného hráče seed cascade nespouští a řeší se přímým doplněním jeho slotu.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Od `Draw Freeze` se automaticky nemění seed struktura, sektory ani jiné sloty. Náhradník vstoupí přímo do konkrétního uvolněného fyzického slotu a přebírá pouze tuto pozici v pavouku, nikoliv seed číslo nebo entry status původního hráče. Je-li podle fáze zdrojem lucky loser, může se nejprve vytvořit nový `[LLx]` slot. Draw Freeze sama náhrady nezakazuje; poslední hranicí konkrétního hráče je zahájení jeho prvního skutečného zápasu podle kapitoly 15.9.

**[ROZHODNUTO]** Před začátkem kvalifikace má nejlepší oprávněný hráč kvalifikačního seznamu stále přednost při posunu do uvolněného Main Draw místa i po vytvoření losů. Následná oprava Qualification Draw se řídí právě platnou z jeho tří fází. Po začátku kvalifikace už pro nově uvolněná Main Draw místa platí lucky loser workflow.

**[ODLOŽENO]** Přesný výchozí počet časných procesních oken, detailní vizualizace jednotlivých draw verzí a okrajové kombinace ručního override. Umístění `Redraw Cutoff` a `Draw Freeze`, tři repair fáze a jejich samostatné použití pro Qualification i Main Draw již otevřené nejsou.

## 15.11 Ruční úpravy a regenerace losu

**[ROZHODNUTO]** Admin může regenerovat celý los nebo mnoho přednastavených či vlastních částí, například:

- pouze nenasazené hráče,
- horní nebo dolní polovinu,
- konkrétní čtvrtinu,
- jednu seed skupinu,
- vlastní výběr hráčů, slotů nebo oblastí.

Vše mimo vybraný rozsah se automaticky zamkne. Uvnitř rozsahu lze dodatečně zamknout konkrétní hráče, sloty nebo menší oblasti.

**[ROZHODNUTO]** Každá regenerace nejprve vytvoří samostatný náhled. V něm lze:

- změnu potvrdit nebo zrušit,
- znovu náhodně generovat,
- ručně prohazovat povolené hráče,
- měnit zamčené prvky.

Aktivní los se změní až po výslovném potvrzení.

**[ROZHODNUTO]** Neplatný stav může během práce dočasně existovat pouze v náhledu. Okamžitě dostane červený vykřičník a konkrétní chybu; nelze jej potvrdit, aktivovat ani uložit, dokud jej Admin neopraví nebo nevrátí.

Mezi tvrdé strukturální invarianty patří zejména:

- seed 1/2 a seed skupiny pouze v povolených sektorech,
- zachování propojení Q slotu,
- žádný hráč ve dvou slotech téhož turnaje,
- konzistentní návaznosti kol a odehraných výsledků.

**[ROZHODNUTO]** Dva hráče, kteří ještě neodehráli svůj první zápas, lze po začátku turnaje ručně prohodit, pokud zůstane los validní. Zobrazí se oranžové varování, preview dopadů a potvrzení.

**[ROZHODNUTO]** Po prvním odehraném zápase hlavního turnaje nesmí engine automaticky kompletně přelosovat hlavní pavouk. Admin to může ručně vynutit pouze po vyřešení červeného kritického stavu, výslovném potvrzení a bezpečné práci s historií.

## 15.12 Simulate a Manual

**[ROZHODNUTO]** `Simulate` a `Manual / Step-by-step` jsou kombinovatelné způsoby práce, nikoliv dva neslučitelné globální módy.

- Simulate automaticky provádí potřebné kroky do zvoleného rozsahu.
- Manual umožňuje postupovat po krocích, ručně vytvářet či upravovat los a zadávat nebo spouštět výsledky.
- Admin mezi nimi může plynule přecházet a automatika vždy naváže na aktuální potvrzený validní stav.

## 15.13 Konfigurace a označení hráčů

**[ROZHODNUTO]** Kategorie a sezonní pravidla poskytují výchozí konfiguraci losu. Při přiřazení kategorie se turnaji automaticky předvyplní například:

- kapacita hlavního pavouku,
- počet a velikost kvalifikací,
- pavoukový nebo skupinový formát,
- počet seed vrstev ve skupinách,
- počet Q slotů.

Admin může tyto hodnoty pro konkrétní turnaj upravit. Přesná pravidla override vůči Category Package se dořeší později.

**[ROZHODNUTO]** Ve Vieweru i Adminu se za jménem vždy zobrazí relevantní označení postavení hráče v losu. Přímý nenasazený účastník nemá označení.

Existují dva styly:

1. **individuální – výchozí:** `[11]`, `[Q6]`, `[LL2]`, `[WC]`,
2. **skupinový:** `[9/16]`, `[Q]`, `[LL]`, `[WC]`.

Označení jednotlivých typů se samostatně neskrývají; mění se pouze úroveň podrobnosti. Seed má přednost před speciálním entry označením, protože hráč splňující přímý vstup podle rankingu nepotřebuje WC.

Přesný grafický styl badge a umístění přepínače se doladí později.

---


## 15.14 Obecné skupiny a kombinace skupin s pavoukem

**[ROZHODNUTO v68 – PRVNÍ PRE-ALPHA]** Skupinová pravidla jsou společnou schopností enginu pro individuální soutěže, včetně kvalifikací a World Tour Finals; nejde o oddělený Finals-only systém. Uživatelské názvy formátů jsou `Pavouk`, `Skupiny` a `Skupiny + pavouk`. Round robin označuje samotné vzájemné hraní ve skupině, nikoliv automaticky skupiny s následným pavoukem. Double round robin znamená dvě vzájemná utkání každé dvojice; toto vysvětlení samo nezavádí povinnou podporu dvojkolové varianty v pre-alpha ani nemění jedno utkání v Q skupině dle 15.7.

**[ROZHODNUTO]** Skupinový nebo hybridní formát je dostupný i jinému turnaji než Finals. Má sloužit zejména unikátním soutěžím. U běžného klasického turnaje Admin výrazně upozorní na neobvyklou volbu, její kapacitní a časové důsledky. Samotná neobvyklost je advisory warning; technicky neplatná konfigurace nebo nevyřešená závislost blokuje jen dotčenou operaci. Přesný vzhled upozornění a širší visual polish se řeší později.

**[ROZHODNUTO]** V rámci jedné skupinové fáze mají všechny skupiny stejnou plánovanou velikost. Například 12 účastníků může tvořit tři skupiny po čtyřech, ale 13 účastníků se automaticky nerozdělí na 5 + 4 + 4. Pozdější odstoupení hráče není důvodem k přelosování nebo přestavbě skupin.

### Pravidla, formát zápasu a nasazení

**[ROZHODNUTO]** Run má společná pravidla skupin. Lze zavést jejich novou verzi od určené sezony a výjimečně výslovný override pro konkrétní Tournament Edition. Efektivní verze a její původ musí být dohledatelné; pozdější změna nepřepočítá odehranou historii. Tato dědičnost skupinových pravidel nemění samostatný Match Format Contract v 16.1.

**[ROZHODNUTO]** Skupinové zápasy mohou být na dvě vítězné hry (BO3) nebo tři (BO5). Různé fáze turnaje mohou mít jiný formát, například skupiny BO3 a finále BO5, podle 16.1. Bodová tabulka musí odpovídat efektivnímu formátu.

**[ROZHODNUTO]** Počet nasazených míst ve skupinách je nastavitelný; dvě nasazená místa jsou možná konfigurace, nikoliv pevná hodnota všech skupin. Zbývající nenasazení hráči se losují náhodně. Konkrétní již rozhodnuté rozdělování a omezení seed vrstev skupinové kvalifikace dle 15.7 zůstává zachováno. Pro jiné skupinové formáty se nesmí bez rozhodnutí vymyslet nový univerzální algoritmus seed vrstev.

**[HRANICE]** Nastavitelnost skupin se nepřenáší na klasický eliminační pavouk: 15.2–15.6 nadále určují automatickou kapacitu, automatický počet nasazených, rozmístění seed vrstev a BYE. Není tím schválen nový běžný Admin override těchto hodnot.

### Pořadí a body do skupinové tabulky

**[ROZHODNUTO]** Pořadí se určuje nejprve počtem výher pro účely skupiny, následně skupinovými body. Výchozí rozhodnuté bodování dokončených zápasů:

| Formát | Výsledek hráče | Skupinové body |
|---|---|---:|
| BO3 | 2:0 | 4 |
| BO3 | 2:1 | 3 |
| BO3 | 1:2 | 1 |
| BO3 | 0:2 | 0 |
| BO5 | 3:0 | 6 |
| BO5 | 3:1 | 5 |
| BO5 | 3:2 | 4 |
| BO5 | 2:3 | 2 |
| BO5 | 1:3 | 1 |
| BO5 | 0:3 | 0 |

Skupinové body jsou autorita pořadí skupiny, nikoliv automaticky body do Official Rankingu. Případné rankingové odměny za skupinové výhry mají vlastní tabulku dle 26.1.

**[ROZHODNUTO]** Při přetrvávající shodě dvou hráčů rozhodne vzájemný zápas. Při shodě tří a více se porovnává poměr vyhraných/prohraných her ze všech vlastních zápasů v dané skupině, nikoliv jen minitabulka vzájemných zápasů shodných hráčů; následuje poměr vyhraných/prohraných míčků. Když se shoda zúží na dva hráče, použije se jejich vzájemný zápas. Výsledek se nesmí měnit zaokrouhlením zobrazovaných poměrů.

**[ROZHODNUTO PRO PRE-ALPHA]** Pokud ani tato kritéria nerozhodnou, vznikne viditelné upozornění/vykřičník a dohledatelný záznam případu. Dotčený postup či jiná operace vyžadující jednoznačné pořadí čeká na výslovné řešení Adminem. Automatický los, player ID, Race ani jiný skrytý fallback nerozhoduje. Při dlouhých testech lze počítat výskyty těchto stavů a později vyhodnotit jejich četnost; zatím nejde o skutečně provedené měření.

### Odstoupení ze skupiny a W/O

**[ROZHODNUTO]** Již dokončené zápasy odstoupivšího hráče zůstávají započítané. Jeho zbývající soupeři získají W/O; ostatní skupiny ani již odehrané výsledky se kvůli tomu nepřestavují a nemažou.

**[ROZHODNUTO, NIKOLIV PROVISIONAL]** W/O přidá oprávněnému soupeři jednu výhru výhradně pro pořadí skupiny a maximum skupinových bodů příslušného formátu (ve výchozí tabulce 4 pro BO3, 6 pro BO5). Do poměrů her ani míčků se nepřidává žádné smyšlené skóre. Jde o skupinovou výjimku pro hodnocení pořadí, nikoliv odehraný zápas: podle 16.3 stále nevzniká kariérní zápasová výhra/prohra, H2H, rally ani délka zápasu.

**[ROZHODNUTO PRO PRE-ALPHA – SKUPINOVÝ RET, 30. 9. 2026]** Pokud zápas po zahájení skončí `RET`, oprávněný vítěz získá jednu výhru pro skupinu a maximum skupinových bodů efektivního formátu (výchozí BO3: 4, BO5: 6); odstoupivší získá 0. Celý tento nedokončený zápas se pro oba hráče vynechá ze skupinových poměrů vyhraných/prohraných her a míčků. Skutečně odehrané skóre, rally a důsledky se zachovají v historii a obecných statistikách; obecný sportovní status RET podle 16.3 zůstává výhrou/prohrou. Skupinový RET proto není W/O ani zápas s domyšleným konečným skóre. Toto je výchozí pravidlo pro první pre-alpha, později přezkoumatelné testováním férovosti a případnou verzovanou změnou pravidel bez zpětného přepisu historie. Přesný skupinový dopad DQ, Default, ABN a jiných neúplných výsledků zůstává otevřený.

### Postup do pavouku

**[ROZHODNUTO]** V kombinaci `Skupiny + pavouk` postupují nejlepší hráči podle výsledného pořadí skupin a nakonfigurovaného počtu postupujících. Použije se předem stanovené křížení skupin. Například při dvou skupinách a dvou postupujících: `A1–B2` a `B1–A2`. Postup ani nové rozmístění po skupinách se neurčuje opět podle původního žebříčku; u Finals není nové reseeding podle Race.

Příklad pro čtyři skupiny se dvěma postupujícími je čtvrtfinále `A1–B2 / C1–D2 / B1–A2 / D1–C2` a semifinále vítězů prvních dvou a posledních dvou čtvrtfinále. Jde o příklad platného křížení, nikoliv jediný univerzálně povinný mapping všech turnajů. Hráči stejné skupiny se v tomto příkladu mohou znovu potkat až ve finále.

**[ROZHODNUTO PRO PRE-ALPHA, 30. 9. 2026]** Všechny zápasy jedné skupinové fáze používají jednotně BO3 nebo jednotně BO5; navazující vyřazovací fáze smí mít jiný formát. Samostatné `Skupiny` s více skupinami určují vítěze jednotlivých skupin, nikoli jediného vítěze celého turnaje. Ten vyžaduje jednu skupinu nebo navazující rozhodující fázi, například `Skupiny + pavouk`.

**[ROZHODNUTO PRO PRE-ALPHA]** Srovnání hráčů na stejném umístění z různých skupin (například nejlepší druzí či relevantní LL pool) je možné jen mezi skupinami se stejnou plánovanou velikostí a stejným formátem: počet výher → skupinové body → poměr her → poměr míčků. Při úplné shodě či nedostatku podkladů engine nerozhodne skrytým fallbackem; ukáže nevyřešený případ Adminovi. Toto meziskupinové pořadí nenahrazuje samostatné rozhodnuté pořadí LL podle fáze a dalších vstupů. Jemné edge cases a férovost defaultu se systematicky vyhodnotí na implementovaném enginu; neblokují toto výchozí rozhodnutí.

**[ROZHODNUTO PRO PRE-ALPHA]** Pro běžné kombinace `2 skupiny × 2 postupující` a `4 skupiny × 2 postupující` jsou dostupné předpřipravené mappingy v duchu výše uvedených křížení. Pro další konfigurace engine sestaví návrh úplného pavouku se symbolickými sloty (`A1`, `B2` atd.), zkontroluje úplnost, jedinečnost a proveditelnost a upozorní na předčasné opakování skupinového zápasu. Admin návrh potvrdí nebo upraví v povolených mezích; systém jej nesmí přijmout neúplný ani tiše vybrat nejednoznačný mapping. Přesný univerzální optimalizační algoritmus a mimořádné konfigurace zůstávají otevřené.

## 15.15 Rozhodnutá pravidla, férovost a sezonní verze

**[ROZHODNUTO v68]** Rozhodnuté soutěžní pravidlo je platným základem pro implementaci, i když lze později simulacemi porovnat jeho férovost, sportovní důsledky a možnosti zneužití s alternativami. Možnost budoucího testování sama nemění status na OPEN/PROVISIONAL a nepřepisuje aktivní pravidlo.

**[ROZHODNUTO]** Tam, kde produkt výslovně umožňuje konfiguraci pravidel, mohou mít jednotlivé Runy jiné hodnoty/policy a tentýž Run novou verzi od určené sezony; konkrétní turnajová výjimka je možná jen v povoleném rozsahu. Historie uchovává tehdy účinnou verzi, výsledek i provenance. Experimenty jsou oddělené od aktivní historie. Změnu aktivních pravidel schvaluje Admin, nikoliv automatický optimalizátor férovosti.

**[VÝSLOVNÁ HRANICE]** Tato zásada nečiní každé pravidlo libovolným přepínačem, neschvaluje dosud nerozhodnuté alternativy a nemění konkrétní klasický pavouk v 15.2–15.6. Jeho automatické počty nasazených/kapacita, limit 128, seed sektory a BYE zůstávají platné. Determinismus, Run/Branch isolation a nepřepisování historie nejsou nastavitelné sportovní varianty.

**[PRIORITA PRE-ALPHA]** Implementovat rozhodnuté varianty a potřebnou konfiguraci/verzování; všechny možné experimentální alternativy ani rozsáhlé fairness kampaně nejsou podmínkou první pre-alphy. Výsledek výzkumu nebo reálný předpis sám o sobě nemění FAX canon. Konkrétní budoucí srovnávací metodika zůstává plánem testování, nikoliv už provedeným důkazem férovosti.

# 16. Formát a výsledek zápasu

**Rozsah kapitoly:** schopnost definovat formát podle soutěže a kola je Engine invariant. BO5 do 11 o dva body je **Official Run default**, nikoliv povinný formát všech Runů. Individuální zápas bez remízy a význam uložených výsledkových statusů tvoří současný kontrakt Match Enginu.

## 16.1 Výchozí formát

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI][MATCH FORMAT CONTRACT]** Oficiální fallback individuálního zápasu je celý atomický formát `BO5 / game do 11 / win by 2`. Není-li pro Tournament Edition nebo její fázi či kolo nastavený povolený override, použije se přímo tento fallback. Pre-alpha pro Match Format nepoužívá skryté mezistupně přes Competition System, Tour, Category, Series ani sezonu.

Formát lze přepsat jako celek pro konkrétní Tournament Edition a její fázi nebo kolo; nejbližší povolený override vítězí. Engine nedědí jednotlivé podčásti odděleně, aby nevznikla nechtěná směs například `BO3` s body či ukončením z jiného formátu. Admin vždy ukáže efektivní formát a jeho přesný zdroj.

**[ROZHODNUTO][ENGINE INVARIANT]** Při materializaci konkrétního zápasu se uloží přesný `Effective Match Format Snapshot` včetně provenance. Do začátku první rally jej lze výslovně opravit s důvodem a Audit Logem. Od první rally je uzamčený; pozdější změna rodičovského nastavení ani běžná editace nesmí přepsat rozehraný nebo historický zápas. Jiná historická varianta vyžaduje branch/regeneraci.

## 16.2 Žádná remíza

**[ROZHODNUTO]** Individuální squashový zápas nikdy nesmí skončit remízou.

Musí mít vítěze nebo skončit některým nenormálním výsledkovým statusem, například:

- retirement/RET během rozehraného zápasu,
- walkover/W/O,
- default,
- diskvalifikace/DQ,
- abandoned/ABN nebo No Contest bez vítěze.

Ani tyto statusy se nepovažují za remízu.

## 16.3 Nenormální výsledky

Základní hranicí je zahájení zápasu, tedy odehrání prvního míčku.

### RET – retirement po zahájení

**[ROZHODNUTO]** `RET` po zahájení zápasu je oficiální odehraný zápas:

- soupeř získá výhru a odstoupivší hráč prohru,
- výsledek se započítá do H2H a zápasové bilance,
- uloží se pouze skutečně odehrané skóre a označení `RET`,
- do setových a míčkových statistik vstoupí pouze skutečně odehrané sety a míčky,
- neodehraný zbytek zápasu se nikdy uměle nedoplňuje.

### W/O – walkover před zahájením

**[ROZHODNUTO]** `W/O` znamená, že zápas vůbec nezačal:

- oprávněný soupeř postoupí v turnaji,
- nevznikne odehraný zápas,
- nikomu se nezapíše zápasová výhra ani prohra,
- nevznikne nový H2H výsledek,
- dosažené kolo, rankingové body a prize money se vyhodnotí odděleně od zápasové bilance podle turnajového postupu.

**[ROZHODNUTO]** Jakmile hráč odehraje první zápas turnaje a potom před dalším zápasem odstoupí, nesmí jej nahradit LL ani rezerva. Jeho následující soupeř postupuje přes W/O.

**[ROZHODNUTO]** W/O je pro turnajový postup plnohodnotné dosažení dalšího kola: postupující hráč získá rankingovou hodnotu a případné prize money podle svého následného skutečně dosaženého finishing stage, přestože samotný W/O nevytvoří zápasovou výhru, prohru ani H2H. Jde o výslovnou výjimku z pravidla, že samotný BYE vyšší rankingovou hodnotu neodemkne.

**[UPŘESNĚNÍ v69]** U skupin může W/O přidělit výhru a body pouze do skupinového pořadí podle 15.14. To není zápasová bilance ani H2H; nevytváří se smyšlené skóre. Samostatně je v 15.14 rozhodnuto skupinové bodování RET; nemění obecný RET kontrakt této kapitoly.

### DQ – diskvalifikace

**[ROZHODNUTO]** `DQ` po zahájení zápasu je oficiální výhra/prohra a započítá se do H2H i zápasové bilance.

Sportovní výsledek, postup a běžně dosažené body či prize money se nejprve vyhodnotí podle výsledku v pavouku. Samostatná disciplinární policy může diskvalifikovanému hráči body, prize money nebo obojí dodatečně odebrat; přesný katalog a sazby tohoto forfeitu zůstávají odložené.

**[ROZHODNUTO]** `DQ` před zahájením zápasu se pro soupeře a zápasové statistiky chová jako W/O: soupeř postoupí, ale nevznikne odehraný zápas, výhra, prohra ani H2H. Diskvalifikovaný hráč dostane z dané Tournament Edition nula rankingových bodů a nula prize money.

### ABN / No Contest

**[ROZHODNUTO]** Pro skutečně zahájený zápas, který je kvůli vnější příčině bez zavinění hráčů definitivně ukončen bez výsledku, existuje stav `ABN` nebo `No Contest`, například při technické závadě, nebezpečných podmínkách či jiné mimořádné události.

- nemá vítěze ani poraženého a nezapočítá se do H2H ani bilance výher a proher,
- uchová přesné částečné skóre, skutečně odehraný čas, rally log a všechny fyzické následky vzniklé před ukončením,
- dočasně přerušený zápas, který má pokračovat, se vede jako `Suspended`; `ABN` vznikne až po formálním rozhodnutí, že už obnoven nebude,
- ještě nezahájený budoucí zápas nebo prázdný slot zrušeného zbytku turnaje není ABN zápasovým výsledkem a nevstupuje do H2H ani statistik.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Jestli při obnovení suspendovaného zápasu nemůže pokračovat konkrétní hráč kvůli zdraví, použije se `RET`. Neodůvodněné odmítnutí nebo no-show se řeší jako `Default`; ani jedna z těchto hráčských příčin se nesmí vydávat za externí `ABN`.

### Důvody a jejich zadávání

**[ROZHODNUTO]** Každý `RET`, `W/O`, `DQ` a `ABN` má povinnou kategorii důvodu a volitelnou podrobnější poznámku.

Při ručním zadávání v Adminu se kategorie vybírá z kontextové nabídky podle typu výsledku:

- `RET`: zranění, nemoc, fyzická nezpůsobilost, jiné,
- `W/O`: zranění, nemoc, osobní důvod, cestovní nebo vízový problém, nedostavení se, nezpůsobilost ke startu, jiné,
- `DQ`: nesportovní chování, porušení pravidel, manipulace nebo podvod, jiné,
- `ABN`: technická závada, problém kurtu nebo venue, bezpečnostní situace, zásah vyšší moci, jiné.

Základní kódy jsou pevné kvůli konzistentním statistikám. Volba `Jiné` umožní doplnit vlastní textový důvod.

**[ROZHODNUTO]** Viewer standardně ukáže kategorii důvodu. Admin může zobrazit také celou interní poznámku.

**[ROZHODNUTO]** Všechny čtyři stavy může vytvářet automatická simulace i Admin ručně. `RET` a `W/O` mohou nastávat běžněji, zatímco automatické `DQ` a `ABN` budou extrémně vzácné. Jejich pravděpodobnosti budou nastavitelné.

**[ODLOŽENO]** Přesné pravděpodobnosti, jejich vazba na atributy, zdraví a chování hráčů, konkrétní disciplinární forfeity po DQ zahájeného zápasu a přesný vztah technického statusu `default` k DQ. Nulový bodový i finanční výsledek DQ před startem je již rozhodnutý.

## 16.4 Ukládaný detail

**[ROZHODNUTO]** Ukládá se přesné skóre jednotlivých setů.

**[ROZHODNUTO]** Každý skutečně zahájený zápas ukládá celkovou dobu trvání. Autoritativní interní hodnota se ukládá v sekundách; Viewer a Admin ji mohou zobrazit čitelně v minutách, případně v hodinách a minutách.

**[ROZHODNUTO]** U `W/O` je délka zápasu `null`, protože žádný zápas nezačal. `RET`, `DQ` nebo `ABN` po zahájení uchovají pouze skutečně odehraný čas do okamžiku ukončení. Technické týmové W/O se pro individuální délku zápasu chová stejně jako ostatní W/O.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI][MATCH LOG CONTRACT]** Před první rally vznikne neměnný `Match Input Snapshot`: oba hráči, jejich autoritativní vstupní stavy, Effective Match Format Snapshot, aktivní gameplany, potřebné sportovní konfigurace a verze modelu i seedů. Každá dokončená rally pak atomicky přidá neměnný `Rally Event`, který obsahuje nejméně:

- výsledek a autoritativní příčinu/řešení rally,
- skóre před a po rally a podávajícího hráče,
- skutečný elapsed time a vzniklé stavové změny,
- rally seed či ekvivalentní reprodukční provenance,
- kompaktní úplný `Post-Rally State Snapshot` potřebný k přesnému obnovení dalšího kroku.

Snapshot vzniká po každé rally. Commit je atomický po rally: pád během výpočtu nedokončené rally ji zahodí a zápas pokračuje z posledního úplného snapshotu, nikdy z napůl zapsaného výsledku.

**[ROZHODNUTO][ENGINE INVARIANT]** Rally Events tvoří ověřitelný hash chain a dokončený zápas ukládá finální `match_log_hash`. `RET`, zahájené `DQ` a `ABN` zachovají všechny skutečně dokončené rally; `W/O` má prázdný rally log. Step Back/Forward i Replay čtou uložené snapshoty a eventy, nikdy kvůli rekonstrukci znovu nespouštějí RNG ani současný simulační model.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Každá skutečně odehraná rally vytváří kompaktní autoritativní rally záznam. Udržuje odděleně:

- primární terminální trigger — fyzickou nebo pravidlovou událost, která hru ukončila či zastavila,
- pravidlový kontext — pouze fakta potřebná k rozhodnutí daného typu situace,
- oficiální vyřešení — původní a finální call, pokud se liší,
- dopad na skóre — autoritativní seřazené změny skóre nebo replay,
- analytické připsání — `Clean Winner / Forced Error / Unforced Error / Official Award / Neutral Replay`,
- vedlejší incidenty a jejich následky — zejména zdraví, conduct, čas a stav pokračování zápasu.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Přesný minimální katalog primárního terminálního triggeru je `GOOD_RETURN_UNANSWERED`, `SERVE_FAULT`, `RETURN_DOWN`, `RETURN_OUT`, `RETURN_NOT_UP`, `INTERFERENCE_STOP`, `BALL_HIT_PLAYER`, `PROCEDURAL_OR_OFFICIAL_STOP`, `BALL_COURT_OR_EXTERNAL_STOP`, `HEALTH_STOP` a `CONDUCT_STOP`. Konkrétní podtyp uchová například tin uvnitř `RETURN_DOWN`, foot fault uvnitř `SERVE_FAULT`, prasklý míč či mokrý kurt uvnitř `BALL_COURT_OR_EXTERNAL_STOP` nebo druh zdravotního zastavení. `Illegal strike` není souběžný obecný terminální typ: nesprávně zasažený return patří podle pravidel do `RETURN_NOT_UP` a neplatné podání do `SERVE_FAULT`.

Clean winner, forced error a unforced error jsou analytická připsání, nikoliv fyzické mechanismy ani verdikty rozhodčího. Stejný `RETURN_DOWN`, `RETURN_OUT` či `RETURN_NOT_UP` může být vynucený i nevynucený podle obtížnosti reakce, tlaku a předchozího úderu; `GOOD_RETURN_UNANSWERED` může být Clean Winner. `No Let`, `Yes Let` a `Stroke` jsou oficiální vyřešení situace, nikoliv příčina jejího vzniku.

**[ROZHODNUTO][ENGINE INVARIANT]** Rally smí mít jeden primární terminální trigger a současně více vedlejších incidentů. Zranění zjištěné po normálním konci rally neruší již vzniklý sportovní výsledek a conduct udělený po rally může vytvořit další samostatnou změnu skóre. Dopad na skóre se proto neukládá jako jediný vzájemně výlučný enum, ale jako seřazený autoritativní seznam `score_mutations`; běžná rally obsahuje jednu, replay žádnou bodovou a pravidlově dovolený následný Conduct Stroke může přidat další.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Rally záznam dále uchová její délku, odhadovaný počet úderů a aktuální stav všech tří stamina systémů obou hráčů po rally. To umožní pozdější grafy průběhu stamina bez nutnosti ukládat každý úder nebo celý interní mikrostav rally.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Autoritativní časová osa dále ukládá skutečně uplynulou dobu od konce předchozí rally ke kontaktu následujícího podání. Záznam běžné mezery uchová nejméně výslednou délku, role hráčů, zvolené restart intents, dominantní důvod případného prodloužení a jakýkoli prompt či conduct následek. Interní readiness složky lze uchovat pro Replay a diagnostiku, ale délka zápasu používá právě jeden výsledný elapsed interval, nikoliv jejich součet. Každá přestávka mezi gamy je samostatná časová událost se skutečnou délkou; zdravotní událost navíc uchová zdravotní přestávku, její skutečnou délku a následné rozhodnutí `pokračovat / RET`.

Nezaviněné vnější přerušení živé rally ukládá typ `External Interruption`, konkrétní důvod, skutečně uplynulý čas a oficiální vyřešení `Yes Let / replay`; skóre před opakovanou rally zůstává stejné.

**[POZDĚJI]** Nad autoritativním rally logem lze přidávat podrobnější veřejné i Admin statistiky, aniž by první verze musela ukládat shot-by-shot trajektorii.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Délka zápasu vzniká součtem délek rally a všech skutečně uplynulých časových událostí mezi nimi, včetně běžných mezer, přestávek mezi gamy a zdravotních přestávek. Délka a odhad počtu úderů jednotlivé rally vycházejí z jejího skrytého průběhu, nikoliv z dodatečně náhodně připojeného čísla nezávislého na sportovní události.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Délka, odhad úderů a zátěž rally vznikají společně z openingu, 0–24 abstraktních segmentů a terminální fáze podle verzovaného kalibračního profilu; nejsou to nezávislé dodatečné hody. Přesný mechanismus, datové zdroje a současné prozatímní mužské benchmarky vymezuje kapitola 17.8.1.

**[ODLOŽENO]** Přesné finální distribuční křivky, pravděpodobnosti a parametry tempa jednotlivých typů segmentů, finální číselný fit běžných pauz, přesné conduct prahy, matematika objektivních přerušení a jejich číselné vazby na styl, únavu, zranění, formát a ostatní vstupy. Kauzální readiness model běžné mezery, hráčská individualita, taktické zrychlení či zpomalení a zákaz dvojího započtení času jsou již rozhodnuté.

---

# 17. Simulační model a rozsahy simulace

**Rozsah kapitoly:** rozsahy simulace, preview, průběh, přerušení a determinismus jsou schopnosti enginu. Simulace vždy používá právě ty sportovní policy a hodnoty, které jsou uložené v daném Runu a platné v simulovaném bodě historie.

## 17.1 Rozsahy

**[ROZHODNUTO V PRINCIPU]** Admin nabídne mnoho rozsahů simulace, například:

- Simulate Next Match,
- Simulate Next Slot,
- Simulate Next Round,
- Simulate Next Tournament,
- Simulate Next Week,
- Simulate Next Season,
- Full Simulation,
- další předvolby,
- vlastní custom rozsah.

Přesný seznam tlačítek a parametry custom rozsahu se ještě dopracují.

**[ROZHODNUTO PRO PRVNÍ VERZI]** `Simulate Next Slot` vyřeší všechny dosud nevyřešené události v nejbližším neuzavřeném slotu. Pokud už uživatel jednotlivě vypočítal některé jeho zápasy, akce dokončí pouze zbývající události a po jejich platném výsledném stavu slot uzavře.

**[ROZHODNUTO PRO PRVNÍ VERZI]** `Simulate Next Match` je dělená akce. Běžné kliknutí vypočítá první dosud nevyřešený zápas aktuálního slotu podle stabilního technického pořadí. Vedlejší rozbalovací část ukáže ostatní nevyřešené zápasy stejného globálního slotu bez nesplněné schedule dependency a dovolí zvolit konkrétní zápas. Uživatelské pořadí výběru nesmí změnit vstupy ani pravděpodobnosti ostatních skutečně současných zápasů podle kapitoly 6.6; pozdější zápas v uloženém pořadí jednoho Match Day Slotu nelze přeskočit, pokud potřebuje následky dřívějšího. **[ODLOŽENO]** Přesné stabilní pořadí, názvy ovládacích prvků a jejich detailní layout.

**[ROZHODNUTO]** Tyto rozsahy nejsou podmíněny jedním globálním `Start Run`. Engine dovolí spustit každý rozsah, jehož vlastní vstupy jsou právě validní: od samostatného zápasu prvních vytvořených hráčů až po pozdější rozsáhlé simulace. Čím širší je požadovaný rozsah, tím širší jsou jeho operation-scoped prerequisites.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI][ENGINE CONTRACT]** Prerequisites tvoří hierarchickou matici podle cíle operace. Každá akce ověřuje pouze svůj cílový objekt a jeho skutečné kauzální závislosti; širší akce zdědí prerequisites všech obsažených užších akcí. Známý červený problém uvnitř zvoleného rozsahu zablokuje tuto hromadnou akci, ale nesmí zablokovat užší nezávislou akci, jejíž vlastní vstupy jsou validní.

| Simulační akce | Povinné minimum pro spuštění |
|---|---|
| `Next Rally / Simulate Game / Rest of Match` | rozehraný zápas, přiřazení oba účastníci, platný formát a skóre, současné hráčské a zápasové stavy a uložený model/random state |
| `Next Match` | oba účastníci nebo platně vyřešené feedery, formát, umístění v losu či plánu, současné stavy a všechny schedule dependencies tohoto zápasu |
| `Next Slot` | slot-start prerequisites všech povinných dosud nevyřešených událostí nejbližšího otevřeného globálního slotu |
| `Next Round` | platný field a los, účastníci či feedery, formáty a schedule a všechny povinné zápasy kola |
| `Next Tournament` | platná Tournament Edition, entry/field/draw, schedule, u Ranked Edition úplná potřebná bodová konfigurace a prerequisites všech obsažených zápasů |
| `Next Week` | všechny povinné události současného weeku a celý kontrakt navazujícího Week Transitionu |
| `Next Season / Full Simulation` | progresivní validace: engine ověří právě přicházející horizont a další závislosti až při jejich přiblížení; úplná vzdálená budoucnost nemusí být vyplněná už při startu |
| `Custom` | sjednocení prerequisites všech výslovně vybraných objektů a časového rozsahu |

Příklad: chybějící bodová tabulka budoucího Ranked turnaje zablokuje `Next Tournament`, pokud je součástí cíle, ale nezablokuje ruční simulaci zcela nezávislého platného zápasu. Jde o praktický výchozí kontrakt první pre-alpha verze; po end-to-end testování jej lze vědomě zpřesnit bez návratu ke globální Setup bráně.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Při práci s jedním rozehraným zápasem nabízí Admin tři navazující rozsahy:

- `Simulate Next Rally` vypočítá právě jednu celou rally,
- `Simulate Game` dokončí právě rozehraný game/set,
- `Simulate Rest of Match` dokončí celý zbytek utkání.

Všechny tři navazují na přesný současný stav zápasu a krokový režim je dostupný v běžném Runu i ve vestavěném `Match Test Labu`. Ani při krokovém zobrazení se zápas nesimuluje po jednotlivých úderech.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Před každým `Simulate Game` a `Simulate Rest of Match` vznikne automatický dočasný návratový bod. Pracovní zápas uchovává všechny takové body v lokální časové ose, nikoliv pouze poslední. Admin se může vrátit a nasimulovat jiný průběh; původní cesta zůstane po dobu práce dočasně dostupná pro návrat a porovnání. Přesná retence těchto pracovních alternativ po opuštění nebo potvrzení zápasu zůstává otevřená.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Po každém kroku `Simulate Next Rally` Admin uvidí dostupné interní informace celé rally: vývoj kontroly a tlaku, změny úsilí, terminální incident, oficiální vyřešení, délku, odhad úderů a změny tří stamina barů. Nejde o povinně veřejný Viewer detail.

**[ROZHODNUTO PRO PRVNÍ VERZI]** `Auto Play` používá tutéž simulační logiku a mění pouze rychlost zobrazení či automatického postupu, nikdy sportovní pravděpodobnosti ani uložený výsledek. Umí postup rally po rally, rychlé přehrávání a přeskočení k nejbližšímu konci gamu nebo zápasu. Lze jej kdykoliv pozastavit; při běžném rally-by-rally režimu se automaticky zastaví na konci gamu a při zdravotní či jiné mimořádné události. `Step Back / Step Forward` jsou čistě read-only pohyb po uložených Post-Rally State Snapshotech.

**[ROZHODNUTO PRO PRE-ALPHA v73]** Admin smí v běžném Runu i Match Test Labu před další rally přepsat hráčovo úsilí nebo gameplan. Jednorázový zásah platí pro další rally; při příštím následném rozhodování ho AI smí změnit. Uzamčená volba platí do výslovného odemčení v kontextu daného zápasu. Zásah se zaznamená s časem/původem a ovlivní pouze budoucí průběh a následky přes skutečný Match Engine. Nevytváří automaticky výhru ani nepřepisuje odehranou historii. Zpětný zásah používá dosavadní alternativní pracovní cestu/branch workflow, nikoliv editaci uloženého Replay. Přesné UI se doladí při testování.

## 17.2 Simulace turnaje

**[PROZATÍMNÍ]** Jednotlivé zápasy turnaje se pravděpodobně vypočítají až ve chvíli, kdy na ně přijde řada, nikoliv celý turnaj dopředu.

**[OTEVŘENO]** Přesná hranice předgenerování losu, match packages a výsledků.

## 17.3 Potvrzení a průběh

**[AKTUÁLNÍ PRE-ALPHA UX v81]** Běžnou bezpečnou pauzu, Pokračovat, změnu cíle, ukončení a souhrn zpřesňuje 27.23. Samostatná okamžitá mid-match pauza níže není totéž tlačítko; její starší kontrakt se nemaže.

**[PROZATÍMNÍ]** Před větší simulací se zobrazí rozsah a potvrzení.

**[ROZHODNUTO V PRINCIPU]** Delší simulace probíhá postupně a průběžně načítá svůj stav.

**[ROZHODNUTO]** Dlouhou simulaci lze bezpečně zastavit. Engine nejprve dokončí právě zpracovávaný individuální zápas, potom úlohu ukončí a dosažený stav ponechá jako neuložené změny k prohlédnutí.

**[ROZHODNUTO]** `Pozastavit okamžitě` je odlišná akce od bezpečného zastavení. Výpočet se zmrazí prakticky ihned v nejbližším technicky přerušitelném okamžiku, klidně uprostřed interního výpočtu zápasu, aniž by čekal na jeho dokončení. Částečný zápas se nestane výsledkem ani se nezobrazí ve Vieweru; jeho interní výpočetní stav se uchová pro přesné `Pokračovat`.

**[ROZHODNUTO]** Po dobu okamžitého pozastavení zůstává dotčená simulační branch uzamčená, protože obsahuje nedokončený výpočet. Pokud uživatel z pozastaveného stavu zvolí `Bezpečně zastavit`, engine výpočet obnoví pouze natolik, aby dokončil právě rozpracovaný zápas, a potom úlohu ukončí.

**[ROZHODNUTO]** Admin ukáže živý postup:

- aktuální sezonu a week,
- právě zpracovávaný turnaj, kolo nebo zápas,
- celkový průběh,
- rychlost simulace,
- odhad zbývajícího času,
- průběžný feed důležitých momentů.

Průběžný feed je pohled na právě relevantní momenty simulace, nikoliv náhrada trvalého World Event Logu ani Notification Centeru z kapitoly 25.6.

**[ROZHODNUTO]** Dlouhá simulace má obecnou akci `Naplánovat zastavení`, nikoliv pouze pevnou volbu zastavit po současné sezoně. Uživatel může zvolit podporovaný budoucí bod, například po konkrétním zápase, kole, turnaji, weeku, sezoně nebo jiném konzistentním bodě historie.

**[ROZHODNUTO]** Naplánovaný bod lze před jeho dosažením změnit nebo zrušit. Volba `Bez předčasného zastavení` nechá úlohu doběhnout až do původně zvoleného cíle simulace. Task Center stále ukazuje původní rozsah, případný naplánovaný bod zastavení a právě zpracovávanou část.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Přechod po posledním Season Weeku `W` používá rozhodnutý `Season Transition` z kapitoly 6.8. Simulace pokračuje do Weeku 1 další sezony pouze tehdy, pokud její zvolený rozsah sahá dál a všechny prerequisites přechodu jsou platně uzavřené.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Každá operace nebo kauzálně či konfliktně propojená skupina, která společně mění více záznamů, používá vlastní transakční hranici. Engine nejprve vypočítá kandidátní výsledky do staging vrstvy, zvaliduje celý batch a teprve potom jej použije jako celek. Pokud například chyba vznikne až u hráče 431 jednoho společného entry batchu, nesmí z něj v autoritativním stavu zůstat potichu zapsaní hráči 1–430. Nezávislé skupiny téhož Simulation Slotu však podle kapitoly 6.6 smějí commitnout odděleně; chyba jedné již platný nezávislý commit nevrací.

**[PROZATÍMNÍ]** Po simulaci se zobrazí souhrn výsledků. Detail souhrnu se přizpůsobí velikosti simulovaného rozsahu.

**[ROZHODNUTO V PRINCIPU]** Po dokončení je dostupný souhrn důležitých událostí celé simulace.

**[PROZATÍMNÍ SMĚR]** Po dokončení většího rozsahu, například weeku nebo sezony, Admin nabídne neblokující soukromý digest nejdůležitějších výsledků, změn, rekordů, překvapení, oranžových a červených stavů a splněných či ohrožených Future Locks s odkazy na podrobnosti. Digest lze zavřít, později znovu otevřít a bez povinného potvrzení okamžitě pokračovat v další simulaci. Nejde o veřejný Viewer článek.

**[ODLOŽENO]** Přesná definice důležitého momentu, míra podrobnosti feedu a pravidla odhadu času.

**[ODLOŽENO]** Přesný technický formát okamžitě pozastaveného mid-match stavu, latence pozastavení a podporovaná nejjemnější granularita plánovaného zastavení. Funkční rozdíl mezi okamžitým pozastavením, bezpečným zastavením a budoucím plánovaným bodem je rozhodnutý.

## 17.4 Determinismus

**[ROZHODNUTO v66, PAQ-127 – PRE-ALPHA CONTRACT]** Stejný uložený výchozí stav, efektivní pravidla a konfigurace, kompatibilní verze modelu, seed a stejný příkaz vedou ke stejnému výsledku včetně zápasů a rally. `Opakovat` jako výslovně nová alternativa použije nový zaznamenaný seed; retry/resume téže operace zachová původní. Replay pouze čte uloženou historii. Toto rozhodnutí nahrazuje starší srpnový odstavec, který tuto otázku ponechal otevřenou.

**[HRANICE]** Stejný seed po změně relevantních vstupů, pravidel nebo verze modelu negarantuje stejný výsledek; reprodukce napříč různými verzemi modelu nebo libovolnými historickými profily není tímto automaticky garantována. Pro nové nativní kariéry platí novější požadavek níže. V rámci téže úlohy se stejnými vstupy nesmí pořadí plánování Candidate Branches měnit výsledky.

**[ROZHODNUTO 22.–24. 12. 2026 – NOVÉ NATIVNÍ KARIÉRY GEN II]** Výchozí režim je `logical-week.v2`. RNG kontrakt nových kariér musí zajistit reprodukovatelnost nezávislou na verzi Pythonu a operačním systému při stejných relevantních vstupech a kompatibilní verzi algoritmu; uložená historie a připnuté starší profily se nepřepisují. Jde o produktový požadavek, nikoli důkaz dosažené platformní parity. Konkrétní novější algoritmus, jeho případné povýšení na default a další hranice kompatibility vyžadují samostatné rozhodnutí; PAQ-128 zůstává otevřeno. Viz [#2412 – potvrzení defaultu](https://github.com/Jasmetk0/squash-tour-beta/pull/2412#issuecomment-8031461280) a [navazující kontrakt](https://github.com/Jasmetk0/squash-tour-beta/pull/2412#issuecomment-8037439635).

**[ROZHODNUTO 26. 12. 2026 – 3B]** Uživatel může v existujícím Runu výslovně přejít na novější simulační model pro budoucí simulaci. Zaznamená se verze a okamžik účinnosti. Dřívější výsledky, události a rally zůstávají beze změny. Replay a ověřování starších stavů vycházejí z původních dat a tehdy účinné verze. Přechod sám nemění výchozí režim RNG ani neuzavírá PAQ-128. [Rozhodnutí vlastníka 3B](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8169066851)

*Příklad k 3B.* Po schváleném přechodu mezi dvěma týdny zůstává dokončený zápas čitelný s původním modelem. Zápasy dalšího týdne se simulují novou verzí.

**[ROZHODNUTO – FORK]** Běžný Fork zachová seed a při nezměněných relevantních vstupech také sportovní budoucnost zdrojové větve. Nový zaznamenaný seed patří pouze výslovně zvolené alternativě, včetně alternativních simulací v Candidate Branches. Viz [rozhodnutí zaznamenané v #2453](https://github.com/Jasmetk0/squash-tour-beta/pull/2453). Například pouhé přejmenování kopie větve nesmí změnit los.

**[ROZHODNUTO PRO PRVNÍ VERZI – ÚZKÝ RETRY CONTRACT]** Opakování téže neúspěšné operace se stejnými vstupy musí vytvořit stejné kandidátní výsledky. Oprava lokální chyby nesmí bez kauzálního důvodu znovu vylosovat rozhodnutí, která na ni nezávisela; přepočítají se pouze dotčený výsledek a jeho skutečné závislosti. Tento starší užší kontrakt chrání opravitelnost batchů a audit; obecný pre-alpha determinismus je od v66 výslovně rozhodnutý výše.

**[ROZHODNUTO PRO LOSOVÁNÍ]** Každá automaticky vytvořená nebo přegenerovaná verze losu má technický `draw_seed`. Stejný draw seed spolu se stejným seznamem účastníků, rankingem, nasazením, typy míst, nastavením turnaje a verzí losovacího algoritmu musí vytvořit totožný los.

Draw seed nemusí být běžně viditelný. Je oddělený od náhodnosti Match Enginu a používá se pro reprodukci, testování a diagnostiku.

## 17.5 Task Center a práce na pozadí

**[ZPŘESNĚNÍ PRE-ALPHA v81]** Browserová karta se může zavřít, zatímco lokální engine pracuje dál. Reconnect, žádný automatický restart úlohy po zániku procesu a globální panel určují 27.23. Nativní tray/dialog níže je samostatná podoba aplikace, ne povinný browserový dialog.

**[ROZHODNUTO]** Dlouhé simulace, importy, exporty a validace se zobrazují v centrálním `Task Centeru` se stavem, průběhem a výsledkem operace.

**[ROZHODNUTO]** Během dlouhé simulace může uživatel:

- používat Viewer,
- prohlížet simulovanou branch v Adminu pouze pro čtení,
- normálně upravovat jiné Runy.

**[ROZHODNUTO]** Po dobu simulace se nesmí měnit její zdrojová branch ani společná data, která právě běžící úloha používá. Viewer tohoto Runu nadále ukazuje poslední uložený stav `Viewer Branch`; rozpracovaná simulace se do něj průběžně nepublikuje.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Bezpečný cílový model používá jemnější zámky: simulovaná branch a skutečně sdílená Runová data jsou zamčená, zatímco jinou nezávislou branch téhož Runu lze prohlížet a upravovat. Dřívější absolutní zámek celého Runu je pouze bezpečný implementační fallback, nikoliv konečný požadovaný UX. Přesná matice branch-local a Run-global mutací ještě není rozhodnutá.

**[ROZHODNUTO V PRINCIPU]** Pokus o konfliktní změnu, například přesun turnaje v právě simulované historii, nikdy nezmění vstupy běžící úlohy. Admin nabídne nejméně vytvoření nové branche z vhodného uloženého bodu před změnou, bezpečné zastavení původní simulace nebo zrušení akce. Nová branch může mít vlastní kalendář a změnu provést bez zásahu do původní simulační historie.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Další pohodlnou možností je uložit konfliktní editaci pouze jako čekající návrh pro provedení po skončení úlohy. Před skutečným použitím se znovu zvaliduje proti novému stavu. Přesné řazení fronty, souběh operací v různých branchích a zacházení se změnou, jejíž vhodný bod už simulace minula, zůstávají otevřené.

**[ROZHODNUTO]** Po dokončení se uvolní zámky zdrojové branche a použitých společných dat a výsledek simulace se v této branchi otevře jako neuložené změny k revizi a případnému ručnímu uložení.

**[ROZHODNUTO]** Pokud uživatel zavírá hlavní okno během dlouhé simulace, zobrazí se tři přesné možnosti:

1. `Pokračovat na pozadí` – okno se zavře, ale lokální engine a úloha pokračují,
2. `Bezpečně zastavit a zavřít` – dokončí se právě zpracovávaný zápas, výsledek se zachová jako Recovery Draft a potom se okno zavře,
3. `Nezavírat` – návrat do aplikace bez změny úlohy.

**[ROZHODNUTO]** Při pokračování na pozadí zůstane engine dostupný přes ikonu v oznamovací oblasti Windows. Ikona ukazuje stav a průběh, dovolí znovu otevřít Task Center a po dokončení zobrazí systémové upozornění. `Ukončit engine` je samostatná akce a při běžící úloze znovu nabídne bezpečné možnosti; zavření hlavního okna samo neznamená ukončení enginu.

**[ROZHODNUTO V PRINCIPU]** Po znovuotevření aplikace se Task Center napojí na stále běžící úlohu nebo ukáže její bezpečně zastavený výsledek. Pád či vypnutí počítače nemůže předstírat pokračování na pozadí: po dalším spuštění se použije poslední bezpečně zachovaný stav a obecný Recovery Draft workflow. Přesná podpora automatického pokračování jednotlivých typů úloh po restartu zůstává odložená.

## 17.6 Plánování Candidate Branches

**[OMEZENÍ PRE-ALPHA v81]** V běžném Run ovládání současně běží nejvýše jedna autoritativní simulace, viz 27.23. Níže zachovaný obecný plán souběhu není povolením více současných Run úloh v pre-alphě; dávkové Lab testy jsou samostatný kontrakt.

**[ROZHODNUTO]** Více kandidátních simulací lze spouštět těmito způsoby:

- `Auto` – výchozí režim, engine volí vhodný plán podle hardwaru,
- `Sequential` – vždy se dokončí celý jeden kandidát a potom další,
- `Lockstep by Week` – kandidáti postupují společně po weecích,
- `Lockstep by Season` – kandidáti postupují společně po sezonách.

**[ROZHODNUTO]** Lze zvolit souběžnost `1`, `2`, `4` nebo `Auto`. Kandidáti nad aktuální kapacitu čekají ve frontě.

**[ROZHODNUTO]** Způsob plánování smí měnit pouze pořadí práce, čas a spotřebu prostředků. Při stejném výchozím stavu a stejných seedech musí každý kandidát dát stejný výsledek bez ohledu na zvolený plán.

## 17.6.1 Automatická simulace a režim se zásahy (v71)

**[ROZHODNUTO PRO PRE-ALPHA]** Dva režimy mají stejný autoritativní engine a zvolený simulační rozsah. Automatický režim provede podporovaná hráčská/turnajová rozhodnutí samostatně. Režim se zásahy pozastaví postup ve vybraných vhodných rozhodovacích bodech a nabídne ruční volbu nebo ponechání rozhodnutí AI. Jde o ovládání, nikoliv jinou úroveň podrobnosti sportovního modelu.

Admin volí jednoho či více hráčů, konkrétní turnaje, podporované typy rozhodnutí a další podmínky zastavení. Ostatní volby probíhají automaticky. Dostupné nastavení při pauze dovolí výběr změnit či zastavování úplně vypnout; nové nastavení ovlivní následující rozhodnutí. Každá branch si nastavení uchová i po zavření aplikace. Přesný katalog kategorií, četnost a UI se doladí testováním, nikoliv pauzou u každé rally všech hráčů.

**[ROZHODNUTO]** Čekající rozhodnutí, skutečné podklady, možnosti a AI kontext se bezpečně zachovají po zavření a opětovném otevření. Engine v této branchi za Admina čekající volbu neudělá. Restart ani pouhé čtení nemění nabídku a nespotřebují sportovní RNG. Změna relevantních vstupů označí nabídku jako zastaralou, zabrání potvrzení původního kontextu a vyžádá novou nabídku. Změna filtru či pouhé navigace sama podklady nemění.

**[ROZHODNUTO][DETERMINISMUS]** Při stejném výchozím stavu, pravidlech, verzi modelu a seedu mají oba režimy stejné sportovní výsledky, pokud se vždy použije původní AI volba. Čtení, pauzy a vysvětlení nesmějí přelosovat rozhodnutí nebo ovlivnit ostatní současné události. Technický audit ovládání se může lišit. Současné volby nadále čtou společný pre-slot snapshot; postupně zobrazené nabídky nesmějí získat cizí dosud neúčinné výsledky.

**[ROZHODNUTO]** Ruční override změní konkrétní rozhodnutí, nikoliv automaticky osobnost či trvalé preference. Všechny skutečné kauzální následky se ale přenesou dál a mohou změnit veškerá další rozhodnutí i celou kariéru. Trvalá změna profilu je oddělený explicitní Admin zásah.

## 17.6.2 Vysvětlení AI, realističnost a historie rozhodnutí (v71)

**[ROZHODNUTO PRO PRE-ALPHA]** Podporované hráčské a turnajové AI volby mají dohledatelné skutečně zvažované možnosti, hlavní důvody, tehdejší dostupné informace, výslednou volbu a původ AI/Admin. Vysvětlení pochází ze skutečného rozhodovacího výpočtu, ne z dodatečně vymyšleného příběhu. Historie v Adminu umožní filtrování hráčem, turnajem, typem a časem a uchová tehdejší kontext; novější AI ji zpětně nepřepočítá. Přesná podrobnost a objem záznamů se určí při implementaci/testování bez záměny rozhodovací evidence za generativní autoritu.

**[ROZHODNUTO]** Nabídka pro ruční zásah řadí podporované možnosti podle toho, jak pravděpodobně by je tehdejší hráčská či turnajová AI zvolila. Ukáže pro/proti a kontextové hodnocení realističnosti. Není-li skutečná modelová pravděpodobnost k dispozici, zobrazí relativní skóre/pořadí, nikoliv vymyšlené procento. Pravděpodobnost AI volby není pravděpodobnost vítězství ani univerzální důkaz realističnosti.

**[ROZHODNUTO – VÝJIMKA Z OBECNÉHO ČERVENÉHO BLOKU]** Realističnost používá stupňovaná žlutá/oranžová/červená varování; přesné prahy se kalibrují. Extrémně nerealistická, ale proveditelná volba je potvrditelná po výslovném upozornění s auditem. Technicky/fyzicky nemožná akce nadále blokuje pouze dotčenou operaci. UI musí odlišit překonatelné červené upozornění od nepřekonatelné validační chyby. Světová jednička v poli, kde je další nejlepší #500, zpravidla vyvolá silné varování, ale návrat po zranění či jiné skutečné okolnosti mohou jeho význam změnit.

**[MIMO POVINNÝ ROZSAH PRE-ALPHA]** Přepínač pohledu hráče a úplného Adminu. **[NOVĚ ROZHODNUTO PRO PRE-ALPHA v81]** Podporovaná AI rozhodovací situace se připraví k prověření/kopii do odpovídajícího Labu podle 27.23; tím se nahrazuje dřívější odklad této konkrétní části. Admin má pravdivý interní pohled, ale samotná AI a pořadí jejích návrhů stále používají jen oprávněné tehdejší informace. Tento odklad neruší již povinný globální Match/Tournament/Player Lab ani Run → Lab kopie jejich podporovaných scénářů.

## 17.7 Podrobnost a výkon simulace

**[ROZHODNUTO V PRINCIPU]** První funkční verze simulace může být výrazně jednodušší. Dlouhodobým cílem je postupně rozšířit Match Engine, vývoj, hráčskou AI a ostatní simulaci do extrémní podrobnosti.

**[ROZHODNUTO][ENGINE INVARIANT]** Každý Run má verzované nastavení úrovně podrobnosti simulace. Zvolená úroveň určuje, které podporované modely a výpočty se v daném Runu skutečně používají; Run si musí uchovat použitý profil i verzi modelu kvůli historii a reprodukovatelnosti.

**[PROZATÍMNÍ SMĚR]** Engine má umožnit snížit podrobnost náročné hromadné simulace a odložit výpočet nepotřebných analytických dat, například některých pravděpodobností, aby dlouhé rozsahy netrvaly zbytečně dlouho.

**[ODLOŽENO]** Přesné profily podrobnosti, jejich názvy, úplná konfigurační hierarchie, hranice povinných a volitelných výpočtů, možnost zpětného dopočtu pravděpodobností, potřebné historické snapshoty modelu a cache. Výslovně zatím není rozhodnuto, zda půjde detail přepisovat také podle Tour, kategorie, Tournament Edition nebo užší úrovně.

## 17.8 Základní kontrakt Match Enginu

**[ROZHODNUTO]** Match Engine simuluje každý konkrétní zápas z relevantních skutečných vstupů obou hráčů. Nevybere vítěze pouhým porovnáním OVR ani rankingu.

**[ROZHODNUTO V PRINCIPU]** Mezi vstupy budou postupně patřit zejména aktuální atributy, forma, únava, zdraví, styl, zvolený gameplan, matchup obou stylů, odhad soupeře, průběžná adaptace a náhoda. První verze může používat menší podmnožinu, ale architektura nesmí předpokládat, že OVR je jedinou sportovní pravdou.

**[ROZHODNUTO]** Výsledek rozhodování hráčské AI a výsledek samotného fyzického zápasu jsou dvě navazující, ale odlišné vrstvy: AI volí podle svého omezeného odhadu, zatímco Match Engine vyhodnocuje skutečný stav a reálné provedení. Správně zvolený gameplan se nemusí podařit provést a špatný odhad může vést k nevhodné taktice.

### 17.8.1 Granularita a průběh rally

**[ROZHODNUTO PRO PRVNÍ VERZI]** Každý zápas se simuluje rally po rally. První verze nesimuluje jednotlivé údery a souřadnice míče, ale jedna rally zároveň není jediný statický náhodný hod.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Interní rally pipeline má čtyři navazující vrstvy:

1. `Rally Setup` — server, strana podání, jednoduchá volba podání, return a počáteční stav,
2. `Control / Pressure Development` — jedna nebo více skrytých změn kontroly, tlaku, úsilí a individuální zátěže,
3. `Terminal Incident` — fyzická událost ukončující nebo přerušující rally,
4. `Official Resolution & Consequences` — oficiální rozhodnutí, dopad na skóre, čas a následný fyzický stav.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Skrytý model kontroly a tlaku používá pět stavů: `strong control A`, `slight control A`, `neutral`, `slight control B` a `strong control B`. Během jedné rally může mezi stavy přejít vícekrát podle schopností, stylů, gameplanů, fyzického stavu, zvoleného úsilí a náhody.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Přechod používá lokální setrvačnost. V běžném segmentu kontrola zůstane ve stejném stavu nebo se posune o jeden stupeň; dvoustupňový posun vyžaduje významný sportovní zlom a přímý obrat `strong control A ↔ strong control B` je pouze vzácná prudká reversal situace. Relevantní atributy, styl, gameplan, únava, fyzické a mentální stavy ovlivňují získání i udržení kontroly, malá náhodnost zachovává variabilitu a žádné pravidlo nevynucuje střídání hráčů. Přesná transition matrix zůstává kalibrací.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Rally má `control_segment_count` v rozsahu `0–24`. Může skončit přímo v Rally Setupu podáním nebo prvním returnem; tehdy má nula control segmentů, ale jeden nebo dva odhadované údery. Pokud opening pokračuje, začínají control segmenty. Běžná rally má převážně `1–10` segmentů, po desátém postupně roste closure pressure a 24. segment je tvrdý technický strop. Na stropu vznikne kontextově vážený terminální incident podle skutečné kontroly, atributů a stavů, nikoliv mechanický hod 50:50. Segment je sportovní fáze s možnou změnou kontroly, ne jeden úder.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Minimální `Rally Setup` zachytí:

- aktuální skóre, servera, service box a právě platná pravidla zápasu,
- skutečně uplynulý čas a recovery od předchozí rally,
- relevantní jednotlivé atributy, Form a Match Sharpness,
- Fatigue, aktivní zdravotní omezení, všechny tři fyzické bary a oba mentální bary,
- styl, matchup, současný gameplan, zvolenou míru úsilí a volbu podání/returnu,
- tlak vyplývající z aktuálního stavu gamu a zápasu,
- identitu/verzi modelu a náhodný stav potřebný pro přesný Replay v rámci podporovaného kontraktu.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** `Rally Setup` a každý následný abstraktní kontext určují vlastní váženou podmnožinu relevantních jednotlivých atributů ve třech rolích: `Primary` přímo řídí hlavní sportovní úkol, `Supporting` upravuje kvalitu či stabilitu provedení a `Constraint` omezuje dosažitelný výsledek při zjevné slabině. Engine proto v každé rally nepoužívá jeden stejný průměr ani souhrn všech atributů: například připravený útočný drop, obranné vybírání v protažení a dlouhá trpělivá rally aktivují jiné kombinace technických, pohybových, taktických, mentálních, fyzických a kreativních schopností. Aktuální fyzické a mentální stavy se aplikují až na provedení relevantního úkolu. Jeden kauzální vstup ani jeho materializovaný následek se v témže výpočtu nesmí započítat dvakrát. Jde stále o abstraktní rally model, nikoliv shot-by-shot simulaci.

**[ROZHODNUTO][ENGINE INVARIANT]** OVR, ranking, Travel Load ani Financial Level nesmějí do téže rally vstoupit znovu jako obecný přímý bonus, pokud se jejich relevantní vliv už materializoval v konkrétních atributech, Fatigue, Health, přípravě, recovery nebo dynamických barech. Tím se brání dvojímu započítání; výslovně povolený malý Financial Level modifier delší přestávky se aplikuje pouze v recovery procesu podle kapitoly 19.2, ne v samotném sportovním výpočtu každé rally.

**[ROZHODNUTO][ENGINE INVARIANT]** Stav kontroly a tlaku je interní mechanismus rally. Není automaticky veřejnou statistikou, OVR ani `Surprise Score` a nesmí se s těmito vrstvami významově zaměnit.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Každý abstraktní úsek skrytého průběhu vypočítá sportovní vývoj a fyzickou zátěž zvlášť pro každého hráče. Z tohoto společného průběhu potom konzistentně vznikne terminální incident, délka rally, odhad počtu úderů a stav stamina.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** `estimated_shot_count`, `active_rally_duration` a individuální workload se nikdy negenerují jako tři nezávislé kosmetické hodnoty. Přímý konec v openingu přidá jeden nebo dva údery; každý další segment společně přidává kontextově vzorkovaný počet úderů, vlastní `Phase Pace`, čas a asymetrickou zátěž a terminální fáze přidá pouze sportovně odpovídající závěr. Rychlá útočná sekvence, trpělivá hloubka, obranné získávání pozice a vyčerpaná pozdní fáze proto mohou mít při stejném počtu úderů jiný čas i workload. Dřívější pracovní představa „obvykle 2–5 úderů na segment“ je pouze implementační aproximace k následnému fitu, nikoliv vědecká konstanta.

**[ROZHODNUTO][ENGINE CONTRACT]** Číselná vrstva používá historicky verzovaný `RallyCalibrationProfile`, nejméně podle podporovaného soutěžního/cohortového profilu a verze modelu. Profil určuje opening-end rate, distribuci úderů a tempa segmentů, closure pressure, koridory mediánu a vyšších percentilů, korelaci úderů s časem a dlouhý pravý ocas. Styl, schopnost zakončení a retrievalu, gameplan, matchup, skóre, únava a ostatní Rally Setup vstupy profil kontextově posouvají; nesmějí však vytvořit druhý nezávislý přepočet po hotové rally.

**[PROZATÍMNÍ KALIBRACE PRE-ALPHA – MUŽSKÝ ELITNÍ PROFIL]** Prvním acceptance koridorem je medián přibližně `11–13` úderů a 75. percentil přibližně `19–23` úderů napříč dostatečně velkým reprezentativním vzorkem. Nejde o cíl každého hráče ani zápasu: [Cross Court Analytics review na konci roku 2023](https://crosscourtanalytics.com/blog/cxvpu622gug21qvzab2v1r1hpsny1a) ukazuje matchupové hráčské průměry zhruba od `13,5` u rychle zakončujících profilů po `20` u nejvytrvalejších profilů. [Novější akademická kontrola publikovaná roku 2023](https://efsupit.ro/images/stories/aprilie2023/Art%20126.pdf) nad 14 mužskými PSA zápasy z let 2018–2020 uvádí průměr `18,6` úderu, `25,1 s` na rally a přibližně `1,34 s` mezi kontakty; kvůli convenience sample a rozdílu průměr versus medián se tato čísla nekopírují jako jedna povinná distribuce.

**[KALIBRAČNÍ PROVENANCE A OMEZENÍ]** [Práce Murray et al. publikovaná roku 2016](https://pubmed.ncbi.nlm.nih.gov/27494689/) s mediánem `13` úderů, 75. percentilem `25`, 95. percentilem `42` a maximem `157` se uchovává jen jako historický benchmark a kontrola dlouhého ocasu, nikoliv jako současný default. [Větší veřejná PSA analytika přibližně 13 000 rally a 200 000 úderů](https://crosscourtanalytics.com/blog/how-long-is-a-typical-squash-rally) podporuje současný medián mužů `11–13` a 75. percentil `19–23`, ale sama upozorňuje na převahu pozdějších turnajových kol. Ve veřejných zdrojích není k v59 úplný oficiální PSA dataset sezony 2025/26 se všemi percentily; 95. percentil proto pre-alpha nezamyká falešně přesným moderním číslem. Extrémy přes 100 úderů zůstávají možné, ale velmi vzácné. Nová kvalitnější data smějí změnit kalibrační profil a jeho verzi, nikoliv historické již odehrané rally.

### 17.8.2 Podání a začátek rally

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** `Rally Setup` ukládá servera a levou či pravou service box. Hráčská AI volí `safe / normal / aggressive`: safe snižuje fault a opening pressure, aggressive zvyšuje šanci slabého returnu či výjimečného přímého bodu, ale také faultu nebo attackable serve; normal leží mezi nimi. Přesné pravděpodobnosti se kalibrují.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Neexistuje automatický obecný server bonus. `Serve Execution × Return Execution` společně určí opening state; běžně jej posunou nejvýše o jeden stupeň od neutral a silná počáteční kontrola či přímý konec jsou výjimečné. Podání působí jen při openingu. Jakmile vznikne první control segment, nepokračuje žádný skrytý persistentní serve modifier; kauzálně získaná kontrola však může přirozeně přetrvat podle běžné transition logiky. Váha podání tak odpovídá squashi, nikoliv tenisu. Vliv může být větší na slabší úrovni nebo proti mimořádně slabému returnu; přesné trajektorie a podrobné typy podání do pre-alpha nepatří.

### 17.8.3 Terminální příčina a oficiální vyřešení

**[ROZHODNUTO PRO PRVNÍ VERZI]** Konec rally odděluje fyzický terminální mechanismus od vysvětlení, proč nastal. Clean winner, forced error a unforced error jsou kontexty, nikoliv náhrada za mechanismus typu tin/down, out, not up nebo nevrácený platný míč. Oficiální rozhodnutí a dopad na skóre tvoří další samostatné vrstvy podle kapitoly 16.4.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** `Terminal Incident` používá katalog a vrstvený Rally Resolution Record z kapitoly 16.4. Běžné míčové konce rozlišují neodpovězený good return, fault podání a return `down / out / not up`; pravidlová zastavení zvlášť rozlišují interference, zásah hráče míčem, procedurální či oficiální stop, míč/kurt/vnější prostředí, zdraví a conduct. Terminální záznam dále nese actor, podporovaný subtype, dostupná fakta o poslední rozhodující situaci a případný terminální shot metadata, aniž by engine ukládal celou shot-by-shot trajektorii. Pravidlovým výchozím podkladem tohoto kontraktu jsou `World Squash Rules of Singles Squash 2025 V1.2.2`, účinné od 1. 9. 2025; rules resolver i použitá ruleset verze jsou historicky verzované, aby budoucí změna pravidel nepřepsala staré zápasy.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Interference se simulují zjednodušeně podle tlaku, pohybu a clearingu a rozhodnutí rozhodčího se považuje za správné:

- `No Let` — nevznikla skutečná interference, míč nebyl hratelný nebo si hráč vytvořil špatnou cestu sám,
- `Yes Let` — vznikla skutečná interference, dobrý return byl možný a soupeř se přiměřeně pokusil uvolnit prostor,
- `Stroke` — soupeř prostor neuvolnil, zablokoval švih nebo zabránil pravděpodobnému vítěznému úderu.

Minimální pravidlový kontext interference umí rozlišit omezení výhledu, přístupu k míči, prostoru pro rozumný švih a svobody hrát na přední stěnu; možnost `good return / winning return`, clearing effort, striker effort a path, minimal interference, pokračování po interferenci, excessive swing, turning a first/further attempt. Nejde o souřadnicovou simulaci: tyto hodnoty jsou diskrétní interní fakta vytvořená z abstraktní situace a finální verdikt z nich určí verzovaný rules resolver.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI][ENGINE INVARIANT]** Engine nejprve vytvoří pravdivá situační fakta nezávislá na verdiktu a potom z jejich kombinace a historicky platné verze pravidel deterministicky odvodí správný bod, `No Let`, `Yes Let` nebo `Stroke`. Pre-alpha nepřidává náhodnou chybu rozhodčího, takže `initial_official_call = final_official_call`; pole zůstávají oddělená kvůli budoucímu rozšíření. Pozdější model smí mezi ground truth a finální call vložit referee perception, omylný initial call, review a corrected final call, ale nesmí zpětně změnit samotnou sportovní pravdu situace.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** `BALL_HIT_PLAYER` se neodkládá celý do pokročilé verze. Minimální rules resolver zná, koho a v jaké fázi míč zasáhl, zda by return byl good či winning, zda mířil přímo na přední stěnu nebo nejprve na jinou stěnu, zda šlo o first/further attempt, turning a případné úmyslné zachycení. Tato malá sada flagů stačí k výběru podporovaného bodu, Letu nebo Stroke bez modelování přesné trajektorie.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Nezaviněný vnější incident, který zasáhne právě probíhající rally, se vyřeší jako `External Interruption → Yes Let`: nikdo nezíská bod, rally se ze stejného skóre zopakuje a autoritativní log uloží důvod přerušení. Pokud incident nastane až po řádném skončení rally, již získaný bod zůstává. Událost způsobená hráčem se neposuzuje automaticky jako vnější přerušení, ale podle příslušných pravidel hráče, interference nebo conduct.

**[OTEVŘENO, VÝSLOVNĚ PŘESKOČENO]** Přesná hranice, po které vnější incident přestane být pouze krátkým přerušením s Yes Let a vytvoří stav `Suspended`, včetně časového prahu a navazujícího workflow. Základ Yes Let, nulový bod a replay rally se tím znovu neotevírají.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Běžná mezera se měří od konce předchozí rally po kontakt následujícího podání. Engine nejprve vytvoří čtyři kauzální časy připravenosti a další rally může začít až v jejich maximu:

`next_serve_contact = max(server_ready, receiver_ready, official_ready, court_ready)`

`server_ready` a `receiver_ready` zohledňují délku a individuální workload předchozí rally, aktuální fyzický a zdravotní stav, mentální reset, přesun do service boxu nebo return position, přirozenou hráčskou tendenci, aktuální taktický záměr a malou reprodukovatelnou variabilitu. `official_ready` a `court_ready` zachycují pouze skutečné procedurální či objektivní překážky. Složky se nesčítají: skutečný elapsed čas je jejich překryté maximum a stejnou dobu získají oba hráči jako svou individuálně účinnou recovery právě jednou.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Každý hráč má odvozený `Between-Rally Restart Profile` se zvláštní tendencí při podání a při returnu. Nejde o 58. schopnostní atribut ani o trvalý výkonový bonus: je to stabilnější behaviorální preference odvozená z hráčovy individuality, relevantních mentálních a taktických atributů, Natural Style Profile a reprodukovatelného individuálního variation seedu. Vnitřní `Tempo` během rally zůstává jinou osou. Rychlý hráč může chodit podávat téměř okamžitě, pomalejší hráč si přirozeně bere více času a tentýž hráč se může jako server chovat jinak než jako receiver.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Před každou další rally hráčská AI volí role-specific `restart_intent = accelerate / natural / delay`. Může zrychlit, aby soupeři omezila recovery a mentální reset, udržela vlastní momentum nebo zatlačila na hráče, který nemá rád rychlé navázání. Může zpomalit kvůli vlastní recovery, uklidnění, změně rytmu, přerušení soupeřova momenta nebo jako součást gameplanu. Volba vychází z nedokonalého odhadu vlastní i soupeřovy únavy, jejich restartových preferencí, předchozí rally, skóre a důležitosti bodu, mentálního stavu, dosavadního vzorce, gameplanu a již obdržených promptů či postihů. Může být dobrá, špatná nebo se nepodařit; soupeř ze stejné delší pauzy také odpočívá a rychlý restart může unavenému iniciátorovi uškodit.

**[ROZHODNUTO][ENGINE INVARIANT]** Restart intent nevytváří magický přímý bonus k příští rally. Jeho účinek vede pouze přes skutečně uplynulou recovery, připravenost, nedokonalé provedení a malý krátkodobý `restart pressure / rhythm disruption` kontext. Ten závisí na rozdílu mezi skutečným tempem a očekáváním soupeře, jeho adaptabilitě, Focus, Composure, Self Control a opakování vzorce; není garantovaný, časem slábne a nesmí podruhé započítat tutéž recovery nebo tentýž atribut.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Přirozeně delší zotavení po mimořádně dramatické či fyzicky náročné rally se odlišuje od bezdůvodného taktického zdržování. Zjednodušený verzovaný tempo/conduct resolver vyhodnotí pozorovatelnou přiměřenost doby, objektivní důvody a dosavadní zásahy; nečte hráči tajně myšlenky. Minimální eskalace podporuje `bez zásahu → prompt k pokračování → Conduct Warning → při pokračujícím či opakovaném porušení Conduct Stroke` přes již existující conduct a `score_mutations` rámec. Pre-alpha nadále nemá náhodné chyby ani individuální profily rozhodčích; jemná subjektivita, rozdílná přísnost a úplná vyšší conduct eskalace patří do pozdější verze.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Review, vysoušení či čištění kurtu, problém s míčem, zdravotní přestávka a delší procedurální vysvětlování jsou samostatné autoritativní časové události. Jejich skutečný čas již hráčům poskytuje recovery a readiness; po jejich skončení se automaticky nepřipočte celá nová běžná mezera. Hráči mají být připraveni navázat bez zbytečného dalšího zdržení.

**[PROZATÍMNÍ KALIBRACE PRE-ALPHA – MUŽSKÝ ELITNÍ PROFIL]** Napříč reprezentativním vzorkem mají běžné mezery bez samostatné dlouhé události ležet převážně přibližně v `8–18 s` s průměrem kolem `13 s`. Velmi rychlé navázání po krátké rally a zrychlujícím intentu může být přibližně `5–9 s`; přirozený reset po mimořádně náročné rally přibližně `15–25 s`. Interval přes `30 s` obvykle vyžaduje konkrétní objektivní událost nebo vyvolá posouzení možného time-wastingu, nejde však o globální tvrdý fyzikální cap. Jde o verzovaný acceptance profil určený k rekalibraci nad většími současnými daty, nikoliv o povinných třináct sekund po každé rally.

**[KALIBRAČNÍ PROVENANCE A OMEZENÍ]** Veřejná observační analýza 20 gamů, 7 mužských profesionálních zápasů a 392 intervalů uvádí průměr běžného inter-rally intervalu přibližně `13 s`; intervaly delší než 30 sekund kvůli review či čištění kurtu ze vzorku vyloučila, takže nedokládá celý pravý ocas ani univerzální limit. Současná `PSA Squash Tour – WSO Directive 2025/26` neukládá jeden pevný počet sekund pro každou rally: vyžaduje prompt readiness, výslovně rozlišuje přirozený čas po dramatické rally od taktického zdržování a mezi příklady time-wastingu uvádí opožděné podání, pomalou chůzi, nadměrné odrážení míčku či zbytečné diskuse. Čísla výše jsou proto pracovní kalibrací, zatímco kauzální a pravidlová struktura je závazný pre-alpha kontrakt.

**[POZDĚJŠÍ POKROČILÁ VERZE]** Chyby rozhodčích, individuální referee profily a jejich rozdílná přísnost či konzistence, detailní video review, sporné video verdikty, úplná vyšší conduct eskalace, přesné trajektorie a jemnější úsudek o úmyslu, nebezpečnosti či clearingu nad minimálními pre-alpha flagy.

**[ODLOŽENO]** Přesná transition matrix, číselné vazby atributů, stylů, gameplanů a stamina na skryté stavy, podoba růstu closure pressure po desátém segmentu, pravděpodobnosti jednotlivých terminálních triggerů a jejich subtypů, per-segment sampling, finální parametry RallyCalibrationProfile, restartových distribucí a conduct thresholds, analytické připsání i interference. Rally-by-rally granularita, čtyřvrstvá pipeline, pět setrvačných stavů kontroly, rozsah `0–24` segmentů, kontextové role atributů, pouze úvodní účinek podání, kauzální a taktické tempo mezi rally, deterministický rules resolver, terminální katalog a oddělení výsledkových vrstev jsou již rozhodnuté.

### 17.8.4 Zdravotní a časové události

**[ROZHODNUTO PRO PRVNÍ VERZI]** Match Engine mezi rally zpracuje také podporované zdravotní přestávky a přestávky mezi gamy. Stamina recovery vždy vychází ze skutečně uplynulého času a nikdy neprovádí reset. Zdravotní rozhodování a jeho statusy popisuje kapitola 11.5; autoritativní časové a zdravotní záznamy kapitola 16.4.

## 17.9 Match Reconstruction ručně zadaného výsledku

**[ROZHODNUTO PRO PRVNÍ VERZI]** Ručně zadávaný zápas používá `Match Reconstruction`. Adminem zadaná fakta, například vítěz, výsledek nebo přesné skóre gamů, se stanou závaznými constraints. Engine nad nimi vytvoří více úplných validních průběhů zápasu místo jediného hrubého dopočtu pouze z výsledku.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Počet kandidátů není pevný a Admin jej nastaví pro každou rekonstrukci. Všechny kandidáty musí splnit uzamčená fakta, ale mohou se lišit délkou, průběhem rally, kvalitou výkonu obou hráčů, stamina a dalšími neuzamčenými podporovanými událostmi.

**[ROZHODNUTO][ENGINE INVARIANT]** Nevybrané kandidáty jsou pouze preview a nesmějí změnit formu, stamina, zdraví, statistiky ani historii. Teprve výslovná akce `Vybrat tuto rekonstrukci` zapíše jediný zvolený kandidát jako autoritativní zápasový průběh a všechny následky se odvodí právě z něj.

**[ROZHODNUTO PRO PRVNÍ VERZI]** `Constraint Builder` dovoluje kombinovat velké množství podporovaných podmínek jako přesné hodnoty, rozsahy, minima a maxima. Vedle vítěze, výsledku a skóre lze omezovat například celkovou délku zápasu nebo rozsah formy či výkonu hráče. Přesný úplný katalog proměnných zůstává otevřený.

**[ROZHODNUTO PRO PRVNÍ VERZI]** U formy Builder významově odděluje vstupní `Pre-match Form`, dosažený `Match Performance` a odvozenou `Post-match Form`. První dvě vrstvy lze omezovat samostatně; `Post-match Form` se standardně dopočítá až z vybrané rekonstrukce podle kapitoly 11.5.

**[ROZHODNUTO]** Constraint Builder před generováním společně zvaliduje všechny podmínky a používá globální systém závažnosti z kapitoly 25.6: podle závažnosti zobrazí oranžový nebo červený vykřičník a vysvětlí příčinu, dopad a možnosti opravy; červený stav zablokuje pouze dotčenou operaci. Přesné prahy a zařazení extrémně nepravděpodobných či výpočetně náročných zadání nejsou pevně rozhodnuté.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Všech X kandidátů se nejprve zobrazí společně v kompaktním přehledu. Každý lze rozkliknout do úplného read-only Admin detailu se všemi dostupnými interními údaji, zejména rally logem, časovou osou, stamina, formou, zdravotními událostmi a rozhodnutími; otevření detailu samo nic necommitne.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Seznam kandidátů lze řadit. Výchozí pořadí je pořadí jejich nalezení; podporované alternativy mohou zahrnout odhadovanou pravděpodobnost, `α`, délku nebo výkon hráčů. Úplný katalog řadicích polí a dostupnost statistických řazení podle množství provedených pokusů zůstávají otevřené.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Simulačně významná ruční změna kandidáta nesmí potichu přepsat jeho již vygenerovaný průběh. Změněná hodnota se stane novou constraint a nový konzistentní kandidát se vygeneruje až po výslovném spuštění tlačítkem, nikoliv automaticky po každém úhozu. Původní kandidáti zůstanou v dočasné historii pro porovnání a návrat až do potvrzení zápasu.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Po potvrzení zápasu se jako autoritativní historie zachová pouze vybraný kandidát. Ostatní kandidáti se zahodí, pokud je Admin předtím výslovně neuložil podporovanou samostatnou akcí; samotné preview nikdy nevytváří následky.

**[ROZHODNUTO PRO PRVNÍ VERZI; SCOPE UPŘESNĚN v71/v73]** Hledání průběžně ukazuje stav a varování; nevybrané kandidáty jsou pouze preview a nesmějí měnit autoritativní historii. Dřívější nabídka tří cest včetně vynucení není nynější schválený pre-alpha kontrakt. Chování při nenalezeném validním průběhu a potřeba vynucujícího režimu jsou odloženy na testování podle PAQ-104/106. Neúspěšné omezené hledání není důkaz nemožnosti. Bez nové výslovné volby constraints se hard fakta nepřepisují; commitnout lze jen vybraného validního kandidáta.

**[ROZHODNUTO V PRINCIPU]** Pravděpodobnostní výstupy významově oddělují:

- `p` — přirozenou pravděpodobnost či četnost události,
- `δ` na škále `−1 až +1` — směr a vzdálenost výsledku vůči nejpravděpodobnější nebo typické oblasti distribuce,
- `α` na škále `0 až 1` — velikost této vzdálenosti bez směru, v současném konceptu protějšek velikosti `δ`, nikoliv jiné jméno pro `p`.

Referenční distribuce vzniká ze simulací a nesmí být uměle nucena do Gaussovy křivky. Přesný výpočet, normalizace a kalibrace `δ` a `α`, jejich vztah ve více rozměrech a chování u více stejně typických vrcholů zůstávají otevřené a budou se rozsáhle testovat.

**[PROZATÍMNÍ]** Při prvním použití je pracovním výchozím počtem deset kandidátů. Hodnota deset není pevné produktové pravidlo a po testování se může změnit.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Po prvním použití si engine pamatuje poslední zvolený počet kandidátů jako uživatelskou výchozí hodnotu; před každou rekonstrukcí jej lze znovu změnit.

**[SMĚR]** Nad stejným `Constraint Setem` se pracovně oddělují akce `Validate Constraints`, `Calculate Probability` a `Generate Matching Scenarios`. Pravděpodobnost může ukazovat výskyty `k/N`, odhad 0–1, nejistotu a případně samostatnou vzácnost; nulový nález nemá být vydáván za důkaz nulové pravděpodobnosti. Počet simulací ani hranice jedné miliardy nejsou pevné a extrémně vzácné případy mohou později využít transparentně označený `Rare Event Accelerator`. Celá tato statistická architektura, včetně přesných hranic oranžové a červené, je pouze běžným směrem.

**[SMĚR]** Bezpečné předčasné ukončení pokusu, který už nevratně porušil constraint, může šetřit výpočet a přitom se neúspěšný pokus stále započítat do jmenovatele přirozené pravděpodobnosti. Úplné dokončování všech nevyhovujících zápasů může zůstat diagnostickým nebo distribučním režimem. Konkrétní architektura probability, candidate a landscape passů nebyla výslovně uzavřena.

**[PROZATÍMNÍ, SLABÝ SMĚR]** Trvalá `Reconstruction Session` uchovávající rozpracované generování a kandidáty po zavření okna není požadavkem první verze. Má smysl pouze tehdy, pokud půjde potřebné kandidáty nebo jejich reprodukční data uchovat úsporně bez významné datové režie.

**[SMĚR]** Přesný obsah kompaktní karty kandidáta se rozhodne později. Pracovní souhrn může ukazovat výsledek a skóre gamů, délku, `Match Performance` obou hráčů, počet rally, konečnou stamina a nejdůležitější mimořádnou událost; tento seznam není pevný.

**[OTEVŘENO]** Úplný katalog constraints, jejich kombinace, hard/preferred statusy a validace, algoritmus hledání, vynucování, nearest-distance a rozmanitosti kandidátů, výkonové rozpočty a warning prahy, přesný probability model, naturalness/provenance, standardní hodnoty, batch workflow, retence preview a pracovních alternativ a konečné Admin UI. Rozhodnutý je základ rekonstrukce, nastavitelný počet, významové oddělení formy, řaditelný kompaktní přehled, úplný read-only detail, nový kandidát po významové editaci, commit pouze vybraného kandidáta; řešení neúspěšného hledání a forcing potřeba se rozhodnou při testování podle v71.

---

# 18. Rankingy

**Rozsah kapitoly:** engine poskytuje Official/Live Ranking, historické snapshoty a konfigurovatelné sezonní rankingové policy. Best N je samostatnou hodnotou každé sezony: další sezona výchozím způsobem převezme efektivní hodnotu předchozí sezony. Konkrétní FAX parametry, včetně výchozího Best N a PR hodnot, jsou v [FAX Masteru](FAX_MASTER_VISION.md), §18; nejsou globálními konstantami.

**Výklad rozsahu:** znění pravidel aditivity Q/Main, LL bodů a výběru Best N vychází z v90. Pro historické ATP edice může konkrétní odlišnost zavést pouze schválená verzovaná politika dle §4.12. Snapshot vždy uchová účinnou Ranking Policy a pořadí podle §18.2.

## 18.1 Official Ranking

**[ROZHODNUTO]** Official Ranking se aktualizuje každý week.

**[ROZHODNUTO]** Po každém dokončeném weeku vznikne při Week Transitionu nový oficiální rankingový snapshot označený následujícím weekem, i když se pořadí ani body vůbec nezměnily.

**[ROZHODNUTO]** Bodová hodnota turnajového výsledku se stane autoritativním rankingovým vstupem až po dokončení celého turnaje nebo po jeho formálním terminálním uzavření jako `Abandoned`. Pouhé dočasné `Suspended` ji neaktivuje.

Do oficiálních bodů a pořadí se tento vstup materializuje až v následujícím weeku po dokončení nebo terminálním uzavření turnaje. Pokud například turnaj skončí ve Weeku 20, jeho body se poprvé objeví v Official Ranking snapshotu Weeku 21; neexistuje samostatný mezilehlý rankingový stav s již připsanými body.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Technicky se tato změna provede při samostatném `Week Transition 20 → 21`: aktivují se nově splatné turnajové výsledky a vznikne Official Ranking označený jako Week 21 ještě před prvním interním slotem tohoto weeku. Nejde o událost vloženou do některého zápasového či přihlašovacího slotu.

**[ROZHODNUTO][ENGINE INVARIANT]** Vypočtené rankingové body, pořadí a již existující Official Ranking snapshoty jsou přímo read-only. Admin může jako přímý rankingový vstup zadat disciplinární událost; jiné opravy musí změnit autoritativní zdrojové výsledky, jejich status, bodovou policy nebo jinou skutečnou příčinu a potom ranking znovu vypočítat.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Pozdě zadaná korekční či disciplinární událost potichu nepřepíše dříve publikovaný Official Ranking. Projeví se v nejbližším novém snapshotu podle svého effective weeku. Má-li historie vypadat, jako by chyba nikdy nevznikla, musí Admin použít branch nebo regeneraci od bodu před chybným snapshotem.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Tournament Edition má rankingový status `Ranked` nebo `Unranked`:

- `Ranked` Edition používá úplnou předem zveřejněnou bodovou tabulku a její výsledek může vstoupit do příslušného Official Rankingu a Best N,
- `Unranked` Edition nepřidělí žádné body příslušného rankingu a do Best N nevstoupí, ale její zápasy a všechny ostatní sportovní následky zůstávají plnohodnotné,
- běžná Edition vzniká jako Ranked a Admin ji musí výslovně označit Unranked; bodová kategorie status neurčuje,
- konkrétní typ soutěže může být v Package přednastaven jako `Unranked Only` a potom jej žádná Edition nesmí změnit na Ranked; ostatní typy používají běžný Ranked default a Edition-level změny podle kapitoly 13.8.

**[ROZHODNUTO]** Unranked zápas nadále ovlivní stamina, fatigue, health/injuries, formu a development a zapíše se do titulů, historie, statistik, rekordů a H2H. Hráčská AI u něj počítá s nulovým bodovým přínosem, ale může jej zvolit kvůli prestiži, prize money, titulu, reprezentaci nebo jiné motivaci.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Mimořádné odebrání Ranked statusu po dokončení turnaje nepřepisuje historické rankingové snapshoty ani tehdejší rozhodování. Od účinného bodu rozhodnutí se jeho body nepoužijí v nových Official Ranking výpočtech a nový snapshot transparentně zachytí jejich odstranění.

**[ROZHODNUTO PRO PRVNÍ VERZI]** U formálně `Abandoned` Ranked Edition získá každý hráč pouze nejvyšší bodovou hodnotu, kterou před ukončením skutečně odemkl podle běžného win/BYE/W/O kontraktu. Bez platně dokončeného finále nikdo automaticky nezíská champion points, a to ani tehdy, pokud FAX samostatně přizná mimořádný titul.

**[ROZHODNUTO]** Kvalifikace a Main Draw jedné Ranked Edition tvoří jeden společný turnajový výsledek a zabírají právě jedno místo v limitu Best N. Výsledek může obsahovat dvě aditivní složky:

1. jednu kvalifikační bodovou hodnotu podle konečného dosaženého kvalifikačního výsledku,
2. jednu Main Draw bodovou hodnotu podle konečného dosaženého Main Draw výsledku.

Body se nepřičítají za každou jednotlivou výhru nebo kolo. Uvnitř každé složky se použije právě jedna hodnota nejvzdálenějšího platně dosaženého stage; teprve Q a Main Draw složka se mezi sebou sečtou.

**[ROZHODNUTO]** Úspěšný kvalifikant i lucky loser si k Main Draw složce přičtou svou skutečně získanou kvalifikační složku. Hodnota `Qualified` musí být vyšší než kvalifikační hodnota hráče, který kvalifikaci prohrál a následně vstoupil jako LL. Hráč vyřazený v kvalifikaci má pouze jednu Q složku bez Main Draw složky.

**[ROZHODNUTO]** BYE ani pozdní vložení náhradníka přímo do vyššího kola samy vyšší bodovou hodnotu v Qualification nebo Main Draw neodemknou. Prohra nebo RET v prvním skutečně zahájeném zápase proto znamená hodnotu prvního kola příslušné draw složky bez ohledu na to, v kterém fyzickém kole hráč začal. Výhra prvního skutečného zápasu odemkne další hodnoty podle konečného výsledku. W/O postup je samostatnou rozhodnutou výjimkou kapitoly 16.3.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Zveřejněnou bodovou tabulku Ranked Edition používá hráčská AI při porovnávání turnajových možností. Chybějící nebo neúplná tabulka proto drží Edition pouze jako neveřejný Admin Draft; prize money tuto rankingovou publikační podmínku v první verzi nenahrazují ani neblokují.

**[ODLOŽENO]** Přesné číselné bodové tabulky jednotlivých kategorií, sezon, kvalifikačních stages a Main Draw kol. Aditivní struktura, jedna hodnota za každou draw složku, vyšší hodnota úspěšného kvalifikanta než LL a BYE unlock jsou již rozhodnuté.

## 18.2 Platnost a počet výsledků

**[ROZHODNUTO — UPŘESNĚNO v82]** Každý turnaj má výchozí platnost bodů jeden rok daného Runu, tedy `W` týdnů (Earth 52, FAX 61). Platnost se počítá od prvního weeku, ve kterém se body objeví v oficiálním rankingu.

Admin může tuto hodnotu u konkrétního turnaje ručně změnit. Jde o výjimečný override očekávaný přibližně u 0,1 % turnajů; engine na odchylku od ročního defaultu daného Runu výrazně upozorní, ale dovolí ji uložit.

> FAX-specific nastavení: [FAX Master](FAX_MASTER_VISION.md), §18.2. Původní číslo zachováno pro dohledatelnost.

**[ROZHODNUTO]** Každá další sezona jako svůj počáteční výchozí návrh převezme efektivní Best N bezprostředně předchozí sezony. Admin může Best N nové sezony samostatně změnit a historické rankingové snapshoty si uchovávají skutečně použitou časově platnou Ranking Policy.

**[ROZHODNUTO]** Žádný turnaj se nezapočítává povinně. Vždy se vyberou platné výsledky s nejvyšším počtem bodů.

**[ROZHODNUTO]** Výjimkou z běžného výběru turnajových výsledků je `Disciplinary Zero`: povinná dočasná nulová rankingová položka, která po dobu `X` weeků zabírá právě jedno místo v Best N. `X` určuje závažnost provinění a Admin může výslednou délku ručně změnit. Po uplynutí vlastní doby nula automaticky zmizí a není navázaná na roční ani overridden platnost výsledku konkrétního turnaje.

**[ROZHODNUTO]** Více Disciplinary Zeros se skládá nezávisle. Každá zabírá vlastní místo v Best N, má vlastní effective/expiry dobu a opakované provinění se proto neztratí uvnitř jediné již aktivní nuly. Přesný okamžik účinnosti, délky podle provinění a vztah k samostatnému odečtu bodů jsou otevřenou disciplinární policy.

**[ROZHODNUTO]** Každá sezona má vlastní upravitelná pravidla výpočtu rankingu, včetně hodnoty Best N. Pravidlo lze změnit také během probíhající sezony, ale Admin zobrazí varování a dopady změny.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Změna Best N v sezoně se pracovně propíše do všech ještě budoucích sezon, které tuto hodnotu pouze dědí; výslovné sezonní overrides zůstanou chráněné. Přesný okamžik materializace, impact preview a chování již připravených budoucích plánů ještě nejsou pevně rozhodnuté.

Při takové změně jsou možné dvě varianty:

1. **Od zvoleného weeku dál** – starší oficiální snapshoty zůstanou zachované a nové pravidlo se použije od určeného bodu.
2. **Zpětně od začátku sezony nebo jiného minulého bodu** – engine určí první dotčený stav a ukáže dopady na rankingové snapshoty, přihlášky, nasazení, losy, turnaje, statistiky a další navazující data.

Zpětná změna používá obecný workflow změny minulosti z kapitoly 7.4: nabídne vytvoření nové branche nebo odstranění a přegenerování budoucnosti současné branche od prvního dotčeného bodu. Nová branch je doporučená, nikoliv povinná.

> FAX-specific nastavení: [FAX Master](FAX_MASTER_VISION.md), §18.2. Původní číslo zachováno pro dohledatelnost.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA VERZI]** Samotné technické pořadí vložení do databáze pořadí nikdy neurčuje. Chování hráčů s nulou bodů se řídí účinnou Ranking Policy; schválený výklad třetí vrstvy a nových hráčů pro FAX je v [FAX Masteru](FAX_MASTER_VISION.md), §18.2.

**[ROZHODNUTO][ENGINE INVARIANT]** Rankingový tie-break je součástí verzované sezonní Ranking Policy. Každý snapshot uchová výsledné jedinečné pořadí i informaci o použité policy; pozdější změna tie-breaku nesmí potichu přepsat historii.

**[CÍLOVÁ FUNKCE]** Viewer nebo Admin může u shodných bodů vysvětlit rozhodující tie-break vrstvu, aby bylo pořadí auditovatelné.

**[ROZHODNUTO PRO PRE-ALPHA v70]** Best N je celé číslo minimálně **1**. Interval **10–18** je doporučené pásmo bez upozornění; mimo něj engine ukáže neblokující vykřičník, jehož závažnost s odchylkou roste žlutá → oranžová → červená. Přesné barevné prahy se doladí při testování. Červená barva zde označuje extrémní doporučení, nikoliv sama o sobě zákaz jinak validního N; skutečně neplatná hodnota pod 1 je validační chyba. Jde o výslovnou kontextovou výjimku z obecného barevného značení validací.

## 18.3 Zobrazení hráčů

**[ROZHODNUTO]** V oficiálním rankingu jsou všichni hráči, kteří už vstoupili na Tour a nejsou `retired`, včetně aktivních či `Inactive` hráčů s 0 body.

**[ROZHODNUTO PRO SOUČASNOU VERZI]** Samostatný juniorský ranking nyní nebude. Může být přidán až v některé vzdálené budoucí verzi.

**[ROZHODNUTO]** V příslušném Official Rankingu lze podle běžných rankingových bodů filtrovat hráče juniorského věku, kteří už vstoupili na Tour. Pre-Tour prospecti se zobrazují v samostatné juniorské/prospect sekci a toto pravidlo je do Official Rankingu nevkládá.

**[ROZHODNUTO]** Retired hráč už v aktuálním Official Rankingu není. Historická rankingová data a profil mu zůstávají.

**[ROZHODNUTO V PRINCIPU]** Hráč, jehož poslední turnaj je starý alespoň 30 weeků, bude v rankingových seznamech vizuálně odlišený, například jinou barvou jména, ikonou nebo tooltipem. Přesný vzhled se rozhodne až s celkovým designem.

Toto zvýraznění je pouze informace o době od posledního turnaje. Automaticky nepřiděluje status `Inactive`; ten se řídí skutečným lifecycle rozhodnutím podle kapitoly 12.4.

**[ROZHODNUTO V PRINCIPU]** Má-li hráč aktivní Protected Ranking, lze jej zobrazit vedle skutečného pořadí v závorce, například `180. Linus Becker (PR 14)`. Samotné pořadí `180.` zůstává jeho jediným skutečným Official Rankingem.

## 18.4 Protected Ranking

Protected Ranking (`PR`) je oddělená dočasná vstupní hodnota. Nepřidává hráči body, nepřepisuje jeho skutečné pořadí a nevkládá jej na falešné místo do Official Rankingu.

**[ROZHODNUTO PRO PRE-ALPHA v72]** Zdravotní nárok na PR při zranění/nemoci posoudí engine podle účinné PR policy. Jinou závažnou nedobrovolnou překážku může explicitně schválit Admin; pre-alpha nemusí simulovat válku, službu ani další vnější životní události. Dobrovolná pauza a disciplinární zákaz nárok nezakládají. PR lze použít pro přijetí dle stávajícího kontraktu, nikoliv pro nasazení ani LL pořadí; ty vycházejí ze skutečného Tournament Ranking Snapshotu. Příklad: při stejném Q kole skutečná #70 předchází #180 s PR #14. Přesné délky, ověřování, spotřeba použití a mezní timing dál zůstávají otevřené tam, kde nejsou dříve rozhodnuté.

### 18.4.1 Nárok a započítávání absence

**[ROZHODNUTO V PRINCIPU]** Nárok může vzniknout pouze z důvodu, při kterém hráč reálně neměl rozumnou možnost soutěžit. Patří sem zejména zranění, doložená nemoc, válka, povinná státní či vojenská služba nebo jiná schválená závažná nedobrovolná překážka.

Dobrovolná neaktivita, dobrovolný retirement, taktická pauza ani disciplinární či dopingová suspendace nárok nevytvářejí.

> FAX-specific nastavení: [FAX Master](FAX_MASTER_VISION.md), §18.4.1. Původní číslo zachováno pro dohledatelnost.

**[ROZHODNUTO]** Do minima se počítají pouze weeky, ve kterých hráč kvůli uznané překážce skutečně nemohl hrát.

**[ROZHODNUTO]** Absence nemusí být naprosto souvislá. Výjimečný neúspěšný pokus o návrat může ochranný případ přerušit, aniž by smazal dříve nasbírané weeky. Weeky, ve kterých hráč pokus o návrat absolvoval, se do absence nezapočítají. Toto pravidlo je určeno pro skutečné pokračování nebo bezprostřední návrat stejné překážky, nikoliv pro běžné střídání hraní a dobrovolných pauz.

**[ODLOŽENO]** Přesná taxonomie a dokazování způsobilých důvodů, maximální počet neúspěšných návratů a nejdelší povolená mezera mezi částmi téhož případu.

### 18.4.2 Sezonní Protected Ranking Policy a PR Case

**[ROZHODNUTO][ENGINE INVARIANT]** Každá sezona má vlastní upravitelnou `Protected Ranking Policy`, obdobně jako sezonní Best N. Může obsahovat zejména:

- minimální počet započitatelných weeků,
- délku a typ výpočtového okna,
- korekci a zaokrouhlení výsledné hodnoty,
- počet použití podle délky absence,
- použití pro entry, seeding a další turnajové účely,
- lhůtu pro aktivaci, expiraci po návratu a omezení podle kategorií turnajů,
- pravidla spotřeby použití, tie-breaků a vztahu ke skutečnému rankingu.

**[ROZHODNUTO]** Na začátku uznané absence vznikne interní `PR Case`, i když hráč ještě nesplnil minimum pro skutečné získání PR.

**[ROZHODNUTO]** `PR Case` si při svém vzniku uloží úplný snapshot tehdy platné sezonní Protected Ranking Policy. Pozdější změny sezonních pravidel proto již rozběhnutému případu neposunou podmínky ani cílové hodnoty.

Nově vznikající případy použijí novou politiku. Výjimečná zpětná změna už existujícího případu používá obecný workflow změny minulosti: výrazné varování, dopadový preview a nabídku nové branche nebo přegenerování od prvního dotčeného bodu.

### 18.4.3 Hodnota PR

> FAX-specific nastavení: [FAX Master](FAX_MASTER_VISION.md), §18.4.3. Původní číslo zachováno pro dohledatelnost.

### 18.4.4 Použití PR

**[ROZHODNUTO PRO PRE-ALPHA v70][DEFAULT POLICY]** PR se používá pouze pro přijetí do Main Draw nebo kvalifikace. Nasazení určuje skutečný ranking hráče, nikoliv PR. Podrobnosti LL a další časové hranice se tím samy neuzavírají.

> FAX-specific nastavení: [FAX Master](FAX_MASTER_VISION.md), §18.4.4. Původní číslo zachováno pro dohledatelnost.

**[ROZHODNUTO][OFFICIAL RUN DEFAULT]** PR není spotřebováno jen podáním přihlášky. Jedno použití se odečte pouze tehdy, když je hráč do Main Draw nebo kvalifikace definitivně přijat právě díky PR:

- pokud by se do stejného pole dostal podle skutečného rankingu, použije se skutečný ranking a PR se neodečte;
- včasné odhlášení před rozhodnou uzávěrkou přijetí použití nespotřebuje;
- pozdní odhlášení, W/O nebo nedostavení se po definitivním přijetí díky PR už použití spotřebuje;
- jedna `Tournament Edition` může spotřebovat nejvýše jedno použití, i když hráč díky PR vstoupí do kvalifikace a následně postoupí do Main Draw.

**[ROZHODNUTO PRO PRE-ALPHA v73 – SPOTŘEBA PR]** Rozhodnou uzávěrkou je Final Commitment Deadline. Je-li hráč v tomto okamžiku definitivně přijat právě díky PR, spotřebuje se nejvýše jedno použití za danou Edition. Odhlášení před touto uzávěrkou použití nespotřebuje. Definitivní přijetí přes PR až po uzávěrce (například jako náhradník) spotřebuje použití při tomto přijetí. Pozdější omluvené odhlášení může znamenat nulový disciplinární trest, ale automaticky nevrací již spotřebované použití PR; spotřeba a trest jsou oddělené. Skutečný ranking má nadále přednost, pokud by stačil k přijetí bez PR. Kvalifikace a následný Main Draw téže Edition nejsou dvě použití.

**[ROZHODNUTO][OFFICIAL RUN DEFAULT]** Pokud může hráč využít skutečný ranking i PR, engine nejprve použije skutečný ranking. Při shodné vstupní hodnotě má hráč se skutečným rankingem přednost před hráčem s PR stejného čísla.

**[ROZHODNUTO][OFFICIAL RUN DEFAULT]** O strategickém použití PR rozhoduje hráčská AI podle hodnoty turnaje, skutečného rankingu, zbývajících použití, času do expirace, zdraví a kalendáře. Možnost Admina toto rozhodnutí ručně přepsat stejně jako jiné hráčské rozhodnutí je funkcí enginu.

> FAX-specific nastavení: [FAX Master](FAX_MASTER_VISION.md), §18.4.4. Původní číslo zachováno pro dohledatelnost.

> FAX-specific nastavení: [FAX Master](FAX_MASTER_VISION.md), §18.4.4. Původní číslo zachováno pro dohledatelnost.

> FAX-specific nastavení: [FAX Master](FAX_MASTER_VISION.md), §18.4.4. Původní číslo zachováno pro dohledatelnost.

**[ODLOŽENO / K TESTOVÁNÍ]** Přesná taxonomie a ověřování důvodů, hranice přerušené absence a definitivní kalibrace výpočtu hodnoty. LL pořadí bez PR je rozhodnuté v72; spotřeba, pokračování a souběh PR Cases mají pre-alpha default v73. Zdravotní prahy a nejistá souvislost příčin se dolaďují testováním.

**[ROZHODNUTO PRO PRE-ALPHA v73 – POKRAČOVÁNÍ A SOUBĚH PR CASES]** Opětovné zhoršení stejného, ještě nedoléčeného zranění pokračuje v původním PR Case podle uloženého snapshotu pravidel. Pokus o návrat neobnovuje spotřebovaná použití. Nové nezávislé zranění se posuzuje jako nový případ, který musí samostatně splnit podmínky; nejistou souvislost engine označí k posouzení. Přesné zdravotní hranice zůstávají k testování.

**[ROZHODNUTO PRO PRE-ALPHA v73]** Hráč může mít současně více PR Cases. Každý má vlastní hodnotu, expiraci, zbývající použití a historický snapshot policy. Pro jednu přihlášku/Edition AI nebo Admin zvolí nejvýše jeden případ; hodnoty ani výhody se nesčítají a spotřeba se odečte jen z vybraného případu. Tento souběh není výjimkou ze samostatného nároku každého případu.

**[ROZHODNUTO – PRE-ALPHA DEFAULT A POZDĚJŠÍ KONFIGURACE v73]** Nově schválené konkrétní pravidlo časování spotřeby, pokračování stejného případu a souběhu PR Cases je pevný výchozí režim pro první pre-alpha. V pozdější verzi bude nastavitelné podle Runu a od konkrétní sezony. Rozběhnutý případ zachová pravidla uložená při svém vzniku; změna běžného defaultu zpětně nepřepočítá historii. Tato scope hranice neruší již rozhodnutou sezonní Protected Ranking Policy ani její jiná pre-alpha nastavení, Edition nastavení deadline či obecnou historickou konfiguraci pravidel.

## 18.5 Historie rankingu

**[ROZHODNUTO]** Ukládá se oficiální rankingový snapshot každého weeku; pro nový week vzniká při Week Transitionu z právě dokončeného předchozího weeku.

**[CÍLOVÁ FUNKCE]** Z oficiálních snapshotů se vedou historie světové jedničky, career-high, týdny na #1 a year-end #1.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Uložený Official Ranking snapshot se v běžné pokračující historii nemění. Pozdější oprava se projeví v novém snapshotu; vědomá historie „jako by chyba nikdy nevznikla“ používá branch nebo regeneraci od prvního dotčeného bodu podle kapitol 6.5 a 7.4.

### 18.5.1 Season Closing Ranking

**[ROZHODNUTO PRO PRVNÍ VERZI]** Na konci každé sezony vznikne samostatný archivní `Season Closing Ranking`. Zahrne také výsledky dokončené v posledním Season Weeku W a vypočítá se ještě podle odcházející sezonní Ranking Policy. Není totožný s Official Rankingem Weeku 1 následující sezony, který už používá novou policy.

Season Closing Ranking je přímo navázaný na `Season Closure Marker` a používá se v sezonním souhrnu. Nikdy se nepoužívá pro entries, seeding ani rozhodování hráčské AI a nezobrazuje se jako volba na běžných stránkách `Leaderboards`; Viewer jej ukáže pouze v souhrnu příslušné dokončené sezony.

## 18.6 Official a Live Ranking

**[ROZHODNUTO]** Ranking nabízí dva oddělené pohledy (ve FAX názvy Official MSA Ranking a Live MSA Ranking):

- **Official Ranking** – snapshot publikovaný při otevření současného weeku z autoritativních dat právě uzavřeného předchozího weeku; na rankingové stránce je výchozí,
- **Live Ranking** – průběžný stav podle nejnovějších dokončených a uložených výsledků v aktuálním weeku.

**[ROZHODNUTO]** Přepnutí na Live Ranking přesune Viewer do nejnovějšího uloženého bodu, kam `Viewer Branch` vybraného Runu právě dospěla.

**[ROZHODNUTO]** Historické průběžné stavy Live Rankingu se samostatně neukládají. Live Ranking se vypočítá z posledního oficiálního snapshotu, uložených výsledků aktuálního weeku a platných pravidel propadávání bodů. Pro rychlost může existovat dočasná cache, ale není zdrojem pravdy.

**[ODLOŽENO]** Přesný výpočet Live Rankingu, propadávání bodů uvnitř weeku a zacházení s rozehranými turnaji.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA v69]** Samostatný Live Ranking se v prvním vydání nevyžaduje. Týdenní Official Ranking, jeho historické snapshoty a Season Closing Ranking fungují; UI žádný dosud neexistující live výpočet nevydává za Live Ranking. Cílový Live Ranking popsaný výše zůstává zachován pro další vydání.

## 18.7 Další rankingy

**[ROZHODNUTO V PRINCIPU]** Existuje Country Ranking.

**[ODLOŽENO]** Co přesně Country Ranking měří a jak se počítá, se nebude určovat předčasně. Rozhodne se až ve chvíli, kdy bude fungovat základ simulace a vzniknou data, na kterých lze smysluplně porovnat možné modely. Zatím se nepředpokládá ani čisté pořadí podle nejlepší šestice hráčů, ani konkrétní měření šíře či síly národního systému.

**[STARŠÍ NÁVRH]** Race to Finals, Elo, Power Rating, Form Ranking, Next Gen Race a další žebříčky jsou zachované jako možné cílové funkce, ale jejich přesný současný rozsah je třeba znovu potvrdit.

**[POZDĚJI][CÍLOVÁ FUNKCE]** Viewer má v budoucnu získat samostatný veřejný/herní web ve stylu `FAX Game` s FIFA-style hodnocením hráčů; analytické stránky jako Elo mohou být součástí tohoto nebo jiného vhodného Viewer webu podle pozdějšího návrhu. Toto veřejné či herní OVR nebude zobrazovat skutečné interní Admin OVR. Má být samostatně odvozené z veřejných výkonů a zápasů, například z předchozího roku, takže může interní skutečnost jen odhadovat.

Pevný je zatím pouze tento budoucí směr, samostatnost veřejných webů uvnitř Vieweru a striktní oddělení veřejného/herního ratingu od interního OVR. Přesný název webu či sekce, období dat, atributy, vzorec, aktualizace, karty hráčů a všechny další funkce se navrhnou později.

---

# 19. Prize money a finance

**Rozsah kapitoly:** schopnost evidovat a vypočítat prize money a testovací abstraktní Financial Level jsou funkčnosti enginu. Konkrétní částky, měny, bonusy a rozhodnutí, zda je daná Tournament Edition v první verzi používá, jsou Run/Category/Edition konfigurací. Financial Level není účetnictví ani náhradní součet prize money.

## 19.1 Prize money

**[ROZHODNUTO PRO PRVNÍ VERZI]** Prize money nejsou u žádného turnaje povinný údaj. Tournament Edition může mít úplnou tabulku, částečnou tabulku nebo žádné prize money. V některé pozdější verzi se má úplná finanční konfigurace stát povinnou, ale v první verzi její absence neblokuje announcement, entries, los ani simulaci.

**[ROZHODNUTO]** Pokud jsou prize money nakonfigurované, engine je v první verzi plně vypočítává, vyplácí a historicky ukládá. U hráče sleduje výplaty i součty podle sezony a celé kariéry.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Chybějící finanční hodnota znamená `Not configured / Unknown`, nikdy automatickou nulu. Částečná tabulka je povolená: známé výplaty se vypočítají, neznámé zůstanou Unknown a celkový prize pool se označí `Incomplete / Unknown`. Hráčská AI neznámou částku při volbě turnaje ignoruje a nesmí ji vykládat jako turnaj s nulovou odměnou.

**[ROZHODNUTO]** Každé vyplněné pole finishing stage udává částku určenou jednomu hráči. Mezi všemi známými hodnotami souvislé Qualification + Main Draw posloupnosti musí mít každý pozdější stage přísně vyšší částku na hráče než kterýkoliv dřívější známý stage; nevyplněný mezistupeň zůstává Unknown a první verzi neblokuje. Jsou-li obě krajní hodnoty známé, nejnižší Main Draw výplata proto musí být vyšší než nejvyšší kvalifikační výplata.

**[ROZHODNUTO]** Celkový prize pool Tournament Edition zahrnuje Qualification i Main Draw a engine jej odvodí jako součet `částka za stage × počet hráčů končících v tomto stage`. Nezadává se jako druhá nezávislá autoritativní částka odporující stage tabulce.

**[ROZHODNUTO]** Hráč vyřazený v kvalifikaci dostane nakonfigurovanou výplatu svého konečného Q stage. Úspěšný kvalifikant nebo lucky loser, který vstoupí do Main Draw, dostane pouze jednu turnajovou výplatu podle svého konečného Main Draw finishing stage; kvalifikační prize money se mu k ní nepřičítají.

**[ROZHODNUTO]** Prize money se řídí skutečně dosaženým finishing stage, nikoliv rankingovým unlockem. Hráč, který po jednom či více BYE nebo po přímém pozdním placementu poprvé nastoupí až ve druhém či pozdějším kole a prohraje nebo ukončí zápas RET, dostane výplatu tohoto skutečného kola, i když rankingově získá jen hodnotu prvního kola. W/O postup rovněž odemkne výplatu následně dosaženého stage bez vytvoření zápasové výhry nebo H2H.

**[ROZHODNUTO]** Hráč nahrazený před svým prvním skutečným zápasem nedostane z Edition žádné prize money. DQ před startem znamená nula prize money; u DQ po zahájení se nejprve určí sportovně dosažená výplata a samostatná disciplinární policy ji může následně odebrat.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Je-li již zahájená Edition formálně ukončena jako `Abandoned`, dříve vyřazení hráči si ponechají běžnou výplatu svého konečného stage. Každý hráč, který byl při ukončení stále aktivní, dostane nakonfigurovaný loser payout nejvyššího fyzického stage, kterého skutečně dosáhl. Bez platného vítěze se winner payout nevyplatí.

**[ROZHODNUTO]** Hráči nemají plat.

**[ROZHODNUTO]** Engine nyní neodečítá cestovní, ubytovací ani turnajové výdaje.

**[POZDĚJI]** Mohou existovat další finanční bonusy.

**[ROZHODNUTO]** Každá známá prize-money výplata se ukládá jako částka v konkrétní původní měně Tournament Edition.

**[ROZHODNUTO]** Uživatel si může kdykoliv globálně zvolit `reporting currency`. Tato volba mění pouze zobrazení a souhrnné přepočty; nepřepisuje původní částku ani měnu uloženou u výplaty.

**[ROZHODNUTO]** Přepočet používá historický směnný kurz platný pro week, ve kterém byly prize money získány. Run proto obsahuje historickou tabulku směnných kurzů podle weeku a její hodnoty lze v editovatelném Runu upravovat.

**[ROZHODNUTO]** U jednotlivé výplaty Viewer standardně ukáže původní částku a přepočet v reporting currency v závorce. Sezonní a kariérní součty se primárně zobrazí v aktuálně zvolené reporting currency.

**[ODLOŽENO]** Přesné částky jednotlivých kategorií a sezon, zdroj nebo generování historických kurzů, výchozí základní měna tabulky, zaokrouhlování, inflace a reálné porovnávání kupní síly mezi obdobími.

**[ROZHODNUTO v71 – MIMO RELEASE GATE PRE-ALPHA]** Prize money, výplaty a kariérní finanční součty nejsou pro první pre-alpha potřebné. Existující kód a obecný budoucí kontrakt se zachovají; úspěch pre-alpha testu nevyžaduje jejich dokončení. Chybějící částky nesmějí zablokovat turnaj. Tato volba sama neruší oddělený již rozhodnutý Financial Level bez účetnictví, který nepřítomné prize money bere jako neznámý vstup.

## 19.2 Financial Level

**[ROZHODNUTO PRO TESTOVACÍ PRVNÍ PRE-ALPHA VERZI]** Každý hráč má dynamický `Financial Level 0–10`, který hrubě odhaduje jeho skutečně dostupné sportovní zázemí a prostředky. Nejde o peněžní částku ani účet: engine nevede balance, měny, platy, smlouvy, pravidelné příjmy ani položkové výdaje za cestování, vybavení, trénink nebo péči.

**[PROZATÍMNÍ]** Orientační význam rozsahu je od minimálního přístupu ke zdrojům na `0` po téměř neomezený přístup k elitní přípravě, cestování a péči na `10`. Přesný význam mezistupňů a jejich distribuce se budou testovat.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Výsledný level je odhad z více signálů, zejména rodinného zázemí, klubové či federační podpory, country `Elite Support`, dlouhodobého postavení a úspěchů hráče a známých prize money. Prize money mohou level zvyšovat, ale nejsou jeho podmínkou; chybějící prize money znamenají neznámý signál, nikoliv nulu. Interně lze uchovat vysvětlující zdroje odhadu, aniž by se z nich stal finanční účet.

Country `Elite Support` pouze posouvá pravděpodobnostní výchozí rozdělení. Neurčuje konkrétního hráče: mimořádně silné rodinné, klubové či federační zázemí může vytvořit vysoký level i v zemi se slabším ratingem a opačně.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Financial Level se vyhodnocuje při každém Week Transitionu. Běžně se mění pomalu a jedna obyčejná výhra ani jeden nákladný turnaj jej skokově neposunou; významná nová podpora může způsobit rychlejší růst a ztráta podpory, dlouhé období bez úspěchů nebo dlouhodobé zatížení zdrojů pozvolný pokles.

> Předvolby a sportovní pravidla FAX viz [FAX Master](FAX_MASTER_VISION.md), §19.2.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Engine jej vůbec nesimuluje ani nepoužívá jako samostatný záznam, příjem, událost, faktor nebo položku logu; nevzniká `League Income` ani liga jako entita.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Financial Level je převážně měkký faktor hráčské AI při volbě cestování, turnajů, přípravy, vybavení, recovery a péče. Tvrdé omezení smí vzniknout pouze při krajním nesouladu zdrojů a požadované akce, pokud neexistuje výjimečná podpora. Přesné prahy a váhy zůstávají kalibrací.

**[ROZHODNUTO PRO TESTOVACÍ PRVNÍ VERZI]** Jeho sportovní účinky jsou malé, verzované, snadno vypnutelné a kalibrovatelné v řádu jednotek procent. Může mírně:

- snížit efektivní riziko Injury/Illness prostřednictvím prevence,
- zvýšit pravděpodobnost a přesnost včasného odhalení `At Risk`,
- urychlit hojení a recovery po tréninku či zápase,
- zlepšit dostupnost kvalitní přípravy, vybavení, cestování a zdravotní péče.

Vrozená náchylnost a vlastní recovery profil zůstávají samostatné; Financial Level hráče biologicky nepřepisuje.

**[ROZHODNUTO PRO PRVNÍ VERZI][ENGINE INVARIANT]** Financial Level není obecný skrytý bonus k výkonu a nesmí se započítat podruhé, pokud se jeho dlouhodobý vliv už projevil v konkrétních atributech nebo stavech. Během zápasu smí přímo působit pouze jako velmi slabý `Resource Recovery Modifier` při delších přestávkách mezi gamy a při zdravotní přestávce. Nepůsobí po každé rally a v jednom recovery procesu se započítá právě jednou. Mají-li dva hráči totožné aktuální atributy, stavy, přípravu a recovery vstupy, samotný rozdíl Financial Levelu jim mimo tento výslovně omezený recovery kontext nedá další skryté procento výkonu.

**[OTEVŘENO / KALIBRACE]** Počáteční distribuce, přesný update model, význam jednotlivých levelů, zdrojové váhy, měkké a tvrdé AI prahy a všechny číselné modifikátory zdraví, recovery a dostupnosti. Existence testovacího stavu `0–10`, jeho dynamika, malé oddělené účinky, zákaz účetnictví a zákaz přímého obecného match bonusu jsou rozhodnuté.

---

# 20. Disciplína a doping

**Rozsah kapitoly:** disciplinární a dopingový mechanismus je schopnost enginu. Konkrétní důvody, pravděpodobnosti, délky trestů, anulování výsledků a veřejnost případů jsou policy konkrétního Runu.

## 20.1 Disciplinární případy

**[ROZHODNUTO V PRINCIPU]** Engine bude umět disciplinární tresty, zákazy startu a suspendace hráčů.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Pozdě vyřešená konfliktní přihláška, neoprávněné pozdní odhlášení nebo no-show může podle závažnosti vést k odečtu rankingových bodů, časově omezené Disciplinary Zero nebo jejich kombinaci. Více samostatných provinění se může posuzovat a skládat nezávisle; přesná tabulka následků, číselné odečty a délky `X` weeků nejsou rozhodnuté.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Prokázané skutečné zranění nebo nemoc disciplinární sankci za pozdní odhlášení či nenastoupení odstraní. Tím se nemění sportovní a zdravotní následky; skutečnou dostupnost určuje 13.6. Další omluvitelné důvody a důkazní pravidla zůstávají otevřené.

**[ROZHODNUTO PRO SOUČASNÝ ROZSAH]** Samotný nástup se zraněním nebo nemocí ani pozdější zveřejnění tohoto zdravotního stavu disciplinární případ nevytváří. Základní simulace řeší pouze zdravotní a sportovní následky. Podrobné dokazování podvodu, tankování, porušení bezpečnostního protokolu nebo zneužití neveřejné zdravotní informace zůstává pozdější vrstvou. Pre-alpha však již automaticky eviduje a prověřuje podezřelé kolizní situace podle níže uvedeného rozsahu.

**[ROZHODNUTO]** DQ před zahájením zápasu automaticky znamená nula rankingových bodů a nula prize money z dané Edition. U DQ po zahájení se sportovní výsledek nejprve započítá jako výhra/prohra a samostatná disciplinární policy může diskvalifikovanému hráči dosažené body, prize money nebo obojí odebrat. Přesná sazba a podmínky tohoto forfeitu zůstávají odložené.

**[ODLOŽENO]** Úplný katalog důvodů, přesné sankční stupně a délky, okamžik účinnosti a expiry, důkazní standard, odvolání, další dopad na ranking a turnajové pavouky i historické veřejné zobrazení.

**[ROZHODNUTO PRO PRE-ALPHA v70]** Engine automaticky rozpozná a prověří konfliktní přihlášky/závazky a relevantní podezřelé průběhy. V běžných rozhodnutých případech simulace použije uloženou policy a zaznamená důvody i výsledek; v nejednoznačném nebo nepokrytém případu může požádat Admina o rozhodnutí. Preferovaný běh je samostatný, bez ručního potvrzování každé drobnosti. Menší postih po rychlém vyřešení, podezřelý přesun po rychlé prohře a závažné no-show jsou odlišné scénáře. Číselné sankce, důkazní standardy a výjimky se dolaďují při testování; Runy i sezony mohou mít jiné historicky uložené policy. „Turnajová/hráčská AI“ znamená deterministické rozhodování enginu, nikoliv oprávnění externího jazykového modelu svévolně měnit výsledky.

**[ROZHODNUTO v72 – MIMO PRVNÍ PRE-ALPHA]** Dopingové případy, jejich náhodný vznik, vyšetřování a speciální sankce nejsou požadavkem prvního vydání. Budoucí kontrakt níže zůstává; běžná disciplína za entry konflikty, pozdní odhlášení, no-show a zápasové chování se tím neruší.

## 20.2 Doping

**[ROZHODNUTO V PRINCIPU]** Mohou existovat dopingové případy a následné tresty.

**[ODLOŽENO]** Generování případu, typ porušení, dokazování, anulování výsledků, vracení prize money, přepočty rankingů a veřejné zobrazení. Jde o složitý systém, který se rozpracuje později.

---

# 21. Statistiky, H2H, historie a ocenění

**Rozsah kapitoly:** výpočty historicky správných statistik a H2H jsou funkčnost enginu. Konkrétní sada ocenění, jejich názvy, období a pravidla jsou konfigurací Runu; současné ceny popisují Official Run.

## 21.1 Automatické statistiky

**[ROZHODNUTO]** Statistiky, rekordy a H2H se automaticky aktualizují podle dokončených výsledků.

**[ROZHODNUTO]** Ve Vieweru vždy odpovídají vybranému historickému bodu a nesmějí obsahovat budoucí zápasy.

**[ROZHODNUTO]** Live H2H, statistiky a rekordy se nevytvářejí jako samostatný snapshot po každé změně. Vypočítají se z uložených zápasů a dalších autoritativních dat.

**[ROZHODNUTO]** Při výběru historického weeku se vše dopočítá pouze z dat dostupných do konce zvoleného weeku včetně. V právě probíhajícím weeku se započítají jen dokončené a uložené zápasy.

**[PROZATÍMNÍ]** Pro výkon lze používat odvozené cache, ale nejsou zdrojem pravdy.

## 21.2 H2H

**[ROZHODNUTO V PRINCIPU]** Viewer obsahuje propracované H2H a porovnání hráčů.

**[ODLOŽENO]** Přesné filtry, povrchy/kurtové typy, kola, období, důležitost zápasu a další H2H rozklady. Konkrétní rozsah první verze `Player Comparison`, včetně počtu současně porovnávaných hráčů, byl v navazujícím dialogu výslovně přeskočen a zůstává otevřený; obecná existence porovnání se tím neruší.

### 21.2.1 Rivality

**[ROZHODNUTO V PRINCIPU]** Squash Engine bude obsahovat hráčské rivality. Přesný mechanismus jejich vzniku, struktury, síly, životního cyklu a zobrazení má statusy uvedené níže.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Squash Engine má automaticky rozpoznávat rivality z autoritativní historie simulace. Rivalita nemusí spojovat pouze dva hráče: může zahrnovat tři nebo více hráčů, jeden hráč může současně patřit do více rivalit a počet těchto překrývajících se vztahů nemá mít pevný limit.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Skupinová rivalita má mít vlastní společný kontext a současně zachovat jednotlivá H2H uvnitř skupiny; vztah každé dvojice nemusí být stejně intenzivní. Rivality se mohou v čase zesilovat, slábnout a přejít do historického stavu, ale jejich dřívější existence se z historie nemaže.

**[PROZATÍMNÍ, SLABÝ SMĚR]** Formální číselné `Rivalry Score`, jeho škála, vstupy a prahy jsou pouze slabým směrem. Případný výpočet může zvažovat četnost, vyrovnanost a aktuálnost zápasů, jejich důležitost a těsnost výsledků, ale žádný konkrétní vzorec zatím není canonem.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Samotné označení nebo skóre rivality nemá přímo přidávat či ubírat výkon a vytvářet samoposilující smyčku. Výkon mohou samostatně ovlivnit skutečné vrstvy jako tlak, motivace, znalost soupeře, zkušenost a stylový matchup; rivalita je především jejich analytickým a veřejným kontextem.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Admin může vytvořit `Manual Rivalry`, pokud engine nemá data potřebná k automatickému odvození, například u hráčů, kteří byli rivalové v nesimulované juniorské kariéře. Takový záznam může uložit původ, období a stručný kontext, ale nesmí sám vymyslet neodehrané juniorské výsledky ani je přidat do oficiálního H2H.

**[PROZATÍMNÍ]** Manual Rivalry sama pouze doplňuje známý vztah. Pokud chce Admin zvýšit pravděpodobnost společných turnajů či vzájemných zápasů, použije transparentní `Scenario Direction` z kapitoly 22.11; Direction nic nezaručuje a musí respektovat platné entry, ranking, seeding a draw možnosti. Zaručené konkrétní setkání, turnaj nebo kolo patří pod `Future Lock`. Automaticky rozpoznaná rivalita nesmí sama bez výslovné Direction manipulovat budoucí los.

**[PROZATÍMNÍ]** Rivality mají ve Vieweru MSA pravděpodobně patřit k oblasti `H2H / Rivalries`, pokud tato sekce zůstane v konečném stromu stránek. Přesné umístění není rozhodnuté.

## 21.3 Rekordy

**[ROZHODNUTO V PRINCIPU]** Viewer i Admin budou na různých kontextových stránkách zobrazovat velké množství rekordů. Nemusí existovat pouze jedna centrální stránka; globální, turnajové, hráčské, sezonní, zemské a další rekordy se mohou zobrazit tam, kde dávají význam.

**[CÍLOVÁ FUNKCE]** Engine má dlouhodobě uchovávat a vypočítávat například:

- tituly podle kategorií,
- World Championships a Finals titles,
- týdny a série na #1,
- youngest/oldest champions,
- největší upsety,
- nejlepší sezony,
- win streaks,
- nejhranější a finálové rivality,
- country records,
- historické milníky.

**[ROZHODNUTO PRO PRE-ALPHA — ZPŘESNĚNO v71/v84]** Historie vytvoření, vyrovnání a překonání rekordů a jejich držitelů/spoludržitelů patří do pre-alpha; původní slabý status této historie je nahrazen. Jednotná znovupoužitelná výpočetní vrstva zůstává technickým směrem, nikoli předepsanou architekturou. Zdrojem pravdy jsou autoritativní výsledky podle 21.1; historický pohled nesmí použít budoucí data. Potvrzený základ a jeho hranice následují v 21.3.1.

### 21.3.1 Výchozí rekordy a jejich pořadí — rozhodnutí v84

**[ROZHODNUTO PRO PRE-ALPHA]** Rekordy se sledují pro svět, země i turnaje podle smyslu dané statistiky. Výchozí katalog: nejvíc titulů, finále a vyhraných zápasů; nejdelší vítězná série; nejmladší a nejstarší vítěz turnaje; nejvíc týdnů na prvním místě rankingu celkem i nepřetržitě; nejvyšší dosažený počet rankingových bodů. Je to rozšiřitelný základ, nikoli uzavřený úplný seznam. Uživatel může později přidávat další požadované rekordy/statistiky.

**[ROZHODNUTO]** Započítávají se skutečně evidované autoritativní výsledky a rankingy dostupné do zvoleného bodu Runu/branche. Zjednodušená předstartovní minulost nevytvoří smyšlené tituly, zápasy ani kompletní rekordovou historii. Rekord ukáže pokryté období, například `Sledováno od sezóny…`; chybějící historie není nula a neúplný rozsah se nevydává za absolutní historický důkaz. Tímto se nerozhoduje nové importní schéma sportovních výsledků.

**[ROZHODNUTO]** Vedle současné hodnoty a všech shodných držitelů má každý podporovaný rekord také žebříček dalších hráčů/výkonů a historii vyrovnání/překonání. Shodné hodnoty jsou sdílené pořadí, technické seřazení ID nedává sportovní přednost. Stručný přehled se rozklikne do historie a doložených podkladů. Například vývoj nejvyššího počtu titulů 12 → 15 → 18 obsahuje skutečné držitele i časy; nevytváří novou událost pro každý pouhý refresh.

**[ROZHODNUTO]** Rekordy i jejich žebříčky používají společný výběr `Celá evidovaná historie / Sezona / Vlastní období` a více kombinovatelných filtrů; detaily v 27.24. U série se jasně rozliší úplná série a její část ve vybraném období. Bodové rekordy rozlišují změny bodovacích pravidel: vyšší bodová hodnota při jiné policy se sama neprohlašuje za lepší sportovní výkon. Konkrétní normalizovaný univerzální ukazatel výkonu tímto není zaveden.

**[K TESTOVÁNÍ]** Přesné definice jednotlivých statistik, způsobilost nestandardních zápasových výsledků, sezónních/časových hranic, srovnatelnost policy a úplný budoucí katalog se doladí na funkčním enginu. Již rozhodnuté played/W/O/BYE a historické datové kontrakty se neruší. Zápis nového cíle není důkaz, že dnešní Country Records už podporují celý světový katalog, všechny filtry nebo Saved Views.

## 21.4 Awards

**[ROZHODNUTO V PRINCIPU]** Existuje sezonní hráčské ocenění.

**[ROZHODNUTO V PRINCIPU]** Vedle něj existuje samostatné ocenění `Player of the Year` za civilní rok, nikoliv za squashovou sezonu.

**[ODLOŽENO]** Názvy, výběr vítěze, nominace, hlasování, automatický výpočet a historické zobrazení.

---

## 21.5 Osobní milníky a kariérní historie — rozhodnutí v85

**[ROZHODNUTO PRO PRE-ALPHA]** Engine rozpoznává osobní milníky i tehdy, když nejde o světový rekord: například první titul, první vstup do TOP 100 nebo nové kariérní maximum v rankingu. Výchozí katalog je rozšiřitelný, nikoliv definitivní seznam. Milníky vycházejí ze skutečně evidovaných autoritativních událostí a odpovídají zvolenému historickému bodu/branchi. U neúplné minulosti se používá pravdivé označení, například `První evidovaný titul`; předstartovní zjednodušený vývoj nevyrábí nedoložené zápasy/tituly.

**[ROZHODNUTO]** Hráčský profil má společnou časovou osu kariéry. Stručný přehled ukazuje důležité momenty, filtry zpřístupní podrobnosti. Příklady: vstup na Tour, rankingový průlom/maximum, titul, zranění, návrat a retirement. Klik otevře podporovaný podkladový turnaj, historický ranking nebo zdravotní událost. Časová osa čerpá z existujících záznamů, není dalším nezávislým zdrojem pravdy a netvoří události pouhým prohlížením. Osobní Admin poznámky se zřetelně odlišují od skutečných simulačních událostí a nemění chování AI.

**[ROZHODNUTO]** Při ukončení kariéry vznikne automatický stručný kariérní souhrn, trvale dostupný z profilu s rozkliknutelnými detaily. Může obsahovat tituly/finále, nejlepší ranking, týdny na #1, nejúspěšnější sezonu a významné milníky. Použije jen doložená data a uvede pokryté období. Retirement během Runu hráče ani jeho historii nemaže. Upozornění na retirement podléhá pravidlům sledování/významnosti podle 25.6.1; existence souhrnu sama neznamená upozornění na každého hráče.

**[K TESTOVÁNÍ]** Přesný katalog milníků, významnost, kritéria `nejúspěšnější sezony`, layout a výkon projekcí. Základní časová osa/souhrn je rozhodnutý cíl; empirická realističnost ani konkrétní numerické prahy nejsou tímto schválené nebo prokázané.

# 22. Predikce

**Status kapitoly:** hlavní Forecast systém, Future Locks, reprodukovatelné Forecast Sessions, adaptivní vizualizace, práce s jednotlivými scénáři, rare-event sampling a counterfactual analýza tvoří ucelený **silný směr**, nikoliv definitivně uzavřený matematický nebo produktový kontrakt. Je potvrzené, že se s nimi má při budoucím návrhu počítat; názvy, vzorce, znaménka, agregace, samplingové algoritmy, výkonové limity, přesné stránky a pořadí implementace se musí později znovu projednat. Podsekce výslovně označené jako běžný směr tento silný status nedědí; konkrétně jde o pracovní `Conflict Fork` a `Scenario Direction`.

## 22.1 Absolute a Viewer perspektiva

**[PROZATÍMNÍ, SILNÝ SMĚR]** Existují dva odlišné typy predikční perspektivy:

1. **Absolute Prediction** – má přístup ke všem skutečným interním a skrytým datům.
2. **Viewer Prediction** – používá pouze data, která by byla v daném Viewer režimu a historickém weeku oprávněně známá.

`Absolute` zde znamená nejlepší interní pravděpodobnost podmíněnou současným modelem enginu, jeho verzí a konkrétním vstupním snapshotem. Nejde o metafyzicky neomylnou pravdu: vyšší počet simulací zmenšuje statistickou chybu odhadu tohoto modelu, ale sám neopraví neúplný nebo špatně kalibrovaný model.

Predikce musí být vždy jasně odlišená od skutečného výsledku. Veřejný výstup nesmí nechtěně prozradit skrytou formu, zdraví, atributy, budoucí talenty ani jiné Admin informace.

## 22.2 Univerzální index odchylky a překvapivosti

**[ROZHODNUTO V PRINCIPU]** Engine významově odděluje tři hodnoty při porovnání skutečně vzniklého výsledku nebo stavu s pravděpodobnostní distribucí, která existovala před událostí:

- `p` je přirozená pravděpodobnost či četnost konkrétní události,
- `δ` na škále `−1 až +1` je směrová vzdálenost výsledku vůči nejpravděpodobnější nebo typické oblasti, pokud má výsledek smysluplný kladný a záporný směr vůči konkrétnímu hráči, zemi nebo jinému subjektu,
- `α` na škále `0 až 1` je velikost této vzdálenosti bez směru; v současném konceptu odpovídá velikosti `δ`, ale není pravděpodobností `p` ani pouze přejmenovaným `1 − p`.

Referenční distribuce vzniká ze skutečných simulací a nemusí být Gaussova. Přesný matematický vztah `α` a `δ`, normalizace obou škál a jejich robustní odhad jsou otevřené, ale výše uvedené významové oddělení je potvrzené.

Systém se může použít na zápas, výkon hráče, celý turnaj, sezonu, zemi, talentovou generaci a další později podporované oblasti. U turnaje nebo sezony může být potřeba současně zachovat celkovou překvapivost, směr vůči favoritům a individuální odchylky jednotlivých subjektů, aby se velké opačné výkyvy vzájemně nezrušily na falešnou nulu.

U zápasu se pracovně rozlišují alespoň dvě perspektivy znaménka `δ`. Hodnota vztažená ke konkrétnímu hráči jde do plusu, pokud překonal vlastní očekávání, a do minusu, pokud za ním zaostal. Souhrnný `match surprise score` může naopak používat konvenci, v níž kladná strana znamená potvrzení favorita a záporná strana vítězství outsidera neboli upset; velikost vyjadřuje sílu odchylky. U turnaje nebo sezony jediná taková kladná či záporná osa zpravidla nestačí, protože současně vznikají očekávané výsledky i upsety. Tyto konkrétní konvence znaménka jsou zatím pouze silným směrem a jejich konečné názvy i matematika zůstávají otevřené.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Referenční distribuce se váže k předudálostnímu snapshotu a pozdější skutečný výsledek ji nesmí zpětně přepsat. Pracovní nula `δ` a `α` označuje nejbližší typickou či nejpravděpodobnější oblast distribuce, nikoliv nutně jeden jediný přesný výsledek včetně skóre. Forecast Engine může být zdrojem distribuce i samostatně označeného nejpravděpodobnějšího konkrétního scénáře.

**[ODLOŽENO]** Konečný název systému, přesná matematická definice typické oblasti a nuly, pravidla znaménka, normalizace `δ` a `α`, zacházení s více stejně typickými vrcholy, vícerozměrnými výsledky, symetrií hodnot soupeřů a agregací zápasů do turnajů, sezon a kariér. Samotný modus jednoho přesného skóre nemá být bez dalšího definicí nuly; konkrétní výkonová veličina a případné použití hustoty, očekávané hodnoty, mediánu nebo jiné robustní statistiky se rozhodnou později.

## 22.3 Nezávazný Forecast Engine

**[PROZATÍMNÍ, SILNÝ SMĚR]** `Forecast Engine` je nezávazná pravděpodobnostní simulace z podporovaného uloženého bodu. Může analyzovat jeden zápas, turnaj, week, sezonu, vlastní rozsah nebo velmi vzdálenou budoucnost až k podporovanému konci Runu. Každý pokus simuluje všechny časově platné systémy potřebné na cestě k cíli, včetně vývoje hráčů, zdraví, AI, turnajů, rankingů a budoucího generování talentů podle schopností zvolené verze enginu.

Forecast:

- nemění zdrojový Run, branch, čas ani uloženou historii,
- nevytváří výsledky, rankingy, únavu nebo hráče ve skutečné branchi,
- nesmí ovlivnit náhodnost či seed pozdější skutečné simulace,
- na rozdíl od Candidate Branches nevytváří stovky pokračovatelných alternativních historií,
- ukládá nejvýše kompaktní agregovaný report a potřebné referenční metadata, nikoliv automaticky každý virtuální svět.

Candidate Branches zůstávají skutečnými alternativními časovými liniemi, které lze zachovat a dále simulovat. Forecast samples jsou naproti tomu statistické pokusy určené pouze k odhadu distribuce.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Tento rozdíl nevylučuje výslovnou akci nad jedním vybraným vzorkem. Dokud Admin nic neudělá, Forecast sample zůstává pouze virtuálním statistickým pokusem. Admin jej však může podle uloženého seedu a čísla pokusu deterministicky zrekonstruovat a samostatnou potvrzenou akcí zhmotnit jako novou branch. Nevzniká tím automatické ukládání všech vzorků ani zpětná změna původního Forecast reportu.

## 22.4 Počet pokusů, přesnost, výkon a report

**[PROZATÍMNÍ, SILNÝ SMĚR]** Uživatel může zvolit počet pokusů od velmi malého rychlého vzorku, například 10 simulací, přes tisíce či miliony až po miliardy nebo více. Systém nemá zavádět malý svévolný produktový strop, ale před spuštěním musí ukázat realistický odhad času, zátěže a potřebného prostoru a výrazně varovat před úlohou, která by na daném hardwaru trvala neúnosně dlouho.

Vedle pevného počtu pokusů může později existovat režim `Target Accuracy`, který pokračuje do dosažení zadané statistické přesnosti. Výsledek ukazuje nejen procento, ale také počet pokusů, statistickou nejistotu či interval spolehlivosti, průběh konvergence a verzi modelu. Dlouhý Forecast je úloha Task Centeru, může běžet na pozadí a používá obecné bezpečné mechanismy pozastavení a zastavení.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Přesnost se vyhodnocuje průběžně po dávkách. Engine sleduje nejen intervaly nejistoty, ale také to, zda se odhadovaná distribuce během několika po sobě jdoucích dávek už podstatně neposouvá. Stav `Stable` nesmí vzniknout po jediné náhodně klidné dávce. Výsledek s nulovým počtem výskytů se nesmí vydávat za matematicky jistých `0 %`; report zobrazí odpovídající horní mez nebo jinou poctivou informaci o vzácné události. Přesné velikosti dávek, testy stability a prahy se zkalibrují později.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Při výpočtu více metrik současně řídí automatické zastavení výslovně označené primární výstupy. Vzácná vedlejší metrika nesmí bez vědomí uživatele držet celou úlohu donekonečna; dostane vlastní počet vzorků, interval a stav nižší přesnosti. Vedle vlastního počtu pokusů nebo tolerance mohou existovat srozumitelné profily typu rychlý náhled, standardní, vysoká a extrémní přesnost, ale jejich názvy a konkrétní hodnoty jsou otevřené.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Pokud se nezměnil výchozí snapshot, model ani scénář, lze Forecast postupně zpřesňovat: například po prvních 10 pokusech přidat dalších 990 do celkových 1 000 místo zahození předchozí práce. Změna relevantního vstupu vytvoří nový jasně označený scénář či report, aby se nesloučily nekompatibilní vzorky.

Forecast Session lze po pozastavení nebo dokončení znovu otevřít a zadat `Add X Samples`, dokud zůstávají dostupné a totožné její simulačně relevantní vstupy. Před dlouhou úlohou engine provede krátký reprezentativní benchmark na daném počítači a z něj odhadne čas, RAM a pracovní prostor; přesný pilotní počet se určí podle výkonu konkrétní verze.

**[PROZATÍMNÍ, SILNÝ SMĚR]** `Absolute Forecast` automaticky používá časově platnou úroveň detailu simulace, pravidla a modely vybraného Runu a branche. Forecast nemá vlastní skrytý přepínač, který by tuto realitu potají zjednodušil. Samostatně lze zvolit pouze `Report Detail`, tedy kolik agregovaných distribucí, cest pavoukem, rankingových vývojů nebo jiných výstupů se vypočítá a uchová. Případný budoucí zrychlený aproximovaný režim musí být jasně označen jako `Fast Estimate` nebo obdobně a nesmí se vydávat za Absolute Forecast téhož modelu.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Jednotlivé virtuální budoucnosti se po započtení do výsledku standardně dlouhodobě neukládají. Forecast používá průběžnou agregaci a trvale uchová pouze kompaktní report: identitu otázky a scénáře, výchozí Run/branch/week, verzi modelu, převzatý simulační detail, počet pokusů, počty či dostatečné statistiky jednotlivých výsledků, pravděpodobnosti, nejistotu a technický stav nezbytný pro případné další zpřesnění stejného výpočtu. Velikost reportu se proto řídí především počtem sledovaných možností, metrik a historických snapshotů, nikoliv tím, zda proběhlo deset nebo miliarda pokusů.

Během výpočtu může Forecast používat dočasnou RAM a pracovní prostor na disku; jejich odhad patří do preview úlohy a nepotřebná pracovní data se po bezpečném dokončení nebo zrušení uvolní. Podrobné reporty mohou uchovávat omezené histogramy, průběh konvergence nebo jiné kompaktní aproximace, nikoliv automaticky celé virtuální světy. Přesný formát dostatečných statistik, continuation state, cache a storage politiky zůstává otevřený.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Novou otázku uvnitř již simulovaného horizontu lze vyhodnotit okamžitě pouze tehdy, pokud původní Report Detail uchoval potřebné dostatečné statistiky nebo značky vzorků. Jinak engine deterministicky přehraje stejné identifikátory vzorků a dopočítá nový údaj. Pokud nový cíl leží dále v budoucnosti, stejné vzorky se přehrají k původnímu horizontu a odtud pokračují; budoucí optimalizace může použít kompatibilní uložené koncové stavy, ale miliony úplných endpointů se nesmějí ukládat jako výchozí chování.

Pracovní storage profily mohou rozlišit `Compact`, který uchová report, seed a identifikátory vzorků a nové metriky získá replayem, a `Reusable`, který navíc ponechá vybrané mezilehlé značky či stavové souhrny pro rychlejší další analýzu. Přesné názvy a obsah profilů zůstávají otevřené; plné světy nejsou výchozím profilem.

## 22.5 Hypotetické scénáře a porovnání

**[PROZATÍMNÍ, SILNÝ SMĚR]** Forecast později dovolí vytvořit nezávazný hypotetický scénář změnou jednoho či více vstupů, například zdraví nebo únavy hráče, gameplanu, kalendáře, pravidla rankingu či talentového prostředí země. Zdrojová branch se tím nemění. Dva nebo více scénářů lze porovnat podle absolutních pravděpodobností i jejich rozdílu v procentních bodech napříč krátkým a dlouhým horizontem.

Report musí uchovat alespoň výchozí Run, branch a week, přesný rozsah, použité vstupy a overrides, verzi modelu, úroveň detailu převzatou z Runu, počet pokusů, statistickou nejistotu a čas vytvoření. Přesný datový formát, deduplikace, retence a vztah k obecnému Compare States zůstávají otevřené.

## 22.6 Forecast Markets, kurzy a historie pravděpodobností

**[PROZATÍMNÍ, SILNÝ SMĚR]** V libovolném podporovaném uloženém bodě lze definovat dlouhodobou predikční otázku neboli pracovní `Forecast Market`, například:

- kdo bude světovou jedničkou na konci zvoleného kalendářního roku,
- která země vyhraje příští Team World Championship,
- kdo se kvalifikuje na MSA Finals,
- zda hráč do určitého data získá významný titul,
- zda se v daném období objeví talent určité potenciálové třídy.

Výpočet může vytvářet férovou modelovou pravděpodobnost, odpovídající férový kurz bez marže, statistickou nejistotu a později také další oddělené vrstvy:

- `Absolute Probability` ze skutečného interního stavu,
- `Viewer/Public Probability` pouze z tehdy veřejných či oprávněně odhadovaných informací,
- `Bookmaker Odds` s marží, vlastními modelovými chybami a případnou reakcí na sázení,
- případnou budoucí `Market Probability` vznikající chováním simulovaných účastníků prediction marketu.

Tyto vrstvy se nesmějí vydávat jedna za druhou. Hráčská AI k Absolute vrstvě přístup nemá a samotná veřejná pravděpodobnost není totéž co kurz bookmakera nebo tržní cena.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Opakované výpočty stejné otázky v různých weecích nebo po podporovaných stavových událostech lze ukládat jako historické snapshoty a skládat do víceřádkového grafu ve stylu prediction marketů. Graf může zobrazit křivku každého kandidáta, přesné hodnoty po najetí, významné události a konečné rozuzlení na `100 % / 0 %`. Při historickém prohlížení Viewer ukáže pouze body, které byly k danému weeku skutečně vytvořené a veřejně dostupné; budoucí část křivky nesmí prozradit pozdější vývoj.

První verze může snapshot vytvořit ručně na vyžádání. Pozdějším směrem je automatické sledování podle zvolené frekvence nebo triggerů, například každý week, po zápase, losu, rankingovém snapshotu nebo veřejném oznámení, až případně po každý podporovaný stavový bod. Starý historický snapshot uchovává tehdejší vstupy a verzi modelu a nesmí se tiše přepsat novějším Forecast Enginem.

Ve Vieweru může vzniknout samostatná stránka či fiktivní predikční nebo sázkový web s veřejnou křivkou. Admin může později překrýt Absolute, Public, Bookmaker a případně Market křivku a analyzovat informační rozdíly. Přesné weby, jejich značky, dostupné otázky, automatická frekvence, storage politika, rozlišení bodů uvnitř weeku, marže, simulace sázejících a vizuální provedení grafu se rozhodnou později.

**[ODLOŽENO]** Přesné vzorce a výstupy jednotlivých predikcí, kalibrace, vzácné události, confidence contract, způsob sestavení vzájemně výlučných možností, položka `Other`, zrušené nebo změněné cílové události, resolution rules a technické provedení extrémně velkých Forecastů.

## 22.7 Future Locks a jejich použití

**[PROZATÍMNÍ, SILNÝ SMĚR]** `Future Lock` je povinná podmínka, kterou musí zamčená simulace splnit. Uživatelsky jde o jeden systém nucených podmínek; „conditional“ popisuje pouze technický způsob generování budoucností slučitelných s lockem, nikoliv druhý měkčí typ locku.

Stejnou konfiguraci lze použít dvěma způsoby:

1. **Locked Forecast** – nezávazná testovací laboratoř ověří proveditelnost, konflikty, přirozenou absolutní pravděpodobnost, části, které by se musely vynutit, a možné následky. Forecast sám nemění žádnou branch.
2. **Locked branch simulation** – po ověření lze locky použít v nové i současné branchi a jejich výsledky se stanou skutečnou historií této branche. Jde o samostatnou akci; neporušuje to neměnnost samotného Forecast reportu.

Lock může cílit do minulosti, přítomnosti nebo budoucnosti. Minulý lock vyžaduje přepočet od nejstaršího ovlivněného bodu a dřívější budoucnost zůstává obnovitelná prostřednictvím historie a verzování. Přítomný začne působit od současného podporovaného bodu. Budoucí čeká na svůj cílový moment a engine při cestě průběžně hlídá jeho proveditelnost.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Locky a jejich provenance vidí pouze Admin. Viewer nesmí dostat informaci o zamčené budoucnosti ani future leak; vidí až události, které se v jeho branchi a historickém čase skutečně staly. Hráčská AI tím nezískává přístup k budoucnosti a nadále rozhoduje pouze z informací, které má v daném okamžiku.

Po dosažení cíle získá lock stav `Fulfilled`, přestane omezovat pozdější simulaci a zůstane dohledatelný v Admin historii. Přesný životní cyklus úpravy nebo odstranění dosud nesplněného či již splněného locku byl v závěru dialogu výslovně přeskočen a zůstává otevřený.

## 22.8 Granularita a typy podmínek

**[PROZATÍMNÍ, SILNÝ SMĚR]** Lock vynutí pouze výslovně zadané části a všechno ostatní se simuluje přirozeně v rámci budoucností slučitelných s těmito částmi. U zápasu lze zamknout například jen vítěze, vítěze a poměr setů, přesná skóre setů nebo později ještě podrobnější podporované údaje. U turnaje lze zamknout účast, soupeře a kolo jejich setkání, postup, titul nebo jiný podporovaný stav. Stejný princip se může vztahovat na ranking, kariéru, zemi, generaci talentů či jinou doménu enginu.

Vedle přesné hodnoty jsou podporovaným směrem také rozsahové a agregační podmínky, například ranking `1–5`, alespoň dva tituly, nejvýše určitá hodnota nebo určitý počet výskytů ve zvoleném období. Vzájemně rozporné detaily, například zamčený vítěz proti neslučitelnému přesnému skóre, musí odhalit validace. Konečný katalog polí, operátorů, vnořených podmínek a jejich Admin editor se rozhodne později.

## 22.9 Proveditelnost, absolutní pravděpodobnost a síla vynucení

**[PROZATÍMNÍ, SILNÝ SMĚR]** Future Lock odděluje nejméně tři různé údaje:

1. **Feasibility / Compatibility Probability** – v kolika přirozeně simulovaných budoucnostech vznikne před rozhodujícím nuceným krokem stav, ve kterém pevná pravidla požadovanou událost vůbec dovolují. V jednom konkrétním snapshotu je proveditelnost `ano/ne`; pravděpodobností se stává až napříč mnoha možnými budoucími snapshoty.
2. **Natural Absolute Probability** – jak často by celá událost skutečně nastala bez locku, včetně náhodného losu, postupů a všech dalších nezamčených okolností.
3. **Forcing Cost / Natural Rarity** – pracovní údaj popisující, jak nepravděpodobné náhodné kroky musel lock po dosažení proveditelného stavu vynutit. Přesný název a matematika tohoto údaje zůstávají otevřené.

Pro událost `E` a nutný kompatibilní stav `C` pracovně platí rozklad `P(E) = P(C) × P(E | C)`. Na navazování locků se používá především proveditelnost `P(C)`, nikoliv čekání na přirozené splnění každého náhodného kroku z `P(E | C)`.

U cíle typu „hráč vyhraje mistrovství světa za tři roky“ může report vytvořit funnel: pravděpodobnost, že bude stále aktivní a eligible, že se vůbec může do turnaje dostat, že skutečně nastoupí, že vyhraje a že vyhraje podmíněně na účasti. Locked Forecast následně ukáže také nejčastější vývojové, rankingové, zdravotní, kvalifikační a turnajové cesty v budoucnostech slučitelných s titulem. Tím se oddělí otázka „jaká je přirozená šance?“ od otázky „co všechno se musí stát, aby to bylo možné?“

Příklad: mají-li se dva hráči potkat ve druhém kole, musí se oba dostat do turnaje a jejich ranking, nasazení, formát a pevná pravidla losu musí takové kolo dovolovat. Hráči nasazení jako `#1` a `#3–4` se ve standardně rozděleném pavouku nemohou potkat už ve druhém kole, takže takový pre-draw stav je nekompatibilní. Je-li však kombinace nasazení kompatibilní, lock může vždy zvolit odpovídající platné sloty a při locku skutečného vzájemného zápasu také nutné postupy z předchozích kol. Samostatná slabší podmínka „mohou se potkat“ vynutí jen kompatibilní cestu pavoukem, nikoliv jejich postup.

Nízká Natural Absolute Probability sama lock neblokuje. Znamená pouze, že lock vynucuje přirozeně vzácný svět. Nízká Feasibility Probability naopak říká, že jen málo předchozích vývojů vytvoří vůbec platný výchozí stav; nulová logická proveditelnost znamená skutečný konflikt.

## 22.10 Více locků, varování a konflikty

**[PROZATÍMNÍ, SILNÝ SMĚR]** Více Future Locks se vyhodnocuje jako jeden společný soubor podmínek. Pořadí, ve kterém je uživatel zadal, nesmí změnit výsledný kontrakt. Forecast ukazuje pravděpodobnost každého locku samostatně, jejich společnou přirozenou pravděpodobnost a společnou proveditelnost a určí lock nebo závislost, která prostor platných budoucností omezuje nejvíce.

Engine rozlišuje přirozeně vzácný, obtížně proveditelný a logicky nemožný soubor podmínek. Viditelnými vykřičníky vysvětlí příčinu, závažnost a dopad a nabídne konkrétní možnosti řešení, například změnu či rozšíření podmínky, vrácení konfliktní editace nebo oddělení variant do branchí. Nic nesmí potají přepsat. Oranžový vykřičník je neblokující varování a červený vykřičník operation-scoped kritický problém podle kapitoly 25.6; přesné pravděpodobnostní prahy a jejich doménové mapování zůstávají otevřené.

**[PROZATÍMNÍ]** **Běžný směr, výslovně nikoliv silný směr.** Pracovní `Conflict Fork` může při nevyřešeném konfliktu připravit dvě dočasné Candidate Branches ze společného bezpečného bodu:

- `Lock Path` zachová lock a nepoužije konfliktní změnu nebo nabídne její minimální slučitelnou úpravu,
- `Change Path` zachová změnu, dojede k poslednímu bezpečnému bodu a před porušením locku se zastaví.

Uživatel může varianty porovnat a zachovat jednu, obě nebo žádnou. Dočasný candidate režim má zabránit zahlcení běžných branchí; při dalších konfliktech se nemají varianty nekontrolovaně násobit do `2ⁿ`. Přesný trigger, retence, chování při více současných konfliktech a převod do běžných branchí nejsou rozhodnuté.

Conflict Fork neznamená ukládání všech virtuálních světů Forecastu jako branchí. Vytváří pouze cílené pracovní varianty konkrétního konfliktu ze společného bezpečného bodu.

## 22.11 Scenario Direction jako odlišný běžný směr

**[PROZATÍMNÍ]** **Běžný směr, výslovně nikoliv silný směr.** Vedle povinného Future Locku může později existovat pracovně nazvaný `Scenario Direction`. Ten nic nezaručuje, ale transparentně mění pravděpodobnosti vývoje zvoleného světa či scénáře a může mít nastavitelnou sílu. Původní model a konfigurace Runu musí zůstat rozlišitelné od této směrové vrstvy.

Možná použití zahrnují zlatou generaci určité země, podporu vzestupu prospecta, vznik dlouhé rivality bez povinných konkrétních výsledků, vyrovnanější éru, postupnou změnu dominantního herního stylu nebo globální rozšíření squashe. Scenario Direction nesmí být vydáván za přirozený Absolute Forecast nezměněného modelu.

U ručně doplněné rivality může Direction pracovně zvýšit pravděpodobnost společných turnajů a vzájemných zápasů, aniž by je garantoval nebo porušil entry, seeding či draw eligibility. Samotný záznam `Manual Rivalry` budoucnost nesměruje. Pokud má být zaručen konkrétní zápas nebo kolo, používá se samostatný `Future Lock`.

**[OTEVŘENO, VÝSLOVNĚ PŘESKOČENO]** Přesný rozsah a časové období Direction, konkrétní úrovně síly, systémy, jejichž pravděpodobnosti smí měnit, způsob skládání více Directions, vztah k branchím, lockům a hráčské AI i konečný název. Dialog se od tohoto tématu výslovně vrátil zpět k Future Locks.

## 22.12 Forecast seed, identita vzorku a přesné opakování

**[PROZATÍMNÍ, SILNÝ SMĚR]** Každá Forecast Session má 256bitový `master_seed`. Standardně jej bezpečně vytvoří engine a běžné rozhraní uživatele jím nezatěžuje; v pokročilých informacích jej lze zobrazit, zkopírovat a při založení kompatibilní session také ručně zadat.

Jednotlivé virtuální světy dostávají stabilní `sample_index` a jejich náhodné proudy se deterministicky odvozují nejméně z master seedu, čísla pokusu a jmenného prostoru či verze příslušného algoritmu. Není nutné ukládat miliardy samostatných seedů: trvale stačí master seed, použité rozsahy indexů, vstupní fingerprinty a verze. Samotný 256bitový seed má 32 bajtů a ani velmi vysoký počet pokusů proto nezvětšuje úložiště lineárně počtem seedů.

Forecast Session nabídne nejméně dvě jasně odlišené akce:

- `Repeat Exactly` použije stejné identifikátory vzorků a simulačně relevantní vstupy,
- `New Random Run` vytvoří nový master seed a novou sadu virtuálních světů.

Náhodná kolize dvou nezávislých proudů má být prakticky zanedbatelná, ale toto pravidlo nesmí zakázat dva skutečně stejné výsledky. Pokud dvě různé simulace přirozeně skončí totožným skóre nebo historií, obě se správně započítají do pravděpodobnosti.

Přesná reprodukce vyžaduje také totožný zdrojový snapshot, model, algoritmy a ostatní simulačně relevantní nastavení. Ručně opsaný seed po změně dat nebo verze není příslibem stejného výsledku. Přesný derivační algoritmus, reprodukce mezi hardwarem a operačními systémy a dlouhodobá retence starých simulačních verzí zůstávají otevřené. Tato sekce je užším Forecast kontraktem a nerozhoduje obecný determinismus celého enginu z kapitoly 17.4; zejména neomezuje novější požadavek na RNG nových nativních kariér.

## 22.13 Adaptivní Forecast Visualizer

**[PROZATÍMNÍ, SILNÝ SMĚR]** Forecast nemá jeden graf násilně používaný na všechny otázky. `Forecast Visualizer` automaticky zvolí nejvhodnější výchozí zobrazení podle typu cíle a Admin může přepnout na jiné kompatibilní pohledy. Jeden vzorek stále reprezentuje jeden konkrétní virtuální scénář, ale jeho vizuální kódování se přizpůsobí zápasu, turnaji, rankingu, času, zemi, talentové generaci nebo jiné analyzované veličině.

Pracovní `Match Outcome Landscape` používá tento princip:

- při malém počtu pokusů je každý vzorek samostatnou kuličkou,
- osa X používá pracovní `δ`: od `−1` pro výsledek výrazně lepší pro hráče A přes `0` v typické či nejpravděpodobnější oblasti až k `+1` pro výsledek výrazně lepší pro hráče B; přesná konvence znaménka a vícevrcholové nuly zůstávají otevřené,
- nejpravděpodobnější konkrétní skóre se ukazuje samostatnou značkou a samo nemusí být celou typickou oblastí ani jedinou definicí bodu `0`,
- svislá hranice oddělí vítězství A a B; její vzdálenost od nuly názorně ukáže, jak velká odchylka je potřeba ke změně vítěze,
- podobné vzorky se skládají nad sebe, takže svislý rozměr vyjadřuje četnost či hustotu; barva nebo odstín může rozlišit vítěze a poměr setů,
- při velmi vysokém počtu pokusů se jednotlivé kuličky nahradí histogramem, hustotou nebo reprezentativním vzorkem, zatímco statistika stále používá všechny simulace.

Žádná vizualizace nesmí data uměle převést na Gaussovu křivku. Skutečná distribuce může být asymetrická nebo vícevrcholová například kolem výsledků `3:0`, `3:1` a `3:2`. Během běžícího výpočtu mohou být typická oblast a měřítko označeny jako předběžné a plynule se zpřesňovat; po dosažení konečného stavu report uchová použitou definici osy.

U turnaje může výchozí pohled tvořit jeden shluk nebo řádek pro každého možného vítěze, zatímco detail vybraného hráče zobrazí distribuci dosažených kol vůči jeho očekávání. Ranking může použít distribuci pořadí či heatmapu, časový Forecast křivku a talentová generace matici země × potenciál. Přesná knihovna grafů, definice os, rozložení kuliček, animace, výkonové hranice a ruční přepínače se navrhnou později.

## 22.14 Filtry, podmíněné pohledy a Rare Event Accelerator

**[PROZATÍMNÍ, SILNÝ SMĚR]** Forecast sample může podle zvoleného Report Detail nést kompaktní značky a agregáty, například vítěze, semifinalisty, dosažené kolo, konkrétní matchup, počet upsetů, zemi vítěze nebo vybraný rankingový stav. Nad nimi Visualizer nabídne dva základní režimy:

1. `Highlight` ponechá celou distribuci a odpovídající vzorky zvýrazní, zatímco ostatní zeslabí.
2. `Focus` zobrazí jen odpovídající vzorky a přepočítá podmíněné pravděpodobnosti v rámci této množiny.

Každý filtr musí ukázat počet odpovídajících vzorků, statistickou nejistotu a srozumitelnou známku spolehlivosti. Stejných `40 %` z osmi scénářů se nesmí tvářit stejně přesně jako `40 %` z milionu. Pokud je vybraná množina příliš malá, Admin může pokračovat příkazem typu `Continue until X matching scenarios`.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Pro vzácné podmínky se rozlišují dva výpočetní režimy:

- `Natural Sampling` nechává vznikat všechny světy přirozeně a přímo měří absolutní četnost,
- `Rare Event Accelerator` transparentně směruje generování k hledané podmínce a používá matematické váhy nebo jinou korektní rare-event metodu.

Accelerator se nikdy nezapne potají. Preview ukáže očekávanou úsporu, omezení a vliv na interpretaci. Usměrněné vzorky se nesmějí prostě přičíst k přirozeným jako stejně pravděpodobné kuličky; vzniknou v samostatném child `Conditional Forecastu`, který je propojen s původní session, vizuálně odlišen a s přirozeným reportem se kombinuje jen statisticky korektním způsobem. Report podle použité metody ukáže nejméně vážený počet nebo efektivní velikost vzorku a odpovídající nejistotu.

Rare Event Accelerator je výpočetní samplingová technika, nikoliv Future Lock, Scenario Direction ani automatická změna skutečné branche. Přesný filter builder, logické skládání podmínek, katalog uchovávaných značek, importance sampling, váhy, efektivní velikost vzorku, stopping rules a vztah k proveditelnosti Future Locks zůstávají otevřené.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Z vyfiltrované množiny lze spustit `Create Branch from Selection`. Engine nabídne konkrétní reprezentativní vzorek, například nejtypičtější odpovídající scénář, přirozeně nejpravděpodobnější, nejextrémnější nebo náhodný z výběru. Admin si jej nejprve může prohlédnout a až poté potvrdit materializaci.

## 22.15 Scenario Inspector, připnuté scénáře a převod na branch

**[PROZATÍMNÍ, SILNÝ SMĚR]** Najetí na konkrétní Forecast vzorek zobrazí rychlý souhrn. Kliknutí otevře `Scenario Inspector` s relevantní časovou osou, výsledky, pavoukem, změnami rankingů, stavem hráčů a dalšími událostmi podle typu Forecastu. Pokud už graf kvůli velikosti zobrazuje agregovanou hustotu, kliknutí na oblast nabídne konkrétní typické, extrémní nebo jinak reprezentativní vzorky z daného shluku.

Celý stav každého vzorku se standardně neukládá. Inspector jej při potřebě zrekonstruuje ze zdrojového snapshotu, master seedu, `sample_index` a kompatibilní verze enginu. Nedostupná zdrojová verze nebo poškozená závislost se musí zobrazit jako skutečný problém, nikoliv nahradit podobným vymyšleným scénářem.

Akce `Create Branch from Scenario` dovolí vybrat libovolný podporovaný bod uvnitř zrekonstruované historie, například po zápase, turnaji, weeku nebo sezoně; výchozí volbou je konec Forecast horizontu. Engine od zdrojového snapshotu přesně zrekonstruuje cestu do zvoleného bodu, zhmotní jeho stav jako novou branch a uloží provenance Forecast Session, sample indexu, seedu, modelu a zdrojového bodu.

Při materializaci z poloviny Forecast scénáře existují dva odlišné režimy:

- `Continue This Scenario` zachová pro již nasimulovanou část budoucnosti stejný náhodný proud a dovolí přesně pokračovat vybranou cestou,
- `Fork From This Point` převezme pouze stav ve vybraném bodě a další budoucnost začne s novou nezávislou náhodností.

**[PROZATÍMNÍ, SILNÝ SMĚR]** `Pin Scenario` uloží zajímavý vzorek bez okamžitého vytvoření branche. Připnutí může mít název, poznámku a značky, lze je porovnat s jinými scénáři a později zhmotnit. Ukládá především odkaz na session, sample index, seed, vstupní fingerprint a malý souhrn, takže je typicky řádově menší než materializovaná branch. Rozdílové ukládání může zlevnit i branch, ale její skutečný stav a další divergence přesto zabírají více než lehký pin.

Připnuté scénáře se zobrazují uvnitř původní Forecast Session i na společné Runové stránce pracovně nazvané `Saved Scenarios`, kde je lze filtrovat, porovnávat a převádět na branche. Při mazání zdrojového Forecastu, snapshotu nebo potřebné verze engine vypíše závislé piny a nabídne jejich zrušení, trvalou materializaci či převod na branch. Přesná retence, názvy stránek, formát trvalého archivovaného scénáře a chování při migraci verzí zůstávají otevřené.

## 22.16 Vysvětlení scénáře a counterfactual analýza

**[PROZATÍMNÍ, SILNÝ SMĚR]** Scenario Inspector obsahuje pohled pracovně nazvaný `Why This Scenario?`. Ten porovná vybraný svět s očekávanou distribucí a ukáže nejdůležitější odhadované příspěvky k odchylce, například formu, zdraví, los, únavu, změny atributů nebo těsné rozhodující zápasy. Dokud nebyl proveden skutečný counterfactual test, musí jít o poctivě označený odhad vlivu, nikoliv o falešné tvrzení, že jedna událost výsledek jistě způsobila.

Akce `Test without this event` má dvě pracovní úrovně:

1. `Quick Counterfactual` vytvoří jeden co nejpodobnější replay vybraného scénáře po změně události.
2. `Statistical Counterfactual` spustí více párových simulací se shodnými výchozími podmínkami a koordinovanými seedy, jednou s intervencí a jednou bez ní, a porovná celé distribuce včetně nejistoty.

Podle typu události lze pracovně nabídnout `Remove`, `Replace`, `Adjust`, `Reverse Outcome`, `Neutralize` nebo `Redraw`. Engine vždy nejprve ověří, zda je intervence v daném stavu definovaná a slučitelná s pevnými pravidly. Výsledek lze připnout, porovnat s originálem a explicitně převést na branch.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Counterfactual zásah vytváří jasnou kauzální hranici: celá historie před zvoleným bodem zůstane stejná, v bodě se provede přesně zadaná změna a všechny stavy, které jí mohou být ovlivněny, se odtud znovu nasimulují. Původní budoucnost se nesmí uměle zachovat, pokud její konkrétní části Admin samostatně nezamkne. Obrácený výsledek čtvrtfinále tak může změnit semifinalistu, únavu, další zápasy, body, ranking i dlouhodobý vývoj.

Přesný kauzální model, párování náhodných proudů po strukturální divergenci, katalog povolených intervencí, výpočet příspěvků, confidence contract, výkon a UI side-by-side časových os zůstávají otevřené.

---

# 23. Viewer navigace a stránky

## 23.1 Globální vyhledávání

**[ROZHODNUTO]** Viewer i Admin obsahují klasické globální vyhledávání viditelně umístěné v navbaru.

Má vyhledávat minimálně:

- hráče,
- turnaje,
- země,
- zápasy.

U Tournament Series vyhledává současný i všechny uložené historické názvy; výsledek vede na společnou historii série.

Výsledky musí respektovat aktivní Run, jeho `Viewer Branch` a vybraný week. Vyhledávání nesmí prozradit budoucí data.

**[ROZHODNUTO]** Globální vyhledávání najde také juniory/prospects, kteří ještě nevstoupili na Tour, a otevře jejich juniorský profil.

**[ROZHODNUTO]** Admin vyhledávání může navíc najít administrativní objekty a stránky, které nejsou součástí veřejného Vieweru.

**[ROZHODNUTO]** Klávesová zkratka `Ctrl+K` otevře nebo aktivuje tentýž navbarový vyhledávač; nejde o druhý samostatný systém.

## 23.2 Profily hráčů

**[ROZHODNUTO]** Profil retired hráče zůstává ve Vieweru trvale dostupný.

**[ROZHODNUTO]** Prospect má už před vstupem na Tour vlastní omezený Viewer profil. Po vstupu na Tour pokračuje tentýž profil.

**[ROZHODNUTO]** Historický profil vždy ukazuje věk, status a časově proměnlivé fyzické údaje platné v právě vybraném Viewer weeku. Uživatel tedy vidí, zda byl hráč tehdy například prospect, active, inactive nebo retired; budoucí změny se neprozradí.

**[CÍLOVÁ FUNKCE]** Hráčský profil může obsahovat overview, ranking, výsledky, tituly, statistiky, H2H, ranking history, sezonní timeline, milestones a records.

## 23.3 Juniorský / prospect profil

**[ROZHODNUTO]** Juniorský profil před vstupem hráče na Pro Tour ukazuje:

- jméno,
- stát a vlajku,
- věk,
- `birth_year` a `birth_year_week`, nikoliv přesné kalendářní datum,
- výšku,
- hmotnost,
- dominantní ruku,
- status Junior / Prospect; přesný název statusu se může změnit.

**[ROZHODNUTO PRO SOUČASNOU VERZI]** Hráčské portréty se nyní neřeší. Juniorský profil proto může použít neutrální placeholder nebo žádný obrázek.

**[ROZHODNUTO]** Pokud hráč k vybranému Viewer weeku ještě nikdy nevstoupil na Pro Tour, profesionální sekce jsou skryté, nikoliv vyplněné nulami. Skryté jsou zejména:

- Tour ranking a Tour body,
- profesionální bilance a tituly,
- prize money,
- profesionální forma,
- Tour H2H,
- další profesionální kariérní statistiky.

**[ROZHODNUTO]** Viewer před vstupem neukazuje očekávaný ani plánovaný week vstupu na Tour, interní podmínky vstupu ani predikci budoucího vstupu.

**[ROZHODNUTO]** Profil má samostatnou sekci juniorského mistrovství světa, která uchovává:

- výsledky jednotlivých ročníků,
- odehrané zápasy, výhry a prohry,
- počet účastí,
- nejlepší dosažený výsledek,
- počet titulů,
- další souhrnné statistiky vypočítané výhradně z juniorských mistrovství světa.

**[ROZHODNUTO]** Sekce juniorského mistrovství světa existuje i před první účastí hráče. Do té doby je prázdná a může zobrazit krátké sdělení typu `Zatím bez účasti`.

**[ROZHODNUTO]** Po vstupu na Tour zůstávají stejné interní ID, stejný profil a stejná trvalá URL založená na stabilním `player_id`; nevytváří se nový hráčský profil. URL se nemění ani při stavech Junior, Tour Player, Inactive nebo Retired.

**[ROZHODNUTO]** Sekce juniorského mistrovství světa zůstává na profilu navždy. Před vstupem na Tour může být výchozí či výraznou částí; po vstupu se profil standardně otevře na profesionálním přehledu a juniorská sekce zůstane dostupná jako samostatná historická část.

**[ROZHODNUTO]** Obsah profilu se vždy řídí vybraným Viewer weekem. Budoucí vstup na Tour, budoucí profesionální sekce ani pozdější juniorské výsledky se ve starším historickém pohledu nesmějí prozradit.

**[OTEVŘENO]** Přesný název juniorského statusu, grafické rozložení profilu, přesná podoba souhrnných statistik juniorského mistrovství světa a vizuální provedení prázdné juniorské sekce.

## 23.4 MSA navbar

> FAX pravidla a obsah viz [FAX Master](FAX_MASTER_VISION.md), §23.4.

## 23.5 Viewer jako prostředí více veřejných webů

**[ROZHODNUTO]** Viewer není pouze jeden oficiální web (např. MSA ve FAX) ani jedna společná stránka s kategorií `Others`. Je to společné read-only prostředí, ve kterém mohou existovat samostatné fiktivní veřejné weby se svou vlastní rolí, značkou, homepage a navigací nad stejným Runem a prohlíženým časem.

**[ROZHODNUTO]** Veřejné weby mají oddělené role; obsah mimo roli sportovní organizace se nemá bezdůvodně schovávat do jejího webu. Konkrétní FAX značky, role a návrhy viz [FAX Master](FAX_MASTER_VISION.md), §23.5.

**[ROZHODNUTO]** V levé horní části Vieweru je společné `Viewer` logo. Otevírá rozcestník/seznam všech právě dostupných fiktivních webů vybraného Runu; nejde o domovskou stránku samotného MSA. Vedle něj je logo právě otevřeného webu, například MSA, které vede na homepage tohoto webu a zachovává Run i season/week.

**[ROZHODNUTO]** Globální kontext Runu, season/weeku a přepnutí Viewer/Admin zůstává zachovaný při pohybu mezi veřejnými weby. Pod globálním aplikačním rámcem se může měnit značka, vzhled a navbar právě otevřeného webu.

## 23.6 Historická MSA homepage

**[ROZHODNUTO]** Historický homepage obsah veřejného sportovního webu se skládá podle globálně vybraného season/weeku a může používat pouze tehdy oprávněně známé turnaje, výsledky, rankingy a souhrny, nikdy budoucí informace. Konkrétní MSA homepage viz [FAX Master](FAX_MASTER_VISION.md), §23.6.

**[ROZHODNUTO]** Automaticky vytvářené veřejné zprávy (pro MSA homepage viz FAX Master §23.6) jsou součástí Vieweru. Každá zpráva musí být odvozena z jedné nebo více konkrétních strukturovaných událostí veřejné části World Event Logu platné ve zvoleném historickém čase. Text zprávy není novým zdrojem pravdy a nesmí si vymyslet výsledek, důvod, stav ani budoucí informaci, kterou autoritativní data neobsahují.

**[ROZHODNUTO V PRINCIPU]** Veřejné zprávy mohou pokrývat například výsledky, změny žebříčku, rekordy, překvapení, odstoupení nebo rivalry příběhy. Admin může v podporovaném rozsahu upravit jejich veřejné podání, skrýt je nebo ovlivnit jejich redakční prioritu, aniž by tím přepsal zdrojovou World Event.

> FAX pravidla a obsah viz [FAX Master](FAX_MASTER_VISION.md), §23.6.

## 23.7 Run switcher a výchozí kontext

**[ROZHODNUTO]** Viewer a Runový Admin mají na každé stránce s aktivním Runem vpravo nahoře trvale dostupný Run switcher. Globální stránky bez Runu jej nemají. Jeho rychlý panel a úplný přehled popisují kapitoly 3.9 a 27.8.

**[ROZHODNUTO]** Po běžném spuštění se otevře `Squash Engine Home`, nikoliv automaticky `Všechny Runy`, oficiální vestavěný GitHub Run ani samostatný mode-choice rozcestník. Na `Všechny Runy` se přechází volbou `Runs`.

**[ROZHODNUTO]** Při přepnutí Admin → Viewer má přednost právě otevřený Admin Run a přesný kontext, nikoliv výchozí oficiální Run.

**[ROZHODNUTO]** Viewer vždy používá `Viewer Branch` zvoleného Runu a při běžném otevření ukáže její nejnovější uložený bod.

## 23.8 Osobní navigace

**[ROZHODNUTO]** Hráče, turnaje, Tournament Series, země, sezony, stránky a další podporované objekty lze označit hvězdičkou jako osobní oblíbené.

**[ROZHODNUTO]** Jeden globální panel `Oblíbené` je dostupný ve Vieweru i Adminu a seskupuje položky podle Runů. **[ZPŘESNĚNÍ PRE-ALPHA v81]** Admin hvězdičky navíc slouží sledování podle 27.23; samotné sledování nemění sportovní výpočet ani nezastavuje simulaci. Volitelné propojené stop rule mění pouze ovládání úlohy. Viewer nadále není součástí první pre-alpha.

**[ROZHODNUTO]** Viewer i Admin automaticky vedou osobní seznam `Nedávno navštívené`. Lze z něj znovu otevřít nedávné objekty a jeho historii lze vymazat.

**[ROZHODNUTO V PRINCIPU]** Vlastní kombinaci filtrů a řazení v tabulce nebo seznamu lze uložit pod vlastním názvem jako znovupoužitelný `Saved View`.

**[ROZHODNUTO]** Saved View lze skrýt a později znovu zobrazit ve správci uložených pohledů.

**[ROZHODNUTO]** Pokud Saved View v některém Runu nelze použít kvůli chybějícím polím nebo jinému nekompatibilnímu datovému modelu, skryje se z rychlé nabídky, ale ve správci zůstane dohledatelný s vysvětlením.

**[PROZATÍMNÍ]** Saved Views jsou zatím pouze globální napříč Runy; samostatný Run-only scope se nyní neplánuje.

**[ODLOŽENO]** Přesný počet a řazení nedávných položek, organizace oblíbených do vlastních skupin, ostatní výchozí klávesové zkratky a další správa Saved Views.

## 23.9 Scores a Match Replay

**[ROZHODNUTO PRO PRVNÍ VERZI]** Viewer obsahuje samostatný základní veřejný web `Scores` ve stylu sportovní výsledkové služby. Zobrazuje seznam veřejných simulovaných zápasů, výsledky, podporované veřejné statistiky a vstup do `Match Replay`. Kurzy a skutečné průběžné live zveřejňování ještě nejsou součástí tohoto základu.

**[ROZHODNUTO PRO PRVNÍ VERZI]** Dokončený uložený zápas lze v read-only `Match Replay` postupně přehrát rally po rally z jeho autoritativního logu a uložených Post-Rally State Snapshotů. Replay nic znovu nesimuluje, nelosuje, nevolá současný RNG/model ani nemění; pouze časově přehrává původní skóre, sportovní příčiny, délky, veřejně přípustné stavy a zdravotní či časové události. Stejný uložený zápas proto zůstává totožný i po pozdější změně Match Enginu. Viewer ukazuje pouze veřejné sportovní informace, zatímco Admin může zobrazit interní průběh a skryté detaily, které už autoritativní zápas skutečně obsahuje; integritu ověřuje uložený `match_log_hash`.

**[CÍLOVÝ ROZSAH VIEWERU, MIMO PRVNÍ PRE-ALPHU]** `Scores` pokrývá celý skutečně simulovaný veřejný rozsah. Tím se nezavádí další simulované soutěže. FAX konkrétní rozsah viz [FAX Master](FAX_MASTER_VISION.md), §23.9.

**[ODLOŽENO]** Přesný layout Scores, chronologické řazení, filtry, štítky soutěží, úplný katalog veřejných statistik, pokročilé replay ovládání, URL struktura, vizuální styl a případný pozdější live režim. Základní pre-alpha Replay však již musí zpřístupnit uloženou časovou osu, krokování dopředu/dozadu, skóre, události a zaznamenané fyzické i mentální stavy. Kurtové a úderové animace patří do velmi vzdálené budoucnosti. Detailní návrh stránky byl výslovně zastaven, aby se nejprve řešila důležitější funkčnost první verze.

---

# 24. Export, import a přenositelnost

## 24.1 Úplný export Runu

**[ROZHODNUTO]** Run lze exportovat jako kompletní přenositelný balíček.

**[ROZHODNUTO v89 – PRVNÍ PRE-ALPHA]** Export Runu nabízí všechny tři níže uvedené rozsahy. Termín pro pokročilý výběrový Save samostatně určuje 31.41.

1. `Úplný archiv` – celý Run se všemi aktivními i archivovanými branchemi, historií, checkpointy, nastavením a daty,
2. `Vlastní export` – výslovný výběr branchí, checkpointů, hloubky historie a dalších podporovaných datových částí,
3. `Kompaktní snapshot` – pouze aktuální uložený stav jedné vybrané branche bez její staré technické historie.

Úplný export obsahuje všechno:

- veškerý skutečný World, Category, Series a Calendar obsah Runu, jeho Package provenance a zachované unresolved reference,
- informace o případném použití Setup Package; export Runu však není závislý na dostupnosti původních externích zdrojů,
- všech sezon nastaveného rozsahu Runu,
- všechny aktivní i archivované branche,
- checkpointy,
- hráče,
- turnaje, losy a zápasy,
- rankingy, statistiky a historii,
- metadata a nastavení.

Export slouží pro:

- zálohu,
- přenos na jiný počítač,
- sdílení,
- další úpravu,
- vložení vlastního lokálního Runu do GitHubu jako vestavěného read-only Runu.

**[ROZHODNUTO]** U vlastního exportu engine automaticky zahrne společnou minulost a všechny povinné závislosti vybraných branchí. Nevalidní nebo neúplnou kombinaci nedovolí vytvořit. Před potvrzením ukáže přesný obsah, vynechané části a odhad výsledné velikosti.

**[ROZHODNUTO]** Recovery Drafty, cache, rozpracované dočasné výpočty a jiné regenerovatelné technické soubory se do žádného exportu Runu nezahrnují.

**[OTEVŘENO]** Přesný formát archivu, komprese, velikost, verzování schématu a případné použití Git LFS.

**[ROZHODNUTO]** Export vždy používá pouze poslední uložený stav. Pokud existují neuložené změny, engine nabídne jejich uložení nebo zrušení exportu.

## 24.2 Import Runu

**[ROZHODNUTO V PRINCIPU]** Exportovaný Run lze znovu importovat a obnovit se všemi daty.

**[ROZHODNUTO]** Import celého Runu nejdříve provede validaci a zobrazí preview obsahu, varování a chyby. Skutečný zápis proběhne až po potvrzení.

**[ROZHODNUTO]** Při konfliktu názvu engine upozorní, navrhne nový jedinečný název a dovolí ho upravit. Import nelze dokončit s neplatným konfliktním názvem.

**[ROZHODNUTO]** Run ze starší podporované verze schématu se nejdříve validuje a migruje jako bezpečná nová lokální kopie. Původní importovaný soubor zůstává beze změny. Před dokončením engine ukáže převáděné části, změny významu, varování a případné již nepodporované funkce.

**[ROZHODNUTO PRO PRE-ALPHA, 30. 9. 2026]** Aktualizovaná aplikace musí umět otevřít podporované Runy vytvořené starším pre-alpha vydáním. Při prvním otevření po změně schématu vytvoří bezpečnou zálohu a provede potřebnou migraci na kopii, validuje výsledek a teprve pak ji zpřístupní. Při selhání původní Run zůstane použitelný; žádná migrace nesmí potichu přepsat odehrané výsledky, historii nebo tehdy účinná pravidla. Migrace se nespouští bez potřeby při každém startu. Přesná technická matice podporovaných starých formátů, verze schématu a testy zůstávají `PAQ-013/028/134`; produktový požadavek na průběžnou kompatibilitu mezi podporovanými pre-alpha vydáními je rozhodnutý.

**[ROZHODNUTO]** Soubor vytvořený novější nepodporovanou verzí se nenačte částečně ani se tiše nepřevede směrem dolů. Import se bezpečně zastaví a přesně oznámí minimální potřebnou verzi enginu. Neznámá data se nikdy potichu nezahodí.

**[ROZHODNUTO PRO PRE-ALPHA v73]** Při importu stejného `run_id` jako existující lokální Run nabídne engine read-only přehled rozdílů a dvě možnosti:

- importovat jako nezávislou kopii s novým `run_id` a jedinečným názvem,
- výslovně obnovit existující Run z importu.

Před obnovením se bezpečně zazálohuje celý současný Run, ukáže rozsah a rozdíly a vyžádá potvrzení. Současný stav tak zůstane obnovitelný; validace/migrace nesmí při selhání zničit původní Run. Rozdílně rozvětvené historie se automaticky neslučují. Import jako další branch je pouze dřívější budoucí směr, nikoliv další povinná třetí volba pre-alpha. Přesná technika ID remappingu, zálohy a obnovy zůstává k implementaci podle těchto invariantů.

**[ODLOŽENO]** Konečné řešení všech konfliktů interních ID, přesné rozpoznání společného předka a definitivní UX obnovy stejného Runu.

## 24.3 Obecný princip přenositelnosti

**[ROZHODNUTO V PRINCIPU]** Prakticky všechny důležité části enginu půjde vhodným způsobem exportovat a importovat: Runy, World Packages, Category Packages, Series Packages, Calendar Packages, Setup Packages, hráče, turnaje, nastavení, historii a další data.

**[ROZHODNUTO]** Package import smí zachovat unresolved reference a neúplný scope podle kapitoly 4.8. Neúplnost sama nezakazuje import; preview musí odlišit `Not included`, `Unresolved` a skutečně `Invalid` data a červeně zablokovat jen operaci, která nevalidní či chybějící vstup potřebuje.

**[ROZHODNUTO]** Každý import nejprve projde validací a preview.

**[ROZHODNUTO]** Obecné tabulkové importy používají vysvětlující a opravitelné staging preview z kapitoly 5.4: žádná data se před potvrzením nezmění, hard errors jsou přesně lokalizované a vysvětlené a částečný import je možný pouze pro prokazatelně nezávislé platné řádky.

**[ROZHODNUTO]** Vestavěná GitHub data nelze importem přepsat. Import může vytvořit novou lokální kopii.

**[ROZHODNUTO][ENGINE INVARIANT]** Přenesený Package si zachovává svůj stabilní `package_id` a číslo verze také na jiném počítači. Běžné uložení, duplikace, obnovení starší verze, archivace a další lifecycle pravidla se řídí kapitolou 4.11.

**[ROZHODNUTO]** Opakovaný import přesně stejného Package a verze nevytváří duplicity. Nezměněná data jsou `Already imported` a nic se nezapíše; lokálně změněná data se nejprve porovnají a řeší bezpečnou výslovnou volbou.

**[ROZHODNUTO]** Package update lze přijmout pouze pro vybranou datově platnou část. Preview znovu validuje její závislosti, ukáže všechny proveditelné možnosti chybějícího navazujícího obsahu a nikdy jej samo skrytě nepřidá.

**[ROZHODNUTO][ENGINE INVARIANT]** Package export vytvoří jeden soubor s přesně uživatelem vybraným rozsahem. Vynechané závislosti se označí a jejich reference se zachovají, ale engine do souboru nic automaticky nepřibalí. Pokud uživatel výslovně vybere více Package payloadů nebo Setup, mohou být součástí téhož zvoleného exportního souboru.

**[ODLOŽENO]** Přesné přípony a vnitřní formáty souborů, komprese, schema migration, nejjemnější podporovaná granularita a ID kontrakty dílčích exportů mimo výše rozhodnutý Package/Run model. Základ tří rozsahů exportu Runu, bezpečný kontrakt kompatibility verzí, identita Package i přesný uživatelsky vybraný Package scope jsou rozhodnuté.

---

# 25. Audit, bezpečné mutace a validace

## 25.1 Audit

**[ROZHODNUTO][ENGINE INVARIANT]** Admin uchovává samostatný `Audit Log`: dohledatelnou historii potvrzených ručních a systémových změn dat, důležitých operací a jejich původu. Audit Log odpovídá na otázku „co změnilo data a odkud změna přišla“; není totožný s historií událostí fiktivního světa, Task Centerem ani seznamem nepřečtených upozornění.

Pokud by audit zabíral příliš mnoho prostoru, může se bezztrátově komprimovat nebo na výslovnou akci uživatele archivovat či vyčistit podle obecných pravidel úložiště. Nic se nesmí potichu odstranit. **[ODLOŽENO]** Přesný retenční model se dořeší podle reálné velikosti dat.

**[ROZHODNUTO PRO LOSY]**

- každá potvrzená ruční změna losu se interně zaznamená,
- důvod nebo poznámka jsou volitelné,
- jednotlivé pohyby pouze uvnitř nepotvrzeného preview se samostatně auditovat nemusí,
- výchozí obrazovka ukazuje současný los,
- samostatná historie umožní dohledat a porovnat předchozí stav.

Zatím se historie uchovává co nejúplněji. Pokud by v reálném provozu zabírala příliš mnoho místa, může se později bezztrátově optimalizovat nebo uživatelsky řízeně archivovat a čistit; engine ji nesmí sám potichu omezit nebo částečně odstranit.

**[ROZHODNUTO V PRINCIPU]** Relevantní datové objekty a důležité změny nesou informaci o svém původu. Admin ji může zobrazit a filtrovat, například jako:

- vestavěné (`Built-in`),
- vytvořené simulací (`Generated/Simulated`),
- importované (`Imported`),
- ručně vytvořené nebo upravené (`Manual`),
- přegenerované (`Regenerated`).

Jde o sjednocení dříve implicitně řešeného auditu, importů, simulace a ručních zásahů do jednoho dohledatelného mechanismu.

**[ODLOŽENO]** Konečné názvy a úplná taxonomie původu, kombinace více zdrojů a přesné dědění provenance při kopírování, importu, větvení a regeneraci.

## 25.2 Bezpečné změny

**[CÍLOVÁ FUNKCE]** Nebezpečné operace musí mít preview, jasný rozsah a výslovné potvrzení.

Patří sem zejména:

- změna minulosti,
- smazání budoucnosti branche,
- velká regenerace hráčů,
- import dat,
- přepsání kalendáře,
- změna `Viewer Branch`.

Neúspěšná operace nesmí zanechat poloviční nebo skrytě nekonzistentní stav.

**[ROZHODNUTO][ENGINE INVARIANT]** Obecný Admin override z kapitoly 2.3 může přepsat sportovní policy, hráčskou AI i běžné automatické rozhodnutí, ale nemůže obejít referenční a logickou integritu. Všechny vzájemně závislé změny se nejprve zobrazí v jednom impact preview a potvrdí jako atomický `Manual Override`; buď se uloží celý konzistentní celek, nebo nic. Zásah vždy zachová Run/branch/time provenance a Audit Log.

**[ROZHODNUTO][ENGINE INVARIANT]** Při importním, aktualizačním nebo identitním konfliktu engine nikdy tajně nevybere jednu stranu. Nabídne všechny právě proveditelné logické a datově bezpečné možnosti a u každé ukáže její dopad; neproveditelnou možnost přesně vysvětlí. Toto pravidlo neznamená, že každý konflikt musí mít stejnou nabídku ani že už jsou rozhodnuté názvy tlačítek a detailní UI.

## 25.3 Úložiště

**[ROZHODNUTO][ENGINE INVARIANT]** Engine nemá umělé kvóty ani pevný limit velikosti Runu, branche, počtu obnovitelných verzí nebo historie. Limitem je skutečně dostupné úložiště počítače. Žádná data se kvůli internímu prahu automaticky nemažou.

**[ROZHODNUTO V PRINCIPU]** Historie, společná minulost branchí a obnovitelné verze se ukládají prostorově úsporně pomocí rozdílových dat, deduplikace a bezztrátové komprese. Periodické úplné technické snapshoty mohou zrychlit načítání, ale nesmějí bezdůvodně duplikovat celý Run po každém Save. Přesná architektura se zvolí podle skutečných měření.

**[ROZHODNUTO]** Admin ukazuje fyzicky zabrané místo minimálně pro celý engine, každý Run, každou branch a významné datové oblasti. U branche oddělí:

- její vlastní unikátní data,
- data sdílená se společnou minulostí nebo jinými branchemi,
- odhad prostoru, který by skutečně uvolnilo její odstranění.

Součet zobrazovaných velikostí nesmí společná deduplikovaná data mylně započítat několikrát.

**[ROZHODNUTO]** Při spuštění engine i v centrálním přehledu úložiště neblokujícím oranžovým vykřičníkem upozorní, že celková spotřeba je vysoká nebo počítači zbývá málo volného prostoru. Nabídne konkrétní bezpečné možnosti, například bezztrátovou optimalizaci, export či archivaci, odstranění zvolených nepotřebných branchí nebo uživatelsky potvrzené promazání vybraných starých běžných verzí, a předem odhadne uvolněné místo.

**[ROZHODNUTO]** Named checkpoints, body vzniku branchí a jiné chráněné stavy se nikdy neodstraní jako vedlejší efekt obecného čištění. Každé ztrátové odstranění vyžaduje výslovný výběr a potvrzení uživatele; automaticky smí proběhnout pouze bezztrátová optimalizace.

**[ROZHODNUTO]** Před uložením, simulací, importem, exportem nebo jinou prostorově náročnou operací engine odhadne potřebné dočasné i trvalé místo včetně rezervy pro atomické dokončení či bezpečný návrat. Pokud prostor skutečně nestačí, zablokuje jen tuto konkrétní operaci a ukáže například potřebnou a volnou kapacitu. Pokud je místa málo, ale pro bezpečné dokončení stále stačí, pouze varuje a dovolí pokračovat.

**[ODLOŽENO]** Číselné hranice varování, přesnost odhadu velikosti a času, konkrétní kompresní a deduplikační algoritmy, interval technických snapshotů a kalibrace dočasné rezervy. Nyní neznáme reálnou spotřebu ani rychlost budoucího detailního enginu; tyto hodnoty se proto budou upravovat podle měření fungujících verzí, nikoliv hádat napevno předem.

## 25.4 Automatická validita Runu

**[ROZHODNUTO]** Každý Run má automaticky vypočítaný souhrnný stav:

- `Valid` – lze normálně pokračovat a simulovat,
- `Warnings` – obsahuje nejméně jedno oranžové neblokující varování; simulovat lze, případně po upozornění,
- `Errors` – obsahuje nejméně jeden červený kritický problém, ale jeho skutečný dopad se posuzuje podle dotčených objektů a požadované operace.

**[ROZHODNUTO]** Validita se přepočítá po každé změně, importu a obnovení verze a znovu bezprostředně před spuštěním simulace. Uživatel ji nemůže ručně nastavit.

**[ROZHODNUTO][ENGINE INVARIANT]** Blokování simulace je operation-scoped. Chyba zablokuje operaci, která potřebuje nevalidní objekt nebo na něm závisí; nesmí automaticky zablokovat všechny ostatní nezávislé a validní části Runu. Souhrnný stav `Errors` je tedy upozorněním na existenci blokující chyby někde v Runu, nikoliv povinným globálním zákazem veškeré simulace.

**[ROZHODNUTO]** Úplně prázdný Run bez Packages a bez vytvořených sportovních objektů může být platným `Working` stavem bez chyby, i když v něm zatím není žádná spustitelná sportovní simulace. `Valid` zde znamená, že přítomná data nejsou neplatná; neznamená, že jsou automaticky splněné prerequisites každého možného rozsahu.

Příklad: neúplný budoucí sezonní kalendář může blokovat simulaci celé sezony, ale ne samostatný validní testovací zápas dvou již vytvořených hráčů. Před každou akcí Admin ukáže konkrétní blokující chyby právě zvoleného rozsahu a oddělí je od nesouvisejících warnings/errors jinde v Runu.

Další příklad: neúplná bodová tabulka Ranked Edition zablokuje její oznámení, zveřejnění hráčům, entry proces a simulaci, ale Edition může zůstat uložená jako interní Draft a jiné turnaje nejsou dotčené. Chybějící či částečné prize money v první verzi nejsou validační chybou; pouze vytvářejí `Unknown` výplaty a `Incomplete / Unknown` celkový prize pool.

**[ODLOŽENO]** Úplná dependency matice objektů a simulačních rozsahů, pravidla propagace závažnosti a přesný UX lokálních i souhrnných validací.

## 25.5 Osobní Admin poznámky

**[ZPŘESNĚNÍ PRE-ALPHA v81]** Jednoduché poznámky a explicitní zahrnutí do podkladů pro vývojovou AI popisuje 27.23. Herní AI je nepoužívá; zachovávají se níže určený scope, historie a statusy.

**[ROZHODNUTO]** Admin umožňuje připojit čistě osobní poznámku prakticky ke kterémukoliv podporovanému objektu, například k:

- celému Runu,
- konkrétní branchi nebo checkpointu,
- sezoně nebo weeku,
- hráči,
- Tournament Series nebo Tournament Edition,
- zápasu,
- jinému konkrétnímu objektu enginu.

Poznámka může mít vlastní text, barvu a symbol, včetně vlastního vykřičníku vizuálně odlišného od automatických stavů. Je viditelná pouze v Adminu a sama o sobě nemění stav `Valid / Warnings / Errors` ani neblokuje simulaci. Vyhrazený oranžový a červený vykřičník z kapitoly 25.6 nesmí osobní poznámka napodobovat tak, aby vypadala jako systémové varování nebo kritický problém.

**[ROZHODNUTO]** Runové poznámky zůstávají společné napříč branchemi. Poznámky specifické pro zdrojovou branch se při vytvoření nové branche zkopírují jako snapshot a potom se v obou branchích vyvíjejí nezávisle.

**[ROZHODNUTO]** Poznámka může být `Active` nebo `Resolved`. Vyřešené poznámky se standardně skryjí, ale zůstanou dohledatelné filtrem společně se svou historií úprav.

**[ODLOŽENO]** Připomenutí poznámky při dosažení konkrétního weeku a případné automatické pozastavení simulace bylo přeskočeno.

## 25.5.1 Hromadné editace, duplikace a šablony (v71)

**[ROZHODNUTO PRO PRE-ALPHA]** Admin podporuje hromadné úpravy společných podporovaných polí hráčů a turnajů s preview, validací jednotlivých objektů a návazností. Blokované změny mají důvod. Admin může opravit zadání, zrušit akci nebo výslovně potvrdit nezávislou validní podmnožinu; nic se potichu nepřeskočí. Závislé změny tvoří atomický celek. Minulá historie se nepřepisuje běžnou editací; přesný katalog polí a UI se doladí testováním.

**[ROZHODNUTO PRO PRE-ALPHA]** Duplikace hráče/turnaje vytváří nový objekt s novou identitou z vybraných profilových údajů/nastavení. Preview ukáže přenos a chybějící vstupy. Nepřenáší automaticky odehrané zápasy, výsledky ani kariérní historii. Technické odlišení nové Series a nové Edition zachová existující model; další ročník stále může patřit stejné Series.

**[ROZHODNUTO PRO PRE-ALPHA]** Vlastní opakovaně použitelná turnajová šablona uchová podporované nastavení formátu, nasazování a oken. Nový turnaj získá vlastní editovatelnou kopii; pozdější změna šablony jej automaticky nepřepíše. Konkrétní účastníci, výsledky a historie nejsou součástí tohoto základního nastavení. Šablona nezavádí bez dalšího rozhodnutí nový šestý Package typ.

## 25.6 World Event Log a Notification Center

**[ROZHODNUTO][ENGINE INVARIANT]** Engine rozlišuje čtyři samostatné vrstvy, které se nesmějí vydávat jedna za druhou:

| Vrstva | Hlavní otázka | Typický obsah |
|---|---|---|
| `World Event Log` | Co se stalo ve fiktivním světě? | zápasy a turnaje, změny rankingu, zranění a návraty, retirement, změna reprezentované země, vznik hráče nebo významná změna pravidel světa |
| `Audit Log` | Co změnilo data a odkud změna přišla? | potvrzené ruční editace, importy, regenerace, systémové mutace a provenance |
| `Task Center` | Co engine právě počítá nebo dokončil? | simulace, Forecasty, importy, exporty a validace se stavem, průběhem a výsledkem |
| `Notification Center` | Čemu má Admin věnovat pozornost? | vybraná upozornění odkazující na příslušnou světovou událost, auditní záznam, úlohu nebo validaci |

**[ROZHODNUTO]** `World Event Log` je trvalá chronologická historie skutečností dané časové linie, nikoliv dočasná schránka upozornění. Umožní dohledat, jak a proč vznikl současný stav hráče, rankingu, turnaje, země nebo jiné části světa. Záznam odkazuje na související objekty a podporovaný časový bod; pokud jde o uložený validní bod historie, používá obecné read-only preview, porovnání, obnovu a vytvoření branche z kapitoly 7.

**[ROZHODNUTO]** `Notification Center` je pouze vrstva pozornosti nad zdrojovými záznamy. Označení upozornění jako přečtené, jeho skrytí nebo odstranění ze schránky nikdy nesmaže původní World Event, auditní záznam, výsledek úlohy ani validační problém.

**[ROZHODNUTO]** Upozornění vznikají dvěma způsoby:

1. **automaticky systémem**, například při konfliktu, neplatných datech, ohroženém Future Locku, neúspěšné simulaci nebo rizikové spotřebě úložiště;
2. **podle uživatelských watchlistů**, ve kterých lze sledovat podporovaného hráče, zemi, turnaj, branch nebo jiný objekt a zvolené triggery, například zranění, vstup do Top 10, změnu vedení žebříčku, vygenerování talentu S+ nebo překvapivý výsledek.

**[ROZHODNUTO]** Opakující se související informace a varování se automaticky seskupují do jedné rozbalitelné položky s počtem výskytů. Kritické problémy musí zůstat jednotlivě a výrazně viditelné, aby je souhrn nezakryl.

**[ROZHODNUTO][ENGINE INVARIANT]** Stejný systém závažnosti platí v celém Adminu – v Notification Centeru, formulářích, tabulkách, importech, validacích, Runech, branchích, Packages, Future Locks, úložišti i při simulaci:

| Úroveň | Značení | Dopad |
|---|---|---|
| `Information` | modrá ikona `i` a text | informuje; nic neblokuje a běžící operace pokračuje |
| `Warning` | oranžový vykřičník a text | upozorňuje na riziko nebo doporučenou opravu; operace může pokračovat |
| `Critical` | červený vykřičník a text | označuje chybu, nemožný stav nebo závažný konflikt; zablokuje pouze dotčenou akci, případně běžící simulaci zastaví v nejbližším bezpečném bodě |

**[ROZHODNUTO]** Kritický problém nikdy bezdůvodně nezablokuje celý engine. Ostatní nezávislé Runy, branche a validní operace zůstávají dostupné. U dotčené věci Admin vždy ukáže, co je špatně, proč je to problém a jaké jsou dostupné možnosti nápravy; může mezi nimi být oprava vstupu, vrácení změny, bezpečné zastavení nebo vytvoření nové branche.

**[ROZHODNUTO]** Barva není jediným nositelem významu. Každý stav používá současně odpovídající ikonu a srozumitelný text; najetí nebo kliknutí otevře vysvětlení příčiny, dopadu a možností opravy.

**[ROZHODNUTO]** Notification Center je dostupný přes ikonu zvonku vpravo nahoře na každé Admin stránce. Nabízí scope alespoň `Aktuální branch`, `Celý Run` a `Všechny Runy a Packages`; volby bez smysluplného aktivního kontextu se nezobrazí nebo jsou jasně neaktivní.

**[ROZHODNUTO]** Viewer technická Admin upozornění, Audit Log ani interní validační problémy nezobrazuje. Jeho veřejné zprávy a události smějí vycházet pouze z veřejně známé části World Event Logu platné ve zvoleném historickém čase a nesmějí způsobit future leak.

**[ROZHODNUTO][ENGINE INVARIANT]** Automatická Viewer zpráva je prezentační výstup nad strukturovaným World Eventem, nikoliv pátá autoritativní historie. Úprava, skrytí nebo změna redakční priority zprávy nesmí změnit samotný zápas, ranking, hráčský stav ani zdrojový World Event. Soukromý Admin digest může vedle světových faktů shrnovat také technické úlohy, warnings, critical stavy a Future Locks, ale tento neveřejný obsah se nesmí převést do MSA článku bez samostatného veřejného podkladu.

**[PROZATÍMNÍ, SLABÝ SMĚR]** Každá relevantní událost může mít oddělené `News Importance Score` pro Viewer a Admin. Výpočet může zohlednit prestiž turnaje, překvapivost, význam hráče, změnu rankingu, rekord, rivalitu a další kontext; Admin může zprávu připnout, skrýt nebo její redakční význam upravit. Přesný název, škála, vzorec a automatické prahy nejsou rozhodnuté.

**[ODLOŽENO]** Přesná taxonomie a granularita World Events, pravidla veřejnosti, úplný katalog automatických triggerů, editor watchlistů, možnosti ztišení, seskupovací klíče a časová okna, číselné badge, pořadí a filtry, retenční a storage model, textové šablony, redakční seskupování událostí do příběhů a přesná transformace veřejné události do Viewer zprávy.

---

## 25.6.1 Milníky ve sledování hráčů a zemí — rozhodnutí v85

**[ROZHODNUTO PRO PRE-ALPHA]** Běžné osobní milníky chodí do upozornění u sledovaných hráčů. V kariérní historii se evidují všem bez ohledu na sledování; ztišení nebo vypnutí upozornění nemaže historická fakta. Milníky se zapojují do existujícího systému Sledování/Notification Center, nikoliv druhého souběžného watchlistu. Sledování ani notifikace nemění sportovní rozhodnutí a samy nezastavují simulaci.

**[ROZHODNUTO — UPŘESNĚNÍ SLEDOVÁNÍ ZEMĚ]** Sledování země zahrnuje společné úspěchy země, důležité úspěchy jejích nejlepších hráčů a velmi významné individuální události i u ostatních. Neznamená automatické upozornění na každý osobní milník všech reprezentantů. Nejlepší hráče vybírá engine automaticky a průběžně podle skutečného vývoje; nejde o povinný ruční seznam. Konkrétní kritéria/práhy domácí špičky a významnosti se doladí při testování; návrh vycházet z rankingu a doložených výsledků není novým předepsaným váženým skóre. Samostatné sledování hráče zůstává možné bez ohledu na jeho domácí pořadí.

**[ROZHODNUTO]** Související upozornění se seskupují do přehledné karty s rozkliknutelnými detaily. Například první titul, vstup do TOP 100 a kariérní maximum související s jedním turnajem mohou tvořit jednu kartu. Jednotlivé doložené milníky zůstanou v historii samostatně dohledatelné. Dosavadní deduplikace události odpovídající více sledovacím pravidlům zůstává. Přesné seskupovací klíče/okna, pořadí a významnost jsou implementační/kalibrační detail, ne povinné zastavení nebo nový zdroj RNG.


# 26. Velké samostatné soutěže

**Rozsah celé kapitoly:** jde o obsah a výchozí kalendář **Official Runu**. Engine musí umět tyto soutěžní typy reprezentovat, ale jiný Run nemusí obsahovat žádnou z nich nebo může mít jiné názvy, cykly, formáty a kvalifikace.

Tato kapitola rozlišuje současná rozhodnutí od starších nebo odložených návrhů jednotlivých velkých soutěží.

## 26.1 World Tour Finals

**[ROZHODNUTO – GEN II, #2477]** Zrušení zdrojového turnaje pro nedostatek přihlášek neblokuje přijetí do Finals ani Season Transition, pokud existuje ověřený, výslovně potvrzený Saved doklad `insufficient_applications` pro danou edici, portfolio a týden losu bez odehraných výsledků a zveřejněných bodů. Rozporný nebo chybějící doklad postup zastaví. Místo za vítězství ve zrušeném turnaji získá další způsobilý hráč podle Race. Toto pravidlo nepovoluje automatické zrušení ani zmenšení samotných Finals. Například při zrušení šampionátu s přímým vstupem připadne jeho místo dalšímu způsobilému hráči Race.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA]** Admin pro každý ročník sestaví běžnou Tournament Edition s vlastní konfigurovanou kapacitou, kalendářem, přihlašovacími týdny/uzávěrkami a formátem. Engine nevnucuje pevnou osmičku ani konkrétní skupiny či pavouk. Rozhodnutá sezonní kvalifikace přes Race a přímé vstupy ústí rovnou do vlastního turnaje Finals; samostatný kvalifikační pavouk před Finals se nehraje. Volba soutěžního formátu se řídí podporovanými pravidly turnajů, nesmí se domýšlet nerozhodnutá mechanika.

**[ROZHODNUTO]** Každá sezonní konfigurace Finals určí počet nejlepších bodovaných výsledků započítávaných do `World Tour Finals Race` a výběr způsobilých turnajových kategorií. Výsledky patří do dané sezony a zachovávají skutečně přidělené rankingové body. Finals samotné nemohou zpětně měnit pořadí, podle něhož byl sestaven jejich ročník. Jiný Run nebo jiná sezona mohou mít vlastní konfigurovaný rozsah; změny nepřepisují starší sezonní snapshoty.

**[ROZHODNUTO]** Admin v nastavení sezony určí **poslední publikovaný World Tour ranking před Finals** jako časovou hranici Race pro daný ročník. Po jeho publikaci vznikne pevný dohledatelný snapshot World Tour Finals Race z do té doby způsobilých dokončených a bodovaných výsledků; tento snapshot určuje účast, pořadí náhradníků i nasazení. Zvolený World Tour ranking vymezuje rozhodný okamžik, ale nenahrazuje samostatné sezonní pořadí Race běžným Official Ranking pořadím. Další týdenní ranking ani pozdější výsledky už automaticky nemění potvrzenou účast či los tohoto ročníku. Přihlášky, turnajové locky a jejich korekce zůstávají v běžném Tournament Edition workflow; nevzniká paralelní autorita.

**[ROZHODNUTO]** Admin u sezonní Finals konfigurace vybere vítězství konkrétních turnajů či pravidla jejich výběru, která dávají přímý vstup; Diamond nebo World Championship jsou příklady, ne povinný univerzální seznam. Konfigurace předem kontroluje, že počet **možných odlišných přímých vstupů** je striktně menší než kapacita Finals, aby vždy zbývalo alespoň jedno místo z Race. Jeden hráč může získat jen jeden přímý vstup, i když vyhraje více vybraných turnajů; další vstup nepřechází na finalistu ani jiného hráče. Zbylá místa se plní v pořadí Race. Přímý vstup nezlepšuje nasazení: všichni účastníci se nasazují výhradně podle finálního World Tour Finals Race pořadí.

**[ROZHODNUTO]** Race řadí hráče nejdříve podle součtu započtených nejlepších výsledků. Při shodě porovnává postupně nejvyšší jednotlivý bodový výsledek, druhý nejvyšší a další; teprve při úplné shodě rozhodne jednou uložený deterministicky reprodukovatelný los/tie-break token. Žádné pořadí z předchozí sezony ani běžný Official Ranking nepřidává další výhodu. Každý hráč může vidět své pořadí v Race a relevantní veřejné průběžné pořadí ostatních; v první pre-alpha jsou tyto informace dostupné v Adminu, budoucí Viewer respektuje svou historickou hranici bez future leaku.

**[ROZHODNUTO]** Kvalifikovaný hráč má účast ve Finals povinnou; odstoupení vyžaduje jasně uvedený důvod. Tím se zde nezavádí nový automatický trest ani definitivní katalog omluv. Uvolněné místo po kvalifikovaném účastníkovi, včetně držitele přímého vstupu, se nabídne dalšímu způsobilému dostupnému hráči podle uloženého Race pořadí. Náhradník účast před přijetím povinnou nemá a nabídku může odmítnout bez sankce; následuje další čekající v Race. Přijetím se stane potvrzeným účastníkem a další odstoupení podléhá běžným pravidlům. Každý hráč vidí své pořadí Race, avšak samostatné předběžné oznamování a počet formálně vedených rezerv dosud nejsou rozhodnuty.

**[ROZHODNUTO]** Engine automaticky připraví účastníky i los podle schválené konfigurace stejně jako u ostatních turnajů. Admin může účast, náhradníky, nasazení a los výslovně ručně upravit; nestandardní zásah musí být viditelný, auditovaný a kontrolovaný proti kapacitě, uzávěrkám, návaznostem a odehraným výsledkům. Konkrétní bezpečná oprava se řídí obecnými historickými/branch pravidly; nelze tiše přepsat uzamčenou nebo odehranou historii.

**[ROZHODNUTO v68]** Finals používají obecné `Skupiny` / `Skupiny + pavouk` / `Pavouk` podle 15.14 a příslušných pravidel formátu. Race určuje vstupní nasazení; navazující pavouk po skupinách se sestavuje z dosaženého skupinového pořadí a předem stanoveného křížení, nikoliv novým přenasazením podle Race.

**[ROZHODNUTO v68]** Finals přidělují body do Official Rankingu podle vlastní nakonfigurované bodové tabulky. U hybridního turnaje mohou mít jednotlivé fáze vlastní bodové tabulky, například odměny za skupinové výhry a následně odměnu za výsledek v pavouku. Výsledkem je jeden turnajový rankingový výsledek složený podle explicitních pravidel Edition, ne několik samostatných turnajů v Best N. Skupinové tabulkové body z 15.14 se nesmějí automaticky vydávat za Official Ranking body. Konkrétní částky/hodnoty tabulek a detailní kombinace mimořádných výsledků nejsou tím stanovené; nesmí dojít k nechtěnému dvojímu započtení téže odměny. Body z Finals zpětně nemění uzavřený Race snapshot použitý pro účast a nasazení daného ročníku.

> FAX pravidla a obsah viz [FAX Master](FAX_MASTER_VISION.md), §26.1. Parametry konkrétního FAX ročníku nejsou univerzálním limitem enginu. Dosud otevřené obecné formátové detaily §15.14, sankční důsledky a předběžný rezervační workflow zůstávají odložené.

## 26.2 Individual World Championship

> FAX-specific nastavení: [FAX Master](FAX_MASTER_VISION.md), §26.2. Původní číslo zachováno pro dohledatelnost.

## 26.3 Team World Championship

> FAX pravidla a obsah viz [FAX Master](FAX_MASTER_VISION.md), §26.3.

**[ROZHODNUTO][ENGINE INVARIANT]** Každá týmová Tournament Edition má konfigurovatelný atribut `roster_capacity`, který lze zdědit z vyšší úrovně nebo pro danou Edition přepsat. Engine neurčuje jednu univerzální kapacitu pro všechny týmové soutěže; konkrétní validace se musí řídit formátem dané soutěže.

**[ROZHODNUTO][ENGINE INVARIANT]** Každá týmová Tournament Edition má také `roster_lock_week`. Výchozí hodnotou je poslední dokončený week před začátkem šampionátu, ale konkrétní Edition ji může změnit. Rankingový snapshot je navázán právě na tento lock a musí být v Adminu dohledatelný.

> FAX pravidla a obsah viz [FAX Master](FAX_MASTER_VISION.md), §26.3.

**[ROZHODNUTO]** Technické W/O na chybějící týmové pozici zůstává pro individuální statistiky neodehraným zápasem: nevytváří hráčskou výhru, prohru, H2H ani délku zápasu.

> FAX pravidla a obsah viz [FAX Master](FAX_MASTER_VISION.md), §26.3.

## 26.4 Kontinentální mistrovství

> FAX pravidla a obsah viz [FAX Master](FAX_MASTER_VISION.md), §26.4.

**[ROZHODNUTO][ENGINE INVARIANT]** Engine těmto soutěžím nevynucuje jeden globální roční či víceletý cyklus. Periodicita, konkrétní sezony a weeky jsou konfigurací Tournament Series/Editions daného Runu a mohou se v historii změnit stejně jako u ostatních turnajů.

> FAX pravidla a obsah viz [FAX Master](FAX_MASTER_VISION.md), §26.4.

## 26.5 Národní mistrovství

> FAX-specific nastavení: [FAX Master](FAX_MASTER_VISION.md), §26.5. Původní číslo zachováno pro dohledatelnost.

## 26.6 IFSL a ligový squash

> FAX pravidla a obsah viz [FAX Master](FAX_MASTER_VISION.md), §26.6.

## 26.7 Olympijské hry

> FAX-specific nastavení: [FAX Master](FAX_MASTER_VISION.md), §26.7. Původní číslo zachováno pro dohledatelnost.

---

# 27. Design a UX

**[PROZATÍMNÍ, SILNÁ PREFERENCE]** Vzhled má být prémiový, praktický sports-manager/sports-data styl.

- vysoká čitelnost,
- jasná hierarchie,
- žádné překrývající se panely,
- přehledné tabulky optimalizované pro desktop,
- nejprve srozumitelný souhrn, technické detaily až níže,
- výrazné rozlišení Vieweru a Adminu,
- jasné oddělení preview od skutečné mutace,
- žádný zbytečně přehnaný neonový nebo sci-fi vzhled.

**[ROZHODNUTO]** Aplikace nemá samostatnou landing page s velkými kartami `Viewer / MSA Website` a `Admin / Engine`. Běžnou úvodní stránkou je neutrální `Squash Engine Home` s globálními vstupy `Runs / Packages / Test Lab` podle v75; nejde o volbu módu. Viewer je pozdější cílové rozhraní a lze jej otevřít až nad konkrétně zvoleným Runem.

## 27.1 Jazyk

**[ROZHODNUTO]** Rozhraní podporuje pouze češtinu a angličtinu. Jeden globální přepínač jazyka platí současně pro Viewer i Admin.

**[ROZHODNUTO]** Překládají se systémové a uživatelské prvky rozhraní. Uživatelské a historické vlastní názvy, například jména hráčů, vlastní názvy turnajů, názvy branchí a osobní poznámky, se automaticky nepřekládají.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA, 30. 9. 2026]** Čeština i angličtina jsou skutečně dostupné už v prvním lokálním vydání, včetně základního Adminu, globálního Test Labu, potvrzovacích dialogů, validací a chybových hlášení. Jediný globální přepínač si pamatuje volbu. Nepřekládané uživatelské názvy a lokalizovaná jména zemí se řídí předchozím odstavcem.

**[ROZHODNUTO]** Země mohou mít český i anglický lokalizovaný název pod stejným stabilním ID nebo kódem. Pokud překlad v jednom jazyce chybí, použije se dostupný název jako fallback.

## 27.2 Jednotky a měny

**[ROZHODNUTO]** Engine používá pouze metrické jednotky: výška v centimetrech a hmotnost v kilogramech. Přepínání na stopy, palce ani libry se v současném rozsahu nedělá.

**[ROZHODNUTO]** Reporting currency je globální uživatelská zobrazovací volba. Datová pravidla původních měn a historických přepočtů popisuje kapitola 19.

## 27.3 Vzhled a přístupnost

**[ROZHODNUTO PRO PRE-ALPHA v75; NAHRAZUJE STARŠÍ ADMIN POŽADAVEK]** Admin používá jeden tmavý motiv bez přepínače `Light / Dark / System`. Konkrétní paleta zůstává k vizuálnímu návrhu. Budoucí veřejné Viewer weby mohou mít vlastní identitu; jejich vzhled tím není rozhodnutý.

**[ROZHODNUTO]** Viewer a Admin zůstanou jasně rozlišitelné akcentní barvou a viditelným textovým označením aktivního módu.

**[ROZHODNUTO]** Důležitý stav se nesmí sdělovat pouze barvou. Warning, Error, osobní Admin poznámka a stav simulace používají kromě barvy také ikonu, text nebo jiný jednoznačný znak.

**[ROZHODNUTO]** Automatické stavy používají napříč celým Adminem stejnou sémantiku z kapitoly 25.6: modré `i` informuje, oranžový vykřičník varuje bez blokování a červený vykřičník blokuje nebo bezpečně zastaví pouze dotčenou operaci.

## 27.4 Podporovaná zařízení

**[ROZHODNUTO PRO SOUČASNOU VERZI]** Squash Engine se navrhuje jako desktopová aplikace. Mobilní ani plnohodnotné responzivní zobrazení se nyní neřeší; může být přidáno až v budoucí verzi.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA]** Povinným prostředím je lokální běh na uživatelově Windows počítači; veřejný hosting a mobilní provoz nejsou součástí akceptace. Konkrétní klávesnicový a další accessibility kontrakt zůstává otevřenou částí `PAQ-126`.

## 27.5 Hromadný výběr v Adminu

**[ROZHODNUTO]** Vhodné Admin tabulky a seznamy používají checkboxy pro výběr více položek, například hráčů, turnajů, Tournament Editions, zemí, Runů nebo branchí.

**[ROZHODNUTO]** Nabídnou se pouze hromadné akce platné pro všechny právě vybrané objekty. Před skutečným provedením se zobrazí preview dopadů, validace a potvrzení.

**[ROZHODNUTO]** Celá potvrzená hromadná operace zůstává až do uložení jedním společným krokem v `Undo`.

## 27.6 Globální horní lišta

**[ROZHODNUTO]** Hlavní Runové kontextové ovladače jsou vpravo nahoře a zůstávají dostupné na každé stránce s aktivním Runem. Jejich základní pořadí je:

- ve Vieweru: `Run → Čas (sezona/week) → Viewer/Admin`,
- v Adminu první pre-alpha: `Run → Branch → Čas (sezona/week)`; `Viewer/Admin` se nezobrazuje, protože povinným rozhraním je pouze Admin,
- v pozdějším Adminu s dokončeným Viewerem zůstává cílový kontext `Run → Branch → Čas (sezona/week) → Viewer/Admin`.

Globální vyhledávání a dříve rozhodnutá zkratka `Ctrl+K` zůstávají součástí globálního aplikačního rámce; jejich přesné umístění vůči uvedené kontextové skupině se doladí při návrhu celé horní lišty.

**[ROZHODNUTO]** Na každé Admin stránce je v pravé horní oblasti dostupný zvonek Notification Centeru. Jde o globální vrstvu upozornění; jeho filtry se podle kontextu přepínají mezi aktuální branchí, celým Runem a všemi Runy a Packages podle kapitoly 25.6.

**[ROZHODNUTO]** Na globálních stránkách bez aktivního Runu se skupina Run/Branch/Čas vůbec nezobrazuje; naposledy otevřený Run se nesmí použít skrytě. **[ROZHODNUTO PRO PRE-ALPHA v75]** Viewer volba se v první pre-alpha nenabízí ani jako neaktivní ovladač. Starší cílová neaktivní volba s vysvětlením `Nejdříve otevři Run` patří až k pozdějšímu vydání s Viewerem.

**[ROZHODNUTO]** Branch selector je dostupný pouze v Adminu a vždy se vztahuje k právě vybranému Runu. Viewer žádný volič branchí nezobrazuje, neodhaluje existenci alternativních branchí a automaticky používá `Viewer Branch` vybraného Runu.

## 27.7 Rychlý Branch switcher

**[ROZHODNUTO V PRINCIPU]** Po kliknutí na aktivní branch zobrazí Admin kompaktní rychlý panel nejvýše pěti branchí aktuálního Runu včetně právě vybrané. Aktuální branch je jednoznačně označená, přednost mají branche označené hvězdičkou a zbývající místa doplní naposledy otevřené branche.

Panel vhodným kompaktním způsobem rozliší `Viewer Branch` a může ukázat relevantní stav běžící simulace, neuložených změn nebo validity. Tlačítko `Všechny branche` otevře úplnou správu branchí včetně již rozhodnuté interaktivní mapy větvení a propojené časové osy. Přesný vzhled řádků, badge a prioritizace při více než pěti oblíbených položkách se ještě může doladit.

## 27.8 Úplné přehledy Runů a branchí

**[ROZHODNUTO]** `Všechny Runy` a `Všechny branche` jsou plné stránky, nikoliv rozbalené obří varianty rychlých switcherů. Rychlé panely slouží pouze ke změně současného kontextu. `Všechny branche` nese úplnou Admin správu branchí; `Všechny Runy` je naproti tomu neutrální globální stránka mimo oba módy a její obsah se nepřestavuje podle Viewer/Admin.

**[ROZHODNUTO]** Runy jsou na úplné stránce zobrazené jako široké řádky pod sebou, nikoliv jako mřížka velkých karet. Kliknutí na řádek vyvolá tři akce `Otevřít v Adminu`, `Otevřít branche` a `Otevřít ve Vieweru` popsané v kapitole 3.9.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Každý řádek může viditelně obsahovat hvězdičku, název, krátký popis, aktuální season/week `Viewer Branch`, počet branchí, lifecycle stav, poslední aktivitu, fyzickou velikost a případný vykřičník. Jde pouze o pracovní obsahový návrh; přesné položky se rozhodnou později.

**[OTEVŘENO]** Přesné rozdělení vestavěných, lokálních a archivovaných Runů, konečná sada údajů v řádku, řazení, filtry, rozložení tří akcí a další správa celé stránky. Rozhodnuté jsou neutralita vůči módu, řádkové zobrazení, tři způsoby otevření Runu, absence mode-choice landing page a dostupnost Viewer/Admin přepínání až po otevření Runu.

## 27.9 Admin sidebar

**[ROZHODNUTO]** Hlavní navigaci Adminu tvoří skrývací levý sidebar. V rozbaleném stavu ukazuje ikony a názvy sekcí; ve sbaleném stavu zůstává úzký pruh ikon, aby byla hlavní navigace stále okamžitě dostupná. V malém okně se může skrýt úplně a otevřít jako dočasná vrstva.

**[ROZHODNUTO]** Sidebar je kontextový. V globálním Admin scope ukazuje pouze globální správu, například `Runs` a `Packages`. Po otevření Runu se přepne na Runové administrační sekce a nemíchá obě sady do jednoho obřího menu. Návrat do globálního scope zajišťuje logo Squash Engine.

**[ROZHODNUTO V PRINCIPU]** Najetí na úzký pruh sidebar dočasně vysune do plné šířky jako vrstvu nad stránkou, takže se hlavní obsah kvůli krátkému otevření neposouvá. Po opuštění celé oblasti se sidebar s krátkým ochranným zpožděním znovu sbalí; přesná délka zpoždění a animace jsou implementační detaily.

**[ROZHODNUTO V PRINCIPU]** Najetí na kategorii rozbalí její podstránky svisle přímo pod ní a následující kategorie posune níže uvnitř sidebaru. Přechod kurzoru do podnabídky ji nesmí zavřít. Současně se rozbaluje nejvýše jedna kategorie a aktivní kategorie i stránka zůstávají jednoznačně zvýrazněné také po opětovném otevření sidebaru.

**[ROZHODNUTO V PRINCIPU]** Uživatel může sidebar připnout, aby zůstal trvale otevřený při delší práci. Volba připnutí se na daném zařízení zapamatuje; při dočasném vysunutí se automaticky otevře kategorie současné stránky.

**[ROZHODNUTO PRO PRE-ALPHA v75]** Runový sidebar používá sedm hlavních sekcí v tomto pořadí:

1. `Home`,
2. `World`,
3. `Players`,
4. `Tour`,
5. `Rankings & Analytics`,
6. `Simulation`,
7. `History & Branches`.

U spodního okraje je vizuálně oddělený `Run Management`. Nahrazuje dvě samostatné pracovní kategorie `Data` a `Settings`; jejich funkce se neruší. Významové hranice a schválené Home popisuje 27.17.

`Tour` spravuje sportovní soutěže, sezonní pravidla a bodování; `Rankings & Analytics` kontroluje a vysvětluje vypočtené výsledky. Výsledky a Replay jsou dostupné také u zdrojových zápasů, turnajů a hráčů. Nevzniká nová obecná kategorie `Results`.

**[OTEVŘENO]** Přesné podstránky, ikony, formuláře a detailní layout. Stávající sbalování, hover, připnutí a ochrana neuložené práce trvají. Schválení hlavních kategorií nezavírá celý navigační katalog PAQ-119.

## 27.10 Viewer navbar a veřejné weby

**[ROZHODNUTO]** Viewer nepoužívá Admin sidebar. Právě otevřený fiktivní web má vlastní stálý vodorovný navbar; najetí na kategorii rozbalí její podstránky a stejná navigace je dostupná také kliknutím či klávesnicí.

**[ROZHODNUTO]** Jednotlivé veřejné weby mohou pod společnou globální lištou používat vlastní logo, vizuální identitu a vlastní strom stránek. Přechod mezi nimi nemění zvolený Run ani časový kontext.

**[ODLOŽENO]** Přesný vizuální vztah globální lišty a navbaru konkrétního webu, včetně toho, zda budou tvořit jeden nebo dva fyzické řádky. Přesné kategorie navbaru MSA pro FAX byly výslovně přeskočeny a navrhne je později uživatel.

## 27.11 Kontextové přepínání Viewer/Admin

**[ROZHODNUTO]** Přepínač módů funguje jako kontextový odkaz na tentýž objekt, ne jako prostý návrat na naposledy navštívenou titulní stránku. Přenáší Run, sezonu/week, objekt a podle možností také odpovídající podstránku.

**[ROZHODNUTO]** Viewer vždy řeší cíl v současné `Viewer Branch`. Neexistující nebo neveřejný přesný protějšek vede na nejbližší smysluplnou stránku s jasným vysvětlením. Pokud Run nemá veřejný web, neutrální rozcestník nebo výslovný stav nedostupnosti zachová kontext podle §3.9.

## 27.12 Globální kořen a hierarchie log

**[ROZHODNUTO]** `Squash Engine Home` je úplný globální kořen aplikace. Od v75 jsou pro pre-alpha potvrzené vstupy `Runs / Packages / Test Lab`, souhrny a nedávné Runy podle 27.17; přesný vzhled a konkrétní souhrnné položky se doladí.

**[ROZHODNUTO]** Levá část Admin hlavičky používá tuto hierarchii:

- logo `Squash Engine` vždy otevře `Squash Engine Home`,
- pouze v Runovém Adminu je vedle něj obecná společná Run ikona doplněná názvem současného Runu; kliknutí otevře jeho `Home`,
- na globálních Package a dalších stránkách bez Runu se Run ikona ani název nezobrazují.

Vlastní logo pro každý jednotlivý Run není potřeba; všechny Runy mohou používat stejnou obecnou ikonu.

**[ROZHODNUTO]** Levá část Viewer hlavičky používá jinou dvoustupňovou hierarchii:

- společné `Viewer` logo otevře rozcestník veřejných webů současného Runu,
- logo právě otevřeného webu otevře jeho vlastní homepage.

Viewer logo i logo webu zachovávají současný Run a prohlížený season/week. Původně navržená univerzální ikona domečku nebo mřížky už pro tento účel není potřeba.

## 27.13 Globální a Runový Admin scope

**[ROZHODNUTO]** Admin rozlišuje dva jasné kontexty:

- `Global Admin` – správa Runů, zdrojových Packages a dalších dat nezávislých na konkrétním Runu; nemá aktivní Run, branch ani week,
- `Run Admin` – práce uvnitř konkrétního Runu a aktivní branche se season/week kontextem.

Přechod na globální Package stránku opustí Runový scope, ale nesmí zahodit neuloženou práci. Přesné chování návratu, případné uchování rozpracovaného Runového kontextu a upozornění při navigaci se rozhodne společně s širším Save/Draft UX.

## 27.14 Run Home

**[ROZHODNUTO]** Hlavní stránka konkrétního Runu se v navigaci i hlavičce označuje `Home`. Nejde o globální `Squash Engine Home`: první patří vybranému Runu a aktivní branchi, druhá je kořenem celé aplikace bez Runového kontextu.

**[ROZHODNUTO]** Run Home zobrazuje, ve které sezoně nastaveného rozsahu se Run nachází, a pod údajem používá segmentovaný ukazatel s jedním segmentem pro každou sezonu. Stejně zobrazuje současný week a druhý segmentovaný ukazatel s jedním segmentem pro každý z W weeků sezony. Současná pozice musí být na obou ukazatelích jednoznačně rozsvícená či jinak zvýrazněná.

**[PROZATÍMNÍ SMĚR]** Run Home může obsahovat soukromý Admin přehled poslední větší simulace nebo zvoleného období: důležité výsledky a změny, rekordy, překvapení, warnings, critical problémy a stav Future Locks. Jde o pracovní nástroj pro uživatele enginu, nikoliv o veřejně formulované zprávy pro diváky. Podrobný neblokující post-simulační digest popisuje kapitola 17.3.

**[ODLOŽENO]** Přesné barvy dokončených, současných a budoucích segmentů, případná klikatelnost segmentů, vztah ukazatelů k prohlíženému historickému času oproti nejnovějšímu stavu branche, konečný layout případného soukromého digestu a podrobná vizualizace dalších bloků Home. Jejich obsahové rozdělení bylo následně potvrzeno ve v75 v 27.17; metriky a detailní layout se dál navrhují.

## 27.15 Přehledové stránky kategorií a World

**[PROZATÍMNÍ, SILNÝ SMĚR]** Větší Run Admin kategorie mohou mít vlastní `Overview`: nahoře krátký souhrn hlavních informací a pod ním přehledné bloky odkazující na podstránky téže kategorie. Blok nemá být pouze prázdné tlačítko; může ukázat krátký popis, několik nejdůležitějších údajů nebo upozornění. Stejné cíle jsou současně dostupné v rozbalené nabídce sidebaru. Přesné použití tohoto vzoru u každé jednotlivé kategorie se ještě může lišit.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Současný pracovní strom kategorie `World` tvoří:

- `World Overview` – hlavní informace o světě a bloky s náhledy a odkazy na ostatní World stránky,
- `Countries` – seznam zemí, jejich profily a data konkrétních zemí,
- `Population & Demography` – populační vývoj napříč zeměmi a časem, porovnávání a případné hromadné datové operace,
- `Talent Preview` – pravděpodobnostní náhled potenciálových tříd hráčů, kteří se mohou objevit ve zvoleném období, včetně očekávaného rozdělení podle zemí.

Celý strom zůstává pouze silným směrem mimo konkrétní později schválené stránky v 27.19–27.21. `World Overview` není závislé na mapě fiktivního světa. Mapa se může v budoucnu přidat, pokud vznikne použitelný podklad, ale její obtížné vytvoření nesmí blokovat tuto stránku. `Talent Preview` pracuje s pravděpodobnostmi generačního prostředí zemí; již skutečně vzniklí konkrétní hráči patří do `Players`.

**[OTEVŘENO]** Samostatné budoucí stránky `Regions & Groups`, `World Events` a `Names & Identity Data` mohou vzniknout teprve tehdy, až pro ně bude dost skutečných funkcí. Do současného stromu se nepřidávají jen kvůli úplnosti.

**[UPŘESNĚNÍ v70]** Funkční požadavek Talent Preview/Intake – očekávání pro zemi/rok a porovnání s dokončeným ročníkem – je pro pre-alpha potvrzený v 5.3. Přesný layout, názvy stránek a jejich rozdělení zůstávají otevřené. Probabilistický forecast, technický plán materializace a skutečný vznik hráčů se nesmějí vydávat za totéž.

## 27.16 Rankings & Analytics jako pracovní kategorie

**[ROZHODNUTO PRO PRE-ALPHA v75]** `Rankings & Analytics` je samostatná Run Admin kategorie. Admin kontroluje a vysvětluje odvozená data. **[PROZATÍMNÍ, SILNÝ SMĚR]** Následující podstránky jsou pracovní a zahrnují i pozdější analytické cíle, které samy nejsou pre-alpha povinností:

- `Rankings` – současné a historické pořadí, změny, body, vysvětlení výpočtu a diagnostika,
- `Ratings` – Elo a pozdější alternativní ratingové modely, jejich verze, nastavení a porovnání,
- `Odds` – pravděpodobnosti výsledků, výpočet kurzů a později modely či marže jednotlivých fiktivních sázkových webů,
- `Statistics / Reports` – filtrované statistiky, srovnávání a další analytické výstupy.

**[PROZATÍMNÍ, SILNÝ SMĚR]** Hranice odpovědností je zatím tato: `Tour` nastavuje oficiální sportovní pravidla rankingu, bodování a soutěží; `Rankings & Analytics` ukazuje a vysvětluje jejich vypočtené výsledky a spravuje analytické modely jako Elo nebo kurzy; správa konkrétního Viewer webu později určí, který model a jakým způsobem veřejně zobrazuje. Název hlavní kategorie a hranice pravidla versus vypočtené výsledky jsou od v75 potvrzené. Přesné podstránky a rozdělení analytických modelů zůstávají otevřené.

---

## 27.17 Schválený frontendový základ první pre-alpha (10. 10. 2026, v75)

**[ROZHODNUTO]** Globální navigace je `Home / Runs / Packages / Test Lab`, s odděleným nastavením aplikace dole. `Squash Engine Home` po spuštění nenastaví žádný Run. Obsahuje tři vstupy `Runs / Packages / Test Lab`, stručný popis a souhrn každé oblasti a pod nimi kompaktní seznam nedávno otevřených Runů s výslovnou možností otevření. Automatické obnovení posledního Runu ani mode-choice landing page se nezavádí. Konkrétní souhrnné položky a přesné akce se doladí; nejsou oprávněním vymýšlet data.

**[ROZHODNUTO]** Po otevření Runu se sidebar přepne na strom z 27.9. Logo Squash Engine vede zpět do globálního Home; návrat nesmí tiše zahodit draft a použije Save/Draft ochranu z kapitoly 8. `Run Management` zahrne nastavení Runu a centrální přehled overrides, použití Packages, import/export, zálohy, validaci a úložiště. Kontextové importy jsou dostupné také u příslušných objektů, například hráči v Players a země ve World.

**[ROZHODNUTO]** Významové hranice ostatních kategorií jsou:
- `World`: země, populace, country atributy, Talent Preview a forecast-versus-realized intake.
- `Players`: hráči/prospects, profily, atributy, vývoj, zdraví, trénink, tvorba a generování.
- `Tour`: sezony, kalendář, systémy/Tours/kategorie, Series/Editions, přihlášky, losy/skupiny, zápasy a výsledky.
- `Rankings & Analytics`: ranking a jeho podklady, statistiky/H2H, rekordy, rivality a podporovaná analytická porovnání.
- `Simulation`: spuštění/řízení rozsahů, Week/Season Transition, intervence AI a stop policy; konkrétní zápas lze krokovat z jeho detailu.
- `History & Branches`: mapa a časová osa, uložené verze/checkpointy, bezpečná obnova a Compare States; World Event Log, historie AI rozhodnutí a Audit Log jsou oddělené podstránky, nikoliv sloučená autorita.

**[ROZHODNUTO]** Run `Home` má tuto obsahovou a orientační prostorovou skladbu:
1. nahoře identita Runu/branche a stav neuložených změn;
2. pod ní přes šířku dva segmentované ukazatele počtu sezon Runu a W týdnů sezony;
3. vlevo `Další postup`: nejbližší simulační události, běžící/pozastavená úloha a odkaz do Simulation;
4. vpravo `Vyžaduje pozornost`: konkrétní errors/warnings a čekající ruční rozhodnutí s přímými odkazy;
5. níže `Dění ve světě`: stručné skutečné výsledky, rankingové změny, zdraví, talenty a rekordy s možností otevřít poslední simulační souhrn.

Blok bez obsahu má kompaktní pravdivý empty state. Prázdný Run je použitelný stav, nikoliv neúspěšná inicializace. Chybějící implementační zdroj se nesmí vydávat za nulový počet či „žádné problémy“; musí být odlišen jako nedostupný. Přesná paleta, velikosti, metriky, filtry a vztah ukazatelů k prohlíženému versus skutečně dosaženému času zůstávají otevřené. Globální čas dál pouze mění pohled, nikdy simulaci.

**[HRANICE]** Potvrzení navigace nerozšiřuje pre-alpha o odložené moduly. Plný Viewer, live ranking, Forecast/Markets, hluboký trénink, mobil a animace zůstávají ve svém dosavadním statusu. První implementační řez má postavit rámec a obě Home nad reálnými podporovanými daty, zachovat fungující produktové workflow a neoznačit placeholder za hotový modul. Podrobné stránky se navrhují dál. Praktický soupis je v `docs/PRE_ALPHA_FRONTEND_V1.md`.

---

## 27.18 Runs a Packages — schválený frontendový tok (11. 10. 2026, v76)

**[ROZHODNUTO PRO PRE-ALPHA]** Globální Runs zachovává široké řádky a neutrální kontext. Run lze z řádku jednoduše rozbalit: zobrazí pouze jeho branche, jejich názvy, skutečnou sezónu/week, pokud jsou dostupné, a akci Otevřít. Neurčený nebo nedostupný čas se nepřekládá na vymyšlenou Week 1. Úplná správa branchí, mapa, historie, revisions/checkpoints, porovnání a obnova patří do `Run → History & Branches`; jednoduché rozbalení v Runs je pouze vstup. Žádná branch není nadřazená Main/Official. Přesné metriky řádku, filtry, řazení a politika rychlého otevření naposledy používané branche zůstávají k dotažení; samotný tento souhlas je automaticky neuzavírá.

**[ROZHODNUTO PRO PRE-ALPHA]** Výchozí Packages je rozcestník typových/obsahových kategorií; všechny balíčky se nemusí hned zobrazovat v jediném seznamu. Klik na kategorii otevře její vlastní stránku se seznamem. Samostatné tlačítko `Všechny balíčky / All packages` otevře společný vyhledávatelný a filtrovatelný seznam. Konkrétní nabídka vychází z podporovaných typů a skutečně obsažených dat, například World, Countries, Players a soutěžní obsah. Tento navigační kontrakt nepřejmenovává již rozhodnuté World/Category/Series/Calendar/Setup typy ani sám nezavádí další souborové schéma.

**[ROZHODNUTO PRO PRE-ALPHA]** Hybridní balíček skutečně zahrnující více typů obsahu se zobrazuje v každé odpovídající kategorii a také v kategorii Hybridní. Obsahové štítky vysvětlí, co obsahuje. V All packages se tatáž identita zobrazuje pouze jednou; více navigačních cest není více kopiemi. Pouhá reference nebo závislost na zemi/hráči není důkaz, že balíček jejich data obsahuje. Přesná manifestová reprezentace hybridního a Player Package zůstává otevřená podle 4.9 a PAQ-022.

**[ROZHODNUTO PRO PRE-ALPHA]** Detail balíčku se otevírá na `Přehled / Overview`. Má tři záložky:
- `Přehled / Overview`: název, popis, verze, původ a skutečné shrnutí obsahu;
- `Obsah / Contents`: podle obsahu podsekce zemí, hráčů, kategorií/Series/kalendáře atd., seznamy a detail konkrétní položky;
- `Kontrola / Validation`: chyby, chybějící návaznosti a varování s cestou k dotčené položce.

Akce zahrnují použití v Runu, vytvoření kopie a export v podporovaném rozsahu. Vlastní zdroj lze upravovat; běžná úprava oficiálního zabudovaného zdroje začíná vlastní kopií podle read-only ochrany. Nedostupná akce je výslovně označená, nikoliv předstíraně funkční.

**[ROZHODNUTO PRO PRE-ALPHA]** `Použít v Runu / Apply to Run` je samostatná stránka s krátkým průvodcem: (1) cílový Run a branch, případně vytvoření nového Runu; (2) přenášený obsah a dostupný výběr; (3) konkrétní náhled změn, konfliktů a varování a výslovné potvrzení. Po dokončení lze otevřít cílový Run. Aplikace nadále respektuje Working Draft, ruční Save, audit/provenance a nezávislou Run kopii; průvodce nevytváří automatické živé propojení se zdrojem.

**[ROZHODNUTO PRO PRE-ALPHA]** V průvodci lze zvolit pouze část obsahu a podporovaných změn. Náhled ukáže konkrétní přidávané/měněné položky a hodnoty `před → po`; vybrané a nevybrané změny jsou rozlišené. Po změně výběru se přepočítá náhled i validace; potvrzení se váže k přesnému cíli, zdrojové verzi a zkontrolovanému výběru. Co není vybrané, zůstane beze změny, nic se tiše nepřepíše ani nesmaže a změna cílového/zdrojového stavu zneplatní zastaralý náhled. Chybějící závislosti a konflikty se vysvětlí v daném scope; tento UI kontrakt sám nevymýšlí matching, konfliktovou prioritu, přenos kariér ani kanonické slučování identit. Doplňuje již rozhodnutý bezpečný selektivní import, nikoliv nahrazuje pravidla kapitol 4 a 8.
## 27.19 Players, generátor a World — schválený frontendový kontrakt v77

**[ROZHODNUTO PRO PRE-ALPHA]** Run → Players používá tabulku: jméno s odkazem na samostatný profil, sportovní země, věk ve zvoleném čase, status, OVR, Potential OVR a Ranking/NR. Nahoře jsou hledání, filtry a `Vytvořit hráče / Generovat / Import`. Další sloupce a uložené pohledy jsou volitelné. Seznam i profil respektují vybranou branch a čas; nedostupná historie se nevyplní současnými daty.

**[ROZHODNUTO PRO PRE-ALPHA]** Profil je samostatná stránka se záložkami `Přehled / Overview`, `Atributy / Attributes`, `Kariéra a výsledky / Career & Results`. Přehled obsahuje základní údaje, ranking, OVR/potenciál, stav a dostupné plánované účasti; Atributy skupiny hodnot a dostupný vývoj; Kariéra zápasy, turnaje, umístění a rankingovou historii se sezonními filtry. Jméno, země, věk a status zůstávají v hlavičce. Základ je čtecí pohled, editace se otevírá explicitně. Akce zahrnují `Upravit` a `Otevřít v Player Test Labu` v podporovaném rozsahu.

**[ROZHODNUTO PRO PRE-ALPHA]** Generátor je jediný postup podle 9.4, nikoliv dvě World/Custom stránky. Obsahuje společné podmínky, volitelné skupiny, vyhledatelné další podmínky, viditelné výjimky, shrnutí a upravitelný náhled s Ponechat/regenerací. Schválené možnosti jsou produktovým cílem; placeholder nebo legacy pool není jejich implementací.

**[ROZHODNUTO PRO PRE-ALPHA]** `World → Talent Preview & Intake` má hlavní tabulku všech zemí včetně nulových skutečných výstupů, hledání a filtry. Časový ročník je sezona dosažení generačního věku, ročník narození je také uveden. Sloupce: země, nezávislý očekávaný počet, skutečně zpřístupněný počet k zvolenému weeku, očekávané/skutečné zastoupení potenciálu, průběžný/uzavřený stav. Klik otevře zemi a její skutečně zpřístupněné hráče. Průběžný intake je výslovně neúplný. Volitelná budoucí vrstva podle 9.5 je odlišena od realizace, nikdy není vydávána za již vzniklý intake.

**[ROZHODNUTO PRO PRE-ALPHA]** `World → Countries` je tabulka a samostatný profil. Sloupce: vlajka/název, region, populace ve zvoleném roce, zpřístupnění hráči podle země původu a odděleně podle současné sportovní reprezentace. Šest ratingů lze přidat jako volitelné sloupce. Hledání/filtry, Přidat zemi a Import. Profil má `Přehled`, `Populace`, `Sportovní prostředí`, `Talenty a hráči`. Trvalý ručně zadaný country-strength rating nevzniká.

**[ROZHODNUTO PRO PRE-ALPHA]** Population editor používá graf nad tabulkou roků, výběr intervalu, jednotlivé editace, vložení řádků/import a dávkový před/po diff s dopadem na generování. Chybějící rok a nejbližší použitý populační rok jsou zřetelné; dopočítaná/nahrazená hodnota se nevydává za explicitně zadanou. Existující hráči se zpětně nepřepíší, předpřipravené dotčené profily se označí.

**[ROZHODNUTO PRO PRE-ALPHA]** Dávkový country-rating editor má matici vybraných zemí × šest ratingů a výběr roku/období. Lze měnit jednotlivé buňky nebo použít hodnotu na explicitně vybranou množinu. Ukazuje před/po diff včetně časového/generačního dopadu. Interpolace a jednostranné použití nejbližšího známého ratingu se řídí 5.3/v77, explicitní editace dopočítaného roku vytvoří kotvu. Import/validace zachovávají škálu a historii.

**[AKTUALIZOVÁNO v79]** Konkrétní stručný World přehled je nyní schválen v 27.21. Přesné škály varování, matematika distribucí, numerické defaulty poměrů a algoritmy vývoje se budou kalibrovat na funkčních nástrojích. Doplnění při explicitním celkovém počtu a současné podmínky v téže skupině jsou rozhodnuté v 9.6; další otevřené případy jsou uvedené tam. Player/hybrid Package schema zůstává podle 4.9 otevřené. Nový frontendový souhlas neslouží k domýšlení těchto pravidel.


## 27.20 Stránka generování — schválené rozložení v78

**[ROZHODNUTO PRO PRE-ALPHA]** Generátor je samostatná stránka. Vlevo má sbalitelný panel společných podmínek, skupin a předvoleb, vpravo shrnutí, konkrétní varování a hráčskou tabulku. Sbalení podmínek rozšíří prostor tabulky. Klik na hráče otevře postranní editor se zachováním pozice a kontextu seznamu; podporované individuální hodnoty a zámky se řídí 9.6. Hlavní akce jsou `Generovat`, `Uložit návrh` a `Přidat do Runu`, se zřetelným rozlišením následného ručního Save. Nezavádí se World/Custom rozdělení ani modální průvodce. Rozložení musí být použitelné i pro velkou dávku; současný počáteční limit 128 není produktový limit.


## 27.21 Navazující Admin stránky — schválený frontendový kontrakt v79

**[ROZHODNUTO PRO PRE-ALPHA — GENERÁTOR]** Volitelné sloupce, indikace ručních zásahů, explicitní vícenásobný výběr, hromadný před/po diff a Undo i přidání celé dávky/vybraných profilů se řídí 9.7. Session Ponechat, výběr pro hromadnou akci a výběr pro přidání mají odlišný význam. Nevzniká druhý World/Custom generátor.

**[ROZHODNUTO PRO PRE-ALPHA — WORLD]** Hlavní stránka World začne stručným přehledem: identita světa, zvolený rok, původní balíček a Runové úpravy; tři kompaktní souhrny počtu zemí, světové populace a zemí s neúplnými daty. Pod nimi je vyhledatelná tabulka zemí s dostupnými populačními/ratingovými údaji pro zvolený rok a odkazem do detailu. Talent Preview zůstává samostatnou stránkou/záložkou. Neúplný populační součet musí být označen jako neúplný, nikoliv vydáván za úplnou světovou populaci. Počet zemí s mezerami je informativní a nenahrazuje operation-scoped validaci. Toto rozhodnutí nahrazuje staré OPEN pouze pro tento konkrétní přehled, nikoliv pro nevyřešené matematické ukazatele síly světa.

**[ROZHODNUTO PRO PRE-ALPHA — COUNTRY DETAIL]** Samostatný profil země rozšiřuje 27.19 na šest záložek: `Přehled / Overview`, `Populace / Population`, `Atributy země / Country Attributes`, `Hráči a talenty / Players & Talent`, `Rekordy / Records`, `Turnaje / Tournaments`. Hlavička zachová zemi a zvolený rok. Přehled ukazuje skutečné základní údaje včetně odlišných Region, Travel Region a Timezone Area; populační a ratingové grafy/tabulky/editory zachovají provenance explicitní/interpolované/fallback hodnoty a pravidla 5.1/5.3. Hráči a talenty odliší skutečné hráče, očekávání, intake a případnou opt-in budoucí vrstvu. Návrat do seznamu zachová jeho filtry a pozici.

**[ROZHODNUTO PRO PRE-ALPHA — COUNTRY RECORDS]** Rekordy čerpají ze skutečné historie a odkazují na hráče, hodnotu a čas/výsledek, kde je to dostupné. Nejlepší dosažený ranking, tituly nebo výhry jsou příklady zobrazení, nikoliv tímto stanovený úplný katalog nebo nové výpočtové formule. Sportovní rekord země respektuje historickou reprezentaci při daném výsledku a již platná pravidla 10.3 a 21.3; původ hráče a dnešní reprezentace se nezaměňují. Nedostupná historie není smyšlený rekord.

**[ROZHODNUTO PRO PRE-ALPHA — COUNTRY TOURNAMENTS]** Turnaje země výchozí zobrazí aktuální sezonu. Sezonní oddíly dovolí scroll do minulosti a v Adminu i do již skutečně naplánované budoucnosti; `Aktuální sezona` vrátí na dnešní sezonu. Budoucí plán není budoucí výsledek a prohlížení neposouvá simulaci. Umístění země se čte z konkrétní Edition, protože místo série se může mezi ročníky měnit. Klik vede do společného detailu turnajové Edition.

**[ROZHODNUTO PRO PRE-ALPHA — RUN CALENDAR]** Kalendář výchozí používá kompaktní weekový přehled W Season Weeks podle Runu s turnajovými termíny/stavy, souběžné turnaje vedle sebe. Lze přepnout na běžný vyhledatelný/řaditelný seznam. Filtry zahrnují Tour, kategorii a zemi; klik otevírá Edition. Čtení kalendáře nemění globální simulační osu ani nevytváří výsledky.

**[ROZHODNUTO PRO PRE-ALPHA — TOURNAMENT EDITION]** Samostatná stránka má hlavičku s názvem, sezonou, místem a stavem; záložky `Přehled / Overview`, `Přihlášky a účastníci / Entries & Participants`, `Pavouk/skupiny / Draw & Groups`, `Program a zápasy / Schedule & Matches`, `Výsledky / Results`, `Nastavení / Settings`. Přehled ukáže skutečný stav a další požadovaný krok; účastníci přihlášky, kvalifikanty, WC, rezervy a dostupná zdůvodnění; formátový pohled pavouk/skupiny; program odehrané i plánované zápasy; výsledky skutečné umístění/body; nastavení pravidla, velikosti a organizační okna. Návrat zachová pozici kalendáře.

**[ROZHODNUTO PRO PRE-ALPHA — QUALIFICATION / MAIN]** Přepínač `Hlavní soutěž / Kvalifikace` patří **pouze do Pavouk/skupiny**. Ve všech ostatních relevantních záložkách jsou obě části na jedné stránce: hlavní soutěž první a výraznější, kvalifikace níže. Tlačítka `Hlavní soutěž` a `Kvalifikace` jsou odkazy pro posun na daný oddíl a zůstávají při scrollování dostupná; nejsou filtrem ani druhými záložkami. Společné informace o Edition se neduplikují, odlišná nastavení jsou ve svých oddílech. Bez kvalifikace se nepotřebné ovládání nezobrazuje. Jde o jednu Edition se společnou historií a skutečnými kvalifikačními postupy, nikoliv dva nesouvisející turnaje.

**[ROZHODNUTO PRO PRE-ALPHA — MATCH DETAIL]** Klik na zápas otevře samostatnou stránku `Přehled / Overview`, `Statistiky / Statistics`, `Průběh a Replay / Course & Replay`. Přehled ukáže hráče, skóre, dostupný předzápasový stav a důvod případného nestandardního ukončení. Statistiky a průběh čerpají ze skutečně uložených dat. Návrat zachová kontext původního turnaje/seznamu.

**[ROZHODNUTO PRO PRE-ALPHA — REPLAY]** Nahoře jsou hráči, skóre při aktuálním kurzoru, game a dostupný čas; vlevo chronologický seznam rally/událostí s kliknutím pro posun, vpravo vedle sebe dostupné historické stavy obou hráčů. Fyzické/mentální ukazatele čtou skutečné zaznamenané dimenze a nerozhodují dosud otevřenou mechaniku či počet mentálních barů. Ovládání zahrnuje předchozí/další rally, skok na game, přehrát/pozastavit a rychlost; detail rally je rozbalitelný. Replay pouze čte uloženou historii, nedopočítává novou simulaci ani chybějící stavy podle dnešního modelu. Animace kurtu/úderů zůstává pozdější verzí.

**[ROZHODNUTO PRO PRE-ALPHA — SIMULATION]** Hlavní konzole má ovládání dalšího zápasu, dalšího slotu, dokončení weeku a simulace do vybraného dostupného časového bodu; režimy automaticky/se zásahy a tlačítko nastavení zastavování. Chronologicky ukáže další zápasy/organizační přechody, průběh a poslední dokončené události s odkazy. Při rozhodovací pauze zobrazí důvod, možnosti a dostupné doporučení enginu. Cílové rychlé akce zachovávají nejbližší nevyřešený slot, souběžnost, explicitní Week/Season Transition a všechny skutečné blokátory podle kapitol 6 a 31.27. Změna přehrávacího UI není sportovní autorita.

**[ROZHODNUTO PRO PRE-ALPHA — RANKINGS]** Stránka má `Official Ranking` a `Finals Race`, každou s vlastními historicky platnými pravidly. Zobrazuje pořadí, posun oproti skutečnému předchozímu snapshotu, jméno, zemi a body; sezonu a rankingový week lze zvolit v dostupné uložené historii. Jméno otevře profil, **klik na body otevře postranní rozpis** započtených/nezapočtených výsledků, důvodů vyřazení a příslušné expirace, pokud ji daná pravidla mají. Neexistující předchozí snapshot neznamená nulový posun a budoucí nepřidělené body nejsou historie. Nevzniká nový bodový systém ani Live Ranking; ten zůstává mimo první pre-alpha.

**[HRANICE CÍLE A IMPLEMENTACE]** Tato konkrétní UI rozhodnutí jsou závazným cílem pro pre-alpha. Neprohlašují současné produkční služby za úplné, nedomýšlejí Player/Hybrid Package schema, numerickou kalibraci, nové historické výsledky ani zbývající obecné submenu. Nepodporované hodnoty/operace mají být zřetelně nedostupné s důvodem.


## 27.22 Rekordy zemí, historie branchí a rozhodovací pauzy — schválený kontrakt v80 (12. 10. 2026)

**[ROZHODNUTO PRO PRE-ALPHA — COUNTRY RECORDS]** Rekordy země jsou na jedné stránce rozdělené do tematických skupin. Ranking, turnajové úspěchy a zápasy jsou příklady skupin, ne rozhodnutý úplný katalog nebo nová formule úspěšnosti. Stručný řádek ukazuje skutečnou hodnotu, držitele a dostupný čas/zdroj. Klik otevře postranní detail s doloženými podklady a odkazy na příslušný historicky správný ranking, Edition nebo hráče, jsou-li tyto cíle podporované. Při shodě jsou uvedeni všichni držitelé; technické řazení podle ID nevytváří sportovní vítězství nad jiným držitelem. Otevření/zavření detailu zachová filtry a pozici seznamu.

**[ROZHODNUTO PRO PRE-ALPHA — OBDOBÍ REKORDŮ]** Přepínač nabízí `Celá historie / Whole history`, `Sezona / Season` a `Vlastní období / Custom period`. Výchozí celá historie zahrnuje pouze skutečně uloženou historii dostupnou do právě prohlíženého simulačního bodu. Sezona používá zvolenou/aktuální sezonu daného pohledu; vlastní interval má začátek a konec v podobě sezony a Season Weeku. Použitý rozsah je viditelný v přehledu i detailu rekordu. Rok zemských/populačních dat není hranicí sportovní historie. Budoucí Admin plány nepředstavují budoucí rekordy. Výběr období neřeší sám dosud otevřený katalog rekordů, sportovní srovnatelnost ani numerickou kalibraci.

**[ROZHODNUTO PRO PRE-ALPHA — HISTORY & BRANCHES]** Hlavní stránka ukazuje mapu branchí nahoře a tabulku Saved Revision historie zvolené branche pod ní. Klik v mapě vybírá branch k prohlížení; změna aktivní Admin Branch je odlišná explicitní akce. Tabulka a mapové větvení čerpají ze skutečné reachable historie včetně sdílených předků. Branche zůstávají rovnocenné. Klik na Saved Revision otevře postranní detail: skutečný souhrn změn, datum/čas uložení a dostupný simulační bod. Akce `Prohlédnout uložený stav`, `Vytvořit Branch z této Saved Revision`, `Porovnat` a `Obnovit` jsou oddělené. Otevření detailu je read-only; restore má vlastní potvrzení a zachovává existující bezpečný kontrakt obnovy. Čas uložení není čas simulace.

**[ROZHODNUTO PRO PRE-ALPHA — COMPARE PAGE]** Porovnání je samostatná stránka se dvěma explicitně zvolenými stavy A/B nahoře, stručným přehledem rozdílů a dostupnými detaily hráčů, turnajů, zápasů či rankingů. Přepínač `Jen rozdíly / Differences only` a `Vše / All` mění zobrazení; klik otevře detail konkrétního rozdílu. Compare pouze čte oba skutečné stavy, nic neobnovuje ani nepřesouvá aktivní branch. Tento layout neurčuje odložené úrovně porovnání nebo nové matematické metriky; již existující minimum Compare States zůstává platné.

**[ROZHODNUTO PRO PRE-ALPHA — NASTAVENÍ PAUZ]** Nastavení zastavování se otevírá postranním panelem z Simulation konzole. Má hlavní zapnutí/vypnutí zásahů a jednoduchý seznam nezávislých pravidel s `Přidat pravidlo`, editací a individuálním zapnutím/vypnutím. Pravidlo používá podporovaný výběr hráčů, turnajů a typů rozhodnutí s čitelným souhrnem. Shoda libovolného aktivního pravidla vyvolá pauzu (OR mezi pravidly). Pokud se současně shodne více pravidel pro daný rozhodovací bod, vznikne jedna pauza a zobrazí se všechny odpovídající důvody. Jde o pravidla ovládání nad stejným enginem, nikoliv změnu sportovního výpočtu.

**[ROZHODNUTO PRO PRE-ALPHA — POUŽITÍ VOLBY]** Rozhodovací panel nabídne také `Nechat rozhodnout AI`. Použití ruční či původní AI volby má dvě akce: `Použít volbu a pokračovat` a `Použít volbu a zůstat pozastaveno`. Hlavní akce pokračuje k původně zadanému simulačnímu cíli nebo další pauze; druhá dovolí prohlédnout skutečný dopad zásahu. Nepředstavují automatický Run Save. Ponechání AI použije původní autoritativní volbu ve zmrazeném kontextu podle 17.6.1, nikoliv nejčastější variantu diagnostického odhadu nebo nové losování při každém kliknutí.

**[ROZHODNUTO PRO PRE-ALPHA — AUTOMATICKÝ ODHAD AI VOLBY]** U podporovaného rozhodnutí je cílem automatické procentuální zobrazení toho, jak často by současná interní hráčská/turnajová AI zvolila každou možnost při stejných skutečných vstupech a tehdejších oprávněných informacích. Opakované diagnostické vyhodnocení používá izolované opakovatelné náhodné vzorky podle skutečného modelu. Není to simulace zbytku života ani LLM autorita. Deterministická volba může vyjít na 100 %; variabilita se nesmí vymýšlet. Není-li skutečný odhad podporovaný, platí poctivé skóre/pořadí z 17.6.2 a jasné označení nedostupnosti místo fiktivních procent.

**[ROZHODNUTO V PRINCIPU — VÝKON A ZOBRAZENÍ]** Nejprve se změří náklady. Panel se může otevřít ihned s `Počítám odhad…` a procenta se doplní/průběžně zpřesňují na pozadí. Výpočet neblokuje ruční volbu ani ponechání AI. Procenta jsou přímo u možností; rozbalovací `Detail odhadu` ukáže počet vyhodnocení, dostupnou dobu výpočtu a nejistotu. Každý výsledek patří přesnému rozhodovacímu snapshotu a verzi modelu; po změně relevantních vstupů se starý odhad neprezentuje jako aktuální. Výpočty nezapisují do Runu, neposouvají čas a nespotřebovávají ani nepřehazují sportovní RNG.

**[ROZHODNUTO V PRINCIPU — OVĚŘOVÁNÍ A UKONČENÍ]** Barevný ukazatel s textovým označením postupuje od červené (málo podkladů) přes oranžovou (zpřesňuje se) k zelené (dostatečně přesný odhad pro nastavenou toleranci). Sleduje skutečnou nejistotu a stabilitu nezaokrouhlených odhadů, s ověřením další nezávislou sérií vyhodnocení. Neměnná zaokrouhlená procenta sama nestačí; nezávislá kontrola nenahrazuje kontrolu nejistoty. Po dosažení požadované přesnosti a ověření se výpočet zastaví. Zastaví se také při časovém/početním limitu, ručním zastavení nebo použití rozhodnutí; nedosažená přesnost je poctivě označená. `Zpřesnit odhad` může pokračovat nad stejným kontextem. Zelená znamená přesnost odhadu chování dané AI, nikoliv empirickou realističnost AI; odlišuje se od barevných varování realističnosti a od blokující validační chyby.

**[KALIBRACE A TECHNICKÝ KONTRAKT ZŮSTÁVAJÍ K TESTOVÁNÍ]** Počty pokusů, přesné intervaly/metoda nejistoty, tolerance, minima, limity, prahy barev a strategie průběžného ověřování nejsou tímto pevně určeny. Zmíněných 10/20 milionů jsou ilustrativní příklady uživatele, nikoliv povinné dávky. Cílem je přestat, když další pokusy už nepřinášejí potřebné zpřesnění, a nezatěžovat rutinní volbu zbytečně velkým výpočtem. Statistické testování, zvlášť u vzácných voleb a předčasného zastavování, patří do implementačního ověření; přesná realističnost se kalibruje na funkčním enginu.

**[ROZHODNUTO PRO PRE-ALPHA — HISTORICKÝ ZÁZNAM]** Historie rozhodnutí rozšiřuje 17.6.2 o tehdy dostupný procentuální odhad, stav/přesnost odhadu a skutečně použitou volbu s původem AI/Admin. Pokud odhad v okamžiku volby ještě nebyl hotový nebo nebyl dostupný, uloží se tento pravdivý stav, nikoliv zpětně domyšlená čísla. Novější model/starší kontext se zpětně nepřepočítá jako původní odhad. Ruční zásah může mít krátkou nepovinnou rozbalitelnou poznámku admina; je oddělená od důvodů hráčské AI a neovlivňuje simulaci.

**[ZACHOVANÉ HRANICE]** Samostatná otázka o seznamu více čekajících rozhodnutí byla na žádost uživatele přeskočená a není tímto rozhodnuta. Nedochází ke změně společného pre-slot snapshotu ani simultaneity z 6.6 a 17.6.1; klikání/pauzy nesmějí učinit současná rozhodnutí pořadově závislá. Přesná matematika a katalogy zůstávají v dosavadních statusech. Tato sekce je produktový cíl, nikoliv tvrzení o hotové implementaci.


## 27.23 Ovládání simulace, sledování a diagnostické podklady — schválený kontrakt v81 (14. 10. 2026)

**[ROZHODNUTO PRO PRE-ALPHA — PRŮBĚH]** Simulation konzole ukazuje stručný přehled: aktuální sezonu/week a cílový bod, právě prováděnou činnost, poslední důležité události, pozastavení a nastavení stop rules. Podrobný průběh je rozbalitelný. Odhad zbývajícího času se ukáže jen při rozumné oporě ve skutečném měření, jinak nedostupnost; fiktivní čas/procento není náhrada. Důležitost událostí a výkon se kalibrují při testování.

**[ROZHODNUTO PRO PRE-ALPHA — PROHLÍŽENÍ ZA BĚHU]** Za běhu lze procházet další stránky, jiné branche i Runy. Trvalý malý panel jasně ukazuje skutečný Run/Branch běžící úlohy, průběh, pozastavení a návrat na konzoli; prohlížený kontext není automaticky simulační kontext. Údaje simulované branche se obnovují po dokončených konzistentních krocích, nikoli z napůl použitých výsledků. Zásah do vstupů běžící simulace vyžaduje bezpečné pozastavení a znovuvalidování změny; platí zámky a společný pre-slot snapshot. Pauza kvůli rozhodnutí ukáže oznámení s akcí Přejít k rozhodnutí, bez vynucené navigace z rozečtené stránky.

**[ROZHODNUTO PRO PRE-ALPHA — PAUZA, CÍL, UKONČENÍ]** Běžné Pozastavit dokončí nejbližší bezpečnou jednotku práce; mezitím ukazuje Pozastavuji… a nepovolí konfliktní editaci. Pokračovat zachová původní cíl a pojmenuje jej (např. Pokračovat do týdne 20). Za běhu i během pauzy lze Změnit cíl nebo Ukončit simulaci. Ukončení dokončí bezpečný krok, zruší další pokračování a zachová dosažené výsledky v rozpracovaném stavu; není rollback ani automatický Save. Nový cíl nesmí být před aktuálním bodem, validuje se proti skutečnému stavu při použití. Cíl lze zadat (a) konkrétní sezonou/weekem a podporovaným bodem uvnitř týdne, (b) relativním úsekem, např. o týden/sezonu, nebo (c) podporovanou událostí, např. před finále či po skončení turnaje. Stop rules mohou zastavit dříve bez ztráty cíle. Po případné změně kalendáře se nedostupný cílový bod nevymýšlí. Starší samostatné Pozastavit okamžitě uprostřed výpočtu v 17.3 se nesmí zaměnit s touto běžnou bezpečnou pauzou; tento checkpoint nemaže jeho dřívější kontrakt ani nerozhoduje jeho odložený technický formát.

**[ROZHODNUTO PRO PRE-ALPHA — SOUHRN]** Po dokončení/ukončení je na Simulation stránce stručný souhrn: skutečný začátek a konec, dosažení cíle či důvod dřívějšího zastavení, dokončené turnaje a vítězové, významné doložené změny rankingu, důležité události sledovaných hráčů a upozornění/problémy s odkazy. Na jiné stránce přijde pouze oznámení Simulace dokončena — zobrazit souhrn. Souhrn není náhradou World Event/Audit/Notification logů. Save zůstává výslovně ruční.

**[ROZHODNUTO PRO PRE-ALPHA — SLEDOVÁNÍ]** Hvězdička u hráče, turnaje a země/národnosti znamená sledování, dostupné z profilů i seznamů. Turnaj lze sledovat napříč ročníky; země zahrnuje reprezentující hráče. Vedle konkrétních objektů existují pravidla pro skupiny událostí (všechna finále, finále World Tour, zápasy reprezentantů země). Sekce Sledování sdružuje položky/pravidla s editací a individuálním vypnutím, podporuje filtrování sledovaných a upřednostnění jejich událostí v souhrnu. Událost odpovídající více pravidlům se neduplikuje. Hvězdička sama nepozastavuje ani nemění sportovní chování. Volitelné Zastavit před událostí vytváří propojené pravidlo téhož stop-rules systému; obě UI místa upravují tutéž autoritu. Stop rules mohou použít výběr Sledovaní hráči.

**[ROZHODNUTO PRO PRE-ALPHA — SCOPE SLEDOVÁNÍ]** Sledování je společné pro celý Run napříč branchemi. Stop rules jsou samostatné pro každou branch; nová branch převezme počáteční nastavení ze zdrojové jako nezávislou kopii. Neexistující objekt v dané branchi pravidlo neuplatní. Runové sledování nepřenáší výsledky jiné branche, budoucí znalost ani sportovní preference AI. Navazuje na oblíbené z 23.8; nové sledovací funkce rozšiřují tamní navigační hvězdičku, nejde o nový sportovní model.

**[ROZHODNUTO PRO PRE-ALPHA — PŘEDVOLBY]** Jednoduché pojmenované předvolby simulace se ukládají uvnitř Runu. Obsahují způsob zadání cíle a nastavení zastavování; výběr lze před spuštěním upravit. Samotný výběr nic nespustí. Relativní cíl se odvíjí od aktuálního času při spuštění. Předvolba není živé propojení nastavení všech branchí ani globální Saved View z 23.8.

**[ROZHODNUTO PRO PRE-ALPHA — SOUBĚH A ŽIVOTNOST]** V aplikaci může současně běžet jedna autoritativní Run simulace. Při pokusu spustit ji jinde se nabídne nejprve bezpečné pozastavení původní; jiné Runy/branche lze prohlížet. Více souběžných Run simulací je pozdější rozsah. To neřeší samostatně dávkové laboratorní testy ani neruší pozdější Candidate scheduling z 7.6/17.6. Zavření browserové karty samo neukončí úlohu, pokud lokální engine dál běží; opětovné otevření se napojí na skutečný průběh, dokončení či čekající rozhodnutí. Po vypnutí/restartu enginu nebo počítače se simulace sama nerozběhne: UI ukáže skutečně dostupný obnovený stav a nabídne postup podle Recovery Draft kontraktu. Nesmí tvrdit pokračování po ztrátě procesu ani vydávat Recovery Draft za Saved Revision. Nativní zavírací dialog/tray z 17.5 není podmínkou samotného browserového zavření.

**[ROZHODNUTO PRO PRE-ALPHA — DETAIL ZÁPASU]** Základní zobrazení ukáže výsledek a stručné údaje; klik otevře rychlý boční detail se skóre, dostupnými statistikami a uloženým záznamem, z něj lze přejít na celou stránku zápasu. Zavření zachová filtry a pozici seznamu. V tomto toku není vyžadován nový samostatný režim postupného odhalování výsledku. Neruší se historicky věrný read-only Replay již popsaný v 23.9; nic se znovu nesimuluje a animace jsou vzdálená budoucnost.

**[ROZHODNUTO PRO PRE-ALPHA — POROVNAT HRÁČE ZE ZÁPASU]** Akce Porovnat hráče otevřená ze zápasu používá jejich skutečně uložený stav před tímto zápasem (dostupné atributy, forma, únava apod.). Aktuální stav lze zvolit až výslovným přepnutím; nedostupné historické pole se označí jako nedostupné, nesmí ho nahradit současná hodnota. Zachovává se přesný Run/Branch/historický zdroj. Rozsah, úrovně a metriky porovnání zůstávají k pozdějšímu testování.

**[ROZHODNUTO PRO PRE-ALPHA — POZNÁMKY A AI]** Jednoduché editovatelné/smazatelné Admin poznámky u hráčů, turnajů a zápasů zachovají objekt, branch a čas vzniku. Nadále platí existující obecný scope, historie úprav a Active/Resolved z 25.5. Herní hráčská/turnajová AI je nepoužívá jako znalost, instrukci, tréninkový plán ani změnu osobnosti. Volba Zahrnout do podkladů pro AI testování dovolí přidat poznámku a kontext do explicitních nástrojů/exportu pro vývojovou AI (ChatGPT/Codex). Samotné napsání poznámky nic neposílá, neslibuje přístup externímu chatu a nespouští zásahy. Vývojová AI může hledat skutečné podklady, reprodukovat případ, připravit test nebo návrh opravy; poznámka není důkaz chyby ani oprávnění automaticky měnit Run či chráněné zdroje. Označení pro export nenahrazuje obecná přístupová oprávnění.

**[ROZHODNUTO PRO PRE-ALPHA — PŘIPRAVIT K PROVĚŘENÍ]** U podporovaných zápasů a AI rozhodnutí je akce Připravit k prověření. Připraví skutečně dostupné vstupy, původní výsledek/volbu, efektivní nastavení, RNG/seed provenance, verzi enginu/modelu a přesný zdroj Run/Branch/čas/revize, doplnitelné poznámkou. Podklady lze otevřít v odpovídajícím podporovaném Labu nebo explicitně předat vývojové AI. Zdrojový Run se nemění. Chybějící vstupy, verze nebo jiná překážka přesné reprodukce se označí; stejný seed s jinými vstupy/verzí není záruka stejného výsledku. U AI rozhodnutí se zachová tehdejší oprávněný informační snapshot, nikoli dnešní vševědoucí Admin pohled. Tato novější volba přesouvá podporované AI rozhodovací podklady z dřívějšího odkladu v 17.6.2 do pre-alpha; nezavádí neodsouhlasené AI sportovní mechaniky.

**[OTEVŘENO — NEPOTVRZENÝ POSLEDNÍ NÁVRH]** Návrh samostatného dvojpanelu Původní případ / Experimentální kopie v Test Labu a jeho konkrétní UX nebyl před žádostí o tento checkpoint potvrzen. Existující schválené kopírování scénářů a batch testování z 31.26 zůstává platné; nový layout se nesmí označit jako rozhodnutý. Také přeskočený seznam více čekajících rozhodnutí z 27.22 zůstává otevřený. Numerická kalibrace, definice významnosti událostí a přesná granularita nepodporovaných cílových bodů se nevymýšlejí.

## 27.24 Rekordy, kombinovatelné filtry a Saved Views — rozhodnutí v84

**[ROZHODNUTO PRO PRE-ALPHA]** Stručný rekord má dostupný žebříček a rozkliknutelnou historii držitelů/podkladů podle 21.3.1. Více filtrů lze kombinovat; například období, tour, kategorie, konkrétní turnaj, země, věková skupina nebo aktivní/retired hráči. Nejde o uzavřený seznam ani povinné nesmyslné filtry u každé metriky. Aktivní filtry i rozsah jsou viditelné, přehled/detail používají stejnou podmínku. Výsledek respektuje skutečná historická data a srovnatelnost pravidel, nikoliv zpětné přeznačení všech starých výsledků podle dnešního nastavení.

**[ROZHODNUTO]** Vlastní filtrovaný pohled lze pojmenovat, uložit a znovu otevřít včetně filtrů a řazení. Využívá již schválený obecný koncept `Saved Views`, nikoliv druhý souběžný systém. Období může být pevné nebo průběžné, například vždy posledních pět sezon. Průběžné období se vyhodnocuje vůči zvolenému dostupnému simulačnímu kontextu, nesmí do minulého pohledu propašovat dnešní/budoucí výsledky. Uložený pohled je nastavení zobrazení; sám nesimuluje, nepřepisuje výsledky a neslouží jako sportovní snapshot.

**[OTEVŘENO / PŘI TESTOVÁNÍ]** Přesný layout, kompletní nabídka filtrů a rekordů, jemné definice metrik a technická persistence Saved Views. Základní schválené chování se znovu nerozhoduje po každém filtru. Viewer zůstává mimo povinný první pre-alpha frontend; historické informační hranice se zachovávají.


## 27.25 Kariérní a sezonní souhrny — rozhodnutí v85

**[ROZHODNUTO PRO PRE-ALPHA]** Profil hráče zpřístupňuje časovou osu a kariérní souhrn podle 21.5. Stručný přehled má rozkliknutelné podrobnosti a odkazy na skutečné historické podklady. Žádná generativní formulace nemá nahrazovat výpočet nebo vymýšlet příčiny událostí.

**[ROZHODNUTO]** Po každé dokončené sezoně vznikne zpětně dostupný sezonní souhrn světa a relevantních sledovaných hráčů/zemí. Příklady obsahu: konečná světová jednička, vítězové hlavních turnajů, výrazné vzestupy/propady, nové rekordy, debuty a retirementy. Označení typu `Největší průlom` musí mít vysvětlitelné kritérium, jehož přesná definice se doladí při testování. Souhrn čerpá ze skutečné historie k odpovídajícímu konci sezony; nepřenáší do starého souhrnu pozdější budoucí výsledky.

**[ROZHODNUTO]** Hlavní stránka obsahuje zjednodušený přehled úspěšnosti zemí a hlavních změn, nikoliv nutně celou tabulku. Podrobné porovnání zemí je po rozkliknutí. Může ukázat počty titulů/finále, hráčů v TOP 10/100 a nejlepšího hráče s řazením a filtry podle tour/kategorie. Nevzniká jeden povinný bodový koeficient úspěšnosti země; porovnávají se konkrétní doložené výsledky. Přesné metriky a layout zůstávají rozšiřitelné.

**[ROZHODNUTO]** Souhrn nabídne porovnání s minulou sezonou i s libovolnou jinou evidovanou sezonou. Stručné změny mohou být přímo v hlavním přehledu, kompletní tabulky a hráčské/turnajové podklady až v detailu. Při změně kategorií či pravidel se označí omezená srovnatelnost; stejný název metriky nesmí skrýt jiný význam. Neúplná nebo nesimulovaná minulost se nepovažuje za nulové výsledky.

**[ROZHODNUTO]** Sezonní souhrny vzniknou i při dlouhé automatické simulaci bez zastavení; po pěti sezonách lze otevřít každý z pěti souhrnů. Souhrn sám simulaci nezastavuje. Případná pauza na konci sezony se řídí týmž existujícím systémem stop rules, nikoliv novým nesouvisejícím přepínačem. Souhrn ani jeho prohlížení nevytvářejí implicitní Save nebo sportovní události.

**[K TESTOVÁNÍ]** Prahy významnosti, přesná kritéria výběru domácí špičky a sezónních analytických označení, detailní filtry a rozložení. Nejde o rozšíření pre-alpha na povinný Viewer, o plný systém Awards nebo dokončenou implementaci těchto nových souhrnů.


# 28. Přehled nyní pevně rozhodnutých základů

Následující seznam je rychlá kontrola nejdůležitějších pravidel potvrzených v tomto konkrétním chatu. Odkazy na FAX Master v §28–29 jsou navigační; autoritativní znění přesunutých pravidel je v [FAX Masteru](FAX_MASTER_VISION.md). Původní čísla položek zůstávají.

**Rozsah tohoto seznamu:** technické schopnosti a bezpečnostní kontrakty jsou Engine invarianty. Sportovní hodnoty, věkové hranice, názvy a cykly soutěží, kategoriální katalogy, bodování, počty, formáty a policy jsou naopak **Official Run defaulty**, pokud daný bod výslovně neříká něco jiného. Jejich uvedení v seznamu „pevně rozhodnutých“ znamená, že jsou pevně rozhodnuté pro svůj rozsah, nikoliv že je engine vnucuje každému Runu.

1. Engine dělá pouze mužský squash a jednotlivé zápasy jsou pouze dvouhry.
2. Viewer je vždy read-only; změny patří pouze do Adminu.
3. Produkt je pro jednoho uživatele bez účtů, rolí a přihlašování.
4. Každý Run má vlastní pevný počet týdnů roku/sezony W a posun, počáteční rok a nastavený rozsah. Earth výchozí 52; FAX předvolba viz FAX Master §3/6.1. Po spuštění kalendář nelze měnit a konec lze pouze výslovně prodlužovat. Prodloužení platí pro všechny branche bez automatického startu či změny již potvrzených simulačních cílů. Detail 3.2/6.9–6.12.
5. Mohou existovat prázdné weeky i neomezený počet souběžných turnajů.
6. Run lze vytvořit úplně prázdný bez Package nebo Setup Package. Obsah může vzniknout ručně nebo jednorázovým importem volitelných balíčků kdykoliv později; absence blokuje pouze operaci, která daná data skutečně potřebuje.
7. Volitelné vestavěné Official FAX balíčky — FAX Master §4.4/14.2.
8. Vestavěné GitHub Runy a zdrojové balíčky jsou read-only; obsah zkopírovaný do editovatelného lokálního Runu lze měnit pouze pro tento Run. Změna zdroje existující Run sama nezmění.
9. Každý Run má neustále jednu `Viewer Branch`; pouze ona určuje, kterou uloženou časovou linii zobrazuje Viewer, ale ostatní branche tím nejsou méně důležité.
10. Branch lze vytvořit z uloženého bodu včetně poloviny turnaje po konkrétním zápase.
11. Názvy branchí jsou v rámci Runu jedinečné a jejich popis je volitelný.
12. Vše archivované lze obnovit. Trvale smazat lze lokální objekt až z archivu po potvrzení.
13. Completed Run se automaticky nearchivuje a lze z něj větvit alternativní historii.
14. Po běžném spuštění aplikace se otevře neutrální `Squash Engine Home` s volbami `Runs / Packages / Test Lab`, souhrny a nedávnými Runy dle v75; samostatný rozcestník Viewer/Admin ani automatické otevření Runu se nepoužívají.
15. Viewer a Runový Admin mají na každé stránce s aktivním Runem vpravo nahoře stálý Run switcher; při změně se podle dostupnosti zachová typ stránky i zvolená sezona/week. Globální stránky bez Runu jej nemají.
16. Viewer standardně otevře nejnovější uložený bod vybraného Runu.
17. Viewer ukáže probíhající week, ale pouze jeho dokončené a uložené části. Budoucí week neukáže.
18. Historický Viewer stav počítá data pouze do konce zvoleného weeku včetně.
19. Neuložené změny z Adminu se ve Vieweru nikdy neprojeví.
20. Vznik prospecta v weeku dosažení generačního věku — §9.2; FAX Master §9.2.
21. Prospect je od té chvíle viditelný v Adminu a v samostatné juniorské Viewer sekci, má profil a je globálně vyhledatelný.
22. **Od v87:** prospect se stane profesionálem samostatným Přechodem mezi profesionály ve weeku určeném hráčskou AI a teprve od něj se smí přihlásit nebo dostat WC (9.2). Historie podle dřívější policy: prospect vstoupí na MSA Tour prvním platným podáním přihlášky do turnaje MSA Tour, i když se nedostane přes cut; u wild card až jejím definitivním přidělením do fieldu, které se považuje za implicitně přijaté bez samostatné accept akce. Pokračuje tentýž profil i trvalá URL. Od v87 je přechod prakticky jistý, ale nevynucený; vzácná kariéra bez přechodu se výslovně zaznamená (9.2). Zdravotní výjimka v72 trvá a od dosažení generačního věku není další pevný maximální vstupní věk. Juniorské mistrovství světa samo vstup nespouští a běžná juniorská zápasová historie se nesimuluje.
23. Počáteční FAX hráči a předhistorie — FAX Master §9.1.
24. Ruční tvorba hráče kdykoliv během Runu — §9.3; výchozí FAX věkové rozpětí viz FAX Master §9.3.
25. Hráč stárne ve svém birth weeku; FAX hranice automatického retirementu a zákaz návratu — FAX Master §12.2–12.3.
26. Inactive a retired jsou odlišné stavy; dobrovolný retirement je možný v kterémkoliv weeku. Výjimečný automatický návrat simulací nebo ruční návrat v Adminu podléhá lifecycle policy; FAX věková hranice — FAX Master §12.3.
27. Engine nepoužívá hráčské licence. Hráči po vstupu na Tour zůstávají v příslušném Official Rankingu, dokud nejsou retired, i jako inactive a s 0 body.
28. Hráči mohou mít shodná jména; rozlišuje je interní ID. Mohou mít přezdívky, handedness, výšku a hmotnost.
29. Locked Players existují; ručně vytvořený hráč je locked, ale lze ho odemknout.
30. Výchozí zápas je BO5 do 11 o dva body, ale formát lze měnit i podle kola.
31. Individuální zápas nikdy nekončí remízou. Podporuje RET, W/O, DQ a neutrální ABN/No Contest.
32. Ukládá se přesné skóre jednotlivých setů a u každého zahájeného zápasu také celková skutečná délka v sekundách. W/O má délku `null`; RET, DQ a ABN po zahájení uchovají skutečně odehraný čas.
33. Tournament Series si zachovává společnou historii přes trvalé `series_id`, i když turnaj změní název, kategorii, místo, week, formát nebo jiný sezonní parametr.
34. Ranking se aktualizuje týdně a po každém dokončeném weeku vznikne během přechodu do dalšího weeku nový oficiální snapshot označený tímto novým weekem, i beze změny.
35. Turnajové body se přidělí až po dokončení celého turnaje nebo jeho formálním terminálním uzavření jako Abandoned, poprvé se objeví v následujícím weeku a jejich výchozí platnost je jeden rok daného Runu (FAX 61 / Earth 52 týdnů); dočasné Suspended je neaktivuje a Admin může dobu platnosti konkrétního turnaje výjimečně změnit s varováním.
36. V každé sezoně se podle jejího právě platného Best N vybírají nejvyšší platné bodové výsledky a žádný turnaj se nepočítá povinně. Výchozí Best N a tie-break Official MSA Rankingu — FAX Master §18.2.
37. Official Ranking je výchozí a Live Ranking dopočítává nejnovější uložený průběžný stav.
38. Historické live rankingové snapshoty se neukládají; vypočítají se z autoritativních dat.
39. Totéž platí pro live H2H, statistiky a rekordy.
40. Globální Viewer search respektuje Run, jeho `Viewer Branch` a časový bod.
41. Retired profily zůstávají trvale ve Vieweru.
42. Ukládání je ruční, včetně výsledků simulace; při odchodu s neuloženými změnami se zobrazí varování.
43. Delší simulace probíhá postupně; lze ji okamžitě pozastavit, bezpečně zastavit po právě zpracovávaném zápase nebo jí naplánovat zastavení v podporovaném budoucím bodě.
44. Run lze kompletně exportovat pouze z posledního uloženého stavu.
45. Prakticky všechny důležité datové oblasti půjdou nějakým způsobem exportovat a importovat, včetně World, Category, Series, Calendar a Setup Packages.
46. Import vždy nejprve projde validací a preview; vestavěná GitHub data jím nelze přepsat.
47. Zobrazované názvy Runů jsou jedinečné napříč aktivními i archivovanými Runy a archiv název rezervuje; skutečnou identitu určuje `run_id`. Konflikt při kopírování nebo importu nabídne upravitelný jedinečný odvozený název a kolizní název nelze uložit.
48. Disciplinární zákazy, suspendace a dopingové případy jsou součástí světa. U entry konfliktů je rozhodnutý odečet bodů a časově omezená Disciplinary Zero podle bodu 253; úplná disciplinární taxonomie a kalibrace se vyřeší později. Samotný nástup zraněného či nemocného hráče ani pozdější zveřejnění stavu se v současném rozsahu netrestá.
49. Team World Championship: FAX periodicita, sestava, snapshot, mimořádné náhrady, technické W/O a tie-break — FAX Master §26.3. Obecný kontrakt Edition `roster_capacity` a `roster_lock_week` viz §26.3 tohoto Masteru.
50. Individuální a týmová mistrovství kontinentů — FAX Master §26.4.
51. Oficiální testovací katalog — FAX Master §14.2. Category Package používá hierarchii `Competition System → volitelný Tour → Category`; tyto entity se mohou historicky měnit, mají stabilní číselná ID a použité identity se nesmějí tvrdě smazat.
52. FAX rozsah detailní simulace — FAX Master §14.3. Jiné Runy mohou použít jiné podporované nastavení a Tournament Lab může plně testovat libovolnou Tour.
53. Klasický turnajový pavouk má kapacitu v mocnině dvou; prázdné sloty jsou BYE a počet seedů je `min(field, max(1, capacity/4))`.
54. Los používá idealizované sloty; seed skupiny se náhodně rozdělují pouze uvnitř povolených sektorů a nenasazení se losují bez ochrany podle země, klubu či H2H.
55. Prvotní BYE obsazují nejvyšší idealizované sloty. Pozdě vzniklé BYE zůstává přesně v uvolněném fyzickém slotu.
56. Objekty Q1, Q2 atd. jsou trvale propojené s konkrétní kvalifikací a lze je přesouvat pouze i s tímto propojením.
57. První verze podporuje pavoukové a skupinové kvalifikace; pavouk je výchozí.
58. Všechny Q pavouky jednoho turnaje mají stejnou kapacitu, používají společné seed vrstvy a BYE vrstvy a každý produkuje právě jednoho hráče do svého Q slotu.
59. Všechny kvalifikační skupiny jednoho turnaje jsou stejně velké, mají minimálně tři hráče, hrají každý s každým jednou a každá produkuje jednoho vítěze do jednoho Q slotu.
60. LL sloty se číslují pořadím vzniku. V pavoukové kvalifikaci určuje LL pořadí nejdříve dosažené kolo a potom rozhodný rankingový snapshot.
61. U uvolněného místa vyhrazeného pro WC mají před běžným zdrojem náhrady přednost stále dostupné WC rezervy. V obyčejném LL workflow po vyčerpání LL následují dostupní původně přihlášení hráči mimo kvalifikaci podle stejného snapshotu; potom před startem BYE, nebo po uzavření náhrad W/O.
62. Slot konkrétního hráče lze nahradit jen do zahájení jeho prvního skutečného zápasu, i když předtím prošel přes BYE. Potom už jej při běžném odstoupení nelze nahradit LL ani rezervou a další soupeř postupuje přes W/O; je-li před prvním zápasem skutečně nahrazen, původní hráč získá nula bodů a nula prize money.
63. Admin může regenerovat mnoho přednastavených i vlastních částí losu s locks, preview a potvrzením; nevalidní stav nelze aktivovat ani uložit.
64. Po prvním zápase hlavního turnaje nesmí automatika kompletně přelosovat pavouk. Admin to může ručně vynutit pouze s výraznými výstrahami a ochranou historie.
65. Každá automatická verze losu má reprodukovatelný draw seed oddělený od náhodnosti Match Enginu.
66. Za jménem hráče se vždy ukazuje relevantní označení; výchozí individuální styl používá například `[11]`, `[Q6]`, `[LL2]`, alternativní skupinový styl `[9/16]`, `[Q]`, `[LL]`.
67. Tvrdá ruční změna hráče po odehraném zápase může buď vynulovat budoucnost, nebo vědomě zachovat a převést výsledky na nového hráče; branch se vždy nabídne, ale není povinná.
68. Turnaj má samostatné Qualification Weeks a Main Draw Weeks; mohou se překrývat, ale kvalifikace musí být vždy dokončena před zahájením Main Draw.
69. Entry proces má Main Entry Window a následný Qualification Entry Window; hráč z hlavního okna kvalifikaci znovu nepotvrzuje a zůstává v ní, dokud se neodhlásí.
70. Každý aktivní entry/draw proces turnaje používá právě jeden efektivní Tournament Ranking Snapshot pro vstup, pořadí, posuny, nasazení a rankingová kritéria LL. Pouze výslovné `Reopen Entry Process` starý proces uzavře a nahradí jej jedním novým snapshotem; původní zůstane historicky dohledatelný.
71. Výchozí Tournament Ranking Snapshot je ranking po `Main Entry Closing Week − 1`; Admin může turnaji nastavit jiný existující snapshot.
72. Hráč přihlášený až v Qualification Entry Window se seřadí podle stejného snapshotu a může se při pozdějším uvolnění místa posunout do Main Draw před níže postavené hráče.
73. Všechny kvalifikační losy a Main Draw se výchozím způsobem vytvoří naráz na začátku Draw Weeku.
74. Výchozí Draw Week je jeden week před prvním Qualification Weekem, nebo před prvním Main Draw Weekem u turnaje bez kvalifikace; lze jej změnit v Adminu.
75. Kvalifikace a Main Draw jsou jedním turnajovým rankingovým výsledkem a dohromady zabírají jedno místo v právě platném Best N. Uvnitř Q i Main Draw se použije jedna hodnota konečného dosaženého stage a obě složky se potom sečtou; nejde o sčítání bodů za každé vyhrané kolo. Q složka úspěšného kvalifikanta je vyšší než Q složka LL.
76. Sezonní rankingová pravidla včetně Best N lze změnit i během sezony; zpětná změna používá obecný branch nebo regeneration workflow od prvního dotčeného bodu.
77. Před začátkem kvalifikace má nejvýše postavený oprávněný hráč Q seznamu přednost při přesunu do volného Main Draw místa. Následná oprava Qualification Draw se řídí jeho právě platnou fází: před Redraw Cutoff úplný redraw, do Draw Freeze případný seed cascade a po Freeze přímé doplnění původního fyzického Q slotu.
78. Každé konkrétní uskutečnění turnaje je Tournament Edition s vlastním `edition_id`, sezonou, weeky a parametry; před startem smí mít jen provisional pořadí a oficiální `edition_number` vzniká podle následujícího pravidla.
79. `edition_number` se přidělí automaticky při první skutečně zahájené rally Edition podle reálného pořadí startu; lze nastavit počáteční číslo a auditovaně opravit kladnou unikátní hodnotu. Vynechaný, zrušený nebo pouze technicky posunutý ročník bez startu číslo nezvýší; po zahájení se započítá i při pozdějším nedokončení.
80. Při plánování nové sezony se aktivní opakující se Series ukazují jako průhledné `Inherited Plans`; uložený Plan či Edition vznikne při editaci, potvrzení, importu, publication nebo první trvalé provozní potřebě. Prohlížení ID nevytváří; k dispozici jsou vytvoření, úprava, přesun, vynechání, odložení rozhodnutí a hromadné vytvoření s preflightem.
81. RET po zahájení je oficiální výhra/prohra a H2H se skutečně odehraným skóre; neodehraný zbytek se nedoplňuje.
82. W/O před zahájením znamená postup bez odehraného zápasu, výhry, prohry a H2H; postupující však odemkne body a případné prize money podle svého následně dosaženého finishing stage.
83. DQ po zahájení se započítá jako výhra/prohra a H2H a samostatná disciplinární policy může odebrat body či prize money. DQ před zahájením dává diskvalifikovanému nula bodů a nula prize money a soupeř postupuje statisticky jako přes W/O.
84. Dočasně přerušený zápas určený k pokračování je `Suspended`; terminální `ABN / No Contest` nemá vítěze, poraženého ani H2H, ale uchová částečné skóre, čas, rally log a vzniklé fyzické následky.
85. RET, W/O, DQ i ABN mají povinnou kategorii důvodu, volitelnou poznámku a kontextovou nabídku v Adminu včetně možnosti `Jiné`.
86. Všechny nenormální výsledkové statusy může vytvářet simulace i Admin; automatické DQ a ABN jsou extrémně vzácné a pravděpodobnosti jsou nastavitelné.
87. Při comebacku z dobrovolného retirementu se znovu započítají stále platné výsledky; během retirementu normálně stárnou a propadlé výsledky se neobnovují.
88. Protected Ranking vzniká pouze při uznané nedobrovolné překážce; výjimečný neúspěšný návrat nemusí dříve nasbíranou absenci vynulovat. Výchozí minimum FAX — FAX Master §18.4.1.
89. Každá sezona má upravitelnou Protected Ranking Policy. Na začátku uznané absence vznikne `PR Case`, který si uloží neměnný snapshot tehdy platné politiky; to je funkčnost enginu.
90. Oficiální FAX počty použití PR podle délky absence — FAX Master §18.4.4; jiná sezona či Run může mít jiné hodnoty.
91. PR nepřepisuje skutečný ranking ani nepřidává body. Ve Vieweru lze vedle skutečného pořadí zobrazit například `(PR 14)` a hráče bez turnaje alespoň 30 weeků vizuálně odlišit.
92. Jedno použití PR se spotřebuje až definitivním přijetím do Main Draw nebo kvalifikace právě díky PR; jedna Tournament Edition spotřebuje nejvýše jedno použití.
93. Skutečný ranking má před PR přednost. Hráčská AI strategicky rozhoduje, kdy PR využije, a Admin může její volbu ručně přepsat.
94. Oficiální FAX lhůta prvního návratu a oddělené prozatímní období čerpání PR — FAX Master §18.4.4.
95. Oficiální FAX soutěže povolující PR a výjimky — FAX Master §18.4.4.
96. Každé podporované nastavení může být `Inherited` nebo výslovný `Override`; Admin ukazuje efektivní hodnotu i její zdroj.
97. Změna nadřazené hodnoty mění pouze zděděné hodnoty. Obnovení dědění i změna nadřazeného nastavení mají dopadový preview a Admin nabízí centrální přehled všech overrides.
98. Běžná úprava turnaje mění jen konkrétní Tournament Edition. Přes rozbalenou Tournament Series lze s editovatelným preview hromadně upravovat Editions a jednorázově mezi nimi kopírovat vybrané vlastnosti.
99. Run má automatický souhrnný stav `Valid`, `Warnings` nebo `Errors`, ale blokování je operation-scoped: chyba blokuje jen operace závislé na nevalidních objektech, nikoliv automaticky každou jinou validní simulaci v Runu.
100. Osobní Admin poznámky lze připojit prakticky ke kterémukoliv objektu, dát jim vlastní barvu a symbol a označit je jako Active/Resolved. Neovlivňují validaci ani simulaci.
101. Oblíbené položky se označují hvězdičkou a globální panel je seskupuje podle Runů. Viewer i Admin vedou také vymazatelný seznam nedávno navštívených položek.
102. Vlastní kombinace filtrů a řazení lze v principu ukládat pod názvem jako Saved Views.
103. Stará uložená verze se nejprve otevře v read-only preview; lze ji prohlédnout, vytvořit z ní branch nebo jí potvrzeně obnovit současnou branch. Před obnovením se aktuální stav automaticky zachová jako checkpoint.
104. Jednotný Undo krok potvrzené hromadné operace až do uložení — §8.3.
105. Více simulací téhož uloženého platného bodu vzniká jako Candidate Branches s různými seedy; potřebný technický checkpoint připraví engine a žádný kandidát se po dokončení automaticky nevybere ani nesmaže.
106. Candidate Branches lze plánovat sekvenčně, po weecích, po sezonách nebo automaticky a se souběžností 1/2/4/Auto, aniž by plán změnil jejich deterministický výsledek.
107. Dlouhé simulace, importy, exporty a validace spravuje Task Center. Zdrojová branch a právě používaná společná data jsou během simulace zamčené proti mutacím, ale lze je prohlížet a s ostatními Runy pracovat.
108. Okamžité pozastavení zmrazí i nedokončený interní výpočet a ponechá branch uzamčenou pro přesné pokračování; bezpečné zastavení nejprve dokončí současný zápas a potom ponechá dosažený stav jako neuložené změny.
109. Compare States umí v principu porovnat dvě branche, verze nebo checkpointy a vypsat jejich rozdíly.
110. Rozhraní má právě češtinu a angličtinu pod jedním globálním přepínačem; vlastní historické názvy se automaticky nepřekládají.
111. Engine používá pouze centimetry a kilogramy; první pre-alpha Admin od v75 používá jeden tmavý motiv bez přepínače `Light / Dark / System`.
112. Současný rozsah je desktopový; důležité stavy jsou kromě barvy vždy odlišené také ikonou, textem nebo jiným znakem.
113. Každá výplata prize money zachovává původní měnu a přepočítává se do uživatelem zvolené reporting currency historickým kurzem příslušného weeku.
114. Relevantní objekty a operace mají v Adminu dohledatelný a filtrovatelný původ, například Built-in, Simulated, Imported, Manual nebo Regenerated.
115. Saved Views lze skrývat; nekompatibilní pohled zůstane ve správci s vysvětlením, ale nezobrazuje se v rychlé nabídce daného Runu.
116. Viewer umožňuje zobrazit současný čas ročně, sezoně nebo oběma způsoby; výchozí je roční zobrazení.
117. Věk lze zobrazit jako celé roky, roky a weeky nebo desetinně; výchozí jsou celé roky.
118. Desetinný věk používá podle potřeby nejvýše tři desetinná místa a vychází z počtu týdnů roku daného Runu.
119. Engine umožňuje historickou změnu reprezentované země (omezení první pre-alpha viz PAQ-143). Konkrétní FAX četnost a prozatímní model eligibility, lhůty, limitu, schvalování a abstraktní simulace — FAX Master §10.3.
120. Výška i hmotnost jsou časově proměnlivé a historický Viewer vždy ukazuje hodnoty platné ve zvoleném weeku.
121. Historický profil ukazuje věk i status hráče platný ve zvoleném weeku a neprozrazuje budoucí změny.
122. Současný rozsah juniorského rankingu a filtrování prospectů — §18.3.
123. MSA Tour a nevýlučnost jejích dílčích Tours — FAX Master §10.3.
124. Postupné zavádění národních mistrovství a prozatímní počáteční rozsah — FAX Master §26.5.
125. Main Draw nemá pevnou maximální délku, ale při délce nad dva weeky vznikne neblokující varování s oranžovým vykřičníkem.
126. Vhodné Admin seznamy umožňují hromadný výběr pomocí checkboxů, společné preview a jeden krok Undo.
127. Viewer i Admin mají globální vyhledávání v navbaru a `Ctrl+K` aktivuje tentýž vyhledávač.
128. Aktuální schopnosti, forma, únava a zdraví jsou oddělené vrstvy. Časově proměnlivý hráčský stav se ukládá historicky a starý week používá tehdejší hodnoty i tehdejší verzi modelu.
129. Skutečný potenciál zůstává ve výchozím Vieweru skrytý (§11.2); FAX potenciálová škála — FAX Master §11.2.
130. OVR je odvozený souhrnný přepočet, jehož váhy se mohou mezi hráči lišit podle predispozic a stylu. Není samostatnou schopností ani přímým rozhodnutím výsledku zápasu.
131. Kariéra nemá jeden povinný pevný `peak_week`; může mít více vrcholů, plateau, poklesů a návratů.
132. Match Engine používá skutečný stav hráčů, zatímco hráčská AI soupeře pouze odhaduje ze scoutingu, výsledků, H2H a pozorování. Může se mýlit, měnit styl i gameplan a pokus o adaptaci nemusí uspět.
133. Hráč může nastoupit s lehčím zraněním či nemocí; stav ovlivní výkon, riziko zhoršení a možnost RET. Objektivní neschopnost před startem vede k W/O a oprávněná zdravotní autorita může start zakázat.
134. Každý Run uchovává verzované nastavení úrovně podrobnosti simulace. První verze může být jednoduchá, dlouhodobým cílem je extrémně detailní simulace; přesné profily a jejich hierarchie jsou odložené.
135. Run se buduje průběžně bez povinného globálního `Setup → Start Run` gate. Každý právě validní zápas nebo jiný dílčí rozsah lze simulovat už od prvních vytvořených objektů; širší simulace vyžadují pouze své vlastní širší prerequisites.
136. Vestavěný GitHub Match Test Lab má read-only baseline a oddělené editovatelné testovací sessions. Historický hráč z jiného Runu se přebírá jako nezávislý snapshot s provenance; test nikdy nemění zdrojový Run, ranking, H2H ani statistiky.
137. Únava je kontinuální stav a přenáší se mezi zápasy, turnaji i weeky; automaticky se na jejich hranicích neresetuje.
138. Admin zná skutečný zdravotní stav. Viewer ukazuje jen tehdy veřejnou či oprávněně odhadovanou informaci a skrytý lehčí problém nemusí zobrazit vůbec.
139. `Inactive` nevzniká automaticky po určité době bez zápasu, ale skutečným rozhodnutím hráče/AI nebo Admina. Dlouhá absence je jen údaj či vizuální signál. První platná Tour přihláška nebo definitivní přidělení wild card do fieldu hráče okamžitě vrátí do `Active`; samostatné přijetí WC se nevyžaduje a běžná přihláška aktivuje návrat, i když se hráč přes cut nakonec do fieldu nedostane.
140. Pád nebo nechtěné zavření zachová neuloženou práci v odděleném Recovery Draftu. Při dalším spuštění ji lze obnovit, nejprve read-only prohlédnout nebo zahodit; recovery samo nic neukládá, nepřepisuje ani nepublikuje do Vieweru.
141. Undo/Redo je více-kroková historie aktuální pracovní relace; potvrzená hromadná operace je jeden krok. Dlouhodobý návrat po ukončení relace nebo ke staršímu uloženému stavu probíhá přes verze a checkpointy.
142. Engine nevynucuje pevnou periodicitu kontinentálních ani jiných soutěží. Konkrétní cyklus a jeho historické změny jsou obsahem příslušného Runu, nikoliv další otázkou funkčnosti enginu.
143. CSV/XLSX import používá opravitelné staging preview bez předčasné mutace dat. Každou chybu přesně lokalizuje a vysvětlí včetně příkladu opravy; bezpečný částečný import dovolí pouze u nezávislých platných řádků a potvrzený zápis je atomický, jeden auditní záznam a jeden krok Undo.
144. Kopírování Runu s neuloženými změnami nikdy potichu nezvolí zdroj. Lze kopírovat poslední uložený stav, nejdříve uložit a kopírovat, vytvořit kopii přímo z pracovního draftu bez uložení originálu, nebo akci zrušit.
145. Kopírování Runu nabízí výchozí úplnou kopii a pokročilý bezpečný výběr podporovaných dat. Engine doplní povinné závislosti, znemožní nevalidní kombinace, předem ukáže obsah i velikost a kopii vždy oddělí novým `run_id` bez živého propojení.
146. Lifecycle Runu tvoří `Working`, `Completed` a `Archived`; povinný přechod `Setup → Active` neexistuje. `Built-in / Local`, `Read-only / Editable` a `Valid / Warnings / Errors` jsou samostatné osy a trvalé smazání je operace, nikoliv stav.
147. Branch lze vytvořit a stav obnovit z kteréhokoliv uloženého platného bodu historie, nejen z checkpointu. Checkpoint je pojmenovaná uživatelská záložka nebo technicky připravený bod obnovy.
148. Admin má centrální interaktivní Historii Runu: přehlednou mapu branchí a bodů divergence propojenou s detailní časovou osou vybrané branche, read-only náhledy uložených bodů a kontextové akce pro porovnání, branch a obnovu.
149. Rozdílné simulované historie branchí se nikdy automaticky neslučují. Lze je porovnat, jednu zvolit jako `Viewer Branch` nebo z nich pokračovat; kompatibilní nastavení či ruční změna se smí přenést jen jako nová výslovná operace s preview a validací.
150. Export Runu nabízí `Úplný archiv`, `Vlastní export` a `Kompaktní snapshot`. Povinné závislosti a společná minulost se doplní automaticky, nevalidní výběr je zakázaný a recovery drafty, cache ani jiné regenerovatelné dočasné soubory se neexportují.
151. Starší podporované schéma Runu se validuje a migruje jako nová lokální kopie bez změny zdrojového souboru; novější nepodporované schéma se bezpečně odmítne s požadovanou verzí. Neznámá data se nikdy tiše nezahazují ani částečně nenačítají.
152. Výchozí `Uložit` zapisuje všechny bezpečně slučitelné neuložené změny. `Uložit vybrané změny` pracuje s logickými balíčky, automaticky doplní povinné závislosti nebo neoddělitelný výběr zablokuje a zbytek ponechá jako neuložený draft.
153. Každé úplné i částečné uložení je atomické, vytváří jednu obnovitelnou verzi, automatický souhrn a auditní událost; název či poznámka verze jsou nepovinné.
154. Engine nemá umělý limit velikosti Runu, branche, historie ani počtu uložených verzí a nic kvůli interní kvótě automaticky nemaže. Sdílená minulost, verze a historie používají rozdílové ukládání, deduplikaci a bezztrátovou kompresi.
155. Admin ukazuje skutečnou fyzickou velikost celého enginu, Runů, branchí a datových oblastí. U branche rozlišuje vlastní a sdílená data i prostor, který by její odstranění skutečně uvolnilo.
156. Při vysoké spotřebě nebo malém volném prostoru engine neblokujícím oranžovým vykřičníkem varuje a navrhne konkrétní úspory s odhadem uvolněného místa. Ztrátové čištění nikdy neproběhne bez výběru a potvrzení uživatele.
157. Pokud pro bezpečné dokončení a případný návrat není dost fyzického místa, engine zablokuje pouze dotčené uložení, simulaci, import, export nebo jinou operaci a ukáže potřebnou a volnou kapacitu. Při nízkém, ale dostačujícím prostoru pouze varuje.
158. Checkpointy se automaticky nevytvářejí periodicky po zápasech či weecích. Ruční pojmenovaný checkpoint lze vytvořit kdykoliv a automatický bezpečnostní checkpoint vzniká pouze před operací, která může nahradit či odstranit uložený stav nebo budoucnost.
159. Základní sportovní taxonomie Category Package je obsahově nezávislá na World Package a nevyžaduje jeho země ani regiony. Případné reference navazujících Series nebo Calendar dat na World či Category objekty používají měkké unresolved vazby a neblokují samotný import.
160. Branche jednoho Runu mohou mít po odvětvení rozdílné kalendáře, Tournament Editions, výsledky, rankingy, hráčské stavy i pravidla. Sdílejí `run_id` a společnou minulost, ale každá má vlastní `branch_id`; kvůli alternativnímu kalendáři není potřeba nový Run.
161. Tentýž `player_id` může mít v různých branchích jiné atributy a další časové stavy. Ruční atribut lze nastavit od konkrétního weeku s následným běžným developmentem, nebo jeho hodnotu výslovně uzamknout do odemčení; zásah nese původ `Manual`.
162. Obsah zkopírovaný z případně použitých Packages se stává nezávislou součástí Runu; jeho pozdější historické změny platí pouze v upravované branchi. Přenos do dalších vybraných branchí je samostatná operace s preview a validací.
163. V jednom Runu je právě jedna `Viewer Branch`, která pouze určuje zobrazenou uloženou časovou linii. Není důležitější než ostatní branche a neexistuje žádná `Official Branch`; technický ukazatel je `viewer_branch_id`.
164. Simulaci lze `Pozastavit okamžitě` i uprostřed interního výpočtu zápasu se zachováním přesného stavu pro pokračování, `Bezpečně zastavit` po dokončení právě zpracovávaného zápasu nebo jí přes `Naplánovat zastavení` zvolit budoucí zápas, kolo, turnaj, week, sezonu či jiný podporovaný konzistentní bod. Naplánovaný cíl lze změnit či zrušit a bez něj simulace doběhne do původně zvoleného konce.
165. Při zavírání okna během dlouhé simulace jsou možnosti `Pokračovat na pozadí`, `Bezpečně zastavit a zavřít` a `Nezavírat`.
166. Běh na pozadí, stav v oznamovací oblasti a bezpečné ukončení — §17.5.
167. Konfliktní změny při běžící simulaci a bezpečné alternativy — §17.5.
168. Opětovné připojení Task Center a bezpečná obnova po pádu — §17.5.
169. Současná verze používá jedno hlavní okno aplikace. Nemá samostatný rozcestník Viewer/Admin; běžnou úvodní stránkou je neutrální `Squash Engine Home` s globálními vstupy `Runs` a `Packages` a automaticky se neotevírá žádný Run.
170. Na Run-scoped stránkách obsahuje globální kontextová skupina ve Vieweru `Run → Čas → Viewer/Admin` a v Adminu `Run → Branch → Čas → Viewer/Admin`. Viewer volič branchí nemá a vždy zobrazuje `Viewer Branch`; globální stránky bez Runu tuto skupinu nemají.
171. Jeden společný ovladač sezony/weeku mění pouze prohlížený časový kontext, nikdy stav simulace. Viewer dovolí jen skutečně zobrazitelné body, zatímco Admin může otevřít také podporovaný budoucí week pro plánování.
172. Rychlé voliče Runu a branche ukazují nejvýše pět položek včetně aktuální, upřednostní oblíbené a doplní nedávné. `Všechny Runy` a `Všechny branche` vedou na samostatné úplné stránky; Branch switcher existuje pouze v Adminu.
173. Úplná stránka `Všechny Runy` používá široké řádky pod sebou. Kliknutí na Run nabídne otevření jeho `Viewer Branch` na běžné hlavní stránce Adminu, otevření úplné stránky branchí nebo otevření ve Vieweru.
174. Skrývací levý Admin sidebar — §27.9.
175. Viewer Admin sidebar nepoužívá. Každý právě otevřený veřejný web má vlastní stálý vodorovný navbar s rozbalením podstránek po najetí i s dostupnou obsluhou kliknutím a klávesnicí.
176. Viewer je read-only prostředím více samostatných fiktivních webů nad stejným Runem a časem (§23.5); FAX weby a jejich značky — FAX Master §23.5.
177. Společné Viewer logo vlevo nahoře otevírá rozcestník dostupných veřejných webů současného Runu; vedlejší logo právě otevřeného webu vede na jeho homepage. Obě akce zachovají Run i season/week.
178. Historická MSA homepage — FAX Master §23.6; obecný zákaz future leaku viz §23.6.
179. Přepnutí Viewer/Admin se pokusí zachovat Run, sezonu/week, objekt a odpovídající podstránku. Viewer vždy použije současnou `Viewer Branch`; při chybějícím protějšku otevře nejbližší smysluplnou stránku s vysvětlením a teprve poté hlavní stránku cílového módu.
180. Pod season/week ovladačem je ve Vieweru stav `PRESENT` nebo `PAST` a v Adminu `PRESENT`, `PAST` nebo `FUTURE`. Kliknutí na neaktuální stav vrátí pouze prohlížený kontext do současného bodu a nikdy nezmění simulaci.
181. Hlavní stránka Runového Adminu se nazývá `Home`, nikoliv Dashboard. Je nejvyšším souhrnem vybraného Runu a branche; vlastní simulační řízení a hluboké nástroje patří primárně na své specializované stránky.
182. Admin má oddělený `Global Admin` scope bez Runu, branche a weeku a `Run Admin` scope se všemi Runovými ovladači.
183. Na globálních Admin stránkách Viewer nelze otevřít: volba je viditelná, ale neaktivní s vysvětlením `Nejdříve otevři Run`, a aplikace nikdy skrytě nepoužije minulý Run. Do Vieweru se vstupuje přes `Runs → vybraný Run → Otevřít ve Vieweru`.
184. Zdrojové World, Category, Series, Calendar a Setup Packages mají vlastní globální Admin správu. Jejich editace musí být jednoznačně oddělená od editace nezávislého obsahu uvnitř Runu.
185. V Adminu vede logo Squash Engine na globální kořen. V Runovém scope je vedle něj obecná Run ikona s názvem současného Runu, která vede na jeho `Home`; na globálních stránkách druhý prvek chybí.
186. Všechny Runy mohou používat stejné obecné Run logo/ikonu; samostatné vlastní logo pro každý testovací nebo běžný Run není vyžadované.
187. Kontextový Admin sidebar a oddělení scope — §27.9.
188. Run Admin sidebar se při najetí dočasně vysune jako vrstva nad stránkou, při najetí na kategorii rozbalí její stránky svisle dolů, drží otevřenou nejvýše jednu kategorii a zvýrazňuje aktivní cestu.
189. Sidebar lze připnout natrvalo; volba se na zařízení zapamatuje. Dočasné otevření má ochranné zpoždění proti nechtěnému zavření a automaticky ukáže kategorii současné stránky.
190. Run Home má dva segmentované ukazatele: nastavený počet sezon celého Runu a W týdnů současné sezony, vždy s jasně označenou aktuální pozicí.
191. Engine důsledně odděluje World Event Log světových faktů, Audit Log změn dat a provenance, Task Center běžících či dokončených operací a Notification Center věcí vyžadujících Adminovu pozornost.
192. World Event Log tvoří trvalou chronologickou historii konkrétní časové linie a dovoluje dohledat, jak a proč vznikl současný stav. Přečtení, skrytí nebo odstranění upozornění nikdy nesmaže jeho zdrojovou událost, audit, úlohu ani validaci.
193. Notification Center přijímá automatická systémová upozornění a uživatelské watchlisty hráčů, zemí, turnajů, branchí a dalších podporovaných objektů s volitelnými triggery.
194. Opakující se informace a varování se seskupují do rozbalitelných položek; kritické problémy zůstávají jednotlivě viditelné.
195. V celém Adminu platí stejný systém: modré `i` pouze informuje, oranžový vykřičník neblokujícím způsobem varuje a červený vykřičník zablokuje nebo bezpečně zastaví pouze dotčenou operaci či branch. Každý stav současně obsahuje text příčiny, dopadu a možností opravy.
196. Přístup a scope filtry Notification Center — §25.6.
197. Viewer nezobrazuje technická upozornění, interní validaci ani Audit Log. Jeho veřejné zprávy vycházejí pouze z tehdy veřejné části World Event Logu bez future leaku.
198. Trenéři, podpůrné týmy, agenti a tréninková centra se nesimulují jako samostatné entity, bonusy ani vztahy. Abstraktní development nebo příprava hráče tím nejsou zakázané.
199. Viewer i Admin budou na různých kontextových stránkách zobrazovat velké množství historicky správných rekordů; jejich zdrojem zůstávají autoritativní data příslušné branche a weeku.
200. Každý hráč používá vlastní individuální AI a může se ve stejné vnější situaci rozhodovat jinak; první verze může být jednoduchá a přesné chování se bude kalibrovat až nad fungující simulací.
201. Automatické veřejné zprávy MSA — FAX Master §23.6; výhradně z veřejné strukturované části World Event Logu platné v daném čase. Zpráva není samostatným zdrojem pravdy a nesmí vytvářet future leak.
202. Přechod do nového weeku provádí samostatný automatický `Week Transition`, který se nepočítá mezi Simulation Slots. Aktivuje nové turnajové body, vytvoří Official Ranking nového weeku, provede narozeniny a příchod prospectů při dosažení generačního věku a připraví jeho počáteční stav.
203. Součástí každého Week Transitionu první verze je `Weekly Player Development Update`. Používá hráčův stav a historii známé nejpozději do konce právě skončeného weeku, nikdy však informace z nově otevíraného nebo budoucího weeku. Může atributy zlepšit, zhoršit nebo ponechat stejné a nové hodnoty platí od prvního slotu následujícího weeku. Únava, zdraví ani jiné kontinuální stavy se přechodem automaticky neresetují.
204. Každý week první verze má jednu globální chronologickou osu s proměnlivým počtem Simulation Slots. Události stejného slotu jsou současné, používají společný vstupní snapshot a jejich technické pořadí nesmí změnit jejich vstupy; další slot začne až po platném vyřešení všech událostí současného slotu.
205. `Simulate Next Slot` dokončí všechny zbývající události nejbližšího neuzavřeného globálního slotu. Dělené `Simulate Next Match` dovolí vybrat pouze jiný nevyřešený současný zápas bez nesplněné schedule dependency; pozdější zápas téhož Match Day Slotu nelze přeskočit, pokud musí číst následky dřívějšího.
206. `Season Transition` je speciální rozšíření Week Transitionu při přechodu z posledního Season Weeku `W` do Weeku 1, nikoliv druhé hodiny ani normální slot. Dokončí se jen po platném terminálním vyřešení všech povinných událostí uzavírané sezony; červený problém blokuje pouze tento přechod a označí příčinu.
207. Nové sezonní policy se při Season Transitionu aktivují atomicky bez tichého přepočtu staré sezony. Resetují se pouze výslovně season-scoped hodnoty; kontinuální hráčské a historické stavy pokračují. Uzavření vytváří lehký `Season Closure Marker`, ne kopii světa.
208. Všechny sezony nastaveného rozsahu Runu lze plánovat dopředu pomocí úsporných virtuálních `Inherited Plans`; virtuální výskyt je před materializací adresovaný deterministickým klíčem a nemá ID. Uložený Plan dostane stabilní `edition_plan_id`, Edition odlišné `edition_id`; triggerem je editace, potvrzení, import, publication nebo první trvalá provozní potřeba včetně simulace či Season Transitionu.
209. Budoucí kalendář rozlišuje scopes `Only this Edition` a `From this season onward`. Druhý mění pouze zděděné budoucí plány; individuální overrides chrání impact preview. Budoucnost aktivní sezony je editovatelná a minulost používá obecný branch/history workflow.
210. Tournament Edition má ze skutečných událostí odvozený hlavní lifecycle, detailní komponentní stavy a z nich vypočtený veřejný `Public Stage`. Viewer vidí jen tehdy veřejně důležité fáze, Admin také interní deadlines, freezes, dependencies a chyby.
211. Neúplný Draft lze uložit. Chybějící pole neblokují nesouvisející práci, ale přechod do Scheduled, otevření entries, los nebo simulace vyžadují své platné prerequisites a případně zobrazí červený operation-scoped problém s opravou. Ranked Edition bez úplné bodové tabulky zůstává neveřejným Admin Draftem; prize money publikaci první verze neblokují.
212. Každá Tournament Edition má historicky platný `announcement_week`. Do jeho aktivace při Week Transitionu a vzniku veřejného World Eventu ji zná pouze Admin; Viewer ani hráčská AI nesmějí skrytou informaci použít. První verze používá pro Viewer i všechny hráče stejné veřejné datum.
213. `announcement_week` se dědí z explicitního Edition override, jinak z Tournament Series a nakonec z typického fallbacku kategorie. Musí být alespoň jeden celý week před nejčasnější provozní událostí Edition; interní tvorba Draftu se nepočítá.
214. Veřejně podstatná změna již oznámené Edition vytváří nový `Tournament Update`; do jeho publication weeku platí poslední veřejná verze. Odůvodněný `Emergency Update` může být při skutečně mimořádné události zveřejněn okamžitě a nesmí obcházet běžné pravidlo.
215. Všechny hráčské entry volby jednoho decision slotu používají společný zmrazený startovní snapshot a použijí se společně až na konci slotu. Technicky později zpracovaný hráč nevidí rozhodnutí jiného hráče ze stejného slotu.
216. Každá vícezáznamová operace nebo kauzálně či konfliktně propojený batch se nejprve vypočítá a zvaliduje ve staging vrstvě a potom se commitne celý, nebo vůbec. Nezávislé skupiny stejného slotu mohou podle novějšího bodu 361 commitnout odděleně. Retry stejné neúspěšné skupiny se stejnými vstupy reprodukuje kandidátní výsledek a lokální oprava bezdůvodně nepřehodí kauzálně nesouvisející rozhodnutí; úplný seed contract tím není uzavřený.
217. `Tournament Entry/Application` je samostatný historický objekt se status history, časem a původem. Staré stavy se nepřepisují ani nemažou a Viewer v minulosti vidí jen tehdy veřejné informace.
218. První verze Match Enginu simuluje každý zápas rally po rally, nikoliv shot-by-shot. Jedna rally prochází `Rally Setup`, skrytým vývojem kontroly a tlaku, terminálním incidentem a oficiálním vyřešením s následky.
219. Každá rally odděluje dopad na skóre, oficiální rozhodnutí a sportovní příčinu; u sportovní příčiny se navíc samostatně ukládá fyzický terminální mechanismus a kontext typu clean winner, forced error nebo unforced error.
220. Skrytý průběh rally používá pět stavů od silné kontroly hráče A přes neutral až po silnou kontrolu hráče B, může mezi nimi vícekrát přejít a počítá individuální asymetrickou zátěž obou hráčů. Nejde o veřejný `Surprise Score`.
221. První verze používá tři dynamické fyzické bary `Explosive Stamina`, `Rally Stamina` a `Match Stamina`. Jejich kapacita, aktuální naplnění a recovery se odvozují z podkladových atributů a aktuálního stavu; nejde o tři další samostatně authorované dlouhodobé schopnosti.
222. Dlouhodobá `Fatigue` ovlivňuje výchozí dostupnost tří fyzických barů, ale není čtvrtým zápasovým barem. `Health / Injury State` je rovněž samostatná vrstva. Detailní trénink a mapování podkladových atributů do barů zůstávají odložené nebo otevřené.
223. Stamina se přepočítá po každé rally, dopad vyčerpání je spojitý a nelineární a začátek zápasu nic automaticky neresetuje. Kompaktní rally log ukládá po každé rally všechny tři aktuální stavy obou hráčů.
224. Match Engine zná skutečný fyzický stav; hráčská AI vlastní stav pouze vnímá a soupeřův odhaduje. Před rally volí základní úsilí a během skrytého průběhu je může měnit, přičemž úsudek i provedení mohou selhat.
225. Podání je samostatnou součástí Rally Setupu, ale má squashově malou váhu: uchovává servera a service box, jednoduchou volbu přístupu, možný fault a spolu s returnem pouze nastavuje počáteční kontrolu.
226. První verze používá správné zjednodušené `No Let / Yes Let / Stroke`; skutečně uplynulý čas mezi rally ovlivňuje recovery. Od v60 běžná mezera vzniká kauzálně z připravenosti obou hráčů, rozhodčího a kurtu a zahrnuje individualizované i taktické tempo na podání a returnu s minimálním conduct resolverem. Chyby rozhodčích, detailní review, okrajové interference a individuální profil rozhodčího patří do pokročilejší verze.
227. Squash Engine bude obsahovat hráčské rivality. Automatická detekce, vícečlenné a překrývající se vztahy, skóre, životní cyklus, ruční doplnění a přesné Viewer umístění zůstávají směry o síle uvedené v kapitole 21.2.1.
228. Best N je samostatně konfigurovatelné pro každou sezonu; default další sezony převezme efektivní Best N předchozí sezony (§18.2). První sezona FAX — FAX Master §18.2.
229. Každý hráč má jednu společnou aktuální Form. Aktualizuje se po každém skutečně odehraném zápase, ovlivní už další zápas stejného turnaje a vychází z kvality výkonu vzhledem k soupeři a očekávání, nikoliv pouze z výhry či prohry.
230. Kontinuita Form a návrat k normálu při Week Transitionu; kalibrace otevřená — §11.5.
231. Krátkodobý účinek Form bez přepisu atributů; bez samostatného Match Momentum — §11.5.
232. W/O a DQ před startem formu nemění; RET a DQ po startu započítají pouze skutečně odehraný výkon s vahou podle množství dat. `Suspended` odloží přepočet do obnovení nebo definitivního ukončení a po dohrání či terminálním ABN se odehraný výkon započítá právě jednou; disciplinární důvod se do sportovní formy nemíchá.
233. Engine truth Form a omezený odhad hráčské AI — §11.5.
234. Zdravotní rozhodnutí během zápasu a po přestávce — §11.5.
235. Zdravotní přestávka je konfigurovatelným pravidlem soutěže. Oba hráči během skutečně uplynulého času používají vlastní běžnou stamina recovery, ošetřovaný nedostává automatický stamina bonus a ošetření působí na samostatný Injury State. Výchozí délka FAX — FAX Master §11.5.
236. Nominální přestávka mezi gamy/sety je konfigurovatelným pravidlem zápasu. Stamina se během skutečně uplynulého času pouze obnovuje a žádná stamina, zranění ani dlouhodobá fatigue se na hranici gamu neresetuje. Výchozí délka FAX — FAX Master §11.5.
237. Autoritativní zápasová časová osa ukládá skutečnou mezeru před každou další rally, každou přestávku mezi gamy samostatně a zdravotní událost včetně délky přestávky a následného `pokračovat / RET`; celková délka zápasu vzniká ze všech těchto událostí a rally.
238. První verze obsahuje Match Reconstruction: ručně zadaná fakta jsou závazné constraints, Builder podporuje kombinace přesných hodnot, rozsahů, minim a maxim a odděluje Pre-match Form, Match Performance a odvozenou Post-match Form. Validace používá globální oranžovou/červenou závažnost; přesný katalog a prahy zůstávají otevřené nebo pouze směrem.
239. Admin si pro každou Match Reconstruction nastaví počet kandidátů. Všechny se nejprve ukážou v kompaktním přehledu, každý lze otevřít v úplném read-only Admin detailu a pouze výslovně vybraný kandidát se stane autoritativní historií a zdrojem následků.
240. Country Model V1 používá šest ručně authorovaných ratingů `1–10` s nejvýše jedním desetinným místem: Squash Popularity, Squash Access, Development Quality, Competition Quality, Elite Support a Squash Tradition, každý s významem vymezeným v kapitole 5.3.
241. Population Timeline, Area, Region, Travel Region, Timezone Area a případný Court Count jsou faktická data oddělená od ratingů. Effective Squash Pool, Competitive Depth, Talent Discovery Rate, Professional Conversion Rate a Current Country Strength jsou naopak časově a branchově odvozené hodnoty, nikoliv další ruční ratingy.
242. Země ovlivňuje sampling a conversion, nikoliv vrozený talent nebo národní bias — §5.3.
243. Kategorie hráčských atributů jsou pouze organizační a samy nejsou simulačním souhrnným atributem. Historický zápas uchovává použitou verzi atributového a simulačního modelu; konkrétní pracovní katalog první verze zůstává prozatímní.
244. Každá rally podle svého Rally Setupu a situace používá vlastní váženou podmnožinu relevantních jednotlivých atributů, nikoliv stejný průměr všech schopností; tím nevzniká shot-by-shot simulace.
245. První verze používá dynamické mentální bary Current Focus a Current Confidence aktualizované po každé rally. Focus reaguje rychleji, Confidence pomaleji a oba se na začátku zápasu nově odvodí z aktuálního hráčova stavu místo přímého převzetí konečných čísel z minulého zápasu.
246. Admin v běžném Runu i Match Test Labu podporuje `Simulate Next Rally`, `Simulate Game` a `Simulate Rest of Match`; všechny pokračují z přesného současného stavu a po každé rally lze zobrazit rozhodnutý interní detail bez simulace jednotlivých úderů.
247. Před `Simulate Game` a `Simulate Rest of Match` vzniká automatický dočasný návratový bod. Pracovní zápas uchovává jejich časovou osu a po návratu a nové simulaci ponechá původní cestu dočasně dostupnou pro porovnání.
248. Auto Play postupuje jednu rally za druhou, má nastavitelnou rychlost, lze jej pozastavit a sám se zastaví na konci gamu nebo při mimořádné události. Uložený dokončený zápas lze stejným principem pouze přehrát v read-only Match Replay bez nové simulace; Viewer vidí veřejné a Admin interní informace.
249. První verze Vieweru (mimo první pre-alpha akceptaci) obsahuje základní samostatný web Scores se zápasy, výsledky, veřejnými statistikami a Replayem (§23.9). FAX soutěže v cílovém veřejném rozsahu — FAX Master §23.9.
250. Match Reconstruction řadí kandidáty výchozím způsobem podle nalezení; významová editace vytváří novou constraint a kandidáta až po tlačítku a do potvrzení zachovává původní preview. Autoritativní zůstane jen potvrzený validní kandidát. Dříve popsané vynucení/nejbližší kandidáti/změna podmínek nejsou schváleným povinným pre-alpha katalogem řešení; od v71 se potřeba a chování rozhodnou testováním podle PAQ-104/106. `p`, směrové `δ` a bezsměrové `α` nejsou tatáž veličina; přesná matematika zůstává otevřená.
251. V každém nakonfigurovaném entry decision slotu hráčská AI společně přehodnotí všechny tehdy známé turnajové možnosti, může změnit přihlášky i priority a nesmí rozhodovat izolovaně podle technického pořadí turnajů. Po dokončení slotu se aktuální předběžný entry list zveřejní AI i Vieweru; rozhodnutí uvnitř běžícího slotu zůstávají do společného commitu skrytá.
252. Počet souběžných přihlášek nemá pevný strop. Po relevantní uzávěrce engine varuje a podle závažnosti vyhodnotí konflikt. Dva turnaje téhož weeku nejsou plošně zakázány; rozhoduje skutečná dostupnost a travel, přičemž proveditelnost neruší disciplinární následky.
253. Entry provinění může vést k odečtu bodů, Disciplinary Zero nebo kombinaci. Každá nula po vlastních `X` weeků povinně zabírá jedno místo v Best N, poté nezávisle zanikne; více nul se skládá a Admin může jejich délku změnit. Přesné sazby a délky jsou otevřené.
254. Admin může ručně zasáhnout do každého produktově modelovaného pravidla, stavu, rozhodnutí AI a autoritativního údaje. Smí vědomě porušit běžnou sportovní policy jako označenou výjimku, ale nesmí uložit vnitřně nemožný či poškozený stav; související změny tvoří atomický, branchově a časově správný Manual Override s Audit Logem.
255. Ruční přihláška má jednorázový nebo uzamčený režim s auditem. Prokázané zranění/nemoc odstraňuje příslušnou sankci; skutečnou dostupnost řeší 13.6.
256. Nové rozhodnutí v70 nahrazuje povinný plošný Week Tournament Lock: po vyřazení lze stihnout druhou akci i ve stejném weeku, ale engine kontroluje skutečné zápasy, přesun a podezřelý či disciplinární průběh.
257. Still Competing zachovává omluvené řešení správně označené podmíněné účasti. Turnaj automaticky nepřesouvá zápasy podle osobního kalendáře; explicitní Admin výjimka se audituje.
258. Final Commitment Deadline odlišuje závazek a jeho pozdní změny; po odstoupení sám nezamyká celý week. Přesný timing a číselné sankce zůstávají otevřené.
259. Proveditelný přesun v první verzi automaticky vytváří `Low / Medium / High Travel Load` podle hrubé vzdálenosti a dostupného času. Bez nového baru dočasně přidává Fatigue, omezuje recovery, snižuje počáteční naplnění tří stamina barů, odeznívá odpočinkem a nemění trvalé atributy.
260. Každá Tournament Edition první verze má zjednodušený Round/Match Schedule: jedno kolo dostane jeden `Match Day Slot` nebo rozsah denních slotů, konkrétní zápasy se přiřadí do dnů a uvnitř dne mají uložené pořadí bez přesných časů. Tato jednotka není globálním Simulation Slotem ani entry/draw procesním oknem.
261. Qualification i Main Draw mají samostatně tři repair fáze. Před `Redraw Cutoff` se dotčený los celý přelosuje, od tohoto cut-offu do `Draw Freeze` se používá seed cascade a od Freeze se doplňuje přímo uvolněný fyzický slot. Redraw Cutoff začíná předposledním a Draw Freeze posledním procesním oknem příslušného losu.
262. Všechny odchody, posuny, WC/RWC změny, LL sloty a náhrady téhož procesního okna se počítají atomicky ze společného pre-window stavu; technické pořadí zpracování nesmí změnit sportovní výsledek.
263. Seed cascade je tier-aware a zachovává vyváženost seed sektorů. Seed 2 po odchodu seedu 1 nezíská číslo 1, přesunutí seedy si ponechají původní čísla a nejvýše postavený oprávněný nenasazený hráč uzavře cascade povýšením do uvolněné seed struktury; jeho původní slot dostane běžnou náhradu.
264. Běžné odhlášení nenasazeného hráče prostřední seed-cascade fázi samo nespouští. Po Draw Freeze náhradník vždy vstupuje do konkrétního fyzického slotu bez převzetí seed čísla nebo entry statusu původního hráče a Freeze sama náhradu před hráčovým prvním skutečným zápasem nezakazuje.
265. Uvolněnou WC alokaci dostane před běžným náhradním zdrojem dostupná Reserve Wild Card. Její `Available` status trvá až do skutečného využití, odstoupení nebo ztráty eligibility; po vyčerpání WC rezerv se použije normální replacement workflow dané fáze.
266. Vstoupí-li držitel WC přímo podle Tournament Ranking Snapshotu, WC se mu automaticky odebere a může přejít na další rezervu, ale historický entry objekt jeho původní WC trvale pamatuje. Definitivní přidělení WC je implicitně přijaté a samostatná accept akce neexistuje.
267. Lucky loser v původním seed slotu — §15.8.
268. BYE ani přímé pozdní vložení náhradníka do vyššího kola samy neodemknou vyšší rankingovou hodnotu. Prohra nebo RET v prvním skutečném zápase znamená v dané draw složce body prvního kola; první skutečná výhra odemkne další hodnoty. Prize money se naproti tomu řídí skutečným finishing stage a W/O je výslovná postupová výjimka z tohoto unlocku.
269. Ranked výsledek Qualification + Main Draw zabírá jedno místo v Best N. Každá draw složka přidělí jednu hodnotu za konečný dosažený stage, tyto dvě hodnoty se sečtou a Q složka úspěšného kvalifikanta musí být vyšší než Q složka LL; body se nesčítají po jednotlivých výhrách.
270. Každá Tournament Edition první verze je `Ranked` nebo `Unranked`. Běžná Edition vzniká jako Ranked, bodová kategorie status neurčuje a Admin ji může výslovně označit Unranked; Package může konkrétní typ přednastavit jako `Unranked Only`, který v žádné Edition nelze změnit na Ranked.
271. Ranked Edition potřebuje před oznámením, zveřejněním hráčům, entry rozhodováním a simulací úplnou bodovou tabulku. Neúplná smí existovat jen jako neveřejný Admin Draft a hráčská AI používá zveřejněné bodové hodnoty při výběru turnajů; prize money tento publikační gate první verze neovlivňují.
272. Bodová tabulka Tournament Edition vychází z konfigurace její kategorie pro konkrétní sezonu. Při vytvoření nové sezony se tabulka každé pokračující kategorie předvyplní efektivní tabulkou bezprostředně předchozí sezony a lze ji pro novou sezonu samostatně změnit bez přepsání historie.
273. Prize money jsou v první verzi všude nepovinné a povinnými se mají stát až v některé další verzi. Pokud nakonfigurované jsou, engine už v první verzi vede výplaty, historii, sezonní i kariérní součty a všechny odvozené finanční výstupy.
274. Chybějící prize money znamenají `Not configured / Unknown`, nikoliv nulu. Částečná tabulka neblokuje simulaci: známé výplaty se spočítají, neznámé zůstanou Unknown, celkový prize pool je `Incomplete / Unknown` a hráčská AI neznámou částku ignoruje.
275. Každé vyplněné stage pole udává částku pro jednoho hráče a každá známá pozdější Qualification/Main Draw hodnota musí být přísně vyšší než každá známá dřívější; jsou-li obě hodnoty zadané, Main Draw R1 je proto vyšší než nejvyšší Q výplata. Celkový prize pool je součet částky stage násobené počtem hráčů, kteří v něm skončili, napříč Q i Main Draw.
276. Hráč vyřazený v kvalifikaci dostane Q výplatu svého konečného stage. Kvalifikant nebo LL postupující do Main Draw dostane pouze jednu výplatu podle konečného Main Draw stage a Q prize money se nepřičítají; nahrazený hráč před prvním zápasem a hráč s DQ před startem dostanou nulu, zatímco DQ po startu může mít samostatný disciplinární forfeit.
277. Ranked/Unranked status před prvním zápasem — §13.8.
278. Od prvního skutečného zápasu je běžná změna statusu uzamčená. Jen mimořádné rozhodnutí FAX smí odebrat `Ranked → Unranked` s důvodem, veřejným updatem, Audit Logem a přepočtem; opačný směr je zakázaný. Po dokončení se body odstraní až od účinného bodu rozhodnutí a historické snapshoty, losy ani tehdy známé události se nepřepisují.
279. Unranked Edition nemá MSA body ani Best N výsledek, ale její zápasy plně ovlivní stamina, fatigue, health/injuries, formu a development a vedou se v titulech, historii, statistikách, rekordech a H2H.
280. Hráčská AI při volbě Unranked turnaje počítá s nulovým bodovým přínosem, ale může jej zvolit kvůli prestiži, prize money, titulu, reprezentaci nebo jiné motivaci; přesné váhy jsou otevřené.
281. Cancelled před skutečným startem nevytváří body, prize money ani titul a uvolní dotčené přihlášky a časové závazky bez sankce; důvod a historie zůstávají.
282. Uvolnění hráče po Cancelled Edition neobchází entry, deadline, freeze ani replacement pravidla jiné akce; může do ní vstoupit jen tehdy, když to její normální workflow ještě dovoluje.
283. `Postponed` zachovává stejné `edition_id` a historii a změnu schedule ukládá časově verzovaně. Již uzamčené oficiální `edition_number` zůstane; před prvním skutečným zápasem je pořadí jen provisional a může se změnit. Přihlášky zůstávají, ale všichni hráči mohou kvůli novému termínu znovu rozhodnout nebo bez sankce odstoupit.
284. Režim odkladu `Preserve Field & Draw` — §13.2 (Postponed).
285. Režim odkladu `Reopen Entry Process` zruší budoucí los, nastaví nové deadlines, vytvoří nový Tournament Ranking Snapshot a turnaj znovu vylosuje bez změny identity Edition. Mezi režimy není pevný počet weeků; FAX/Admin jej výslovně zvolí s impact preview.
286. Již zahájený turnaj s reálnou možností pokračování může být dočasně `Suspended`: výsledky a přesný rozpracovaný stav se zachovají a další turnajová simulace se zastaví do obnovení.
287. Obnovení rozpracovaného zápasu a zachování historie i kontinuity stavů — §13.2 (Suspended).
288. Dlouhé Suspended období nezamyká všechny mezilehlé weeky. Při obnovení se dostupnost hráčů a travel vyhodnotí podle skutečného schedule.
289. RET, Default a ABN při obnově zápasu — §13.2 (Suspended).
290. U formálně Abandoned Edition zůstávají dokončené zápasy oficiální ve statistikách a H2H. Bez platného finále nevzniká automatický šampion ani titul, ale FAX může výslovně přiznat mimořádný výsledek či titul.
291. U Abandoned Edition získá hráč jen nejvyšší body skutečně odemčené běžným win/BYE/W/O kontraktem a bez platného finále nikdo nezíská champion points. Nakonfigurované prize money dají aktivním hráčům loser payout nejvyššího dosaženého fyzického stage, ne winner payout. Terminální zahájený zápas je ABN se zachovaným částečným stavem bez W/L/H2H; nezahájené sloty nejsou ABN výsledky.
292. Nezaviněné vnější přerušení živé rally v první verzi znamená `Yes Let`, žádný bod a replay ze stejného skóre s uloženým důvodem. Po již skončené rally bod zůstává a hráčem způsobená událost se řeší příslušnými player/interference/conduct pravidly; přesný přechod od krátkého přerušení do Suspended zůstává otevřený.
293. Potvrzenými samostatnými typy jsou `World Package`, `Category Package`, `Series Package`, `Calendar Package` a `Setup Package`; další typy mohou být přidány později pouze jako rozšíření.
294. Použití Package vždy kopíruje vybraný payload a provenance do nezávislého stavu Runu bez živého propojení. Pozdější převzetí nové verze je výslovná previewovaná operace, nikoliv automatická synchronizace.
295. Závislosti mezi Packages jsou měkké: Series či Calendar lze importovat i bez odkazovaného World, Category nebo Series objektu. Původní reference zůstane zachovaná jako `Unresolved` a lze ji později vyřešit importem nebo ručním mapováním.
296. Package validace významově rozlišuje `Not included`, `Unresolved` a `Invalid`. Neúplná skladba sama není globální chybou; červeně se blokuje pouze operace, která bez chybějícího či neplatného vstupu nemůže proběhnout.
297. Setup Package je volitelný kompoziční obal World, Category, Series a Calendar Packages, mapování, validace a provenance. Smí být neúplný, nepřidává vlastní sportovní pravidla a přenositelný export obsahuje skutečně zahrnuté payloady, ne pouze lokální odkazy.
298. World, kategoriální systém, Series nebo kalendář ručně vytvořené v Runu lze vyexportovat jako nové nezávislé Packages s provenance a bez živého propojení se zdrojovým Runem.
299. Competition System, Tour a Category používají stabilní číselná ID v rámci Category Package. ID se nerecykluje ani nekóduje pořadí; oddělené `display_order` a volitelný sportovní/tier rank používají jen entity, pro které dávají smysl.
300. Tour může pod stejným ID měnit název, být deaktivována a reaktivována; skutečně nová Tour dostane nové ID. Hráči nejsou členy Tour, protože Tour organizuje soutěže a kategorie.
301. Calendar Package může pokrýt jednu, více nebo všechny sezony nastaveného rozsahu Runu i jen zvolenou část sezony, Tour či Series. Neuvedený scope je mimo balíček a nikdy sám neznamená prázdná data nebo příkaz ke smazání.
302. Výchozí import Calendar Package provádí merge přes preview. Úplné nahrazení je možné jen po výslovné volbě přesně vymezeného scope a nesmí odstranit nic mimo něj.
303. Edition Plan ukládá cílovou sezonu, week či rozsah weeků a explicitní overrides. Zhmotněná Edition má samostatné `edition_id`, odkaz na `edition_plan_id` a nepřebírá výsledky, přihlášky ani losy staršího ročníku.
304. Další sezonní plán standardně dědí efektivní hodnoty posledního existujícího ročníku či plánu stejné Series. Po vynechané sezoně se vychází z posledního skutečného ročníku, nikoliv z prázdné mezery.
305. Pravidla cílové sezony, zejména bodová tabulka, se vždy vyřeší z konfigurace `Category × target season`; nekopírují se slepě z předchozí Edition ani z jiného kalendářového rozsahu.
306. Zápasy jednoho Match Day Slotu se simulují postupně v uloženém pořadí, takže pozdější zápas vidí aktuální fyzické a zdravotní následky dřívějšího zápasu hráče. Viewer vidí pořadí, nikoliv neexistující přesný čas začátku.
307. Scheduler první verze prioritizuje feeder vazby, odpočinek, srovnatelnou recovery soupeřů a carryover z minulého weeku; například finalistu minulého weeku umístí v dalším turnaji co nejpozději. Náhodnost rozhoduje jen mezi stejně vhodnými platnými variantami.
308. Potvrzený schedule se uloží, zveřejní a při simulaci se znovu nehází. Změny po publikaci se označí a přepočítají nejmenší nutný rozsah; budoucí feeder zápasy mohou používat provisional placeholdery typu `vítěz zápasu 12` a po určení hráčů se potvrdí nebo minimálně přesunou kvůli odpočinku.
309. Zdrojovou identitu Package entity určuje dvojice `source_package_id + source_entity_id`: stejná dvojice označuje tutéž entitu, zatímco stejné číslo v různých Packages je výchozím způsobem odlišné. Skutečně totožné entity lze výslovně ručně namapovat; shoda názvu sama nestačí.
310. Importovaná entita dostane vlastní stabilní číselné ID uvnitř Runu a zdrojovou dvojici si ponechá jako provenance.
311. Sezonní příslušnost Category a historická identita při přesunu — §4.6.
312. Tournament Series nemá vlastní přímou vazbu na Tour. Edition používá kategorii své sezony a z ní odvozenou tehdejší Tour a Competition System; reorganizace hierarchie nemění identitu Series ani staré Editions.
313. Jedna Tournament Series může mít v jedné sezoně více Editions, každou s vlastním `edition_plan_id` a `edition_id`.
314. Sezonní `display_order` a `tier_rank` — §14.1.
315. Jedinečnost názvu mezi sourozenci a přejmenování bez ztráty identity — §4.6.
316. Engine rozlišuje srovnatelné tierové entity a speciální nesrovnatelné entity s `tier_rank = null`; tier se porovnává pouze mezi sourozenci pod stejným rodičem, zatímco význam speciálních soutěží určují jiné vlastnosti. Shodný tier sourozenců je odložený.
317. Series Package nese identity Tournament Series a jejich dlouhodobé děděné defaulty; Calendar Package nese Edition Plans, sezony, weeky a konkrétní overrides.
318. Entita vyexportovaná z Runu dostane vlastní stabilní Package ID a Run ID zůstane jen v provenance. Exportní soubor obsahuje přesně výslovně vybraný rozsah a nic dalšího se automaticky nepřibalí.
319. Běžné uložení editovatelného Package vytváří novou verzi stejného `package_id`; `Duplikovat` vytváří nový Package s novým ID a verzí 1. Vestavěný read-only Package lze v enginu měnit jen takovou nezávislou duplikací.
320. Read-only historie Package verzí a obnovení jako nová verze — §4.11.
321. Archivace, obnova a potvrzené trvalé smazání lokálního Package — §4.11.
322. Zachování identity a verze při exportu/importu; duplikace — §4.11.
323. Každá Setup Package verze je přesný reprodukovatelný snapshot konkrétních verzí vložených Packages. Zdrojové aktualizace ji automaticky nemění a vědomě nové složení vytvoří novou verzi stejného Setupu.
324. Pouhá dostupnost novější Package verze je modrá informace, skutečný problém kompatibility či závislosti oranžové varování a neproveditelná operace červený blokující stav.
325. Přesně odpovídající `source_package_id + source_entity_id` po potvrzeném preview automaticky vyřeší čekající `Unresolved` vazbu; pouhá shoda názvu nikdy ne.
326. Opakovaný import stejného Package a verze nevytváří duplicity: nezměněný obsah je `Already imported` no-op a Runově upravený obsah se nejprve zobrazí v diffu.
327. Výběrové převzetí Package změn a kontrola závislostí — §4.11.
328. Potřebuje-li vybraná Package změna další nevybraná data, engine ukáže závislost a všechny proveditelné možnosti; nic skrytě nepřidá ani nezmění.
329. Package konflikt se nikdy neřeší tichým výběrem. Admin dostane všechny právě proveditelné logické a datově bezpečné možnosti; jejich konkrétní sada závisí na situaci a přesné UI zůstává otevřené.
330. Virtuální Inherited Plan získá stabilní `edition_plan_id` až prvním skutečným zhmotněním při editaci, potvrzení, importu, announcement/publication nebo první trvalé provozní potřebě; pouhé prohlížení, filtrování, hledání či preview vzdálené budoucnosti žádný objekt nevytváří.
331. Jeden Edition Plan může vytvořit nejvýše jednu Tournament Edition. Více Editions téže Series potřebuje více plánů; Postponed zachovává původní plán i Edition.
332. Více Editions téže Series se čísluje podle skutečného pořadí zahájení. Edition zrušená před prvním zápasem číslo nespotřebuje.
333. Čistě interní nepoužitý Edition Plan nebo Draft lze odstranit z aktivního kalendáře se zachováním auditu a verze. Veřejně oznámená nebo již datově použitá Edition se v současné historii řeší lifecycle stavem, nikoliv beze stop smazáním.
334. Alternativní historie, ve které veřejně oznámený turnaj nikdy nevznikl, vyžaduje návrat před první veřejnou událost, odstranění plánu v této časové linii a novou simulaci všech kauzálně navazujících následků; původní branch zůstane zachovaná či obnovitelná.
335. Hráčská AI první verze používá pouze tehdy veřejně potvrzené turnaje a změny a nesmí číst skryté Edition Plans. Vlastní očekávání pravidelných turnajů je až směr pro pozdější verze.
336. Jediným uživatelsky zadávaným povinným údajem pro vznik pre-alpha Runu je jeho jedinečný zobrazovaný název. `run_id` a prázdný časový rámec vytvoří engine; ostatní obsah lze doplňovat později.
337. Pre-alpha používá všech 57 atributů z kapitoly 11.1 jako samostatně uložené hodnoty na škále `0–200`. Šest kategorií je pouze organizačních a Match Engine v konkrétní situaci používá jen relevantní podmnožinu atributů.
338. OVR používá rozsah `0–200` a je normalizovaným váženým průměrem aktuálních atributů, nikoliv přímým vstupem Match Enginu. Pre-alpha může používat jeden společný verzovaný profil vah; cílem dalších verzí jsou individuální profily hráčů.
339. Skutečný potenciál se přidělí při vytvoření hráče a běžná simulace jej nemění. První verze používá jeden skrytý celkový měkký `Potential OVR`, nikoliv samostatné pevné potenciálové stropy každého atributu.
340. `Potential OVR` není zaručený ani očekávaný vrchol a lze jej extrémně vzácně překročit. Nevzniká další tvrdý limit typu `potential + 2`; absolutním stropem současné OVR škály je `200`.
341. Každý hráč má od vytvoření pevný a na potenciálu nezávislý typ načasování vývoje `Early Bloomer / Standard / Late Bloomer`. Zjednodušená první verze posouvá jednu společnou základní věkovou křivku přibližně o `−3 / 0 / +3` roky.
342. Rozdílné věkové křivky atributů; přesné křivky jako kalibrace — §11.4.
343. Experience je z kariérní historie odvozený profil `General Experience + High-Pressure Experience`, nikoliv atribut, OVR ani omezený bar. Běžnou simulací neklesá, nemá pevné maximum a její přínos používá klesající mezní efekt.
344. Match Sharpness je samostatný bar `0–100 %`. Po soutěžním zápase roste podle délky a intenzity, za week bez soutěžního zápasu klesá a nikdy se automaticky neresetuje.
345. Monotónní přínos Match Sharpness a oddělení negativních vlivů přetížení — §11.5.
346. Match Preparation je dočasný bar `0–100 %` navázaný na konkrétní připravovaný zápas. Engine odděleně uchovává podíl `Opponent Study` a `Match-specific Court Training`.
347. Při neznámém soupeři lze zvolit obecnou přípravu nebo cílit na jednoho pravděpodobného soupeře. Aktuální příprava se po cílovém zápase uzavře, ale autoritativní historie a předchozí H2H mohou zjednodušeně usnadnit budoucí přípravu.
348. Opponent Study spotřebovává čas a soustředění s téměř nulovou fyzickou únavou, zatímco cílený trénink na kurtu spotřebovává tréninkovou kapacitu a vytváří zátěž. Účinnost závisí na relevantních atributech; okamžitý efekt patří do Match Preparation a malý dlouhodobý příspěvek do běžného developmentu, nikoliv do dočasného skoku atributu.
349. Pre-alpha má dva povinné Admin průchody: editovatelná kopie FAX testovací šablony dokončí sezonu a Season Transition do Weeku 1 další; prázdný Run se dvěma ručně vytvořenými hráči a jedním zápasem ověří operation-scoped modularitu. Chráněný Official Run není akceptační závislost.
350. Povinně funkční jsou Runs/Packages, hráči/development/AI, čas/transitions, turnaje, entries, losy, Match Engine, minimální Match Reconstruction, rankingy a bezpečný save/load. Pre-alpha je hotová teprve tehdy, když oba průchody opakovaně proběhnou od začátku do konce bez pádu, poškozené historie nebo ruční opravy databáze; správný operation-scoped blok není selhání.
351. Validní simulace může běžet z Working Draftu, její následky zůstanou neuložené a Viewer dál čte poslední Saved Revision. Zahození draftu zahodí i simulaci vzniklou z jeho neuložených vstupů.
352. `SAVE` je trvale dostupné, aktivuje se při změnách a před potvrzením ukáže krátký diff. Červená chyba zablokuje běžné uložení dotčeného celku, ale `Uložit vybrané změny` smí uložit prokazatelně nezávislé validní logické balíčky.
353. Změna označení Viewer Branch začne ve Vieweru platit až potvrzeným Save. `Nová branch z Working Draftu` přesune neuložené změny do nové branche a původní ponechá na její poslední Saved Revision.
354. Week Transition je atomický devítikrokový proces `preflight/staging → development dokončeného weeku → Between-Week State Update → nová konfigurace → lifecycle → výsledky/discipline/corrections → jediný Official Ranking → veřejné události → validace/commit`; při selhání se nezapíše nic.
355. Development používá konečnou Form dokončeného weeku před jejím návratem k normálu a starou development policy; nová policy poprvé řídí vývoj nového weeku. Official Ranking nového weeku naproti tomu používá nově účinnou Ranking Policy.
356. Rankingové body, pořadí a existující Official snapshoty jsou přímo read-only. Před každým novým snapshotem se provede povinný recompute z autoritativních vstupů; mismatch je červený a blokuje celý transition. Pozdější korekce se projeví v novém snapshotu, zatímco historie „jako by chyba nevznikla“ vyžaduje branch/regeneraci.
357. Narozeniny a další lifecycle změny se provedou při otevření stejného `birth_year_week`; nový věk platí už pro jeho první sloty a Official Ranking daného weeku.
358. Každou sezonu uzavírá samostatný archivní Season Closing Ranking podle odcházející policy včetně výsledků posledního Weeku `W`. Odkazuje na něj Closure Marker, zobrazuje se pouze v sezonním souhrnu a nikdy neřídí entries, seeding ani AI.
359. Season Transition používá atomické pořadí `validace posledního Weeku W → Closing Ranking → sezonní souhrn/Closure Marker → development a recovery staré sezony → aktivace nové sezony a reset jen season-scoped hodnot → lifecycle → Official Ranking Weeku 1 → veřejný stav → commit`. Sezonní statistiky se před resetem zmrazí, career statistiky a zbývající disciplína pokračují.
360. Pre-alpha zakazuje jednu Tournament Edition přes hranici Season Week W→1 jako okamžitou červenou validační chybu. Právě nastavená poslední sezona po Closing Rankingu, souhrnu a Closure Markeru označí Run Completed a bez výslovného prodloužení nevytvoří další Week 1.
361. Atomickou jednotkou uvnitř Simulation Slotu je nezávislá událost nebo kauzálně či konfliktně propojená skupina, nikoliv automaticky celý slot. Nezávislé skupiny lze uložit samostatně, ale všechny nevyřešené skupiny čtou původní frozen slot-start snapshot a další slot čeká na jejich terminální stav.
362. Výstup závislý jen na dokončené skupině se může po uložení zveřejnit okamžitě; agregát čeká na celý relevantní batch. Známý feeder se doplní ihned, neznámý zůstane placeholderem a navazující zápas čeká na všechny prerequisites i uzavření předchozího globálního slotu.
363. Retry selhané skupiny se stejnými vstupy a verzí modelu zachová seed i kandidátní výsledek. Novou náhodnost vyvolá jen relevantní změna nebo výslovné `Resimulate`; hotové nezávislé skupiny se znovu nehází.
364. Velká ruční změna atributu nabídne vedle okamžitého skoku s varováním také `Dopočítat historický vývoj` přes novou branch nebo regeneraci. Pre-alpha nabízí režimy přirozeně přegenerovat, zachovat přesné výsledky a zachovat podobnou historii.
365. Přesný historický režim chrání potřebný soutěžní skelet: entries/účast/odhlášení, los a soupeře, vítěze, `RET/W/O/ABN`, celkové a game skóre, postup, body a odvozené rankingy.
366. Délka, rally/shot odhady, Form, stamina, Fatigue, Health a další navazující stavy jsou cíle podobnosti podřízené oficiálním faktům. Engine ukáže všechny odchylky, proveditelnost, dostupný odhad realističnosti včetně `p / α`, počtu vzorků či nejistoty a problematické zápasy a nabídne více kandidátních cest i ruční počáteční week či rozsah.
367. Běžný development i historická rekonstrukce zakazují nevysvětlené účelové kličkování. Oranžová hranice znamená extrémní, ale možný vývoj; červený absolutní limit nelze vynutit. Samostatné pokročilé osy rozsahu regenerace × míry zachování jsou odložené.
368. Pre-alpha zdraví rozlišuje Injury a Illness, dovoluje více současných samostatných záznamů a nepoužívá jeden univerzální Health bar.
369. Každý zdravotní záznam má Severity `0–100` a typově odvozený profil omezení. Více stavů se skládá podle zasažených domén s klesajícím dodatečným dopadem a bezpečným maximem, nikoliv prostým součtem.
370. Zdravotní lifecycle je `At Risk → Active → Recovering → Recovered`, přičemž včas zvládnutý signál smí přejít přímo `At Risk → Recovered` bez vymyšlené aktivní diagnózy; Recovered zůstává v historii. Zotavení používá nejisté rozmezí a skutečný průběh se může zrychlit, protáhnout nebo zhoršit.
371. Hráči mají oddělenou náchylnost k Injury a Illness, možné predispozice podle typu či oblasti a vlastní rychlosti zotavení; tyto vlastnosti zůstávají oddělené od Financial Levelu.
372. Jeden kontextový Health Check pokrývá události mezi Simulation Slots, abstraktní týdenní trénink a akutní rally situace a škáluje riziko podle času a zátěže, aby se stejná náchylnost nezapočítala duplicitně. Rally check proběhne po každé rally.
373. Engine uchovává zdravotní pravdu, ale hráčská AI rozhoduje podle vlastního nedokonalého odhadu. Odhalený At Risk nabízí volbu, nevynucuje odpočinek; preventivně lehčí trénink snižuje riziko a podporuje recovery za cenu developmentu a Match Preparation.
374. Testovací pre-alpha používá dynamický Financial Level `0–10` jako hrubý odhad dostupného zázemí, nikoliv peníze či účetnictví. Vychází z rodiny, klubu/federace, Elite Support, kariéry a případně známých prize money; chybějící prize money nejsou nula.
375. Financial Level se vyhodnocuje každý Week Transition, běžně se mění pomalu oběma směry a velká změna zázemí může působit rychleji. Elite Support posouvá pouze výchozí distribuci. FAX výchozí distribuce a očekávané finanční zázemí — FAX Master §19.2.
376. Financial Level je převážně měkký AI faktor a jen v krajním nesouladu může vytvořit hard limit. Jeho malé verzované účinky v řádu jednotek procent působí přes prevenci/detekci, healing, recovery a přístup k přípravě, cestování a péči, nikoliv biologickým přepsáním predispozic.
377. V zápase smí Financial Level přímo ovlivnit jen delší recovery mezi gamy a během zdravotní přestávky jedním slabým Resource Recovery Modifierem. Nepůsobí po každé rally ani jako obecný skrytý výkonový bonus a nesmí být dvojitě započítán.
378. Ligový squash se v první verzi úplně ignoruje: nemá entitu, data, příjem, událost, faktor ani log. FAX světové vysvětlení ekonomického zázemí — FAX Master §19.2.
379. Minimální Rally Setup obsahuje skóre/pravidla/server/service box, elapsed time a recovery, relevantní atributy, Form a Sharpness, Fatigue a zdraví, tři fyzické a dva mentální bary, styl/matchup/gameplan/úsilí/serve-return, tlak stavu zápasu a model/random state pro Replay.
380. OVR, ranking, Travel Load ani Financial Level se do rally znovu nepřidávají jako obecný bonus, pokud se jejich účinek už materializoval v konkrétních atributech a stavech; výslovný slabý finanční modifier patří pouze do delšího recovery procesu.
381. Úspěšné založení Runu je současně jeho první uloženou verzí: atomicky vznikne Run, jeho počáteční Viewer Branch, neměnná Saved Revision bez rodičovské revize a čistý Working Draft založený na této revizi. Selhání kterékoliv části nezanechá částečný stav a všechna pozdější ukládání zůstávají ruční.
382. Výchozí názvy branchí a uživatelské přejmenování návrhu — §7.1.
383. Všech pět současných Package typů podporuje nedestruktivní partial scope: neuvedené entity zůstávají beze změny a úplné nahrazení či odstranění vyžaduje samostatnou scopeovanou operaci s preview a potvrzením.
384. Chybějící bezpečně uložitelná Package závislost se zachová jako `Unresolved` s oranžovým upozorněním; přesná kompatibilní source identita se propojí až po viditelném návrhu, nevalidní balíček nelze vynutit a červeně se blokuje pouze operace, která závislost potřebuje.
385. Divergentní historie stejného `package_id` se v pre-alpha neslučují ani nepřepisují. Příchozí větev lze zachovat pouze výslovným importem jako nový samostatný Package s novou identitou, odlišeným názvem a provenance divergence; kanonický merge je odložený.
386. Neúplný Setup aplikuje nedestruktivně pouze obsažené validní komponenty do Working Draftu, nic chybějícího nevymýšlí a nesouvisející práci neblokuje; unresolved prerequisite zastaví až operaci, která jej skutečně potřebuje.
387. Globální Simulation Slot první pre-alpha verze používá pořadí `Slot-Start Activation → Freeze Slot-Start Snapshot → Calculate to Staging → Resolve Conflicts → Validate and Commit → Publish Committed Outputs → Close Slot`; pozdější změna po praktickém testování je dovolena pouze jako vědomá revize kontraktu.
388. Každá simulační akce používá hierarchickou operation-scoped prerequisite matici svého cíle a skutečných kauzálních závislostí. Širší akce dědí požadavky obsažených užších akcí; červená chyba blokuje celý zvolený hromadný rozsah, nikoliv nezávislou validní užší operaci. Vzdálená budoucnost se u Next Season a Full Simulation validuje progresivně.
389. `Simulation Slot` je jediná autoritativní časová osa branche. Procesní okna nabývají účinnosti na hranicích globálních slotů a Match Day Slot se mapuje na jeden či více po sobě jdoucích globálních slotů; nezávislé události mohou být současné, závislé musí topologicky následovat.
390. Nový Tour Player se do již publikovaného Official Ranking snapshotu zpětně nevkládá, do dalšího snapshotu je `NR` a pak se zařadí i s nulou bodů. Ranked výsledek je vstupem až následujícího Official snapshotu; nevzniká žádné zvláštní přidělení bodů před rankingem. FAX pravidlo předchozí nulové pozice a tokenu nových hráčů — FAX Master §18.2.
391. Simulačně validní hráč má povinné stabilní identitní, narozeninové, původové, fyzické, lifecycle, atributové a stavové jádro; shodná jména se rozliší reprezentací, rokem, případně birth weekem a stabilním veřejným diskriminátorem. `Sporting Representation` je neprázdná, časově verzovaná a rozlišuje `Country / World / Neutral` (FAX označení `FAX Neutral`, viz FAX Master §10.3); World je dobrovolná globální identita, Neutral regulační status a ani jedno není Country entita ani národní tým.
392. Pre-alpha používá jeden `General Training Load: Recovery / Light / Normal / Heavy`, který sdílí omezenou týdenní kapacitu s Opponent Study a Match-specific Court Training. AI jej volí z nedokonalého odhadu zdraví, únavy, vytížení, kalendáře a významu soutěží; Admin může volbu přepsat a přesná číselná účinnost zůstává kalibrací.
393. Aktivní styl a gameplan pre-alpha používají osy `Risk / Tempo / Court Positioning / Variation`, oddělené Natural Style Profile, Style Familiarity a Style Execution a nedokonalé counterování soupeře. Plán má zamýšlený mechanismus, time horizon, confidence a reassessment threshold; AI u něj může správně i chybně setrvat navzdory krátkodobému neúspěchu.
394. Každý abstraktní rally kontext aktivuje jen relevantní atributy v rolích `Primary / Supporting / Constraint`; dynamické stavy upravují jejich provedení a jeden kauzální vstup ani materializovaný následek se nesmí započítat dvakrát.
395. Rally Resolution Record odděluje primární trigger, rule context, oficiální call, seřazené score mutations, analytical attribution a side incidents. Pre-alpha katalog má jedenáct triggerů od `GOOD_RETURN_UNANSWERED` po `CONDUCT_STOP`; winner/forced/unforced jsou analytická připsání a minimální ball-hit/turning/further-attempt flagy se řeší bez shot-by-shot trajektorie.
396. Pět stavů kontroly používá lokální přechody se setrvačností: běžně stejný nebo sousední stav, dvoustupňový posun po výrazném sportovním zlomu a přímý obrat mezi oběma silnými kontrolami jen výjimečně. Relevantní atributy, styl, gameplan a dynamické stavy ovlivňují získání i udržení kontroly; střídání není vynucené.
397. Rally má 0–24 abstraktních control segmentů. Přímý konec při podání či prvním returnu má nula segmentů a jeden či dva údery; běžné pokračování převážně 1–10 segmentů, potom rostoucí closure pressure a na 24. segmentu kontextově vážený povinný terminal bez hodu 50:50.
398. Engine vytváří ground-truth situační fakta a verzovaný rules resolver z nich v pre-alpha deterministicky určí správný bod, `No Let`, `Yes Let` či `Stroke`. Náhodná chyba rozhodčího není aktivní; budoucí perception, initial call a review mohou změnit call, nikoliv sportovní pravdu.
399. Podání nemá obecný server bonus ani persistentní modifier. `Serve Execution × Return Execution` určí pouze opening, běžně nejvýše jeden krok od neutral; safe/normal/aggressive mění trade-off faultu, opening pressure a attackable returnu a získaná kontrola pak pokračuje jen běžnou transition logikou.
400. Počet úderů, aktivní délka a individuální workload rally vznikají kauzálně společně z openingu, segmentů a terminalu podle historicky verzovaného RallyCalibrationProfile. Profil se kontextově posouvá podle hráčů, stylu, gameplanu, matchupu a stavů; přesná novější čísla mohou být rekalibrována bez přepisu odehraných rally.
401. Mezera mezi rally vzniká jako maximum připravenosti servera, receivera, rozhodčího a kurtu. Hráči mají oddělené přirozené restartové tendence pro podání a return a mohou takticky zrychlit, držet přirozené tempo či zpomalit; skutečný čas dává oběma recovery právě jednou, účinek není garantovaný a bezdůvodné zdržování vstupuje do minimálního prompt/warning/Conduct Stroke resolveru.
402. Oficiální Match Format fallback je atomický `BO5 / do 11 / win by 2`. Pre-alpha dovoluje celý override na Tournament Edition a její fázi či kole; bez něj se vrací přímo k oficiálnímu fallbacku, nikoliv přes skrytou úplnou hierarchii. Konkrétní zápas ukládá efektivní snapshot a od první rally jej zamkne.
403. Zápas před startem ukládá neměnný Match Input Snapshot a po každé dokončené rally atomický Rally Event s Post-Rally State Snapshotem. Rally log je hashově řetězený, crash pokračuje z poslední celé rally a Replay ani Step Back/Forward nikdy znovu nespouštějí RNG či nový model.
404. Competition System, Tour, Category, Tournament Series, Edition Plan a Tournament Edition mají vymezené minimální identity, vazby a lifecycle-required pole. Povinná nevyřešená reference je explicitní `Unresolved`, ne nejednoznačné `null`; virtuální Plan vlastní ID získá až materializací.
405. Obecná konfigurační hierarchie je `Official default → Package → Run → season → Competition System → Tour → Category → Series → Edition Plan → Edition → phase → round → match`; na každém poli vítězí nejbližší povolený override podle field-specific scope registry. Match Format používá vlastní užší kontrakt.
406. Virtuální Inherited Plan materializují jen editace, potvrzení, import, publication či první trvalá provozní potřeba. Re-resolve a validace proběhnou těsně před atomickým vznikem; bulk preflight viditelně oddělí konflikty a změněný zdroj před commitem vyžádá nové potvrzení.
407. Více Editions stejné Series má samostatná Plan/Edition ID a v pre-alpha nepřekrývající se aktivní termíny. Oficiální edition number se přidělí až prvním skutečně zahájeným zápasem; pre-start zrušení, W/O, DQ či technický postup číslo nespotřebují, po první rally se už nevrací.
408. Tournament Edition používá pevnou třívrstvou lifecycle matici hlavního stavu, komponent a Public Stage. Veřejná či použitá Edition se nevrací do Draftu, terminální stav vyžaduje branchovou opravu a Admin provádí přechody doménovými akcemi, nikoliv raw dropdownem; Entries výslovně rozlišují Main a Qualification Entry Window.
409. Announcement week je společný okamžik veřejné znalosti Vieweru a hráčské AI. Každá veřejně podstatná změna je buď součástí stavu `Before Announcement`, nebo verzovaným Tournament Update od zvoleného weeku; již běžící week používá od nejbližší bezpečné hranice odůvodněný Emergency Update a nikdy zpětně nepřepočítá minulost.
410. Nezahájená pokračující Edition je `Postponed`, nezahájená definitivně ukončená `Cancelled`, zahájená pokračující `Suspended` a zahájená definitivně ukončená `Abandoned`. Krátké vnější přerušení zůstává In Progress jen při pokračování ve stejném Match Day Slotu; pozdější slot či week vyžaduje Suspended.
411. Scheduler nejprve vynucuje feeder, jeden zápas hráče za Match Day Slot, nejdříve následující slot, dokončení Qualification a configured range. Platné varianty pak řadí lexikograficky podle menšího odpočinku, recovery imbalance, pořadí minulého zápasu, maximálního rozumného restu Q/LL, carryoveru, minimální změny publikovaného schedule a teprve pak uloženého deterministického tie-breaku.

---

# 29. Prozatímní pracovní pravidla

Také zde platí rozlišení rozsahu z úvodu dokumentu: prozatímní sportovní hodnoty jsou pracovními **Official Run defaulty**, zatímco prozatímní workflow a technické mechanismy popisují směr enginu.

1. Week může mít několik interních procesních oken. Rozhodnuté je, že předposlední okno příslušného losu začíná `Redraw Cutoff` a poslední `Draw Freeze`; prozatímní zůstává přesný celkový počet, výchozí názvy a rozmístění dřívějších oken.
2. Při konfliktu názvu kopírovaného nebo importovaného Runu se pracovně nabízí tvar jako `Copy of X` nebo `X (2)`; přesný styl automatického suffixu je implementační detail.
3. Počet branchí je neomezený.
4. Mimo rozhodnuté turnajové `Match Day Slots` zůstává otevřené, zda některé další systémy později potřebují skutečné kalendářní dny; první verze nepotřebuje přesné hodiny zápasů.
5. Výška i hmotnost se v čase rozhodnutě mění; jejich přesný vliv na atributy, herní styl a gameplan je zatím prozatímní.
6. Týdenní vyhodnocení schopností během Week Transitionu je pro první verzi rozhodnuté; prozatímní je jednoduchost prvního development modelu a jeho pozdější postupné prohlubování.
7. Pre-alpha škála atributů `0–200` je od v49 rozhodnutá. Prozatímním směrem zůstává její pozdější hlubší kalibrace a významové zpřesňování; změna samotného rozsahu po pre-alpha rozhodnutá není.
8. Zápasy turnaje se pravděpodobně simulují až ve chvíli, kdy na ně dojde.
9. Větší simulace mají preview a přiměřený výsledkový souhrn.
10. Season Transition a úsporné Inherited Plans jsou pro první verzi rozhodnuté; prozatímní zůstává hloubka automatického Season Builderu, přesný materializační UX a jeho pozdější rozšiřování.
11. Pracovním popiskem trvale dostupného hlavního ukládacího tlačítka je `SAVE`; jeho přesný lokalizovaný text, vzhled, umístění a animace zvýraznění se rozhodnou až při návrhu frontendu. Funkční aktivace při změnách, potvrzovací diff a Saved Revision jsou již pevné.
12. Audit se uchovává co nejúplněji a případně se později bezztrátově komprimuje; ztrátové čištění je vždy uživatelsky řízené.
13. Pracovním obsahem jednoho řádku na stránce `Všechny Runy` jsou hvězdička, název, krátký popis, aktuální season/week `Viewer Branch`, počet branchí, lifecycle stav, poslední aktivita, fyzická velikost a případný vykřičník. Přesná sada údajů se rozhodne později.
14. Existuje Absolute Prediction a Viewer Prediction.
15. Přesné technické uložení a editace sezonních bodových tabulek mezi Category Package snapshotem a Runem zůstávají součástí prozatímní konfigurační hierarchie. Pevné už je, že tabulka náleží kategorii v konkrétní sezoně, Edition ji odtud přebírá a nová sezona se předvyplní předchozí sezonou.
16. Vestavěné GitHub položky se zatím nebudou skrývat ani archivovat.
17. Pracovní testovací katalog, nikoliv definitivní struktura — FAX Master §14.2.
18. FAX výchozí timing Entry oken — FAX Master §15.1; konkrétní timing je nastavitelný a výchozí čísla se ještě mohou změnit.
19. Saved Views mají zatím pouze globální scope napříč Runy.
20. Každý Run rozhodnutě uchovává úroveň podrobnosti simulace; pracovním směrem je možnost odkládat nepotřebné náročné analytické výpočty. Konkrétní profily, názvy a užší hierarchie ještě nejsou rozhodnuté.
21. Prozatímní zavádění národních mistrovství — FAX Master §26.5.
22. Prozatímní FAX model dobrovolné změny `Country ↔ Country` (eligibility, limit, lhůta, čekání, schválení a pravděpodobnost žádosti) — FAX Master §10.3. Pevný obecný kontrakt Sporting Representation a historických snapshotů viz §10.3 tohoto Masteru; omezení první pre-alpha viz PAQ-143.
23. Okamžik prvního vstupu prospecta na Tour má hráčská AI pracovně odvozovat ze schopností, věku, osobnosti, ambicí, příležitostí a rostoucího tlaku po delším odkládání. Přesný vzorec se bude kalibrovat až nad fungující simulací; od v87 je rozhodnutý prakticky jistý, nevynucený přechod podle vlastního nepřesného vnímání a výslovná evidence vzácné kariéry bez přechodu, při zachování zdravotní výjimky v72 (9.2).
24. Při importu se stejným `run_id` engine pracovně rozpozná jinou verzi stejné identity, nejprve nabídne read-only porovnání a teprve potom novou kopii s novým ID, bezpečnou obnovu existujícího Runu nebo načtení rozvětvené historie k ručnímu porovnání. Nic se automaticky nepřepisuje ani neslučuje.
25. Compare States má při různých weecích pracovně nabídnout výchozí porovnání ve stejném weeku a zvláštní režim přesně vybraných bodů s viditelným časovým rozdílem a oddělením běžného vývoje od divergence.
26. Přesné úplné UI a implementační katalog toho, která jednotlivá pole jsou dostupná na každé povolené úrovni dědičnosti, se bude doplňovat podle reálných konfiguračních objektů. Samotné pořadí hierarchie, nearest-permitted-override princip, provenance a samostatná užší výjimka Match Formatu jsou od v62 pevné.
27. Cílovým směrem je zamykat pouze simulovanou branch a skutečně sdílená Runová data, dovolit bezpečné úpravy nezávislých branchí a konfliktní editaci případně uložit jako čekající návrh. Přesná lock/prerequisite matice a fronta ještě nejsou rozhodnuté.
28. World, Category, Series, Calendar a Setup Packages zůstávají rozhodnuté. Od v75 jsou hráči jako Player Package schválení pro pre-alpha; jeho přesné schéma a další budoucí typy zůstávají otevřené.
29. Starší pracovní strom byl ve v75 nahrazen schválenými hlavními sekcemi `Home / World / Players / Tour / Rankings & Analytics / Simulation / History & Branches` a odděleným `Run Management`. Otevřené jsou jejich přesné podstránky a detailní UX.
30. `Rankings & Analytics` pracovně obsahuje Rankings, Ratings, Odds a Statistics/Reports. `Tour` definuje oficiální pravidla, zatímco analytická kategorie kontroluje vypočtené výsledky a modely Elo či kurzů; konečné rozdělení není rozhodnuté.
31. `World` pracovně obsahuje World Overview, Countries, Population & Demography a Talent Preview. Celý obecný strom je silným směrem; konkrétní stručný Overview a country stránky byly později schváleny v 27.19–27.21. Mapa není povinná.
32. Významové oddělení `p` jako přirozené pravděpodobnosti, `δ` jako směrové vzdálenosti `−1 až +1` a `α` jako její bezsměrové velikosti `0 až 1` je rozhodnuté. Silným směrem zůstává univerzální použití na zápasy, hráče, turnaje, sezony, země a talentové generace; přesná definice typické oblasti a nuly, znaménka, normalizace, vícerozměrná agregace a multimodální distribuce zůstávají otevřené.
33. Nezávazný Forecast Engine může z podporovaného uloženého bodu analyzovat jeden zápas i libovolně vzdálenou budoucnost. Nemění Run, branch, historii, čas ani budoucí náhodnost a na rozdíl od Candidate Branches vytváří statistický report, nikoliv automaticky pokračovatelnou časovou linii; pouze výslovně vybraný vzorek lze později zrekonstruovat a materializovat jako branch.
34. Forecast pracovně dovolí pevný počet pokusů od přibližně 10 po miliardy či více i budoucí Target Accuracy. Předem a průběžně ukazuje očekávaný čas, zátěž, prostor, statistickou nejistotu a konvergenci a dlouhá úloha používá Task Center.
35. Absolute Forecast dědí časově platnou simulační podrobnost a model Runu; samostatně se volí jen Report Detail. Nezměněný Forecast lze postupně zpřesňovat přidáním dalších pokusů, zatímco změna vstupu vytváří nový scénář.
36. Hypotetické Forecast scénáře mohou později měnit vybrané vstupy bez mutace branche a porovnávat dopad na budoucí pravděpodobnosti a jejich rozdíly v procentních bodech.
37. Hráčská AI nemá přístup k Absolute Forecastu ani skutečným pravděpodobnostem. Rozhoduje se z omezených informací a vlastních odhadů; Admin může její rozhodnutí Forecastem pouze nezávisle analyzovat.
38. Persistentní Forecast Markets pracovně sledují otázky jako světová jednička na konci zvoleného kalendářního roku nebo vítěz Team World Championship. Absolute, Public, Bookmaker a případně Market hodnoty zůstávají oddělené a historické snapshoty lze později skládat do Viewer grafů bez prozrazení budoucnosti.
39. Forecast standardně dlouhodobě neukládá jednotlivé virtuální světy. Používá průběžnou agregaci a uchovává kompaktní výsledek, provenance, počet pokusů, dostatečné statistiky, nejistotu a stav potřebný k pozdějšímu zpřesnění; velikost reportu se řídí výstupy a snapshoty, nikoliv přímo počtem pokusů.
40. Future Lock je povinná budoucí podmínka. Stejnou konfiguraci lze nejprve nezávazně ověřit v Locked Forecastu a následně ji použít při skutečné simulaci současné nebo nové branche, aniž by samotný Forecast změnil zdrojová data.
41. Future Lock může cílit do minulosti, přítomnosti i budoucnosti. Viewer lock ani jeho budoucí obsah nevidí, Admin uchovává provenance a splněný lock se označí `Fulfilled`, přestane omezovat další simulaci a zůstane v Admin historii.
42. Lock pracovně vynucuje jen zadanou granularitu a ostatní detaily simuluje přirozeně v rámci slučitelných budoucností. Podporovaným směrem jsou přesné hodnoty, rozsahy, minima, maxima i počty výskytů od vítěze zápasu přes skóre či kolo setkání až po rankingové a kariérní podmínky.
43. U locku se odděluje pravděpodobnost vzniku strukturálně kompatibilního stavu, přirozená absolutní pravděpodobnost celé události a pracovní míra vzácnosti kroků, které musel lock vynutit. Na navazování locků se používá proveditelnost, nikoliv čekání na každou přirozeně náhodnou shodu.
44. Je-li budoucí ranking, nasazení, účast a formát slučitelný se zamčeným kolem vzájemného zápasu, lock může vynutit platné draw sloty a podle své podrobnosti i nutné předchozí postupy. Neslučitelnou kombinaci nasazení však nesmí tajně porušit; takový pre-draw stav se vyřadí jako neproveditelný.
45. Více Future Locks se vyhodnocuje jako pořadím nezávislý společný soubor. Forecast pracovně ukazuje jednotlivé i společné pravděpodobnosti, společnou proveditelnost a hlavní bottleneck, který nejvíc zužuje množinu platných budoucností.
46. Konflikty a extrémní vzácnost mají viditelné vykřičníky, vysvětlení a nabízená řešení bez tichých oprav. `Conflict Fork` se dvěma dočasnými Candidate Branches `Lock Path / Change Path` je výslovně pouze běžný, nikoliv silný směr a musí zabránit nekontrolovanému růstu `2ⁿ` variant.
47. `Scenario Direction` je výslovně pouze běžný směr odlišný od povinného locku: s volitelnou silou může transparentně ovlivňovat pravděpodobnosti vývoje světa, ale nic nezaručuje. Přesný rozsah, čas, skládání a technický model byly přeskočeny a zůstávají otevřené.
48. Forecast Session má pracovně 256bitový master seed, stabilní sample indexy a dvě akce `Repeat Exactly / New Random Run`. Seed se běžně generuje automaticky, v pokročilém režimu jej lze zobrazit, kopírovat či zadat ručně; miliardy samostatných seedů se neukládají a totožné přirozené výsledky se normálně započítají.
49. Forecast pracovně vyhodnocuje přesnost po dávkách pomocí intervalů a stability distribuce v několika po sobě jdoucích dávkách. Primární metriky řídí zastavení, vedlejší ukazují vlastní přesnost; session lze při totožných vstupech prodloužit o další vzorky a nový údaj dopočítat z uchovaných statistik nebo deterministickým replayem.
50. Adaptivní Forecast Visualizer volí graf podle otázky. U zápasu pracovní `Match Outcome Landscape` skládá vzorky na ose `δ` kolem typické nebo nejpravděpodobnější oblasti, odděleně značí konkrétní nejpravděpodobnější skóre a hranici vítěze a při velkém počtu přechází z kuliček na poctivou agregovanou hustotu bez nucené Gaussovy křivky.
51. Forecast filtry mají režimy `Highlight` a `Focus`, vždy ukazují počet odpovídajících vzorků a nejistotu a mohou pokračovat do cílového počtu shod. `Natural Sampling` zůstává nedotčený; transparentní `Rare Event Accelerator` vytváří oddělený vážený child `Conditional Forecast` a nesmí usměrněné vzorky vydávat za běžné přirozené světy.
52. Kliknutí na konkrétní nebo reprezentativní Forecast vzorek otevírá `Scenario Inspector`; vzorek se na vyžádání rekonstruuje ze snapshotu, seedu, sample indexu a verze. `Pin Scenario` uloží jen lehký odkaz, poznámku a souhrn a připnuté scénáře jsou dostupné v původní session i na Runové stránce `Saved Scenarios`.
53. Vybraný vzorek nebo reprezentant filtrované množiny lze explicitně převést na branch v libovolném podporovaném bodě jeho historie. `Continue This Scenario` zachová již nasimulovaný náhodný proud, zatímco `Fork From This Point` převezme dosažený stav a další budoucnost znovu znáhodní; vždy se uloží úplná provenance.
54. `Why This Scenario?` pracovně ukazuje odhadované přispívající faktory bez předstírání jisté kauzality. `Quick Counterfactual` vytvoří jeden podobný replay a `Statistical Counterfactual` porovná více párových simulací s intervencí a bez ní; podporované zásahy mohou událost odstranit, nahradit, upravit, obrátit výsledek, neutralizovat nebo znovu vylosovat.
55. Counterfactual zachová celou minulost před bodem zásahu, provede vybranou změnu a od ní znovu nasimuluje všechny potenciálně ovlivněné následky. Původní budoucnost se uměle nedrží, pokud její konkrétní části Admin samostatně nezamkne.
56. World Package pracovně používá dvě nezávislé geografické vrstvy: Travel Regions pro hrubou fyzickou vzdálenost a kruhové Timezone Areas pro biologický posun. První verze nepočítá kilometry a přesný pobyt hráče; jet lag hrubě odvozuje z poslední známé turnajové zóny, směru a mezery mezi zápasy.
57. Už první verze může hráčům generovat oddělené predispozice `Jet Lag Resistance` a `Travel Resilience`; přesné škály, účinky a jejich vazba na rozhodnutý tříúrovňový Travel Load, jet lag, Fatigue a recovery jsou otevřené.
58. Silným směrem jsou automaticky rozpoznané dvojicové i vícečlenné rivality, více souběžných rivalit jednoho hráče, jejich historický vývoj a Manual Rivalry pro známou nesimulovanou minulost bez vymyšlených H2H. Číselné Rivalry Score je pouze slabý směr.
59. Manual Rivalry sama nemění los. Běžný Scenario Direction může transparentně zvýšit pravděpodobnost společných turnajů a vzájemných zápasů, zatímco záruka konkrétního setkání patří pod Future Lock.
60. Tournament Series může mít vlastní proměnlivé Prestige Score s typickým výchozím defaultem kategorie. Prestiž se změnou kategorie neresetuje, mění se postupně a Admin ji může upravit či zamknout; přesný výpočet je otevřený.
61. Oddělení obecného Prestige Score od individuálního Tournament Appeal je pouze slabý směr. Běžným směrem je zobrazovat přesnou interní hodnotu v Adminu a ve Vieweru spíše slovní úroveň, pořadí a historický vývoj.
62. Dobrovolný retirement má běžným směrem vycházet z průběžné individuální ochoty pokračovat, do níž vstupuje věk, zdraví, výkonnostní trend, ambice, výsledky, motivace, osobnost, očekávaná budoucnost, neaktivita, zranění, neúspěchy, úspěchy a blízkost významného cíle; nemá jít pouze o jeden věkový náhodný hod.
63. Pouze slabým směrem je, aby hráčská AI při kariérní krizi výslovně porovnávala pokračování jako Active, dočasný stav Inactive a dobrovolný retirement.
64. Po větší simulaci má Admin běžným směrem nabídnout znovu otevřitelný neblokující soukromý digest výsledků, změn, rekordů, překvapení, upozornění a Future Locks, aniž by jeho zavření nebo přečtení podmiňovalo další simulaci.
65. Oddělené `News Importance Score` pro Viewer a Admin je pouze slabý směr. Přesná škála, vzorec, prahy a název nejsou rozhodnuté; uvažovanými vstupy jsou například prestiž, překvapivost, význam hráče, rankingový dopad, rekord a rivalita.
66. Silným směrem je měnit lifecycle Tournament Edition přes explicitní Admin akce jako Cancel, Postpone, Edit Result nebo Force Resolve s povinným důvodem, impact preview a Audit Logem, nikoliv raw dropdownem.
67. Společné přehodnocení všech relevantních turnajů v jednom entry decision slotu je už rozhodnuté. Prozatímní zůstává konkrétní inteligence portfolia: faktory, váhy, náhodnost, práce s podobně výhodnými možnostmi, míra plánování dopředu a její postupné zlepšování v dalších verzích enginu.
68. Silným směrem je, aby změna sezonního Best N automaticky upravila všechny navazující budoucí sezony, které hodnotu pouze dědí, zatímco ruční sezonní overrides zůstanou chráněné.
69. Prozatímní pracovní interpretace krajů škály Financial Levelu je `0 = minimální přístup ke zdrojům` a `10 = téměř neomezený přístup k elitní přípravě, cestování a péči`. Samotná škála `0–10` a její testovací použití jsou pevné; význam mezistupňů a výchozí distribuce zůstávají otevřené kalibraci.
70. Silným směrem je jedna obecná zdravotní přestávka první verze bez detailního rozlišení původu či zavinění zranění a použití stejného základu `pokračovat / zdravotní přestávka / RET` také při náhlém zhoršení nemoci.
71. Pracovním, nikoliv pevným výchozím počtem první Match Reconstruction je deset kandidátů; hodnota se může po testování změnit.
72. Silným směrem je po prvním použití zapamatovat poslední zvolený počet kandidátů jako výchozí pro další rekonstrukci, přičemž jej lze před každým spuštěním změnit.
73. Pouze běžným směrem je statistická architektura Match Reconstruction: oddělené `Validate Constraints / Calculate Probability / Generate Matching Scenarios`, výskyty `k/N`, interval nejistoty, průběžné či cílově přesné výpočty, bezpečné early pruning, diagnostické plné průchody, transparentní Rare Event Accelerator a rozlišení logické nemožnosti od výpočetní neproveditelnosti. Význam `p / δ / α` je již rozhodnutý, ale jejich výpočet, pevný limit jedné miliardy simulací a přesné oranžové/červené prahy nikoliv.
74. Pouze slabým podmíněným směrem je trvalá Reconstruction Session po zavření okna; nepatří mezi požadavky první verze a má se přidat jen při úsporné retenci bez významné datové režie.
75. Pouze běžným směrem je pracovní obsah kompaktní karty kandidáta: výsledek a skóre gamů, délka, Match Performance obou hráčů, počet rally, konečná stamina a nejdůležitější mimořádná událost. Konečný obsah se navrhne později.
76. Prozatímním směrem je v první verzi nepřidávat automatický domácí bonus pouze podle národnosti. Případný pozdější model potřebuje skutečné místo utkání, bydliště či Home Base, tréninkové zázemí, publikum a individuální reakci hráče.
77. Pouze slabým směrem je skrytá `Match-Day Baseline` lepšího či horšího dne před zápasem. Nesmí nahradit skutečnou Match Performance vznikající z rally, soupeře, atributů, formy a aktuálního stavu a není rozhodnutým povinným vstupem první verze.
78. Pre-alpha katalog šesti kategorií a 57 aktivních atributů je od v49 rozhodnutý. Prozatímním směrem zůstává jeho výrazné pozdější testování, rozšiřování, slučování a změny taxonomie v dalších verzích enginu.
79. Silným směrem pro dobu po pre-alpha je ruční sloučení dvou skutečně totožných Runových entit pod jedno kanonické ID se zachováním druhého ID jako aliasu, bezpečným převodem vazeb a provenance všech zdrojů. Automatické sloučení pouze podle názvu je vyloučené.
80. Pro dobu po pre-alpha zůstává směrem pokročilé porovnání a vědomé slučování divergentních Package historií. Bezpečné minimum první verze – odmítnutí přepsání a případný import jako nový Package – je již rozhodnuté.
81. Širší zákaz tichého conflict resolution a nabídka všech proveditelných datově bezpečných možností jsou rozhodnuté. Pouze směrem zůstávají konkrétní field-level nabídky, pojmenování akcí, layout a přesné zacházení s entitou `Removed from source` v jednotlivých historických situacích.
82. Pro pozdější verze je směrem vlastní pravděpodobné očekávání hráčské AI, že se pravidelná Tournament Series uskuteční v podobném období i další sezonu, odvozené pouze z veřejné historie, pravidelnosti a významu. První verze tento odhad nepoužívá a skryté Edition Plans nesmějí být jeho zdrojem.
83. Prozatímní číselná mapa Potential OVR — FAX Master §11.2; existence jednoho měkkého Potential OVR a možnost jeho extrémně vzácného překročení jsou již rozhodnuté.
84. Prozatímní FAX výchozí distribuce typů vývoje — FAX Master §11.4.
85. Prozatímní FAX věkové středy a prime pásma — FAX Master §11.4; nejde o pevný skutečný peak hráče ani rankingu.
86. Potvrzeným směrem pro verzi 3+ je, aby se nízký Match Sharpness nejsilněji projevil na začátku zápasu a jeho bezprostřední vliv se během zápasu mohl částečně zmenšovat. Přesný intra-match model není součástí pre-alpha brány.
87. Prozatímní mužský elitní RallyCalibrationProfile pre-alpha cílí napříč reprezentativním vzorkem na medián přibližně `11–13` úderů a 75. percentil `19–23`; hráčské matchupové průměry se mohou podle stylu pohybovat přibližně `13,5–20`. Starý 95. percentil `42` je pouze historický benchmark, nikoliv zamčený současný cíl, a přesné tempo, higher-tail křivka i opening-end rate čekají na datový fit a testování.
88. Prozatímní mužská elitní kalibrace běžných mezer mezi rally míří převážně na `8–18 s` a průměr kolem `13 s`; velmi rychlé navázání může být přibližně `5–9 s`, přirozený reset po mimořádné zátěži `15–25 s` a interval nad `30 s` obvykle potřebuje samostatný důvod nebo time-wasting posouzení. Nejde o pevnou lhůtu ani tvrdý cap a profil se bude testovat na větších současných datech.

---

# 30. Hlavní otevřené a odložené otázky

Každý očíslovaný bod této kapitoly je od verze 48a stabilní **široký okruh nezodpovězených nebo výslovně odložených otázek**. Jeho kanonické označení vzniká doplněním čísla na tři místa: bod 1 je `OQ-001`, bod 37 je `OQ-037` a bod 69 je `OQ-069`. Toto označení dovoluje otázku přesně citovat, aniž by se měnil původní souvislý registr.

`OQ` není nový status. O skutečném stavu vždy rozhoduje text bodu a odpovídající detailní kapitola: jeden široký okruh může současně obsahovat již rozhodnutý základ, otevřený detail i část odloženou na později. Atomické podotázky skutečně nutné pro první pre-alpha verzi jsou odděleně vedené v kapitole 31 jako `PAQ`; tím se zabrání tomu, aby se kalibrace, technický detail, Official Run obsah a uživatelské produktové rozhodnutí zaměnily za jednu otázku.

**Příklad:** `OQ-037` zahrnuje dlouhodobou historii losu. `PAQ-093` z ní izolovala otázku neměnné `Draw Version`, která byla následně rozhodnuta ve v69; další detaily okruhu zůstávají otevřené.

## Runy, ukládání a branche

1. Detailní UX operation-scoped validace, konkrétní checklisty, katalog budoucích simulačních akcí a případný neblokující onboarding. Hierarchická prerequisite matice současných rozsahů, blokování pouze zvoleného závislého scope, progresivní validace dlouhého horizontu a vyloučení povinné globální Setup/Start brány jsou od v57 rozhodnuté.
2. Přesný automatický formát odvozeného názvu při kopírování nebo importu Runu, pravidla porovnávání velikosti písmen a drobné UX pozdějšího přejmenování branchí. Jedinečnost názvů Runů napříč aktivními i archivovanými Runy, jedinečnost názvů branchí uvnitř Runu a výchozí řada `Timeline N` s upravitelným návrhem jsou rozhodnuté.
3. Úplný konečný seznam datových skupin a nejjemnější granularita `Pokročilé kopie` Runu; její dva režimy, doplňování závislostí, preview a nové `run_id` jsou rozhodnuté. Dále přesné obrazovky, importní volby, rozsah snapshotu a detaily životního cyklu sessions Test Labu; globální přístup bez Runu, Match/Tournament/Player režimy, read-only vestavěný baseline, oddělená session, provenance a nulový dopad na zdrojový Run jsou rozhodnuté.
4. Úplný katalog rizikových operací vyžadujících automatický fork-safe checkpoint a jeho technický formát. Je rozhodnuto, že checkpointy nevznikají periodicky, ruční lze vytvořit kdykoliv a automatický vzniká před operací schopnou nahradit nebo odstranit uložený stav či budoucnost.
5. Přesné algoritmy rozdílového ukládání, deduplikace, komprese, interval technických snapshotů a výkon obnovy; přesná kapacita Undo/Redo v jedné relaci, slučování rychlých editací a jeho chování po částečném uložení. Každý Save vytváří verzi, umělé storage limity neexistují a částečné ukládání logických balíčků je rozhodnuté. Od v50 je rozhodnutá také hranice Working Draft/Saved Revision, simulace z validního draftu, potvrzovací diff, zákaz běžného Save při červené chybě a možnost uložit nezávislé validní balíčky; otevřený zůstává přesný katalog těchto balíčků a frontendové provedení.
6. Retence, velikost, více souběžných recovery draftů a jejich vztah k novější pracovní relaci nebo Candidate Branch recovery. Základ obnovit / read-only prohlédnout / zahodit je rozhodnutý.
7. Retence dočasně obnovených Candidate Branches, přesné chování jejich odstranění a okamžik uvolnění recovery dat po běžném uložení.
8. Přesné vizuální provedení, badge, filtry a přechody rozhodnutých lifecycle stavů `Working / Completed / Archived` a samostatných os původu, editovatelnosti a validity. Samotný stavový model je rozhodnutý a nesmí zavést povinný globální přechod `Setup → Active`.

## Packages, země a populace

9. Přesné pokročilé UX, priority a field-level varianty řešení konfliktů při importu více Packages stejného typu nebo při výslovném přenosu novější verze zdroje do existujícího Runu. Rozhodnuté jsou source identity, Run-local ID, no-op stejné verze, bezpečný výběr části aktualizace, zákaz tichého přepsání a pre-alpha fallback divergentní historie jako nového Package. Ruční kanonický merge a pokročilé porovnání či slučování divergence zůstávají směry mimo pre-alpha.
10. Úplný field-specific katalog, přesné konfigurační UI, validace a migrace hodnot dostupných na jednotlivých úrovních. Samotná hierarchie `Official default → Package → Run → season → Competition System → Tour → Category → Series → Edition Plan → Edition → phase → round → match`, nearest-permitted-override pravidlo, provenance, lock minulosti a užší Match Format výjimka jsou od v62 rozhodnuté.
11. Přesný datový formát, Admin UX a validace vzniku, deaktivace, reaktivace a nahrazení Competition Systems, Tours a Categories. Historická proměnlivost, stabilní číselná ID, nerecyklování ID, sezonní hierarchie, lokální význam `tier_rank`, speciální `tier_rank = null`, dědění pořadí i sourozenecká unikátnost názvů jsou rozhodnuté. Shodný `tier_rank` více srovnatelných sourozenců je výslovně odložen do dalších verzí.
12. Individuální kompatibilita a migrace World, Category, Series, Calendar a Setup Packages vůči starší či novější verzi schématu enginu; heuristické matching a detailní pozdější ruční mapping UX unresolved referencí; konfliktní priority; konečný obsah Setup mapování a přesná souborová schémata. Významová hranice Series versus Calendar Package, nedestruktivní partial scope všech pěti typů, přesné automatické vyřešení podle kompatibilní source identity, bezpečné pre-alpha minimum chybějící závislosti, Setup version snapshot, aplikace neúplného Setupu a Package version lifecycle už jsou rozhodnuté. Samostatně zůstávají otevřené přesné schéma již schváleného `Player Package` a katalog dalších budoucích typů.
13. Country Model V1: přesné váhy a vzorce šesti ratingů, význam hodnot škály `1–10`, conversion rates, velikost každého ročníku talentů, kalibrace konkrétních zemí, odvození Effective Squash Pool / Competitive Depth / Talent Discovery Rate / Professional Conversion Rate / Current Country Strength a pozdější dynamický historický vývoj ratingů; jejich autonomní změny jsou mimo první pre-alpha dle v72. Rozhodnuté jsou názvy, významy, škála 1–10 s krokem 0,1, oddělení faktických a odvozených hodnot a zákaz přímého národního vlivu na vrozený talent. `style_dna` zůstává odložené do zralé atributové a stylové verze.
14. Přesné mapování libovolně pojmenovaných sloupců, úplná sada doménových validátorů a konkrétní vzhled CSV/XLSX importního editoru. Staging preview, přesné vysvětlení chyb, opravování bez nového uploadu, bezpečný částečný import nezávislých řádků a atomický zápis jsou rozhodnuté.

## Hráči

15. Kalibrace počátečního poolu a baseline rankingu; tři předstartovní rankingové varianty a jejich hranice určuje §9.1. FAX testovací minimum a otevřený canon viz FAX Master §9.1 a §31.19. Finální rozložení a číselné policy nejsou vybrané.
16. Přesný model hráčské AI pro week Přechodu mezi profesionály (v87) a volbu první platné turnajové přihlášky nebo získání wild card: váhy schopností, věku, osobnosti, příležitostí a kumulativního tlaku. Formální trigger, implicitní přijetí definitivně přidělené WC, trvalost statusu po neúspěchu pod cutem, počáteční `NR`, zařazení až v následujícím Official Ranking snapshotu i prakticky jistý, nevynucený přechod s evidencí vzácné výjimky dle 9.2/v87 a zdravotní výjimkou v72 jsou rozhodnuté.
17. Přesný název juniorského statusu, grafické rozložení profilu, podoba souhrnných statistik juniorského mistrovství světa a vzhled prázdné juniorské sekce.
18. Přesná matematika developmentu, růstu, plateau, decline a návratů; hráčská inteligence, scouting, odhad soupeře, paměť, tvorba gameplanu a kariérní i zápasová adaptace stylu. Pevný jediný `peak_week` je vyloučený. Rozhodnuté jsou typy `Early Bloomer / Standard / Late Bloomer`, jejich celoživotní stálost, nezávislost na potenciálu, jednoduchý posun společné křivky o `−3 / 0 / +3` roky a princip dřívějšího poklesu fyzických schopností oproti možnému pozdějšímu růstu technických, taktických a mentálních schopností. Distribuce `16/68/16` a středy `26/29/32` jsou pouze prozatímní; otevřené zůstávají přesné atributové křivky, development matematika, rozhodovací váhy, chyby odhadu a kalibrace.
19. Přesné kontextové váhy 57 aktivních pre-alpha atributů, konkrétní první OVR váhy a normalizace, pozdější individuální váhové profily, pravděpodobnostní křivka vývoje v okolí a nad Potential OVR, distribuce potenciálových labelů a pokročilá granularita potenciálu. Rozhodnuté jsou atributová škála `0–200`, samostatné uložení všech 57 hodnot, jejich kontextové používání, organizační role kategorií, OVR `0–200` jako normalizovaný vážený průměr, oddělená letter škála potenciálu `L+–F−`, jeden celoživotně pevný měkký Potential OVR bez per-attribute stropů, možnost extrémně vzácného překročení a absolutní OVR cap `200`. Číselná mapa Potential OVR zůstává prozatímní.
20. Přesná matematika Form, Experience, Match Sharpness, Match Preparation, výšky, hmotnosti, zdraví, dlouhodobé únavy, recovery, travel a nového Financial Levelu. Rozhodnuté hráčské základy zahrnují Experience `General + High-Pressure`, Match Sharpness `0–100 %`, Match Preparation `0–100 %`, tři dynamické fyzické a dva mentální bary a kontinuitu Fatigue bez resetů. Zdravotní minimum od v50 rozlišuje Injury/Illness, více souběžných záznamů, Severity `0–100`, typové profily, lifecycle `At Risk / Active / Recovering / Recovered`, nejisté rozmezí zotavení, individuální predispozice, nesčítavé skládání, jednotný kontextový Health Check a oddělení engine truth od hráčova nedokonalého odhadu. Financial Level `0–10` je experimentální dynamický odhad zázemí bez účetnictví, s malými oddělenými účinky a bez obecného přímého match bonusu; ligový squash se nemodeluje. Otevřené zůstávají všechny číselné křivky, pravděpodobnosti, skládání, detekce, léčba, výchozí distribuce a update Financial Levelu, AI prahy, rozhodnutí nastoupit a RET/W/O či lékařský zákaz. U travel jsou rozhodnuté Travel Regions, kruhové Timezone Areas a `Low / Medium / High Travel Load`; otevřené zůstávají jeho prahy, síla, topologie, odeznívání a hlubší vazba na výkon.
21. Úplný workflow, doklady, kalibrace a detailní Admin UX Sporting Representation zůstávají otevřené; konkrétní otevřená pravidla a výjimky FAX viz [FAX Master §10.3](FAX_MASTER_VISION.md). Pevné už je oddělení `origin_country_id` od časově verzované Sporting Representation, její typy `Country / World / Neutral` (FAX označení `FAX Neutral`, viz FAX Master §10.3), jejich účinky na individuální Tour i nepřepisování historických výsledků. D2A určuje, že týmová způsobilost Neutral vychází ze schválené verzované policy konkrétního balíčku (§10.3).
22. Přesné AI důvody a pravděpodobnosti vstupu do `Inactive`, dobrovolného retirementu a comebacku, Viewer/Admin workflow ruční změny a jejich načasování uvnitř weeku. Pro retirement už existuje běžný faktorový směr a pouze slabý směr třícestného porovnání `Active / Inactive / retired`; konkrétní algoritmus se má kalibrovat až nad funkční první verzí. Je rozhodnuté, že pouhá dlouhá absence status nezmění a první platná Tour přihláška nebo přijatá WC obnoví `Active` i bez průchodu cutem.
23. Přesná vizuální stylizace, responzivní zkracování a lokalizace již rozhodnutého rozlišení shodných jmen. Funkční fallback `Sporting Representation + birth year → birth_year_week → stabilní veřejný diskriminátor`, povinný kontext vyhledávání a technická identita `player_id` jsou od v57 pevné.

## Turnaje a zápasy

24. Konkrétní otevřený Official FAX katalog viz [FAX Master §14.2](FAX_MASTER_VISION.md). Funkční hierarchie `Competition System → volitelný Tour → Category`, sezonní přesuny při zachování identity a oddělení tierových od speciálních kategorií jsou již rozhodnuté.
25. Přesné číselné bodové tabulky, případné prize-money částky, konkrétní kapacity pavouků a kvalifikací a další sezonní hodnoty jednotlivých kategorií. Rozhodnuté jsou Ranked default, možnost typu `Unranked Only`, povolené statusové přechody a mimořádné odebrání statusu, úplnost bodů pro zveřejněnou Ranked Edition, sezonní dědění bodové tabulky, její Q + Main Draw struktura a nepovinné prize money první verze.
26. Zbývající další entry cut-offy, konec dostupnosti jednotlivých náhradních zdrojů a jejich vztah k Draw Weeku. `Redraw Cutoff` na začátku předposledního a `Draw Freeze` na začátku posledního procesního okna jsou už samostatně rozhodnuté pro Qualification i Main Draw; Final Commitment má od v73 default na konci Qualification Entry Window s Edition override. Plošný week lock už není současné pravidlo; dostupnost a disciplinární důsledky určuje 13.6/15.1.
27. Přesná sankční tabulka konfliktů, pozdních odhlášení a no-show: velikost odečtu bodů, délky `X` weeků a okamžik účinnosti či expiry Disciplinary Zero, kombinace více provinění, důkazní standard a další omluvitelné důvody. Základ stavově závislých uzávěrek, rostoucí závažnost, skládání nul, zdravotní výjimka a skutečná časová/travel dostupnost jsou rozhodnuté. Dva turnaje téhož weeku nejsou plošně zakázány; neodehratelné konflikty se posuzují podle skutečného průběhu. Pro pokročilejší verzi zůstávají přesná hrací období, případné dva krátké turnaje v jednom weeku, clash lift, detailní doprava a víza.
28. Přesné weekové načasování kvalifikačních fází a číselné Q bodové tabulky. Rozhodnuté jsou jedna Q stage hodnota, její přičtení k Main Draw složce u kvalifikanta i LL, vyšší hodnota `Qualified` než LL a společné jedno místo v Best N.
29. Detailní FAX/Admin lifecycle UI, složité přesuny přes hranici sezony, další mimořádné kompenzace a okrajové podmínky výslovného přiznání výsledku či titulu. Třívrstvý katalog a přechodová matice, explicitní doménové akce, `Postponed / Cancelled / Suspended / Abandoned`, jejich sportovní důsledky i hranice krátkého přerušení podle Match Day Slotu jsou od v62 rozhodnuté.
30. Kurty, venues a případné budoucí přesné časy. První verze už má denní Match Day Slots, tvrdé scheduler podmínky, přesné lexikografické fair-rest priority, pevné uložené pořadí, feeder placeholdery, carryover a minimální přepočet po zveřejnění. Otevřená zůstává číselná délka a kapacita slotů, detailní optimalizace v rámci shodných priorit, složité odklady, přeložení, paralelní kurty a venue logistika. Vliv rychlosti či pomalosti prostředí, odskoku a dalších podmínek kurtu je výslovně určen až pro pozdější pokročilou verzi a první verze jej ignoruje.
31. Přesný obecný vztah technického statusu `Default` k DQ, konkrétní katalog a sazby disciplinárního forfeitu bodů či prize money po DQ zahájeného zápasu a pravděpodobnostní model RET/W/O/DQ/ABN. Při obnovení suspendovaného zápasu je už rozhodnuto, že zdravotní nemožnost pokračovat znamená RET, neodůvodněné odmítnutí či no-show Default a vnější příčina ABN. DQ před startem s nulou bodů i prize money a sportovní výhra/prohra po zahájeném DQ jsou rovněž rozhodnuté.
32. Přesná matematika rally-by-rally Match Enginu: transition probabilities mezi pěti stavy kontroly, pravděpodobnosti terminálních incidentů, kontextové váhy atributů, styly, gameplany a úsilí, dva mentální a tři fyzické bary, finální kalibrace délky, úderů, pace, individuální zátěže, podání a interference. Granularita bez shot-by-shot simulace, čtyřvrstvá pipeline, atributové role, čtyřosý styl/gameplan, setrvačné transitions, `0–24` segmentů, opening podání, ground truth, rules resolver, terminální katalog, Rally Resolution Record, společný zdroj délky/úderů/workloadu, RallyCalibrationProfile, kauzální tempo mezi rally i neměnný hashovaný Rally Event/Post-Rally Snapshot log jsou rozhodnuté. Stejně tak Step Back/Forward, Auto Play a Replay používají uloženou pravdu bez rerunu RNG. Otevřené zůstávají přesné matice a distribuční křivky, datový fit, retence alternativních pracovních cest po opuštění zápasu, ruční override AI, kalibrace analytického připsání, finální restartové distribuce a conduct thresholds, zdravotní triggery, účinek ošetření a matematika dalších přerušení. Minimální turning, further attempt, zásah hráče míčem i taktické tempo patří do pre-alpha; chyby a individuální profily rozhodčích, detailní review, přesné trajektorie a jemná subjektivita enforcementu zůstávají pokročilé.
33. Mimořádné edge cases seed cascade, detailní atomické preview a pravidla vědomého ručního porušení standardního repair workflow. Běžné tři fáze, tier-aware cascade, zachování seed čísel, přímá náhrada nenasazeného slotu a zákaz automatického úplného redraw po příslušném cut-offu jsou již rozhodnuté.
34. Zbývající skupinové/LL extrémy a empirické fairness testy. Skupinový RET, srovnání srovnatelných stejných pozic, absence jediného šampiona u více samostatných skupin a základ křížení již určují 15.14 a 31.25; nevedou se znovu jako zcela otevřené.
35. Přesné váhy turnajové AI pro WC/RWC a detailní historie. Pořadí RWC od v73 navrhuje AI s vysvětlením, Admin je může výslovně upravit; použije se uložené pořadí a skutečná dostupnost. Široká Admin možnost s vysvětlením pro/proti je potvrzená; hráčské žádosti o WC jsou pozdější směr. Dosavadní RWC priority a provenance zůstávají.
36. Přesný celkový počet, názvy, délka a výchozí rozložení časných procesních oken uvnitř weeku, optimalizace souběžných turnajů, vztah samostatných Qualification a Main Draw plánů a mimořádné edge cases přesunu hráče z hotového Q losu. Pevné už je, že existuje jediná globální osa Simulation Slots, procesní okna začínají na jejích hranicích, Match Day Slots se na ni mapují a dependency scheduler dovolí současnost jen nezávislým událostem.
37. Jemný draw UX a retence porovnání. Neměnná Draw Version po každém potvrzeném losu či opravě už je rozhodnutá ve v69; preview ji nevytváří.
38. Team World Championship: konkrétní otevřená pravidla i rozhodnutá FAX policy viz [FAX Master §26.3](FAX_MASTER_VISION.md). Obecná minimální validace `roster_capacity` a detailní Admin workflow mimořádných náhrad zůstávají otevřené; konfigurovatelný atribut kapacity, default roster locku a technické W/O bez falešné individuální historie jsou rozhodnuté (§26.3).
39. Kontinentální a národní soutěže a olympijské hry zůstávají cílovým obsahem, nikoliv podmínkou první pre-alpha. Individuální MS je pro pre-alpha rozhodnuté v 26.2; olympijské kvóty, formát a periodicita jsou pozdější téma.
40. Kalibrace a přesný datový kontrakt souhrnné Elite, Challenger a Development Tour; základ umístění, bodů, titulů, prize money a přiměřených důsledků bez smyšlených match/H2H logů už určuje 14.3.

## Rankingy, historie a predikce

41. Protected Ranking: přesná taxonomie a ověřování důvodů, omezení přerušené absence, definitivní výpočet hodnoty, speciální LL okraje (řazení bez PR je rozhodnuté v72), zdravotní hranice nového zranění a speciální PR okraje. Časování spotřeby, pokračování stejného nedoléčeného zranění a souběh případů mají rozhodnutý pre-alpha default v73; pozdější Run/season nastavitelnost se doplní bez retroaktivních změn. Tříletá aktivace, základ spotřeby, tie-break a současné povolené kategorie už mají Official Run default.
42. Přesné barevné prahy doporučení Best N a technický impact preview dědičnosti. Minimum 1, doporučené pásmo 10–18, stupňované neblokující upozornění a samostatná sezonní policy jsou rozhodnuté; automatické propsání do všech budoucích zděděných sezon zůstává silným směrem.
43. Přesné číselné Qualification points pro jednotlivé kategorie, sezony a stages. Jejich jedna-stage hodnota, aditivní vztah k Main Draw, rozdíl kvalifikanta a LL, BYE unlock a jedno společné Best N místo jsou již rozhodnuté.
44. Přesný Live Ranking a propadávání bodů uvnitř weeku.
45. Country Ranking: jeho význam a vzorec jsou výslovně odložené do doby, kdy bude fungovat základ simulace a vzniknou srovnatelná data. Race, Elo, Form a další metodiky zůstávají otevřené samostatně. Budoucí FAX Game má používat veřejné výkonové OVR oddělené od Admin truth, ale přesná data, období, atributy, vzorec a Viewer UX se vymyslí později.
46. Technický model historických snapshotů a dopočtu po změně minulosti. Od v50 je rozhodnuto, že velká změna atributu nabídne okamžitou změnu nebo `Dopočítat historický vývoj`, tři pre-alpha režimy přirozené/přesné/podobné historie, kandidátní cesty, tvrdý soutěžní skelet přesného režimu, měkké cíle podobnosti, výpis odchylek a development guardrails. Otevřené zůstávají algoritmus cest, metrika podobnosti a realističnosti, kalibrace `p / α`, výkon a přesná technická propagace; samostatné osy rozsahu × míry zachování jsou výslovně odložené do dalších verzí.
47. Awards a Player of the Year.
48. Konečný kontrakt Forecast Enginu: matematika Absolute a Viewer/Public Prediction, definice „absolutní“ modelové pravděpodobnosti, přesnost a confidence intervaly, práce se vzácnými výsledky, maximální praktický rozsah, Target Accuracy, dávkové stopping rules, stabilita distribuce, primární a vedlejší metriky, průběžná agregace, dostatečné statistiky a continuation state, dočasná pracovní data, retence, cache, deduplikace a profily Compact/Reusable. U Forecast seedu zůstává otevřený konkrétní derivační algoritmus, reprodukce napříč hardwarem a dlouhodobá dostupnost starých modelových verzí; samotný 256bitový master seed, sample index, přesné opakování a nový náhodný běh jsou silným směrem. Dále jsou otevřené přesné adaptivní grafy, mapování nuly a os, reprezentativní body agregovaných oblastí, filter builder, uchovávané značky, Natural Sampling, Rare Event Accelerator, importance weights, efektivní velikost vzorku a pravidla oddělených Conditional Forecasts. U Scenario Inspectoru a Saved Scenarios zůstává otevřený formát replaye, retence pinů, výběr reprezentativních scénářů, materializace do branche a migrace provenance. U counterfactualů přesný kauzální model, párování seedů po divergenci, intervenční katalog, vysvětlení vlivu, confidence contract a side-by-side UX. Dále scenario overrides a porovnávání, datový formát reportu, resolution rules a vztah k Candidate Branches a Compare States. U Future Locks přesná matematika Feasibility, Natural Absolute Probability a Forcing Cost, cílené generování a korektní váhy, konečný katalog přesných/rozsahových/agregačních podmínek, kombinace více locků, bottleneck výpočet, statusy, warning prahy, conflict UX, aplikace do současné či nové branche a přepočet minulosti. Výslovně přeskočený a otevřený zůstává životní cyklus pozdější úpravy nebo odstranění nesplněného či splněného locku. `Conflict Fork` i `Scenario Direction` jsou pouze běžné směry; u Direction navíc zůstává otevřený rozsah, období, síla, skládání a systémy, které smí ovlivnit. Významy `p`, `δ` a `α` jsou již oddělené; otevřené zůstávají přesná definice typické oblasti, nula, znaménka jednotlivých perspektiv, normalizace, multimodální a vícerozměrné výsledky a agregace. U Forecast Markets přesná definice možností a `Other`, frekvence či triggery přepočtu, fair odds, bookmaker marže, případná simulace tržních účastníků, historické grafy, Viewer web a ochrana před future leakem.

## Technika a UX

49. Determinismus a seed contract celého enginu; otázka byla 5. 8. 2026 výslovně přeskočena. Determinismus samotného losu je rozhodnutý, reprodukovatelnost konkrétních Forecast vzorků je užší silný směr a nově je rozhodnutý úzký retry contract neúspěšného batch procesu. Ani tyto tři užší kontrakty samy neuzavírají obecnou otázku.
50. Úplná tabulka konkrétních Admin/Viewer route protějšků a celý strom jednotlivých stránek; obecný přenos Runu, času, objektu a podstránky, mapování do současné `Viewer Branch` i vysvětlený fallback už jsou rozhodnuté. Od v50 je rovněž rozhodnuto, že nové označení Viewer Branch začne působit až potvrzeným Save. Dále zůstávají otevřené přesný layout a případné budoucí další vstupy `Squash Engine Home`; úplný obsah Run `Home`, přesná vizualizace a případná klikatelnost jeho segmentů podle skutečného počtu sezon a W (§27.17; v82) a jejich vztah k prohlíženému versus nejnovějšímu času; detailní podstránky schváleného Run Admin stromu, zejména `World` a `Rankings & Analytics`; hlavní navigace a obsahové bloky obou Home jsou od v75 potvrzené podle 27.17; přesný obsah řádků, filtry, řazení a rozložení tří akcí na `Všechny Runy`; jemný layout kategoriálních Packages seznamů a detailu; jejich rozcestník, hybridní dohledatelnost, tři záložky a samostatné selektivní použití jsou rozhodnuté ve v76 podle 27.18; navigace při neuložené práci a jemné chování hover/pin sidebaru; vztah globální lišty k navbaru jednotlivého Viewer webu; konkrétní otevřený FAX obsah MSA a dalších webů viz FAX Master §23.5–23.6 (původní OQ-50); společný mechanismus veřejných webů a zpráv je v §23.5–23.6; detailní layout, zoom, seskupování, filtry, barvy a výkon rozhodnuté mapy branchí s časovou osou Historie Runu; případná budoucí synchronizace samostatného Viewer okna. U Forecastu navíc přesný Visualizer pro jednotlivé typy otázek, Match Outcome Landscape, živé a agregované kuličky, Highlight/Focus, Conditional Forecast, Scenario Inspector, `Why This Scenario?`, Saved Scenarios, výběr bodu pro materializaci branche a side-by-side counterfactual UX. Dále editor Future Locks, strom jejich závislostí, jednotlivá a společná pravděpodobnost, feasibility/bottleneck report, vykřičníky a návrhy řešení, compare Candidate Branches pro případný Conflict Fork a Admin-only provenance bez future leaku do Vieweru.
51. Přesné Viewer reveal režimy; otázka byla 5. 8. 2026 výslovně přeskočena a pracovní názvy `Public / Ratings / Full Reveal` nejsou rozhodnuté. Pro zdraví je již rozhodnuto, že Admin zná pravdu a Viewer pouze tehdy veřejnou nebo odhadovanou informaci; otevřený zůstává konkrétní vizuální a pravděpodobnostní model odhadu.
52. Přesný vzhled BYE compact/full pohledu, draw badge a přepínače individuální/skupinové podrobnosti.
53. Přesné formáty exportů, přípony, komprese, schema migration, rozpoznání společného předka a nejjemnější granularita. Tři rozsahy exportu Runu, přenos pěti současných Package typů, zachování `package_id + version`, nové Package-scoped ID entity vyexportované z Runu, přesně uživatelsky vybraný Package payload a bezpečný kontrakt kompatibility jsou rozhodnuté; workflow stejného `run_id` má od v73 rozhodnuté dvě pre-alpha volby (kopie nebo potvrzená obnova se zálohou/diffem); interní ID remapping a technické provedení zůstávají k implementaci.
54. Číselné hranice storage varování, přesnost měření vlastních a sdílených dat, odhady uvolněného místa, cache, výkon a bezpečná kalibrace dočasné diskové rezervy. Žádné umělé kvóty ani tiché automatické mazání nebudou.
55. Compare States: konečné potvrzení dvou silně navržených režimů pro různé weeky, pravidla oddělení běžného časového vývoje od divergence, filtry, agregace a přesná podoba porovnání.
56. Zdroj nebo generování historických směnných kurzů, základní měna tabulky, zaokrouhlování a inflace.
57. Přesná definice důležitých momentů, detail Task Center feedu, soukromého post-simulačního digestu a výpočet odhadu zbývajícího času; technická serializace okamžitě pozastaveného mid-match stavu, nejjemnější granularita plánovaného zastavení, automatické pokračování jednotlivých typů úloh po restartu, lock matice branch-local/Run-global dat, řazení čekajících změn a souběh úloh v různých branchích či Runech. Pro Forecast navíc kalibrace pilotního benchmarku a odhadu času, RAM a pracovního prostoru od 10 po miliardy pokusů, bezpečné průběžné přidávání vzorků, deterministic replay, dopočítání nových metrik, prodloužení horizontu, rekonstrukce připnutého vzorku, rare-event sampling, uvolnění dočasných dat a pozastavení či zastavení bez poškození agregovaného reportu. U Future Locks také výkon cíleného hledání proveditelných světů, průběžná detekce nekompatibility a bezpečné zastavení nebo conflict návrh při pozdější změně vstupů.
58. Přesné profily podrobnosti simulace, jejich případná hierarchie, hranice povinných výpočtů a technické podmínky zpětného dopočtu pravděpodobností. Silným směrem je, že Absolute Forecast dědí detail Runu a odděleně volí pouze podrobnost reportu; otevřená zůstává hranice Report Detail, případný jasně neabsolutní Fast Estimate a kompatibilita Forecast reportů mezi verzemi detailu.
59. Konečná taxonomie původu dat a její skládání při kopírování, importu, větvení a regeneraci; dále provenance Forecast Session, sample indexu, seedu, Conditional Forecastu, pinu, materializované branche a counterfactual intervence. Stejně tak provenance Future Locks, jednotlivých vynucených kroků, přirozeně dosimulovaných detailů, splněných podmínek a případných Scenario Directions tak, aby Admin dokázal rekonstruovat zásah bez jeho prozrazení Vieweru.
60. Přesná taxonomie, granularita, veřejnost, technické uložení a retence World Events; úplný katalog automatických upozornění, editor a rozsah watchlistů, možnosti ztišení, seskupovací klíče a časová okna, badge a řazení Notification Centeru, textové šablony a seskupování veřejných událostí do Viewer zpráv. Rozdělení World Event Log / Audit Log / Task Center / Notification Center, globální tři úrovně závažnosti, operation-scoped blokování, Admin zvonek, zákaz technických upozornění ve Vieweru, autoritativní vazba automatické MSA zprávy na veřejný World Event a announcement gating Tournament Edition jsou rozhodnuté. Otevřený zůstává přesný katalog Announcement, Tournament Update a Emergency Update událostí; `News Importance Score` je pouze slabý směr.
61. Geografie a cestování: přesný počet a síť Travel Regions a Timezone Areas, jejich import a validace ve World Package, východní/západní koeficienty, křivka aklimatizace, prahy a matematika rozhodnutého `Low / Medium / High Travel Load`, přesná kontrola proveditelnosti navazujících weeků, vztah Travel Resilience a Jet Lag Resistance k výkonu a případný budoucí model polohy, Home Base, letů, tras, příjezdů, víz, publika a domácího efektu. Home Base byl pro současnou verzi výslovně přeskočen a absence automatického bonusu jen podle národnosti je zatím prozatímním směrem.
62. Rivality a rekordy: automatická detekce dvojicových a skupinových rivalit, jejich vznik, zánik, překryvy, Manual Rivalry, přesná vazba na Scenario Direction a Viewer H2H UX. Rivalry Score je pouze slabý směr. U rekordů jsou podle v71/v84 rozhodnuté kontexty, základní katalog, historie držitelů a žebříčky s filtry/Saved Views (21.3.1/27.24); otevřené zůstávají detailní formule a rozšířený katalog, jednotná výpočetní vrstva je technický směr.
63. Prestiž turnajů: číselná škála, typické defaulty kategorií, automatické vstupy a tempo změn, Edition modifier, Admin lock/override, ochrana před zpětnou smyčkou a dopad na entry AI. Oddělený Tournament Appeal je pouze slabý směr; Admin přesná hodnota a Viewer slovní či pořadové zobrazení jsou běžným směrem.
64. `Week Transition`, globální `Simulation Slots` a turnajové `Match Day Slots`: hlavní atomické pořadí Week Transitionu, frozen slot-start contract, jediná globální časová osa, účinnost procesních oken na hranici slotu a mapování jednoho Match Day Slotu na jeden či více navazujících globálních slotů jsou rozhodnuté. Otevřené zůstávají úplný katalog a matematika týdenních podkroků, datový formát snapshotu, detailní dependency graph, přesná klasifikace konfliktních skupin, pravidla jiných než zápasových událostí, optimalizace, rest minima, kapacity dnů a případné pozdější hodiny. Žádný pevný počet sedmi globálních slotů ani sedmi procesních oken rozhodnutý není.
65. `Season Transition`, Season Builder a Edition Plans: hlavní atomické pořadí, Season Closing Ranking, zákaz Edition přes W→1, materializační triggery/atomicita/conflict behavior, více Editions, nepřekryvnost a číslování podle prvního skutečného startu jsou rozhodnuté. Otevřené zůstávají schéma Closure Markeru, katalog season-scoped hodnot, pořadí nezávislých podkroků uvnitř uzavřených vrstev, konečný UX, verze šablon, layout všech 50 Inherited Plans, texty a pokročilé řešení konfliktů a opravy už materializovaného kalendáře.
66. Tournament Edition lifecycle a veřejná znalost: tři vrstvy stavů, úplná pre-alpha přechodová matice, doménové Admin akce, společný Viewer/AI announcement week, public version timing, Tournament/Emergency Update a 2×2 mimořádný stav jsou od v62 rozhodnuté. Otevřené zůstávají detailní UI, některé vyšší kompenzace, přesuny přes sezonu a šablony veřejných eventů; vlastní pravděpodobné očekávání pravidelných turnajů hráčskou AI je až směr dalších verzí.
67. Entry historie a souběžná rozhodnutí: konečný status katalog `Tournament Entry/Application` včetně `Still Competing`, detailní Viewer označení předběžných listů, konkrétní portfolio optimalizace hráčské AI, staging datový model a chování při změně vstupů nebo verze algoritmu. Historický objekt, společný slot-start snapshot, společné přehodnocení turnajů a zveřejnění aktuálního seznamu po dokončeném konfliktním entry batchu jsou rozhodnuté. Od v50 je upřesněno, že tento konfliktní batch je atomický, ale nezávislé skupiny stejného globálního slotu mohou commitnout samostatně; retry při stejných vstupech drží stejný seed/výsledek. Přesné rozpoznání kauzálních hranic, faktory, váhy a chytrost AI zůstávají otevřené.
68. Match Reconstruction: úplný katalog, kombinovatelnost a hard/preferred status constraints, feasibility a validační prahy, algoritmy přirozeného hledání, bezpečného early pruning, vynucení, nearest-distance a rozmanitosti kandidátů, výkonové rozpočty a warning prahy, přesný probability/naturalness model, kalibrace `δ / α`, provenance, konečný výchozí počet, retence preview/session a výslovně uložených alternativ, batch workflow a detailní Admin UI. Rozhodnuté jsou ručně uzamčené vstupy, nastavitelný počet kandidátů, oddělení Pre-match Form / Match Performance / Post-match Form, řaditelný kompaktní přehled s výchozím pořadím nalezení, úplný read-only detail, nový kandidát po simulačně významové editaci spuštěné tlačítkem, dočasná historie do potvrzení, autoritativní commit pouze vybraného validního kandidáta. Dřívější tři cesty při problému včetně forcing režimu jsou podle v71 odloženy k testování, nikoliv schválenou povinnou nabídkou. Statistické passy, Rare Event Accelerator a přesný obsah kompaktní karty jsou pouze směry podle kapitoly 17.9; princip a omezení forcing režimu zůstávají otevřené.
69. Kroková simulace, Replay, Scores a porovnání hráčů: otevřená je retence alternativních pracovních cest po opuštění či potvrzení zápasu, další případné ruční AI override nad rozhodnuté úsilí/gameplan před další rally z v73, layout/filtry/statistiky/URL a ovládání Scores, případný live režim a kurzy a výslovně přeskočený rozsah první verze `Player Comparison`. Kanonický rally log, snapshot po každé rally, atomicita, hash chain, read-only Step Back/Forward, Auto Play bez změny sportovní logiky a stabilní Replay bez rerunu RNG jsou od v62 rozhodnuté.

[Zdroj doplnění §30.1 z #2188](https://github.com/Jasmetk0/squash-tour-beta/blob/3760fee5a58dfe9b8bbc901b832a58e9e542a53d/SQUASH_ENGINE_MASTER_VISION.md#L5869-L5944)

## 30.1 Nové otevřené směry vlastníka — 14. 12. 2026 (v91)

Následující body byly zaznamenány na výslovnou žádost Radima jako **[SMĚR]**. Pouze výslovně označené dílčí body [ROZHODNUTO] zachycují později potvrzené volby vlastníka; ostatní zůstávají otevřené, bez automatického implementačního zadání nebo nové povinné brány první pre-alphy. Tato sekce je otevřená dalším nápadům a rozhodnutím vlastníka.

### 30.1.1 Runový Squash Level — popularita a velikost squashového ekosystému

**[ROZHODNUTO PRO PRE-ALPHA – ZÁKLADNÍ KONCEPT]** Zavést na úrovni Runu uživatelsky nastavovaný `Squash Level`, který vyjadřuje, jak populární a rozšířený je squash v daném simulovaném světě. Nejde o obtížnost hry, sílu jednotlivých hráčů, verzi enginu ani o změnu simulovaného sportu. FAX, ATP, PSA, FIFA i vlastní kompatibilní balíčky nadále simulují squash; odlišují se obsahem, strukturou a konfigurací světa.

**[ROZHODNUTO – DÍLČÍ SPECIFIKACE PRE-ALPHA, 14. 12. 2026]** Každý Run má vlastní Squash Level na stupnici `1–10` včetně krajních hodnot, s krokem `1` (pouze deset celočíselných hodnot). Vyšší hodnota vyjadřuje větší rozšíření/popularitu squashe v daném světě; samotná hodnota není lineárním násobkem počtu hráčů. Dříve diskutované varianty 1–5 a půlbodové kroky vlastník nahradil touto volbou. Jde o potvrzenou škálu, nikoli o dokončenou implementaci.

**[ROZHODNUTO PRO PRE-ALPHA, 14. 12. 2026 – DEFAULT, PACKAGE A UZAMČENÍ]** Výchozí hodnota Squash Levelu je `5`, pokud není použit relevantní Package návrh ani ruční volba uživatele. Balíček může obsahovat vlastní přednastavený Squash Level; jde o upravitelný návrh pro Run, nikoli o povinnou hodnotu ani omezení hráče. Před zahájením simulace Runu smí uživatel zvolit libovolnou platnou hodnotu 1–10, také odlišnou od hodnoty v balíčku. V souladu s 3.10 a 4.1 se použije efektivní Runová hodnota a její provenance, nikoli živý odkaz na zdrojový balíček; pozdější aktualizace balíčku ji nesmí potichu přepsat. Po zahájení prvního simulačního týdne je Squash Level po celý Run v pre-alphě neměnný, včetně jeho alternativních branchí. Předstartovní změna má respektovat existující preview, dependency review a explicitní Save u již připravených hráčů či navazujícího obsahu; není oprávněním k tiché regeneraci. Tím není zavedeno žádné obecné uzamčení ostatní Package konfigurace nad rámec jejích vlastních pravidel. Historicky proměnný Squash Level je možným směrem pozdějších verzí, ne schválenou pre-alpha funkcí.

- Podle úrovně popularity odvozovat přiměřený počet hráčů a doporučovat velikost a skladbu turnajového kalendáře, aby počet hráčů, dostupné soutěžní příležitosti a další části squashového ekosystému vzájemně fungovaly. Nízká a vysoká popularita mohou znamenat výrazně rozdílné měřítko profesionálního světa. Konkrétní počty nejsou stanoveny.
- **[ROZHODNUTO – POSTUP KALIBRACE]** Doporučení a jejich smysluplnost postupně kalibrovat podle skutečných výsledků simulací. Jako možné diagnostické ukazatele prověřit dostupnost soutěžních příležitostí, naplněnost turnajů, počet odehraných turnajů na hráče, vývoj konkurence a dlouhodobou rovnováhu intake/retirement. Konkrétní vzorce, multiplikátory, cíle, prahy a výběr ukazatelů zatím nejsou schválené.
- Navázat na již rozhodnutý Country Model V1 (5.3), počáteční populaci a běžný intake (9.1–9.2, 9.8–9.9), Runovou konfiguraci (3.10) a přípravu kalendáře/Setupu (4, 13–14, 31.38). Globální popularitu neztotožňovat bez dalšího rozhodnutí s lokálním country ratingem `Squash Popularity`; při návrhu vyřešit jejich vztah a zabránit dvojímu započtení. Zachovat stávající ochranu individuálního vrozeného talentu a historické konfigurace.
- Pracovním směrem jsou vysvětlitelná doporučení, nikoli nová plošná povinná minima, automatické přepisování ručně zadaných balíčků, kvót či kalendářů nebo zákaz neobvyklých, ale technicky platných Runů. Zachovat možnost prázdného Runu a již rozhodnuté explicitní uživatelské podmínky.
- **[OTEVŘENO]** Konečný název a slovní význam jednotlivých deseti stupňů; konkrétní Package typ/pole, řešení rozdílných návrhů z více balíčků, kompatibilita starších balíčků a existujících Runů bez tohoto pole (bez přepisování historie); vztah k celkové populaci světa a šesti Country ratingům; přesná matematika počtu hráčů, intake a doporučeného počtu/struktury turnajů; vyhodnocení přiměřenosti ekosystému, konkrétní UI a varování, hloubka diagnostiky v pre-alphě a termín implementace. Škála, default 5, možnost ručního přepsání Package návrhu a neměnnost po zahájení Runu jsou již rozhodnuté; příklady a návrhy zde nejsou schválené koeficienty ani povinné kvóty.

### 30.1.2 Extrémně atypické Runy — univerzálnost a odolnost enginu

**[SMĚR][POZDĚJI]** Vedle referenčních FAX/ATP a dalších konkrétních balíčků vytvořit rozšířenou strategii testování extrémně neobvyklých Runů a kombinací kompatibilních balíčků, včetně syntetických světů. Cílem je výrazně zvýšit důvěru ve správnost společného enginu i u vlastních uživatelských balíčků, které dnes neexistují. Neoptimalizovat pouze konkrétní referenční Run a nevyžadovat speciální hard-coded výjimky pro běžný kompatibilní obsah.

- Možné zkušební osy (ilustrativní, zatím bez pevných hodnot): velmi malý či rozsáhlý hráčský pool, málo či mnoho turnajů, řídký či extrémně nahuštěný kalendář, různé platné délky roku/sezony W, odlišná struktura kategorií, kvalifikací, bodování a rankingových policy, krátké či dlouhé historie, neobvyklé kombinace těchto faktorů a případně různé úrovně popularity podle 30.1.1.
- Rozlišovat atypický, ale podporovaný platný Run od neplatné nebo nepodporované konfigurace. První má fungovat bez závislosti na identitě konkrétního balíčku, druhá má vyvolat srozumitelnou validaci či bezpečné odmítnutí bez poškození uložené historie. Extrémní náročnost nemusí znamenat stejnou dobu běhu jako běžný Run; měřit správnost, výkon a jeho závislost na skutečné velikosti/zátěži odděleně.
- Uvažované ověření: skutečný import/příprava, simulace, ranking, Week/Season Transition, Save/restart, replay/determinismus, historická integrita, izolace Runů/branchí a bezpečná obnova; podle scénáře čas, špička RAM a růst uložených dat. Možný pozdější generátor reprodukovatelných syntetických balíčků a náhodných platných kombinací s uloženým seedem je pouze návrh testovacího přístupu.
- **[OTEVŘENO]** Konkrétní katalog a velikosti scénářů, podpora a technické limity, generování, assertions, výkonové rozpočty, periodicita a nákladová strategie (rychlé kontroly, cílená regrese, dlouhé běhy a případná budoucí release akceptace). Úspěch konečné sady nemůže být důkazem, že fungují všechny teoreticky možné konfigurace. Platné současné požadavky 31.18–31.19 a 31.41, včetně W30/W52/W61/W80 a 25sezonní FAX akceptace, se tím nemění.


#### Doporučený rozsah pro pre-alpha — návrh ChatGPT k pozdějšímu projednání

**[SMĚR][NÁVRH CHATGPT][OTEVŘENO, 14. 12. 2026]** Doporučení technické strategie je vybudovat již v pre-alphě menší samostatnou skupinu testů pracovně nazvanou `Run Diversity Testing`, avšak až po dokončení nyní naplánovaných priorit a následném projednání s vlastníkem. Radim požádal o záznam názoru, nikoli o schválení jeho implementace nebo změnu současného pořadí prací. Nejde o nové release kritérium.

- Začít s malým počtem ručně připravených, reprodukovatelných syntetických Runů. Ilustrativní velikosti: Micro World (20 hráčů, 3 turnaje), Small World (100 hráčů, 15 turnajů), Medium World (500 hráčů), referenční FAX v měřítku cca 1 040 hráčů, Large World (2 500 hráčů) a experimentální Extreme World (5 000+ hráčů). Hodnoty nejsou závazné limity, garantované funkční kapacity ani povinné akceptační scénáře; konkrétní platnost každé konfigurace a náklady je nutné ověřit.
- Vedle velikosti testovat prázdný a minimální Run, řídký či přetížený kalendář, různé podporované délky roku, atypické kvalifikace, kategorie, bodování, kombinace kompatibilních balíčků, dlouhou historii a neplatné vstupy. Znovu využít existující referenční a regresní scénáře, místo vytváření duplicitního testovacího systému. Všechny balíčky simulují squash.
- Pro pre-alpha zvážit i jednoduchý generátor náhodných platných konfigurací s reprodukovatelným seedem a oddělené negativní scénáře; nevyžadovat tisíce náhodných Runů ani stovky simulovaných sezon. Selhání zachytit spolu s přesnou konfigurací, seedem, verzí enginu a příkazovou sekvencí tak, aby je bylo možné reprodukovat a po opravě převést na trvalou regresi.
- Kontrolovat sportovní a technické invarianty, determinismus, izolaci, průchod importem/simulací, Save/restart a obnovu, historickou integritu a podle scénáře čas, RAM a růst dat. Technicky platný atypický Run neodmítnout jen proto, že neodpovídá běžnému ekosystému; u neplatného vstupu zachovat operation-scoped bezpečnou validaci.
- Doporučená strategie nákladů: rychlé relevantní scénáře při PR, širší matice při významné změně enginu, velké a náhodné experimenty v delších plánovaných bězích a případně širší akceptace před vydáním. Přesná frekvence, počet scénářů, délka, výkonové rozpočty a zařazení do CI zůstávají otevřené. Nemá se bez rozhodnutí přidávat povinný test 5 000 hráčů k běžné regresi ani vydání.

**[ODLOŽENO K PROJEDNÁNÍ S VLASTNÍKEM]** Zachovat současný vývojový plán a všechny existující požadavky FAX/ATP, W30/W52/W61/W80 a 25sezonní FAX akceptace. Atypické scénáře by je v budoucnu doplňovaly, nikoli nahrazovaly. Po dokončení rozpracovaných priorit vyhodnotit skutečné výsledky, dostupné prostředky, existující Test Suite a smysluplný minimální rozsah; teprve poté rozhodnout, co z návrhu přijmout do pre-alphy a co odložit do dalších verzí.

### 30.1.3 Squash Engine Archive — pracovní metodika

**[ROZHODNUTO – PRACOVNÍ POKYN, 14. 12. 2026]** Využívání archivu vývoje je metodika práce agentů, nikoli produktová funkce. Vlastní stručný pokyn je v [`AGENTS.md`](AGENTS.md) v části Start here and working model; Master zde ponechává pouze odkaz. Rozšíření archivačního systému a automatizace zůstávají otevřené. Úplnost archivu není podmínkou pre-alphy.

### 30.1.4 Nastavitelné využití výkonu zařízení — výpočetní profily

**[SMĚR][POZDĚJI]** V některé pozdější verzi umožnit uživateli v nastavení Squash Enginu volit, kolik dostupného výpočetního výkonu a prostředků svého počítače či jiného podporovaného zařízení chce enginu poskytnout. Cílem je přizpůsobit rychlost simulace a dalších náročných operací aktuálnímu hardwaru, potřebě souběžně používat jiné aplikace, spotřebě energie a dostupné paměti. Nejde o schválenou implementaci ani povinný rozsah první pre-alphy.

- Možné pracovní profily (pouze příklady): úsporný režim s rezervou pro ostatní aplikace, vyvážený režim, vysoký/maximální výkon v bezpečných mezích zařízení, automatické přizpůsobení a vlastní konfigurace. Konkrétní názvy, výchozí režim a parametry nejsou rozhodnuté.
- Prozkoumat nastavení počtu využívaných CPU jader/vláken či souběžných workerů, priority a tempa výpočtů, rozpočtu RAM a strategie cache, případně diskové zátěže a využití GPU, pokud pro to existuje vhodný a ověřený výpočetní backend. Rozlišovat uživatelský cíl nebo měkký rozpočet od skutečně vynutitelného limitu; nepřislíbit přesnou spotřebu ani zrychlení bez měření a podpory platformy.
- Zvážit zobrazení zjištěného hardwaru, aktuálního využití zdrojů, dostupné rezervy, orientačního dopadu profilu na dobu operace a varování před nedostatkem prostředků. Při návrhu zachovat responzivitu Adminu, bezpečnost Save/recovery a přiměřený fallback při nedostatku paměti. Případná změna profilu během běžící úlohy musí mít bezpečnou hranici; nesmí způsobit částečnou autoritativní mutaci ani poškození historie.
- Důsledně oddělit tento provozní profil od již rozhodnuté Runové úrovně podrobnosti sportovní simulace (17.7) a od sportovních pravidel. Při totožných relevantních vstupech, verzi modelu, seedu a kompatibilním runtime nesmí změna pouze výpočetního profilu měnit zápasy, losy, ranking nebo jiné autoritativní sportovní výsledky. Navázat na 17.4, 17.6 a existující determinismus a simultaneitu slotů; nejde o novou záruku reprodukce mezi libovolnými platformami ani verzemi. Nezavádět tiché zjednodušování modelu při omezení zdrojů.
- **[OTEVŘENO]** Přesný rozsah ovládání CPU/RAM a dalších prostředků, globální nastavení aplikace versus override jednotlivé úlohy, automatické zjišťování hardwaru, dostupné režimy a jejich priority, bezpečné rezervy, chování při souběhu práce, možnost dynamické změny za běhu, měřitelné výkonové/energetické dopady a podpora konkrétních zařízení a operačních systémů. Před rozhodnutím změřit reprezentativní i atypické Runy (30.1.2) a ověřit shodu autoritativních výsledků napříč podporovanými profily. Stávající pre-alpha brány, výkonnostní reference a sportovní modely zůstávají nezměněny.


#### Doporučený minimální rozsah pro pre-alpha — návrh ChatGPT k pozdějšímu projednání

**[SMĚR][NÁVRH CHATGPT][OTEVŘENO, 14. 12. 2026]** Pokud to nebude vyžadovat rozsáhlý zásah do Gen II, zvážit v pre-alphě jednoduché globální nastavení výkonu aplikace (nikoli sportovní konfiguraci jednotlivého Runu) se třemi režimy: úsporný (rezerva pro ostatní aplikace), vyvážený (navrhovaný default) a maximální výkon (využití dostupných prostředků v bezpečných mezích). Jde o nezávazné doporučení, které vlastník požádal zaznamenat; nikoli schválenou implementaci, povinný release gate nebo změnu nynějšího plánu.

- Minimální technický rozsah: ovlivnění počtu výpočetních vláken/workerů, priority či tempa výpočtů tam, kde to platforma podporuje, a základní správa RAM/cache s bezpečnými rezervami, základním zohledněním dostupného hardwaru a ochranou responzivity Adminu. Konkrétní parametry odvodit z benchmarků; více zdrojů nemusí znamenat rychlejší výpočet. Nepředpokládat vynutitelné procentní limity ani garantované zrychlení.
- Změnu režimu během úlohy povolit pouze na bezpečné hranici; jinak nové nastavení použít až při další úloze. Zachovat determinismus, sportovní výsledky při totožných vstupech, seedu, verzi modelu a kompatibilním runtime, integritu historie a Save/recovery. Profil výkonu není úroveň podrobnosti simulace (17.7).
- Do pozdějších verzí doporučit vlastní profily, uživatelské nastavení rozpočtu RAM, pokročilou adaptaci na hardware, teplotu a baterii a případné využití GPU jen po ověření vhodnosti. Přesná nastavení, mechanismy, podpora zařízení a skutečný rozsah pre-alphy zůstávají otevřené.

**[ODLOŽENO K PROJEDNÁNÍ S VLASTNÍKEM]** Po dokončení aktuálně naplánovaného vývoje Gen II vyhodnotit stávající architekturu, měření a náklady; až poté rozhodnout, zda a v jakém rozsahu doporučení přijmout do pre-alphy. Zatím žádná nová povinnost implementace ani změna podmínek vydání.


### 30.1.5 Multi-Season Planning & Simulation Readiness — plánování více sezon

**[SMĚR][OTEVŘENO, 14. 12. 2026]** Vlastník souhlasil se zaznamenáním směru pro asistované plánování delšího simulačního horizontu. Autoritou nad obsahem kalendáře zůstává uživatel: kalendář sestavuje ručně nebo schvaluje návrh enginu či balíčku. Návrhy může upravit, odmítnout nebo potvrdit; engine bez opory v uživatelem schváleném obsahu či pravidlech nevymýšlí nové autoritativní sezony. Předem schválenou opakovací šablonu nebo pravidlo pro zvolené období lze uplatnit bez opakovaného ručního potvrzování každé sezony. Jde o produktový směr k dopracování, nikoli novou schválenou implementaci nebo release bránu.

- Před požadovanou víceletou simulací nabídnout přehled připravenosti cílového období: které sezony jsou připravené, které lze pokrýt již schválenými Inherited Plans či pravidly a kde chybí obsah, rozhodnutí nebo validní podklady. Například uživatel požaduje 10 sezon, ale připravených je pouze 7 a další 3 nepokrývá žádné schválené pravidlo. Engine na mezeru upozorní a pomůže s přípravou zbývajících sezon.
- Nabídnout ruční doplnění, editovatelný návrh z předchozí sezony nebo kompatibilního Package, výslovně schválené použití předlohy/opakování pro vybrané období, případně zkrácení cíle konkrétní simulace na připravený rozsah. Zkrácení simulační úlohy samo nemění nastavený horizont Runu. Návrhy a preview nejsou autoritativní změny; zachovat stávající potvrzení, Save, provenienci, konfliktní validaci a historické snapshoty.
- Navázat na 13.3 (Season Builder, virtuální Inherited Plans, existující dědičnost a materializace) a operation-scoped/progresivní validaci Next Season / Full Simulation. Nevyžadovat fyzické vytvoření kopií všech budoucích sezon ani globální připravenost pro nezávislou užší operaci. Včasný přehled celého cíle má odhalit známé mezery, nikoli nahradit progresivní validaci nebo vymýšlet dosud neznámé budoucí podmínky. Již schválená opakování zachovávají existující pravidla dědičnosti; neaktivní, ukončené ani jednorázové Series se svévolně neopakují.
- **[NÁVRH CHATGPT][OTEVŘENO]** Vedle kalendáře zvážit kontrolu známých závislostí, například cílových rankingových a bodovacích policy, plánovaného vzniku či zániku turnajů a změn formátů. Přesné rozlišení blokací, varování a informací, chování při mezeře, rozsah hromadného schválení, obsah návrhů, UI a termín implementace dopracovat s vlastníkem.

**[ODLOŽENO K PROJEDNÁNÍ S VLASTNÍKEM]** Zachovat současný vývojový plán Gen II a existující pre-alpha požadavky. Zápis nerozšiřuje povinné release brány a není důkazem hotové funkce.

---

# 31. Rozhodovací brána první pre-alpha verze

## 31.1 Účel a hranice

Tato kapitola je pracovní fronta otázek, které musí být pro první pre-alpha buď výslovně rozhodnuté, nebo opatřené vědomým minimálním defaultem či stubem podle priority. Původní seznam otázek sám rozhodnutí nevytvářel; následné výslovně potvrzené odpovědi jsou zapsány u jednotlivých PAQ a konsolidovány v 31.25.

Pre-alpha zde znamená první funkční end-to-end verzi s akceptačními průchody v Adminu a dlouhodobým automatizovaným ověřením podle 31.3 a 31.41. Nemusí mít finální vyvážení, úplný frontend, úplný obsah ani všechny vzdálené cílové funkce. Viewer není akceptační branou první pre-alpha.

**[ROZHODNUTO PRO PRE-ALPHA]** Funkční minimum zahrnuje Runs a Packages, hráče/development/AI, čas a transitions, turnaje, entries, losy, Match Engine, minimální Match Reconstruction, rankingy a bezpečný save/load. Plný Forecast/Future Locks/Markets, hluboký trénink, detailní Awards a pokročilé edge cases mohou být viditelně odložené nebo mimo build a dokončení pre-alpha neblokují. Rozsah uživatelských přehledů a odklad rivalit určuje v89 v 31.41.

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA v67]** Do FAX testovacího akceptačního průchodu patří individuální World Tour Finals podle kapitoly 26.1. Týmové soutěže jsou z první pre-alpha zcela vyjmuté; jejich existující implementace ani cílová pravidla se nemažou a týmové soutěže neblokují vydání této první verze. Admin musí zprostředkovat funkční ovládání a prohlížení rozhodnutého rozsahu, včetně skutečně zaznamenané historie zvoleného weeku. Funkční rozdělení Adminu je užitečné průběžně, rozsáhlý vizuální redesign a velký polish se odkládají až za funkční pokrytí.

**[ROZHODNUTO – VÝVOJOVÁ PRIORITA v64, 8. 9. 2026]** Nejprve dokončit funkční pre-alpha podle aktuálních akceptačních průchodů v 31.3 a 31.41; další jemné ladění, vyvažování a empirické zrealističťování odložit na následnou fázi. Dosavadní měřicí nástroje a výsledky zůstávají zachované, ale další autonomní práce nemá pokračovat sérií kalibračních auditů místo chybějících funkcí. Neodkládají se správnost pravidel, determinismus, bezpečný save/load, integrita historie ani nezbytné opravy. Existující verzované výchozí profily lze použít jako prozatímní základ; nejsou tím prohlášeny za empiricky realistické. Chybí-li skutečné produktové rozhodnutí nutné pro další řez, předložit jednu doporučenou variantu s vysvětlením a krátce ji s uživatelem uzavřít. Toto rozhodnutí mění pořadí práce, nikoliv rozsah pre-alpha či status všech otevřených kalibračních PAQ.

## 31.2 Pravidlo uzavření

- Ve verzi 62 existují stabilní otázky `PAQ-001–PAQ-157`. Tehdy bylo čtyřicet osm **[RESOLVED]** a zbývajících 109 **[OPEN]**. Ve v66 je 50 vyřešených, 104 otevřených a 3 výslovně nevyžadované pro první pre-alpha. Kvůli čitelnosti se `[OPEN]` v nadpisu každé neuzavřené otázky neopakuje: absence výslovného terminálního markeru znamená otevřený stav. ID se nikdy nerecykluje ani nepřečísluje; otázka se pouze označí `[RESOLVED]`, `[DEFERRED]`, `[NOT REQUIRED FOR PRE-ALPHA]` nebo `[SUPERSEDED BY PAQ-…]` a zůstane auditovatelná.
- Každá otázka `PA0` musí mít před označením specifikace pre-alpha za behaviorálně úplnou jedinou výslovnou odpověď, případně schválený konfigurovatelný default.
- Každá otázka `PA1` musí mít před použitelnou pre-alpha alespoň bezpečné minimální chování; jemná kalibrace, bohatší UI nebo širší obsah mohou pokračovat později.
- `PRODUCT` se nesmí rozhodnout pouze implementací. `TECH` může implementátor uzavřít autonomně při zachování Masteru. `CALIBRATION` vyžaduje měřitelný výchozí profil a testy. `CONTENT` se uzavírá daty konkrétního Runu, nikoliv globální konstantou enginu.
- Jedna odpověď může uzavřít více navazujících `PAQ`, ale musí být zapsáno, které přesně. Nejisté „asi“ ponechá otázku prozatímní.

**Příklad:** u vyčerpávání stamina nemusí být před pre-alpha definitivně realistická křivka, ale musí existovat zvolená škála, výchozí vzorec a test, že delší a náročnější rally obecně zatěžuje hráče více.

## 31.3 Rozsah a definice hotové pre-alpha

1. **PAQ-001 [RESOLVED v50; UPŘESNĚNO v72/v88/v89][PA0][PRODUCT] – Hlavní end-to-end průchod?** Editovatelná kopie verzované FAX šablony v Adminu dokončí sezonu, save/load a Season Transition. ATP Tour a Grand Slam balíčky splní úplný hratelný rozsah 2000–2026 podle novějšího rozhodnutí v §31.41; původní dvousezonový průchod zůstává dílčí akceptací. Nejméně jeden automatizovaný akceptační průchod dokončí prvních 25 referenčních FAX sezon podle 31.28. Chráněný Official Run se k testu neupravuje.
2. **PAQ-002 [RESOLVED v50][PA0][PRODUCT] – Které moduly musí být skutečně funkční a které smějí být pouze viditelný stub?** Odpověď: funkční musí být Runs/Packages, hráči/development/AI, čas/transitions, turnaje, entries, losy, Match Engine, minimální Match Reconstruction, rankingy a bezpečný save/load. Forecast/Future Locks/Markets, hluboký trénink, detailní Awards/Records/Rivalries a pokročilé edge cases pre-alpha neblokují. **Upřesnění v89:** základní historické přehledy, export dat a odklady vedlejších funkcí stanoví 31.41.
3. **PAQ-003 [RESOLVED v50][PA0][PRODUCT] – Jaké operace musí umět částečně sestavený Run bez globálního Start gate?** Odpověď (v Adminu): druhý povinný akceptační průchod vytvoří prázdný Run, ručně přidá dva hráče a jeden zápas a bezpečně jej odsimuluje bez kalendáře; chybějící data smějí blokovat jen operaci, která je potřebuje.
4. **PAQ-004 [RESOLVED v50; UPŘESNĚNO v72/v88/v89][PA0][PRODUCT] – Pre-alpha dokončena?** Povinné uživatelské průchody (FAX sezona/transition, ATP podle aktuálního §31.41 a prázdný Run) opakovaně projdou včetně save/load bez pádu, poškozené historie či ruční opravy databáze. Součástí vydání je nejméně jeden automatizovaný průchod 25 úplnými FAX sezonami podle 31.28 a ověření exportu podle 31.41. Správné operation-scoped zablokování nevalidní operace není selhání testu. Výsledek gate musí být doložen skutečným během.
5. **PAQ-005 [RESOLVED v50; UPŘESNĚNO v72/v88/v89][PA1][PRODUCT] – Akceptační Runy?** Akceptace používá FAX testovací kopii pro sezonu/transition, průchod 25 úplnými FAX sezonami, ATP průchody podle aktuálního §31.41 a samostatný prázdný Run pro dva hráče a jeden zápas. Official Run může existovat, jeho obsah se nyní nedopracovává.
6. **PAQ-006 [ČÁSTEČNĚ ROZHODNUTO v70][PA1][TECH] – Referenční velikost a výkon?** Podle D3A (§31.28) nejméně 1 000 ne-retired hráčů s 15. narozeninami před prvním Weekem 1 a 76 Editions nejvyšší World Tour za sezonu v hlavní referenci FAX, s nižšími soutěžemi souhrnně. Původních 80 Editions je samostatná regresní zátěž. Referenční prostředí a měření popisuje 31.41. Časové a paměťové prahy se určí po prvním srovnatelném měření.

## 31.4 Datový model, identity a historická pravda

7. **PAQ-007 [PA0][TECH] – Jaká je minimální povinná sada entit a polí pro end-to-end simulaci?** Příklad: zápas potřebuje stabilní ID, účastníky, formát, časový kontext, stav a výsledek.
8. **PAQ-008 [PA0][TECH] – Jak se generují, validují a nerecyklují stabilní ID ve všech scopes?** Příklad: smazané `player_id = 418` už nikdy nezíská jiný hráč.
9. **PAQ-009 [PA0][TECH] – Jak se technicky ukládá časová platnost měnících se pravidel a vztahů?** Příklad: kategorie Series v sezoně 2005/06 nesmí zpětně změnit její kategorii v sezoně 2003/04.
10. **PAQ-010 [PA0][TECH] – Jaký jednotný význam mají `null`, `Unknown`, `Unresolved`, `Not applicable` a chybějící hodnota?** Příklad: neznámé venue není totéž jako turnaj, který venue vůbec nepoužívá.
11. **PAQ-011 [PA0][TECH] – Jak se archive/delete pravidla promítnou do referencí a historie?** Příklad: archivovaný Package nezneplatní Run, který z něj dříve importoval data.
12. **PAQ-012 [PA1][TECH] – Jaké minimum provenance musí mít ruční, importovaná, generovaná a simulovaná data?** Příklad: u kategorie lze dohledat zdrojový Package, verzi a pozdější Runový override.
13. **PAQ-013 [PA1][TECH] – Jak se bude verzovat schéma dat a migrovat starší pre-alpha uložené stavy?** Příklad: novější build přidá pole bez tiché ztráty starých zápasů.

## 31.5 Runy, ukládání, branche a návraty

14. **PAQ-014 [RESOLVED v50][PA0][PRODUCT] – Kde přesně vede hranice mezi Working Draftem a poslední Saved Revision?** Odpověď: validní simulace může běžet z Working Draftu a její následky zůstanou v něm; Viewer vždy čte poslední Saved Revision. Zahození draftu zahodí také výsledky vzniklé z jeho neuložených vstupů.
15. **PAQ-015 [PA0][TECH] – Jaké logické balíčky lze uložit odděleně a jak se ověří jejich atomická konzistence?** Příklad: změna kategorie se neuloží bez související sezonní vazby.
16. **PAQ-016 [RESOLVED v50][PA0][PRODUCT] – Kdy přesně začne Viewer zobrazovat nově zvolenou Viewer Branch?** Odpověď: označení je neuložená změna a Viewer se přepne až po potvrzeném Save; zobrazí poslední uložený stav nové Viewer Branch.
17. **PAQ-017 [PA0][TECH] – Které uložené body smějí založit branch a co přesně snapshot obsahuje?** Příklad: branch po čtvrtfinále zachová odehrané zápasy a znovu simuluje až semifinále.
18. **PAQ-018 [PA1][TECH] – Které konkrétní rizikové operace musí automaticky vytvořit fork-safe checkpoint?** Příklad: regenerace budoucího kalendáře ano, běžná změna filtru ne.
19. **PAQ-019 [PA1][TECH] – Jaká je minimální retence Undo/Redo, recovery draftů a dočasných Candidate Branches?** Příklad: pád aplikace během editace nabídne poslední konzistentní recovery draft.
20. **PAQ-020 [PA1][PRODUCT] – Jak se potvrzuje, zahazuje nebo mění autoritativní kandidátní budoucnost?** Příklad: z deseti simulací se pouze ručně zvolená větev stane historií Runu.
21. **PAQ-021 [RESOLVED v71][PA1][PRODUCT] – Minimální Compare States?** Podporované uložené stavy/branche i různé Runy; hráči, turnaje/výsledky, ranking a pravidla; výchozí rozdíly a detail. Různé weeky s jasným časem. Úrovně/UI a kauzální vysvětlení se doladí po implementaci, viz 7.8.

## 31.6 Packages, import, export a Setup

22. **PAQ-022 [PA0][TECH] – Jaké je minimální přesné schéma Package typů včetně nového Player Package?** Příklad: Calendar Package odkazuje na Series, ale nedefinuje její trvalou identitu.
23. **PAQ-023 [RESOLVED v56][PA0][PRODUCT] – Jak se v pre-alpha chová partial-scope Package k entitám, které neobsahuje?** Odpověď: všech pět Package typů je nedestruktivních; neuvedené entity zůstávají beze změny a nahrazení či odstranění vyžaduje samostatnou scopeovanou operaci s preview a potvrzením. Příklad: Category Package s jedinou Tour nesmaže ostatní Tours ani neuvedené kategorie.
24. **PAQ-024 [RESOLVED v56][PA0][PRODUCT] – Jaké minimální možnosti dostane Admin při chybějící nebo nekompatibilní závislosti?** Odpověď: přesná kompatibilní source identita se viditelně navrhne k propojení, bezpečně uložitelný chybějící cíl zůstane `Unresolved` s oranžovým upozorněním a nevalidní logický balíček nelze vynutit; červeně se zablokuje teprve operace, která závislost potřebuje. Příklad: Calendar lze importovat bez Series, ale dotčený turnaj nelze simulovat.
25. **PAQ-025 [PA0][TECH] – Jak přesně proběhne opakovaný import stejné verze po lokálních Runových změnách?** Příklad: engine ukáže diff a nepřepíše ručně změněný název.
26. **PAQ-026 [PA0][TECH] – Jak se aplikuje selektivní aktualizace na novější Package verzi a její závislosti?** Příklad: přijetí nové kategorie nabídne také chybějící Tour, ale nepřidá ji skrytě.
27. **PAQ-027 [RESOLVED v56][PA0][PRODUCT] – Jaké bezpečné minimum platí pro divergentní historie stejného `package_id` a kanonické slučování entit?** Odpověď: pre-alpha divergentní historie neslučuje ani nepřepisuje; příchozí větev odmítne jako aktualizaci a dovolí ji zachovat pouze jako výslovně importovaný nový Package s novým `package_id` a provenance. Ruční kanonický merge je odložený. Příklad: dvě odlišné verze `v3` odvozené z téže `v2` zůstanou dvěma samostatnými Packages.
28. **PAQ-028 [PA1][TECH] – Jaký souborový formát, manifest, checksum a schema version používá export Runu a Packages?** Příklad: import před zápisem pozná poškozený nebo nepodporovaný soubor.
29. **PAQ-029 [RESOLVED v56][PA0][PRODUCT] – Co přesně udělá neúplný Setup při aplikaci do prázdného či rozpracovaného Runu?** Odpověď: preview rozliší obsažená validní data, nezahrnuté části, unresolved vazby a nevalidní balíčky; validní scope se nedestruktivně připraví do Working Draftu a nic chybějícího se nevymýšlí. Příklad: World a Category bez Series či Calendar vytvoří dílčí Run, ale simulace turnaje vysvětlí a zablokuje jen chybějící prerequisite.

## 31.7 Čas, Simulation Slots a přechody

30. **PAQ-030 [RESOLVED v56][PA0][PRODUCT] – Jaké je přesné pořadí událostí uvnitř jednoho globálního Simulation Slotu?** Odpověď pro první pre-alpha verzi: `Slot-Start Activation → Freeze Slot-Start Snapshot → Calculate to Staging → Resolve Conflicts → Validate and Commit → Publish Committed Outputs → Close Slot`. Po praktickém testování lze kontrakt vědomě vylepšit. Příklad: nejprve se z téhož snapshotu uzavře celý entry batch a teprve po jeho commitu se zveřejní entry list; závislý los patří do dalšího slotu.
31. **PAQ-031 [RESOLVED v50][PA0][PRODUCT] – Jaké je úplné pořadí operací Week Transitionu?** Odpověď: preflight/staging → development z dokončeného weeku → Between-Week State Update → aktivace nové konfigurace → narozeniny/lifecycle → expirace/aktivace výsledků a korekce → jediný nový Official Ranking → veřejné události → validace a atomický commit. Podrobnosti jsou v kapitole 6.5.
32. **PAQ-032 [RESOLVED v50][PA0][PRODUCT] – Jaké je úplné pořadí Season Transitionu a jeho atomického commitu?** Odpověď: validace posledního Weeku W → Season Closing Ranking podle starých pravidel → sezonní souhrn a Closure Marker → development/recovery podle starých pravidel → aktivace nové sezony a reset jen season-scoped hodnot → lifecycle → Official Ranking Weeku 1 podle nových pravidel → veřejný stav → atomický commit. Poslední sezona skončí po uzávěrce jako Completed.
33. **PAQ-033 [RESOLVED v50][PA0][TECH] – Jak se řeší závislé a nezávislé události se stejným slot-start snapshotem?** Odpověď: atomickou jednotkou je nezávislá událost nebo konfliktní/kauzální skupina. Nezávislé skupiny lze commitovat odděleně, ale všechny nevyřešené části čtou původní slot-start snapshot a další slot čeká na jejich terminální stav.
34. **PAQ-034 [RESOLVED v57][PA0][PRODUCT] – Jaká je operation-scoped prerequisite matice všech podporovaných simulačních akcí?** Odpověď: matice je hierarchická podle cíle a kauzálních závislostí; širší rozsah dědí minima užších rozsahů, červená chyba blokuje vybranou hromadnou akci, ale ne nezávislou validní užší operaci, a Next Season/Full validují vzdálenou budoucnost progresivně. Konkrétní minima pro Rally/Game/Match/Slot/Round/Tournament/Week/Season/Full/Custom určuje kapitola 17.1. Příklad: chybějící body budoucího Ranked turnaje nezablokují samostatný platný zápas.
35. **PAQ-035 [PA1][TECH] – Jak se dlouhá úloha pozastaví, bezpečně zastaví, obnoví po restartu a zobrazí v Task Centeru?** Příklad: zastavení po současném zápase nezanechá napůl zapsaný ranking.
36. **PAQ-036 [RESOLVED v57][PA0][PRODUCT] – Jak se mapují globální Slots, entry/draw okna a denní Match Day Slots?** Odpověď: existuje jediná autoritativní globální osa Simulation Slots. Procesní okno začne na hranici konkrétního slotu, Match Day Slot se mapuje na jeden či více navazujících globálních slotů a scheduler topologicky umístí závislé události později, zatímco nezávislé turnaje mohou sdílet slot. Přesný počet časných oken a optimalizace zůstávají otevřené.
37. **PAQ-037 [RESOLVED v50][PA1][PRODUCT] – Jak se pre-alpha zachová na konci posledního weeku W poslední nastavené sezony?** Odpověď: vytvoří Season Closing Ranking, sezonní souhrn a Closure Marker, označí Run jako Completed a bez výslovného prodloužení nevytvoří další Week 1 ani další sezonu; starší body lze nadále prohlížet a větvit.

## 31.8 Hráčský pool, generování a identita

38. **PAQ-038 [ČÁSTEČNĚ ROZHODNUTO v70][PA0][CONTENT] – Počáteční FAX testovací pool?** Nejméně 1 000 hráčů podle 9.1, věk 15–45, nikdo již retired, část může být dosud pre-Tour. Přesné věkové/country rozdělení se kalibruje.
39. **PAQ-039 [ČÁSTEČNĚ ROZHODNUTO v70][PA0][CALIBRATION] – Roční country intake?** Country Model V1 s populací roku narození, očekáváním a skutečnou variabilitou; žádné garantované minimum za každou zemi/rok. Přesné počty a distribuce se testují.
40. **PAQ-040 [PA1][CALIBRATION] – Jaké jsou výchozí distribuce narození, výšky, hmotnosti, rukovosti a základních identit?** Příklad: dvě země mohou používat jiné name pooly, ale ne jiné vrozené squashové nadání jen kvůli národnosti.
41. **PAQ-041 [PA0][CALIBRATION] – Jaký reprodukovatelný výchozí vzorec použije Country Model V1 od populace po profesionální konverzi?** Příklad: slabší infrastruktura sníží objevení a přechod na Tour, nikoliv maximum potenciálu narozeného hráče.
42. **PAQ-042 [RESOLVED v57; TRIGGER NAHRAZEN v87][PA0][PRODUCT] – Jak se určí první formální vstup prospecta na Tour a jeho výchozí soutěžní postavení?** Odpověď pro historii podle v57: trigger první platné přihlášky nebo definitivního přidělení WC zůstává; hráč vstupuje s 0 body, do dalšího Official snapshotu je `NR` a teprve v něm se zařadí. Dokončený Ranked výsledek je vstupem následujícího snapshotu stejně jako u všech ostatních, nikoliv zvláštními body přidělenými před rankingem. Starší snapshot jej vede pod klasifikovanými hráči; více NR řadí entry slot a stabilní turnajový token. **v87:** trigger vstupu je nahrazen samostatným Přechodem mezi profesionály (9.2); zásady 0 bodů a `NR` do dalšího snapshotu se prozatímně zachovávají, dřívější historie se nepřepisuje.
43. **PAQ-043 [RESOLVED v57][PA0][PRODUCT] – Která hráčská pole jsou pro pre-alpha povinná a jak se zobrazí shodná jména?** Odpověď: povinné jádro obsahuje stabilní ID a jméno, narození, původ, časově verzovanou Sporting Representation, handedness, fyzické a lifecycle údaje, creation origin, rankingový token, 57 atributů, potenciál, development type a potřebné sportovní stavy; neúplný profil může zůstat Draft. Shodná jména se rozliší reprezentací a rokem, poté birth weekem a stabilním diskriminátorem. Sporting Representation má typy `Country / World / Neutral` (FAX označení `FAX Neutral`). World je dobrovolná globální identita bez národní týmové způsobilosti. Neutral je regulační status s týmovou způsobilostí podle D2A v §10.3. Ve FAX oba hrají individuální MSA Tour bez národní týmové způsobilosti. Historické výsledky se nepřepisují.
44. **PAQ-044 [RESOLVED v50][PA1][PRODUCT] – Jak ruční hráč, field-level lock a regenerace ovlivní již existující historii a budoucnost?** Odpověď: okamžitá velká změna dostane varování a alternativu `Dopočítat historický vývoj` přes branch/regeneraci. Pre-alpha nabízí přirozené přegenerování, přesné zachování soutěžního skeletu a výsledků nebo podobnou historii s měkkými cíli; vývoj chrání oranžový možný a červený absolutní limit. Samostatné pokročilé osy rozsahu × zachování jsou odložené.

## 31.9 Atributy, potenciál, forma, development a trénink

45. **PAQ-045 [RESOLVED v49][PA0][PRODUCT] – Jaký přesný atributový katalog bude skutečně aktivní v pre-alpha výpočtech?** Odpověď: všech 57 atributů z kapitoly 11.1 je aktivních, samostatně uložených a používá se pouze jejich situačně relevantní podmnožina. Příklad: `Drop Shot` není konstantním bonusem ke každé rally.
46. **PAQ-046 [RESOLVED v49][PA0][PRODUCT] – Jaká interní číselná škála platí pro atributy a jak se významově odděluje od potenciálu?** Odpověď: každý atribut používá `0–200`; potenciál používá samostatné labely `L+–F−` a skrytý měkký Potential OVR. Přímý převod hodnoty atributu 120 na potenciálový letter grade neexistuje. Tímto je opravena chybná smíšená formulace v48a.
47. **PAQ-047 [PA0][CALIBRATION] – Jaký konkrétní společný profil vah a normalizační vzorec vypočte první OVR `0–200` a jak se později přejde k individuálním profilům?** Příklad: dva hráči mohou mít stejné OVR, přesto jeden těží z rychlosti a druhý z kontroly.
48. **PAQ-048 [PA0][CALIBRATION] – Jaká výchozí pravděpodobnostní křivka řídí přibližování k měkkému Potential OVR a extrémně vzácný růst nad něj?** Příklad: `A−` používá prozatímní Potential OVR 186, ale nejde o zaručený ani tvrdý strop.
49. **PAQ-049 [PA0][CALIBRATION] – Jaký minimální týdenní development výpočet mění atributy a z čeho smí čerpat?** Příklad: Week 20 používá jen informace známé nejpozději na konci Weeku 19.
50. **PAQ-050 [PA1][CALIBRATION] – Jaké konkrétní výchozí věkové křivky řídí růst, plateau, decline a možné návraty jednotlivých skupin atributů?** Rozhodnuté typy Early/Standard/Late, posun `−3/0/+3` a prozatímní středy `26/29/32` samy ještě neurčují úplnou křivku ani test. Příklad: fyzická rychlost může klesat dříve než rozhodování, ale ne podle jediného pevného `peak_week`.
51. **PAQ-051 [RESOLVED v58][PA0][PRODUCT] – Jaké minimální týdenní tréninkové volby vedle již rozhodnutého Opponent Study a Match-specific Court Training skutečně patří do pre-alpha?** Odpověď: jeden aggregate `General Training Load` s volbami `Recovery / Light / Normal / Heavy` sdílí omezenou týdenní kapacitu s oběma zdroji Match Preparation. Zvyšuje či snižuje development, recovery, Fatigue a riziko přetížení; Admin jej může přepsat. Hluboký plán, focus, periodizace a burnout zůstávají odložené.
52. **PAQ-052 [PA0][CALIBRATION] – Jaká je škála, inicializace, zápasová aktualizace a návrat Form k individuálnímu normálu?** Příklad: těsná výhra outsidera zvedne Form více než očekávaná hladká výhra favorita.
53. **PAQ-053 [RESOLVED v58][PA1][PRODUCT] – Jaký nejmenší vliv herního stylu, gameplanu a znalosti soupeře musí být skutečně aktivní?** Odpověď: aktivní osy jsou `Risk / Tempo / Court Positioning / Variation`; Natural Style Profile, Style Familiarity a skutečná Style Execution z relevantních atributů, adaptability, preparation a stavů se neslučují. AI může z nedokonalého odhadu counterovat soupeře, ale také zůstat u vlastní hry nebo plánu s pozdějším očekávaným efektem; gameplan nese mechanismus, horizon, confidence a reassessment threshold a setrvání může být správné i chybné.

## 31.10 Fatigue, stamina, mentální stav, zdraví a travel

54. **PAQ-054 [PA0][CALIBRATION] – Jaká škála a časová kontinuita platí pro dlouhodobou Fatigue a recovery mezi rally, zápasy a weeky?** Příklad: konec pozdního finále ovlivní začátek turnaje v dalším weeku.
55. **PAQ-055 [PA0][CALIBRATION] – Jak se při startu zápasu odvodí tři fyzické bary `Explosive / Rally / Match Stamina`?** Příklad: vycházejí z atributů, fatigue, zdraví a travel load, nikoliv ze tří ručně authorovaných schopností.
56. **PAQ-056 [PA0][CALIBRATION] – Jaké křivky řídí individuální úbytek a obnovu všech tří fyzických barů po každé rally?** Příklad: hráč pod tlakem může ve stejné rally ztratit více než soupeř.
57. **PAQ-057 [PA0][CALIBRATION] – Jak se inicializují a po rally mění `Current Focus` a `Current Confidence`?** Příklad: Focus může kolísat rychleji, zatímco Confidence se po jednom bodu změní méně.
58. **PAQ-058 [RESOLVED v50][PA0][PRODUCT] – Jaký minimální Injury/Illness datový model rozlišuje typ, závažnost, omezení a trvání?** Odpověď: samostatné typy Injury/Illness, více souběžných záznamů, Severity `0–100`, typový profil omezení, lifecycle `At Risk / Active / Recovering / Recovered` včetně možnosti včasného `At Risk → Recovered`, nejisté rozmezí zotavení a individuální predispozice/recovery. Číselné křivky řeší PAQ-155.
59. **PAQ-059 [PA0][CALIBRATION] – Co spustí zdravotní přestávku a jak její skutečná délka ovlivní recovery a Injury State?** Při výchozím FAX maximu tří minut oba hráči částečně obnoví stamina, ošetřovanému se navíc může mírně snížit akutní dopad zranění. [FAX Master §11.5](FAX_MASTER_VISION.md#115-přestávky)
60. **PAQ-060 [PA0][CALIBRATION] – Jak se určí skutečná délka přestávky mezi gamy a její recovery efekt?** Výchozí nominální délka ve FAX je dvě minuty. Přesné skutečné mezihrové tempo zůstává prozatímním směrem v Engine §11.5. [FAX Master §11.5](FAX_MASTER_VISION.md#115-přestávky)
61. **PAQ-061 [PA1][CALIBRATION] – Jaké prahy a účinky mají `Low / Medium / High Travel Load` a jak odeznívají?** Příklad: dlouhá cesta na východ sníží počáteční stamina více než krátký regionální přesun.
62. **PAQ-062 [PA0][CALIBRATION] – Jak hráč a případně zdravotní pravidlo rozhodnou `nastoupit / W/O / pokračovat / medical timeout / RET`?** Příklad: vysoké riziko trvalého zhoršení může přebít motivaci dohrát finále.

## 31.11 Rally-by-rally Match Engine

63. **PAQ-063 [RESOLVED v50][PA0][PRODUCT] – Jaké přesné vstupy obsahuje `Rally Setup`?** Odpověď: skóre/pravidla/podání, elapsed time a recovery, relevantní atributy, Form a Sharpness, Fatigue a zdravotní omezení, tři fyzické a dva mentální bary, styl/matchup/gameplan/úsilí/serve-return, tlak stavu zápasu a model/random state pro Replay. OVR, ranking, Travel Load a Financial Level se nesmějí znovu započíst jako obecný bonus po materializaci jejich účinku.
64. **PAQ-064 [RESOLVED v59][PA0][CALIBRATION] – Jaká je výchozí přechodová logika mezi pěti stavy kontroly a tlaku?** Odpověď: lokální přechody mají setrvačnost; běžně se stav nezmění nebo posune o jeden stupeň, dvoustupňový posun vyžaduje významný zlom a přímý silný obrat je vzácný. Relevantní atributy, styl, gameplan, fyzické a mentální stavy upravují získání i držení kontroly, malá náhodnost zachovává variabilitu a nic nevynucuje alternaci. Přesná matice zůstává numerickou kalibrací.
65. **PAQ-065 [RESOLVED v59][PA0][CALIBRATION] – Kolik abstraktních skrytých úseků může rally mít a kdy se ukončí?** Odpověď: `0–24` control segmentů. Nula dovoluje konec při podání nebo prvním returnu s jedním či dvěma údery; pokračující rally má převážně `1–10` segmentů, potom roste closure pressure a 24. segment vyvolá kontextově vážený terminal bez mechanického 50:50. Segment je fáze, ne úder.
66. **PAQ-066 [RESOLVED v58][PA0][PRODUCT] – Které atributy mohou v jednotlivých rally kontextech působit a jak se skládají?** Odpověď: každý abstraktní kontext aktivuje pouze relevantní atributy v rolích `Primary / Supporting / Constraint`; dynamické fyzické a mentální stavy upravují jejich provedení a OVR, ranking, Travel, Financial ani jeden materializovaný kauzální vliv se nesmějí započítat podruhé.
67. **PAQ-067 [RESOLVED v58][PA0][PRODUCT] – Jaký je minimální katalog terminálních sportovních incidentů první verze?** Odpověď: Rally Resolution Record odděluje primární terminal trigger, rule context, initial/final official call, seřazené score mutations, analytical attribution a side incidents. Katalog triggerů je `GOOD_RETURN_UNANSWERED / SERVE_FAULT / RETURN_DOWN / RETURN_OUT / RETURN_NOT_UP / INTERFERENCE_STOP / BALL_HIT_PLAYER / PROCEDURAL_OR_OFFICIAL_STOP / BALL_COURT_OR_EXTERNAL_STOP / HEALTH_STOP / CONDUCT_STOP`; Clean Winner, Forced Error a Unforced Error jsou analytická připsání. Minimální ball-hit, turning a further-attempt flagy patří do pre-alpha, přesné trajektorie a referee/video chyby nikoliv.
68. **PAQ-068 [RESOLVED v59][PA0][CALIBRATION] – Jak se z incidentu a situace rozhodne bod, `No Let`, `Yes Let` nebo `Stroke`?** Odpověď: engine nejprve vytvoří ground-truth fakta a historicky verzovaný rules resolver z jejich kombinace deterministicky určí správný výsledek. Pre-alpha nemá náhodnou referee chybu a initial call se rovná final call; budoucí perception/review vrstva smí změnit call, nikdy pravdu situace. `Yes Let` nepřidá bod a zopakuje rally ze stejného skóre.
69. **PAQ-069 [RESOLVED v59][PA0][CALIBRATION] – Jak velký a jak dlouhý je menší počáteční vliv podání?** Odpověď: žádný obecný server bonus. Serve Execution × Return Execution určí pouze opening, obvykle nejvýše jeden stav od neutral; silná kontrola a přímý konec jsou výjimečné. Safe/normal/aggressive mění fault/pressure/attackable-return trade-off a po openingu už neexistuje persistentní serve modifier.
70. **PAQ-070 [RESOLVED v59][PA1][CALIBRATION] – Jak se z průběhu rally odvodí délka a odhad počtu úderů?** Odpověď: opening, každý segment a terminal společně kauzálně vytvářejí estimated shots, active duration, Phase Pace a individuální workload podle verzovaného RallyCalibrationProfile. Prozatímní mužský elitní acceptance koridor je medián `11–13` a 75. percentil `19–23` úderů; stylové matchupové průměry se mohou výrazně lišit. Studie publikovaná 2016 je pouze historická kontrola a přesná současná higher-tail křivka zůstává rekalibrovatelná.
71. **PAQ-071 [RESOLVED v60][PA1][CALIBRATION] – Jak vznikají běžné mezery mezi rally a jiné autoritativní časové události?** Odpověď: běžná mezera od konce rally ke kontaktu dalšího podání je maximem připravenosti servera, receivera, rozhodčího a kurtu. Hráči mají rozdílné přirozené tendence na podání a returnu a situačně volí `accelerate / natural / delay`; skutečný čas dává recovery oběma právě jednou, taktický efekt není jistý a přehnané bezdůvodné zdržování používá minimální prompt/warning/Conduct Stroke resolver. Samostatné objektivní události se časově nepřičítají podruhé. Prozatímní běžný koridor je převážně `8–18 s` s průměrem kolem `13 s`, nikoliv pevná lhůta.
72. **PAQ-072 [RESOLVED v62][PA0][PRODUCT] – Jak se dědí a přepisuje match format od Official defaultu po konkrétní zápas?** Odpověď: oficiální fallback je atomický `BO5 / do 11 / win by 2`; povolený celý override patří Tournament Edition a její fázi či kolu, nejbližší vítězí a jinak se jde přímo k fallbacku bez skryté plné hierarchie. Materializovaný zápas uloží efektivní formát/provenance a od první rally jej zamkne.
73. **PAQ-073 [RESOLVED v62][PA0][TECH] – Jak se serializuje rally log, krokové návratové body, Auto Play a read-only Replay?** Odpověď: neměnný Match Input Snapshot a po každé dokončené rally atomický Rally Event + Post-Rally State Snapshot tvoří hash chain s finálním `match_log_hash`. Crash zahodí neúplnou rally; Step Back/Forward a Replay pouze čtou uloženou pravdu a nikdy znovu nespouštějí RNG či nový model. Auto Play mění jen rychlost/postup zobrazení.

## 31.12 Tournament model, kalendář a lifecycle

74. **PAQ-074 [RESOLVED v62][PA0][TECH] – Jaká minimální pole potřebují Competition System, Tour, Category, Series, Edition Plan a Edition?** Odpověď: všechny používají stabilní Run-local ID, schema/provenance envelope a minimum identity, názvu, platnosti, rodičů a pořadí podle kapitoly 4.6; Series nenese konkrétní sezonu/week/výsledek, Plan nese season/occurrence/term/overrides a Edition vlastní identitu, plan provenance, skutečný termín, lifecycle a efektivní sportovní konfiguraci. Povinné chybějící vazby jsou `Unresolved`; další pole se stanou povinnými podle lifecycle.
75. **PAQ-075 [RESOLVED v62][PA0][PRODUCT] – Jaká je úplná pre-alpha hierarchie dědění a nejbližšího povoleného override?** Odpověď: `Official default → Package → Run → season → Competition System → optional Tour → Category → Series → Edition Plan → Edition → phase → round → match`; nejbližší povolený explicitní override vítězí podle field-specific scope registry, rodič působí jen do provozního locku a historie se nepřepisuje. Match Format má užší kontrakt PAQ-072.
76. **PAQ-076 [RESOLVED v62][PA0][TECH] – Které akce materializují Inherited Plan a co se stane při konfliktu během materializace?** Odpověď: editace/override, potvrzení, import, announcement/publication a první trvalá potřeba entries/AI/simulace/reference; pouhé prohlížení či preview ne. Engine těsně před atomickým vznikem re-resolvuje dědičnost, při chybě nespotřebuje ID a bulk preflight ponechá konflikty viditelně virtuální; změna zdroje mezi preview a commit vyžádá nové potvrzení.
77. **PAQ-077 [RESOLVED v62][PA0][PRODUCT] – Jak se validují a číslují více Editions stejné Series v jedné sezoně ve všech edge cases?** Odpověď: samostatné Plan/Edition ID a v pre-alpha nepřekrývající se aktivní termíny. Před startem je číslo provisional; oficiální `edition_number` se přidělí prvním skutečným zápasem podle pořadí startu. Pre-start cancellation, W/O, DQ či technický postup číslo nespotřebují; po první rally se nevrací a ruční oprava je auditovaná, kladná a unikátní.
78. **PAQ-078 [RESOLVED v62][PA0][PRODUCT] – Jaká je minimální úplná přechodová matice hlavního, komponentního a Public Stage lifecycle Edition?** Odpověď: pevná matice hlavního lifecycle, přesné komponentní stavy Entries/Entry List/Draw/Q/Main Draw a Public Stage z kapitoly 13.8. Veřejná či použitá Edition se nevrací do Draftu, terminální stav vyžaduje branch a přechody provádějí validované doménové akce. Entries rozlišují Main a následné Qualification Entry Window.
79. **PAQ-079 [RESOLVED v62][PA0][PRODUCT] – Jak přesně fungují announcement, update a emergency update vůči Vieweru a hráčské AI?** Odpověď: Edition má společný `announcement_week` pro Viewer i AI. Veřejná změna je buď `Before Announcement`, nebo nová public version/Tournament Update od zvoleného weeku; do té doby zůstává skrytá. Již běžící week používá odůvodněný Emergency Update na nejbližší bezpečné hranici, bez retroaktivního přepočtu, a historický Viewer čte tehdy známou verzi.
80. **PAQ-080 [RESOLVED v62; MIMO PRVNÍ PRE-ALPHA v72][PA0][PRODUCT] – Jaké přechody pokrývá turnajový mimořádný lifecycle?** Budoucí rozhodnutý kontrakt v 13.2 rozlišuje před startem Postponed/Cancelled a po startu Suspended/Abandoned, včetně historie a následků. Novější rozhodnutí v72 podporu těchto operací nevyžaduje v prvním vydání; neodkládá RET/W/O/DQ jednotlivce ani krátké zápasové přestávky. Historický RESOLVED znamená rozhodnutý kontrakt, nikoliv aktuální povinný release scope.
81. **PAQ-081 [RESOLVED v62][PA0][CALIBRATION] – Jak Round Schedule přiřadí zápasy do dnů a pořadí s fair-rest prioritou?** Odpověď: nejprve nepřekročitelné feedery, nejvýše jeden zápas hráče za Match Day Slot, další nejdříve v následujícím slotu, Qualification před Main Draw a configured range. Platné varianty se lexikograficky řadí podle méně odpočatého hráče, imbalance, pozdějšího minulého zápasu, Q/LL restu, previous-week carryoveru, minimální změny publikace a až pak uloženého deterministic tie-breaku; ranking/seed/národnost/popularita výhodu nedávají.
82. **PAQ-082 [RESOLVED v70][PA1][PRODUCT] – Schedule bez přesných hodin a kurtů?** Denní Match Day Slots, uložené pořadí a závislosti zápasů, respekt skutečné dostupnosti a zjednodušeného travel; bez detailní venue/kurtové logistiky. Mapování na globální Simulation Slots se nemění.

## 31.13 Přihlášky, kvalifikace, los a náhrady

83. **PAQ-083 [ČÁSTEČNĚ ROZHODNUTO v73][PA0][PRODUCT] – Entry okna a deadlines?** Default Main 2 weeky, následné Qualification 1 week; při vytvoření Edition vzniknou výchozí okna, která Admin může upravit. Final Commitment default je konec Qualification Entry Window s Edition override. PR spotřeba používá tento deadline nebo pozdější definitivní přijetí podle 18.4/v73. Přesný počet decision slots a zbývající mezní cut-offy posunů nejsou uzavřené.
84. **PAQ-084 [PA0][TECH] – Jak přesně vzniká společný ranking/data snapshot a atomicky zveřejněný entry list?** Příklad: všichni hráči ve slotu rozhodují ze stejného vstupu a list se ukáže až po commitu.
85. **PAQ-085 [PA0][CALIBRATION] – Jaký výchozí scoring použije hráčská AI při volbě turnajového portfolia?** Příklad: zvažuje šanci na cut, body, únavu, travel a alternativy, nikoliv budoucí skrytý los.
86. **PAQ-086 [ČÁSTEČNĚ ROZHODNUTO v70][PA0][PRODUCT] – Konfliktní přihlášky?** Bez pevného stropu; varování po příslušné uzávěrce, stupňované posouzení podle průběhu a skutečná časová/travel dostupnost namísto plošného week locku. Policy, výjimky a číselné tresty se testují; viz 13.6, 15.1 a 20.1.
87. **PAQ-087 [PA1][CONTENT] – Jaké jsou výchozí odečty bodů, délky Disciplinary Zero a časové stupně pozdního odhlášení?** Příklad: okamžité odhlášení po deadline je méně závažné než no-show v obou turnajích.
88. **PAQ-088 [PA0][CONTENT] – Jaké konkrétní kapacity, seed counts a BYE pravidla používají první Official Run šablony?** Příklad: draw 48 používá 16 seedů a BYE podle rozhodnutého obecného mechanismu.
89. **PAQ-089 [ČÁSTEČNĚ ROZHODNUTO v69][PA0][PRODUCT] – Jaké úplné pořadí a tie-breaky platí pro skupinovou kvalifikaci a LL srovnání?** Skupinový default a srovnání stejných míst v srovnatelných skupinách určuje 15.14; nerozhodnutý tie engine předá Adminovi. Úplný katalog speciálních LL a mimořádných stavů se neuzavírá bez testování.
90. **PAQ-090 [ČÁSTEČNĚ ROZHODNUTO v73][PA0][PRODUCT] – WC/RWC?** Admin může přidělit WC libovolnému hráči s vysvětlením pro/proti a zachováním integrity. Simulace používá turnajovou AI; ta navrhuje také uložené RWC pořadí s vysvětlením, Admin jej smí výslovně změnit. Náhrady používají pořadí a dostupnost, nikoliv nový výběr pokaždé. AI váhy a speciální okraje se testují; hráčské žádosti o WC jsou později.
91. **PAQ-091 [ČÁSTEČNĚ ROZHODNUTO v72][PA0][PRODUCT] – LL pořadí a původ?** Nejvyšší dosažené Q kolo, poté skutečný Tournament Ranking Snapshot bez PR. Výchozí způsobilost vyžaduje dokončenou porážku, nikoliv RET/W/O/DQ; přeskočí se neochotný/nedostupný a pokračuje další v pořadí. Q a Main výsledek zůstávají vlastní. Úplný katalog speciálních případů/bodových okrajů se dolaďuje testováním; viz 15.8.
92. **PAQ-092 [PA0][PRODUCT] – Jak se řeší všechny pre-alpha edge cases mezi redraw, seed cascade a direct-slot replacement?** Příklad: souběžná odstoupení se zpracují atomicky a seed čísla zůstanou zachovaná.
93. **PAQ-093 [RESOLVED v69][PA0][PRODUCT] – Vytvoří každý potvrzený los nebo jeho potvrzená oprava novou neměnnou `Draw Version`?** Odpověď: ano. První potvrzení je `v1`, každá potvrzená změna (včetně ruční) vytvoří další neměnnou verzi s důvodem a provenance; preview verzí není a odehraná historie se nepřepisuje. Viz 31.25.
94. **PAQ-094 [ČÁSTEČNĚ ROZHODNUTO v69][PA0][PRODUCT] – Jaké ruční draw zásahy smí Admin provést a jak se označí vědomě nestandardní výsledek?** Potvrzený přesun je možný jen uvnitř přípustných oken stejné seed vrstvy, respektive mezi nenasazenými sloty; seed identita zůstává hráči, strukturální BYE a odehrané zápasy se nepřepisují. Vzniká auditovaná Draw Version. Úplný katalog výjimek a jejich veřejných označení zůstává otevřený.

## 31.14 Ranking, body, prize money a disciplína

95. **PAQ-095 [RESOLVED v70][PA0][PRODUCT] – Best N rozsah a dědění?** Celé N ≥ 1, doporučeno 10–18, mimo pásmo stupňované neblokující varování. Každá sezona převezme předchozí efektivní N a může mít override; snapshot zachová tehdejší policy. Přesné barevné prahy a propagace budoucích zděděných plánů jsou navazující kalibrace/UX.
96. **PAQ-096 [PA0][CONTENT] – Jaké úplné bodové tabulky dostanou všechny Ranked kategorie a jejich kvalifikace v první Official sadě?** Příklad: zveřejněná Ranked Edition nesmí mít chybějící body pro žádný dosažitelný výsledek.
97. **PAQ-097 [RESOLVED v50][PA0][PRODUCT] – Jaké je přesné pořadí výpočtu Official snapshotu, expirace, nových bodů a sezonních změn?** Odpověď: po aktivaci nové policy se expirace, nové výsledky, disciplína a korekce zpracují atomicky a Official Ranking se z autoritativních vstupů vypočítá právě jednou. Na sezonní hranici mu předchází archivní Season Closing Ranking podle starých pravidel.
98. **PAQ-098 [PA0][PRODUCT] – Jak se ve všech případech skládá kvalifikační a Main Draw část jediného výsledku?** Příklad: kvalifikant dostane `Qualified + dosažené Main Draw kolo`, LL svou Q stage plus Main Draw výsledek.
99. **PAQ-099 [ČÁSTEČNĚ ROZHODNUTO v73][PA0][PRODUCT] – Minimální PR?** Přijetí do Main/Q ano; nasazení a LL podle skutečného snapshotu bez PR. V73 určuje spotřebu při Final Commitment nebo pozdějším definitivním přijetí, oddělení od trestu, pokračování stejného zdravotního případu a více oddělených Cases s volbou nejvýše jednoho pro Edition. Jde o pre-alpha defaulty s pozdější Run/season nastavitelností; existující policy snapshoty se nemění. Definitivní číselná hodnota a zdravotní/speciální okraje zůstávají k testování.
100. **PAQ-100 [RESOLVED v69][PA1][PRODUCT] – Potřebuje pre-alpha samostatný Live Ranking, a pokud ano, jak propadávají body uvnitř weeku?** Odpověď: Live Ranking zůstává cílovou funkcí, pro první pre-alpha není povinný. Povinný je týdenní Official Ranking, jeho historie a Season Closing Ranking; průběžný zobrazený výsledek se nesmí mylně označit za Live Ranking. Přesný budoucí Live výpočet zůstává otevřený v 18.6.
101. **PAQ-101 [NOT REQUIRED FOR PRE-ALPHA v71][PA1][PRODUCT] – Prize money?** Uživatel výslovně odložil potřebu prize money, výplat a kariérních finančních součtů. Budoucí kontrakt a existující implementace trvají; chybějící částky neblokují turnaj. Financial Level je samostatný, viz 19.1–19.2.
102. **PAQ-102 [ČÁSTEČNĚ ROZHODNUTO v70][PA1][CONTENT] – Disciplinární defaulty?** Automatická evidence/prověření a rozhodnutí simulací podle policy, Admin při nejednoznačnosti. Číselné postihy a výjimky se kalibrují a mohou se lišit po Runech/sezonách.

## 31.15 Match Reconstruction

103. **PAQ-103 [PA0][PRODUCT] – Jaký úplný katalog constraints podporuje pre-alpha a které jsou hard versus preferred?** Příklad: výsledek 3:2 je hard constraint, zatímco požadovaná přibližná délka může být preferred range.
104. **PAQ-104 [ODLOŽENO K TESTOVÁNÍ v71][PA0][PRODUCT] – Režimy při vzácných/nenalezených Reconstruction constraints?** Vyřešit nad funkční základní Reconstruction; návrh výslovně vynucujícího režimu nebyl schválen a jeho nutnost se teprve ověří. Žádný nalezený kandidát není sám důkaz nemožnosti.
105. **PAQ-105 [PA0][TECH] – Jak funguje přirozené hledání, bezpečný early pruning a podmínka ukončení?** Příklad: kandidát se zahodí po prvním gamu, pokud už nemůže splnit požadovanou cestu skóre.
106. **PAQ-106 [ODLOŽENO K TESTOVÁNÍ v71][PA0][PRODUCT] – Vynucující Reconstruction režim?** Existence/hranice se rozhodnou podle testů základního enginu. Žádná cesta nesmí vytvořit neplatné skóre, změnit hard fakta bez nové volby ani commitnout nevybraný kandidát.
107. **PAQ-107 [PA1][CALIBRATION] – Jak se měří vzdálenost nejbližšího kandidáta a rozmanitost výsledné sady?** Příklad: deset téměř totožných zápasů nemá být vydáváno za deset smysluplně odlišných možností.
108. **PAQ-108 [PA1][CALIBRATION] – Jak se přesně počítají a zobrazují `p`, `δ` a `α` a kdy mají dost vzorků?** Příklad: probability se neukáže jako přesná po deseti pokusech, ale až s viditelnou nejistotou nebo po dosažení prahu.
109. **PAQ-109 [PA1][PRODUCT] – Co obsahuje kompaktní kandidátní karta, úplný detail a dostupné řazení?** Příklad: karta ukáže skóre, délku a naturalness, detail celý rally log a řazení může být podle nalezení či pravděpodobnosti.
110. **PAQ-110 [PA0][PRODUCT] – Jak se kandidát po editaci regeneruje, jak dlouho se session drží a co přesně commitne výběr?** Příklad: významová změna vytvoří nový kandidát a pouze potvrzený výběr se zapíše do autoritativní historie.

## 31.16 Hráčská AI a rozhodování

111. **PAQ-111 [RESOLVED v72][PA0][PRODUCT] – Jaká data smí hráčská AI znát?** Jasně stanovená a tehdy dostupná fakta; všechno ostatní odhaduje. Univerzálně pro vlastní i soupeřův stav a budoucí možnosti. Žádný Admin truth, skryté plány, budoucí fakta nebo Absolute Forecast jako skrytá znalost. Chyby odhadu a confidence jsou kalibrace; viz 11.1 a 31.28.
112. **PAQ-112 [PA0][CALIBRATION] – Jaký minimální model řídí přihlášky, odhlášky a volbu mezi turnaji?** Příklad: AI porovná body, cut probability, únavu, travel a kolize ve stejném slotu.
113. **PAQ-113 [PA0][CALIBRATION] – Jak AI volí před rally úsilí, gameplan a jejich změnu během skrytého průběhu?** Příklad: unavený hráč může snížit úsilí, ale nesmí dokonale znát budoucí terminální incident.
114. **PAQ-114 [PA0][CALIBRATION] – Jak AI rozhoduje o nástupu, zdravotní přestávce, pokračování a RET?** Příklad: význam turnaje zvyšuje ochotu riskovat, ale lékařský zákaz může rozhodnutí zablokovat.
115. **PAQ-115 [RESOLVED v58][PA1][PRODUCT] – Jaký minimální tréninkový a recovery choice AI používá, dokud je hluboký trénink odložený?** Odpověď: AI volí stejný `General Training Load: Recovery / Light / Normal / Heavy` podle vlastního nedokonalého odhadu zdraví a únavy, současného zápasového vytížení, kalendáře a významu nejbližších soutěží. Volba využívá společnou kapacitu s Match Preparation a nemusí být optimální; Admin override je povolený.
116. **PAQ-116 [PA1][CALIBRATION] – Jak vzniká Inactive, dobrovolný retirement a comeback bez pevného časového automatu?** Příklad: dlouhá absence sama hráče neretiruje; musí vzniknout faktorové rozhodnutí.
117. **PAQ-117 [PA0][TECH] – Jak se oddělí reprodukovatelná náhodnost, individuální preference a budoucí zlepšování AI?** Příklad: stejný seed a verze modelu zopakují volbu, novější AI verze se historicky zaznamená.
118. **PAQ-118 [RESOLVED v66][PA0][PRODUCT] – Jakou přesnou prioritu má univerzální Admin override vůči AI a automatickým validacím?** Odpověď: Admin může výslovně přepsat AI rozhodnutí a potvrdit zdůvodněnou výjimku z běžné policy i po uzávěrce. UI ukáže varování, dopady a možná řešení; transakční validace a audit chrání související data a fyzickou/technickou integritu. Neproveditelná dotčená operace se zablokuje. U nepravděpodobného zásahu může Admin volit oddělenou alternativní cestu od minulého uloženého bodu podle kapitoly 2.3; práh a hledací algoritmus jsou otevřené.

## 31.17 Minimální Admin a Viewer UX

119. **PAQ-119 [ČÁSTEČNĚ ROZHODNUTO v76][PA0][PRODUCT] – Které konkrétní Admin stránky tvoří minimální pre-alpha navigační strom?** Hlavní Runové sekce, oddělený Run Management, globální navigace a obsahové rozdělení Home jsou schválené v 27.17; jednoduché rozbalení branchí, Packages rozcestník/detail a selektivní použití upřesňuje 27.18. Přesný katalog podstránek a jejich formuláře zůstávají otevřené; otázka se nezapočítává jako úplně resolved.
120. **PAQ-120 [NOT REQUIRED FOR PRE-ALPHA v66][PA0][PRODUCT] – Které konkrétní Viewer stránky musí být skutečně funkční?** Odpověď pro první pre-alpha: žádné. Cílové stránky Vieweru (například MSA homepage, Rankings, Players, Tournaments, Draw/Results a Scores) zůstávají k pozdějšímu rozhodnutí a realizaci.
121. **PAQ-121 [NOT REQUIRED FOR PRE-ALPHA v66][PA1][PRODUCT] – Jaká je úplná minimální mapa Viewer ↔ Admin protějšků a fallbacků?** Odpověď pro první pre-alpha: žádná nová povinná mapa, protože Viewer není akceptačním rozhraním. Cílový kontextový kontrakt kapitoly 2.4 zůstává platný pro pozdější dopracování.
122. **PAQ-122 [PA0][PRODUCT] – Jaký společný formulářový kontrakt používají editace, preview, Save/Discard a validační chyby?** Příklad: červený blok ukáže přesné pole a důvod, aniž by ztratil ostatní rozpracované změny.
123. **PAQ-123 [PA0][PRODUCT] – Jak se zobrazí neúplná data, `Unresolved` reference a tři úrovně závažnosti?** Příklad: chybějící nepovinná cena je modrá informace, neplatný účastník zápasu červený blok.
124. **PAQ-124 [ČÁSTEČNĚ ROZHODNUTO v69][PA0][PRODUCT] – Jaké minimum musí ukázat draw, zápasový detail, Scores a Replay?** Pre-alpha Replay v Adminu ukáže uloženou časovou osu, krokování oběma směry, skóre, události a fyzické/mentální stavy ze zaznamenané pravdy. Kurtová a úderová animace je odložená do velmi vzdálené budoucnosti. Přesné minimum ostatních částí a layout zůstávají otevřené.
125. **PAQ-125 [ČÁSTEČNĚ ROZHODNUTO v71][PA1][PRODUCT] – Mapa branchí a Historie Runu?** Interaktivní mapa podle 7.9 je výslovně v pre-alpha, spolu s branchením z uloženého bodu a zachováním původní linie. Přesný layout/filtry a úplný katalog historie se doladí při testování.
126. **PAQ-126 [ČÁSTEČNĚ ROZHODNUTO v69][PA1][PRODUCT] – Jaké jsou minimální jazykové, zařízení a accessibility cíle?** Český a anglický UI včetně základního Adminu, Test Labu a chyb jsou povinné na lokálním Windows desktopu; mobil a veřejný web neblokují první pre-alpha. Konkrétní klávesnicové a další accessibility cíle jsou stále otevřené.

## 31.18 Technická integrita, determinismus, testy a výkon

127. **PAQ-127 [RESOLVED v66][PA0][PRODUCT] – Jaký uživatelsky viditelný determinism contract platí pro pre-alpha?** Odpověď: stejný uložený výchozí stav, pravidla/konfigurace a verze modelu, seed a příkaz vedou ke stejnému výsledku včetně zápasu a rally. Výslovné `Opakovat` jako nová alternativa automaticky přidělí a zaznamená jiný seed; stejný sportovní výsledek může přesto nastat náhodou. Retry/resume téhož příkazu používá původní seed a zachovává idempotenci; historický Replay čte uložené události bez nového losování. Alternativa vzniká v izolovaném pracovním/branch kontextu, původní historie zůstává zachována. Přesné odvození a uložení seedů řeší `PAQ-128`; změna verze modelu zpětně nepřepíše uložené události. Novější požadavek na RNG viz §17.4.
128. **PAQ-128 [PA0][TECH] – Jak se odvozují a ukládají seedy pro Run, slot, draw, zápas, rally a batch retry?** Příklad: retry jednoho selhaného turnaje bezdůvodně nepřehodí výsledek jiného turnaje.
129. **PAQ-129 [PA0][TECH] – Jaká úplná invariant/validation matice chrání všechny kritické entity a operace?** Příklad: jeden hráč nemůže současně obsadit dva fyzické sloty stejného zápasu.
130. **PAQ-130 [PA0][TECH] – Které operace jsou transakční a jak proběhne rollback při částečném selhání?** Příklad: entry slot buď zapíše všechna rozhodnutí a list, nebo žádné.
131. **PAQ-131 [PA0][TECH] – Jaké povinné údaje ukládá Audit Log pro ruční, importní a simulační mutace?** Příklad: kdo/co/kdy/proč, předchozí hodnota, nová hodnota, branch, čas a provenance.
132. **PAQ-132 [PA0][CALIBRATION] – Jaké golden fixtures a statistické testy prokážou sportovní smysluplnost základních modelů?** Příklad: silnější hráč dlouhodobě vyhrává častěji, ale upsety zůstávají možné.
133. **PAQ-133 [PA1][TECH] – Jaké výkonové rozpočty platí pro zápas, turnaj, week, sezonu, import a uložení?** Příklad: UI zůstane responzivní a dlouhá sezona ukazuje průběh místo zamrznutí.
134. **PAQ-134 [PA0][TECH] – Jaké recovery, round-trip a corruption testy musí projít před prvním pre-alpha buildem?** Příklad: exportovaný a znovu importovaný Run zachová fingerprinty, výsledky, historii i branch vztahy.

## 31.19 Minimální FAX testovací šablona pro akceptační průchod

Položky PAQ-135 až PAQ-141 mají obsahovou autoritu v FAX Masteru §31.19. Zde zůstávají jejich stabilní identifikátory a statusy pro úplnost release registru; obecná akceptační brána a PAQ-142 zůstávají zde.

**[ROZHODNUTO v70]** Zdrojová šablona je verzovaná a při každém testu se zkopíruje do editovatelného Runu. Official Run může už nyní existovat, ale jeho skutečné budování uživatel plánuje nejdříve pro hlavní verzi; jeho dokončení neblokuje pre-alpha. Starší označení „Official sada“ v PAQ znamená v této akceptační vrstvě testovací data, nikoliv oprávnění měnit chráněný originál.

135. **PAQ-135 [PA0][CONTENT]** — obsahová položka FAX akceptační šablony; úplné znění a původní stav v [FAX Master §31.19](FAX_MASTER_VISION.md#3119-minimální-fax-testovací-šablona-pro-akceptační-průchod).
136. **PAQ-136 [ČÁSTEČNĚ ROZHODNUTO v70][PA0][CONTENT]** — obsahová položka FAX akceptační šablony; úplné znění a původní stav v [FAX Master §31.19](FAX_MASTER_VISION.md#3119-minimální-fax-testovací-šablona-pro-akceptační-průchod).
137. **PAQ-137 [PA0][CONTENT]** — obsahová položka FAX akceptační šablony; úplné znění a původní stav v [FAX Master §31.19](FAX_MASTER_VISION.md#3119-minimální-fax-testovací-šablona-pro-akceptační-průchod).
138. **PAQ-138 [ČÁSTEČNĚ ROZHODNUTO v70][PA0][CONTENT]** — obsahová položka FAX akceptační šablony; úplné znění a původní stav v [FAX Master §31.19](FAX_MASTER_VISION.md#3119-minimální-fax-testovací-šablona-pro-akceptační-průchod).
139. **PAQ-139 [PA0][CONTENT]** — obsahová položka FAX akceptační šablony; úplné znění a původní stav v [FAX Master §31.19](FAX_MASTER_VISION.md#3119-minimální-fax-testovací-šablona-pro-akceptační-průchod).
140. **PAQ-140 [PA0][CONTENT]** — obsahová položka FAX akceptační šablony; úplné znění a původní stav v [FAX Master §31.19](FAX_MASTER_VISION.md#3119-minimální-fax-testovací-šablona-pro-akceptační-průchod).
141. **PAQ-141 [RESOLVED v70][PA1][CONTENT]** — obsahová položka FAX akceptační šablony; úplné znění a původní stav v [FAX Master §31.19](FAX_MASTER_VISION.md#3119-minimální-fax-testovací-šablona-pro-akceptační-průchod).
142. **PAQ-142 [ČÁSTEČNĚ ROZHODNUTO v72][PA0][CONTENT] – Referenční scénáře?** FAX šablona kopírovaná do editovatelného Runu, prázdný Run a globální Match/Tournament/Player Lab. D3A doplňuje podmíněného kandidáta ATP Earth 2000–2026 podle §31.41. Úplný katalog případů/assertions se doplní při implementaci/testování. Lab nenahrazuje povinné Run průchody včetně dlouhodobého testu 25 úplných FAX sezon pro první pre-alphu; viz 31.28.

## 31.20 Doplňkové průřezové mechanismy pre-alpha

143. **PAQ-143 [RESOLVED v69][PA1][PRODUCT] – Jaké minimální chování má změna reprezentované země, pokud nastane v akceptačním Runu?** Odpověď: první pre-alpha dovoluje počáteční reprezentovanou zemi, ale pozdější přestup hráče do jiné země nepodporuje. Pokus odmítne srozumitelně a atomicky, bez změny identity, historie či eligibility. Viz 31.25.
144. **PAQ-144 [PA0][PRODUCT] – Jaké historické objekty a stavy musí být dostupné při prohlížení minulého weeku?** Rozhodnuté minimum v66: Admin dovolí prohlížet libovolný existující week simulace a tehdejší dostupná data včetně hráčů, soutěží, výsledků, rankingů a Replay bez změny historie a bez dnešních hodnot vydávaných za minulé. Přesný katalog objektů a UX je stále otevřený. Viewer time machine zůstává cílovou funkcí mimo první pre-alpha.
145. **PAQ-145 [PA1][PRODUCT] – Jaký minimální katalog World Events a Notification pravidel potřebuje funkční turnajový průchod?** Příklad: oznámení turnaje vytvoří veřejnou MSA zprávu, zatímco neplatná reference zůstane jen Admin varováním.
146. **PAQ-146 [PA1][TECH] – Jaké základní H2H a statistiky se musí automaticky dopočítat z autoritativních výsledků?** Příklad: RET se počítá jako sportovní výhra/prohra, ABN bez vítěze se do H2H výher nezapočte.
147. **PAQ-147 [RESOLVED v69; ROZŠÍŘENO v72][PA1][PRODUCT] – Globální Test Lab?** Bez vybraného Runu zahrnuje Match, Tournament a nově Player Lab, izolované fixtures a volitelné read-only kopie Run snapshotů. Sdílené autoritativní modely, deterministické scénáře, krokové/celé/batch spouštění, programové rozhraní/strojový report a uložení/import/export scénářů/assertions jsou povinný základ. Player Lab porovnává vývoj/zdraví, opakované vzorky, skutečné zápasy a volitelnou kariérní AI. Zdrojový Run se testem nemění. Viz 31.25 a 31.28.
148. **PAQ-148 [PA1][TECH] – Jaká minimální lock/concurrency matice platí pro souběžné úlohy, Runy a branche?** Příklad: Forecast v jedné branchi nesmí blokovat čtení jiné, ale dva zápisy do stejného snapshotu se serializují.
149. **PAQ-149 [ČÁSTEČNĚ ROZHODNUTO v70][PA1][PRODUCT] – CSV/XLSX staging import?** Požadován pro země/populaci i hráče, s preview, validací a provenance. Přesné mapování polí a UI zůstává k implementaci.
150. **PAQ-150 [NOT REQUIRED FOR PRE-ALPHA v66][PA0][PRODUCT] – Jaký minimální Viewer reveal/privacy režim zabrání úniku Admin truth, dokud jsou detailní reveal režimy odložené?** Odpověď pro první pre-alpha: Viewer není povinným rozhraním; jeho cílové oddělení veřejného a Admin stavu zůstává závazné, pokud je už dostupný. AI nadále nesmí vidět skrytá nebo budoucí data. Konkrétní režimy se rozhodnou před dokončením Vieweru.

## 31.21 Pokrytí kapitol Masteru pre-alpha bránou

| Kapitoly Masteru | Hlavní `PAQ` | Zacházení v pre-alpha |
|---|---|---|
| 1–2 Vize, Viewer a Admin | 001–005, 119, 122–126 | funkční Admin; Viewer mimo bránu první pre-alpha |
| 3, 7–8 Runy, branche a ukládání | 014–021, 127–134, 147–148, 157 | autoritativní historie, bezpečné návraty, názvy branchí a technická integrita |
| 4, 24 Packages a přenositelnost | 022–029, 134 | pět Package typů, bezpečný import/export a Setup |
| 5, 9–10 Země a hráči | 038–044, 135–136, 143, 149 | počáteční data, generování, identity a minimální import |
| 6 Čas a sezony | 030–037, 144 | Slots, transitions a historické zobrazení |
| 11–12 Schopnosti a lifecycle hráče | 045–062, 111–117, 151–155 | vývoj, forma, zdraví, AI, retirement a nové stavové minimum |
| 13–15 Turnaje, kategorie, entries a los | 074–094, 137–141 | end-to-end Tournament Edition workflow |
| 16–17 Zápasy a simulace | 063–073, 103–110 | rally-by-rally model, výsledky, Replay a Reconstruction |
| 18–20 Ranking, finance a disciplína | 095–102, 140, 156 | Official ranking, Financial Level a konfigurovatelné doprovodné policy |
| 21 Statistiky a historie | 146 | odvozené minimum; pokročilé Awards/Records/Rivalries později |
| 22 Predikce | mimo blokující bránu | současné směry zůstávají nezávazné a neautoritativní |
| 23, 27 Viewer a UX | 119, 122–126, 144–145 | Admin navigace, historické prohlížení a informační hranice; Viewer stránky později |
| 25 Audit a validace | 121–134, 145, 148 | validace, audit, recovery a bezpečný souběh |
| 26 Samostatné soutěže | 141 | jen ty, které budou výslovně součástí akceptačního Runu |

## 31.22 Co tuto bránu vědomě neblokuje

Výslovně odložená nebo pozdější funkce se do pre-alpha nevrací jen proto, že je uvedena v Masteru. Bránu neblokuje jejich detailní dopracování, pokud nejsou nutné pro zvolený akceptační průchod. Patří sem zejména Viewer jako samostatně dokončené UI se svými stránkami, mapou protějšků a reveal režimy, pokročilé hledání přirozenější alternativní minulosti AI (přesný algoritmus a naturalness kalibrace zůstávají otevřené), plný Forecast/Future Locks/Forecast Markets systém, pokročilý forcing a rare-event výzkum nad rámec minimálního Match Reconstruction, hluboký tréninkový model, detailní kurtová fyzika a venue logistika, pokročilé rozhodcovské edge cases, vlastní očekávání budoucích turnajů hráčskou AI, Country Ranking, úplné Awards/Records/Rivalry modely, další veřejné weby a soutěžní obsah, který nebude součástí první testovací sady.

Tato hranice není nové rozhodnutí o jejich definitivním odstranění. Znamená pouze, že již označené `ODLOŽENO / POZDĚJI` zůstává mimo pre-alpha, dokud uživatel výslovně nezmění rozsah.

## 31.23 Dodatečně objevené pre-alpha otázky ve verzích 49–52

151. **PAQ-151 [PA0][CALIBRATION] – Jak se pro první verzi vypočítá dvousložková Experience a její klesající mezní přínos?** Příklad: 300 běžných zápasů nemusí dát stejnou `High-Pressure Experience` jako 150 zápasů s několika velkými finále.
152. **PAQ-152 [PA0][CALIBRATION] – Jak se inicializuje a aktualizuje Match Sharpness `0–100 %` a jaký má minimální výkonový účinek?** Příklad: hráč po osmi weekách bez zápasu má nižší Sharpness než pravidelně hrající soupeř, ale vysoké zatížení se řeší přes fatigue a zdraví, nikoliv záporným účinkem vysoké Sharpness.
153. **PAQ-153 [PA0][CALIBRATION] – Jak první verze spojí Opponent Study a Match-specific Court Training do jedné Match Preparation `0–100 %` včetně nákladů a přenosu historie?** Příklad: hráč s vyšším `Analysis` vytěží ze stejné doby sledování více a po zápase mu zůstane historická znalost soupeře, nikoliv otevřený dočasný přípravný bonus.
154. **PAQ-154 [PA1][CALIBRATION] – Jaký první algoritmus vytváří kandidátní historické vývojové cesty a měří jejich realističnost a podobnost?** Příklad: cesta `Analysis 145 → 160` od Weeku 18 zachová přesný soutěžní skelet, vypíše odchylky v délce a stavu a nepřekročí červený development limit.
155. **PAQ-155 [PA0][CALIBRATION] – Jaké první pravděpodobnosti a křivky řídí jednotný Health Check, aktivaci `At Risk`, skládání omezení, detekci a zotavení?** Příklad: stejné predispozice se nesmějí započítat jako tři plné nezávislé šance ve slotu, tréninku a rally.
156. **PAQ-156 [PA0][CALIBRATION] – Jak se inicializuje a týdně mění Financial Level `0–10` a jaké malé modifikátory a AI prahy používá?** Příklad: TOP 1000 má ve FAX vysokou pravděpodobnost prostředků na normální kalendář, ale ranking sám nezaručí konkrétní level ani každou vzdálenou cestu.
157. **PAQ-157 [RESOLVED v52][PA1][PRODUCT] – Jaký výchozí zobrazovaný název a pojmenovací workflow použije počáteční a každá další běžná branch?** Odpověď: počáteční branch se automaticky jmenuje `Timeline 1`; další běžná branch dostane první nepoužitý návrh `Timeline N`, který může uživatel před vytvořením nahradit vlastním jedinečným názvem.

## 31.24 Souhrn rozhodovací brány

Aktuální konsolidace v70 a přepočet jsou v 31.26; tabulky starších vydání níže jsou historická evidence.

Počty v tabulce níže označené v63 jsou historický snapshot. Ve v66 je ze stejných 157 identifikátorů 50 `[RESOLVED]`, 104 `[OPEN]` a 3 `[NOT REQUIRED FOR PRE-ALPHA]`; poslední status odkládá pouze povinnost pro první pre-alpha, nikoli cílovou funkci produktu. Široký registry počet 411 / 88 / 69 je historický stav v65, nikoliv nově provedený přepočet produktových položek.

| Vrstva | Počet | Podmínka uzavření |
|---|---:|---|
| Široké otevřené/odložené okruhy `OQ` | 69 | Zůstávají zdrojovým registrem kapitoly 30 |
| Atomické pre-alpha otázky `PAQ` | 157 | Každá má odpověď, minimální default nebo vědomý stub podle `PA0 / PA1` |
| Z toho ve verzi 63 `[RESOLVED]` | 48 | `PAQ-001–005`, `014`, `016`, `023–024`, `027`, `029–034`, `036–037`, `042–046`, `051`, `053`, `058`, `063–081`, `097`, `115` a `157` |
| Z toho ve verzi 63 stále otevřeno | 109 | Historický počet; `PAQ-082` tehdy zůstávala otevřená |
| Z toho ve v66 `[RESOLVED]` | 50 | Dosavadních 48 plus `PAQ-118` a `PAQ-127` |
| Z toho ve v66 `[NOT REQUIRED FOR PRE-ALPHA]` | 3 | `PAQ-120`, `PAQ-121`, `PAQ-150`; cílový Viewer zůstává otevřený pro další vydání |
| Z toho ve v66 `[OPEN]` | 104 | Včetně přesného Admin UI a historického katalogu `PAQ-119`, `PAQ-124`, `PAQ-144` |
| Pevná rozhodnutí (historický stav v65) | 411 | Včetně Match Format/snapshot kontraktu, minimálních turnajových entit, dědičnosti, materializace, lifecycle/public version matice a fair-rest scheduleru z v62 |
| Prozatímní pravidla a směry (historický stav v65) | 88 | Přesný field-specific katalog, Country↔Country model, hluboký trénink, číselná kalibrace rally i mezi-rally času a další výslovně označené směry zůstávají prozatímní či otevřené |

Počet `PAQ` není odhad všech budoucích rozhodnutí. Je to současná behaviorální a obsahová brána první pre-alpha; jedna otázka se při kalibraci může rozpadnout na další podotázky a několik otázek může uzavřít jedna společná odpověď.

## 31.25 Konsolidace rozhodnutí z 29.–30. 9. 2026 (v69)

Tato část zachycuje potvrzený produktový rozsah první pre-alpha a výslovně ponechané otázky. Je autoritativní tam, kde starší text mluví o otevřené otázce, kterou níže uživatel následně rozhodl. Netvrdí nic o aktuálně naprogramovaném stavu; u branchí a dalších již možná existujících schopností se implementace ověří v současném `buuk` a testech. Historické počty v 31.24 zůstávají datovaným snapshotem: z výslovně označených PAQ tato konsolidace uzavírá `093`, `100`, `143` a `147` (tedy 54 resolved, 100 nadále otevřených včetně částečně rozhodnutých, 3 mimo první pre-alpha ze 157). Neoznačuje částečné odpovědi za úplné uzavření.

### Turnaje, skupiny a los

**[ROZHODNUTO PRO PRE-ALPHA]** Skupinový RET: vítěz dostane maximum skupinových bodů podle BO3/BO5 a skupinovou výhru, odstoupivší 0; rozehraný zápas se nezahrne do skupinových herních ani míčkových poměrů. Skutečně odehrané skóre a RET zůstanou v historii. Přesný kontrakt a hranice vůči W/O jsou v 15.14 a 16.3. U srovnatelných stejných pozic napříč skupinami se použije výhry → skupinové body → poměr her → poměr míčků. Stejná plánovaná velikost a formát jsou podmínkou srovnání; chybějící data či zbývající shodu viditelně řeší Admin. Pouze víceskupinový formát bez finální fáze nemá jediného šampiona. Jedna skupinová fáze má jeden BO3 nebo BO5 formát. Standardní křížení `2×2` a `4×2` má šablony; ostatní konfigurace dostanou validovaný úplný návrh k potvrzení nebo opravě Adminem. Tato pravidla jsou pro pre-alpha rozhodnuté defaulty, nikoli prohlášení o navždy optimální férovosti.

**[ROZHODNUTO, PAQ-093; PAQ-094 ČÁSTEČNĚ]** Každý potvrzený první los nebo potvrzená oprava vytváří neměnnou `Draw Version` (`v1`, `v2`, …) s důvodem a provenance; pouhé preview ji nevytváří. Ruční přesuny dovolují nasazené jen uvnitř povolených pozic téže seed vrstvy a nenasazené mezi nenasazenými pozicemi. Seed číslo patří hráči, BYE zůstává ve strukturálně platných pozicích a odehrané zápasy se nepřepisují. Další specifické Admin zásahy a veřejné označení výjimek jsou stále otevřené. Automatický klasický pavouk podle 15.2–15.6 se těmito skupinovými volbami nemění.

**[PRAVIDLO PRO POZDĚJŠÍ VALIDACI]** Po implementaci se systematicky testují skutečné skupiny, LL, výjimečné výsledky a další smysluplné oblasti enginu včetně extrémních případů, férovosti a porovnání alternativ. Nyní se nerozhoduje hypotetický konečný tie-break při všech možných nulových jmenovatelích; před spuštěním operace vyžadující jednoznačný výsledek se nevyřešený stav viditelně předá Adminovi. Pozdější změna schválené policy může platit pro jiný Run nebo až od určené sezony, s uloženou efektivní verzí a bez retroaktivního přepočtu historie. Fairness testovací kampaň není důkazem již provedeného měření ani důvodem zneplatnit pre-alpha default.

### Globální Test Lab a automatizované ověřování

**[ROZHODNUTO PRO PRE-ALPHA, PAQ-147]** Globální `Test Lab` lze otevřít bez aktivního či vybraného Runu. Obsahuje `Match Test Lab` pro zápasy, rally, čas, skóre a hráčské stavy a `Tournament Test Lab` pro skupiny, formáty, entries, losy, kvalifikaci, postup, náhrady a rankingové důsledky. Oba používají stejné autoritativní sportovní mechanismy jako Runs v izolovaných sessions. Lze vytvořit vlastní dočasná testovací data nebo převzít read-only kopii snapshotu z Runu; zdrojový Run se spuštěním scénáře nikdy nezmění.

**[ROZHODNUTO]** Lab podporuje krokování, dokončení zvoleného celku a batch scénářů, včetně programového/headless ovládání pro ChatGPT, Codex a další povolené testovací agenty. Scénář nese potřebné vstupy, efektivní pravidla a verze modelů, seed, volitelné pevně zadané či vynucené výsledky v izolaci, očekávané assertions a strojově čitelný report skutečných výsledků, selhání a rozdílů. Stejný kompatibilní snapshot/pravidla/verze/seed/příkaz umožní opakování; samotný stejný seed napříč změnami modelu toto neslibuje. Scénáře lze trvale uložit, znovu spustit a importovat/exportovat souborem. Konkrétní formát, katalog příkazů, UI, výkon a validace zůstávají technickým návrhem, ne záminkou nahradit skutečný engine maketou.

**[HRANICE AKCEPTACE]** Test Lab doplňuje, ale nenahrazuje povinné end-to-end průchody Runem v 31.3. První pre-alpha musí mít sportovně použitelný základ pro realistické testy; rozsáhlé empirické ladění a porovnávání férovosti se provádí po zprovoznění celku. Match i Tournament Lab mají pomoci automatizovanému testování bez nutnosti zakládat Run pro každý scénář.

### Runy, zálohy, agenti a kompatibilita

**[ROZHODNUTO PRO PRE-ALPHA]** Branch z libovolného přípustného minulého uloženého bodu zachová původní průběh a umožní jinou budoucnost. Úplný export/import Runu podle kapitoly 24 je povinný pro zálohování, obnovení a přenos; automatické lokální zálohy mají chránit delší práci. Technická retence, intervaly a diagnostika zůstávají k implementačnímu návrhu. Už existující rozhodnutý exportní kontrakt se touto akceptační prioritou znovu nevymýšlí.

**[ROZHODNUTO]** Nové vydání aplikace podporuje otevírání Runů ze starších podporovaných pre-alpha vydání. Potřebná migrace po bezpečné záloze proběhne na kopii, výsledek se validuje, selhání ponechá původní data použitelná a historické výsledky i tehdy účinná pravidla se tiše nemění. Přesný formát schématu a kompatibilní rozsah určuje realizace `PAQ-013/028/134`. Starší aplikace nesmí automaticky zapisovat do novějšího nekompatibilního formátu.

**[ROZHODNUTO – AUTORIZACE AI AGENTŮ]** Agent může vytvořit vlastní testovací Run nebo měnit konkrétní editovatelný Run pouze v rozsahu uživatelem uděleného oprávnění; opakované dotazy nejsou nutné uvnitř výslovně schváleného rozsahu. Vestavěné/oficiální GitHub Runy a balíčky jsou chráněné zdroje. Agent je může číst a pro testy upravit jejich kopii, nikoli měnit originál běžným oprávněním k Runu. Výjimka pro originál vyžaduje zvláštní výslovné povolení uživatele až po konkrétním popisu změny, důvodu, rizik a možnosti návratu. Tento organizační kontrakt doplňuje read-only pravidla kapitol 3–4 a 24; označení „Official Run“ zde znamená konkrétní chráněný vestavěný obsah, zatímco `Official Ranking` je druh žebříčku.

### Rozhraní, Replay a vydávání verzí

**[ROZHODNUTO PRO PRE-ALPHA]** Lokální Windows desktopové použití je dostatečné. České i anglické UI včetně globálního Test Labu, zásadních Admin toků a validací funguje od prvního vydání; veřejný hosting, mobil ani plný Viewer nejsou jeho akceptačním požadavkem. Samostatný Live Ranking také není povinný: Weekly Official Ranking, jeho historie a Season Closing Ranking ano. Zápasový Replay má uloženou časovou osu, krokování, skóre, události a fyzické/mentální stavy. Kurtová/úderová animace je velmi vzdálený budoucí cíl.

**[ROZHODNUTO V PRINCIPU – RELEASE HISTORIE]** Vydaná verze má viditelné číslo, datum, changelog/Version Log s tím, co přidala či opravila, a identifikovatelný zdrojový stav; na GitHubu lze označit vydání a uchovat odpovídající sestavení. Release vzniká až po ověření funkčního celku, ne po každém PR. U Runu se zachovají verze aplikace a schématu spojené s vytvořením/převodem a efektivní verze sportovních pravidel. Případný budoucí launcher starší sestavení spustí odděleně a pro pokusy použije kopii kompatibilního Runu. Přepínač binární verze přímo v běžícím enginu není požadavkem první pre-alpha.

**[PŘEDBĚŽNÝ NÁVRH, NEROZHODNUTO]** Posloupnost názvů `Pre-alpha → Alpha → Beta → Release Candidate → 1.0` a příklady čísel `v0.1.0-prealpha.1`, `v0.2.0-alpha.1`, `v0.3.0-beta.1`, `v1.0.0-rc.1`, `v1.0.0` jsou pouze diskusní schéma. Konkrétní název a číslo první vydané pre-alpha se rozhodnou až při vydávání podle skutečného stavu; příklady nerezervují další čísla. `1.1.0` pro rozšíření a `1.1.1` pro menší opravu zůstávají vhodný pracovní směr po 1.0.

**[VYSVĚTLENÍ HRANICE]** Poslední rozhovor o rychlém postupu běžným editovatelným Runem do konce turnaje či sezony nepřinesl nové rozhodnutí. Již rozhodnuté příkazy a rozsahy `Simulate/Manual` z 15.12 a 17.1 platí dál. Slovo „oficiální“ v otázce na rychlou simulaci neuděluje oprávnění měnit chráněný vestavěný GitHub Run.


## 31.26 Konsolidace navazujících rozhodnutí do 2. 10. 2026 (v70)

Tato část zachycuje potvrzená rozhodnutí po v69 a opravuje související kapitoly i registry. Nepovyšuje nezodpovězené návrhy na rozhodnutí. Starší auditní popisy jsou datovanou historií; pro současný rozsah platí novější výslovné rozhodnutí.

### FAX šablona, pool a sezonní rozsah

- Chráněná verzovaná FAX testovací šablona se vždy kopíruje do editovatelného Runu. Official Run může existovat, jeho rozpracování není priorita ani release gate.
- FAX testovací pool, konkrétní minimální rozsah a intake prvního týdne: FAX Master §9.1/31.19. Věkové/country rozdělení se kalibruje nad modelem populace roku narození a šesti ratingů.
- Plná World Tour a souhrnné nižší Tours viz FAX Master §14.3. Hlavní referenční scénář o 76 edicích a samostatnou 80ediční regresní zátěž vymezuje D3A v §31.28/31.41.
- Individuální MS a Finals: FAX Master §26.1–26.2. Olympiáda, týmové a juniorské MS první akceptaci neblokují (§31.1).
- Baseline ranking má tři testovací varianty podle 9.1. Volba před spuštěním prvního Weeku 1, poté branch z předstartovního bodu. Finální FAX varianta není vybraná.

### Lab, přenos scénářů a reálné Runy

**[ROZHODNUTO]** Tournament Lab dovoluje konfigurovat i vymyšlený turnaj a nezvyklé kombinace formátů, včetně nižších Tours. „Cokoliv“ znamená otevřený testovací návrh, nikoliv příslib, že již implementovaný engine provede matematicky nemožný či dosud nepodporovaný formát. Diagnostika přesně vysvětlí, proč návrh nemůže fungovat jako normální turnaj Runu. Nevalidní draft může být předmětem testu; nesmí se změnit ve zdánlivě platný autoritativní výsledek.

**[ROZHODNUTO]** Run → Lab kopíruje stav z vybraného historického bodu bez mutace zdroje. Lab → Run vytváří editovatelný návrh po compatibility preview a validaci; samotný laboratorní experiment automaticky nepřepíše soutěžní historii. Scénáře lze uložit, klonovat, importovat/exportovat, opakovat se stejným seedem a kompatibilními verzemi; batch různých seedů nabídne souhrn i otevření konkrétního odlehlého průběhu. Programové/headless ovládání a strojové reporty pro agenty již vyžaduje 31.25, nejde o nově podmíněný doplněk.

### Country data, očekávání a kalibrace

**[ROZHODNUTO]** World/country balíček dodá kopii zemí a parametrů do Runu, kde lze data volně upravovat a země přidávat při zachování validace a historie. Bez živého zdrojového spojení a bez závislosti na Woorld FAX aplikaci; detail 4.1–4.3 a 4.11. Výběr názvu/schématu samostatného Countries Package zůstává otevřený. Poslední návrh konkrétního kolizního UI v chatu nebyl uživatelem zodpovězen a tato aktualizace ho neschvaluje.

**[ROZHODNUTO]** Talent Preview ukazuje očekávání, pravděpodobnosti a variabilitu country/ročníku; skutečný výstup se může lišit a po dokončení ročníku se porovná. Technická materializace, veřejný/Runový vznik při dosažení generačního věku a formální Tour entry jsou oddělené události. Nový Tour Player je do dalšího Official snapshotu NR, potom se zařadí i s nulou bodů.

**[ODLOŽENÁ KALIBRACE]** Počty, potenciálové distribuce, vývojové křivky, věky vstupu, číselné tresty a fairness se dolaďují při testování funkčního enginu. Politiky se mohou lišit po Runech/sezonách a mít explicitní výjimky bez retroaktivního přepočtu. Existující diagnostický Talent Calibration Lab je implementační nástroj; pět technických pásem ani současný interval Potential OVR se nestávají finálním produktovým pravidlem pouze tím, že byly mergnuté.

### Další potvrzené hranice

Entry okna default Main 2 + Qualification 1 week s úpravou u Edition; Best N min 1 a doporučené pásmo 10–18; široká Admin WC s vysvětlením a turnajová AI; PR pro vstup, skutečný ranking pro nasazení; import hráčů; denní schedule bez detailních hodin/kurtů. Skutečné kolizní závazky, travel a automatické disciplinární prověření podle 13.6/20.1 nahrazují povinný plošný Week Tournament Lock. Přesné sankce a kalibrace zůstávají otevřené.

**Stav brány:** v70 navíc uzavírá pouze PAQ-082, 095 a 141. Ostatní dotčené otázky mají výslovně částečný status. Původní identifikátory se nemažou a implementace se nepočítá jako produktová odpověď. Aktuální strojově ověřený počet je 57 resolved, 97 neuzavřených včetně částečných a 3 mimo první pre-alpha, celkem 157. Široké registry 411/88/69 zůstávají historickými počty; nejde o nový odhad procent dokončení.

## 31.27 Konsolidace produktového bloku po v70 (2. 10. 2026)

Aktuální termíny pro první vydání upřesňuje rozhodnutí v89 v 31.41.

**[ROZHODNUTO PRO PRE-ALPHA]** Potvrzené rozšíření první sady: Compare States mezi různými Runy; interaktivní mapa branchí podle 7.9; pokročilý Save vybraných celých logických balíčků; vlastní částečný export; pokračování simulace přes Windows tray; uživatelské watchlisty; samostatný Match Sharpness; rivality. Druhá sada byla potvrzena celá: osobní Admin poznámky; Saved Views; oblíbené a nedávné objekty; neblokující znovu otevřitelný post-simulační souhrn; kompaktní export jedné uložené branche; fyzická velikost Runu/branchí/datových oblastí; základní rekordy; historie jejich držitelů včetně vyrovnání/překonání; ruční dvojicové či skupinové rivality bez falešných H2H; několik alternativních simulací ze stejného uloženého bodu s porovnáním a výslovným zachováním vybrané branche.

Potvrzení scope zachovává existující bezpečné kontrakty kapitol 7/8/17/21/23/24/25: žádné tiché přepisování, slučování divergentních historií, kopírování sportovní minulosti pod nové ID či změna RNG podle plánování. Kompaktní export není plný archiv a musí jasně ukázat svou hranici. U souhrnu, Saved Views, mapy a porovnání se detailní layout, filtry a úrovně doladí při testování. Není požadován celý vzdálený katalog rekordů či finální matematika rivalit; implementace zvolí měřitelný verzovaný provizorní základ.

**[BEZ NOVÉHO ROZHODNUTÍ]** V první sadě nebyly vybrány Match Preparation a turnajová prestiž. Vynechání není zákaz ani zrušení již platného pravidla. Match Preparation podle 11.6/PAQ-153 má dřívější pre-alpha kontrakt, který trvá; přesná turnajová Prestige matematika zůstává podle původního statusu. Výslovně potvrzené Financial Level minimum také nebylo zrušeno odkladem prize money.

Nové režimy AI, vysvětlení, realističnost, persistence a stale-context ochrana jsou v 17.6.1–17.6.2. Hromadné editace/duplikace/turnajové šablony v 25.5.1. Tyto body jsou produktový požadavek, nikoliv tvrzení o dokončeném kódu.

**[K ŘEŠENÍ AŽ NAD FUNKČNÍ IMPLEMENTACÍ]** Přesné úrovně Compare States; číselná realističnost a AI prahy; četnost/kategorie zastavení; úplná UI pole; Reconstruction chování při nenalezeném validním průběhu a potřeba případného vynucujícího režimu. Návrh pokračovat hledání/upravit zadání/vynutit kandidát nebyl schválen. Minimální platná Reconstruction trvá; nemožnost najít kandidáta v omezeném hledání sama neprokazuje matematickou nemožnost. UI musí pravdivě rozlišit nalezený kandidát, neúspěšné hledání a prokázané nevalidní zadání.

**[VÝSLOVNĚ NEPOVINNÉ PRO PRE-ALPHA]** Prize money; přepínač pohledu hráče/Admin; AI decision → Lab export. Jejich odklad nenahrazuje chráněnou historii ani již potvrzené běžné Lab scénáře.

**Pracovní protokol:** nepokládat znovu otázky na již rozhodnuté chování, běžné technické detaily nebo kalibraci odloženou na testy. Konsolidovat návaznosti a ptát se jen na skutečně otevřenou produktovou volbu, která blokuje implementaci. Číslované sady byly explicitní scope potvrzení, nikoliv obecné pravidlo, že vše nevybrané se ruší.

**Aktuální PAQ evidence v71:** 58 resolved, 95 neuzavřených/částečných či k testování a 4 mimo povinný pre-alpha rozsah. Historické počty předchozích verzí se nepřepisují. Technické a kalibrační body nejsou automaticky dalšími otázkami uživateli.

## 31.28 Úplná konsolidace rozhodnutí po v71 (2. 10. 2026, v72)

Tato část konsoliduje celý navazující schválený blok. Novější scope má přednost před starším požadavkem „první verze“, ale neodstraňuje budoucí kontrakty ani historii implementace. Produktové rozhodnutí není důkaz hotového kódu. V72 nepřidává nový audit kapitoly 35; načtený integrační základ pro dokumentační PR je `buuk` `eb8311ae48ee41cdd9eef909f27587b0f8a00de0` po #1107. CURRENT_STATE/ROADMAP mohou obsahovat novější implementační řezy než stará evidence v Masteru.

### AI, náhrady a PR

1. **[ROZHODNUTO]** Hráčská AI obecně zná jen jasně stanovené a v daném čase dostupné informace; ostatní odhaduje. Žádné samostatné nové otázky pro každou veličinu. Vlastní zkušenost a historie smějí odhad/volbu ovlivnit, nikoli dodat znalost budoucnosti. Viz 11.1, PAQ-111.
2. **[ROZHODNUTO PRO PRE-ALPHA]** AI rozhodne, zda zůstane ochotná a dostupná jako LL rezerva. Nedostupnost či odmítnutí vede k dalšímu způsobilému; no-show po potvrzení účasti se řeší běžnou disciplínou. Externí rezervy zůstávají následným zdrojem dle 15.1/15.8.
3. **[ROZHODNUTO PRO PRE-ALPHA – DEFAULT]** LL způsobilost zakládá dokončená porážka v kvalifikaci, nikoliv vyřazení RET, W/O/no-show či DQ. Pořadí používá nejvyšší dosažené Q kolo a skutečný Tournament Ranking Snapshot; PR hráče neposouvá. Jiný Run/sezona může mít explicitní policy. Skupinové srovnání se řídí již rozhodnutým 15.14; zbylé okraje a férovost se testují.
4. **[ROZHODNUTO PRO PRE-ALPHA]** PR pro Injury/Illness řeší engine podle PR policy; jinou závažnou nedobrovolnou překážku může schválit Admin. Bez nutnosti simulovat její vnější příčinu. Dobrovolná pauza/disciplinární zákaz PR nezakládá. Přesná spotřeba a timing zůstávají k dopracování, viz 18.4/PAQ-099.
5. **[POTVRZENO, BEZ NOVÉ DUPLICITNÍ FUNKCE]** Jednorázové „Nechat rozhodnout AI“ u čekající intervence už patří do 17.6.1. AI také může dobrovolně odstoupit kvůli únavě, recovery nebo změně programu; nezaniká účinná deadline/sankční policy. Následky ručního zásahu mohou dál ovlivnit budoucí kariéru podle v71.

### Zdraví, start a kariéra

6. **[ROZHODNUTO PRO PRE-ALPHA]** Trvalé zdravotní následky mohou omezit relevantní schopnosti po zotavení. Recidiva se opírá o typ/závažnost a historii; náchylnost a trvalé omezení jsou samostatné. Pevný vrozený potenciál se nemění. Přesná síla/četnost/trvání se kalibrují; uzdravený akutní záznam a přetrvávající následky se nesmějí významově slít.
7. **[ROZHODNUTO PRO PRE-ALPHA]** Vlastní zkušenost s neúspěšným příliš brzkým návratem ovlivní spolu s osobností a odhadem zdraví ochotu riskovat. Neznamená vždy opatrnější volbu. Číselné váhy zůstávají k testování.
8. **[ROZHODNUTO PRO PRE-ALPHA – ÚZKÁ VÝJIMKA]** Závažné zdravotní následky mohou prospectovi výjimečně zabránit vstupu na Tour (od v87 Přechodu mezi profesionály) a ukončit kariéru ještě před ním. Profil/historie zůstane, nevytvoří se falešný vstup. Od v87 je budoucí přechod automatických prospectů prakticky jistý, nikoliv vynucený; vzácná kariéra bez přechodu se výslovně zaznamená podle 9.2. Minimum 1 000 ne-retired počátečních hráčů zůstává a formální trigger pro novou policy určuje v87.
9. **[ROZHODNUTO – NEPOVINNÁ PŘEDHISTORIE]** Před Weekem 1 se nic povinně nesimuluje. Dřívější zranění/zhojení/následky/riziko lze zadat jako označené předstartovní vstupy. Dříve schválené volitelné rankingové testovací varianty se neruší. Nový editor souhrnné nedoložené kariérní minulosti není pro pre-alpha nutný; žádné falešné odehrané zápasy/H2H/statistiky.
10. **[MIMO PRVNÍ PRE-ALPHA]** Detailní rozhodování o léčbě, operacích a zdravotních postupech. Automatické recovery/následky, load/rest/return AI a explicitní Admin úpravy stavu ano.

### Globální Test Lab

11. **[ROZHODNUTO PRO PRE-ALPHA – PLAYER LAB]** Společný globální Test Lab kromě Match a Tournament modulů obsahuje Player Lab pro vývoj a zdraví bez vybraného Runu. Použije přesně stejné autoritativní modely jako Run, uložené/replayable scénáře, seed a obecné Lab rozhraní pro programové testování. Není druhým zjednodušeným development enginem.
12. **[ROZHODNUTO PRO PRE-ALPHA]** Player Lab porovná několik variant ze stejného počátečního stavu (např. Light/Normal/Heavy), označí změněné vstupy a podporuje opakované vzorky/seedy, individuální historie i agregované výsledky. Stejný seed s jiným modelem není automatická garance stejného výstupu. Přesné úrovně porovnání a layout se doladí až při testování.
13. **[ROZHODNUTO PRO PRE-ALPHA]** Player Lab může plánovat skutečné simulované zápasy proti zadaným soupeřům přes společný Match Engine bez celého turnaje/Runu; současně podporuje čistý trénink/recovery scénář. Volitelně zapne kariérní AI pro Active/Inactive, retirement a comeback podle stejné policy jako Run, nebo ji vypne pro izolovaný test vývoje/zdraví. Vypnutí kariérní AI nesmí být vydáváno za normální autonomní kariéru.
14. **[NEVYŽADOVÁNO]** Nový samostatný Talent Intake Lab: dlouhodobé generace lze testovat v vlastních testovacích Runech. Stávající Talent Preview/Intake, forecast-versus-realized historie a existující kalibrační nástroje se neruší; žádný nový povinný čtvrtý modul se tím nezavádí.
15. **[ROZHODNUTO PRO PRE-ALPHA]** Volitelná diagnostická pauza při podezřelé prudké změně atributů či extrémní sérii vysvětlí trigger a umožní prohlédnout stav/pokračovat. Neopraví výsledek, neprovede automatický reroll a pouhé pozastavení nemění sportovní RNG. Volba metrik a prahů zůstává k testování; navazuje na existující stop policy v 17.6.

### Zadaný svět a vědomé odklady

16. **[ROZHODNUTO PRO PRE-ALPHA]** Šest country ratingů se autonomně nesimuluje; použije se Package/Run konfigurace a historické Admin změny. Úspěšný hráč sám automaticky nezvyšuje rating země. Intake přesto může každý rok vyjít jinak a skutečná síla země se mění podle hráčů.
17. **[ROZHODNUTO PRO PRE-ALPHA]** Populace je zadaná, bez autonomní demografie. Pro chybějící přesný rok se použije nejbližší dostupný se zobrazením původu, nikoliv nula či domyšlený růst. Žádná použitelná hodnota vyžaduje doplnění jen pro dotčenou operaci; deterministické technické tie řešení nesmí zůstat skryté. Viz 5.1.
18. **[ROZHODNUTO PRO PRE-ALPHA]** Kalendář je zadaný/opakovaný přes Series a editovaný Adminem. Automatické zakládání, zánik nebo překategorizace podle úspěchů je pozdější rozsah. Samostatná nová funkce pro nedostatek účastníků se nyní nepřidává; stávající validace a BYE pravidla zůstávají.
19. **[MIMO PRVNÍ PRE-ALPHA]** Přerušení/nedokončení turnaje, odklad/přesun oznámeného turnaje a zrušení oznámeného turnaje před startem. Budoucí mimořádný lifecycle z 13.2/PAQ-080 se zachová. Pro pre-alpha žádné automatické náhodné vnější události ani povinné ruční workflow těchto akcí. Editace dosud nezveřejněného plánu a individuální match RET/W/O/DQ/zdravotní intervaly se neruší.
20. **[MIMO PRVNÍ PRE-ALPHA]** Celý dopingový systém. Běžné entry/no-show/pozdní odhlášení a zápasová disciplína ano; číselné tresty a výjimky se dál ladí podle historicky účinné Run/season policy.

### Akceptace a statusová evidence

21. **[ROZHODNUTO v88 – POVINNÝ TEST PRVNÍ PRE-ALPHY]** Nejméně jeden skutečný automatizovaný akceptační průchod editovatelnou kopií FAX testovací šablony dokončí prvních **25 úplných sezon 2000/01–2024/25**, každou o 61 týdnech. Dokončení zahrnuje uzavření 25. sezony. Celý referenční rozsah **50 sezon 2000/01–2049/50** zůstává předvolbou a rozšířeným ověřením dlouhých Runů. Doplňuje uživatelské průchody FAX, ATP a prázdného Runu uvedené v 31.3. V FAX testu je World Tour plně simulovaná a nižší Tours souhrnné dle v70. Počty edic a hráčů určuje D3A níže. Sledují se přechody, generace, životní cykly, save/load, integrita/velikost historie a dokončení bez ručních oprav. Jde o technickou a funkční akceptaci; detailní realistické četnosti a fairness se kalibrují i na kratších cílených scénářích. Tento požadavek není tvrzení, že test již proběhl, ani nová lhůta či výkonnostní SLA. Dlouhý test patří do release gate, nemusí běžet v každém docs/feature PR.

    **[ROZHODNUTO 30. 12. 2026 – D3A]** Hlavní dlouhodobá reference FAX používá **76 edic World Tour za sezonu (75 + Finals), alespoň 25 celých sezon a nejméně 1 000 počátečních ne-retired hráčů** podle §9.1 a §31.19. Starší 80ediční scénář zůstává samostatnou regresní zátěží. W80 ověřuje nestandardní kalendář o 80 týdnech. Ostatní kvalitativní brány zůstávají v platnosti. [Rozhodnutí D3A](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8228156590)

**Aktuální PAQ evidence v72:** 59 resolved, 94 neuzavřených/částečných či k testování a 4 explicitně vedené jako NOT REQUIRED FOR PRE-ALPHA, celkem 157 unikátních PAQ. Jediné nové úplné uzavření je PAQ-111; PAQ-091/099 se pouze doplňují. PAQ-080 si zachovává historický RESOLVED kontrakt, ale jeho podporu novější rozhodnutí výslovně vyřazuje z povinného prvního vydání. Počty historických vydání se nepřepisují; počet NOT REQUIRED není vyčerpávající katalog všech scope odkladů. Nová zdravotní/Player Lab rozhodnutí uzavírají principy, nikoli matematiku ostatních PAQ.

**Pracovní hranice:** implementovat schválený pre-alpha rozsah, pak empiricky ladit přesné pravděpodobnosti, prahy, fairness, úrovně porovnání a UI. Neopakovat otázky na již rozhodnuté/obecné chování. Neoznačit provizorní implementační konstantu za nové pevné pravidlo ani dokumentační konsolidaci za runtime audit.

## 31.29 Konsolidace schváleného bloku po v72 (3. 10. 2026, v73)

Tato konsolidace zapisuje všechna potvrzení navazující na audit v72. Nezaměňuje produktové rozhodnutí za již implementované chování. Dokumentační branch vychází z `buuk` `6d1965810573578f320fd986403decf686df5574`; nejde o nový runtime audit. Implementační evidenci kapitoly 35 ponechává datovanou a pro novější skutečný stav odkazuje na CURRENT_STATE.md/ROADMAP.md a konkrétní ověření kódu.

### Uzávěrka a odhlášení

**[ROZHODNUTO PRO PRE-ALPHA]** Final Commitment Deadline má default na konci Qualification Entry Window a Admin jej může změnit pro konkrétní Edition. Odhlášení potom zůstává možné; čím pozdější, tím vyšší závažnost a případný trest s ohledem na skutečný dopad. Uznaný dobře odůvodněný důvod může trest zcela prominout. Konkrétní sazby se testují. Dřívější konflikt dvou Main přijetí po hlavní uzávěrce se nezačne posuzovat až po Final Commitment. Skutečná dostupnost/cestování podle 13.6 nahrazují starý plošný week lock.

### Protected Ranking

**[ROZHODNUTO PRO PRE-ALPHA – DEFAULT]** Při Final Commitment se spotřebuje použití, pokud je hráč definitivně přijat právě díky PR; předchozí odhlášení jej nespotřebuje. Přijetí přes PR po deadline spotřebuje použití v okamžiku definitivního přijetí. Pozdní omluvené odhlášení může být bez trestu, ale nevrací automaticky PR použití. Pokud by stačil skutečný ranking, PR se nepoužije. Jedna Edition spotřebuje nejvýše jedno použití včetně Q→Main přechodu.

**[ROZHODNUTO PRO PRE-ALPHA – DEFAULT]** Zhoršení stejného ještě nedoléčeného zranění pokračuje v původním PR Case a neobnoví spotřebovaná použití. Nové nezávislé zranění se posoudí samostatně; nejistou souvislost engine označí k posouzení. Nový případ musí splnit vlastní podmínky, nevzniká automatický nárok jen z nového zdravotního záznamu.

**[ROZHODNUTO PRO PRE-ALPHA – DEFAULT]** Více PR Cases může existovat současně, každý s vlastní hodnotou, expirací, zbytkem použití a policy snapshotem. AI/Admin zvolí pro jednu Edition nejvýše jeden; výhody se nesčítají a spotřeba patří pouze vybranému případu.

**[ROZHODNUTO PRO POZDĚJŠÍ VERZI]** Konkrétní pravidla spotřeby, pokračování a souběhu výše půjdou nastavovat pro každý Run a od určené sezony. První pre-alpha je má jako rozhodnuté defaulty; tato konkrétní konfigurovatelnost se nevyžaduje již v ní. Ostatní dříve schválené možnosti sezonní PR policy a nastavení turnaje zůstávají. Rozběhnutý případ zachová snapshot při svém vzniku a historie tehdy účinná pravidla. Uživatelovo potvrzení „výchozí, později měnitelné“ není odklad samotné funkce ani zrušení dosavadní obecné konfigurace.

### RWC, import a živý zápas

**[ROZHODNUTO PRO PRE-ALPHA]** Turnajová AI navrhne RWC pořadí s důvody, Admin může pořadí upravit. Uvolněné místo získá první tehdy dostupný a způsobilý kandidát v uloženém pořadí; změny jsou explicitní a dohledatelné. Přesné váhy zůstávají k testování, dosavadní implicitní přijetí a RWC priorita trvají.

**[ROZHODNUTO PRO PRE-ALPHA]** Import stejné existující Run identity nabídne nezávislou kopii nebo výslovnou obnovu. Před obnovou vznikne bezpečná záloha celého současného Runu, přehled rozdílů a potvrzení; starý stav zůstane obnovitelný a selhání původní data nepoškodí. Žádné automatické sloučení divergentních historií. Import do další branche není tímto přidán jako povinná třetí možnost.

**[ROZHODNUTO PRO PRE-ALPHA]** Admin v Runu i Match Labu může před další rally změnit úsilí/gameplan. Jednorázová volba platí pro další rally, pak ji AI smí přehodnotit; zámek v kontextu zápasu trvá do odemčení. Auditovaný zásah ovlivňuje budoucnost přes skutečný Match Engine, nikoliv minulý log/Replay ani přímo výsledek. Obecné no-future-leak, stale-context, seed a technické validace trvají.

### Sjednocení a hranice evidence

Staré OQ-026/027 už nemají tvrdit plošný week lock/zákaz dvojího hraní podle čísla weeku. §17.9, pevný souhrn 250 a OQ-068 nesmějí znovu povýšit forcing režim na schválenou pre-alpha funkci; platí odklad v71/PAQ-104/106. §18.4 neponechává LL řazení a právě rozhodnuté PR časování jako zcela otevřené. Aktivní Lab souhrny zahrnují Player Lab; datované historické checkpointy se nepřepisují. Rozhodnutá fakta nejsou znovu otázkami uživateli, ale zbylé zdravotní, numerické, UI a technické okraje nejsou falešně označené za uzavřené.

**PAQ evidence v73:** 157 unikátních položek; 59 resolved, 94 neuzavřených/částečných či k testování a 4 explicitně NOT REQUIRED. Nový blok zpřesňuje PAQ-083/090/099 a dotčené detailní kontrakty, nikoliv kompletní kalibraci nebo celý katalog edge cases; nepřidává neodůvodněné nové úplné uzavření. Historické počty se nepřepisují.

## 31.30 Frontendová konsolidace v75 (10. 10. 2026)

Schválený frontendový základ tvoří jediný tmavý Admin, kontext `Run → Branch → Čas` bez Viewer/Admin, hráči v Packages, globální Home se souhrny a nedávnými Runy, sedm hlavních Runových sekcí a Run Management a skladba Run Home dle 27.17. PAQ-119 je částečně rozhodnuté; PAQ-022 se rozšiřuje o přesné schéma Player Package, nikoliv o jeho údajné dokončení. PAQ-122/123/124/126/144 i další detailní UX a technické otázky zachovávají otevřené části.

Tento blok nemění sportovní engine, historii ani release gate. Žádné další PAQ se nepovyšuje na úplně resolved; dosavadní evidence 157 ID a 59 resolved zůstává. Schválená navigace není důkazem implementace, finálního vizuálního návrhu nebo celé hotové pre-alpha. Historická kapitola 35 se nepřepisuje.

## 31.31 Frontendová konsolidace v76 (11. 10. 2026)

**[ROZHODNUTO PRO PRE-ALPHA]** Jednoduché rozbalení branchí v Runs je oddělené od úplné správy v Run History & Branches. Packages se otevírá jako kategoriální rozcestník s All packages; vícetypový obsah je dohledatelný v každé skutečně obsažené kategorii, ve společném seznamu bez duplicit. Detail má Přehled/Obsah/Kontrola a samostatné použití do konkrétního Runu a branche s výběrem části obsahu a konkrétním diffem `před → po` podle 27.18.

Toto rozhodnutí upřesňuje UX otevřené části PAQ-119, nikoliv celý katalog obrazovek. PAQ-022 a další skutečně otevřená schémata, mapping a technické otázky zůstávají otevřené. Žádné PAQ se tím nově nepočítá jako úplně resolved; zachovává se 157 identit a dosavadní evidence resolved. Rozsah implementace a omezení nových sloučených PR jsou odděleně v 35.33. Úplná pre-alpha ani release gate nejsou deklarovány hotové.
## 31.32 Konsolidace schváleného bloku v77 (11. 10. 2026)

**[ROZHODNUTO PRO PRE-ALPHA]** Platí celý nový kontrakt country-rating resolveru v 5.3, jednotné generování v 9.4, explicitní budoucí Admin vrstva v 9.5 a Players/World frontend v 27.19. Tyto cíle nepředstavují potvrzení dokončeného backendu nebo frontendových formulářů. Již rozhodnuté CSV/XLSX, lock, nezávislé Run kopie, determinismus a historická veřejná znalost se zachovávají.

**[HISTORICKÝ STAV PŘI v77; NAVAZUJE v78]** Při v77 byla odpověď na doplnění zbytku odložena. Pozdější potvrzení v 9.6 uzavřelo explicitní total a současné podmínky pro část stejné skupiny. Další případy, Player Package schema a přesná numerická kalibrace zůstávají otevřené; konkrétní World přehled později schválil v79/27.21. Existující historické počty/ID PAQ se mechanicky nemění a v77 nedeklaruje novou plnou akceptaci nebo vydání.


## 31.33 Konsolidace schváleného bloku v78 (11. 10. 2026)

**[ROZHODNUTO PRO PRE-ALPHA]** Nový navazující blok uzavírá současné podmínky pro část stejné skupiny s jedním započítáním hráče, automatické doplnění při explicitním celkovém počtu se zachováním přesných celodávkových kvót, jednotlivé zámky vlastností/atributů náhledu, přesně uložitelný nedokončený návrh a rozložení samostatné generační stránky. Dočasné jméno je název země + pořadové číslo; před vydáním se může změnit. Detail 9.6 a 27.20.

**[OTEVŘENO]** Libovolné vnořené/překrývající se populační skupiny nad tento konkrétní případ, Player/Hybrid Package schema a přesná kalibrace zůstávají otevřené; Automatic total s dílčími přesnými kvótami nově uzavírá v84/9.9; konkrétní World přehled později schválil v79/27.21. Historické počty/ID PAQ se mechanicky nemění. Implementační audit je oddělený v 35.35; v78 není vydání pre-alpha ani potvrzení plné implementace.


## 31.34 Konsolidace schváleného bloku v79 (11. 10. 2026)

**[ROZHODNUTO PRO PRE-ALPHA]** Generační tabulka má nastavitelné sloupce a indikace manuálních hodnot/zámků; explicitní výběr pro hromadné úpravy s před/po a jedním session Undo; přidání celé dávky nebo konkrétních vybraných hráčů s opětovnou validací závazných podmínek. World dostává stručný přehled, country profil šest záložek včetně Records/Tournaments a sezonně scrollovatelný kalendář. Potvrzeny jsou Run Calendar, šest záložek Edition, tři záložky zápasu, uložený Replay, Simulation konzole a Official Ranking/Finals Race s klikacím rozpisem bodů. Přepínač kvalifikace/hlavní části je jen v Draw/Groups; jinde hlavní část první, kvalifikace níže a tlačítka pro scroll. Detail 9.7 a 27.21.

**[STATUS]** Konkrétní World přehled již není OPEN; libovolné vnořené/překrývající se populační skupiny nad 9.6, Player/Hybrid Package schema a numerická kalibrace zůstávají otevřené. Automatic total s částečnými přesnými kvótami nově uzavírá v84/9.9. Jde o konsolidaci produktu a scoped implementační audit v 35.36, nikoliv release gate, potvrzení plné implementace ani mechanickou změnu historických 157 PAQ ID/počtů.


## 31.35 Konsolidace schváleného bloku v80 (12. 10. 2026)

**[ROZHODNUTO PRO PRE-ALPHA]** Rekordy zemí mají tematické skupiny, postranní detail včetně všech shodných držitelů a rozsah Celá historie / Sezona / Vlastní období. History & Branches má mapu nad Saved Revision tabulkou, oddělené prohlížení/aktivaci a postranní detail verzí; Compare je samostatná read-only stránka A/B. Simulation konzole má postranní nastavení více OR pravidel, jednu pauzu při více shodných důvodech, původní AI volbu a použít/pokračovat či použít/zůstat pozastaveno. Automatické diagnostické odhady AI voleb se mohou průběžně zpřesňovat, ukazují nejistotu, barvu kvality a detail, automaticky končí podle ověřené přesnosti nebo označeného limitu a nesmějí ovlivnit Run/RNG. Historie uchová skutečný tehdejší odhad/volbu a nepovinnou nesimulační poznámku admina. Detail v 27.22, vazba na 17.6.1–17.6.2.

**[STATUS]** Kalibrace a statistická architektura odhadů, přesné formule/rozšířený katalog rekordů a již odložené úrovně Compare se neuzavírají. Výchozí katalog a rozšíření rekordového UX nově konkretizuje v84/21.3.1/27.24. Přeskočené zobrazení více čekajících rozhodnutí není schválené; simultaneita zůstává invariantem. Scoped audit PR #1385–1414 v 35.37 neprohlašuje pre-alpha release, úplnou regresi, celou sezonu/50 sezon ani realističnost. Zachovává všech 157 historických PAQ ID a nepřepočítává jejich registry.


## 31.36 Konsolidace schváleného bloku v81 (14. 10. 2026)

**[ROZHODNUTO PRO PRE-ALPHA]** §27.23 přidává stručnou konzoli a podrobný průběh, neblokující prohlížení s globálním panelem, bezpečnou pauzu/změnu cíle/ukončení, časové/relativní/událostní cíle, souhrn, sledování a propojené stop rules, Runové předvolby, nejvýše jednu běžící autoritativní Run simulaci, znovupřipojení k běžícímu lokálnímu enginu, detail zápasu a historické porovnání hráčů, Admin poznámky a podklady k prověření zápasů/AI voleb. Implementace a akceptace jsou samostatná osa; nové rozhodnutí neznamená hotový kód. Při prověřování chráněných GitHub balíčků/Official zdrojů se pracuje na kopii, pokud uživatel výslovně neschválil konkrétní zásah a jeho rizika.

**[AKCEPTAČNÍ CÍL]** Ověřit pause/resume/change-target/stop bez druhého losování nebo částečných autoritativních výsledků; bezpečné čtení za běhu, kontext Run/Branch při navigaci a pravidla souběhu; návrat po zavření karty bez duplicitní úlohy a bez automatického startu po restartu procesu; scope sledování/stop rules/předvoleb, deduplikaci událostí; zachování filtrů v detailu; předzápasový snapshot bez current fallback; poznámky mimo herní AI a explicitní export; izolaci diagnostických podkladů od zdrojového Runu. Vše v CS/EN a bez implicitního Save. Rozsah konkrétního PR ověřovat cíleně podle test policy, úplnou pre-alpha bránu při vydání.

**[NEUZAVŘENO]** Nový A/B Lab layout nebyl potvrzen; skipped queue, matematika AI odhadů, realističnost a úrovně porovnání zůstávají v předchozím stavu. Nepřepisují se historické PAQ počty ani se neuzavírají implementací.

## 31.37 Konsolidace kalendáře a rozsahu v82 (15. 10. 2026)

**[ROZHODNUTO PRO PRE-ALPHA]** Vlastní pevný počet týdnů W v roce i sezoně; Earth 52 / FAX 61 jako výchozí hodnoty; nastavitelný posun a počáteční rok; konec zadaný poslední sezonou nebo počtem s náhledem; uzamčení kalendáře po spuštění prvního týdne; jen prodlužování rozehraného Runu, společné pro branche a bez automatické simulace/předgenerování/změny cílů; roční základ věku/vývoje a defaultní platnosti bodů; explicitní konflikty importu; Admin sezona hlavní + Year doplňkově. Podrobnosti v 3.2 a 6.1/6.9–6.12. Rozhodnutí nahrazuje starší univerzální 50 × 61, nikoliv historickou evidenci.

**[AKCEPTAČNÍ CÍL]** Doložit FAX i Earth a další platný nestandardní W, offset 1 i sezony přes nový rok, hraniční narozeniny/věk, round-trip převody a boundary validaci, rankingovou expiraci po W týdnech a nezměněné explicitně týdenní lhůty; chybějící versus vadná legacy metadata; Save/reopen/restore/replay bez přepisu; prodloužení i Completed Runu napříč branchimi bez duplikace uzávěrky/developmentu či startu terminálních úloh; konfliktní import bez skrytého posunu. Nevyřešené části musí být jasně označené a nesmějí být prezentované jako funkční přepínač.

**[UPŘESNĚNO v88 — RELEASE TEST]** Pro první pre-alphu platí průchod prvními **25 úplnými FAX sezonami 2000/01–2024/25** podle 31.28. Předvolba **50 sezon 2000/01–2049/50** zůstává konkrétní konfigurací pro rozšířené ověření. Obecný horizont Runu se nadále řídí jeho vlastním nastavením a pravidly prodloužení. Earth a nový kalendář vyžadují vlastní cílené integrační důkazy; řídký třízápasový průchod přes prázdné týdny není plná World Tour sezona, 1 000 hráčů / 76 Editions dle D3A, kalibrace ani release. Přesné křivky a detailní trénink/deload zůstávají k testování/později; 157 PAQ ID a jejich historický počet se nepřepisují.

## 31.38 Příprava a připravenost Runu — rozhodnutí v83 (16. 10. 2026)

**[ROZHODNUTO PRO PRE-ALPHA]** Vytvoření prázdného Runu vyžaduje pouze unikátní zobrazovaný název dle dosavadního kontraktu. Po vytvoření lze nepovinně otevřít `Připravit svět`. Jde o navigační pomoc využívající existující přidání balíčků, generování/import hráčů a konfiguraci světa, nikoliv druhý generátor nebo náhradu Match/Tournament Test Lab. Nezavádí nové typy Runu ani povinnost připravit vše pro nesouvisející operaci.

**[ROZHODNUTO]** Přípravu lze opustit a později navázat. Postup vychází ze skutečného obsahu zvoleného Runu/branche; pozná i práci provedenou mimo průvodce. Kroky odlišují uložený obsah a neuložené změny a respektují stávající manual Save/recovery. Nezávislé označení kroku za „hotovo“ nesmí nahrazovat validaci skutečných podkladů.

**[ROZHODNUTO]** Potřebné kroky a blokace se vyhodnocují podle konkrétní operace. Samostatné experimenty zajišťují již rozhodnuté Laby bez nutnosti Runu. Průvodce nepřidává paralelní „zápasový Run“ nebo „turnajový Run“. Chybějící obsah lze doplnit vhodnou existující akcí; u hráčů například generováním, importem nebo přidáním z balíčku. Před přidáním je přehled konkrétních změn a dopadů; žádná skrytá aktivace ani implicitní Save.

**[ROZHODNUTO]** Po zahájení simulace zůstává dostupný přehled `Připravenost Runu`. Každá položka vysvětlí, co chybí a kterou konkrétní operaci to blokuje, a nabídne odkaz k nápravě. Chybějící nesouvisející data neblokují celý svět. Na Home je stručná sbalitelná karta s doporučeným dalším krokem a rozkliknutelnými podrobnostmi. Zelené „Připraveno“ vždy náleží vyhodnocenému rozsahu operací, nikoliv obecné garanci dokončeného enginu či realismu. Technicky nepodporovaná funkce se odliší od obsahu, který Admin může doplnit.

**[ROZHODNUTO]** Vybraný připravený obsah Runu lze uložit jako vlastní Package přes stávající systém (3. kapitola). Náhled dovolí zvolit zahrnuté typy/části a ukáže jejich obsah a vazby; nevzniká živé propojení s původním Runem. Hráčská část může zachytit konkrétní hráče ve stavu k vybranému okamžiku. Přenos celé rozehrané časové osy s historií používá Branch/revision mechanismy, není tiše zaměněn za obsahový balíček. Konfliktní kalendáře, stabilní Package identity/provenance i chráněné zdroje řeší existující pravidla. Ukládání alternativního generačního receptu a jeho použití pro budoucí intake zůstává neuzavřené dle 9.8.

**[ZACHOVÁNO]** Country diagnostika a Expected vs Generated z 5.3/9.2 zůstává. Nový předstartovní model a reálné časové náklady vyžadují měření; tento checkpoint nestanovuje nový výkonnostní limit, počet náhodných pokusů nebo číselnou křivku realismu. Neuzavírá jiné otevřené PAQ ani release brány.

## 31.39 Konsolidace rozhodnutí v84 (17. 10. 2026)

**[ROZHODNUTO PRO PRE-ALPHA]** Novější kontrakt 9.9 uzavírá Automatic celkový počet s dílčími přesnými kvótami: mění se dotčená část, součet může vzrůst/poklesnout a ostatní konkrétní hráči se zachovávají. Pevný součet/zámky/závislosti se řeší výslovně. Diagnostika rozlišuje vynucené odchylky a další neobvyklosti, neprohlašuje modelový základ za empirickou pravdu a nevymýšlí příčiny nebo národní retirement pravidlo. Zastavený částečný výsledek nesplňuje nedosaženou přesnou kvótu.

**[ROZHODNUTO PRO PRE-ALPHA]** 21.3.1/27.24 potvrzují rozšiřitelný základ světových/zemských/turnajových rekordů, skutečné pokrytí historie, držitele a historii jejich vyrovnání/překonávání, žebříčky, společná období, kombinovatelné filtry a pojmenované Saved Views s pevným/průběžným obdobím. Část tohoto kontraktu byla rozhodnutá již v71/v80 a zde se sjednocuje, nikoli znovu vydává za nové uzavření.

**[STATUS]** Zachovává se všech 157 PAQ identit a jejich dosavadní číselná evidence; nové dílčí dohody nejsou kompletním uzavřením širokých kalibračních/technických položek. Podmíněný solver, přesné odchylky/pravděpodobnosti, retirement/vývoj, budoucí intake inheritance, úplný katalog metrik a detailní UX mají dosavadní otevřené/odložené hranice. Implementační audit 35.41 je oddělený; nezavádí nové produktové sportovní pravidlo ani neprohlašuje vydání pre-alpha.

## 31.40 Konsolidace rozhodnutí v85 (17. 10. 2026)

Aktuální rozsah kariérních a sezonních přehledů pro první vydání určuje 31.41.

**[ROZHODNUTO PRO PRE-ALPHA]** Osobní milníky, společná kariérní časová osa a souhrn po retirementu podle 21.5. U neúplné historie se uvádí skutečné pokrytí/první evidovaná událost. Běžné osobní notifikace se týkají sledovaných hráčů; sledování země vybírá společné úspěchy, automaticky domácí špičku a mimořádné individuální události ostatních. Související upozornění se seskupují, historické jednotlivé milníky se neztrácejí (25.6.1).

**[ROZHODNUTO PRO PRE-ALPHA]** Sezonní souhrn podle 27.25 má stručný hlavní přehled včetně zjednodušeného porovnání zemí; podrobnosti a kompletní tabulky jsou v detailu. Podporuje porovnání s předchozí či jinou evidovanou sezonou a vzniká i při dlouhé simulaci bez vlastní automatické pauzy. Nezavádí jednotný koeficient úspěšnosti zemí, fiktivní historii nebo druhou autoritu pro stop rules.

**[STATUS]** Přesné prahy, kriteriální formule, katalogy a layout se doladí při testování. Základní potvrzené chování se znovu nerozhoduje po jednotlivých filtrech. Zachovává se všech 157 PAQ identit a historické registry; tato dílčí konsolidace neprohlašuje kompletní vyřešení širokých technických/kalibračních položek. Implementace/audit jsou výhradně v 35.42 a navazující evidenci.

## 31.41 Rozsah první hratelné pre-alphy — rozhodnutí v89 a upřesnění ATP ve v90

**[ROZHODNUTO PRO PRVNÍ PRE-ALPHA]** Tato část určuje požadavky na první vydání v dotčených oblastech. Aktualizuje termíny dříve potvrzených funkcí v 31.25–31.28 a 31.39–31.40. Odložené funkce zůstávají součástí cílového produktu a existující implementace se může zachovat.

### Aktivní generace enginu

**[ROZHODNUTO 15.–16. 12. 2026]** Generation II je jediná aktivně podporovaná runtime generace; nové kariéry se zakládají přímo v Gen II. Gen I se vyřazuje z aktivního vývoje při zachování společných kontraktů a dohledatelnosti historického zdroje. Obecná migrace všech starých Gen I kariér není požadavkem první pre-alphy. Toto nezrušilo závazky integrity, obnovy a neměnnosti uložené historie podporovaných kariér. Stav konkrétního odstranění legacy nebo migrace je implementační evidence, nikoliv toto rozhodnutí. Viz [#2243](https://github.com/Jasmetk0/squash-tour-beta/issues/2243) a [upřesnění](https://github.com/Jasmetk0/squash-tour-beta/issues/2243#issuecomment-7786954197).

### Hratelné průchody

- **[ROZHODNUTO 16. 12. 2026 – ATP RELEASE SCOPE]** První pre-alpha musí zahrnovat kompletně funkční ATP simulaci sezon 2000–2026 (27 W52 sezon, ATP Tour a Grand Slamy podle §4.12); všechna simulovaná utkání jsou squashová. [Výslovné rozhodnutí Radima](https://github.com/Jasmetk0/squash-tour-beta/issues/2243#issuecomment-7787556011) rozšiřuje předchozí dvousezonový release rozsah, nikoliv dlouhodobý historický rozsah §4.12. Jeden nepřerušený 27sezonový běh je doporučený způsob technického ověření, nikoliv nově schválená samostatná akceptační brána.
- **ATP, Earth s 52 týdny [upřesněno v90 – dílčí akceptační průchod].** V běžném průchodu v Adminu založit Run a při jeho vytváření vybrat a importovat kompatibilní ATP Tour i Grand Slam balíčky podle 4.12. Zvolit dva po sobě jdoucí doložené ročníky, ve kterých se konaly všechny čtyři Grand Slamy. V jednom Runu podle jejich skutečných dat odehrát dvě celé sezony včetně všech čtyř Grand Slamů v každé sezoně, uzavřít oba ročníky a otevřít Week 1 třetí sezony. U všech osmi Grand Slam Editions ověřit přihlášky, kvalifikaci, hlavní los, skutečně odehrané squashové zápasy, publikaci bodů a historii. Po prvním přechodu provést explicitní Save, zavřít aplikaci, znovu ji spustit a pokračovat. Ověřit návaznost kalendáře, turnajů, rankingu a kariérní historie i zobrazení obou dokončených sezon. Příprava musí projít uživatelskou cestou s balíčky.
- **ATP Earth, doplňkový dlouhodobý referenční kandidát podle D3A.** Scénář zahrnuje 27 historických sezon 2000–2026 v kalendáři W52. Je podmíněn schválením historických šablon podle §4.12, vyřešením práv pro zamýšlené použití a dostupností kompletního balíčku ATP Tour a Grand Slamů. Syntetický průchod dokládá technickou cestu. Historická akceptace vyžaduje skutečná historická data a příslušné důkazy. Dosavadní rozsah vydání a dílčí dvousezonní průchod platí dál. [Rozhodnutí D3A](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8228156590)
- **FAX, referenčních 61 týdnů.** Kopie verzované FAX šablony v Adminu zvládne celou sezonu, Save/reopen a Season Transition. D3A stanoví nejméně 25 celých sezon, 76 edic za sezonu (75 + Finals) a nejméně 1 000 počátečních hráčů podle §31.28. Starší 80ediční průchod je samostatná regresní zátěž. Prodloužené ověření může využít celý 50sezonní rozsah. [FAX Master §14.4](FAX_MASTER_VISION.md#144-referenční-sezona-76-editions--v03-18-12-2026)
- **Prázdný Run.** V Adminu přidat dva hráče, bezpečně odsimulovat samostatný zápas bez kalendáře a ověřit uložení. Trvá determinismus, izolace Runu a branche, obnova uložených stavů, neměnnost historie a skutečná účinnost manuálního Save podle kapitol 7, 8 a 31.

### Externí vydání — nezávislá compliance brána

**[ROZHODNUTO 29. 11. 2026]** Každé externí vydání (včetně bezplatné ukázky či externího testování) vyžaduje samostatný scope-specific GO/NO-GO pro konkrétní artefakt, obsah, distribuční kanály a zamýšlené trhy. Technický lead udržuje registr rizik a povinností od vývoje; před distribucí se posoudí práva k obsahu a datům, licence, soukromí, bezpečnost, platformní, obchodní a ostatní relevantní požadavky. Blokery se vyřeší nebo se dotčený obsah vyloučí; podle potřeby kvalifikované posouzení a výslovný souhlas vlastníka. Souhlas nezastupuje splnění právních požadavků. Interní sportovní akceptace tím není nahrazena. Prováděcí kontrolní seznam a evidence: [PRODUCT_RELEASE_COMPLIANCE_GATE.md](docs/PRODUCT_RELEASE_COMPLIANCE_GATE.md).

### Rozsah rozhraní a práce s daty

| První pre-alpha | Další verze |
| --- | --- |
| Seznam branchí, bezpečné přepnutí, vytvoření větve z uloženého bodu a ruční spuštění alternativní simulace v té větvi. | Interaktivní mapa branchí, Compare States mezi různými Runy a hromadné varianty alternativních budoucností s porovnáním. |
| Běžný explicitní Save, obnova, import Packages a export Runu ve všech třech rozsazích 24.1: úplný archiv, vlastní výběr dat a kompaktní snapshot vybrané uložené branche. | Pokročilý výběrový Save jednotlivých logických částí Working Draftu. |
| Viditelný postup delší simulace v otevřené aplikaci a možnost ji bezpečně zastavit. | Pokračování a ovládání simulace přes Windows tray. |
| Běžné vyhledávání a filtry, základní profil hráče s výsledky a historií rankingu. | Pojmenované Saved Views, osobní Admin poznámky, pokročilá správa oblíbených, chytré watchlisty, sledování zemí a seskupované notifikace. |
| Opakovatelné testovací scénáře nad stejnými autoritativními modely jako Run, spustitelné programově nebo z příkazové řádky. Samostatný zápas přímo v Adminu. | Plná uživatelská rozhraní Match, Tournament a Player Lab a uživatelský přenos scénářů mezi Labem a Runem. |
| Základní rekordy ze skutečných výsledků, kariérní časová osa ze skutečných zápasů, titulů, rankingů a kariérních událostí, archiv sezon s výsledky, vítězi a konečným rankingem. Zobrazení přizná neúplné pokrytí historie. | Pokročilé rekordové přehledy a historie držitelů, rivality, detailní milníky, automatické souhrny po retirementu, srovnávání sezon a detailní statistiky nebo srovnání zemí. |

**[ROZHODNUTO – EXPORT DAT]** Akceptace exportu ověří správný výběr uložených dat ve všech třech rozsazích, zachování povinných závislostí a nezávislou obnovu z úplného archivu. Pro vlastní export a kompaktní snapshot platí přesné hranice obsahu a validace z kap. 24. Export pracuje s uloženými daty, chrání zdrojový Run a dodržuje pravidla Working Draftu z 24.1.

### Výkon a velikost testů

- **[DOHODNUTO PRO MĚŘENÍ]** Navržená první lokální reference pro slabší stroj je Windows, čtyři CPU jádra, 8 GB RAM a SSD. Zapsat přesný hardware a konfiguraci, počet hráčů a turnajů, čas běžného týdne, Save a prvního otevření po restartu, špičku RAM a velikost uložených dat. Porovnat začátek a pozdější část dlouhého Runu při srovnatelné herní zátěži, aby bylo vidět, kolik práce přidává samotná historie. Z prvního opakovatelného měření se odvodí konkrétní prahy pro vydání. Naměřená čísla a prahy se vedou odděleně.
- **[ROZHODNUTO – ÚČEL TESTŮ]** Menší platný 30týdenní scénář má rychle projít skutečnou simulaci, Save/restart a přechod do druhé sezony. W52 ověřuje skutečný ATP průchod, W61 referenční FAX a W80 nestandardní dlouhý kalendář. Dlouhodobý test 25 sezon FAX patří před vydání. Zůstává plná regrese, pokrytí kalendáře a prodloužení Runu podle 31.37 a ověření obnovy a historické integrity.

# 32. Procentuální audit stavu specifikace

Historický audit v90 není aktuální měření připravenosti ani množství hotového kódu. Odhady se týkají zmapovaného rozsahu rozhodování a neznámého rozsahu budoucího produktu, nikoliv mechanicky vypočteného procenta implementace. Rozhodující jsou konkrétní požadavky a akceptační průchody §31. Celá metodika, původní procenta, otevřené oblasti a historické souhrny jsou zachované v [archivu v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6435-L6589). K aktuálním otázkám použij §30–31.

## 32.1 Metodika

Historické procentní odhady rozhodnutosti ani počty PR, testů a zápasů neměří dokončenost kódu. Rozhodují doložené funkční mezery a akceptace podle aktuálního §31.3 a §31.41; způsob prokazování implementace viz §35.1. Starší formulace stamina modelu v40 je nahrazena v43 (§11.4–11.5).

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6437-L6495).

## 32.2 Odhad podle oblastí

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6496-L6512).

## 32.3 Historický stav zmapovaného rozsahu (v65)

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6513-L6531).

## 32.4 Poctivější odhad celého budoucího enginu

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6532-L6552).

## 32.5 Co tvoří známou část dosud neprojednaných témat

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6553-L6569).

## 32.6 Odhad počtu zbývajících rozhodovacích otázek

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6570-L6589).

---

# 33. Zásady pro další rozhodování

1. Vždy rozlišovat pevné rozhodnutí, prozatímní směr a otevřenou otázku.
2. Když je odpověď „asi“, nesmí být bod označen jako pevně rozhodnutý.
3. Když se otázka přeskočí, zůstane v otevřeném seznamu a nevymyslí se za uživatele.
4. Nejprve rozhodovat malé srozumitelné části systému; složité oblasti rozdělit později.
5. Ptát se hlavně na to, jak celý systém funguje, ne zahlcovat dialog jednotlivými okrajovými situacemi.
6. Nové náhodné nápady lze kdykoliv přidat a následně zařadit do správné kapitoly.
7. Tento dokument průběžně aktualizovat, aby dlouhý chat nebyl jediným nositelem rozhodnutí.
8. Informace z jiných chatů vždy označit pouze jako návrh, starší podklad nebo otevřený bod, dokud není potvrzena v tomto konkrétním chatu.
9. Každé nové pravidlo nebo rozhodovací otázku doprovodit krátkým konkrétním příkladem, aby byl zamýšlený význam jednoznačný.
10. Při dialogu vybírat vždy jen jednu dosud nezodpovězenou otázku, přednostně `[PA0][PRODUCT]`, a před položením ověřit její stav v detailní kapitole, registru `OQ` i backlogu `PAQ`.
11. Odpověď na `PAQ` se nesmí automaticky zapsat do Masteru po každé zprávě; rozhodnutí se shromažďují a dokument se aktualizuje až na výslovný pokyn uživatele.
12. `TECH` otázky může implementace později rozhodnout autonomně, ale nesmí tím změnit produktové pravidlo. Příklad: může zvolit formát interního checksumu, nikoliv sama určit sportovní bodovou tabulku.
13. `CALIBRATION` otázka je pro pre-alpha uzavřená teprve tehdy, když má výchozí hodnoty, reprodukovatelný test a možnost pozdějšího ladění. Příklad: první stamina křivka nemusí být finální, ale musí mít verzi a měřitelný očekávaný efekt.
14. Při výslovné aktualizaci Masteru aktualizovat ověřený implementační stav v existujícím `CURRENT_STATE.md` a podle potřeby jeho odkazované evidenci. Historický registr v90 §35 zůstává neměnný a v Masteru má odkazy. Zapisuje se pouze přesně doložený scope, cílová branch, PR/commit, ověření a známá omezení; neověřená domněnka se nevydává za stav celého repozitáře.
15. Implementační evidence nesmí měnit status produktového pravidla. Pokud kód použije dosud nerozhodnutý viditelný default, Master jej označí jako implementační default nebo otevřenou otázku, nikoliv jako `[ROZHODNUTO]`.
16. Od verze 53 je tento Master úplným pokračovacím podkladem také pro práci navazující po PR #672; verze 54 tuto hranici posouvá za PR #673, verze 55 za PR #674, verze 61 za PR #675 a verze 62 za PR #676. Starší chaty a share odkazy jsou pouze auditní provenance; k běžnému pokračování se nemají znovu vyžadovat. Aktuální implementační hranice se čtou z `CURRENT_STATE.md` a ověřeného Git stromu, pracovní režim z §36. §35 je historický index; není-li aktuální další kódový kandidát výslovně určený, nesmí se z historie domýšlet.

---

# 34. Definice produktu jednou větou

Aktuální univerzální rozsah produktu je v §1. Původní formulace fiktivního světa FAX je historicky zachována ve [FAX Masteru](FAX_MASTER_VISION.md), §34; nezakládá univerzální délku Runu.

---

# 35. Ověřený stav implementace

## 35.1 Význam a autorita registru

Historické produktové závazky z checkpointů se čtou v jejich normativním umístění: priorita funkční pre-alphy před hlubokou kalibrací a realismem (§31.1 a §36.3), rozhodnutý základ tempo/conduct včetně PAQ-071 (§17.8.3), rozhodovací a review workflow (§33 a §36). Samotná implementační evidence status otevřených otázek nemění.

Tato kapitola je evidenční vrstva, nikoliv další registr produktových rozhodnutí. Datované checkpointy původního v90 jsou zachovány beze změny v [archivní kopii](SQUASH_ENGINE_MASTER_V90_ORIGINAL.md) a v [neměnném původním Git stromu](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6617-L7263). Jejich údaje se nevydávají za aktuální implementační HEAD. Pro aktuální stav použij [CURRENT_STATE.md](CURRENT_STATE.md), [ROADMAP.md](ROADMAP.md) a ověřené příslušné commity/PR a testy; samotný záznam o kandidátovi není merge.

Za implementované se považuje pouze přesně vymezené chování, které je:

1. sloučené do uvedené cílové branche,
2. dohledatelné konkrétním PR a Git stromem,
3. ověřené relevantními testy nebo přímou kontrolou kontraktu,
4. zapsané včetně známých hranic a technického dluhu.

Lokální commit, otevřený PR, návrh dalšího řezu ani samotná existence podobně pojmenovaného legacy kódu nestačí. Implementační default nevytváří produktový canon; absence záznamu neznamená neexistenci implementace. Historické IMP zachovávají tehdejší scope, status a provenance. Níže zůstávají všechny původní identifikátory a názvy; plné texty se načítají pouze při cíleném auditu.

## 35.2 IMP-001 – kanonický prázdný kořen Runu

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6632-L6650).

## 35.3 IMP-002 – počáteční Saved Revision a čistý Working Draft

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6651-L6668).

## 35.4 IMP-003 – běžná branch z libovolné Saved Revision

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6669-L6688).

## 35.5 IMP-004 – první skutečný Working Draft → Save cyklus

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6689-L6707).

## 35.6 IMP-005 – validovaná read-only Saved Revision History

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6708-L6724).

## 35.7 IMP-006 – bezpečné obnovení Saved Revision a první Admin historie

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6725-L6744).

## 35.8 IMP-007 – validovaná read-only Saved Revision recovery activity

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6745-L6760).

## 35.9 IMP-008 – Effective Match Format Snapshot

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6761-L6771).

## 35.10 IMP-009 – neměnný Match Input Snapshot

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6772-L6781).

## 35.11 IMP-010 – autoritativní Rally Log a uložený Replay

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6782-L6793).

## 35.12 IMP-011 – autoritativní časová osa zápasu

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6794-L6806).

## 35.13 IMP-012 – dynamická fyzická stamina a její historie

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6807-L6817).

## 35.14 IMP-013 – kauzální vliv stamina na výkon rally

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6818-L6829).

## 35.15 IMP-014 – individuální úsilí a asymetrický workload

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6830-L6841).

## 35.16 IMP-015 – jeden kauzální skrytý průběh rally

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6842-L6854).

## 35.17 IMP-016 – Active Gameplan V1

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6855-L6869).

## 35.18 IMP-017 – Rally Rules Resolver V1, Yes Let a objektivní přerušení

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6870-L6889).

## 35.19 Současná schémata a historická kompatibilita

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6890-L6912).

## 35.20 Mapa hotového základu a zbývajících pre-alpha mezer

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6913-L6933).

## 35.21 Stav ověření a technický dluh po PR #686

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6934-L6947).

## 35.22 Historická hranice v63 a pokračovací režim

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6948-L6961).

## 35.23 IMP-018 – oprava bodových stages a turnajová integrace

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6962-L6972).

## 35.24 IMP-019 – čistý výpočet Official Rankingu V1

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6973-L6990).

## 35.25 IMP-020 – reprodukovatelný audit 3 000 zápasů

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L6991-L7017).

## 35.26 IMP-021 – diagnostika tempa a zakončení V2

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L7018-L7034).

## 35.27 Aktuální pre-alpha priorita a doporučené navázání

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L7035-L7053).

## 35.28 Auditní uzávěrka v64 a GitHub handoff

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L7054-L7065).

## 35.29 Synchronizovaný stav po #720

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L7066-L7082).

## 35.30 Audit driftu a ověření v65

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L7083-L7091).

## 35.31 Cesta k pre-alpha a první navazující řez

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L7092-L7099).

## 35.32 Checkpoint v70 — audit po PR #1093

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L7100-L7109).

## 35.33 Frontendový checkpoint v76 — audit po PR #1358 (11. 10. 2026)

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L7110-L7124).

## 35.34 Frontendový audit v77 — PR #1360–1365 (11. 10. 2026)

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L7125-L7135).

## 35.35 Frontendový checkpoint v78 — PR #1367–1374 (11. 10. 2026)

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L7136-L7151).

## 35.36 Frontendový checkpoint v79 — PR #1376–1383 (11. 10. 2026)

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L7152-L7169).

## 35.37 Integrační a frontendový audit v80 — po #1414 (12. 10. 2026)

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L7170-L7192).

## 35.38 Integrační audit v81 — po #1453 (14. 10. 2026)

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L7193-L7206).

## 35.39 Integrační audit v82 — po #1488 (15. 10. 2026)

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L7207-L7218).

## 35.40 Integrační audit v83 — po #1506 (16. 10. 2026)

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L7219-L7229).

## 35.41 Integrační audit v84 — po #1519 (17. 10. 2026)

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L7230-L7240).

## 35.42 Integrační audit a opravy v85 — po #1525 (17. 10. 2026)

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L7241-L7252).

## 35.43 Kontrola Claude kandidátů a předání v87 — 12. 11. 2026

[Úplný historický záznam v90](https://github.com/Jasmetk0/squash-tour-beta/blob/c0adda32e6f395b9d2a374657316fba438ca16db/SQUASH_ENGINE_MASTER_VISION.md#L7253-L7263).

---

# 36. AI-Assisted Development / Development Operating Model

**[ROZHODNUTO – PRACOVNÍ PROTOKOL, 12. 9. 2026]** Tato kapitola nahrazuje dřívější organizační instrukce, pokud jsou s ní v rozporu; nemění sportovní pravidla.

## 36.1 Role a autorita

- Uživatel je product owner / game designer: rozhoduje produktová pravidla, skutečné otevřené chování a schvaluje merge PR. Nemusí určovat architekturu, pořadí souborů, databázové změny nebo testovací strategii.
- Řídicí konverzace ChatGPT je technical lead: ověřuje GitHub, udržuje kontext, hodnotí závislosti, navrhuje nejlepší další řez, aktualizuje Master, přímo implementuje dostupnými nástroji a koordinuje review. Při odůvodněném předání připraví zadání pro Codex. Historické označení Work pojmenovává tuto roli, nikoli nově nutný režim.
- Codex je dostupné implementační prostředí pro repository, kód, debugging, migrace, testy, build, integrační ověření, review a PR; novější úsporný výchozí postup je v 36.8. ChatGPT a Codex nemají duplicitně implementovat stejný úkol. Při nedostupnosti nástroje agent pravdivě popíše hranici a dodá předatelné zadání; nesmí předstírat spuštění Codexu.
- GitHub a aktuální kód/testy jsou zdrojem pravdy o implementaci. Po schválení a integraci migrace oba Mastery podle své vymezené působnosti tvoří produktový canon a přenosnou handoff paměť; statusové značky zůstávají oddělené od implementace.
- Pořadí autority: novější explicitní uživatelské rozhodnutí → příslušný canonical Master podle úvodního pravidla přednosti → podřízená constitution → relevantní specifikace; stará dokumentace/kód jsou pouze historie či evidence. Technický a dokumentační drift agent opravuje sám. Nové sportovní pravidlo ani OPEN matematiku nesmí odvodit z existujícího defaultu.

## 36.2 Jednoduchá trvalá paměť

Po schválení a integraci migrace repo obsahuje `SQUASH_ENGINE_MASTER_VISION.md` a `FAX_MASTER_VISION.md`, krátký `CURRENT_STATE.md` s auditovaným commitem a hlavními hranicemi, `ROADMAP.md` jako cestu k pre-alpha a `AGENTS.md` jako navigaci a engineering invarianty. Constitution zůstává podřízený zachovaný technický souhrn; nepřidává se další paralelní registr. Historii změn uchovává Git a jednorázová neměnná kopie v90, která není třetím canonem. Verze v exportu označuje kopii příslušného canonical dokumentu, nikoliv konkurenční zdroj pravdy.

Při řešení úkolu nejprve načíst úvodní pravidla autority, relevantní kapitoly a související registry/odkazy; celý Master načítat při průřezovém dopadu, nejasnosti nebo auditu. Po aktualizaci příslušného Masteru se uživateli vždy vrací celý aktualizovaný soubor pro budoucí chaty. Neplní se detaily každého PR; změny se konsolidují po významném bloku, integračním checkpointu nebo na žádost. PR aktualizuje krátký implementační stav, když mění jeho hranice. Neoznačuje vlastní otevřený PR jako již sloučený.

## 36.3 Výběr práce a autonomní rozhodování

Po „mergnuto“, „pokračuj“ nebo „dodělej“ ověřit nový `buuk`, poslední merge, rozpracované změny a relevantní kód/testy. Porovnat s pre-alpha, identifikovat blocker a závislosti, vybrat **jeden coherent vertical slice na PR** s ověřitelným koncem. Preferovat propojený tok, odblokování více systémů a odstranění rizikového architektonického dluhu před prohlubováním izolované komponenty. Nepracovat slepě podle starého TODO.

Technické, reverzibilní a architektonicky kompatibilní volby řeší agent. Skutečný nerozhodnutý produktový konflikt předloží stručně s možnostmi a jedním doporučením. Stávající pravidla ani UX s podstatně různými legitimními výsledky svévolně nepředefinuje. Nejprve funkční pre-alpha; hluboký realism tuning, velký visual polish a sekundární systémy až následně, pokud nejsou nezbytné pro správnost.

## 36.4 Codex zadání, Definition of Done a review

Zadání musí být přímo vložitelné: objective a důvod, autoritativní zdroje, existující kód k ověření, in-scope/non-goals, invarianty, acceptance criteria, rizikově odpovídající testy a integrační ověření, očekávaný PR a výslovně nerozhodnuté otázky. Codex nejprve prozkoumá skutečný checkout; prompt není důkaz nezměněné struktury kódu.

Hotovo vyžaduje relevantní domain/unit, skutečnou backend/persistence integraci, frontend/component, build a statické kontroly podle dopadu. Podle rizika přidat migrace/kompatibilitu, determinismus/replay, rollback, Save/Restore, scope isolation, historical boundary, no-future-leak a browser průchod. Nevyžadovat vše mechanicky; uvést přesně spuštěné kontroly, výsledek a limity. Mockovaný frontend není full integration. Neříkat „prošlo“ bez běhu. Kód vzniklý bez relevantního ověření není hotová implementace.

U rizikových změn samostatný review průchod hledá invarianty, nondeterminismus/order dependence, scope/future leaks, nekonzistentní historii, neúplné transakce, chybný retry, restore/migrace, skryté produktové změny, chybějící regrese a rozdíl preview/commit. Není to jen potvrzení původního návrhu. Review nemusí znamenat další paralelní agent; nástroje se nezdvojují bez důvodu.

## 36.5 Integrační checkpointy

Přibližně po 5–10 významných PR nebo po velkém subsystému zvážit checkpoint před další feature. Postupně doložit: jeden úplný uživatelský tok → celý týden → Week N/N+1 → více týdnů bez oprav → sezona → Season Transition → více sezon → dlouhý/full Run s determinismem. Checkpoint hledá mezery mezi subsystémy. Rozšířená budoucí akceptace nesmí být zaměněna za již proběhlý test ani za tiché rozšíření sportovního canonu.

## 36.6 Nástroje a předání

GitHub používat aktivně pro stav a historii. Context7 jen při závislosti správnosti na dokumentaci externí knihovny/API. Figma později pro cílený design; Linear zatím není paralelní source of truth. Nedostupný Codex Security neblokuje vývoj. Neslibovat dostupnost pluginu bez skutečného nástroje.

Významné předání obsahuje: **Stav**, **Nejlepší další krok**, **Co mám udělat já** a při skutečném předání implementace do Codexu kompletní **Codex prompt**. Uživatel dostane jednu jasnou instrukci, ne pět technických variant. Pokud není nic potřeba, agent to řekne a pokračuje v autorizovaném úkolu. Merge provádí uživatel.


## 36.7 ChatGPT a volitelné předání Codexu (14. 10. 2026)

**[ROZHODNUTO — NOVĚJŠÍ PRACOVNÍ POKYN]** Pokračovací ChatGPT chat smí programovat přímo dostupnými nástroji nebo využít Codex; Codex není povinnou podmínkou. Před každým uceleným PR uvede, co půjde nově dělat; při skutečném předání do Codexu dodá konkrétní kopírovatelný prompt spolu s doporučeným dostupným modelem a reasoning režimem i krátkým odůvodněním (§36.8–36.9). Je-li implementace předána, stejný řez se neprogramuje souběžně dvakrát. Po dokončení uvede další řez. Nedostupné nástroje nebo neprovedené spuštění nesmí předstírat; může předat prompt uživateli.

Model je pracovní doporučení, nikoli sportovní canon ani trvale pevná verze: ověřit dostupnost v uživatelově klientu a aktuální oficiální dokumentaci, volit podle složitosti a nákladů. Běžná implementace nemá automaticky vyžadovat nejdražší režim. Review a relevantní finální HEAD kontroly zůstávají povinné bez ohledu na použitý model. Merge provádí pouze uživatel.


## 36.8 Úsporná práce a pokračování při vyčerpání kreditů (15. 10. 2026)

**[ROZHODNUTO — NOVĚJŠÍ PRACOVNÍ POKYN]** Primárně implementovat přímo nástroji pokračovacího ChatGPT chatu. Běžné opravy, frontend, dokumentace, čisté časové výpočty a obvyklé testy samy nevyžadují Codex. Kredity použít cíleně tam, kde pomohou s náročnou transakční kompatibilitou, historií, souběhem, recovery nebo těžkou regresí. Před delegací uvést konkrétní důvod, ohraničené zadání, dostupný model a reasoning; automaticky nevolit nejdražší režim. Modelová nabídka a spotřeba nejsou trvalý produktový canon.

Při vyčerpání kreditů zachovat stejnou branch/PR a předat aktuální commit, změněné soubory, provedené/pending kontroly a nejbližší krok. ChatGPT pokračuje v téže práci dostupnými nástroji; nezačíná duplicitní implementaci ani druhý PR pro tutéž věc. Před každým PR vysvětlí funkční výsledek a po dokončení navazující řez. Relevantní finální HEAD kontroly, pravdivá evidence a uživatelův merge zůstávají beze změny. Neprohlašovat dostupnost nebo spuštění nástroje, který není k dispozici.

## 36.9 Sjednocené ChatGPT a konsolidace práce (15. 12. 2026)

**[ROZHODNUTO — AKTUALIZACE PRACOVNÍHO PROTOKOLU]** Vlastník potvrdil přechod na sjednocené prostředí ChatGPT: dřívější Chat a Work již nejsou samostatné režimy. Historické označení Work v dokumentech a PR znamená řídicí roli technical lead, nikoli podmínku samostatného prostředí. ChatGPT může v téže konverzaci plánovat, implementovat, testovat, dokumentovat a koordinovat review prostřednictvím skutečně dostupných nástrojů. Codex je volitelný pro odůvodněnou ohraničenou práci; ChatGPT a Codex sdílejí limit, proto volit nejlehčí dostačující dostupný model a reasoning, využívat existující důkazy a nepřipravovat zbytečná duplicitní zadání. Přesné modely a limity nejsou trvalý canon.

V Phase 9 přednostně konsolidovat ověřené výsledky, evidovat závislosti a překryvy a uzavírat pouze prokazatelně nepotřebné PR se zachovanou historií. U nejasného odstranění nebo úpravy vyžádat předem souhlas vlastníka. Nezaměňovat dočasnou integrační sestavu za skutečný buuk; neztratit unikátní testované kontrakty, determinismus, integritu historie ani obnovitelnost. Merge a nerozhodnuté produktové změny zůstávají výhradně v kompetenci vlastníka. Historické záznamy se nepřepisují pouze kvůli názvu rozhraní.
