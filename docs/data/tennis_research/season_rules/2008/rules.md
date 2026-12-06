# ATP 2008 — sezonní pravidla (mužská dvouhra)
**Stav: ROZPRACOVÁNO — primární PDF, ranking, Masters Cup, olympijské vazby, vstupy a losy.** Rešerše 2026-12-06. D doloženo, O odvozeno, N neověřeno, R rozpor. S1 = dobové ATP Official Rulebook 2008 (247 stran, PDF hostované slovinským tenisovým svazem); geometrie vybraných stran ověřena. [Sources](sources.md), [open](open.md). Žádná implementace ani převod na squash.

## 1–5. Kategorie a žebříčky
D [S1 §1.01,8.01–04, str.7,149–153; obrazy]: GS; ATP (Masters Cup, World Doubles/Team Championship, Masters Series, International Series Gold, International Series); Challenger; Futures. Satellite již není v klasifikaci. ATP a Challenger spravuje ATP. Týmové a nižší soutěže jen analytické rankingové závislosti, nikoli součást ATP Earth dle Masteru.
D: dva účty, kalendářní Race a klouzavý ranking pro vstup a seedy, cca 45 publikací ročně. Standard 13 povinných výsledků (4 GS + 9 TMS), pět ostatních, Masters Cup navíc. U povinné akce, do které hráč nebyl a ani se nestal způsobilou DA (u GS kontrafaktuální all-entered test) a není v M, se zvýší počet ostatních výsledků. Akceptace do M přes DA/Q/SE/LL/WC činí výsledek povinným i při neúčasti. Klouzavý ranking navíc koriguje počet ostatních při chybějících povinných akcích v 52týdenním okně. Race standardně pouze ATP/GS, ostatní ranking zahrnuje i způsobilé nižší soutěže; zvláštní olympijské pravidlo mimo tabulku, viz olympics.md.
D: druhé odstoupení z ISG/IS znamená nulu v best5, další nesouvislá odstoupení nahrazují další kladné výsledky. Výjimky za souvislou absenci ≥30 dní pro zranění s uznanými doklady, splněné propagační povinnosti či použitelnou proceduru on-site withdrawal. Přesná administrativní aplikace §7 bude zpracována zvlášť. Shody v pořadí: součet M GS/TMS/Cup, pak nižší počet akcí včetně zmeškaných způsobilých, poté nejlepší jednotlivý výsledek a další v sestupném pořadí. Futures se připisují druhé pondělí po týdnu akce; výsledky platí 52 týdnů od vložení, Masters Cup vypadává v pondělí po poslední pravidelné ATP akci příštího roku. Při nedokončení turnaje body za dosažené kolo.
D §8.02: minimum fondu 35k USD (Futures10k), bloky Futures tří týdnů 10k nebo dvou po15k; žádost o uznání bodů 180 dní předem, výjimka písemně ≥90 dní předem; použitá listina nejvýše42 dní stará, minimum M32 bez schválené výjimky. Schválené výplatní rozpisy a ubytování. Bodové tabulky viz [points](points.md); proti 2007 v 2008 tabulkách chybí CH25k+H, přesná historická hranice a finanční důvod se ověří v §2.
## 6. Masters Cup
D §3.01 str.31–32: samostatný normativní systém a skutečná realizace v [masters_cup](masters_cup.md). Nově všechny zápasy včetně finále BO3; výběr, rezervy a tiebreaky přetrvaly. 
## 7–8. Entry Protection
D §8.04 D str.152: absence ≥6 měsíců pro fyzické zranění, písemná žádost do6 měsíců od poslední akce. Průměr rankingové pozice za první3 měsíce zranění; M/Q/SE ano, seeding/LL ne; první8 skutečně hraných akcí s PR nebo9 měsíců od prvního návratového turnaje podle dřívější hranice. WC a DA přes aktuální ranking nečerpají osm použití. Standardní §6 vybrané klauzule viz [entries](entries.md).
## 9–12. Los, formát a plánování
D §1.02 str.7: standard pondělí–neděle, odchylka na schválení ATP. V běžném ATP singlu BO3 tiebreak sety i finále, výjimka 2007 již není uvedena. Q standard sobota/neděle před týdnem M, vícetýdenní či schválená třídenní výjimka; rozšíření Q na žádost ≥42 dní bez změny DA. Masters Cup BO3 explicitně zvlášť. GS a olympijské formáty nepodléhají tomuto blanket pravidlu ATP. D §6.09–10: nově schvalovaný M28 v 32 slotech, Q16/4 postupující; §6.19 čtyři BYE. Pozor §6.16 neuvádí M28 počet seedů. Dobové Båstad, Stuttgart a Beijing ověřeny, viz [entries](entries.md); §6.22 odpočinek viz [scheduling](scheduling.md).
## 13–20. Evidence / mezery
|Oblast|Stav|
|---|---|
|13 účast/sankce|D rankingové nuly a Cup povinnosti; §1/7 další extrakce|
|14 finance|D Cup skutečná výplata, TFC bodové třídy; §2 a Exhibits N|
|15 licence|N konkrétní přesuny a norma|
|16 GS|D rankingová vazba, Cup prioritní šampion, GS rulebook N|
|17 způsobilost|D PR a olympijská eligibility/nominace; D věkové limity §6.02; počítací období N|
|18 změny|[Changes](changes.md)|
|19 výjimky|D olympijská zvláštní entry policy, CAS případ, Cup náhrady|
|20 analytické dopady|odlišit body podle historické stupnice a jejich přepočet, expiry a nové sloty; oddělené entry policy olympiády a ATP; žádná implementace|
