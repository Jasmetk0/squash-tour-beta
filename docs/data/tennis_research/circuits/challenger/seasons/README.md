# Sezonní kalendáře — výzkumné datové soubory

První pilot 2026-12-06. Obsahuje pouze metadata skutečného historického tenisu; žádné zápasy, skóre, runtime ani produkční importní autorita.

## Zdrojová a licenční brána

- ATP [Terms and Conditions](https://www.atptour.com/en/terms-and-conditions): indexovaný text výslovně zakazuje systematické získávání obsahu k tvorbě databáze bez předchozího písemného souhlasu. Přímé otevření stránky se nezdařilo. ATP archiv není schváleným zdrojem dávkového přebírání. Neobcházet omezení přes API, cache, proxy ani alternativní rozhraní. Případné individuální referenční ověření nenahrazuje souhlas s kompilací databáze.
- Wikimedia [Developer App Guidelines](https://foundation.wikimedia.org/wiki/Legal:Wikimedia_Developer_App_Guidelines/en) a [Terms of Use](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use/cs): adaptované údaje z Wikipedie ukládat samostatně s přiznáním autorství, odkazem na konkrétní revizi, popisem úprav a CC BY-SA 4.0. Ověřit podmínky každého dalšího zdroje, nezahrnovat cizí obrázky nebo zvlášť licencovaný obsah.
- Jeff Sackmann / Tennis Abstract: [licence v dochovaném README](https://github.com/azhou5849/tennis-atp-sackmann-data/blob/master/README.md?plain=1) CC BY-NC-SA 4.0. Žádné převzetí dat v pilotu, protože komerční využitelnost a kompatibilita nejsou vyjasněny. Zrcadlo není doklad nového oprávnění.
- CC BY-SA soubory jsou oddělené od ostatního repozitáře, s licenčním blokem v každém adaptovaném sezonním souboru; [licence](https://creativecommons.org/licenses/by-sa/4.0/). Není to rozhodnutí o licenci enginu ani schválení jeho budoucí distribuce. Před produkčním použitím musí být samostatně posouzena licence a původ dat.

## První pilot

[1990.json](1990.json): všech 71 řádků německého ročního sekundárního přehledu, vybrané kontroly anglickou verzí. Oba zdroje mají shodný hlášený počet, ale jejich společný původ nevylučuje chyby. Zaznamenány konflikty v názvech/místech a dobové územní označení Ljubljany. Nepřevzaty výsledky a jména hráčů. Soubor úplný pouze vzhledem k dané sekundární tabulce.

- `reported_main_draw_start` je retrospektivně uváděný začátek bez kvalifikace; není původní plán ani doložené datum skutečného prvního zápasu. `planned_start`, `planned_end`, `actual_start`, `actual_end` zůstávají null.
- `reported_singles_draw_size` a `reported_doubles_draw_size` jsou hlášené velikosti, nikoli nezávisle potvrzené nominální kapacity. `nominal_singles_main_draw` zůstává null.
- `record_key` je lokální klíč zdrojové revize, nikoli ATP ID, trvalá identita série nebo produkční identifikátor; `source_id` a `series_id` nevyplňovat odhadem. `calendar_status: held` je odvozeno z přítomnosti výsledku v sekundárním přehledu.
- Agregace `checks` jsou deterministické součty řádků, nikoli nezávislé historické kontrolní součty. `by_country_or_territory` zahrnuje území a historická označení, ne počet suverénních států.
- Nezjištěné údaje null; chybějící H neznamená neexistenci hospitality. Finanční částka není automaticky bodová kategorie.

## Podmínka rozšíření

Další piloty 2009, 2019, 2020, 2023, 2026: nejprve ověřit dostupný roční sekundární seznam, licenci, revizi, úplnost měsíců, skutečný rok a alespoň první/střední/poslední položku. Pro plánované/zrušené edice používat pouze doložený plán nebo oznámení s odpovídajícím oprávněním k převzetí. Nelze označit nepřítomnost výsledku za zrušení. U různých definic ročního počtu uchovávat oba kontrolní součty. Validovat počet řádků, lokální klíče, kolize data/místa (zvlášť vyhodnotit skutečné souběžné edice), rozsahy dat, měny, povinné zdrojové odkazy a stav neznámých hodnot.

## Druhý pilot 2009

[2009.json](2009.json): 162 řádků německé tabulky v revizi 247389181. EN revize 1378300520 uvádí 163 v záhlaví a 162 v úvodu (20+142); rozpor zachován. 24 řádků ověřeno křížově proti EN včetně hlášených velikostí losů a obchodního označení; 138 zůstává bez těchto údajů. Nejde o nezávislý primární audit. Hlášené Q velikosti 15–32 nelze ztotožnit s nominálním polem. Nouméa: zrušená čtyřhra není zrušený celý turnaj. Yugra Cup: rozpor v označení +H. Pro 2009 je chybějící značka H či (i) uložena jako null. Fondy se agregují samostatně podle měn, bez historické FX konverze. Tretorn je obchodní série, nikoli bodová kategorie; hodnoty se nepoužívají k odvození bodů.

## Třetí pilot 2019

[2019.json](2019.json): 158 řádků DE revize 235255471, souhlas celkového počtu s EN a dobovým tiskem. Kombinovaná kategorizace (většinou odvozená z finančních tříd) CH80/90/100/110/125 = 98/22/11/7/20, EN záhlaví 99/21/11/7/20; nerozhodnuto. Tři edice začínají 31.12.2018 a patří do sezony 2019. Listopadový blok DE12.11./EN11.11. není vyřešený skutečný termín. Dva obrazově ověřené dobové losy: Ludwigshafen ATP9196 (56S/64 pozic, osm bye), Istanbul ATP7083 (48S, CH90, USD81240). U Istanbulu opravena částka podle primárního listu; DE USD69280 zachováno jako původní tvrzení, Tennis Europe EUR69280 jako alternativní měnová prezentace. Zbývajících 156 ATP ID N. Převážně sekundární hlášená velikost 48/4 není individuální normativní ověření. Bez převzetí zápasů nebo systematického stahování ATP.

## Čtvrtý pilot 2020

[2020.json](2020.json): 59 zahájených turnajů dle DE revize 255356985; EN revize 1369427315 uvádí 57 odehraných a dva přerušené (Nur-Sultan, Potchefstroom). 46 dalších řádků v explicitním seznamu zrušených termínů EN. Stav `interrupted` nově odlišuje rozehranou nedokončenou soutěž od `cancelled`; u Bergama zůstává `held` s poznámkou o neodehraném finále dvouhry. Kontrola 25+32=57, druhý díl odpovídá ATP retrospektivě. Sedm přesunutých termínů včetně přesunu Florianópolis → São Paulo je zaznamenáno u odehraného řádku, ne jako další edice. Původní datum v poznámce není ověřený plán. `reported_planned_week` u zrušených termínů a `reported_original_planned_start/end` u přesunů zachovávají význam zdroje, `planned_start/end` zůstávají null. Kolizní kontrola používá datum zdrojového termínu + město, nikoli pouze město: např. dva zrušené termíny Murcia nejsou prokázaně dvě odlišné licence. 105 řádků tedy není počet unikátních licencí ani úplný původní plán. Zrušené edice mají fond null. Kategorie odehraných 35/2/10/0/10 (CH80/90/100/110/125) souhlasí s EN. Devět kontrolních formátů zahrnuje dvě pražské edice s 48S/4Q a Todi/Trieste s 32S/16Q. Jde o sekundárně hlášené kapacity, ne individuální normativní ověření.

## Pátý pilot 2023

[2023.json](2023.json): 196/196 řádků DE revize 272165632. Shodný roční počet v EN revizi 1378207835 a ATP retrospektivě; finančně odvozené kategorie 50/75/100/125/175 = 17/98/41/35/5, přesná shoda s EN souhrnem (ne nezávislá kontrola všech jednotlivých edic). Pět CH175 individuálně porovnáno s dobovým kalendářem publikovaným 1.8.2023, uloženým u RCTB1899: Phoenix 32S/24Q/16D, Aix-en-Provence, Cagliari, Bordeaux a Turin 28S/16Q/16D. Dokument má název souboru 24.8., ale uvnitř je uvedena verze 1.8.; evidence podle vnitřního data. Vizuální kontrola tištěných stran 2–5. Jednotlivé doklady zrušených plánovaných termínů v téže verzi: Villeneuve-Loubet (týden 3.4., s.2), Zagreb (15.5., s.3), Barranquilla (14.8., s.4), Toulouse (28.8., s.5). Tyto čtyři individuální referenční skutečnosti nejsou součástí 196 sekundárních řádků ani úplný seznam zrušení. Nepřebírat plošně tabulky ATP bez oprávnění. Přesná skutečná data, identifikátory a individuální losy většiny edic N. Podrobnost o syntetické antuce u vybraných edic a žluté antuce v Seville je plánovaná specifikace, ne pozorování kurtu. Součty fondů zachovány odděleně podle měn.

Pilot: 5/37 sezonních souborů, 692 evidovaných řádků (644 held, 2 interrupted, 46 cancelled), 0 sezon s úplným nezávisle ověřeným plánem. Další krok: 2026, poté vyhodnocení pilotů a dávkové rozšíření na ostatní sezony.
