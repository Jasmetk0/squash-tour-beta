# ATP Tour 1996 — pravidla mužské dvouhry
**Stav: PROZKOUMÁNO — první průchod, normativní mezery.** D = doloženo v uvedeném rozsahu, O = odvozeno, N = neověřeno, R = rozpor. Prameny [sources.md](sources.md). Pouze reálný tenis; bez implementace a importní autority.

| Oblast | Zjištění | Evidence |
|---|---|---|
| 1. Hierarchie | Grand Slamy, Super 9 (Indian Wells, Miami, Monte Carlo, Hamburg, Rome, Canada, Cincinnati, Stuttgart, Paris), Championship Series, World Series, samostatný World Championship, Challenger a Satellite. | D dohoda S1, kalendář S4/S5; N licenční norma |
| 2. Ranking | Součet nejlepších 14 výsledků v klouzavých 52 týdnech; Best 14 potvrzen také dobovým rozhovorem. | D S2/S6 |
| 3. Body | Jednotná váha v rámci GS a Super 9 od ledna 1996; kandidátní sazby 740/370 za titul; další finanční třídy a kola v [points.md](points.md). | D dohoda S1; N jednotlivé sazby S3 |
| 4. Bonusy a povinné výsledky | Dvojnásobný bonus GS a ATP BO5 finále dle S1; S3 zužuje na GS main/Super 9 BO5. Povinné GS, nuly a přesné sazby sporné. | D dohoda; R rozsah S1/S3 a povinné výsledky S3/S7 |
| 5. Platnost | 52 týdnů; year-end po singlovém a deblovém šampionátu (ITF viz 91-S6). Přesný přechod sazeb N. | D S2; N S3 přechod |
| 6. Finals/Race | Hannover 19.–24. 11., osm míst, dvě skupiny, SF a F. Plán losu 18. 11. v 17:00, dva určení vedoucí skupin. První náhradník Enqvist převzal dva zápasy. Samostatná ATP Champions Race ještě neexistuje. | D S8/S9/S10. N uzávěrka, omezení losu šestice a pravidla shod. [Profil a dobové prameny](https://github.com/Jasmetk0/squash-tour-beta/blob/6136af525126ee768eda3e26e6c873f03c7de2f7/docs/data/tennis_research/seasons/1996/profiles/atp_finals.md) · [Srovnání ročníků](../1990-2002/finals_qualification_audit.md) |
| 7. Entry | Ranking je vstupní podklad, nikoli nutně seed. Konkrétní deadline, cutoff, priority a freeze N. | N detail |
| 8. Vstupy | WC/Q/LL doloženy archivním Wimbledon losem. DA/SE/PR a nominální kvóty N. | D S11 konkrétní edice |
| 9. Losování | Wimbledon: nejvýše postavený nenasazený nahrazuje odstoupivšího seedu 7 a je považován za nasazeného bez čísla. US Open veřejný opakovaný los 22.8. při nezměněném nasazení, viz [draw_exceptions.md](draw_exceptions.md). | D S11/S12/S13; N obecná ATP norma |
| 10. Struktura | Wimbledon 128/16 nominálních seedů, Finals 8 slotů; Super 9 tabulky MD64/128 nejsou seznam všech nominálních losů. Q kapacity a BYE N. | D S8/S11; N S3 |
| 11. Formát | Hannover RR/SF BO3, F BO5 podle výsledků. Wimbledon main BO5 s advantage final set (např. 10:8). Stuttgart Super 9 BO5 finále doloženo sekundárně; nepředpokládat BO5 všech Super 9. | D S8/S11; S5 |
| 12. Program | Hannover RR 19.–22.11. O, SF 23.11. O, F 24.11. D z okna a výsledků. Deblové Finals Hartford 13.–17.11., před singlem (obrácené pořadí podle oznámení 1995). | D S8/S9/S14; O dny kol |
| 13. Povinnost a sankce | S3 uvádí povinné GS dle původní DA a nuly za pozdní odstoupení; dobová norma nenalezena. Sankční výjimky a účast Super 9 N; nezaměňovat pozdější závazky 2000. | N/R S3/S7 |
| 14. Finance | GS a Super 9 rankingová váha dle průměrných ročních závazků odměn v kategorii; actual prize money není totožný s touto veličinou. Hannover deklarovaný fond 3.3M USD; pozorovaná distribuce v points. | D S1/S8/S9, N normativní matice |
| 15. Licence | Nové požadavky návštěvnosti a televizní pravidla byly oznámeny pro leden 1996 (S15); skutečný prováděcí text a sankce N. Super 9 Stuttgart místo Essenu v kalendáři, nikoli důkaz obecné licenční procedury. | D oznámení S15, kalendář S4/S5; N detail |
| 16. GS | Vlastní předpisy a diskreční nasazení; jednotný rankingový režim neruší autonomii losování. S1 společná dohoda od ledna 1996, US Open spor dokládá rozdíl. | D S1/S11/S12/S13 |
| 17. Způsobilost | Minimální věk, členství, dopingové provedení, olympijské podmínky N. Limit délky rakety 29 palců pro profesionální hru má účinnost 1.1.1997 podle reprodukce ITF pravidla, ne 1996. | N ostatní; S16/S17/S18 |
| 18. Změny | Viz [changes.md](changes.md) a [1995/reform_1996_boundary.md](../1995/reform_1996_boundary.md). | D/O/N/R |
| 19. Výjimky | Grand Slam Cup Mnichov 3.–8.12., 16 hráčů podle GS výkonů, 6M USD, nezahrnutý do ATP bodů dle dohody. OH Atlanta samostatně, rankingové body pro 1996 nedoloženy dobovým předpisem. | D S1/S19/S20; N OH body S21/S22 |
| 20. Simulační potřeby | Oddělit sezonní rankingovou váhu, skutečné odměny, bonusové násobitele jednotlivých zápasů, nominální los a náhradnické sloty; samostatný lifecycle losu a seed status bez čísla. | O |

## Ranking: kandidátní algoritmus
D: Best 14, součet a 52týdenní období, bonusy za porážku soupeře (S2/S6). S1 dohoda: průměr ročních finančních závazků jednotlivých podniků uvnitř skupiny určuje stejnou váhu všech turnajů dané skupiny; při dvojnásobném poměru GS vůči Super 9 dvojnásobná bodová váha. D oznámení účinnosti leden 1996, nikoli důkaz přesných sazeb v každém kole. S3 titul 740 vs 370, ale F 515 vs 265, SF 310 vs 160 — nepoužívat univerzální dvojnásobek pro každý řádek.

N/R: S3 uvádí povinné GS při původní DA a doplnění do 14, sankční nuly, vydání v pondělí kromě prostředního pondělí dvoutýdenního turnaje, 52 týdnů od připsání, při shodě méně turnajů a poté základní body mimo 14, body prvního kola při prohře po BYE, zvláštní započtení World Championship. S7 v rozporu ohledně povinných výsledků a bonusů; S1/S2 silně potvrzují bonusy. Tvrzení S3 o žádném zvláštním přechodu ze 1995 zůstává N. Pasáže o Futures se týkají širšího 1996–99 období; nepřidělovat jejich sazby roku 1996 bez dobového dokladu. S3 kvalifikační body pro vyřazené uvádí teprve s označením 1997-, hranice a GS výjimky N.

## Analytické důsledky
O: finanční hierarchie a rankingová hierarchie jsou samostatné, sazby mohou být verzované po kategorii i kole. Match bonus multiplier nesmí násobit body za kolo. Osobní účast náhradníka není devátým nominálním místem; uchovat stav původního hráče, náhradníka a jejich skutečné výsledky bez domýšlení pravidla RR tie-break. U seedování rozlišit číslo, status, původní a revidovaný los, čas zveřejnění a rozhodnutí pořadatele. Externí OH a Grand Slam Cup mimo aktuálně rozhodnutý ATP Earth scope (Master §4.12); pouze kontext.
