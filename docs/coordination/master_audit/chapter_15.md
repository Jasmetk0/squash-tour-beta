# §15 · Přihlášky, kvalifikace a losy — dvě dílčí dávky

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
| MA-15-0021 | 2688 | TRS pro rankingová kritéria LL | IMPLEMENTED | IMPLEMENTED | LL | Ø |
| MA-15-0022 | 2690 | Novější ranking automaticky TRS nenahradí | PARTIAL | PARTIAL | EF | Ø |
| MA-15-0023 | 2690 | Reopen Entry Process explicitně nový TRS, starý historie | NOT IMPLEMENTED | NOT IMPLEMENTED | R15A v72 future reopen | Ø |
| MA-15-0024 | 2692 | Default completed-data Main Closing−1 | IMPLEMENTED | IMPLEMENTED | TM | Ø |
| MA-15-0025 | 2692 | Ranking publication v Main Closing bez posunu data | IMPLEMENTED | IMPLEMENTED | TM | Ø |
| MA-15-0026 | 2692 | Admin jiný existující ranking snapshot explicitně | PARTIAL | PARTIAL | TM EF | Ø |
| MA-15-0027 | 2696 | Default Main window 2 weeky | IMPLEMENTED | IMPLEMENTED | TM | Ø |
| MA-15-0028 | 2697 | Q ihned následuje, default 1 week | IMPLEMENTED | IMPLEMENTED | TM | Ø |
| MA-15-0029 | 2698 | Po entry oknech stabilizace a příprava draw | PARTIAL | PARTIAL | TM | Ø |
| MA-15-0030 | 2699 | Délky a weeks měnitelné Edition-specific | PARTIAL | PARTIAL | TM | Ø |
| MA-15-0031 | 2703–2708 | Referenční příklad W13–14 Main, W15 Q, W19 draw, W20 play | PARTIAL | PARTIAL | TM | Ø |
| MA-15-0032 | 2710 | Po vyčerpání LL oslovit below-Q cut dostupné | PARTIAL | PARTIAL | RS LL | Ø |
| MA-15-0033 | 2710 | Náhradníci ve stejném TRS pořadí | PARTIAL | PARTIAL | RS LL | Ø |
| MA-15-0034 | 2710 | Nedostupný/odmítající přeskočen | PARTIAL | PARTIAL | RS LL | Ø |
| MA-15-0035 | 2712 | Přímý entrant nemá aktivní WC badge | PARTIAL | PARTIAL | WC | Ø |
| MA-15-0036 | 2712 | Nepotřebovanou WC přidělit jinému nebo nevyužít | PARTIAL | PARTIAL | WC | Ø |
| MA-15-0037 | 2714 | Uvolněná WC nejprve uložené pořadí dostupné RWC | PARTIAL | PARTIAL | WC | Ø |
| MA-15-0038 | 2714 | RWC Available až do skutečného využití/withdrawal/ztráty eligibility | PARTIAL | PARTIAL | WC | Ø |
| MA-15-0039 | 2714 | Po vyčerpání RWC příslušný zdroj náhrady | PARTIAL | PARTIAL | RS DR | Ø |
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
| MA-15-0053 | 2724 | Po každém úspěšném entry slotu publikovat předběžný list | PARTIAL | PARTIAL | R15A publication/Saved | Ø |
| MA-15-0054 | 2724 | Skryté kandidátní rozhodnutí předehra | PARTIAL | PARTIAL | PRT | Ø |
| MA-15-0055 | 2724 | Publikace není automaticky final commitment | PARTIAL | PARTIAL | PRT | Ø |
| MA-15-0056 | 2724 | Viewer pravdivě označí provisional | PARTIAL | PARTIAL | PUB | Ø |
| MA-15-0057 | 2726 | Všechny AI ve slotu čtou stejný frozen snapshot | PARTIAL | PARTIAL | R15A frozen batch | Ø |
| MA-15-0058 | 2726 | Pozdější technický hráč nečte dřívějšího z téhož slotu | PARTIAL | PARTIAL | R15A frozen batch | Ø |
| MA-15-0059 | 2726 | Kandidáti aplikováni společně až na konci slotu | PARTIAL | PARTIAL | R15A frozen batch | Ø |
| MA-15-0060 | 2728 | AI společně porovnává známé možnosti | PARTIAL | PARTIAL | R15A score and portfolio | Ø |
| MA-15-0061 | 2728 | AI může ponechat/přidat/odebrat provisional | PARTIAL | PARTIAL | R15A score and portfolio | Ø |
| MA-15-0062 | 2728 | AI může měnit priority | PARTIAL | PARTIAL | R15A score and portfolio | Ø |
| MA-15-0063 | 2728 | Nezávislé turnaje nehodnotit izolovaně technickým pořadím | PARTIAL | PARTIAL | R15A score and portfolio | Ø |
| MA-15-0064 | 2728 | Přesné AI váhy a kalibrace otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-15-0065 | 2730 | AI neopomíjí Unranked | PARTIAL | PARTIAL | R15A unranked scorer | Ø |
| MA-15-0066 | 2730 | Unranked bodový přínos nula | PARTIAL | PARTIAL | §13 LC | Ø |
| MA-15-0067 | 2730 | Unranked prestiž/prize/title/reprezentace motivace | PARTIAL | PARTIAL | R15A unranked scorer | Ø |
| MA-15-0068 | 2730 | Přesné motivační váhy otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-15-0069 | 2732 | Bez pevného počtu provisional či podmíněných přihlášek | PARTIAL | PARTIAL | R15A commitments §13/20 | Ø |
| MA-15-0070 | 2732 | Skutečné závazky dle dostupnosti/travel/discipline | PARTIAL | PARTIAL | R15A commitments §13/20 | Ø |
| MA-15-0071 | 2734 | Kolidující přihlášky dočasně povoleny | PARTIAL | PARTIAL | R15A commitments §13/20 | Ø |
| MA-15-0072 | 2736 | Dvě MD po Main close = pozdní konflikt | PARTIAL | PARTIAL | R15A commitments §13/20 | Ø |
| MA-15-0073 | 2737 | Ani jedna MD lze řešit v Q window | PARTIAL | PARTIAL | R15A commitments §13/20 | Ø |
| MA-15-0074 | 2738 | MD v jedné akci, v Q window opustit druhou | PARTIAL | PARTIAL | R15A commitments §13/20 | Ø |
| MA-15-0075 | 2739 | Závažnost po deadline roste podle prodlení/škody | NOT IMPLEMENTED | NOT IMPLEMENTED | R15A discipline absent | Ø |
| MA-15-0076 | 2741 | Upozornit a vyzvat k řešení závazku | PARTIAL | PARTIAL | R15A commitments §13/20 | Ø |
| MA-15-0077 | 2741 | Rozhoduje skutečný čas/travel, ne week lock | PARTIAL | PARTIAL | R15A commitments §13/20 | Ø |
| MA-15-0078 | 2741 | Rychlé withdrawal méně závažné než no-show | NOT IMPLEMENTED | NOT IMPLEMENTED | R15A discipline absent | Ø |
| MA-15-0079 | 2741 | Více samostatných provinění možné | PARTIAL | PARTIAL | R15A discipline versions | Ø |
| MA-15-0080 | 2741 | Engine automaticky nezachraňuje předem prioritní turnaj | PARTIAL | PARTIAL | R15A commitments §13/20 | Ø |
| MA-15-0081 | 2741 | Sankce historicky verzované, detail otevřený | PARTIAL | PARTIAL | R15A discipline versions | Ø |
| MA-15-0082 | 2743 | Final Commitment odlišuje provisional/confirmed bez week lock | PARTIAL | PARTIAL | TM PRT | Ø |
| MA-15-0083 | 2745 | Default commitment konec Q window | IMPLEMENTED | IMPLEMENTED | TM | Ø |
| MA-15-0084 | 2745 | Admin může Edition deadline změnit | PARTIAL | PARTIAL | TM | Ø |
| MA-15-0085 | 2745 | Odhlášení zůstává možné po commitment | PARTIAL | PARTIAL | R15A postcommit withdrawal | Ø |
| MA-15-0086 | 2745 | Dřívější konflikt dvou MD zůstane již po Main close | PARTIAL | PARTIAL | R15A commitments §13/20 | Ø |
| MA-15-0087 | 2747–2752 | Jednorázová Manual změna a lock do termínu, provenance a audit | PARTIAL | PARTIAL | R15A manual lock | Ø |
| MA-15-0088 | 2754 | Eligibility/sankční prahy/detaily AI a cutoffs otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-15-0089 | 2756 | Admin může výslovně WC libovolného hráče s vysvětlením | PARTIAL | PARTIAL | WC | Ø |
| MA-15-0090 | 2756 | Admin WC neobchází integritu/kapacitu/match input | PARTIAL | PARTIAL | WC | Ø |
| MA-15-0091 | 2756 | WC AI dle konfigurace, váhy kalibrace | PARTIAL | PARTIAL | WC | Ø |
| MA-15-0092 | 2756 | Aktivní žádost hráče o WC pozdější možnost | UNDECIDED | UNDECIDED | M | Ø |
| MA-15-0093 | 2758 | AI navrhne RWC pořadí a důvody | NOT IMPLEMENTED | NOT IMPLEMENTED | R15A RWC proposal absent | Ø |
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

## Druhá dávka §15.3–15.15 · důkazy a hranice (23. 12.)

- DA · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/draw_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/draw_authority.py). `TournamentDrawAuthorityBuilder.build`, `_build_qualification_sections`, `_build_bracket`, `_idealized_slot_order`, `_master_seed_positions`, `_choose_master_bye_positions`, `_qualification_byes_by_section`. Staticky moderní v2/v3: seed sektory, globální Q seed vrstvy, deterministická náhoda, BYE vrstvy, volné Q placeholders; v1 je historický algoritmus, nelze jeho odlišnost vydávat za nový výchozí los. Q/Main sportovní průchod podle §13 a samostatného #2292, nikoli nové měření všech variant nebo kompletní ATP. Syntetická #2258 je zvlášť. D02 má přednost pro schválenou konkrétní ATP verzi.
- DP · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/draw_process_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/draw_process_authority.py). `TournamentDrawProcessWindowPolicy` explicitně vynucuje poslední dvě okna a oddělené Q/MD fáze, nikoli tím kompletní napojení globálního času a UI.
- DR · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/draw_revision_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/draw_revision_authority.py); `build_full_redraw`, `build_seed_cascade_phase`, `build_draw_frozen_phase`, `build_source_bound_pre_q_promotion`, `build_frozen_lucky_loser_vacancy/fill/ordinary_fallback`, `_repair_bracket_family`; [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/tournament_draw_revision.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/tournament_draw_revision.py). Immutable předchůdce/nástupce, hromadné target field, fyzické sloty a seed identity, samostatné LL registry; to není doložená nezávislost všech kombinací na pořadí ani nový native Gen II workflow. Neověřen běh cascade s více odchody než přeživšími nižšími seedy, případně málo unseeded. Statická cesta pro slot repair neprokazuje plný manuální editor.
- RC · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/replacement_cutoff_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/replacement_cutoff_authority.py); per player/draw komponenta, bez kompetitivního receipt otevřený, při poslední výhře W/O, při prohře eliminated. Předpoklad současné atomické exekuce zápasu: první uložený competitive group je první trvalý důkaz startu. Nezaručuje cutoff rozehraného Manual rally zápasu.
- RS · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/replacement_source_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/replacement_source_authority.py). Q-winner evidence sváže canonical terminal s jeho Main fyzickým Q placeholderem; výběr podle phase, LL a external reserve, unavailable. Nedoložena plná AI willingness ani všechny varianty nativního workflow.
- LL · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/lucky_loser_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/lucky_loser_authority.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/tournament_lucky_loser_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/tournament_lucky_loser_authority.py). Builder čeká na všechny Q terminal receipts nebo explicitní sole-player auto-BYE, řadí podle round DESC a skutečného published TRS rank. Fill přeskakuje prior/unavailable a vybírá nejbližší volný LL ordinal. **V DB mostu se termination reason nepropaguje**; viz FIND-15-004. Existující integrační [test LL close na B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_lucky_loser_authoritative_close.py) staticky provádí skutečně hranou Q→LL→MD a topological schedule; nový běh nebyl proveden, netvrdí nic o RET. MA-15-0021/0032–34/0039 aktualizovány na základě těchto autorit bez přidělení druhého ID.
- RA · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/result_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/result_authority.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/point_award_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/point_award_authority.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/prize_money_award_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/prize_money_award_authority.py). `build_tournament_result_authority` rozlišuje BYE/W/O od kompetitivních win/loss, ale ukládá fyzický stage; bodový unlock a samostatný prize award se musí sledovat až do §18/19, nikoli pouze vyčíst ze stage. Q winner nahrazený před MD si podle komentáře v result authority ponechá Q historii; pro award nutné zohlednit §18/19 a M2953.
- GQ · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/tournament_format_authority.py#L287-L341) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/tournament_format_authority.py#L287-L341), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/topology_authority.py#L285-L301) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/topology_authority.py#L285-L301), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/calendar_tour.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_tour.py), DA. Group Format Store výslovně odmítá qualification IDs/spots, WC či BYE rezervace; group topology vyžaduje celé přímé pole bez těchto rezervací. Nativní v3 group edition má samostatnou fixed participant kapacitu a v4 canonical KO neumožňuje group config. Q draw builder vytváří výhradně binární Q brackets. Ani obecné skupiny, ani specializovaný Finals nepředstavují Q→MD skupinovou cestu. Viz FIND-15-003.
- GF · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/format_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/format_authority.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/tournament_group_rules_policy.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/tournament_group_rules_policy.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/topology_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/topology_authority.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/group_match_schedule_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/group_match_schedule_authority.py). GroupRulesPolicy je run/branch/season frozen s provenance; explicitní seed placement (u non-Q netvoříme nový univerzální algoritmus), deterministic shuffle zbytku, přesná kapacita stejných skupin, round-robin scheduling, úplný mapping. Rozhodnuté fixed table policy IDs nejsou nekontrolované override. Nativní group `calendar_groups.NativeGroupConfiguration` obsahuje group/KO best-of, zvlášť ranking played win; neplést s group points.
- GS · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/group_standings_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/group_standings_authority.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/tournament_group_standings_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/tournament_group_standings_authority.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/calendar_groups.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_groups.py). `_apply_receipt` rozhodnuté BO3/BO5, W/O a verzovaná RET, `_order_group/_resolve_tie/_head_to_head` wins, points, H2H a všechny games/point ratios s explicitní tie-case fingerprint; porovnání křížovým násobením. Nulový jmenovatel má zvláštní větev (oba lost=0 porovnává count won; pro případ stejného nekonečného poměru ještě ověřit, zda sportovní path může vytvořit relevantní tie). W/O v H2H vyžaduje Admin; neinventujeme význam této výjimky nad M. **Legacy Store a Saved reconstruction default RET odmítají, native group cestě je povolen** (T15-1). Obecný meziskupinový comparator dosud nedoložen; group rows samy nestačí.
- GW · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/calendar_group_withdrawals.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_group_withdrawals.py), `group_resolved_matches`: zbývající frozen pairings se vyhodnotí z withdrawal evidence, bez přestavby odehraného schedule. End-to-end Health/dual withdrawal a rank/replay nepřeměřujeme.
- HY · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/hybrid_knockout_bracket_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/hybrid_knockout_bracket_authority.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/hybrid_knockout_entrants_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/hybrid_knockout_entrants_authority.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/calendar_groups.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_groups.py). Přesný mapping dle dokončených group positions, žádný Race reseed, kompletní symbolické vstupy. [C native presets](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/nativeGroupConfiguration.ts#L1-L5) mají 2×2 i 4×2; obecný [GroupFormatSetupPanel](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/GroupFormatSetupPanel.tsx#L170) explicitně žádá každou dvojici a neprovádí automapping. U ostatních formátů generování návrhu a upozornění na rematch neprokázány.
- UI · Regionální regenerate, individuální/group badge, technický/kompaktní BYE a plný edit preview zatím neuzavíráme jen kvůli interním typed authorities. Nutné sledovat reálný Admin a Viewer, tento výřez dává přednost sportu.

### T15-1 · rozdělená RET policy na B i C (nová úzká sonda)

Python 3.12 izolované zdroje, bez DB mutation. Ověřen identický blob group_standings_authority.py `a99b0b8f7f3713f3933522237af0e89ee890a718` v obou pinech i použitých kopích; group_match_schedule_authority B `fe60562590bc143c27289e00465ae4aefb`, C `c07895b92032d3e7d624d7a6e87c2a95b2546272`. Využité existující fixture helpers `schedule_three`, `played`, `fp` z tests/domain/test_tournament_group_standings_authority.py; ne nový běh existující testovací sady. Nový kombinovaný scénář A–B RET po 1:0 (A winner), A–C 2:1, B–C 2:0, všechny BO3. Stejné výsledky předány `receipt_from_result` jednou s false (legacy default), jednou true (native), následně `build(... schema_version="tournament_group_standings_authority.v3")`.

| Režim | B | C |
|---|---|---|
| false | TournamentGroupStandingsUnsupportedResult: group RET table points/tie-break effects remain unresolved in Master | totéž |
| true | A 2W/7b/2:1 games/27:21 points; B 1W/4b/2:0 games/22:10 points; C 0W/1b/1:4 games/31:49 points | totéž |

RET receipt má 0 her pro tabulkový poměr, A dostává 4 b a B 0; oba played_matches=2, W/O=0. (Druhý a třetí zápas jsou skutečné kompetitivní výsledky.) Prokazuje komponentu a rozpor volby větve, nikoli plný Save/reopen nebo skutečný simulovaný RET/Health. Pro BO5 se statický kód používá max6, zde nebyl opakovaně testován.

## FIND-15-003 · P1 · Skupinová kvalifikace není skupinový hlavní turnaj

M2893–2909 rozhoduje Q KO a Q skupiny v první verzi. GQ odmítá kombinaci group mechanismu s rezervovanými Q sloty už na vstupu; canonical Q používá výhradně knockout brackets. FAX Finals či běžná skupina mohou fungovat, a přesto toto schválené Q pravidlo chybí na obou pinech. Kritérium přijetí: zvolit Q group format v Edition, vytvořit n skupin stejných kapacit min 3 a Q slots, seed layers max size−2; každá group jednou všechny dvojice, po vyhodnocení připojit právě jednoho vítěze k odpovídajícímu MD Q objektu; Save/reopen/replay a withdrawal/RET cases. Nevyžaduje vymýšlet dosud otevřené LL meziskupinové tie-breaky.

## FIND-15-004 · P1 · RET nezpůsobilost LL se ztrácí na hranici receipt

M2919 výslovně vylučuje hráče vyřazené RET. LL Store načte SimulationEventGroupModel, ověří event a match identity, ale u každého Q receipt předá winner, loser, round a fingerprint, nikoli termination reason; builder následně **všechny** tyto losery zařadí. Jde o statický rozpor pro případ autoritativního RET receipt, nikoli tvrzení, že konkrétní FAX noční run již RET kandidáta skutečně vylosoval. Výběr unavailable může náhodou vyloučit nemocného, ale není totéž jako negenerování eligibility. U W/O/DQ jiné cesty a jejich efektivní status je nutno ještě sledovat §16. Přímý test na persisted Q RET plus dalšího způsobilého hráče chybí.

## FIND-15-005 · P1 · Rozhodnutý skupinový RET má dvě odlišné cesty

M3111 rozhodnutý od 30.9.2026. T15-1 potvrdil, že společný builder umí správnou tabulku, je-li flag true. Obě nativní calendar_groups cesty explicitně předávají true, v C také fax_reference_v03_finals_plan. Obecný TournamentGroupStandingsAuthorityStore a simulation_slot_state Saved rekonstrukce však volají default false (shodné zdrojové soubory B/C). Historický test výslovně očekává fail-closed podle staršího nerozhodnutého znění. Proto PARTIAL celkové chování: nelze obecně označit RET jako chybějící a nelze ani považovat za hotovo pro všechny kariéry. Nutné zachovat historické případy, ne tiše přepnout jejich default.

**PROPOSAL-15-002 · vlastní doporučení:** nejdřív jedna explicitně verzovaná group-result policy pro nové Runy a společný receipt kontrakt s result status, včetně Q/MD/LL. Neřešit druhým Finals-only algoritmem. Ověřit RET/WO, Q group auto-advance, přesun Q→LL, rank a prize odděleně; pro náhrady zachovat frozen pre-window evidence. Implementaci přednostně nativně v Gen II, jen po schválení integračního koordinátora, historické receipts neproměňovat. Toto není změna sportovních pravidel.

## Inventura (druhá dílčí dávka, §15.3–15.15)

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-15-0116 | 2802 | Fyzický slot má idealizované číslo odlišné od seed identity | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0117 | 2804–2815 | Osm slotů 1,8,5,4,3,6,7,2 | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0118 | 2817 | Rekurze vyšších pow2 kapacit | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0119 | 2821 | Seed 1 nahoře | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0120 | 2822 | Seed 2 protilehle pouze pokud existuje | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0121 | 2823 | Náhodná permutace 3–4 v sektorech | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0122 | 2824 | Náhodná permutace 5–8 v sektorech | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0123 | 2825 | Totéž zdvojování 9–16 a dále | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0124 | 2827 | Nenasazení do všech zbývajících volných slotů | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0125 | 2829 | Standardní los bez země/klubu/H2H/rivality ochrany | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0126 | 2829 | Budoucí výjimky pouze zvlášť schválené | UNDECIDED | UNDECIDED | M | Ø |
| MA-15-0127 | 2833 | První BYE na nejvyšší idealizovaná čísla | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0128 | 2835–2840 | 28 v 32: BYE 29–32, volno pro seed 1–4 | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0129 | 2842 | Dodatečné BYE zůstane ve fyzickém slotu | PARTIAL | PARTIAL | DR | Ø |
| MA-15-0130 | 2842 | Bez přeskupení existujícího losu kvůli dodatečnému BYE | PARTIAL | PARTIAL | DR | Ø |
| MA-15-0131 | 2844–2847 | Viewer technický pohled včetně BYE | PARTIAL | PARTIAL | R15BY technical slot reads | Ø |
| MA-15-0132 | 2844–2847 | Admin technický pohled včetně BYE | PARTIAL | PARTIAL | R15BY technical slot reads | Ø |
| MA-15-0133 | 2844–2847 | Viewer kompaktní skrytí prázdných zápasů | NOT IMPLEMENTED | NOT IMPLEMENTED | R15BY compact mode absent | Ø |
| MA-15-0134 | 2844–2847 | Admin kompaktní skrytí prázdných zápasů | NOT IMPLEMENTED | NOT IMPLEMENTED | R15BY compact mode absent | Ø |
| MA-15-0135 | 2849 | Přesný vzhled a ovládání odloženy | UNDECIDED | UNDECIDED | M | Ø |
| MA-15-0136 | 2851 | BYE není skutečná zápasová výhra | IMPLEMENTED | IMPLEMENTED | RA | Ø |
| MA-15-0137 | 2851 | Pozdní placement není skutečná výhra | PARTIAL | PARTIAL | RA DR | Ø |
| MA-15-0138 | 2851 | První skutečná prohra po BYE/placement jen první kolo bodů | PARTIAL | PARTIAL | §18 PA T18-2 | Ø |
| MA-15-0139 | 2851 | Po první skutečné výhře skutečný konečný stage pro body | PARTIAL | PARTIAL | §18 PA T18-2 | Ø |
| MA-15-0140 | 2851 | Totéž pro všechny statusy v MD i Q, RET prohra | PARTIAL | PARTIAL | §18 PA T18-2 | Ø |
| MA-15-0141 | 2851 | W/O zvlášť podle §16.3 | PARTIAL | PARTIAL | §18 PA T18-2 | Ø |
| MA-15-0142 | 2853 | Prize money dosažený stage i po BYE/placement | PARTIAL | PARTIAL | §19 PA | Ø |
| MA-15-0143 | 2853 | RET v prvním skutečném zápase po BYE: skutečné prize money | PARTIAL | PARTIAL | §19 PA | Ø |
| MA-15-0144 | 2857 | Před dokončením Q lze vylosovat MD s Q objekty | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0145 | 2859 | Stálé propojení Q objektu s větví | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0146 | 2859 | Stálé propojení Q objektu se skupinou | NOT IMPLEMENTED | NOT IMPLEMENTED | GQ | Ø |
| MA-15-0147 | 2859 | Ruční přesun Q objektu i vazby | NOT IMPLEMENTED | NOT IMPLEMENTED | R15BY Q binding manual move absent | Ø |
| MA-15-0148 | 2861 | Q objekty pouze do unseeded slotů | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0149 | 2861 | Q proti Q v R1 povoleno | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0150 | 2863 | Jeden Q objekt pro jednu větev a jejího vítěze | IMPLEMENTED | IMPLEMENTED | DA QX | Ø |
| MA-15-0151 | 2863 | Jeden Q objekt pro jednu skupinu a jejího vítěze | NOT IMPLEMENTED | NOT IMPLEMENTED | GQ | Ø |
| MA-15-0152 | 2867 | KO kvalifikace výchozí a primární | PARTIAL | PARTIAL | DA GQ | Ø |
| MA-15-0153 | 2869 | Nastavení počtu a společné velikosti Q pavouků | PARTIAL | PARTIAL | DA | Ø |
| MA-15-0154 | 2869 | Všechny Q pavouky stejně velké | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0155 | 2875 | První globální seed vrstva pevně Q1 až Qm | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0156 | 2876 | Každá další vrstva náhodně po jednom mezi větvemi | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0157 | 2877 | Nenasazení náhodně napříč větvemi | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0158 | 2879–2883 | 3×8: seedy 1–3 pevně, 4–6 permutace, 18 unseeded | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0159 | 2885–2889 | Q BYE nejvyšší vrstva ve všech větvích před další | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0160 | 2889 | Neúplná vrstva BYE náhodně mezi pavouky | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0161 | 2893–2897 | Q lze nastavit jako skupiny v turnaji | NOT IMPLEMENTED | NOT IMPLEMENTED | GQ | Ø |
| MA-15-0162 | 2898 | Stejná plánovaná velikost Q skupin | NOT IMPLEMENTED | NOT IMPLEMENTED | GQ | Ø |
| MA-15-0163 | 2899 | Q skupina minimálně tři | NOT IMPLEMENTED | NOT IMPLEMENTED | GQ | Ø |
| MA-15-0164 | 2900 | Jeden postupující ze skupiny do odpovídajícího MD Q | NOT IMPLEMENTED | NOT IMPLEMENTED | GQ | Ø |
| MA-15-0165 | 2901 | Q každý s každým právě jednou | NOT IMPLEMENTED | NOT IMPLEMENTED | GQ | Ø |
| MA-15-0166 | 2903 | Q první seed vrstva pevně napříč skupinami | NOT IMPLEMENTED | NOT IMPLEMENTED | GQ | Ø |
| MA-15-0167 | 2903 | Q další vrstvy náhodně bez snake | NOT IMPLEMENTED | NOT IMPLEMENTED | GQ | Ø |
| MA-15-0168 | 2903 | Q nenasazení náhodně ve všech volných | NOT IMPLEMENTED | NOT IMPLEMENTED | GQ | Ø |
| MA-15-0169 | 2905–2907 | Q počet seed vrstev nastavitelný, nejméně dva unseeded/skupinu | NOT IMPLEMENTED | NOT IMPLEMENTED | GQ | Ø |
| MA-15-0170 | 2909 | Společná group pravidla viz níže, ne zrušení zvláštních Q pravidel | PARTIAL | PARTIAL | GQ GS | Ø |
| MA-15-0171 | 2913 | Před začátkem Q žádný skutečný LL | PARTIAL | PARTIAL | LL | Ø |
| MA-15-0172 | 2915 | Vacancy po začátku Q vytvoří anonymní LL1, LL2… | PARTIAL | PARTIAL | LL DR | Ø |
| MA-15-0173 | 2915 | LL číslo podle pořadí vzniku ne fyzické pozice | PARTIAL | PARTIAL | LL DR | Ø |
| MA-15-0174 | 2917 | Po Q konci LL automaticky z pořadí | PARTIAL | PARTIAL | LL DR | Ø |
| MA-15-0175 | 2917 | Vacancy po dokončení Q nový LL ordinal, okamžité fill možné | PARTIAL | PARTIAL | LL DR | Ø |
| MA-15-0176 | 2919 | LL pool pouze porážka v dokončeném Q zápase | PARTIAL | PARTIAL | LL | Ø |
| MA-15-0177 | 2919 | RET loser sám není LL eligible | INCORRECT | INCORRECT | LL | Ø |
| MA-15-0178 | 2919 | Nenastoupení/W/O/vyřazení DQ není samo LL eligible | PARTIAL | PARTIAL | R15LL receipt boundary §16 | Ø |
| MA-15-0179 | 2919 | Explicitní historicky účinná policy LL | NOT IMPLEMENTED | NOT IMPLEMENTED | R15LL eligibility policy absent | Ø |
| MA-15-0180 | 2919 | AI willingness+skutečná dostupnost jako rezerva | PARTIAL | PARTIAL | R15LL skip unavailable only | Ø |
| MA-15-0181 | 2919 | Nedostupný přeskočen ve frozen pool | PARTIAL | PARTIAL | LL | Ø |
| MA-15-0182 | 2919 | Odmítnutí nezůstávat není no-show | NOT IMPLEMENTED | NOT IMPLEMENTED | R15LL no offer/discipline state | Ø |
| MA-15-0183 | 2919 | Po potvrzení běžná discipline při no-show | NOT IMPLEMENTED | NOT IMPLEMENTED | R15LL no offer/discipline state | Ø |
| MA-15-0184 | 2919 | LL nabídka nevytváří zápas | IMPLEMENTED | IMPLEMENTED | LL | Ø |
| MA-15-0185 | 2923 | KO LL pořadí sestupně dosažené kolo | IMPLEMENTED | IMPLEMENTED | LL | Ø |
| MA-15-0186 | 2924 | Stejné kolo skutečný TRS rank nikoli protected | IMPLEMENTED | IMPLEMENTED | LL | Ø |
| MA-15-0187 | 2926 | Q skupinový LL dle nejvyššího nepostupového místa | NOT IMPLEMENTED | NOT IMPLEMENTED | GQ | Ø |
| MA-15-0188 | 2926 | Samostatný tie algoritmus Q LL napříč skupinami otevřený | UNDECIDED | UNDECIDED | M | Ø |
| MA-15-0189 | 2930 | Před MD startem při nedostatku náhrad BYE | PARTIAL | PARTIAL | RS DR | Ø |
| MA-15-0190 | 2931 | Po cutoff náhrad soupeř W/O | PARTIAL | PARTIAL | RS RC | Ø |
| MA-15-0191 | 2933 | Q winner withdrawal zachová slot a převede na LL | IMPLEMENTED | IMPLEMENTED | RS DR | Ø |
| MA-15-0192 | 2933 | Ostatní Q objekty beze změny | IMPLEMENTED | IMPLEMENTED | RS DR | Ø |
| MA-15-0193 | 2935 | LL nepřebírá seed/status původního hráče | IMPLEMENTED | IMPLEMENTED | DR | Ø |
| MA-15-0194 | 2935 | LL badge z vlastního LL čísla | PARTIAL | PARTIAL | DR UI | Ø |
| MA-15-0195 | 2935 | Historie původního seed slotu | IMPLEMENTED | IMPLEMENTED | DR | Ø |
| MA-15-0196 | 2935 | Vlastní Q původ LL zachován | PARTIAL | PARTIAL | DR RA | Ø |
| MA-15-0197 | 2935 | Ranking i prize dle vlastního výsledku | PARTIAL | PARTIAL | R15LL §18/19 actual result | Ø |
| MA-15-0198 | 2939 | Před losy withdrawal zaktualizuje listy bez redraw | PARTIAL | PARTIAL | EF | Ø |
| MA-15-0199 | 2939 | Před losy promote nejlepšího Q do MD a reserve do Q | PARTIAL | PARTIAL | EF | Ø |
| MA-15-0200 | 2941 | Před Q startem nejvýše oprávněný Q do MD | PARTIAL | PARTIAL | RS | Ø |
| MA-15-0201 | 2945 | Před Q redraw cutoff celý dotčený Q redraw | PARTIAL | PARTIAL | DR | Ø |
| MA-15-0202 | 2945 | Propojení Q1–Qm s MD zachováno | PARTIAL | PARTIAL | DR | Ø |
| MA-15-0203 | 2946 | Q cascade pouze při zásahu seed struktury | PARTIAL | PARTIAL | DR | Ø |
| MA-15-0204 | 2946 | Nenasazený: přímý slot místo Q cascade | PARTIAL | PARTIAL | DR | Ø |
| MA-15-0205 | 2947 | Po Q freeze bez redraw a cascade, nejlepší reserve podle TRS do slotu | PARTIAL | PARTIAL | DR RS | Ø |
| MA-15-0206 | 2949 | Běžný unseeded withdrawal po losu: fyzický slot v příslušné fázi | PARTIAL | PARTIAL | DR | Ø |
| MA-15-0207 | 2951 | Individuální cutoff až první skutečný start, BYE jej neuzavře | PARTIAL | PARTIAL | RC | Ø |
| MA-15-0208 | 2951 | Po prvním zápase žádný LL/WC/reserve, další soupeř W/O | PARTIAL | PARTIAL | RC RS | Ø |
| MA-15-0209 | 2953 | Nahrazený před prvním skutečným zápasem žádné body/prize | PARTIAL | PARTIAL | §19 PA | Ø |
| MA-15-0210 | 2953 | Historie departure/replacement uchována | PARTIAL | PARTIAL | DR | Ø |
| MA-15-0211 | 2955 | Všechny změny stejného okna atomicky ze společného stavu | PARTIAL | PARTIAL | DR | Ø |
| MA-15-0212 | 2955 | Nezávislost na technickém pořadí | PARTIAL | PARTIAL | R15WD sorted pre-draw vs full batch | Ø |
| MA-15-0213 | 2957 | Prokázané zranění/nemoc může omluvit sankci | NOT IMPLEMENTED | NOT IMPLEMENTED | R15WD §20 no exemption authority | Ø |
| MA-15-0214 | 2957 | Dostupnost dle schedule/travel ne automatický week lock | PARTIAL | PARTIAL | R15WD §13/R13AV | Ø |
| MA-15-0215 | 2957 | Zrušení/organizátor/Admin release zvlášť | NOT IMPLEMENTED | NOT IMPLEMENTED | R15WD v72 future release | Ø |
| MA-15-0216 | 2959 | Mimořádné případy a detail atomic preview odloženy | UNDECIDED | UNDECIDED | M | Ø |
| MA-15-0217 | 2963–2967 | MD+všechny Q KO+vazby vytvořeny naráz | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0218 | 2963–2967 | MD+Q skupiny+vazby vytvořeny naráz | NOT IMPLEMENTED | NOT IMPLEMENTED | GQ | Ø |
| MA-15-0219 | 2969 | Výchozí Draw week týden před Q (bez Q před MD) | PARTIAL | PARTIAL | TM | Ø |
| MA-15-0220 | 2971 | Los na začátku Draw week dostupný hráčům a Vieweru | PARTIAL | PARTIAL | R15WD public draw timing | Ø |
| MA-15-0221 | 2971 | Admin mění Draw week | PARTIAL | PARTIAL | TM | Ø |
| MA-15-0222 | 2973 | Samostatné Q a MD phase policies | IMPLEMENTED | IMPLEMENTED | DP | Ø |
| MA-15-0223 | 2975 | Redraw cutoff začíná předposledním oknem | IMPLEMENTED | IMPLEMENTED | DP | Ø |
| MA-15-0224 | 2976 | Draw freeze začíná posledním oknem | IMPLEMENTED | IMPLEMENTED | DP | Ø |
| MA-15-0225 | 2978 | Dřívější procesní okna konfigurovatelná | PARTIAL | PARTIAL | DP | Ø |
| MA-15-0226 | 2980 | Před cutoff full redraw celého dotčeného komponentu | PARTIAL | PARTIAL | DR | Ø |
| MA-15-0227 | 2980 | Stejný TRS a nový seed/version v historii | PARTIAL | PARTIAL | DR | Ø |
| MA-15-0228 | 2982 | Po cutoff bez full redraw, seed tier cascade | PARTIAL | PARTIAL | DR | Ø |
| MA-15-0229 | 2984–2985 | Přesun zachová původní seed číslo (2 není 1) | IMPLEMENTED | IMPLEMENTED | DR | Ø |
| MA-15-0230 | 2986 | Přesouvá jen potřebné vrstvy a hráče | PARTIAL | PARTIAL | DR | Ø |
| MA-15-0231 | 2987 | Nejlepší oprávněný unseeded povýší, reserve jeho slot | PARTIAL | PARTIAL | DR | Ø |
| MA-15-0232 | 2988 | Unseeded nedělá cascade | IMPLEMENTED | IMPLEMENTED | DR | Ø |
| MA-15-0233 | 2990 | Frozen repair nemění ostatní seed strukturu | IMPLEMENTED | IMPLEMENTED | DR | Ø |
| MA-15-0234 | 2990 | Náhradník jen fyzická pozice, nikoli původní seed/entry status | PARTIAL | PARTIAL | DR | Ø |
| MA-15-0235 | 2990 | LL placeholder a individuální cutoff i po freeze | PARTIAL | PARTIAL | RC DR | Ø |
| MA-15-0236 | 2992 | Před Q startem Q promotion, oprava podle Q phase | PARTIAL | PARTIAL | RS DR | Ø |
| MA-15-0237 | 2992 | Po Q startu LL workflow pro MD vacancy | PARTIAL | PARTIAL | RS LL | Ø |
| MA-15-0238 | 2994 | Default katalog časných oken, UI verzí a edge overrides otevřeny | UNDECIDED | UNDECIDED | M | Ø |
| MA-15-0239 | 2998 | Admin regenerace celého losu | PARTIAL | PARTIAL | DR UI | Ø |
| MA-15-0240 | 3000 | Regenerace jen nenasazených | NOT IMPLEMENTED | NOT IMPLEMENTED | R15EDIT | Ø |
| MA-15-0241 | 3001 | Regenerace jen půlky | NOT IMPLEMENTED | NOT IMPLEMENTED | R15EDIT | Ø |
| MA-15-0242 | 3002 | Regenerace čtvrtiny | NOT IMPLEMENTED | NOT IMPLEMENTED | R15EDIT | Ø |
| MA-15-0243 | 3003 | Regenerace seed group | NOT IMPLEMENTED | NOT IMPLEMENTED | R15EDIT | Ø |
| MA-15-0244 | 3004 | Regenerace vlastních prvků | NOT IMPLEMENTED | NOT IMPLEMENTED | R15EDIT | Ø |
| MA-15-0245 | 3006 | Mimo zvolený rozsah automatický lock | NOT IMPLEMENTED | NOT IMPLEMENTED | R15EDIT | Ø |
| MA-15-0246 | 3006 | Uvnitř scope další ruční locky | NOT IMPLEMENTED | NOT IMPLEMENTED | R15EDIT | Ø |
| MA-15-0247 | 3008–3015 | Samostatný preview a explicitní confirm/cancel | PARTIAL | PARTIAL | R15EDIT | Ø |
| MA-15-0248 | 3011 | Preview možný reroll | NOT IMPLEMENTED | NOT IMPLEMENTED | R15EDIT | Ø |
| MA-15-0249 | 3012 | Preview možné povolené swap | NOT IMPLEMENTED | NOT IMPLEMENTED | R15EDIT | Ø |
| MA-15-0250 | 3013 | Preview mění locks | NOT IMPLEMENTED | NOT IMPLEMENTED | R15EDIT | Ø |
| MA-15-0251 | 3017 | Nevalidní jen v preview, červená chyba, block confirm/Save | PARTIAL | PARTIAL | R15EDIT | Ø |
| MA-15-0252 | 3021 | Tvrdé seed sektory při ručních změnách | PARTIAL | PARTIAL | R15EDIT | Ø |
| MA-15-0253 | 3022 | Tvrdé zachování Q vazby | PARTIAL | PARTIAL | DA DR | Ø |
| MA-15-0254 | 3023 | Žádná duplicitní hráčská účast v nezávislých draw slotech | PARTIAL | PARTIAL | DA DR | Ø |
| MA-15-0255 | 3024 | Konzistence kol a již odehraných výsledků | PARTIAL | PARTIAL | DR RC | Ø |
| MA-15-0256 | 3026 | Před prvním zápasem ruční swap i po startu akce | NOT IMPLEMENTED | NOT IMPLEMENTED | R15EDIT | Ø |
| MA-15-0257 | 3026 | Oranžový warning, preview dopadu, confirm | NOT IMPLEMENTED | NOT IMPLEMENTED | R15EDIT | Ø |
| MA-15-0258 | 3028 | Po prvním zápase MD žádný automatický plný redraw | PARTIAL | PARTIAL | DR RC | Ø |
| MA-15-0259 | 3028 | Ruční override pouze kritický stav, confirm, historie | NOT IMPLEMENTED | NOT IMPLEMENTED | R15EDIT | Ø |
| MA-15-0260 | 3032–3036 | Simulate a Manual kombinovatelné na potvrzeném validním stavu | PARTIAL | PARTIAL | §17 | Ø |
| MA-15-0261 | 3034 | Simulate automatické kroky podle scope | PARTIAL | PARTIAL | §17 QX | Ø |
| MA-15-0262 | 3035 | Manual po krocích, vytváření a edit losu, výsledky | PARTIAL | PARTIAL | §17 | Ø |
| MA-15-0263 | 3036 | Přechod Manual↔Simulate zachová potvrzený stav | PARTIAL | PARTIAL | R15MODE §17 | Ø |
| MA-15-0264 | 3040–3046 | Kategorie/season default MD/Q kapacita, formát, seed vrstvy a Q sloty | PARTIAL | PARTIAL | §4 §14 | Ø |
| MA-15-0265 | 3048 | Edition override těchto hodnot v povoleném rozsahu | PARTIAL | PARTIAL | §4 §14 | Ø |
| MA-15-0266 | 3048 | Přesná override dědičnost otevřená | UNDECIDED | UNDECIDED | M | Ø |
| MA-15-0267 | 3050 | Relevantní entry badge ve Viewer i Admin | PARTIAL | PARTIAL | R15BADGE | Ø |
| MA-15-0268 | 3050 | Přímý nenasazený bez badge | INCORRECT | INCORRECT | R15BADGE | Ø |
| MA-15-0269 | 3054 | Individuální styl výchozí (seed/Qn/LLn/WC) | PARTIAL | PARTIAL | R15BADGE | Ø |
| MA-15-0270 | 3055 | Skupinový styl tier a Q/LL/WC | NOT IMPLEMENTED | NOT IMPLEMENTED | R15BADGE | Ø |
| MA-15-0271 | 3057 | Nelze skrývat typy badge jednotlivě | PARTIAL | PARTIAL | R15BADGE | Ø |
| MA-15-0272 | 3057 | Seed přednost před speciálním badge | INCORRECT | INCORRECT | R15BADGE | Ø |
| MA-15-0273 | 3059 | Grafický polish odložen | UNDECIDED | UNDECIDED | M | Ø |
| MA-15-0274 | 3066 | Sdílená group autorita pro všechny soutěže včetně Q/Finals | PARTIAL | PARTIAL | GS GQ | Ø |
| MA-15-0275 | 3066 | Uživatelské formáty Pavouk/Skupiny/Skupiny+pavouk | IMPLEMENTED | IMPLEMENTED | GF | Ø |
| MA-15-0276 | 3066 | Double round robin není povinná v PA | UNDECIDED | UNDECIDED | M | Ø |
| MA-15-0277 | 3068 | Group/hybrid i mimo Finals | IMPLEMENTED | IMPLEMENTED | GF | Ø |
| MA-15-0278 | 3068 | Neobvyklý formát advisory (kapacita/čas), invalid block jen dotčené | PARTIAL | PARTIAL | GF | Ø |
| MA-15-0279 | 3070 | Stejná plánovaná velikost všech skupin, ne 5+4+4 | IMPLEMENTED | IMPLEMENTED | GF | Ø |
| MA-15-0280 | 3070 | Odchod bez relosování skupin | PARTIAL | PARTIAL | GW | Ø |
| MA-15-0281 | 3074 | Run group rules verzované od sezony | IMPLEMENTED | IMPLEMENTED | GF | Ø |
| MA-15-0282 | 3074 | Edition explicitní override | PARTIAL | PARTIAL | GF | Ø |
| MA-15-0283 | 3074 | Dohledatelný efektivní source/fingerprint, žádný retro přepočet | PARTIAL | PARTIAL | GF | Ø |
| MA-15-0284 | 3076 | BO3 nebo BO5 pro group, další fáze může mít jiný formát | PARTIAL | PARTIAL | GF GS | Ø |
| MA-15-0285 | 3076 | Body podle skutečného formátu | IMPLEMENTED | IMPLEMENTED | GS | Ø |
| MA-15-0286 | 3078 | Nastavitelný seed count, explicitní placement pro non-Q | IMPLEMENTED | IMPLEMENTED | GF | Ø |
| MA-15-0287 | 3078 | Nenasazení náhodně | IMPLEMENTED | IMPLEMENTED | GF | Ø |
| MA-15-0288 | 3080 | Group konfigurace nepovolený blanket override klasického KO | IMPLEMENTED | IMPLEMENTED | DA GF | Ø |
| MA-15-0289 | 3084 | Wins před group points | IMPLEMENTED | IMPLEMENTED | GS | Ø |
| MA-15-0290 | 3088–3091 | BO3 2:0→4/0, 2:1→3/1 | IMPLEMENTED | IMPLEMENTED | GS | Ø |
| MA-15-0291 | 3092–3097 | BO5 3:0→6/0, 3:1→5/1, 3:2→4/2 | IMPLEMENTED | IMPLEMENTED | GS | Ø |
| MA-15-0292 | 3099 | Group points nejsou ranking points | IMPLEMENTED | IMPLEMENTED | GS GF | Ø |
| MA-15-0293 | 3101 | Dva shodní hráči H2H | PARTIAL | PARTIAL | GS | Ø |
| MA-15-0294 | 3101 | Tři+ shodní poměr her ze všech zápasů skupiny | IMPLEMENTED | IMPLEMENTED | GS | Ø |
| MA-15-0295 | 3101 | Následně poměr míčků ze všech zápasů | IMPLEMENTED | IMPLEMENTED | GS | Ø |
| MA-15-0296 | 3101 | Zúžení na dva hráče znovu H2H | IMPLEMENTED | IMPLEMENTED | GS | Ø |
| MA-15-0297 | 3101 | Poměr bez zaokrouhlení | PARTIAL | PARTIAL | GS | Ø |
| MA-15-0298 | 3103 | Úplná shoda žádný player id/Race/RNG fallback | IMPLEMENTED | IMPLEMENTED | GS | Ø |
| MA-15-0299 | 3103 | Viditelná unresolved attention, případ uložen | PARTIAL | PARTIAL | GS | Ø |
| MA-15-0300 | 3103 | Postup blokovaný do explicitního řešení Admin | PARTIAL | PARTIAL | GS | Ø |
| MA-15-0301 | 3103 | Dlouhodobá četnost shod ještě neměřena | UNDECIDED | UNDECIDED | M | Ø |
| MA-15-0302 | 3107 | Dokončené zápasy odstoupivšího zůstávají | PARTIAL | PARTIAL | GW | Ø |
| MA-15-0303 | 3107 | Zbývající soupeři W/O | PARTIAL | PARTIAL | GW | Ø |
| MA-15-0304 | 3107 | Ostatní skupiny beze zrušení/přestavby | PARTIAL | PARTIAL | GW | Ø |
| MA-15-0305 | 3109 | W/O group win + maximum 4/6 bodů | IMPLEMENTED | IMPLEMENTED | GS | Ø |
| MA-15-0306 | 3109 | W/O nevytváří smyšlené games/points pro ratios | IMPLEMENTED | IMPLEMENTED | GS | Ø |
| MA-15-0307 | 3109 | W/O není kariérní zápas ani H2H/rally/trvání | PARTIAL | PARTIAL | §16 GS | Ø |
| MA-15-0308 | 3111 | RET winner group win, max 4/6, loser 0 | PARTIAL | PARTIAL | T15-1 GS | Ø |
| MA-15-0309 | 3111 | RET pro oba úplně mimo games a points ratios | PARTIAL | PARTIAL | T15-1 GS | Ø |
| MA-15-0310 | 3111 | RET skutečné score/rally/důsledky v obecných statistikách | PARTIAL | PARTIAL | R15GROUP §16 §21 | Ø |
| MA-15-0311 | 3111 | RET není W/O, obecný sportovní win/loss | PARTIAL | PARTIAL | GS §16 | Ø |
| MA-15-0312 | 3111 | DQ/Default/ABN skupinový dopad otevřený | UNDECIDED | UNDECIDED | M | Ø |
| MA-15-0313 | 3115 | Hybrid postup dle frozen group positions a počtu | IMPLEMENTED | IMPLEMENTED | GF HY | Ø |
| MA-15-0314 | 3115 | Předem nastavené křížení, ne ranking ani Race reseed | IMPLEMENTED | IMPLEMENTED | HY | Ø |
| MA-15-0315 | 3117 | 4×2 předložený mapping příklad, není globální invariant | IMPLEMENTED | IMPLEMENTED | HY | Ø |
| MA-15-0316 | 3119 | Jednotné BO3 nebo BO5 ve skupinové fázi | IMPLEMENTED | IMPLEMENTED | GS GF | Ø |
| MA-15-0317 | 3119 | Navazující KO smí mít jiný formát | PARTIAL | PARTIAL | GF HY | Ø |
| MA-15-0318 | 3119 | Více čistých skupin nemá jednoho celkového vítěze | PARTIAL | PARTIAL | GF | Ø |
| MA-15-0319 | 3121 | Cross-group stejná místa porovnat jen stejné velikosti a formát | NOT IMPLEMENTED | NOT IMPLEMENTED | R15GROUP | Ø |
| MA-15-0320 | 3121 | Wins→group points→games ratio→point ratio meziskupinově | NOT IMPLEMENTED | NOT IMPLEMENTED | R15GROUP | Ø |
| MA-15-0321 | 3121 | Úplná shoda/nedostatek dat Admin, žádný skrytý fallback | NOT IMPLEMENTED | NOT IMPLEMENTED | R15GROUP | Ø |
| MA-15-0322 | 3121 | Meziskupinové pořadí nenahrazuje LL | PARTIAL | PARTIAL | R15GROUP LL | Ø |
| MA-15-0323 | 3123 | Preset 2×2 a 4×2 | PARTIAL | PARTIAL | R15GROUP | Ø |
| MA-15-0324 | 3123 | Ostatní konfigurace návrh celého symbolického KO | PARTIAL | PARTIAL | R15GROUP | Ø |
| MA-15-0325 | 3123 | Zkontrolovat úplnost, jedinečnost a realizovatelnost | IMPLEMENTED | IMPLEMENTED | GF HY | Ø |
| MA-15-0326 | 3123 | Upozornit na brzký rematch stejné skupiny | NOT IMPLEMENTED | NOT IMPLEMENTED | R15GROUP | Ø |
| MA-15-0327 | 3123 | Admin explicitně potvrdí/upraví, ne skrytá volba mappingu | PARTIAL | PARTIAL | GF HY | Ø |
| MA-15-0328 | 3123 | Univerzální optimalizace a mimořádné konfigurace otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-15-0329 | 3127 | Fairness výzkum nemění status platných rozhodnutí | PARTIAL | PARTIAL | R15POL §31 | Ø |
| MA-15-0330 | 3129 | Pouze povolená konfigurace, Run a sezonní verze | PARTIAL | PARTIAL | GF §4 | Ø |
| MA-15-0331 | 3129 | Historie uchová účinnou verzi, výsledek, provenance | PARTIAL | PARTIAL | GF §7 §25 | Ø |
| MA-15-0332 | 3129 | Experimenty izolované od aktivní historie | PARTIAL | PARTIAL | §3 §7 | Ø |
| MA-15-0333 | 3129 | Změny pravidel schválí Admin nikoli optimalizátor | PARTIAL | PARTIAL | R15POL §25 | Ø |
| MA-15-0334 | 3131 | Klasický KO pravidla nejsou libovolnými overrides | IMPLEMENTED | IMPLEMENTED | DA | Ø |
| MA-15-0335 | 3131 | Determinismus, isolation, history integrita nejsou sportovní volby | PARTIAL | PARTIAL | §3 §7 | Ø |
| MA-15-0336 | 3133 | Fairness kampaň a alternativy nejsou podmínkou PA | UNDECIDED | UNDECIDED | M | Ø |

Dílčí vzorek celkem 336 ID, 318 účinných, B 318 / C 318 posouzených; U 0/0. Další volné ID MA-15-0337. Pokryty první výřezy §15.1–15.15, nikoli uzavřená atomární inventura; zbývá rozdělit složené body, zkontrolovat překryvy a ověřit U a end-to-end PARTIAL. M2928 odkazuje na MA-15-0032 až 0034, MA-15-0115 zůstává jediným ID Q seed počtu. Pokračovat §16 (zápas), §17 (simulace), §18 (ranking), pak doplnit zbylé kapitoly.

23.12. doplnění z §18: existující ID MA-15-0138, MA-15-0139, MA-15-0140, MA-15-0141 aktualizována na PARTIAL, [T18-2](chapter_18.md) prokáže explicitní BYE downgrade a W/O exception na komponentě; late placement bez BYE receipt nikoli. Nativní/legacy full award path zůstává k ověření.

23.12. doplnění z §19: existující ID MA-15-0142, MA-15-0143, MA-15-0209 jsou PARTIAL na základě generic physical stage payout autority a statických pre-match replacement / W/O testů. §19 T19-2 a M3918: native prize payout není release gate PA.

## Residual R15A · §15.1 Entry decision a commitment · 23.12. 18:13 CET

**Frozen batch vs skutečná společná hráčská volba.** B/C [SeasonEntryBatchService](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/season_entry_batch_service.py#L145-L254) seřadí requested event IDs, vezme společný snapshot active roster/countries/tuning, pro každý event vyhodnotí jednotlivé hráče nezávisle se scoped RNG, až poté vytvoří application_decisions, field candidates a batch hash. P pro společný snapshot a no partial state; jednoho hráče neovlivní předchozí hráč, ale neporovnává program jako portfolio, jen samostatné skóre eventu. Batch vyžaduje pairwise-overlapping event cluster v jedné sezoně (#L120–134), což není obecný výběr všech veřejných možností v příslušných weecích. [Authoritative explicit slot](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/authoritative_run_simulation_driver.py#L1615-L1675) reviewed decisions under writer lock, exact Saved HEAD, aktivní identita, před Week Schedule adoption; ne obecná hráčská AI s prior state replacement a per-field version history. B/C older entry list generation přepočte seznam, C [native portfolio preferences](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_entry_portfolio.py#L700-L737) shromáždí pro všechny due public options individual score+evidence nad stejným life/perception; [resolve_entry_portfolio](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/entry_portfolio.py#L145-L221) complete canonical eligible key set, priority sort across events, retained/changed/withdrawn/re-entry new application id, locks/confirmed preserved. §6/R6H schedule/slots authority a §13/R13PUB notice. Důkaz score collection a společného priority assignment, ne komplexní optimalizátor celého kalendáře; P pro všechny širší kontrakty. Pokročilá kalibrace je otevřená, ne P0 důvod sám o sobě.

**Public list evidence (§15/0053):** [C Managed Entry History](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/gen2_managed_entry_history.py#L65-L140) authenticates Saved exact publication receipt, shodná prázdná odpověď pro neexistující/neoznámené Edition, per revision recent bounded scan; výslovně pokud atomic Save obsahuje více použitelných commands, pouze poslední list byl skutečně veřejný. To je správné vůči Saved-only integrity, ale není automaticky důkaz per-slot publication pro všechny operace M2724 (pokud dvě slot mutations skončí v jedné Save). Stávající native manual-save-per-step runner může mít jednoznačné sloty, neprokázán úplný ordinary workflow. Legacy explicit entry list read model pouze jednotlivé Saved artefakty; neplést s current native history, proto P. T13-5 points/notice gate, nativní actual notice před entries; žádná nová AI leakage sonda.

**R15A-1 · P1 · Unranked možnosti v AI nejsou plně součástí nativního portfolia.** [B/C EntryEngine](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/entries/engine.py#L156-L228) decide_entry počítá score z quality, tournament strength, tuning tour/category prestige, home-country affinity, traits a age + seeded RNG, ne z explicitní Ranked bodové tabulky. [Prestige/travel](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/entries/engine.py#L300-L318) čte kategorické tuning prestige, country affinity (ne skutečný předchozí→příští host), nikoli event.prize_money, title/reprezentace a ani event.prestige scalar přímo. To není požadavek na konkrétní váhy (M2730 otevřené), ale pozitivní důkaz že generic scorer explicitně neodfiltruje Unranked kvůli nulovým bodům, zároveň neprokazuje plnou motivační policy. C současný AutoQMainSpec/EntryPortfolio zdroj dědí [NativeQMainSpec.source_event](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_qmain.py#L121-L141) který explicitně vytvoří ranking_status="ranked", nonlegacy table. Nativní automatic Q/Main Portfolio proto nemá univerzální nabídku Unranked Editions, byť existují nativní jednotlivé group/unranked a generic score. P pro MA-15-0065/67; bez prokázaného úmyslného ignorování konkrétní hratelné nabídky. Doporučení (není rozhodnutí): Entry jako srovnatelný typed public option (ranked points zero for Unranked, explicit prestige/title/prize/etc podle schválených vah), nejdřív stejný eligibility a common frozen list, pak teprve kalibrovat. Žádné nově stanovované váhy.

**Commitment a discipline.** B/C batch #L296–335,494–531 zjišťuje overlaps včetně existujících accepted lists; unresolved conflict player count, resolved_count=0; nezvolí skrytě favorita. Není skutečně time-specific Main-close vs Q-close sankce. §13/R13AV C actual signed review _review_cutoffs (main_close and final_commitment), potential schedule overlap nebo travel_unresolved, jen intersecting weeks; bez vloženého obligations/travel v reálném frozen caller, confirmed status po final; MA-15-0069–86 P pro dílčí provisional/hold warning, ne plná v70 discipline authority. Explicitně nezaměňovat upozornění s proviněním či skutečným odečtem bodů. §20/MA-20-0003/04,0010–16 a §18 source version zeros: neexistuje automatická severity escalation podle prodlení/škody, rozlišené rychlé WD/no-show, proto N u 0075/78. Generic explicit zeros a history versions umí více effects, není napojení na plně verzované season disciplinary offense policy, P u 0079/81. Final Commitment post-withdrawal: [generic authoritative pre-draw withdrawal](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/authoritative_pre_draw_withdrawal.py), C [native single AutoQMain options](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_auto_entry.py#L317-L362) exact draw-week field candidates, no draw/prior withdrawal receipt; to podporuje dílčí pozdní odstoupení, ne automatic multi-Edition portfolio. resolve_entry_portfolio #L160–212 výslovně nezmění confirmed preference ani field-frozen app, withdrawal only provisional after. Není povolená broad postcommit withdrawal s reason, eligibility exemption a policy; P u 0085. v72 Reopen Entry Process budoucí extraordinary lifecycle (MA-15-0023 N, mimo PA).

**Manual entry & WC/RWC.** B explicit review slot je jednorázová autorizace bez full AI lock cycle. C [native_entry_lock](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_entry_lock.py#L99-L157) exact prior slot, clean Saved, provisional owned player, notice, audit proof; operation lock/unlock only, ordinal2..8, pouze next decision slot v témže týdnu, sets locked_through=position, nejvýše jeden lock v tomto slotu. To není obecný Manual change + indefinite/until specified date lock, §15/0087 P. [WildCardAuthority](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/wild_card_authority.py#L142-L218) explicit reserve_wild_card_player_ids ordered input, existence/unique/availability cap, reserve cursor, release original if direct. C [native_initial_wild_cards](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_initial_wild_cards.py) explicit reviewed synthetic/general reserve order and audit_reason, not AI proposal; older legacy ranking/nomination helpers do not supply AI suggested reserve order with player-specific reasons. N u MA-15-0093, nikoli absence RWC náhrad (další §15.8–13). C FAX reviewed fixture WC source explicit, no new weights and no claim actual all ATP WC.

**Lokátory:** M2665 intro k 0002/3 (Main/Qualification phases); M2694 heading default timing → 0026–32; M2701 example intro → 0033–36. Všechny tři aliasy, ne nové atomy. §15.1 všechny zaznamenané U posouzené. Další BYE/Q placeholders, LL a draw revision. Statické source reuse, žádný nový runtime test nebo MA. 

## Residual R15BY/LL/WD · §15.2–10 · 23.12. 18:20 CET

**R15BY – BYE a Q objekty.** [B/C ViewerRunTournamentsPage](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/ViewerRunTournamentsPage.tsx#L365-L395) exact Canonical Draw owner checks, Main + Q sections list full slots; drawSlotLabel#L40 explicitly BYE. [B/C Admin RunFirstDrawPanel](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunFirstDrawPanel.tsx#L309-L330) Main a Q slot table, seed/placeholder/BYE; [SavedTourEditionPage](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedTourEditionPage.tsx#L304-L335) Admin historical first-round pairing, later feeders nejsou v read response, odmítá domýšlet hrany. P pro explicitní technický pohled; není úplný vizuální přepínač pro celý draw, native C shell samostatný. Kompaktní přepínač, který skryje prázdný zápas a hráče vizuálně přesune do následujícího kola, nezjištěn grep compact/technical/hide/show BYE v actual UI; oddělené published results columns nejsou totéž. MA-15-0133/34 N, rozložení/ovládání může později, ne stejná priorita jako základ sportu. [DrawRevisionBuilder.full_redraw](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/draw_revision_authority.py#L762-L785) zachová Q1..Qn linkage set/order při component redraw, canonical draw Q placeholder je stable whole slot identity, ale samostatný Admin manual move Q3 s vazbou není doložen v builderu nebo UI (MA-15-0147 N, ne výtka k random placement). §15.2/3/6/7 bez recorded U; D02 ATP version exception a GQ chybějící skupinová kvalifikace zůstávají. 

**R15LL – LL skutečná způsobilost a ochota.** Již FIND-15-004: [B/C store](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/tournament_lucky_loser_authority.py#L258-L314) převádí všechny canonical Q match receipts na winner, loser, round, result fingerprint, bez termination reason; [LL evidence/order](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/lucky_loser_authority.py#L271-L282) a builder#L492–540 zahrne každou loss sorted by reached round, actual TRS. Auto-BYE terminal je oddělená authority, zákaz competitive receipt u auto-BYE. [MatchTerminationReason B/C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/models.py#L16-L18) pouze COMPLETED/RETIREMENT; W/O je oddělený nonplayed source, DQ typed outcome chybí (§16). Nelze z toho vydat LL DQ/W/O exclusion za verified (P), ani tvrdit že takový receipt byl skutečně přijat v Q. Explicitní versioned LL eligibility policy pro Run/season není ve frozen order schema v1/v2 (nese source/target fingerprints a BYE evidence, ne policy) — N pro MA-15-0179; v72 schválený default RET exclusion se ztrácí, dřívější INCORRECT MA-15-0177 zůstává.

[FillAuthorityBuilder B/C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/lucky_loser_authority.py#L648-L715) bere caller-supplied unavailable IDs, canonical sorted set prior-assigned, next exact placeholder, přeskočí unavailable a exhausted přepne na explicit external reserve fallback; není to samostatný hráčský AI choice, skutečné willingness a travel. [DrawRevisionBuilder LL fill](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/draw_revision_authority.py#L1792-L1865) nahradí exact frozen LL physical slot, nesmí vytvořit withdrawal evidence, bez nového seeding. Chybí explicitní offer/refuse/confirm ledger a link na discipline no-show (MA-15-0182/83 N, 0180 P pouze explicit availability skip). Nedostupný nebo odmítající hráč se může objevit v unavailable, není to důkaz schváleného chování refusal bez sankce. §20 no-show, severity a health exemption nepropojeny. §18/T18-2 direct later replacement first actual loss ranking unlock může být nesprávný v syntetické component probe, §19/T19-2 payout completeness poznámka: points=unlocked stage, payout=actual physical stage. Obě generic autority existují, ale ne plně ověřený LL variant v nativním writeru => MA-15-0197 P. Doporučení (není rozhodnutí): přidat přesný original completion reason a source-specific eligibility v okamžiku elimination, následný evidence-based willingness offer/decline/confirmation s explicitní dostupností; zachovat actual TRS + reached round bez redefinice sportovních priorit. Test actual persisted RET Q plus eligible rival až v implementačním PR (neopakuji starý test). 

**R15WD – atomicita a deadline.** [CanonicalPreDrawWithdrawal](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/authoritative_pre_draw_withdrawal.py#L158-L171) transaction + frozen field fingerprint. [EntryField.repair_pre_draw](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/entry_field.py#L510-L595) requested sorted unique withdrawal set před rankovaným candidate pool, deterministic promotion/backfill, retry no-op. Pozitivní část nezávislosti na pořadí pre-draw hromadného field repair; [ReplacementSourceAuthority](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/replacement_source_authority.py#L364-L427) vybírá jednotlivý konkrétní slot z predecessor a prior LL assignments, field+WC+LL+seed cascade pro celé stejné procesní okno není prokázaný atomický společný command. P MA-15-0212, ne tvrzení actual order-dependent bug. §20/R13AV skutečné health evidence není sanction exemption policy, MA-15-0213 N; C actual same-site cutoff warning/transfer certificate a slot collision guards, ne úplné travel/availability, tedy 0214 P. Zrušení/organizátor release není modelovaná samostatná sanction authority (0215 N, v72 Cancelled/Postponed mimo PA). Draw week initial publish: C portfolio pending = reviewed draw_week and exact Saved prior decisions, C UI after Save draw detail a explicit receipt/provenance, B generic read-only Canonical Draw as available from Saved; §13 T13-1/2 generic source bez true public version, publikace automaticky na začátku draw weeku pro všechny skutečné Edition není doložena => 0220 P. V date/closure guards nepřidáváme nový timing rozhodnutí.

**Lokátory:** M2778 intro diagnostiky → MA-15-0107–13; M2788 reference table, M2790/91 hlavička již 0114; M2819 intro seed group (0119–22); M2873 Q layers intro → 0155–58; M2921 LL criteria intro → 0185–87; M2928 external fallback intro → 0189–90; M2943 Q redraw phases intro → 0201–05. Devět aliasů. R15BY/LL/WD statická kontrola/reuse, žádný nový test ani MA. §15.2–10 recorded U uzavřené. Dále §15.11–15.

## Residual R15EDIT/MODE/BADGE/GROUP/POL · §15.11–15 · 23.12. 18:23 CET

**R15EDIT — automatická repair není interaktivní editace.** B/C [DrawRevisionBuilder](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/draw_revision_authority.py#L703-L785) přijme affected_draw_types pouze Main/Qualification, withdrawal set a seed; při redraw mimo dotčenou komponentu uchová předchůdce a uvnitř drží Q identity. Seed cascade/frozen/LL/WC jsou samostatné cílené operace. [Admin Draw API](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_tournament_draw_authority.py#L192-L250) skutečný preview a samostatný commit pouze pro frozen Main replacement, s validation 422/conflict 409; generate/commit-input jako oddělené commandy. Stock Admin draw panel zobrazuje immutable canonical draw a připravuje initial seed. N pro selective unseeded/half/quarter/seed group/custom locks, reroll uvnitř preview a manual swap; P pro preview/confirm, valid-only activation a tvrdé invarianty, neboť supported replacement je validovaný, nikoliv široký interaktivní editor s dočasně neplatným stavem. Žádná explicitní kritická ruční full redraw výjimka po odehraném Main ani swap dvou dosud nehrajících s dopadovým preview nebyla nalezena; absence těchto funkcí neznamená automaticky nesprávný frozen repair. Doporučení (nikoli změna pravidla): draft patch scope s immutable base fingerprint + validator + Save receipt; až po potvrzení nová revision, žádný přepis výsledků. Základní automatic operation má přednost před vizuálním editorem pro první hratelný běh, ale povinné Master položky zůstávají N/P.

**R15MODE:** §17 T17-1 a native manual Save gates: legacy simulation/task driver a jednotlivé explicitní sportovní commandy navazují na Saved state, nikoli výlučný globální přepínač; obecný přechod z libovolného přípustného Manual edit/forced výsledku na ordinary native Simulate-to-target však chybí nebo je nedoložen. P MA-15-0263, nenásobit stejný product blocker.

**R15BADGE:** v B/C [Viewer drawSlotLabel](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/ViewerRunTournamentsPage.tsx#L32-L45) skutečně renderuje identity, seed i entry_status současně; [SavedTourEditionPage](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedTourEditionPage.tsx#L311-L325) zvlášť seed i direct fallback. Přímý nenasazený tak explicitně nese entry label v Admin detailu a seeded entry samostatný seed a status, v rozporu s display precedence M3050/57 (INCORRECT, nikoli sportovní zařazení). P relevantní identity/status a individuální přesnost, ale chybí výchozí jednotný bracket badge styl a skupinový tier [9/16] + Q/LL/WC, žádný společný detail toggle. Absence samostatných hide přepínačů sama nedokazuje kompletní kontrakt. Nízká relativní priorita proti actual play.

**R15GROUP:** §16 a §21 selected Saved Match History považuje validní RET scoreline za played, ne W/O; T15-1 skupinový RET policy path je dílčí a T16-1 RET0/frozen native receipt gap, úplné skutečné history/physical consequences napříč group sportem P. Obecné standings builder rankuje uvnitř jednotlivé skupiny, [hybrid entrants](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/hybrid_knockout_entrants_authority.py#L89-L130) mapuje explicitně group_index/finishing_position, ne nejlepší druhé napříč skupinami. Grep cross_group/cross-group/rematch + přesná format/standings/LL source read na obou pinech: nenalezena meziskupinová autorita ověřující planned size + format s kompletní posloupností kritérií a explicit Admin tie/no-data case. N 0319–21; P 0322, protože samostatné LL pořadí existuje, group Q chybí. B legacy Finals 2x2 křížení v [engine](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/finals/engine.py#L116-L145); C reviewed FAX/ATP explicit config 2x2, ne univerzální nabídka 2x2 a 4x2 presetů. [Stock GroupFormatSetupPanel](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/GroupFormatSetupPanel.tsx#L160-L205) obě větve vyžadují ruční volbu každé první dvojice ze symbolických pozic, potvrzení exact scope, žádné automatické crossing. [FormatAuthority](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/format_authority.py#L177-L220) power-of-two, přesný count, unique all sources, ale ne brzký rematch advisory; [BracketBuilder](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/hybrid_knockout_bracket_authority.py#L135-L202) až po actual entrants sestaví kompletní KO s winner feeder references. P 0323/24 (částečná schopnost, ne návrh předem), N 0326; nemanipulovat s příkladem 4x2 jako jediným povinným mappingem. Doporučení: deterministic explicitní návrh + validate rematch distance jako advisory, Admin confirms; oddělit cross-group comparator od LL. Žádný nový algoritmus ani fallback nepřidán.

**R15POL:** Master 15.15 governs audit, žádný dokončený fairness research nemění platná pravidla. Existují immutable effective group rules a manual explicit adoption (GroupFormatSetupPanel rulesScope/confirmation), Lab experimenty odděleně, není nalezen běžný optimizer měnící platnou policy; obecná versioned Admin activation pro všechny povolené rule domains není doložena (§4/25/31). P 0329/33, nikoli důkaz skutečné automatické změny. 

**Zbývající lokátory:** M2659 chapter scope → MA-15-0001 a §6/13/17; M3019 invariant intro → 0252–55; M3052 styles intro → 0269–72; M3086/87 tabulková hlavička → 0289–98 (actual group point table). 5 aliasů, celkem 17 lokátorů reconciled. Všech 318 evidovaných E posouzených B/C (U0/0); stále ne úplná atomizace a žádný nový runtime test nebo MA. Přesná scope a semantic overlap zůstávají otevřené; následuje §16.
