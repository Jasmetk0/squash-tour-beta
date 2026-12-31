# Proč sezony s délkou kariéry zpomalují (CP-037)

Stav k 31. 12. 2026, větev `claude/project-thread-326ldy`, commit `061572752`. Měřeno na Linuxu, 4 jádra, Python 3.12, profil `fast`. Windows změřené není.

## Otázka

Benchmark #2493 hrál pět sezon FAX za 519, 576, 576, 582 a 610 s. Roste cena sezony s délkou kariéry?

## Co ukázal záznam 2 902 příkazů

Kariéra FAX s pěti sezonami, jeden průchod. Součet Preview, Execute a Save za sezonu v sekundách:

| Krok | S1 | S2 | S3 | S4 | S5 |
|---|---:|---:|---:|---:|---:|
| Zápasové sloty (304) | 298 | 317 | 335 | 258 | 241 |
| Přechod týdne (60) | 59 | 74 | 81 | 79 | 78 |
| Rozhodnutí o přihláškách (49) | 42 | 47 | 48 | 48 | 47 |
| Losy (75) | 19 | 21 | 21 | 22 | 22 |
| Potvrzení výsledku (76) | 18 | 20 | 21 | 21 | 21 |
| Přijetí na Finals (1) | 4,8 | 5,5 | 6,5 | 5,7 | 5,6 |

- Mezi první a druhou sezonou se naplní žebříček za 61 týdnů. Přechody, přihlášky a losy proto zdraží jednou.
- Od třetí sezony žádný druh příkazu dál neroste. Rozdíly slotů mezi S3 a S5 jdou opačným směrem a jsou větší než jakýkoli růst, takže jde o výkyv stroje.
- Posledních 28 s v #2493 (S4 na S5) je rozložených do všech částí stejně, asi 5 %. Z jednoho průchodu je nejde odlišit od výkyvu.

## Co s každou sezonou opravdu roste

Každá stránka a každý přechod se ptá, zda má každé minulé Finals přijetí a los. Jedna otázka četla v průměru polovinu až celou stranu adresáře, tedy desítky částí historie. Kariéra v 6. sezoně jich na jednu stránku četla 372.

Index příkazů teď určuje jen pořadí čtení: první se přečte část, ve které má příkaz být.

| 6. sezona, týden 374, ABBA, 60 opakování | Před | Po |
|---|---:|---:|
| Přečtené části historie | 372 | 8 |
| Kontrola minulých Finals | 5,5 ms | 1,2 ms |
| Celá stránka v klidu | 91 až 95 ms | 89 až 90 ms |

Obsah stránky je bajt po bajtu stejný. Na jednu minulou sezonu cena klesla asi z 1,4 na 0,3 ms.

**Odhad, neměřeno:** při asi 1 050 stránkách za sezonu by šlo v 25. sezoně o úsporu kolem 27 s, v 50. sezoně kolem 55 s na sezonu. V prvních sezonách je přínos pod rozlišením měření.

## Co se nemění

- Odpověď stále pochází jen z ověřené části, která patří do ověřené strany adresáře. Chybný nebo cizí záznam v indexu nic nedokáže, jen změní pořadí.
- Chybějící příkaz potřebuje projít celou stranu jako dřív.
- Poškozená část, ve které příkaz je, se odmítne.
- **Rozdíl:** poškození jiné části téže strany tahle otázka dřív náhodou odhalila, teď už ne. Celou historii dál ověřuje otevření kariéry a audit.

## Profil dvou dalších kroků (2. sezona, 60 kroků, cProfile)

- **Potvrzení výsledku, Preview 241 ms:** asi 75 % je úplné porovnání každého zápasu turnaje (`content_guard`), dvakrát na zápas. Druhé čtení chrání před změnou zápasu mezi otiskem a odměnami, proto zůstává.
- **Přechod týdne, Preview:** otisky zápasů 21 %, průběh rozehraných turnajů 16 %, příjem nových stavů 13 %, vývoj hráčů 10 %, žebříček 8 %. Zbytek jsou desítky malých položek. Jediná velká úspora tam není.

## Co zůstává

Hlavní cena dlouhé kariéry není hraní, ale první otevření: asi 14 až 16 s za každou odehranou sezonu. Kontrola na pozadí (`SQUASH_GEN2_VERIFIED_HEADS=background`) ji schová, je vypnutá a rozhoduje o ní Radim.

## Opakování

```
PYTHONPATH=src:. python -m pytest -q tests/experiment_gen2/test_history_lookup.py
```
