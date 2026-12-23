# §19 · Prize money a finance (dílčí audit)

[Osnova](chapter_index.md) · [Metodika](README.md) · [§18](chapter_18.md) · [§15](chapter_15.md)

23.12.2026 · B fa4cd02dc5227768f75b3d12d3501a40ded30a68, C ae7f73098186bfb709db4db2ce9c1b5c27e51ef3. **Scope: M3918 v71 výslovně odkládá prize money, payout a kariérní finance mimo první pre-alpha release gate.** Platné budoucí požadavky evidujeme, ale nerozptylujeme prioritu hratelnosti. M3922–3949 odlišný Financial Level 0–10 bez účtu zůstává pre-alpha testovací požadavek.

## Důkazy

- CFG · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/models.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/models.py), `_validate_prize_money_configuration`, PRIZE_MONEY_STAGE_ORDER. Optional partial/unknown stage values, měna, známé částky striktně stoupají v celé Q/Main sequence, známé částky vyžadují original currency. Legacy aggregate prize_money oddělená compatibility hodnota, ne doložená druhá payout authority. Ostatní formáty mají group_position stages. Před publikací ranked point config nesmí být zaměněna s prize; §13–14.
- PA · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/prize_money_award_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/prize_money_award_authority.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/result_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/result_authority.py); `build_tournament_prize_money_award_authority` pro každý result player vybírá přesně reached_stage, ignoruje ranking unlock a nesčítá Q prize při Main. Frozen amount/status/currency/config fingerprint, known sum, unknown count. Generic v5 tournament source uchovává proof. [Existující B testy](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_run_owned_tournament_points.py#L307-L380) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_run_owned_tournament_points.py#L307-L380) vědomě napodobují pre-match replaced D→R, D není v result/points/prize (nově neprovedeny). [B payout testy](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_run_owned_tournament_points.py#L605-L726) pokrývají known/partial/WO payout a frozen source, další Q/Main single payout a Q section geometry [L800-L875](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_run_owned_tournament_points.py#L800-L875). Neopakujeme již existující testy. T19-2 nová mezera actual entrant count vs physical stage. DQ/ABN typy již §16/18, bez fingovaného winner payout. Případ Q winner skutečně odehrál Q a následně withdraw před MD je jiný než withdrawal před jakýmkoli zápasem Edition (viz §18).
- NAT · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/authoritative_slot_matches.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/authoritative_slot_matches.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/hybrid_tournament_closure.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/hybrid_tournament_closure.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/pure_groups_tournament_closure.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/pure_groups_tournament_closure.py); současní generic consumers prize authority. Native [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/native_canonical_ranked_awards.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/native_canonical_ranked_awards.py) a calendar groups completion řeší sportovní result/ranking, žádný volající prize builder pro nativní Gen II dotčené cesty nebyl nalezen. To je očekávatelná scope mezera M3918, ne blocker pre-alphy. Nezavádět účetnictví.
- FX · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/player_prize_money_history.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/player_prize_money_history.py); branch-scoped history, known/unknown/not_configured/historical_unavailable, immutable reference a season/career per-currency subtotals. `reporting_currency_status="requires_historical_fx_authority"` výslovně přiznává chybějící historický směnný kurz; API Admin [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_player_prize_money.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_player_prize_money.py). Nekonvertuje dnešní FX ani nevymýšlí mixed-currency součet. Viewer/reporting FX budoucí scope.
- FIN · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/turn_pro_perception.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/turn_pro_perception.py), `TurnProObservation.financial_level: int|None` omezené 0–10, komentář explicitně “not modelled yet”; `perceive_self` odmítá každou nenulovou **i nulovou** zadanou numerickou hodnotu (ve smyslu not None) a vždy zapíše None. Vyhledání financial_level/resource_recovery v engine na obou pinech našlo pouze tento placeholder. Žádná canonical player sporting record authority, weekly financial update, soft gate, health/recovery policy ani resource modifier, a tedy ani obecné účetnictví/ligové income. §11/§17 aktuální health/recovery/fatigue fungují jinak, nelze z nich odvodit Financial Level. T19-1.
- AI · §15 native entry portfolio, §11 preferences a population, §17 match simulation. Finanční prize impact na volbu turnaje nedoložen; missing prize neinterpretovat jako zero. Calibration specific levels, family/club support and elite support distribution zůstávají otevřené, existence mechaniky nikoli.

### T19-1 · testovací Financial Level je stále explicitně unknown

Python 3.12 izolované kopie, B/C shodný blob turn_pro_perception.py `70661d21b1749258e8843edf4e3aa26da78e91d5`. Použit skutečný `default_self_perception_policy()`, canonical 57 attributes všechny 100, run_id audit, A, seed71, week_ordinal3. Volání `perceive_self` s financial_level=None, 0, 10. Obě revize: None přijato a pozorování zapisuje None; 0 a 10 ValueError “Financial Level is not modelled yet; record it as unknown”. První pokus chybně konstruoval policy bez povinných polí, nepoužit jako důkaz; následný platný input zopakován přesně. Neprokazuje účinek neexistujícího levelu; prokazuje explicitní fail-closed placeholder.

### T19-2 · fyzická kapacita 32 vs 24 entrants v prize completeness (mimo PA gate)

B/C shodný blob prize_money_award_authority.py `b48ab0f8d88cc8579bfcf05c8a368291e0b8ce36`. Typed synthetic FAX release-fixture Edition: 24 skutečných MD entrants, 8 BYE, 16 Q entrants/4 spots (4×4), 2 WC. `build_fax_reference_bracket_topology` potvrzuje fyzickou kapacitu32. Payout table original EUR, QSF1/QF2 (qualification_final), MD R16 4/QF8/SF12/F20/champion30, úmyslně bez R32. `_required_prize_money_stages` na obou pinech vrátí QSF, Q final, R16, QF, SF, F, champion; chybí R32. Poté minimal typed result authority v1 fixture s champion A, finalist B, LL C po Q i MD na SF, D R32. Žádné skutečné match receipts nebo Saved kariéra; izolujeme payout mapping.

| B/C identické | Stav |
|---|---|
| config status | complete |
| total prize pool status / amount | incomplete / null |
| payout A/B/C/D | EUR30 / EUR20 / EUR12 / unknown null |

Pozitivní: LL C právě jeden MD payout, D nikdy automatická zero, souhrn pool správně incomplete. Rozpor: config řekne complete i při chybějícím reachable physical stage R32; generic builder zde bere entrant count ve FAX eventu namísto next pow2. Pokud generic CalendarEvent.main_draw_size znamená už fyzickou kapacitu, tento problém nevzniká; v budoucnu sjednotit data contract s canonical geometry. Není z toho odvozena chybně uložená skutečná Auszahlung/season summary. M3918 mimo PA.

## FIND-19-001 · P1 (pre-alpha scope) · Financial Level vyžadován, stále jen unknown

T19-1. Validované hodnoty 0 i10 odmítnuty, žádná týdenní state authority, ani sportovní malá kontextová recovery modifikace. Prize money mohou a mají zůstat missing podle v71, to neruší 0–10 state. Hratelný FAX bez účetnictví je slučitelný s jednoduchou schválenou úrovní zázemí; přesné hodnoty a model ještě vyžadují kalibraci/rozhodnutí, nevymýšlíme je. První acceptance: historie 0–10 u každého hráče, Week Transition verzovaný update, independent unknown prize signal, health/travel effects malé, configurable/off, žádný přímý výkonový bonus; jeden resource recovery vliv nejvýše jednou během delší pauzy.

## FIND-19-002 · P3 (výslovně mimo PA gate) · Prize table completeness při BYE padding

T19-2. Prize money základní výpočet v generic cestě je významně implementovaný; fyzické stage a completeness pro non-power-of-two source count mohou divergovat. Není důvod nyní simulovat reálný FX nebo tvořit finanční účet. Při pozdějším payout modelu odvozovat reachable stages z jednoho exact Draw geometry contract spolu s ranking table, avšak **payout skutečný physical stage** a ranking unlocked stage zůstávají oddělené podle Masteru. Prokázat nativní writer a historické fx až v jejich schváleném release scope.

## PROPOSAL-19-001 · vlastní doporučení

Neodkládat pre-alpha kvůli měnám/kariérním součtům. Prioritou lehký explicitní Financial Level a selected provenance, který může mít Unknown signály, nikoli platební systém. Zachovat stávající prize immutable evidence, při integraci nativního payout použít stejnou sportovní result source a nevyžadovat novou finanční konfiguraci. Číselné váhy navrhnout až po odděleném testování. Rozhodnutí vlastníka tím neměníme.

## Inventura (dílčí)

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-19-0001 | 3880 | Prize money evidence a výpočet jako budoucí engine schopnost | PARTIAL | PARTIAL | PA FX | Ø |
| MA-19-0002 | 3880 | Měny, částky a využití Edition konfigurovatelné | PARTIAL | PARTIAL | CFG PA | Ø |
| MA-19-0003 | 3884 | Úplná, částečná či nenakonfigurovaná prize tabulka povolena | IMPLEMENTED | IMPLEMENTED | CFG PA | Ø |
| MA-19-0004 | 3884 | Chybějící prize neblokuje notice, entry, draw ani play | PARTIAL | PARTIAL | CFG NAT | Ø |
| MA-19-0005 | 3884 | Úplná finanční konfigurace povinná v některé pozdější verzi | UNDECIDED | UNDECIDED | M | Ø |
| MA-19-0006 | 3886 | Známé prize se vypočítá, vyplatí a historicky uloží | PARTIAL | PARTIAL | PA NAT | Ø |
| MA-19-0007 | 3886 | Hráč výplaty, totals per season a career | PARTIAL | PARTIAL | FX | Ø |
| MA-19-0008 | 3888 | Missing = Unknown/not configured, nikdy automatická payout nula | IMPLEMENTED | IMPLEMENTED | PA | Ø |
| MA-19-0009 | 3888 | Partial table známé payouts, neznámé zůstanou null a pool incomplete/unknown | PARTIAL | PARTIAL | PA T19-2 | Ø |
| MA-19-0010 | 3888 | AI ignoruje unknown amount, neinterpretuje jako nula | PARTIAL | PARTIAL | R19AI + AI | Ø |
| MA-19-0011 | 3890 | Stage známá částka na hráče, ne stage aggregate | IMPLEMENTED | IMPLEMENTED | PA | Ø |
| MA-19-0012 | 3890 | Strictly increasing známé hodnoty Q→Main i mezi unknown stages | IMPLEMENTED | IMPLEMENTED | CFG PA | Ø |
| MA-19-0013 | 3890 | Pokud obě známé nejnižší Main payout > nejvyšší Q payout | IMPLEMENTED | IMPLEMENTED | CFG PA | Ø |
| MA-19-0014 | 3892 | Prize pool z počtu hráčů ve stages × částka, Q i MD | PARTIAL | PARTIAL | PA T19-2 | Ø |
| MA-19-0015 | 3892 | Žádná druhá nezávislá autoritativní aggregate suma | PARTIAL | PARTIAL | CFG PA | Ø |
| MA-19-0016 | 3894 | Q loser payout svého konečného Q stage | IMPLEMENTED | IMPLEMENTED | PA | Ø |
| MA-19-0017 | 3894 | Qualifier a LL v MD pouze jeden payout dle skutečného MD stage, bez přičtení Q | IMPLEMENTED | IMPLEMENTED | PA T19-2 | Ø |
| MA-19-0018 | 3900 | Abandoned po startu vyřazení zachovají payout stage | NOT IMPLEMENTED | NOT IMPLEMENTED | §16 §18 PA | Ø |
| MA-19-0019 | 3900 | Abandoned aktivní hráči loser payout nejvyššího dosaženého fyzického stage | NOT IMPLEMENTED | NOT IMPLEMENTED | §16 §18 PA | Ø |
| MA-19-0020 | 3900 | Bez platného winner žádný winner payout | NOT IMPLEMENTED | NOT IMPLEMENTED | §16 §18 | Ø |
| MA-19-0021 | 3902 | Žádný plat hráčů | IMPLEMENTED | IMPLEMENTED | FIN | Ø |
| MA-19-0022 | 3904 | Neodečítat travel/ubytování/turnajové výdaje | IMPLEMENTED | IMPLEMENTED | FIN | Ø |
| MA-19-0023 | 3906 | Budoucí bonusy mimo současný rozsah | UNDECIDED | UNDECIDED | M | Ø |
| MA-19-0024 | 3908 | Známá výplata uložena v original Edition měně | IMPLEMENTED | IMPLEMENTED | PA FX | Ø |
| MA-19-0025 | 3910 | Globální reporting currency kdykoliv volit | NOT IMPLEMENTED | NOT IMPLEMENTED | FX | Ø |
| MA-19-0026 | 3910 | Reporting pouze display, nepřepisuje original amount/currency | PARTIAL | PARTIAL | FX | Ø |
| MA-19-0027 | 3912 | Historický week-specific exchange rate výplaty | NOT IMPLEMENTED | NOT IMPLEMENTED | FX | Ø |
| MA-19-0028 | 3912 | Run-editable weekly FX rate table | NOT IMPLEMENTED | NOT IMPLEMENTED | FX | Ø |
| MA-19-0029 | 3914 | Viewer payout originální + přepočet v závorce | NOT IMPLEMENTED | NOT IMPLEMENTED | FX | Ø |
| MA-19-0030 | 3914 | Sezonní/career primárně reporting currency | NOT IMPLEMENTED | NOT IMPLEMENTED | FX | Ø |
| MA-19-0031 | 3916 | Přesné částky, FX zdroj, base currency, rounding, inflace otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-19-0032 | 3918 | Prize výplaty a sums nejsou release gate PA, absence neblokuje | PARTIAL | PARTIAL | NAT CFG | Ø |
| MA-19-0033 | 3918 | Financial Level PA bere missing prize jako unknown vstup | PARTIAL | PARTIAL | FIN T19-1 | Ø |
| MA-19-0034 | 3922 | Dynamický Financial Level 0–10 pro každého hráče | NOT IMPLEMENTED | NOT IMPLEMENTED | FIN T19-1 | Ø |
| MA-19-0035 | 3922 | Není money účet/balance/měna/platy/smlouvy/rozpočet | IMPLEMENTED | IMPLEMENTED | FIN | Ø |
| MA-19-0036 | 3924 | Význam 0 minimální, 10 téměř neomezené zázemí; mezistupně/distribuce k testu | UNDECIDED | UNDECIDED | M | Ø |
| MA-19-0037 | 3926 | Odhad z family, club/federation, Elite Support, standing, úspěch a známé prize | NOT IMPLEMENTED | NOT IMPLEMENTED | FIN | Ø |
| MA-19-0038 | 3926 | Prize může zvýšit level, není podmínkou, neznámé není nula | NOT IMPLEMENTED | NOT IMPLEMENTED | FIN | Ø |
| MA-19-0039 | 3926 | Vysvětlitelné zdroje odhadu nejsou finanční účet | NOT IMPLEMENTED | NOT IMPLEMENTED | FIN | Ø |
| MA-19-0040 | 3928 | Country Elite Support posouvá pravděpodobnostní distribuci, nikoli pevnou individuální hodnotu | NOT IMPLEMENTED | NOT IMPLEMENTED | FIN | Ø |
| MA-19-0041 | 3928 | Strong family/club support může převážit slabý country support a naopak | NOT IMPLEMENTED | NOT IMPLEMENTED | FIN | Ø |
| MA-19-0042 | 3930 | Každý Week Transition vyhodnotí level | NOT IMPLEMENTED | NOT IMPLEMENTED | FIN | Ø |
| MA-19-0043 | 3930 | Pomalý běžný vývoj, ne skok po obyčejné výhře/nákladném turnaji | NOT IMPLEMENTED | NOT IMPLEMENTED | FIN | Ø |
| MA-19-0044 | 3930 | Nová významná podpora rychlejší růst, ztráta/absence/long load pomalý pokles | NOT IMPLEMENTED | NOT IMPLEMENTED | FIN | Ø |
| MA-19-0045 | 3932 | FAX výchozí distribuce štědřejší než kopie tenisu | NOT IMPLEMENTED | NOT IMPLEMENTED | FIN | Ø |
| MA-19-0046 | 3932 | TOP1000 vysoká pravděpodobnost běžného Tour zajištění, ne absolutní garance | NOT IMPLEMENTED | NOT IMPLEMENTED | FIN | Ø |
| MA-19-0047 | 3934 | Ligový squash jen world explanation, žádná simulace/entity/income/log | IMPLEMENTED | IMPLEMENTED | FIN | Ø |
| MA-19-0048 | 3936 | Finance primárně soft AI factor travel/tournament/prep/equip/recovery/health | NOT IMPLEMENTED | NOT IMPLEMENTED | FIN AI | Ø |
| MA-19-0049 | 3936 | Hard block pouze extrémní resource mismatch bez podpory | NOT IMPLEMENTED | NOT IMPLEMENTED | FIN AI | Ø |
| MA-19-0050 | 3936 | Exact soft/hard thresholds a váhy otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-19-0051 | 3938 | Malé verzované účinky, snadno vypnutelné, percent units | NOT IMPLEMENTED | NOT IMPLEMENTED | FIN | Ø |
| MA-19-0052 | 3940 | Mírná prevention injury/illness | NOT IMPLEMENTED | NOT IMPLEMENTED | FIN | Ø |
| MA-19-0053 | 3941 | Mírně lepší At Risk detection | NOT IMPLEMENTED | NOT IMPLEMENTED | FIN | Ø |
| MA-19-0054 | 3942 | Mírně lepší hojení/recovery | NOT IMPLEMENTED | NOT IMPLEMENTED | FIN | Ø |
| MA-19-0055 | 3943 | Lepší access quality prep/equipment/travel/health care | NOT IMPLEMENTED | NOT IMPLEMENTED | FIN | Ø |
| MA-19-0056 | 3945 | Inborn susceptibility/recovery separate, finance nepřepisují biologii | PARTIAL | PARTIAL | FIN §11 | Ø |
| MA-19-0057 | 3947 | Žádný obecný performance bonus ani double count | PARTIAL | PARTIAL | FIN §17 | Ø |
| MA-19-0058 | 3947 | Během match jen slabý Resource Recovery Modifier při game/medical break | NOT IMPLEMENTED | NOT IMPLEMENTED | FIN §17 | Ø |
| MA-19-0059 | 3947 | Nikdy po každé rally a jen jednou v recovery | PARTIAL | PARTIAL | FIN | Ø |
| MA-19-0060 | 3947 | Same attributes/states/prep/recovery inputs, mimo povolený recovery rozdíl finance nedává bonus | PARTIAL | PARTIAL | FIN | Ø |
| MA-19-0061 | 3949 | Počáteční distribuce, update, přesné váhy/thresholds/modifiers otevřené | UNDECIDED | UNDECIDED | M | Ø |

M3896, 3898 odkazují na existující MA-15-0142/0143/0209 a MA-16-0031/0038 a ostatní DQ IDs. První čtyři aktualizovány, ne nová ID.

Dílčí vzorek 65 ID, 59 účinných, 59 B / 59 C posouzených (R19, čtyři nezávislé prize-specific doplnění). Další volné ID MA-19-0066. Scope podle release gate.

## R19 · Poslední evidované U a prize-specific locators

B/C průchod rozhodovacími entry moduly neukazuje žádný prize_money/prize_amount vstup (legacy entries engine a C entry_portfolio/native_entry_portfolio_slot §15). To znamená, že nyní není implicitně dosazena 0, ale zároveň se nerozlišuje známá odměna od Unknown v rozhodnutí: obě se ignorují. P pro 0010, ne plná motive authority. PA builder zachovává null/known explicitně, což není sportovní AI. Finanční Level T19-1 explicitní unknown a pre-alpha requirement oddělené od v71 deferred prize; žádný nový test ani výpočet.

M3896/98 byly v evidence PA popsány bez vlastních atomických ID. Jsou speciální payout pravidla nezávislá na rankingovém unlocku, proto 4 nové stabilní ID; DQ již MA-16-0034/37/38 (bez duplikace). [B builder](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/prize_money_award_authority.py#L199-L265) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/prize_money_award_authority.py#L199-L265) skutečně bere result.players a jejich reached_stage, ne ranking unlock. Převzaté přesně vymezené testy PA 307–380,605–726, T19-2: generic replacement před prvním zápasem nezahrne D do result a prize, W/O jako stage progression bez played match effect, ale delegated Native closure nemá payout authority a T19-2 incomplete physical32 actual24. P pro produktový kontrakt, ne právě provedené varianty RET po BYE/late placement. Není pre-alpha release gate M3918. U všech 59 recorded E B/C posouzeno.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-19-0062 | 3896 | Payout podle skutečného finishing stage nezávisle na ranking unlock | PARTIAL | PARTIAL | R19PA PA NAT | Ø |
| MA-19-0063 | 3896 | Po BYE/late placement, první played loss/RET payout skutečného kola | PARTIAL | PARTIAL | R19PA PA T19-2 §16 §18 | Ø |
| MA-19-0064 | 3896 | W/O progression odemyká payout dosaženého kola bez played/H2H win | PARTIAL | PARTIAL | R19PA PA §16 §21 | Ø |
| MA-19-0065 | 3898 | Nahrazený před prvním skutečným zápasem bez payout | PARTIAL | PARTIAL | R19PA PA (existing replacement test, not rerun) | Ø |
