# §5 · Země, populace a generování talentu (dílčí audit)
[Osnova](chapter_index.md) · [Metodika](README.md) · [§4](chapter_04.md) · [§11](chapter_11.md)

23.12.2026 · B fa4cd02dc5227768f75b3d12d3501a40ded30a68, C ae7f73098186bfb709db4db2ce9c1b5c27e51ef3. První výřez M889–946 (§5.1–3); zbývá §5.4 CSV/XLSX a §5.5 geography/travel. 84 ID, 75 účinných, 68 B / 68 C posouzených. Nehodnotíme dosud finální ekonomiku talentu, country calibration nebo sportovní správnost konkrétních authorovaných čísel. Gaps odlišují invariants a kalibraci.

## Evidence

- P · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/countries/models.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/countries/models.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/countries/population_resolver.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/countries/population_resolver.py). Model vyžaduje kladnou legacy scalar population, timeline optional a null holes; authorované roky 1955–2050, exact→nearest (dřívější rok v tie)→explicit default2020→legacy scalar se source_year None. Resolver nepoužívá demografickou extrapolaci. Hard required positive scalar může omezit země s neznámou populací již v modelu, další package/Run route zatím neprošla; nevyhlašovat celý blocker M901 pouze z DTO. Flag optional field, není důkaz že konkrétní Official soubor postrádá vlajky. Factual fields oddělené; konkrétní dataset completeness zatím neověřena.
- R · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/countries/rating_history.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/countries/rating_history.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/countries/models.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/countries/models.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/world_package_run_adapter.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/world_package_run_adapter.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/world_package_countries_service.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/world_package_countries_service.py). Six values 1–10 one decimal validation via Decimal; missing marker = v1 1–5, explicit v2 1–10; normalized (x-1)/(max-1). Legacy serialization odstraní nové markery, v3 pouze explicit Linear, unmarked v2 zachová nearest; adapter označuje nové Run history v3. Effective interpolation per rating, Decimal four-place ROUND_HALF_UP, source years/values; exact and outside range fallback. RatingHistory schema v2 vyžaduje všech 6 v každém anchor roce a Earth data_cutoff do 2026; 2030 authored anchor fails T3. M924 ruční nový anchor možný v dořešeném UI, ale obecná arbitrary future Run historie tím není pokrytá. Legacy Court Count tolerován, new-scale Country odmítá nenull. UI/import/export a replay napříč scale transitions ověřit §5.4/§4, neopakovat staré validace.
- G · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/countries/service.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/countries/service.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/generation.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/generation.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/talent_quality_policy.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/talent_quality_policy.py). Pool weight (population/1M)^0.38 × popularity/max × access/max (>0 i při rating1). Development environment weighted 40% development/25% competition/25% elite support/10% tradition; žádný Court Count. Legacy PlayerGenerator ignores national bias, country contribution uniform across core realized skills, band potential from RNG. Global rarity policy frozen fingerprint; no nation-dependent dampener. Samotné složení čtyř ratingů do jednoho score ještě neimplementuje samostatné mechanismy discovery, development, competition, elite conversion. Effect calibration otevřená, neoznačovat konkrétní váhy za chybu.
- I · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/initial_pool.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/initial_pool.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_initial_pool.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_initial_pool.py). Initial nationality allocation agreguje váhy birth-year cohorts, rating history + birth populations po letech; generator nejprve alloc country, poté generuje konkrétní age/birth week. Development environment získává rating start season, ne tvrzení o přesné celoživotní historii. Nezaměnit birth cohort weighted distribution za per-person conditional nationality given actual year. Nový calendar basis podporuje W52/61 a historické fallback, legacy ID zachovány. Dřívější §9/11 generation lock a skutečné atributy neopakujeme.
- N · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/native_calendar_cohort_service.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/native_calendar_cohort_service.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/weekly_intake.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/weekly_intake.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/prospect_sporting_profile.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/prospect_sporting_profile.py). Real native cohort builder počítá birth_year=current year−15, source population evidence, annual volume s deterministickou variation/growth 1.015^season; rozděluje week Counts, pak deterministic largest-remainder nationality každý week. Seeds via prospect_id; canonical profile materialization accepts player_id/profile/development/potential seeds, **nikoli Country development ratings**. Source policy obsahuje country fingerprint ale profil sám nezměněn při změně 4 ratings (T2). To je důkaz pouze birth materialization, nikoli celý budoucí development/admission. Saved cohort guard brání přidat birthday zpětně za highest completed branch week, dirty shared source, review fingerprint/confirmation. Birth date source and profile persisted, stávající generation immutable needs actual edit+reopen proof §9; žádná regenerace zde. M924 rating evidence v record jen requested/effective year a is_estimated podle hard bounds, chybí interpolation sources (T3). Population evidence naopak explicitní. 
- A · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/talent_planner.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/talent_planner.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/world_talent_preview_service.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/world_talent_preview_service.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/initial_population_comparison_service.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/initial_population_comparison_service.py). Annual planner volá country.at_rating_year(year), ale _allocate_counts používá effective_squash_pool_weight(country) bez effective population resolver → scalar country.population i při dostupné timeline. Year preview očekávaná band count = plánovaný počet z téhož ročníku×teoretická rarity, actual count z losovaných seeds; není pouze kopie actual band counts. Avšak plánovaný country count je deterministický allocation z již známého total seedu, nikoli expectation přes rozptyl ročníků. Preview není důkaz srovnání s actual Native Saved intake, kde existuje odlišný weekly sequence. Initial population comparison poctivě dokumentuje seed-independent largest-remainder country counts a no analytical potential expectation, nikoli všechny PA preview requirements. 
- D · CountryTalentModel nabízí Pool weight, development environment, ecosystem_strength diagnostic; neprokazuje pět požadovaných časově a branchově odvozených country read modelů. Hledání názvů Competitive Depth/Discovery/Conversion v src bez přímého pojmenovaného kontraktu, nedostatečné pro NOT IMPLEMENTED. Country ranking/records §21 nezaměňovat za tyto metriky.

## T05-1 · Malá země má kladnou sampling váhu, ale v native intake nula šancí za daných podmínek

Nový izolovaný Python 3.12 probe na obou pinech, bez API/DB/produkční simulace. Native builder blob db5b196c0d3d49c45db5e1958bd5cdafc59a4acc B=C, weekly planner 88d6de9726a5d63dfce38fd2a333a8d9720da5f6 B=C. Syntetický W52 start2000, Run audit-test/World audit-world, base annual 200, dvě země. BIG population100M, Popularity/Access10; SML 100k, rating1; timeline obou 1980/1990 stejné hodnoty, jiné roky nearest. SML skutečná kladná share 0.00072391153. Native builder pro season index:

| index | total | BIG | SML | největší weekly volume |
|---|---:|---:|---:|---:|
| 0 | 191 | 191 | 0 | 5 |
| 1 | 192 | 192 | 0 | 6 |
| 24 | 273 | 273 | 0 | 8 |

Shodné B/C. Pro 5,6,8 weekly volume čisté deterministic largest-remainder všechna místa BIG; nearest 1985 vrátí 1980 a flag estimated. Není pouze vzácný sample, při těchto weekly velikostech a stejných vahách je SML **matematicky nemožné vybrat** (SML quota <0.006, BIG remainder ~0.995), žádný seed country-selection roll. Nejde o důkaz nulové šance v každém skutečném FAX světě nebo při libovolně vysokém volume. Ale kontradikce M934 v povolené konfiguraci; M944 nepřikazuje jednu osobu ročně, proto nenavrhovat country quotas. Roční agregace může podobně ztrácet malé shares; distortion zejména při weekly rounding.

## T05-2 · Country development ratings nemění canonical birth profile

Stejný native builder, jeden BIG 100M/popularity/access10, base annual12, W52. V první variantě development/competition/elite/tradition=1, v druhé všechny čtyři=10; jen změna country fingerprint a ratingů, identické Run/world. B i C 11 records, stejné prospect IDs, **všech 11 canonical sporting profiles zcela identických** (57 attrs, potential, development timing). Blob prospect_sporting_profile cc5e8ef4b9255ddedd61e6d739cb095bbef83990 na obou. Pozitivní test independence of innate potential; absence realized country development input v daném birth kernel. Nevyvozovat, že pozdější růst, discovery nebo Turn Pro nikdy nepoužívají žádný country rating, to bude další oddělený audit (§10–12). Legacy generation/initial pool používají weighted environment, nativní birth jinou cestu.

## T05-3 · Interpolace funguje, native receipt ji označí neodhadovanou

Oba piny, rating_history blob 5760844fc9d3967a08faf22a3e0ed2cf8b06aab9. V3 Country AAA six ratings 1980=4, 1990=6, reference 1980, population 1980=1M, 1990=2M. Direct resolver 1985: value5.0, kind=interpolated, source_years=(1980,1990), source_values=(4,6). Native cohort W52 season2000 base annual2, first record birth1985: country_rating_evidence requested_year=1985, effective_year=1985, is_estimated=False, žádný kind/source anchor; country_population_evidence requested_year=1985, source_type=nearest_population_year, source_year=1980, is_estimated=True. Authoring history 2030 anchor odmítnut i data_cutoff2030. Nejde o chybné interpolované číslo; receipt provenance není věrná, 2030 restriction může být správná pro historical Earth data, ale ne obecný Run authoring. Zkontrolovat UI a edit path v následné dávce.

## FIND-05-001 · P1 · Deterministický weekly rounding vyloučí malé země ze sampling

T05-1 přímo porušuje nenulovou šanci M934 v povolené konfiguraci. Návrh níže, ne schválené nové pravidlo. Po několika desetiletích může dojít ke sportovně nereálné uniformitě, zvlášť pokud existující hráči odejdou; skutečná FAX country distribuce se zatím neměřila. 
## FIND-05-002 · P1 · Annual preview scalar vs birth-year source; nativní intake/initial pool mají jiný kontrakt

A: statický rozpor s M897/M944; preview musí zobrazovat očekávání pro stejný aktuální model a typ ročníku, nikoli nezávislou legacy population volbu. T05-2 ukazuje pobídku k prověření lifecycle dev/conversion, ne závazek že talent se má měnit národností. 
## FIND-05-003 · P2 · Native receipt rating interpolation bez provenance

T05-3: math správná, receipt is_estimated False při interpolaci a chybí anchors; souvisí s M924 a future authored history. Rozlišit explicitní snapshot a odvozenou effective hodnotu.

## PROPOSAL-05-001 · Doporučení (není nové rozhodnutí)

Zachovat globální rarity a skutečně nenulovou příležitost malé země bez garantovaných kvót. Místo opakovaného weekly zaokrouhlení zvažovat explicitně verzovaný deterministic random weighted sampling nebo systematický weighted sampler s random phase napříč ročníkem; první dává přirozený rozptyl a nenulové šance, druhý nižší varianci, ale vyžaduje přesný fairness kontrakt. Sjednotit preview výpočet momentů a actual sampling s run-local authored evidence a review/persisted policy version; zkontrolovat rozdílné birth cohorts i 25 sezon. Nepřepisovat uložené roster/seed/replay. CountryModel development environment a discovery/pro conversion prověřit v životním cyklu, ne přidávat country term do vrozeného potential. Calibrate až s měřitelným výstupem.

## Ledger

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-05-0001 | 891 | Population mechanism engine, specific data and six rating values World Package/Run default. | PARTIAL | PARTIAL | P,R | NOT YET AUDITED |
| MA-05-0002 | 895 | Každá Official FAX země má populaci 1955–2050; datová úplnost oddělená od fallback. | NOT YET AUDITED | NOT YET AUDITED | P | NOT YET AUDITED |
| MA-05-0003 | 897 | Při generování průběžného intake populace roku narození, ne aktuálního roku. | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | N,T3 | NOT YET AUDITED |
| MA-05-0004 | 897 | Počáteční pool používá birth cohort populační vážení. | PARTIAL | PARTIAL | I | NOT YET AUDITED |
| MA-05-0005 | 897 | Annual Talent Preview používá populaci roku narození i při rozdílném scalar. | INCORRECT | INCORRECT | A | NOT YET AUDITED |
| MA-05-0006 | 899 | Každá země má vlastní vlajku. | PARTIAL | PARTIAL | P | NOT YET AUDITED |
| MA-05-0007 | 899 | Vlajka u země/hráče/soutěže v Admin i Viewer. | NOT YET AUDITED | NOT YET AUDITED | P | NOT YET AUDITED |
| MA-05-0008 | 899 | Přesný styl a historická změna vlajky otevřené. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-05-0009 | 901 | Zadaná populace, nikoli generování demografické řady. | IMPLEMENTED | IMPLEMENTED | P | NOT YET AUDITED |
| MA-05-0010 | 901 | Při absent exact roku použije nejbližší dostupný. | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | P,T1 | NOT YET AUDITED |
| MA-05-0011 | 901 | Výslovná source year a flag fallback dostupné v intake receipt. | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | N,T3 | NOT YET AUDITED |
| MA-05-0012 | 901 | Chybějící rok není nula ani vymyšlený růst. | IMPLEMENTED | IMPLEMENTED | P | NOT YET AUDITED |
| MA-05-0013 | 901 | Bez jakékoli populace doplnění pouze operaci, která ji potřebuje. | PARTIAL | PARTIAL | P | NOT YET AUDITED |
| MA-05-0014 | 901 | Deterministický dohledatelný nearest tie. | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | P,T1 | NOT YET AUDITED |
| MA-05-0015 | 905 | Změny populace nemění již vytvořené hráče. | PARTIAL | PARTIAL | N,§9 | NOT YET AUDITED |
| MA-05-0016 | 905 | Změna generačních parametrů nemění již vytvořené hráče. | PARTIAL | PARTIAL | N,§9 | NOT YET AUDITED |
| MA-05-0017 | 907 | Změny ovlivní jen budoucí generování. | PARTIAL | PARTIAL | N | NOT YET AUDITED |
| MA-05-0018 | 909 | Výrazně upozornit na nesoulad existujícího ročníku s novým modelem. | NOT YET AUDITED | NOT YET AUDITED | N | NOT YET AUDITED |
| MA-05-0019 | 909 | Typy varování, počet, přepočet otevřené. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-05-0020 | 913 | Šest oddělených authorovaných country ratings. | IMPLEMENTED | IMPLEMENTED | R | NOT YET AUDITED |
| MA-05-0021 | 913 | Nová authorovaná 1–10 škála. | IMPLEMENTED | IMPLEMENTED | R | NOT YET AUDITED |
| MA-05-0022 | 913 | Nejvýše jedno desetinné místo v authorovaném vstupu. | IMPLEMENTED | IMPLEMENTED | R | NOT YET AUDITED |
| MA-05-0023 | 915 | Popularity jako účast, ne sledovanost. | IMPLEMENTED | IMPLEMENTED | G | NOT YET AUDITED |
| MA-05-0024 | 916 | Access jako praktický přístup ke sportu. | IMPLEMENTED | IMPLEMENTED | G | NOT YET AUDITED |
| MA-05-0025 | 917 | Development Quality jako rozvoj a identifikace talentu. | PARTIAL | PARTIAL | G,N | NOT YET AUDITED |
| MA-05-0026 | 918 | Competition Quality jako příležitost ke kvalitní soutěži. | PARTIAL | PARTIAL | G,N | NOT YET AUDITED |
| MA-05-0027 | 919 | Elite Support jako převod elitního juniora k profesionálům. | PARTIAL | PARTIAL | G,N | NOT YET AUDITED |
| MA-05-0028 | 920 | Tradition jako kontinuita a kultura. | IMPLEMENTED | IMPLEMENTED | G | NOT YET AUDITED |
| MA-05-0029 | 922 | Změna škály nemění sémantiku ratingu. | IMPLEMENTED | IMPLEMENTED | R,G | NOT YET AUDITED |
| MA-05-0030 | 922 | API/editory/import/export jednotný versioned rating interpretation. | PARTIAL | PARTIAL | R | NOT YET AUDITED |
| MA-05-0031 | 922 | Staré 1–5 se tiše nepovažují za nové 1–10. | IMPLEMENTED | IMPLEMENTED | R | NOT YET AUDITED |
| MA-05-0032 | 922 | Historické snapshots nepřepisovat při změně škály. | PARTIAL | PARTIAL | R | NOT YET AUDITED |
| MA-05-0033 | 922 | Explicitní testovaná normalizace se zachováním reprodukovatelnosti. | PARTIAL | PARTIAL | R,G | NOT YET AUDITED |
| MA-05-0034 | 922 | Kalibrace účinků otevřená. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-05-0035 | 924 | Vnitřní chybějící rok každého ratingu interpolován lineárně. | IMPLEMENTED | IMPLEMENTED | R,T3 | NOT YET AUDITED |
| MA-05-0036 | 924 | 1990 4 a 2000 6 dávají 1995 hodnotu 5. | IMPLEMENTED | IMPLEMENTED | R,T3 | NOT YET AUDITED |
| MA-05-0037 | 924 | Mimo interval nearest hodnota bez extrapolovaného trendu. | IMPLEMENTED | IMPLEMENTED | R | NOT YET AUDITED |
| MA-05-0038 | 924 | UI/provenance odliší explicit, linear a jednostranný fallback. | PARTIAL | PARTIAL | R,N,T3 | NOT YET AUDITED |
| MA-05-0039 | 924 | Source years/values součást effective rating provenance. | PARTIAL | PARTIAL | R,N,T3 | NOT YET AUDITED |
| MA-05-0040 | 924 | Ruční edit dopočteného roku vytvoří nový explicit anchor. | PARTIAL | PARTIAL | R,T3 | NOT YET AUDITED |
| MA-05-0041 | 924 | Explicitní verzovaná reprezentace a rounding odvozených hodnot. | IMPLEMENTED | IMPLEMENTED | R | NOT YET AUDITED |
| MA-05-0042 | 924 | Starší Saved/replay nepřepisovat na nový resolver. | PARTIAL | PARTIAL | R | NOT YET AUDITED |
| MA-05-0043 | 926 | Tradition jen mírná podpora pipeline, ne silný přímý bonus OVR. | PARTIAL | PARTIAL | G,I | NOT YET AUDITED |
| MA-05-0044 | 926 | Přesné relativní váhy otevřené. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-05-0045 | 928 | Competition Quality authorované odděleně od Competitive Depth. | PARTIAL | PARTIAL | G,D | NOT YET AUDITED |
| MA-05-0046 | 928 | Competitive Depth z existujících hráčů/competition v dané branchi a čase. | NOT YET AUDITED | NOT YET AUDITED | D | NOT YET AUDITED |
| MA-05-0047 | 930 | Faktická Population Timeline odděleně od ratingů. | IMPLEMENTED | IMPLEMENTED | P,R | NOT YET AUDITED |
| MA-05-0048 | 930 | Area a Region jako fakta, ne rating. | IMPLEMENTED | IMPLEMENTED | P,R | NOT YET AUDITED |
| MA-05-0049 | 930 | Travel Region a Timezone Area nezávislé faktické vrstvy (dále §5.5). | IMPLEMENTED | IMPLEMENTED | P,R | NOT YET AUDITED |
| MA-05-0050 | 930 | Court Count není PA authorovaný vstup/editor nového balíčku. | PARTIAL | PARTIAL | R | NOT YET AUDITED |
| MA-05-0051 | 930 | Legacy Court Count jen kompatibilita, bez simulation effect. | IMPLEMENTED | IMPLEMENTED | G | NOT YET AUDITED |
| MA-05-0052 | 930 | Access základem squash availability. | IMPLEMENTED | IMPLEMENTED | G | NOT YET AUDITED |
| MA-05-0053 | 930 | Budoucí Court Count použití vyžaduje návrh. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-05-0054 | 932 | Effective Squash Pool odvozený, ne nezávislý ruční rating. | IMPLEMENTED | IMPLEMENTED | G | NOT YET AUDITED |
| MA-05-0055 | 932 | Talent Discovery Rate odvozený, ne ručně uložený rating. | NOT YET AUDITED | NOT YET AUDITED | D | NOT YET AUDITED |
| MA-05-0056 | 932 | Professional Conversion Rate odvozený, ne ručně uložený rating. | NOT YET AUDITED | NOT YET AUDITED | D | NOT YET AUDITED |
| MA-05-0057 | 932 | Current Country Strength odvozený, ne ručně uložený rating. | NOT YET AUDITED | NOT YET AUDITED | D | NOT YET AUDITED |
| MA-05-0058 | 932 | Každý derivát respektuje čas, branch a model version. | PARTIAL | PARTIAL | G,N,D | NOT YET AUDITED |
| MA-05-0059 | 934 | Země neurčuje vrozenou distribuci talentu a potenciálový strop. | IMPLEMENTED | IMPLEMENTED | G,N,T2 | NOT YET AUDITED |
| MA-05-0060 | 934 | Země nedává national technical/mental bias ani national style DNA. | IMPLEMENTED | IMPLEMENTED | G | NOT YET AUDITED |
| MA-05-0061 | 934 | Nenulová možnost L+ pro malou/slabší zemi v průběžném intake. | INCORRECT | INCORRECT | N,T1 | NOT YET AUDITED |
| MA-05-0062 | 934 | Země ovlivňuje sampling populace a participation. | IMPLEMENTED | IMPLEMENTED | G,N | NOT YET AUDITED |
| MA-05-0063 | 934 | Země ovlivňuje discovery, development, competitive opportunity a pro conversion. | PARTIAL | PARTIAL | G,N,T2 | NOT YET AUDITED |
| MA-05-0064 | 934 | Silnější squash svět vytváří kvalitní hráče díky pipeline, ne národní genetice. | PARTIAL | PARTIAL | G,N | NOT YET AUDITED |
| MA-05-0065 | 938 | Population→Popularity→Access→Pool pipeline. | IMPLEMENTED | IMPLEMENTED | G,N | NOT YET AUDITED |
| MA-05-0066 | 938 | Globální náhodná vrozená rarity z poolu. | IMPLEMENTED | IMPLEMENTED | N,G | NOT YET AUDITED |
| MA-05-0067 | 938 | Discovery→Development→Competition→Elite Support→Pro pipeline, samostatné mechanismy. | PARTIAL | PARTIAL | G,N,T2 | NOT YET AUDITED |
| MA-05-0068 | 940 | Velká populace nezaručí nejlepšího hráče, více příležitostí ne větší talent jednotlivce. | IMPLEMENTED | IMPLEMENTED | G,N | NOT YET AUDITED |
| MA-05-0069 | 942 | Váhy/vzorce/konverze/baseline pool size a kalibrace country otevřené. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-05-0070 | 942 | Autonomní rating vývoj a zpětné vazby odloženy. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-05-0071 | 942 | Národní style DNA zatím nepoužívat. | IMPLEMENTED | IMPLEMENTED | G | NOT YET AUDITED |
| MA-05-0072 | 944 | Talent Preview/Intake zvolený rok, očekávaný počet podle zemí. | PARTIAL | PARTIAL | A | NOT YET AUDITED |
| MA-05-0073 | 944 | Rozdělení potential/quality bands a pravděpodobnosti. | PARTIAL | PARTIAL | A | NOT YET AUDITED |
| MA-05-0074 | 944 | Variabilita skutečného počtu a rarity ročníku z různých seedů. | PARTIAL | PARTIAL | A,N,T1 | NOT YET AUDITED |
| MA-05-0075 | 944 | Žádná zaručená jedna osoba malé země v každém roce. | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | N,T1 | NOT YET AUDITED |
| MA-05-0076 | 944 | Po skutečném generování porovnat očekávání a actual stejných ročníků. | PARTIAL | PARTIAL | A | NOT YET AUDITED |
| MA-05-0077 | 944 | Očekávání není známý výsledek stejného seedu přejmenovaný na expected. | PARTIAL | PARTIAL | A | NOT YET AUDITED |
| MA-05-0078 | 944 | Preview birth-year population a Country Model V1. | INCORRECT | INCORRECT | A | NOT YET AUDITED |
| MA-05-0079 | 944 | Šest ratingů sampling a development/conversion, ne national innate potential. | PARTIAL | PARTIAL | G,N,T2 | NOT YET AUDITED |
| MA-05-0080 | 944 | Empirické ladění distribuce/quality bands vs Potential OVR otevřené. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-05-0081 | 946 | Authored country ratings se autonomně nemění podle sportovních úspěchů. | PARTIAL | PARTIAL | R,G,N | NOT YET AUDITED |
| MA-05-0082 | 946 | Použijí se historicky účinné ratingy včetně explicit Admin změn. | PARTIAL | PARTIAL | R,N,T3 | NOT YET AUDITED |
| MA-05-0083 | 946 | Intake a country strength se mění s daty, vývojem, deterministic randomness. | PARTIAL | PARTIAL | N,D,T1 | NOT YET AUDITED |
| MA-05-0084 | 946 | Automatický vývoj ratingů později, sampling development kalibrace otevřená. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
