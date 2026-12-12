# 2000 — kandidátní algoritmus a kontrolní případy
D = doloženo v rozsahu pramene, O = výpočet, N = neověřeno. Zdroje 00-S1/S2/S5/S7/S8/S9/S11/S12/S17. Žádný produkční algoritmus.

## Dva účetní systémy
| Parametr | Race | Entry |
|---|---|---|
| Okno | aktuální kalendářní rok D | 52 týdnů D |
| Start | 0 D | starší platné výsledky D |
| Základ | 13 povinných pro způsobilé + 5 ostatních D | modified 18 D; přesné sloty N S7 |
| Body | Race matice | Entry matice |
| Nižší okruhy | O mimo Race, norma N | N matice S7/S8, skutečné Challenger sazby v S5 |
| Masters Cup | extra výsledek O/S2/S5 | 19. výsledek N S7/S8 |
| Účel | roční pořadí a TMC D | seeding/entry D |

N S7 kandidátní postup Entry: nejprve povinné sloty při původní DA nebo pozdějším vstupu do MD (DA/Q/LL/SE/WC); pozdní odstoupení po přijetí jako 0. Pokud hráč nebyl původně přijat a nepřijal místo před zveřejněním losu, může další nepovinný výsledek nahradit slot. Do 18 doplnit nejlepší způsobilé ostatní výsledky, pak TMC mimo limit. Pořadí při shodě: součet MD GS/TMS/TMC, poté méně akcí (sankce jako hraná akce), potom lexikograficky nejlepší jednotlivé výsledky. N rozpor mezi počítáním sankčních nul pro tie-break a obecným tvrzením S7, že nulové turnaje nejsou v počtu hraných turnajů. N přesný hypotetický DA test, PR, zranění, Q a Race varianta tie-break.
N S7: pondělní vydání, výjimka uvnitř dvoutýdenního turnaje, Futures delay týden s výjimkou posledního týdne roku, 52 týdnů po zařazení. N S7/S8: TMC expiry v pondělí po posledním běžném ATP turnaji následujícího roku. Přesná definice posledního turnaje a přechod starých bodů N.
N S7 přepočet 1999 na 80 % původní hodnoty při přechodu; není to snížení o 80 %. N zaokrouhlení, výběr starých povinných výsledků a součet starého bonusu. Bez prvního dobového Entry vydání nelze vydávat za ověřenou normu.

## Kontrolní případ 1: dobový leaderboard před Paříží
S5, listopad 2000. O sečtení publikovaných čísel (12 odehraných povinných slotů, Paříž zatím prázdná, agregát ostatních výsledků):
- Safin: 1+7+1+1+7+70+50+7+100+15+200+15+210 = 684.
- Kuerten: 1+7+70+1+70+100+200+15+7+45+1+15+132 = 664.
Obě hodnoty přesně odpovídají publikovaným Race součtům. N zda neobsazené/0 sloty v dalších případech představují sankci, neúčast, nebo nezpůsobilost; nelze odvodit jen z nul.

## Kontrolní případ 2: Lisabon
D S11 list po SF: Kuerten 2 RR výhry + SF =80, Agassi 3 RR + SF =100; Safin a Sampras po 2 RR =40. D S12 finále vyhrál Kuerten, O konečný Race přírůstek 130. S17 start 27.11. Kuerten 709, Safin 784; O 709+130=839 a 784+40=824, přesná shoda s UPI 4.12.2000. Výsledek rozhodl year-end pořadí.
D S17 paralelní Entry 27.11.: Kuerten 3545, Safin 4250; průběžný sloupec uvádí Safin po odstranění starších bodů 3920 ještě bez TMC. O Kuerten 3545+650=4195; Safin 3920+200=4120. Obě shodné s prosincovým snapshotem S18 (25.12.), rozdíl 75 potvrzen dobovým S16. N přesná skladba odstraněných 330 bodů Safina; neprokazuje obecný 80% převod ani univerzální faktor 5. Datum průběžného Race sloupce S17 2.12. je neslučitelné s 839 po finále 3.12.; používáme jeho startovní sloupec a nezávislé konečné potvrzení.

## Kvalifikace
D S5 top7 Race k 27.11.; S10 GS vítěz mimo top8 získává místo podle zářijového oznámení. N top20 limit, více takových vítězů, alternate priority. Zářijová zpráva S10 uvádí tři tehdy známé vítěze. Po US Open jsou vítězové čtyři. Agassi vyhrál Australian Open, Kuerten Roland Garros, Sampras Wimbledon a Safin US Open [00-S22,S23]. Všichni čtyři se v závěrečném výběru vešli do první osmičky Race. Skutečné pole tedy neumožňuje rozlišit automatické přijetí všech čtyř od řešení sedm míst plus jedna případná výjimka. D S11 skupinové pořadí a 2–1 shody; N plná RR tie-break norma.

## Lisabon 2000. Kontrola výkazu Entry, 12. 12. 2026

D reprodukce [00-S18] na první straně uvádí stav k 4. 12. 2000 a odlišné datum vytvoření výpisu 6. 2. 2002. U všech osmi účastníků souhlasí součet tří dílčích sloupců s celkem. Kontrolní přepis [00-S24] uvádí stejné hodnoty. Žádný z těchto dokladů neuvádí jednotlivé sazby za výhry v Lisabonu.

O při srovnání s průběžným Entry ve Folha [00-S17] dává jediná výhra Kafelnikova +100. Agassiho tři výhry ve skupině a vítězství v semifinále dávají +500, takže za SF zbývá +200. Kuertenovy dvě výhry ve skupině, SF a F dávají +650, tedy za F zbývá +250. [Výpočet pro celý turnaj](https://github.com/Jasmetk0/squash-tour-beta/blob/f56c1dad800d3c44c1d0e5926d5cc6423f5db3a3/docs/data/tennis_research/seasons/2000/profiles/atp_finals.md) vychází u všech osmi, z toho u sedmi i bez úpravy výchozího stavu. Safin má při použití původního sloupce −130 místo +200. Folha sama odděluje průběžných 3920 od původních 4250. Rozdíl 330 nepřidělovat bez rozpisu jednotlivým výsledkům.
