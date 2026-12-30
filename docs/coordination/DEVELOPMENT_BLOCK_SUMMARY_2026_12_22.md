# Souhrn vývojového bloku · 22. 12. 2026

Pro Radima a hlavního technického koordinátora. Podrobnosti jsou v [plánu integrace](INTEGRATION_PLAN_2026_12_22.md)
a v jednotlivých PR. Do `buuk` se nic nemergovalo a žádné PR ani issue nebylo zavřeno.

## Výsledek

Otevření kariéry je ve W14 rychlejší o 65 % a ve druhé sezoně o 47 %, Restore o 60 a 38 %. Příkazy v měřených týdnech
S1 a S2 spotřebují se zapnutými přepínači o 46 až 64 % méně procesorového času. Identity uložených dat zůstaly ve všech
párových měřeních shodné. Kandidát #2360 má širokou akceptaci bez jediného selhání a zbytek #2107 je opravený ve dvou
samostatných PR. Všechno je v Draft PR a čeká na rozhodnutí o integraci.

| PR | Obsah | Hlava | CI | Nezávislé review |
| --- | --- | --- | --- | --- |
| #2381 | rychlejší otevření kariéry a Restore | `38d20f90` | 23 z 23 prošlo | dvě kola, nálezy opravené; poslední oprava už review neměla |
| #2379 | rychlejší příkazy v S0 až S2 | `82bcd248` | 25 z 25 prošlo | dvě kola, šest chyb opraveno |
| #2378 | kontrola a oprava data při importu kalendáře (#2107) | `68083d4d` | 21 z 21 prošlo | nálezy opravené, bez dalších |
| #2377 | odmítnutí migrace kariéry s událostí mimo kalendář Runu (#2107) | `1dd348fa` | 23 z 23 prošlo | nálezy opravené, bez dalších |
| #2383 | přesný postup integrace do `buuk` | `cdff9eb7` | prošlo | píše je recenzent, druhé review nemá |
| #2380 | plán integrace, tabulka 359 PR a tento souhrn | tato větev | prošlo | nálezy opravené, bez dalších |

## Naměřeno

Čísla jsou převzatá z obou PR, tady nebyla opakována. Vždy jde o páry na stejném stroji a kopiích téže databáze.

**Otevření a obnova (#2381)**, průměr dvou běhů ABBA na `06671ab1`:

| | W5 před | W5 po | W14 před | W14 po | Změna W14 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Cold reopen | 27,41 s | 8,53 s | 115,16 s | 40,19 s | −65 % |
| Audit | 3,91 s | 1,71 s | 8,16 s | 4,26 s | −48 % |
| Restore | 12,06 s | 7,22 s | 31,76 s | 12,60 s | −60 % |
| Špička paměti | 1 523 MiB | 1 580 MiB | 5 249 MiB | 5 349 MiB | +2 % |

Druhá sezona, S2 W6, jeden běh na variantu:

| | Před | Po | Změna |
| --- | ---: | ---: | ---: |
| Cold reopen | 155,30 s | 82,96 s | −47 % |
| Audit | 27,13 s | 13,16 s | −51 % |
| Restore | 261,76 s | 161,68 s | −38 % |
| Špička paměti | 2 243 MiB | 2 535 MiB | +13 % |

Volitelné pomocné procesy (`SQUASH_GEN2_ARCHIVE_READERS=1`, výchozí stav vypnuto) dají cold reopen 73,42 s a Restore
118,52 s, ale celý strom procesů pak má při otevření špičku 3 009 MiB.

Referenčních 68,07 s ze zadání pochází z rychlejšího stroje GitHub Actions. Procenta na něj nelze přímo přenést.

**Simulace (#2379)**, procesorový čas příkazů, složení #2379 s #2381 a zapnuté přepínače:

| Úsek | Změna |
| --- | ---: |
| S1 W7 a W8 | −54 / −53 % |
| S1 W35 | −46 % |
| S2 W1 a W2 | −63 / −64 % |

- Špička paměti u přihlášek na Finals v S1 W55 klesla z 8 096 na 2 765 MiB (jeden běh každé varianty).
- Další, samostatný přepínač sdílí názvy polí: špička v S1 W15 a W16 klesla z 6 340 na 3 685 MiB. Stojí o 4 až 18 % více
  procesorového času a otevření kariéry prodlouží o 11 až 15 s. Podle měření vlákna A sníží i špičku při otevření W14
  z 5 248 na 2 990 MiB.

**Kandidát #2360** (`fb734d9d`)

- Všech 11 ručně spuštěných workflow široké akceptace prošlo na nezměněném SHA, včetně celých sezon W52, W61 a W80.
- `buuk` je jeho přímý předek a výsledek merge má shodný strom, takže tyto důkazy platí i po začlenění.

**Import kalendáře (#2107)**

- Oprava #2295 je v kandidátovi, ale řeší jen část. Zbytek je v #2378 a #2377, včetně testu, který uloženou chybnou
  událost opraví a kariéru migruje.
- Všech 80 událostí skutečného FAX kalendáře 2000/2001 kontrolou projde.

## Co ověřené není

- Kariéra delší než S2 W6 a párový běh W14 na GitHub Actions proti referenčním 68,07 s.
- Páry času u #2379 platí pro starší hlavu #2381 (`a99d4705`). Na konečných hlavách se neopakovaly.
- Výkon na Windows. Rozdíl identit mezi Windows a Linuxem řeší Dot v #2382.
- Souběžný provoz serveru a prohlížeč s výkonovými změnami.
- Celá sezona se všemi změnami dohromady. Celosezónní měření má jen #2360, a to jeden pár.
- Frontend, prohlížečové scénáře a další dotčená workflow přímo na #2360. Úplný seznam je v #2383, doběhnou v jeho PR
  proti `buuk`.
- Nativní fork s uloženou chybnou událostí nelze opravit, zůstává blokovaný.
- Skupiny D, E a T v tabulce PR jsou zařazené podle Gitu, CI a popisu, ne podle review kódu.

## Pořadí integrace

Přesný postup s akceptačními podmínkami, kontrolou SHA a návratem zpět je v #2383. Tady jen pořadí:

1. **#2360** beze změny, jako jeden merge commit. Potřebuje vlastní PR proti `buuk`, jeho dnešní základna je jiná větev.
2. **#2378**, potom **#2377**.
3. **#2371**, `57b9f9bc`, **#2381**, **#2379** a **#2376**, v tomto pořadí. Kroky 1 až 3 se
   s konečnými hlavami zkušebně slily bez konfliktu. Na lokálním složení #2381 a #2379 s nově sestaveným nativním
   modulem prošlo všech 304 testů ze souborů, které obě PR mění. Složení použilo `b6b0562f`; konečná hlava #2381 se
   v produkčním kódu liší jen zápisem importu a komentářem.
4. Jeden celosezónní běh složeného celku. Zapnutí výkonových přepínačů je až další, samostatné rozhodnutí.
5. Malé opravy #2299, #2094, #2097 a #2090, potom testy Suite 2.2.

Zavírání PR až po kroku 1. #2164 a #2368 zůstávají podle Radimova rozhodnutí otevřené.

## Názory a doporučení

Tato část je úsudek, ne měření.

- **Největší riziko je velikost kroku 1, ne jeho kvalita.** Jde o 347 commitů a 921 souborů, které nikdo nepřečte řádek
  po řádku. Přesto ho doporučuji celý: rozdělení by zahodilo důkazy vázané na přesné SHA a starší části mají na svých
  hlavách červené CI.
- **S krokem 1 bych dlouho nečekal.** Otevřených PR je přes 350 a každé další se staví na nezačleněný řetězec. #2360
  na #2381 ani #2379 nezávisí, takže by mohl jít dřív. Radim zatím rozhodl počkat a plán to respektuje.
- **Čísla vláken A a B nesčítat.** Měřila jinou práci, na jiných strojích, a část zisku #2379 pochází z kodéru #2381.
  Rozhodující bude až společné měření celé sezony.
- **Přepínače nechat po merge vypnuté**, dokud neprojde celá sezona v režimu `verify`. Potom první čtyři z #2379 zapnout a
  jako přepínače odstranit, jinak bude přibývat kombinací k testování.
- **Rozhodnutí o důvěře v archiv je důležitější než další ladění.** Restore ve druhé sezoně trvá i po zrychlení 162 s.
  Kdyby se výsledek validace neměnného archivu směl uložit a vázat na otisk obsahu a verzi pravidel, čas by přestal růst
  s kariérou. Mění to ale dnešní pravidlo, že se vše při otevření validuje znovu, takže rozhoduje Radim.
- **Před začleněním #2381 bych nechal znovu projít C++ zapisovač.** První review v něm našlo chybu s uvolněnou pamětí,
  kterou běžné testy nezachytily.
- **Na paměťový přepínač mají vlákna různý názor.** Simulace ho chce vypnutý, obnova ho na 8 GB počítači doporučuje.
  Nechal bych ho vypnutý a rozhodl podle špičky ze společného měření celé sezony.
- **Paměť hlídat stejně přísně jako čas.** Celá sezona #2360 měla špičku 8 002 MB, tedy těsně pod limitem 8 GiB.
- **Pravidla `buuk` jsou slabší, než projekt potřebuje.** Nevyžadují žádnou kontrolu CI, takže nezastaví ani červené PR.
  Fast CI Final bych přidal jako povinnou hned po kroku 1. Dřív to nejde, dnešní `buuk` tuto úlohu nemá.
- **Méně souběžných experimentů.** 85 PR z inventury jsou nahrazené pokusy. Pomohlo by, kdyby každý experiment končil
  výsledkem v dokumentu a uzavřeným PR.

### Názory ostatních vláken, zkráceně

- **Review** ([komentář](https://github.com/Jasmetk0/squash-tour-beta/pull/2380#issuecomment-7967715579)): kandidáta
  začlenit první a samostatně. Zisky #2381 a #2379 nesčítat. #2164 znovu posoudit společně s #2375.
- **Simulace** ([#2379, Můj komentář](https://github.com/Jasmetk0/squash-tour-beta/pull/2379)): první čtyři přepínače
  zapnout společně po celé sezoně v režimu `verify`, paměťový nechat vypnutý. Mimo MatchEngine už zbývají většinou
  jednotky procent, další větší zisk je v #2375. Znepokojuje ho paměť uprostřed sezony a počet přepínačů.
- **Otevření a obnova** ([komentář](https://github.com/Jasmetk0/squash-tour-beta/pull/2381#issuecomment-7968902367)):
  každé otevření znovu validuje archiv, který se nezměnil, takže čas poroste s délkou kariéry. Doporučuje další pohled
  na `canonical_models.hpp`. Sdílení názvů polí považuje na počítači s 8 GB za důležitější než ušetřené sekundy.

## Další kroky

1. Radim potvrdí #2360 jako kandidáta a způsob merge.
2. Hlavní koordinátor otevře jeho PR proti `buuk` a nechá doběhnout zbylé kontroly.
3. V popisu #2295 nahradit „Fixes #2107“ za „Part of #2107“, jinak by merge issue předčasně zavřel.
4. Po začlenění přesměrovat výkonová PR na `buuk` a společně je změřit.
5. Radim rozhodne, zda se smí ukládat výsledek validace neměnného archivu.
