# §15 · Přihlášky, kvalifikace a losy — první dílčí dávka

[Osnova](chapter_index.md) · [Metodika](README.md) · [§6](chapter_06.md) · [§13](chapter_13.md) · [§14](chapter_14.md)

23. 12. 2026. B fa4cd02dc5227768f75b3d12d3501a40ded30a68, C ae7f73098186bfb709db4db2ce9c1b5c27e51ef3. První výřez §15.1–2 (entries, kapacita/seed) + předběžná evidence §15.6. Nedoplňujeme tiché sportovní předpoklady. D02 je novější než obecný M2871 pro ATP: verze šablony určuje historické kvalifikační nasazení, výjimky zvlášť, nikoli obecné dvojnásobné nasazení pro FAX. Nezaměnit test jednotlivé komponenty s uživatelskou kariérní cestou.

## Důkazy

- TM · [B EditionEntryTiming](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/edition_entry_timing.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/edition_entry_timing.py). Explicitní Main open, Main default 2, Q navazuje 1, Final commitment default Q close. Rozlišuje completed-data week Main close−1 od publication week Main close podle M2692 a §18.1; nic se nemění v původním sportovním kontraktu. Override ověřuje čas před play, existující ranking autoritu až další binding; nepředpokládat každý override je bezpečně publikovaný. C rozšířil explicitní prestart positions a notice, draw after entry, historický publication před startem. [§6/T06-1](chapter_06.md) obě verze odmítají Entry Timing inspect pro jinak validní label 2000; C [automatic_entry_plan._edition_position](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/automatic_entry_plan.py#L111-L138) také očekává dvě dlouhé sezony; nový statický bod bez nového běhu. T14-1 další problém sezonních bodů s jednoletým štítkem.
- EF · [B TournamentEntryFieldResolver](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/entry_field.py#L353-L392) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/entry_field.py), B [repair_pre_draw](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/entry_field.py#L510-L595). Initial Main jen main-window seřazené podle frozen TRS; zbývající main-window + late-Q vstup do jednoho Q pool, ranking ordered; cut a reserve. Při withdrawal nejlepší Q/reserve promotion s nezměněnou capacity a fingerprintem původního fieldu; všechna requested withdrawals kanonicky, opakování no-op. [Testy B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/domain/test_tournament_entry_field.py) obsahují late priority, Q backfill, více současných withdrawal a NR; bez opakovaného běhu. Entry Field neřeší celý lifecycle WC/LL ani disciplinární dostupnost.
- PRT · [C portfolio](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/entry_portfolio.py#L145-L247): frozen inputs, complete canonical key set, pozice identity, score-based priority, hold lock, status confirmed/provisional/withdrawn, withdrawal před final commitment, re-entry nová application identity, attention pro přesné match collision, travel nebo still competing. Priorities rezervují existující potvrzené/uzamčené/closed aplikace; odlišná pozdější nabídka nemění existující confirmed preference v této specifické funkci. To nemusí znamenat zákaz explicitního withdrawal jinudy. [C portfolio testy](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/domain/tournaments/test_entry_portfolio.py) pokrývají pořadí vyhodnocení, lock s potvrzením, same week vs actual conflict. B nemá stejnou portfolio cestu; nativní C code nelze vydávat za B. Discipline sankce, individual eligibility, late withdrawal a jejich audit dále v §20 a dalších §15 oddílech.
- WC · [B/C definitive assignment](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/definitive_wild_card_assignment.py) a odpovídající [testy](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/domain/test_definitive_wild_card_assignment.py); C další Q WC. Detaily RWC, vazby na roster a fyzické slots vyžadují navazující §15.8–13, nevyvozujeme je ze jména.
- CAP · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/entry_field.py#L52-L138) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/entry_field.py#L52-L138) power-of-two 2..128, auto next pow2, BYE=capacity−entrants, <2 a >128 odmítnutí; explicitní fixed participant geometry se týká skupin/Finals. [B/C diagnostics](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/bracket_diagnostics.py#L35-L103) nezávislé warnings odd count, >half BYE opening, >64; výpočet property mimo persisted field identity. [B/C Admin field API](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_tournament_entry_fields.py#L34-L111) přijímá přímo capacity model, review fingerprint nebo starší explicitní stage. Neprokazuje, že Admin nemusí ručně určovat geometrii ve všech normálních cestách ani že načítání diagnostiky pokryje reálné pozdější situace. [B seed count](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/draw_input_authority.py#L40-L100) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/draw_input_authority.py#L40-L100) canonical main formula, Q rovnoměrné sekce, explicitní v12 padding (nelze reinterpretovat old draw). Skutečné seed count dle obsazených direct/WC vs placeholderů se posoudí s Q slot pravidly.
- QX · §13 QX a [#2292](https://github.com/Jasmetk0/squash-tour-beta/pull/2292) přesný W61 same-week/cross-week kontrolní neutral 35/39 matches s 16 focused passes na předkovi C. Kvalifikační sekce pro počty 6/12 s BYE jsou možné podle doložené geometry; 18 geometrií zkompilováno neznamená odehrání všech. C [W52 cross-week test](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_native_qmain_cross_week.py) je zdrojový test, ne nové spuštění na C. Cílené #2258 11+11 syntetických KO variant na K mají oddělené piny, historické ATP seed výjimky nejsou plošná FAX změna. Tím není potvrzen každý aktuální ATP zdroj.
- PUB · §13 T13-1/2 prokázal, že generic Saved Viewer Calendar zveřejní interní event navzdory budoucímu notice, ale C nativní Viewer kontroluje public transitions. Nevyvozovat z toho automaticky leakage hráčské AI. Reálné slot-start decisions se ověřují odděleně.

## FIND-15-001 · P1 · Priority přihlášek a historická pravidla nejsou čistá technická úspora

[C PRT](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/entry_portfolio.py#L145-L221) zachovává potvrzené rozhodnutí a priority předchozích zavřených edic, pokud již nejsou v openings, a přeskakuje occupied čísla při výpočtu nových priorit. To je přímo relevantní rozbor #2391 66e8b99e, jehož report navrhuje z výsledku Entry odstranit neaktivní historické řádky kvůli kvadratickému růstu. [Report](https://github.com/Jasmetk0/squash-tour-beta/blob/66e8b99e83e2922310db34bf927dca763dfdb5e8/docs/testing/GEN2_LONG_CAREER_MEMORY_20261223.md#L155-L170) sám výslovně říká, že se změní čísla priorit. Není prokázáno, že tyto historické priority mají být podle Masteru odstraněny, ani že každý priority number ovlivní sportovní výsledek; zároveň změna čísel mění uložený příkaz, replay proof a potentially pořadí volby. Nepovažovat za hotovou opravu, není součástí tohoto auditu.

**PROPOSAL-15-001 (vlastní názor):** zachovat nynější behavior a evidence prioritu, nejdřív zkoumat delta/immutable historical records + odvozenou množinu již obsazených priority indexů s přesným reproducibility testem. Pokud vlastník chce změnit význam priority (např. jen aktivní kalendářový horizont), je to nová výslovná sportovní/formátová verze. Nezahazovat staré zápasy nebo historické entry records, neopravovat zveřejněnou historii. Současný potencionální růst může být blocker 25-sezonního FAX, ale 63 GB a limit kolem S7 jsou projekce #2391, ne skutečné dokončené dlouhé simulace.

## FIND-15-002 · P1 · Earth jednoletý season identifikátor ve vstupu dalších entry služeb

Viz T06-1 a T14-1: validní W52 O1 season label 2000 odmítají Entry Timing i file-backed Category points. V C automatic_entry_plan._edition_position navíc parsuje dvě celé YYYY/YYYY složky a následující rok +1. Kód staticky dokládá stejnou bariéru pro generický jednoletý event, nikoli nové neprovedené selhání konkrétní nativní ATP kariéry. Nativní helper na syntetické W52 Q/Main má pozitivní testy s dlouhým season labelem. Doporučení §6: společný RunWeekPosition / season index, label pouze zobrazení, compatibility historie zvlášť.


## Inventura (první dílčí dávka §15.1–2)

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-15-0001 | 2663 | Každý turnaj vlastní entry pravidla a uzávěrky | PARTIAL | PARTIAL | TM | Ø |
| MA-15-0002 | 2663 | Vlastní priority listy/Q/MD/náhrady | PARTIAL | PARTIAL | EF WC | Ø |
| MA-15-0003 | 2667 | Main Entry Window přihláška na celý turnaj | PARTIAL | PARTIAL | TM EF | Ø |
| MA-15-0004 | 2668 | Následné Qualification Entry Window dovolí další přihlášky | PARTIAL | PARTIAL | TM EF | Ø |
| MA-15-0005 | 2668 | Již zařazení smí odstoupit v Q entry okně | PARTIAL | PARTIAL | EF PRT | Ø |
| MA-15-0006 | 2670 | Main window hráč mimo MD automaticky zůstane Q nebo reserve | IMPLEMENTED | IMPLEMENTED | EF | Ø |
| MA-15-0007 | 2670 | Q nemusí znovu potvrdit; pokud nechce, odhlásí se | PARTIAL | PARTIAL | EF PRT | Ø |
| MA-15-0008 | 2672 | Po uzavření Q souvislý priority list dle TRS | PARTIAL | PARTIAL | EF | Ø |
| MA-15-0009 | 2674 | Direct Main odděleně od Q a reserves | IMPLEMENTED | IMPLEMENTED | EF | Ø |
| MA-15-0010 | 2675 | Q pořadí | IMPLEMENTED | IMPLEMENTED | EF | Ø |
| MA-15-0011 | 2676 | Below Q cut pořadí | IMPLEMENTED | IMPLEMENTED | EF | Ø |
| MA-15-0012 | 2678 | Před cutoff uvolněné MD místo nejvýše oprávněný Q hráč | PARTIAL | PARTIAL | EF | Ø |
| MA-15-0013 | 2680 | Late Q přihláška podle rankingové priority v Q | IMPLEMENTED | IMPLEMENTED | EF | Ø |
| MA-15-0014 | 2680 | Late Q nemá původní direct acceptance | IMPLEMENTED | IMPLEMENTED | EF | Ø |
| MA-15-0015 | 2680 | Late Q může mít přednost při pozdějším MD promotion | IMPLEMENTED | IMPLEMENTED | EF | Ø |
| MA-15-0016 | 2682 | Právě jeden Tournament Ranking Snapshot pro aktivní proces | PARTIAL | PARTIAL | TM EF | Ø |
| MA-15-0017 | 2684 | TRS pro rozdělení MD/Q/reserves | IMPLEMENTED | IMPLEMENTED | EF | Ø |
| MA-15-0018 | 2685 | TRS pro všechny včetně late Q | IMPLEMENTED | IMPLEMENTED | EF | Ø |
| MA-15-0019 | 2686 | TRS pro náhrady | PARTIAL | PARTIAL | EF WC | Ø |
| MA-15-0020 | 2687 | TRS pro seed MD/Q | PARTIAL | PARTIAL | CAP EF | Ø |
| MA-15-0021 | 2688 | TRS pro rankingová kritéria LL | NOT YET AUDITED | NOT YET AUDITED | §15.8 | Ø |
| MA-15-0022 | 2690 | Novější ranking automaticky TRS nenahradí | PARTIAL | PARTIAL | EF | Ø |
| MA-15-0023 | 2690 | Reopen Entry Process explicitně nový TRS, starý historie | NOT YET AUDITED | NOT YET AUDITED | mimo PA M2302 | Ø |
| MA-15-0024 | 2692 | Default completed-data Main Closing−1 | IMPLEMENTED | IMPLEMENTED | TM | Ø |
| MA-15-0025 | 2692 | Ranking publication v Main Closing bez posunu data | IMPLEMENTED | IMPLEMENTED | TM | Ø |
| MA-15-0026 | 2692 | Admin jiný existující ranking snapshot explicitně | PARTIAL | PARTIAL | TM EF | Ø |
| MA-15-0027 | 2696 | Default Main window 2 weeky | IMPLEMENTED | IMPLEMENTED | TM | Ø |
| MA-15-0028 | 2697 | Q ihned následuje, default 1 week | IMPLEMENTED | IMPLEMENTED | TM | Ø |
| MA-15-0029 | 2698 | Po entry oknech stabilizace a příprava draw | PARTIAL | PARTIAL | TM | Ø |
| MA-15-0030 | 2699 | Délky a weeks měnitelné Edition-specific | PARTIAL | PARTIAL | TM | Ø |
| MA-15-0031 | 2703–2708 | Referenční příklad W13–14 Main, W15 Q, W19 draw, W20 play | PARTIAL | PARTIAL | TM | Ø |
| MA-15-0032 | 2710 | Po vyčerpání LL oslovit below-Q cut dostupné | NOT YET AUDITED | NOT YET AUDITED | §15.8 | Ø |
| MA-15-0033 | 2710 | Náhradníci ve stejném TRS pořadí | NOT YET AUDITED | NOT YET AUDITED | §15.8 | Ø |
| MA-15-0034 | 2710 | Nedostupný/odmítající přeskočen | NOT YET AUDITED | NOT YET AUDITED | §15.8 | Ø |
| MA-15-0035 | 2712 | Přímý entrant nemá aktivní WC badge | PARTIAL | PARTIAL | WC | Ø |
| MA-15-0036 | 2712 | Nepotřebovanou WC přidělit jinému nebo nevyužít | PARTIAL | PARTIAL | WC | Ø |
| MA-15-0037 | 2714 | Uvolněná WC nejprve uložené pořadí dostupné RWC | PARTIAL | PARTIAL | WC | Ø |
| MA-15-0038 | 2714 | RWC Available až do skutečného využití/withdrawal/ztráty eligibility | PARTIAL | PARTIAL | WC | Ø |
| MA-15-0039 | 2714 | Po vyčerpání RWC příslušný zdroj náhrady | NOT YET AUDITED | NOT YET AUDITED | §15.8 | Ø |
| MA-15-0040 | 2716 | Při direct acceptance odebrat WC a pokračovat RWC | PARTIAL | PARTIAL | WC | Ø |
| MA-15-0041 | 2716 | Aktivní badge direct, původní WC trvale v historii | PARTIAL | PARTIAL | WC | Ø |
| MA-15-0042 | 2716 | Definitivní WC/RWC implicitní přijetí bez extra akce | PARTIAL | PARTIAL | WC | Ø |
| MA-15-0043 | 2718 | Souběžné změny WC/RWC/direct promotion atomicky ze společného stavu | PARTIAL | PARTIAL | WC | Ø |
| MA-15-0044 | 2718 | Technické pořadí nemění příjemce a prioritu | PARTIAL | PARTIAL | WC | Ø |
| MA-15-0045 | 2720 | Historický application objekt nikoli přepis buňky hráče | PARTIAL | PARTIAL | EF PRT | Ø |
| MA-15-0046 | 2720 | Application identity hráče a Edition | IMPLEMENTED | IMPLEMENTED | EF | Ø |
| MA-15-0047 | 2720 | Application uchová čas vzniku | PARTIAL | PARTIAL | EF PRT | Ø |
| MA-15-0048 | 2720 | Application uchová původ rozhodnutí | PARTIAL | PARTIAL | EF PRT | Ø |
| MA-15-0049 | 2720 | Historie změn stavu | PARTIAL | PARTIAL | EF PRT | Ø |
| MA-15-0050 | 2720 | Přesný konečný katalog názvů otevřený | UNDECIDED | UNDECIDED | M | Ø |
| MA-15-0051 | 2722 | Viewer jen tehdy veřejné stavy application/list | PARTIAL | PARTIAL | PUB | Ø |
| MA-15-0052 | 2722 | Admin interní stav, status history a Audit Log | PARTIAL | PARTIAL | EF PRT | Ø |
| MA-15-0053 | 2724 | Po každém úspěšném entry slotu publikovat předběžný list | NOT YET AUDITED | PARTIAL | PRT | Ø |
| MA-15-0054 | 2724 | Skryté kandidátní rozhodnutí předehra | PARTIAL | PARTIAL | PRT | Ø |
| MA-15-0055 | 2724 | Publikace není automaticky final commitment | PARTIAL | PARTIAL | PRT | Ø |
| MA-15-0056 | 2724 | Viewer pravdivě označí provisional | PARTIAL | PARTIAL | PUB | Ø |
| MA-15-0057 | 2726 | Všechny AI ve slotu čtou stejný frozen snapshot | NOT YET AUDITED | PARTIAL | PRT | Ø |
| MA-15-0058 | 2726 | Pozdější technický hráč nečte dřívějšího z téhož slotu | NOT YET AUDITED | PARTIAL | PRT | Ø |
| MA-15-0059 | 2726 | Kandidáti aplikováni společně až na konci slotu | NOT YET AUDITED | PARTIAL | PRT | Ø |
| MA-15-0060 | 2728 | AI společně porovnává známé možnosti | NOT YET AUDITED | PARTIAL | PRT PUB | Ø |
| MA-15-0061 | 2728 | AI může ponechat/přidat/odebrat provisional | NOT YET AUDITED | PARTIAL | PRT | Ø |
| MA-15-0062 | 2728 | AI může měnit priority | NOT YET AUDITED | PARTIAL | PRT | Ø |
| MA-15-0063 | 2728 | Nezávislé turnaje nehodnotit izolovaně technickým pořadím | NOT YET AUDITED | PARTIAL | PRT | Ø |
| MA-15-0064 | 2728 | Přesné AI váhy a kalibrace otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-15-0065 | 2730 | AI neopomíjí Unranked | NOT YET AUDITED | NOT YET AUDITED | PRT | Ø |
| MA-15-0066 | 2730 | Unranked bodový přínos nula | PARTIAL | PARTIAL | §13 LC | Ø |
| MA-15-0067 | 2730 | Unranked prestiž/prize/title/reprezentace motivace | NOT YET AUDITED | NOT YET AUDITED | PRT | Ø |
| MA-15-0068 | 2730 | Přesné motivační váhy otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-15-0069 | 2732 | Bez pevného počtu provisional či podmíněných přihlášek | NOT YET AUDITED | PARTIAL | PRT | Ø |
| MA-15-0070 | 2732 | Skutečné závazky dle dostupnosti/travel/discipline | NOT YET AUDITED | PARTIAL | PRT §20 | Ø |
| MA-15-0071 | 2734 | Kolidující přihlášky dočasně povoleny | NOT YET AUDITED | PARTIAL | PRT | Ø |
| MA-15-0072 | 2736 | Dvě MD po Main close = pozdní konflikt | NOT YET AUDITED | PARTIAL | PRT | Ø |
| MA-15-0073 | 2737 | Ani jedna MD lze řešit v Q window | NOT YET AUDITED | PARTIAL | PRT | Ø |
| MA-15-0074 | 2738 | MD v jedné akci, v Q window opustit druhou | NOT YET AUDITED | PARTIAL | PRT | Ø |
| MA-15-0075 | 2739 | Závažnost po deadline roste podle prodlení/škody | NOT YET AUDITED | NOT YET AUDITED | §20 | Ø |
| MA-15-0076 | 2741 | Upozornit a vyzvat k řešení závazku | NOT YET AUDITED | PARTIAL | PRT | Ø |
| MA-15-0077 | 2741 | Rozhoduje skutečný čas/travel, ne week lock | NOT YET AUDITED | PARTIAL | PRT | Ø |
| MA-15-0078 | 2741 | Rychlé withdrawal méně závažné než no-show | NOT YET AUDITED | NOT YET AUDITED | §20 | Ø |
| MA-15-0079 | 2741 | Více samostatných provinění možné | NOT YET AUDITED | NOT YET AUDITED | §20 | Ø |
| MA-15-0080 | 2741 | Engine automaticky nezachraňuje předem prioritní turnaj | NOT YET AUDITED | PARTIAL | PRT | Ø |
| MA-15-0081 | 2741 | Sankce historicky verzované, detail otevřený | NOT YET AUDITED | NOT YET AUDITED | §20 | Ø |
| MA-15-0082 | 2743 | Final Commitment odlišuje provisional/confirmed bez week lock | PARTIAL | PARTIAL | TM PRT | Ø |
| MA-15-0083 | 2745 | Default commitment konec Q window | IMPLEMENTED | IMPLEMENTED | TM | Ø |
| MA-15-0084 | 2745 | Admin může Edition deadline změnit | PARTIAL | PARTIAL | TM | Ø |
| MA-15-0085 | 2745 | Odhlášení zůstává možné po commitment | NOT YET AUDITED | NOT YET AUDITED | PRT §20 | Ø |
| MA-15-0086 | 2745 | Dřívější konflikt dvou MD zůstane již po Main close | NOT YET AUDITED | PARTIAL | PRT | Ø |
| MA-15-0087 | 2747–2752 | Jednorázová Manual změna a lock do termínu, provenance a audit | NOT YET AUDITED | PARTIAL | PRT | Ø |
| MA-15-0088 | 2754 | Eligibility/sankční prahy/detaily AI a cutoffs otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-15-0089 | 2756 | Admin může výslovně WC libovolného hráče s vysvětlením | PARTIAL | PARTIAL | WC | Ø |
| MA-15-0090 | 2756 | Admin WC neobchází integritu/kapacitu/match input | PARTIAL | PARTIAL | WC | Ø |
| MA-15-0091 | 2756 | WC AI dle konfigurace, váhy kalibrace | PARTIAL | PARTIAL | WC | Ø |
| MA-15-0092 | 2756 | Aktivní žádost hráče o WC pozdější možnost | UNDECIDED | UNDECIDED | M | Ø |
| MA-15-0093 | 2758 | AI navrhne RWC pořadí a důvody | NOT YET AUDITED | NOT YET AUDITED | WC | Ø |
| MA-15-0094 | 2758 | Admin může RWC pořadí změnit | PARTIAL | PARTIAL | WC | Ø |
| MA-15-0095 | 2758 | RWC podle uloženého pořadí a dostupnosti | PARTIAL | PARTIAL | WC | Ø |
| MA-15-0096 | 2758 | Změny RWC historicky auditované | PARTIAL | PARTIAL | WC | Ø |
| MA-15-0097 | 2762 | Klasický pavouk kapacita 2,4,8,16,32,64,128 | IMPLEMENTED | IMPLEMENTED | CAP | Ø |
| MA-15-0098 | 2764 | Kapacita max128, 256 se nesimuluje | IMPLEMENTED | IMPLEMENTED | CAP | Ø |
| MA-15-0099 | 2764 | 129+ skutečných MD účastníků blokováno | IMPLEMENTED | IMPLEMENTED | CAP | Ø |
| MA-15-0100 | 2766 | Běžný workflow autokapacita nejmenší pow2 | PARTIAL | PARTIAL | CAP | Ø |
| MA-15-0101 | 2766 | BYE explicitně capacity−entrants | IMPLEMENTED | IMPLEMENTED | CAP | Ø |
| MA-15-0102 | 2766 | 13→16+3 BYE, 28→32+4 BYE | IMPLEMENTED | IMPLEMENTED | CAP | Ø |
| MA-15-0103 | 2768 | Kapacita po založení neměnná přes withdrawal | IMPLEMENTED | IMPLEMENTED | EF CAP | Ø |
| MA-15-0104 | 2768 | Neobsazené místo jako BYE | PARTIAL | PARTIAL | CAP | Ø |
| MA-15-0105 | 2770–2772 | Default count min(real players,max(1,cap/4)) | PARTIAL | PARTIAL | CAP | Ø |
| MA-15-0106 | 2774 | Ruční kapacita/seed override není běžná cesta, musí být explicitní auditovaná | PARTIAL | PARTIAL | CAP | Ø |
| MA-15-0107 | 2776 | Neobvyklý validní bracket vede jen warning, ne blocker | IMPLEMENTED | IMPLEMENTED | CAP | Ø |
| MA-15-0108 | 2780 | Lichý MD count vždy warning+vysvětlení | IMPLEMENTED | IMPLEMENTED | CAP | Ø |
| MA-15-0109 | 2781 | Více než polovina R1 zápasů s BYE warning | IMPLEMENTED | IMPLEMENTED | CAP | Ø |
| MA-15-0110 | 2782 | Více než 64 skutečných MD entrantů warning | IMPLEMENTED | IMPLEMENTED | CAP | Ø |
| MA-15-0111 | 2783 | Více warningů současně a samostatný stabilní kód | IMPLEMENTED | IMPLEMENTED | CAP | Ø |
| MA-15-0112 | 2784 | Odvozená diagnostika mimo fingerprint a historii | IMPLEMENTED | IMPLEMENTED | CAP | Ø |
| MA-15-0113 | 2786 | Rozšířené metriky asymetrie odloženy; ne skrytý zákaz | UNDECIDED | UNDECIDED | M | Ø |
| MA-15-0114 | 2792–2798 | Cap 2/4/8/16/32/64/128 → seed 1/1/2/4/8/16/32 | IMPLEMENTED | IMPLEMENTED | CAP | Ø |
| MA-15-0115 | 2871 D02 | Klasické Q seedy dle obecného vzorce, ATP podle verzované schválené šablony | PARTIAL | PARTIAL | CAP QX; další PR zvlášť | Ø |

Dílčí vzorek 115 ID, 109 účinných, B 76 / C 95 posouzených. Další volné ID MA-15-0116. Pokračovat §15.3–15.14 (idealizované sloty, BYE, Q, skupiny, LL, withdrawals a freeze, edit/regenerate draw, invariants); doplnit kombinované řádky §15.1–2 a přímé evidence. Nejde o úplnou inventuru §15.
