# FAX W61 ve společných sestavách

## Co prošlo a co selhalo

| Sestava | Vstupy | Výsledek |
| --- | --- | --- |
| [Rozšířená](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49416803741/job/152106400790) | #2189 a změny uvedené ve `status.json` pod `expanded` | 250 společných testů. Výchozí Chrome odehrál Finals přes restart až do S2 W1. Samostatný běh došel do S2 W2 a prošel replayem. |
| [Žebříčky a tituly](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49430456974/job/152153929705) | Předchozí sestava plus #2218 na `819d433d` a #2220 na `7d041fd4` | 306 společných testů. Čtyři párové pokusy v Chromu a samostatná hra do S2 W2 prošly. Selhaly zkouška projekce a následná kontrola historie ve výchozím Chromu. Celý běh neprošel. |
| [Opravený test žebříčku](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49431433000/job/152157301358) | Pouze změna `test_closed_ranking.py` na `6926b38d`. Shoda kódu src, web, tools a config ověřena. | 30 samostatných a 306 společných testů prošlo. Samostatná varianta s #2215 prošla ve 32 případech. Sady se překrývají. Sezona se v tomto kroku neopakovala. |

U obou sezon odpovídají původní uložené revize, záznamy L5 i otisky příkazů referenci Phase 6. Nezávislé přehrání od migrace bez kotvy potvrdilo **730 příkazů přes 336 revizí**. Konečná hlava je `gen2-saved-e83b69f28d685a6480f531ba85ef219a`. Kontrolní součet všech osmi migrovaných databází souhlasí po jednotlivých souborech. Nativní předstartovní SQLite má v obou případech 145 711 104 B a shodnou revizi i kořen, ale různé otisky souboru. Příčina rozdílu mezi těmito dvěma soubory není prokázána. Každý běh obnovil svých devět bodů. Databáze se neuchovaly.

## Výběr Finals v Chromu za souběžného čtení

Každá dvojice má kontrolu A a kandidáta B ve sledu A/B/B/A. Jeden běh používá vždy stejné vstupní bajty a nový proces. Mezi dvojicemi se změnil procesor. Každé procento vychází pouze ze dvou průměrů v dané dvojici. Výsledky nelze sčítat ani řetězit. Pilot používá volitelný nativní zápis, 1 000 hráčů, 79 uzavřených edic a 8 účastníků Finals. Časy jsou v sekundách. Obě varianty v každé dvojici vydaly totožný výběr, Race a výsledek přihlášení.

| Operace | #2189 → rozšířená | Změna | Rozšířená → žebříčky a tituly | Změna |
| --- | ---: | ---: | ---: | ---: |
| První obrazovka od startu | 9,754 → 7,133 | −26,9 % | 12,658 → 8,969 | −29,1 % |
| Opakované načtení aktivního stavu | 1,666 → 0,887 | −46,8 % | 1,048 → 1,036 | −1,1 % |
| Detail první edice | 5,795 → 4,782 | −17,5 % | 6,316 → 6,280 | −0,6 % |
| Preview | 41,874 → 27,440 | −34,5 % | 33,320 → 34,341 | +3,1 % |
| Execute a načtení | 90,913 → 29,279 | −67,8 % | 36,944 → 18,174 | −50,8 % |
| Save a načtení | 0,250 → 0,414 | +65,9 % | 0,499 → 0,553 | +10,9 % |
| Doběhnutí předchozího čtení po Save | 3,449 → 37,774 | +995,2 % | 59,622 → 73,982 | +24,1 % |
| Následná úplná historie | 111,163 → 83,602 | −24,8 % | 117,499 → 117,138 | −0,3 % |
| Průchod včetně načtení historie | 265,588 → 191,974 | −27,7 % | 268,884 → 261,310 | −2,8 % |
| CPU potomků procesu včetně Chromu | 949,691 → 684,571 | −27,9 % | 934,706 → 919,847 | −1,6 % |
| Průměr špiček RSS celkem v GB | 5,933 → 5,151 | −13,2 % | 5,129 → 4,974 | −3,0 % |

V prvním páru se obě souběžná čtení staré pozice na A zastavila po 120 s. Po novém příkazu se kontrola spustila na nové pozici a dokončila se. U variant B se výběr potvrdil dříve, takže po Save zbývalo více práce rozběhnutému čtení. Doba čekání na jeho konec se musí hodnotit společně s celým průchodem. Vzorkované RSS může vícekrát započítat sdílené stránky.

## Stejný příkaz přímo v enginu

Přímé měření po W60 používá řízené identifikátory a neprobíhá při současném čtení historie. Po Save ověřuje nový proces, kořen, historii i integritu SQLite. V každé sadě čtyř kopií souhlasí otisk výsledku `217c54ec01e6db8910086cace997b5c625e3adb866b8c214990c8c5121cc3ca1`. Žádný příkaz nevyužívá schválení z nezávislého starého náhledu.

| Metrika | #2189 → rozšířená | Rozšířená → žebříčky a tituly |
| --- | ---: | ---: |
| Preview v s | 20,383 → 13,489 | 15,517 → 15,455 |
| Execute v s | 45,111 → 13,788 | 15,732 → 7,340 |
| CPU Execute v s | 44,948 → 13,774 | 15,690 → 7,337 |
| Dekódované B v Execute | 491 919 150 → 246 111 798 | 246 111 798 → 246 111 798 |
| Špička RSS rodiče do Execute v KiB | 1 545 996 → 1 016 774 | 1 016 192 → 1 012 876 |
| Save v s | 0,056 → 0,060 | 0,068 → 0,070 |
| Otevření po Save v s | 2,979 → 2,875 | 3,430 → 3,396 |

[Podklady k oběma sadám](acceptance.json) uvádějí jednotlivá měření, zdrojové SHA, nyní již zaniklé lokální stromy, pracovní prostředí, SQLite, WAL, logické i fyzické I/O. Soubor před výběrem měl 569 511 936 B, po uzavření 569 700 352 B. Žádné měření spotřeby energie nebo cílového PC z toho nevyplývá.

## Co následovalo po chybách

- Zkouška projekce skončila na `assert keys` v prvním kontrolním běhu. Log ještě neobsahoval jméno sekvence. Z této chyby nelze usuzovat na ztrátu údajů. Nová diagnostika rozlišuje výsledky a obecná podání. Prázdnost obecných podání musí doložit všech 79 zdrojových edic. U prázdné sekvence neexistuje důkaz reakce na smazání. Negativní testy nad neprázdnými daty zůstávají samostatně v [měření W52](closed-ranking.json).
- Chrome ve výchozím profilu potvrdil výběr a Save. Původní čtení doběhlo za dalších 98,905 s. Nový požadavek vypršel přesně ve 120 s. Zkouška skončila před restartem Chromu. Samostatně dokončené Finals, S2 W2 a replay tuto chybu neruší.
- [Pokus se sériovým čtením](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49428191570/job/152146044489) ukončil rozpracované čtení před potvrzením. Od začátku čtvrté události do dokončení příkazu klesla doba z 9,700 na 7,044 s. Při zamítnutí zápisu a dokončení čtení před dalším platným potvrzením stoupla ze 48,151 na 51,631 s. Ve všech 16 případech se shodovaly výsledky a ve čtyřech následných kontrolách také replay a obnova. Tato varianta není součástí společných stromů. [Měření](serial-release.json).

## Aktuální vývoj po noční zkoušce

- [#2230 nad #2204](https://github.com/Jasmetk0/squash-tour-beta/pull/2230) ponechává chybu staré pozice a při novém požadavku kontroluje vlastníka, přímého předka, stav SQLite, shodu obou adresářů i každé uložené tělo. Jen úplný výsledek pracovníků bez živých dat lze jednou použít po následujícím Save. [45 cílených a 7 procesních testů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49491378865/job/152358634777) prošlo. [11 kontrol adresáře a 24 případů interní migrace](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49491509420/job/152359072899) se s nimi částečně překrývá. [Zkouška na W61](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49491685286) probíhá.
- [#2232 nad #2205](https://github.com/Jasmetk0/squash-tour-beta/pull/2232) svazuje pozdější čtení W2 s otiskem W1, požaduje potvrzení a stejná ID a sdílí původní kontrolu historických uzávěrek. [Srovnání s rodičem a přehrání do W8](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49492977226) probíhá na jiném runneru. Tato změna není ve výše uvedeném běhu W61.
- [Samostatné porovnání dílčích validací](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49493691883) je izolovaný experiment na podkladech W52. Nedává oprávnění změnit sportovní data nebo vypnout dědění původních pravidel.

Další rozhodnutí o začlenění vyžaduje kontrolu aktuálních hlav, konfliktů, kvality a odpovídajícího rozsahu ověření proti buuk. #2169 je předkem #2189 a nesmí se přidat podruhé.
