# 2016 — Grand Slam Board, mužská dvouhra

D = doloženo, O = odvozeno, N = neověřeno. G1 je textové zrcadlo dobového normativního dokumentu, nikoli novější pravidla; původní ITF PDF nepřístupné. G2 je originální USTA dokument, obrazově ověřen. Viz sources.md.

## Přihlášky a nominální kvóty (G1 I.C–G, I.Z, s.3,22–30)
| Parametr | Hodnota |
|---|---|
| Main / DA / Q / WC | 128 / 104 / 16 / 8 |
| Q / DA / WC | 128 / 119 / 9 |
| Q sekce / seeds / kola (O) | 16 / 32 / 3 |
| Main entry / withdrawal | 42 dní před prvním pondělím |
| Q entry / withdrawal | 28 dní před prvním pondělím |
| Main seed snapshot | cca 7 dní před akcí; pořadatel má diskreci |
| Q seed snapshot | nejnovější dostupný ranking |

Bez entry fee; počet WC získaných jedním hráčem na různých GS bez obecného limitu. Pozdní přihláška jen WC/Q; po zahájení Q náhrady main pouze LL. Po Q účasti nelze přidělit main WC. Po přijetí do main nebo Q sign-in zákaz souběžného eventu, pokud GSB neudělí výjimku. Po pozdním withdrawal také zákaz doubles stejného GS bez souhlasu GSB. Q alternate z on-site listu podle původního entry rankingu, nikoli novějšího seed rankingu. Jiné schválené Q geometrie 96 (88 DA/8 WC) a 64 (56/8); neaplikovat automaticky na mužské edice. PR mechanismus a eventové výjimky ještě N. G1 zachovává s.24 minimum 16 main seedů, tabulka zahrnuje i 32; standard 32 v mužském 128 main potvrzuje G3.

## Seed geometrie 128/32 (G1 s.25–26)
| Skupina | Řádky bracketu (1-based) |
|---|---|
| 1 | 1 |
| 2 | 128 |
| 3–4 | 33,96 |
| 5–8 | 32,64,65,97 |
| 9–12 | 17,49,80,112 |
| 13–16 | 16,48,81,113 |
| 17–24 | 9,24,41,56,73,88,105,120 |
| 25–32 | 8,25,40,57,72,89,104,121 |

Zbytek hráčů i rezervovaných Q pozic náhodně. Před publikací prvního main OOP při odstoupení seedu 1–4 přesun 5 → volné místo, 17 → místo 5, nový seed → místo 17; při odstoupení 5–16 přesun 17, potom nový seed; při 17–32 přímo nový seed. Uvolněnou pozici vyplní před startem Q původní alternate, poté LL. Po vydání OOP nahrazuje LL přímo. Remake je volitelný při odstoupení nejméně dvou top 8 více než 48 h před startem; při remake může pořadatel nahradit odstoupivší WC jinou WC. Q dvě nasazení na sekci, BYE nejvyšším seedům a zbývající rovnoměrně losem; při seed withdrawal před prvním Q OOP další způsobilý seed, jeho místo alternate, po OOP přímá náhrada.

## GS Lucky Loser (G1 I.Z.2.h s.27–28)
Přednost poslední Q kolo, potom předchozí; ranking pro Q seed. Při 0–2 známých withdrawals v okamžiku dokončení Q se losují nejvýše postavení čtyři; při více než dvou se losuje n+2; zbytek v rankingovém pořadí. Registrace denně do 30 min před prvním bodem prvního zápasu; seznam dostupný alespoň hodinu před uzávěrkou. Připravenost muže do 5 min po oznámeném defaultu, jinak konec priority jeho Q kola pro den. Nahrazení před prvním bodem prvního zápasu odstoupivšího. Více současných děr losem. Pozice známé během Q losovat s Q místy; konkrétní pozdější vacancy již s určenou pozicí. O: GS nadále jiný algoritmus než ATP v entries_draws.md (4 či n+2 vs 0/2/n+1).

## Formáty
G1 I.L s.5: všechny mužské main zápasy BO5; výběr TB v jednotlivých setech je eventový. G2 (USTA) výslovně BO5 TB ve všech main setech, BO3 TB ve všech Q setech.
| Event | Main | Rozhodující main set | Q |
|---|---|---|---|
| Australian Open | BO5 | advantage (G4, retrospektivní) | detail dobového Q formátu N |
| Roland Garros | BO5 | advantage (G4, retrospektivní) | detail dobového Q formátu N |
| Wimbledon | BO5 | advantage (G4, retrospektivní) | první 2 kola BO3, poslední BO5 (O z výsledkového losu G5, normativní potvrzení N) |
| US Open | BO5 | standardní TB při 6:6 (G2) | BO3, všechny sety TB (G2) |

Wimbledon 2016: sekundární G6 potvrzuje top 32 z rankingu k 20.6.2016 a přičtení 100 % bodů na trávě z předchozích 12 měsíců + 75 % nejlepšího travnatého výsledku z předcházejících 12 měsíců. G7 (AELTC pozdější kompendium) potvrzuje používání grass systému v letech 2002–2019. Normativní eventový dokument s přesnými hranicemi 2016 N. Primární entry list G3 používá rank k 23.5.2016; nezaměňovat entry snapshot s nasazením.

## Plán a mimořádná změna (bez editace edic)
G2 s.2: USO main entry 18.7., Q 1.8., Q start 23.8. v 11:00, veřejný main draw 26.8., main 29.8. v 11:00, mužské finále plánováno 11.9. v 16:00 (místní čas). G1 I.D dovoluje prodloužení při vyšší moci.
Wimbledon: plánovaná Middle Sunday bez hry, mimořádné rozhodnutí z 1.7.2016 přidalo hru v neděli 3.7. po deštivém prvním týdnu; AELTC G8 potvrzuje také zkrácení prvních dvou kol mužské čtyřhry na BO3. Toto je specifická reálná odchylka, nikoli nominální norma mužské dvouhry. Neaktualizovat turnajové profily na základě této poznámky.
