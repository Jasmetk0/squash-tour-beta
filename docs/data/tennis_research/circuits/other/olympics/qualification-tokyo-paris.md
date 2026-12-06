# Olympic tennis qualification — Tokyo 2020 and Paris 2024

**Status: ROZPRACOVÁNO; C.6, 2026-12-06.** Dated qualification policies, not historical defaults or engine implementation. See [history and ATP awards](README.md).

## Sources
- Q20 [Tokyo qualification system, amended 29 April 2021](https://www.itftennis.com/media/2619/qualification-system.pdf), pp.1–7, text retrieved, screenshot failed.
- Q24 [Paris qualification system, 13 February 2024](https://www.itftennis.com/media/8035/paris-2024-olympic-tennis-event-qualification-system.pdf), sections B–G, visual checks PDF indices 0 and 2, other clauses text.
- E24 [Paris eligibility rule, regulation 7 extract](https://www.itftennis.com/media/7241/olympic-tennis-event-eligibility-rule-paris-2024.pdf), pp.1–3, text retrieved, screenshot failed.
- R20 [Tokyo regulations earlier revision](https://www.itftennis.com/media/2451/tokyo-2020-olympic-tennis-event-regulations.pdf#page=13), indexed excerpt still states 7 Jun ranking; not final qualification revision.
- N20 [ITF revised entry date notice](https://www.itftennis.com/en/news-and-media/articles/itf-revises-entry-ranking-date-for-tokyo-olympic-tennis-event/).
- F20 [ITF Tokyo FAQs 20 July 2021](https://www.itftennis.com/en/news-and-media/articles/tokyo-2020-olympic-tennis-faqs-draws-nominations-and-key-players/).
- N24 [ITF Paris entries announcement](https://www.itftennis.com/en/news-and-media/articles/itf-announces-entries-for-paris-2024-olympic-tennis-event/).
- U24 [ITF Paris universality allocations](https://www.itftennis.com/en/news-and-media/articles/first-players-confirmed-to-take-part-in-olympic-tennis-event-at-paris-2024/).
No PDF hashes. Source revisions matter; approval dates are not dates of all operative rules.

## Quotas and ranking snapshots
| Parameter | Tokyo 2020 (2021) | Paris 2024 |
|---|---:|---:|
| Nominal total distinct athlete quota per gender |86|86|
| Max per NOC per gender |6|6|
| Singles draw |64|64|
| Max singles per NOC |4|4|
| Same-gender doubles draw |32 pairs|32 pairs|
| Max same-gender pairs per NOC |2|2|
| Mixed draw |16 pairs|16 pairs|
| Max mixed pairs per NOC |2|1|
| Qualification rank snapshot |14 Jun 2021|10 Jun 2024|

The quota counts persons, not draw positions; an athlete may enter multiple disciplines. Do not add 64 singles and 64 doubles participants to obtain unique athletes. NOC/association nomination and acceptance required in addition to ranking and eligibility. Q20/R20 ranking-date discrepancy resolved by dated Q20 amendment and N20: 14 Jun replaces 7 Jun following Roland Garros rescheduling; original 2020 cutoff had been 8 Jun 2020 (ITF [2018 Asian Games report](https://www.itftennis.com/en/news-and-media/articles/istomin-and-wang-take-big-step-toward-tokyo-2020/)). The old date remains historical plan, not actual qualification. Q20 timelines: ITF confirmation by 16 Jun, NOCs confirm and submit doubles nominations by 22 Jun. No assumed identical Paris deadlines. Protected/special rankings only under the edition-specific regulations.

## Singles selection
| Allocation per gender | Tokyo Q20 | Paris Q24 |
|---|---:|---:|
| Direct by eligible ranking |56|56|
| Pan American Games winner and runner-up |2|2|
| Asian Games winner |1|1|
| African Games winner |1|1|
| Europe unrepresented NOC |1|0 (not this mechanism)|
| Oceania unrepresented NOC |1|0 (not this mechanism)|
| Prior Olympic singles champion or GS singles champion |1|2|
| Conditional host place |1|1|
| IOC universality place separate from continental places |0|1|
| Total nominal |64|64|

Tokyo Q20 top300 for continental and previous champion places, Paris Q24 top400; subject to national quotas and eligibility. Continental Games medalist with DA ranking uses continental slot, not double counted. Champion allocation highest number of eligible singles titles then best ranking, subject to quota and no DA; not a universal wild card for any past champion. Host slot only if otherwise unrepresented in event; unused quota reallocation follows edition rules. Paris U24 press article loosely refers to six final qualification places as arising from Continental Games and another two former champion spots; Q24 table defines six total (four continental, two champions), and distinct host/universality. Preserve normative arithmetic rather than 66 entrants. Q20 Europe/Oceania universality means regional highest-ranked unrepresented NOC, distinct from Paris IOC Tripartite universality award; U24 confirms actual allocations to Benjamin Hassan and Danka Kovinic.

Games labels retained: Tokyo 2019 Pan American, 2018 Asian, 2019 African; Paris 2023 Pan American, 2022 Asian, 2023 African. These are formal edition names, not necessarily actual calendar year. Reallocation Q20 §F: unused DA/host reverts to next eligible ranking; Games quota next best placed athlete subject to top300, tied place resolved by rank; otherwise next eligible rank regardless of continent. Europe/Oceania next unrepresented eligible NOC in region, otherwise global next rank. Previous champion reallocation then global rank if none eligible. Paris detailed §F should be consulted before implementing any reallocation; no automatic transplantation.

## Doubles and mixed
Q20/Q24: 31 DA and conditional host same-gender pair (combined ordinal rank ≤300). Same-NOC partners. Top10 doubles player direct with nominated partner ranked ≤300 in either discipline, subject to six-person gender cap and two-pair NOC quota. Paris explicitly includes all tied at 10th subject to criteria. Combined ranking is sum of each athlete's better singles/doubles ordinal ranking, not sum of points. Additional teams selected by combined ranking up to 24 DA. After this, if unique athlete quota below 86 per gender, continue combined ranking until quota reached; remaining places prioritize pairs with both already accepted singles, then one, then remaining teams, by combined ranking in each group. This is a joint roster constraint, not simply top32 pairs. Tie resolution in Paris by applicable GS rulebook, exact mechanism not transcribed. N24 actual entry announcement corroborates top24/partner provisions.

Mixed only from athletes already accepted in singles or doubles, on-site nomination, 15 DA by combined ranking +1 host pair. Tokyo at most two pairs per NOC, Paris one (host cannot take second). F20 Tokyo entry closed 27 Jul, four seeds, draw same day, competition 28 Jul–1 Aug. Paris Q24 entry date TBC in qualification document, do not invent precise date. No additional athlete quota created by mixed entry. Mixed female partner's rank and eligibility needed for selection, not a reconstruction of women's tour.

## Eligibility: Paris dated snapshot
E24 regulation 7: Olympic Charter including nationality, ITF/national association good standing, eligible national representation under Davis Cup/BJK Cup rules in force, minimum age 14 men's /15 women's by opening day. At least two occasions as final nominated team member physically present in Olympic cycle 10 Aug 2020–24 Jun 2024, at least one in 2023 or 2024. Finals (group and knockout combined) or regional event counts as one occasion regardless of ties played. This is nomination/presence, not requirement to win or play two rubbers. Committee can grant discretionary exemptions to standing or participation criteria, not automatic: injury/illness supported by records, late newcomer, national team selection competition, historical Olympic/Davis Cup commitment. Even if declared eligible, NOC retains nomination discretion. No generic exemption from nationality or age inferred. [ITF neutral-athlete eligibility statement](https://www.itftennis.com/en/news-and-media/articles/itf-statement-eligibility-of-russian-belarusian-athletes-at-paris-2024/) confirms committee process; IOC neutral-athlete rules separate, full case-specific exceptions not recovered. Tokyo full eligibility and exemptions not independently transcribed; do not copy shorter Paris cycle to Tokyo or earlier Olympics.

## Open
Complete earlier 1988–2016 qualification systems, Tokyo eligibility revision chain, Paris reallocation/entry/seed/substitution regulations, actual rank snapshots and selection audit, precise national selection overlays. 2028 is outside the assigned 1990–2026 edition range. No edition profiles, runtime or Master changes. Next scope D.1 Next Gen ATP Finals.
