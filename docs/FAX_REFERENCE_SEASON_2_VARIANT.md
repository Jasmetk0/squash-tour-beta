# FAX — rozšířená referenční sezona 2001/2002

**Dohoda vlastníka, 14. 12. 2026 — schválený návrh rozšířeného testovacího
scénáře, nikoliv implementovaný kalendář ani změna Official FAX canon.**

První referenční sezona 2000/2001 má 61 týdnů a 80 World Tour edic (79
běžných a Finals). Druhou variantu připravit z téže struktury:
3 změny kategorií, 2 odstraněné série, 3 nové série, změna termínu
4 pokračujících turnajů (5 % z původních 80). Výsledek: 81 edic,
61 týdnů, maximálně 2 edice za týden, Finals W61.
Neměnit povinný 80edicový referenční scénář Masteru §31.28/31.41
bez výslovného rozhodnutí vlastníka. Tento scénář jej doplňuje.

## Přesný základ

- [Kalendář s Finals na kandidátovi 60c378bf](https://github.com/Jasmetk0/squash-tour-beta/blob/60c378bf209b559c3809a7a6c0225aba5ee52089/tests/support/fax_reference_finals_editions_v1.json).
- [Původní plán běžných přihlášek](https://github.com/Jasmetk0/squash-tour-beta/blob/60c378bf209b559c3809a7a6c0225aba5ee52089/src/beta_engine/application/fax_reference_entry_schedule.py):
  liché 005–079 Gold, sudé Platinum, fixní identifikátory a termíny.
- [Existující kalendářový generátor](https://github.com/Jasmetk0/squash-tour-beta/blob/60c378bf209b559c3809a7a6c0225aba5ee52089/src/beta_engine/application/pre_alpha_fax_acceptance_calendar_source.py)
  je zatím omezen na 2000/2001.
- [Finals plan](https://github.com/Jasmetk0/squash-tour-beta/blob/60c378bf209b559c3809a7a6c0225aba5ee52089/tests/support/fax_reference_finals_v1.json):
  W61, cutoff W60, osm hráčů, přímá místa vítězů 003 a 004, zbytek Best 15 Race
  dle platných pravidel. Neměnit pravidla a bodování Finals.
- [Šablony](../config/tournament_templates/mvp_templates.json) a schválené
  sezonní autority určují geometrii, body a ostatní vlastnosti.

Číselné zkratky níže označují původní sérii odvozenou od edice
FAX-ACCEPT-WT-nnn. Nejde o nové Saved/event identity. Zachovat vazbu
na původní turnajovou sérii i při změně kategorie nebo týdne a vytvořit
jedinečné identifikátory edic pro nový ročník podle existujícího modelu.
Pokud starší fixture nemá skutečnou series identity, zdokumentovat
mapování a navrhnout kompatibilní řešení; nepřepisovat její historii.

## Schválené změny

| Původní série | Týden | Původní kategorie | Nová kategorie |
| --- | --- | --- | --- |
| 021 | W16 | Gold | Platinum |
| 037 | W28 | Gold | Platinum |
| 062 | W47 | Platinum | Gold |

Dva turnaje povýšeny, jeden snížen. Převzít správné bodování, geometrii
pavouků a kvalifikace ze schválené autority cílové kategorie.
Samotnou změnu kategorie nezaměňovat za zánik původní série nebo
automatickou změnu pořadatele. Případné změny hostitele vyžadují potvrzení.

| Odstranit z druhé sezony | Kategorie | Původní termín |
| --- | --- | --- |
| 027 | Gold | W20 |
| 060 | Platinum | W45 |

Historie jejich prvních edic zůstane zachovaná.

| Nová série (pracovní označení) | Kategorie | Termín | Navržený hostitel podle šablony |
| --- | --- | --- | --- |
| A | Gold | W24 | Anglie (ENG) |
| B | Platinum | W40 | Katar (QAT) |
| C | Gold | W50 | Anglie (ENG) |

Konkrétní názvy, nové trvalé identity a případné detaily pořadatelů
dopracovat podle existujících autorit. Nejde o nově schválené reálné turnaje.
Všechny tři doplňují druhou kategorii v daném týdnu.

| Přesunout sérii | Kategorie | Původní týden | Nový týden |
| --- | --- | --- | --- |
| 014 | Platinum | W10 | W11 |
| 034 | Platinum | W26 | W25 |
| 051 | Gold | W39 | W38 |
| 068 | Platinum | W52 | W51 |

Zbývající série ponechat ve stejných týdnech a kategoriích. Finals W61
a série 003/004 zůstávají. Výsledné rozložení: 40 Gold, 40 Platinum,
1 Finals (81 celkem). Z 80 původních sérií pokračuje 78 (97,5 %);
71 bez uvedených změn, 7 upravených, 2 vynechané; navíc 3 nové.
Rozložení po týdnech lze odvodit z připnutého kalendáře a uvedeného
delta plánu; geometrie, pravidla, skutečné přihlášky a autority musí být
ověřeny v enginu před označením za validní spustitelný kalendář.

## Podmínky budoucí implementace (nepřepisovat S1)

- Vlastník schvaluje tento návrh pro rozšířený test; zachovat ruční
  autorství/schválení kalendáře podle produktového směru. Nepřidávat
  autonomní změny kalendáře jako výchozí chování enginu.
- Před zahájením dlouhého nového Runu zajistit připravený kalendář S2,
  autority kategorií/bodů, pravidla, identitu sérií/edic a datumové vazby.
  Uplatnit běžné oznámení, Main, Q a los včas i přes hranici S1/S2.
  Např. u běžného plánu T-8/T-7 až T-6/T-5/T-1/T se oznámení
  edic v počátku S2 odehrávají ještě v S1; respektovat zvláštní plán
  počátečních edic a Finals. Termíny nesmějí samy vytvářet veřejné
  události, přihlášky nebo budoucí rankingy.
- Nerecyklovat staré účastníky, výsledky, přihlášky, WC, Saved identity
  ani rankingové publikace. Populace, zdraví, Turn Pro, ranking,
  životní cyklus a kariéry plynule pokračují. Změny bodů se nesmí
  promítnout zpětně do již uzavřených edic.
- Rozšířit existující plánovací a validační mechanismy, zejména
  plan_regular_entries a fax_regular_sources.pending, které dosud
  předpokládají jedinou fixní referenční sezonu. Řešit kolize identit
  příkazů/edic přes ročníky. Nevytvářet druhý nezávislý kalendářový
  systém ani neoslabovat původní přísné kontroly.
- Pokud již rozehraný checkpoint postrádá schválené historické oznámení
  pro S2, nefalšovat je. Použít bezpečnou reprodukci od vhodné hranice
  nebo nový referenční Run s včasným plánem.
- Ověřit skutečnou druhou sezonu se všemi 81 edicemi, nové
  turnajové účasti, rankingy, přechod do S3, Save/restart a plný replay.
  To neznamená splnění povinného 25sezonního testu.
- Nedoplňovat kalendáře S3–S25 bez dalších schválených podkladů či
  výslovně schváleného opakovacího pravidla.

Tento dokument pouze chrání dohodu před ztrátou kontextu.
Implementaci plánovat po vyhodnocení probíhající Phase 6.
