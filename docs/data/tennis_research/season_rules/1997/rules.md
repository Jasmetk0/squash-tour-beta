# ATP Tour 1997 — pravidla mužské dvouhry
**Stav: PROZKOUMÁNO — první průchod, normativní mezery.** D = doloženo v uvedeném rozsahu, O = odvozeno, N = neověřeno, R = rozpor. [sources.md](sources.md). Reálný tenis, nikoli produkční importní autorita.

| Oblast | Zjištění | Evidence |
|---|---|---|
| 1. Hierarchie | GS, Super 9, Championship Series, World Series, World Championship, Challenger a Satellite. | D dohoda S1, kalendář S2/S3; N licence |
| 2. Ranking | Best 14 z klouzavých 52 týdnů, turnajové a bonusové body. Konkrétní kontrola součtu 2511 v říjnu 1997. | D S4/S5/S6; O [ranking_case.md](ranking_case.md) |
| 3. Body | GS 750 titul, 537 F, 163 QF v kandidátní matici, poslední dvě sazby doloženy dobovým breakdownem. Super 9 370 titul N. Q eliminace nové kandidátní sazby, viz [points.md](points.md). | D S5 pro jednotlivé výsledky, N/R S7 |
| 4. Bonusy a povinné výsledky | Bonusy podle poražených hráčů, GS/BO5 násobení podle dohody 1995. Silný protipříklad povinného počítání všech GS v říjnu 1997, podmíněný DA. | D S1/S4/S5, O/R ranking_case; N DA podmínka |
| 5. Platnost | Klouzavých 52 týdnů, oficiální year-end po singlovém a deblovém šampionátu od 1991. Datum konkrétního vydání a přesné expiry N. | D S4/S8 |
| 6. Finals/Race | Hannover 11.–16. 11., osm míst, dvě skupiny po čtyřech, SF a F. Nominace podle Best 14 kalendářního roku se liší od světového pořadí za 12 měsíců. Los 10. 11. Při trojité shodě rozhodly po setech gemy. Veřejná Champions Race až 2000. | D S5/S9/S10. N uzávěrka, náhrady a celý předpis shod. [Profil a dobové prameny](https://github.com/Jasmetk0/squash-tour-beta/blob/902d0aff749b33b4df960b6bf4854c6f73addc5c/docs/data/tennis_research/seasons/1997/profiles/atp_finals.md) · [Srovnání ročníků](../1990-2002/finals_qualification_audit.md) |
| 7. Entry | Ranking jako podklad akceptace; deadline, cutoff, freeze, seznam priorit N. | N detail |
| 8. Vstupy | WC/Q/LL v archivním losu Wimbledon; DA/SE/PR podmínky, kvóty a lhůty N. | D S11 konkrétní los |
| 9. Losování | Wimbledon nadále upravoval nasazení s ohledem na trávu; odstoupivšího seedu 6 nahradil nejvýše postavený nenasazený jako seed 17 (nikoli nečíslovaný seed jako v 1996). US Open 1997 podle počítačového rankingu; AO téměř striktně podle rankingu. | D S11–S15; N přesný normativní postup |
| 10. Struktura | Wimbledon MD128, 16 nominálních seedů; Finals 8 slotů, 10 skutečných účastníků. Kandidátní bodové geometrie 32/64/128 nejsou vyčerpávající seznam povolených losů; Q kapacity N. | D S9/S11, N S7 |
| 11. Formát | Hannover RR/SF BO3, F BO5 (výhra ve třech setech). Wimbledon BO5, pátá sada s výhodou (např. 14:12). | D S9/S10/S11, ne univerzální norma |
| 12. Program | Hannover RR 11.–14.11., SF 15.11., F 16.11.; RR okno O z termínů a dobového tisku. Debl Hartford 17.–23.11. sekundárně, opět po singlu (odlišné od 1996). | D S9/S10/S16, O RR |
| 13. Povinnost a sankce | S7 navrhuje počítané nuly; povinnost účasti, výjimky, pokuty a withdrawals normativně N. Odlišit povinnost účasti od povinného započtení. | R/N S7/S17, O ranking_case |
| 14. Finance | GS a Super 9 jednotné rankingové váhy dle dohody o průměru finančních závazků. Hannover 3.3M USD; pozorovaná distribuce v points. | D S1/S9/S10, N normativní odměny |
| 15. Licence | Nové návrhy restrukturalizace v listopadu 1997; ne hotová účinná norma. Licenční přesuny a attendance sankce N. | D návrh S18, N detail |
| 16. GS | Vlastní předpisy: rozdílné nasazení a náhrada seedu, jednotná rankingová váha dle S1. | D S1/S11–S15 |
| 17. Způsobilost a vybavení | Od 1.1.1997 profesionální raketa max 29 palců včetně rukojeti; amatérská norma až 2000. Věk, členství, dopingové provedení N. | D S19/S20, N ostatní |
| 18. Změny | Viz [changes.md](changes.md). | D/N/R |
| 19. Výjimky | Grand Slam Cup přesunut z prosince na září (oznámeno 3.12.1996), ITF 23.–28.9.1997, bez ATP bodů dle dohody S1; ATP archiv uvádí delší okno, dobový tisk potvrzuje finále 28.9. | D S1/S21–S24; R datum S2 |
| 20. Simulační potřeby | Oddělit rolling ranking, kalendářní kvalifikační pořadí, oficiální year-end, seed a vstup, časovou účinnost a stav náhradníků. | O |

## Ranking: kandidátní algoritmus a ověřovací případ
D: nejlepší výsledky s limitem 14, součet turnajových a bonusových bodů, 52 týdnů (S4/S5). D: nominační pořadí Finals používá výsledky aktuálního kalendářního roku (S5); nelze ztotožnit s rolling rankingem ani s pozdější oficiální Champions Race. Výpočet na jednom konkrétním breakdownu nezávisle reprodukuje oba publikované součty; viz [ranking_case.md](ranking_case.md). Protipříklad povinných GS je podmíněný původní přímou akceptací, kterou zatím neznáme. Neřeší všechny výjimky ani roky 1990–96.

N/R: S7 Base Rules a Ties uvádí povinné GS při původní DA, nuly za pozdní odstoupení, pondělní vydání s výjimkou uprostřed dvoutýdenního podniku, pořadí shody podle menšího počtu turnajů a poté základních bodů mimo 14, zvláštní započtení World Championship. S17 a dobový případ S5/S6 poskytují protidůkaz vůči univerzálnímu povinnému započtení. Minimální počet výsledků, datum expiry, bonusový referenční ranking, Q body, WO/retirement a přechod sazeb N. S7 pro kvalifikační body uvádí současně slovní hranici po 1997 a tabulkové označení 1997-; evidovat rozpor.

## Analytické důsledky
O: nominační standings existují i bez oficiální Race, a hráči mohou mít jiné pozice a součty než ve světovém rankingu. Není dovoleno použít moderní Race nebo dnešní závazky. Náhrada seedu může zachovat nominální počet, ale použít číslo 17; není důkaz rozšíření na 17 původních seedů. Grand Slam Cup je mimo rozhodnutý ATP Earth scope (Master §4.12), zde jen kontext.
