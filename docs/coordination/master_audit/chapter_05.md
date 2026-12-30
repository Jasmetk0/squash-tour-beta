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
| MA-05-0002 | 895 | Každá Official FAX země má populaci 1955–2050; datová úplnost oddělená od fallback. | INCORRECT | INCORRECT | R05DATA + P | NOT YET AUDITED |
| MA-05-0003 | 897 | Při generování průběžného intake populace roku narození, ne aktuálního roku. | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | N,T3 | NOT YET AUDITED |
| MA-05-0004 | 897 | Počáteční pool používá birth cohort populační vážení. | PARTIAL | PARTIAL | I | NOT YET AUDITED |
| MA-05-0005 | 897 | Annual Talent Preview používá populaci roku narození i při rozdílném scalar. | INCORRECT | INCORRECT | A | NOT YET AUDITED |
| MA-05-0006 | 899 | Každá země má vlastní vlajku. | PARTIAL | PARTIAL | P | NOT YET AUDITED |
| MA-05-0007 | 899 | Vlajka u země/hráče/soutěže v Admin i Viewer. | PARTIAL | PARTIAL | R05DATA + P | NOT YET AUDITED |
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
| MA-05-0018 | 909 | Výrazně upozornit na nesoulad existujícího ročníku s novým modelem. | PARTIAL | PARTIAL | R05DATA + N | NOT YET AUDITED |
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
| MA-05-0046 | 928 | Competitive Depth z existujících hráčů/competition v dané branchi a čase. | PARTIAL | PARTIAL | R05DATA + D | NOT YET AUDITED |
| MA-05-0047 | 930 | Faktická Population Timeline odděleně od ratingů. | IMPLEMENTED | IMPLEMENTED | P,R | NOT YET AUDITED |
| MA-05-0048 | 930 | Area a Region jako fakta, ne rating. | IMPLEMENTED | IMPLEMENTED | P,R | NOT YET AUDITED |
| MA-05-0049 | 930 | Travel Region a Timezone Area nezávislé faktické vrstvy (dále §5.5). | IMPLEMENTED | IMPLEMENTED | P,R | NOT YET AUDITED |
| MA-05-0050 | 930 | Court Count není PA authorovaný vstup/editor nového balíčku. | PARTIAL | PARTIAL | R | NOT YET AUDITED |
| MA-05-0051 | 930 | Legacy Court Count jen kompatibilita, bez simulation effect. | IMPLEMENTED | IMPLEMENTED | G | NOT YET AUDITED |
| MA-05-0052 | 930 | Access základem squash availability. | IMPLEMENTED | IMPLEMENTED | G | NOT YET AUDITED |
| MA-05-0053 | 930 | Budoucí Court Count použití vyžaduje návrh. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-05-0054 | 932 | Effective Squash Pool odvozený, ne nezávislý ruční rating. | IMPLEMENTED | IMPLEMENTED | G | NOT YET AUDITED |
| MA-05-0055 | 932 | Talent Discovery Rate odvozený, ne ručně uložený rating. | NOT IMPLEMENTED | NOT IMPLEMENTED | R05DATA + D | NOT YET AUDITED |
| MA-05-0056 | 932 | Professional Conversion Rate odvozený, ne ručně uložený rating. | NOT IMPLEMENTED | NOT IMPLEMENTED | R05DATA + D | NOT YET AUDITED |
| MA-05-0057 | 932 | Current Country Strength odvozený, ne ručně uložený rating. | PARTIAL | PARTIAL | R05DATA + D | NOT YET AUDITED |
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

## Druhý výřez §5.4–5 · import a cestování

23.12.2026 · M948–1021. 66 nových ID (od MA-05-0085), 60 účinných, 48 B / 48 C posouzených. Celý zatím dílčí §5 150 ID, 135 účinných, 135/135 posouzených B/C (aktualizace R05). 

- CSV · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/countries_service.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/countries_service.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/world_config.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/world_config.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/world_package_storage.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/world_package_storage.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/countries.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/countries.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/schemas.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/schemas.py). Flat legacy CSV parse integer1–5, export floats, no scale/history/population timeline/timezone columns. Reject if any rating_history present (poctivý guard skutečné historické Země; ne důkaz nového generic importu). Default API service targets official FAX package; configured aggregate path is fixture compatibility; package write manifest editable guard. No ordinary package selection in this route, world_package_countries_service single country & geography editors not bulk CSV/XLSX authority. Request dry_run default false, no preview token/binding/fingerprint required. Dry-run in-memory parsed rows and summary (total/new/updated/unchanged), no deletion count, row error field/message only; any errors reject all; no valid-only command. Confirmed replacement whole dataset via staged directory swap and recovery, **normally safe atomic filesystem boundary but not semantic preview/undo**. Storage notes publication precedes fsync (not proof every fault recovers); no batch-level audit/Undo demonstrated in this route. Explicit approval in calling UI could cover commit, but service accepts direct write without mandatory preview, contrary M954/960. T4 verifies real temporary editable package storage, not merely aggregate fixture.
- Z · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/timezone_areas.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/timezone_areas.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/world_package_countries_service.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/world_package_countries_service.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/world_package_validation_service.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/world_package_validation_service.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/models.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/models.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/calendar_tour.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_tour.py). Country supports two independent fields, World Package authorable timezone ring with unique codes/contiguous positions and country references, edits reject orphan timezone area. No evidence of both assignments for sub-country host venues. CalendarEvent host_country/host_city/region; native CalendarTourEdition host_country_code, no both travel/timezone venue layer. Ring code shortest forward/backward/tie, tested T5. Independent authoring does not entail operational travel topology. M985 alias two fields already MA-05-0049 (see exact ledger description).
- E · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/entries/engine.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/entries/engine.py), C [native_commitment_review](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_commitment_review.py), [native_entry_portfolio](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_entry_portfolio.py). Legacy entry affinity score host same1, matching region0.72, otherwise0.45, hidden travel_tolerance single. This is preference/admission score, not a match home boost. C conservative exact schedule/site ReviewedTransfer certificate, manually attested feasibility between directed windows; unresolved travel attention with same-week non-overlap and different venues, not distance, travel load or jet lag. Explicit doc string says no country/distance/load inference. Separate §15 collision/eligibility and §20 discipline.
- J · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/models.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/models.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/stamina.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/stamina.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/match_engine.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_match_state.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_match_state.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_native_health_transition.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_native_health_transition.py). MatchParticipantContext travel_modifier default 0, [-0.35,+0.35], readiness term0.10 and strength term0.1, three stamina bars, no fourth. Search for travel_modifier across both pinned src returns declaration and only those two consumers, **no producer from previous event, timezone, travel topology or slot**; participant_with_state constructs form/sharpness/fatigue, omits travel (default0). Neither ring displacement helper nor authored timezone area flows to native match/Health input. Health carry no travel fatigue/recovery authority. Existing generic manual modifier can alter initial readiness without persistent attributes, not automatic physical+biological separate load. No new ad hoc numeric simulation to infer unimplemented travel policy. Legacy single travel_tolerance isn't two distinct traits. M1019 skipped location system is not blocker. No match home bonus discovered; host-country opportunity logic is entry/tour context, not proof automatic nationality advantage in rally engine. 
- T4 below scope actual WorldPackageCountryStore, isolated editable synthetic data, zero actual repo edits. T5 component math only.

### T05-4 · CSV preview zatajuje ztrátu země, historické populace, Timezone Area a mění škálu

Nový izolovaný test Python 3.12 na B/C, real WorldPackageCountryStore v TemporaryDirectory. Service blob 7d02826ba390a1b2a32f2d9a982c1929b6ccb838 B=C, storage 06da6f8d0d40c74a49b91a29d744bf88f3518ab8 B=C. Syntetický manifest editable=true, země AAA,BBB se scale v2 1..10 **bez rating_history**, 6 ratingů=4, timeline 1980:500/2020:1000, timezone A. Tři kroky:

| Case B=C | Výsledek |
|---|---|
| vlastní CSV export → preview nezměněného souboru | reject: squash_popularity/access atd. must be integer (export 4.0, parser požaduje int) |
| v exportu ponechán jen AAA, šest rating textů změněno na 4, dry_run=true | ok, summary total1 new0 updated1 unchanged0; uložený dataset přesně nezměněn; **žádný údaj o odstranění BBB nebo změně scale/timeline/timezone** |
| stejný soubor dry_run=false | ok, existuje už jen AAA, scale country_ratings_1_5.v1, timeline                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     2020, timezone None |

Tento výsledek je skutečná změna **izolovaného editovatelného balíčku** přes reálný storage, ne produktová exploatace read-only Official World ani změna skutečného uloženého Runu. Pokud má package rating_history, service správně flat CSV odmítá, což omezuje dopad; nenahrazuje schválený import jiných validních v2 zemí. Přechod z 4/10 na 4/5 změní normalizaci, nejen kosmetiku; navíc ztráta dat může změnit budoucí sampling. API bez mandatory preview binding zvyšuje riziko i po případné UI kontrole. Známý legacy parser integer-only staticky doložen. 
   
### T05-5 · Timezone ring helper funguje, ale není napojen na native sportovní kontext

Python B/C stejný timezone_areas blob 9ad6b5e5b756f15de4fc491f84cc2544669d1cc2. Registry A,B,C,D pozice0–3. D→A=1 forward, A→D=1 backward, A→C=2 tie, B→B=0 none. Source validation rejects unknown/ambiguous topology. Žádné rozhodnutí směr remízy nevnucujeme. J dokládá absence producer travel_modifier a ring usage; pozitivní T05-5 není end-to-end jet lag. 

## FIND-05-004 · P1 · Legacy CSV import může tiše zahodit údaje a změnit význam ratingů

T05-4 reprodukuje ztrátu country/timeline/timezone a změnu scale bez odpovídajícího dry-run summary. Závažný pro data integrity při importu editable source; žádná změna actual World/Run. Nezavádět nový sportovní model. Šablona musí být roundtrip-safe nebo odmítnutá před zápisem, explicitně ukázat smazání i změněný význam. Ověřit actual Admin s local source; chránit snapshoty. (M922, M954–979.)

## FIND-05-005 · P1 · Geografie je authorovaná, ale travel/jet lag se ještě automaticky nesimulují

Částečný základ ring a travel readiness existuje. M996–1008 vyžaduje skutečnou historii transferu, dependent slot/čas, dvě odlišné vrstvy, fatigue/recovery/stamina, ne pouze konstantní default0 a attendance feasibility certificate. Nezaměnit schedule travel warning s fyziologickým účinkem. Přesná calibration je otevřená; absence spojení je implementation gap, ne chyba konkrétního koeficientu.

## PROPOSAL-05-002 · Doporučení (není rozhodnutí)

Před obecným importem preferuji versioned typed staging: source snapshot/fingerprint + explicit changed/deleted fields, typed cell error a validated target; confirm pouze exact reviewed candidate, single audit/Undo. Flat legacy export jasně označit restricted nebo zakázat při nereprezentovatelném source. U travel nejprve uložit dvě geografické hodnoty venue/transfer receipt a match-ready derived context z posledního skutečného commitment/match, bez nového baru či bydliště; teprve poté kalibrovat. C ReviewedTransfer feasibility zůstává samostatný verdict, ne biologický model. Při opravách zachovat Replay historických match receipts.

### Ledger §5.4–5 (IDs pokračují bez změny předchozích)

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-05-0085 | 950 | Hromadný import zemí CSV do editovatelné lokální autority. | PARTIAL | PARTIAL | CSV,T4 | NOT YET AUDITED |
| MA-05-0086 | 950 | Hromadný import populační timeline z CSV. | NOT IMPLEMENTED | NOT IMPLEMENTED | CSV,T4 | NOT YET AUDITED |
| MA-05-0087 | 950 | Import XLSX zemí/populace. | NOT IMPLEMENTED | NOT IMPLEMENTED | R05CSV + CSV | NOT YET AUDITED |
| MA-05-0088 | 950 | Import výhradně editovatelných lokálních Runů/balíčků. | PARTIAL | PARTIAL | CSV | NOT YET AUDITED |
| MA-05-0089 | 952 | Import nepřepisuje built-in/read-only World Package. | IMPLEMENTED | IMPLEMENTED | CSV | NOT YET AUDITED |
| MA-05-0090 | 952 | Import nepřepisuje built-in GitHub Run. | PARTIAL | PARTIAL | R05CSV + CSV | NOT YET AUDITED |
| MA-05-0091 | 954 | Povinný první preview každého importu. | INCORRECT | INCORRECT | CSV | NOT YET AUDITED |
| MA-05-0092 | 956 | Preview zobrazí plánované změny včetně odstranění. | INCORRECT | INCORRECT | CSV,T4 | NOT YET AUDITED |
| MA-05-0093 | 957 | Preview ukáže nalezené chyby. | IMPLEMENTED | IMPLEMENTED | CSV | NOT YET AUDITED |
| MA-05-0094 | 958 | Preview varování a problematické řádky. | PARTIAL | PARTIAL | CSV | NOT YET AUDITED |
| MA-05-0095 | 960 | Zápis až po výslovném potvrzení svázaném s plánem. | INCORRECT | INCORRECT | CSV | NOT YET AUDITED |
| MA-05-0096 | 962 | Oddělený staging před potvrzením. | PARTIAL | PARTIAL | CSV | NOT YET AUDITED |
| MA-05-0097 | 962 | Dry run nezmění balíček (přímý CSV service). | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | T4 | NOT YET AUDITED |
| MA-05-0098 | 962 | Preview platných, platných s warning a chybných řádků. | PARTIAL | PARTIAL | CSV | NOT YET AUDITED |
| MA-05-0099 | 966 | Chyba přesný řádek a sloupec. | PARTIAL | PARTIAL | CSV | NOT YET AUDITED |
| MA-05-0100 | 967 | Chyba zadaná problematická hodnota. | PARTIAL | PARTIAL | CSV | NOT YET AUDITED |
| MA-05-0101 | 968 | Chyba důvod neplatnosti. | IMPLEMENTED | IMPLEMENTED | CSV | NOT YET AUDITED |
| MA-05-0102 | 969 | Chyba očekávaný formát/rozsah/vazbu. | PARTIAL | PARTIAL | CSV | NOT YET AUDITED |
| MA-05-0103 | 970 | Chyba příklad správného zápisu. | NOT IMPLEMENTED | NOT IMPLEMENTED | R05CSV + CSV | NOT YET AUDITED |
| MA-05-0104 | 971 | Chyba doporučený způsob opravy. | PARTIAL | PARTIAL | R05CSV + CSV | NOT YET AUDITED |
| MA-05-0105 | 973 | Oprava buňky v preview a opakovaná validace bez nového upload. | NOT IMPLEMENTED | NOT IMPLEMENTED | R05CSV + CSV | NOT YET AUDITED |
| MA-05-0106 | 975 | Jednoznačné technické opravy jednotlivě/hromadně nabízené Adminem. | NOT IMPLEMENTED | NOT IMPLEMENTED | R05CSV + CSV | NOT YET AUDITED |
| MA-05-0107 | 975 | Žádná tichá změna významu a explicit confirm. | INCORRECT | INCORRECT | T4 | NOT YET AUDITED |
| MA-05-0108 | 977 | Hard errors blokují standardní import. | IMPLEMENTED | IMPLEMENTED | CSV | NOT YET AUDITED |
| MA-05-0109 | 977 | Explicit import jen platných při splněných referencích. | NOT IMPLEMENTED | NOT IMPLEMENTED | CSV | NOT YET AUDITED |
| MA-05-0110 | 977 | Neplatný partial import vysvětlí konkrétní vazby. | NOT IMPLEMENTED | NOT IMPLEMENTED | CSV | NOT YET AUDITED |
| MA-05-0111 | 979 | Atomický potvrzený zápis schváleného výsledku. | PARTIAL | PARTIAL | CSV | NOT YET AUDITED |
| MA-05-0112 | 979 | Jedna potvrzená importní dávka jeden auditní záznam. | NOT IMPLEMENTED | NOT IMPLEMENTED | R05CSV + CSV | NOT YET AUDITED |
| MA-05-0113 | 979 | Jedna dávka jeden Undo krok. | NOT IMPLEMENTED | NOT IMPLEMENTED | R05CSV + CSV | NOT YET AUDITED |
| MA-05-0114 | 979 | Chybné či přeskočené řádky zachované v error přehledu. | PARTIAL | PARTIAL | CSV | NOT YET AUDITED |
| MA-05-0115 | 981 | Libovolné mapování sloupců, úplné doménové validace a design editoru otevřené. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-05-0116 | 985 | Podporované vnitřní oblasti země mohou být přiřazeny do obou vrstev. | NOT IMPLEMENTED | NOT IMPLEMENTED | R05TRAVEL + Z | NOT YET AUDITED |
| MA-05-0117 | 987 | Travel Region pro fyzickou cestovní vzdálenost/náročnost. | PARTIAL | PARTIAL | Z,E | NOT YET AUDITED |
| MA-05-0118 | 988 | Timezone Area pro biologický posun a jet lag. | PARTIAL | PARTIAL | Z,J | NOT YET AUDITED |
| MA-05-0119 | 990 | Fyzicky dlouhý přesun může být malý timezone posun a naopak. | PARTIAL | PARTIAL | Z | NOT YET AUDITED |
| MA-05-0120 | 990 | Turnaj přebírá obě hodnoty z hostitelské oblasti/venue. | NOT IMPLEMENTED | NOT IMPLEMENTED | Z,J | NOT YET AUDITED |
| MA-05-0121 | 992 | Vzdálenost ne v km, hrubý počet Travel Region přechodů. | NOT IMPLEMENTED | NOT IMPLEMENTED | E,J | NOT YET AUDITED |
| MA-05-0122 | 992 | Počet oblastí World Package, ne globální konstanta. | IMPLEMENTED | IMPLEMENTED | Z | NOT YET AUDITED |
| MA-05-0123 | 994 | První a poslední timezone oblast sousedí. | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | T5 | NOT YET AUDITED |
| MA-05-0124 | 994 | Nejkratší posun po ring. | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | T5 | NOT YET AUDITED |
| MA-05-0125 | 994 | Směr cesty se uchová v displacement. | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | T5 | NOT YET AUDITED |
| MA-05-0126 | 994 | Biologicky odlišný východ/západ, možnost vyšší east load. | NOT IMPLEMENTED | NOT IMPLEMENTED | J | NOT YET AUDITED |
| MA-05-0127 | 996 | Jet lag podle posledního známého turnaje/zápasu a odstupu. | NOT IMPLEMENTED | NOT IMPLEMENTED | J | NOT YET AUDITED |
| MA-05-0128 | 996 | S delším odstupem slábne až do nuly. | NOT IMPLEMENTED | NOT IMPLEMENTED | J | NOT YET AUDITED |
| MA-05-0129 | 996 | Neznámá minulá poloha = aklimatizovaný. | PARTIAL | PARTIAL | J | NOT YET AUDITED |
| MA-05-0130 | 996 | Přesný časový práh slábnutí otevřený. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-05-0131 | 998 | Každý proveditelný inter-edition transfer automaticky Low/Medium/High Travel Load. | NOT IMPLEMENTED | NOT IMPLEMENTED | E,J | NOT YET AUDITED |
| MA-05-0132 | 998 | Travel Load z hrubé vzdálenosti a času mezi posledním/prvním slotem. | NOT IMPLEMENTED | NOT IMPLEMENTED | E,J | NOT YET AUDITED |
| MA-05-0133 | 998 | Travel Load není permanentní player attribute ani 4. stamina bar. | PARTIAL | PARTIAL | J | NOT YET AUDITED |
| MA-05-0134 | 998 | Jednotlivé lety se v první verzi nesimulují. | IMPLEMENTED | IMPLEMENTED | R05TRAVEL + J | NOT YET AUDITED |
| MA-05-0135 | 1002 | Krátkodobý Travel Load přidá Fatigue. | NOT IMPLEMENTED | NOT IMPLEMENTED | J | NOT YET AUDITED |
| MA-05-0136 | 1003 | Travel Load omezí recovery. | NOT IMPLEMENTED | NOT IMPLEMENTED | J | NOT YET AUDITED |
| MA-05-0137 | 1004 | Travel Load sníží start všech tří stamina bars. | PARTIAL | PARTIAL | J | NOT YET AUDITED |
| MA-05-0138 | 1005 | Travel Load přechodný, odeznívá restem. | NOT IMPLEMENTED | NOT IMPLEMENTED | J | NOT YET AUDITED |
| MA-05-0139 | 1006 | Travel Load sám nepřepisuje trvalé attributes. | PARTIAL | PARTIAL | J | NOT YET AUDITED |
| MA-05-0140 | 1008 | Fyzický Travel Load a biologický jet lag oddělené vrstvy. | NOT IMPLEMENTED | NOT IMPLEMENTED | J | NOT YET AUDITED |
| MA-05-0141 | 1008 | Hodnoty, hranice, decay a dopad kalibrace později. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-05-0142 | 1010 | Prozatímní dvě oddělené individuální predispozice. | NOT IMPLEMENTED | NOT IMPLEMENTED | J | NOT YET AUDITED |
| MA-05-0143 | 1012 | Jet Lag Resistance. | NOT IMPLEMENTED | NOT IMPLEMENTED | J | NOT YET AUDITED |
| MA-05-0144 | 1013 | Travel Resilience. | NOT IMPLEMENTED | NOT IMPLEMENTED | J | NOT YET AUDITED |
| MA-05-0145 | 1015 | Vysoká predispozice neznamená bezchybnou reakci. | NOT IMPLEMENTED | NOT IMPLEMENTED | R05TRAVEL + J | NOT YET AUDITED |
| MA-05-0146 | 1015 | Publicity, stochastic relation to form/fatigue/recovery později. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-05-0147 | 1017 | Přesné prahy/vzorce, směry, travel topology, síla, detail flights/visa otevřené. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-05-0148 | 1019 | Origin Area/Home Base/current location, return home, multi-base a AI pobytu odložené. | IMPLEMENTED | IMPLEMENTED | R05TRAVEL + J | NOT YET AUDITED |
| MA-05-0149 | 1021 | Bez automatického sportovního domácího bonusu pouze podle národnosti a host country. | IMPLEMENTED | IMPLEMENTED | E,J | NOT YET AUDITED |
| MA-05-0150 | 1021 | Budoucí individuálně pozitivní/negativní home effect nerozhodnutý. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |

### Doplněná evidence 23.12. 15:08 CET · legacy cohort comparison

[§22 TAL](chapter_22.md) a [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_prospect_materialization_service.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_prospect_materialization_service.py) (blob 034c769eaf83f9a6a7b060b16d0f7c59f6dc2d33 B=C). MA-05-0072/73/76/77: legacy materializer skutečně uloží cohort_forecast před generováním s review/source/policy fingerprints, expected band counts a report porovná s materialized actual. Native calendar cohort payload ho neobsahuje; legacy fallback jasně conditional on materialized count. Stavy PARTIAL zůstávají, zpřesněna dřívější evidence, T05-1 a oddělený annual planner scalar gap zůstávají. Žádné nové měření.

## R05 · Došetření všech 19 zbývajících zaznamenaných položek

**R05DATA.** Kontrola přesných stromů B/C, skutečné soubory pod [B official_fax_world](https://github.com/Jasmetk0/squash-tour-beta/tree/fa4cd02dc5227768f75b3d12d3501a40ded30a68/config/world_packages/official_fax_world) · [C](https://github.com/Jasmetk0/squash-tour-beta/tree/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/config/world_packages/official_fax_world). `world.json` explicitně official built_in active editable=false v1. V directory jsou přesně 4 country.json a 4 population.json; přečteny všechny na obou pinech, identické hodnoty:

| Country | Explicitní roky populace B/C | 2020 | flag_asset |
|---|---|---:|---|
| BOG | pouze 2020 | 48 566 934 | null |
| GER | pouze 2020 | 169 702 055 | null |
| HUN | pouze 2020 | 32 407 718 | null |
| POL | pouze 2020 | 31 584 129 | null |

4 × 1/96 explicitních let 1955–2050, tedy 380 chybějících authorovaných řadových hodnot v této 4-country sadě, ne 380 zemí a ne nuly. Resolver P nadále může použít fallback, ale data defaultu M895 nejsou kompletní (0002 INC pro tento konkrétní checked-in balíček). Čtyři null neprokazují, že nikde není generická ikona nebo emoji, ale skutečné country flag assets zde nejsou a §10 U zobrazil country codes, ne úplnou match/competition/flag authority; P 0007. Neplést s odděleným interním D06 FAX v0.3 fixture/roster 1040, nevyvozovat, že uživatelovy budoucí balíčky mají stejná data. Navrhujeme explicitní rozlišení fixture Official a verze skutečně schválené pro UI/PA. N stale review guard ([C L398–405](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/native_calendar_cohort_service.py#L398-L405), §9 proposal revalidation), ne výrazné upozornění pro existující již narozenou kohortu po nové authorované populaci; P 0018. D/R a G skutečné odvozené count/weight a environment, search B/C po názvech odvozených metrik neukázal typed branch-current Competitive Depth/Discovery/Conversion/Strength authority. Viewer [C public projection](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/viewer_people_read_model.py#L161-L182) aktuální roster counts, B navíc average internal OVR (nepřípustně veřejné §10); P pro depth/strength jako základ agregace, ne plná definice. N pro vlastní derived discovery/conversion rates, nikoliv tvrzení že neexistují žádná prospect/pro rozhodnutí (§9). T05-1/2/3 jsou přesnější důkazy rozdílů.

**R05CSV.** [CountriesService B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/countries_service.py#L105-L247) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/countries_service.py#L105-L247) pouze CSV, řádkové errors s formátem typu "exactly 3 uppercase letters"/"must be an integer", žádná příkladová hodnota nebo doporučená konkrétní oprava, P pro stručný očekávaný formát jako částečnou radu, N pro příklad a in-preview repair/revalidate/bulk technical fix. T05-4 již ukázal semantickou ztrátu history a missing row při replace. Manifest guard odmítá read-only package, ale zvláštní built-in GitHub Run registry chybí (§3/24); P pro ochranu, ne provedeno skutečné přepsání GitHub Run. Atomic storage swap je užitečný, není audit log nebo jeden Undo krok; N oba. §8 Undo generic absence. Neopakovat T05-4.

**R05TRAVEL.** Z má geography layers a Country effective_travel_region, no typed subcountry origin/venue dual assignment. N, nikoli odvozená nemožnost v budoucnu. J/E a §11 R11RES skutečně neobsahují detailní location/flight simulator, ani jej Master pro first PA nepožaduje; 0134/0148 I pro respekt omezení scope, ne Travel Load PASS. Dvě predispozice chybějí, jeden legacy travel_tolerance není jejich dvě hodnoty a nepodporuje explicitní nedokonalou reakci (0145 N jako provisional, žádný nový gate). §13 C reviewed transfer je ručně doložená authority feasibility nikoli automatická fatigue/recovery producer.

**Reconciliation fyzických lokátorů:** M936 je nadpis/úvod k pipeline M938 (0051–74), M964 úvod detailům chyb M966–71 (0097–104), M1000 úvod účinkům Travel Load M1002–06 (0135–139); již existující ID, žádný nový požadavek či přepočet. M985 správný alias 0049, ne 0050 (opravena chybná starší reference, význam beze změny). Všech 135 evidovaných E posouzeno na obou pinech; stále oddělit semantickou atomizaci cross-chapter od úplnosti řádků. Bez nového testu/V.
