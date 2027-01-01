# CP-057: uložení se připraví, zatímco hráč čte výsledek

1. 1. 2027, větev `claude/project-thread-326ldy`, commity `6c7334f72` až `64d1a4282`. Linux, 4 jádra, Python 3.12,
kariéra FAX ve 2. sezoně (S2 W19).

## Příčina

Měření kliknutími (CP-056) ukázalo, že po zrychlení všeho ostatního zbývá na Uložit 0,2 až 0,5 s. Asi 90 % z toho je
komprese jediného textu, dohraného kola: 5 až 46 MB. Začínala až po kliknutí, i když je text hotový už po provedení.

## Změna

- Po přijetí kroku do pracovní verze se naplánuje komprese všech připravených textů od 1 MiB (`threaded_deflate.Ahead`).
  Začne za 0,3 s, aby měla přednost odpověď a její stránka. Zlib při práci nedrží hlavní proces, stránka i příprava
  dalšího běží dál.
- Uložení převezme hotové tělo, jen když jde o tentýž objekt textu a tutéž úroveň komprese. Na rozdělané počká,
  nezačaté, chybějící nebo neúspěšné spočítá samo jako dnes.
- Další krok zahodí těla textů, které nahradil. Uložení, načtení jiné hlavy a zavření kariéry zahodí vše.
- Do databáze se do kliknutí nic nezapíše. Formát, úroveň ani bajty se nemění.
- Platí jen s `SQUASH_GEN2_THREADED_DEFLATE=1`, který je součástí profilu `fast`. Bez něj je chování stejné jako dnes.
- Replay, audit ani obnova rozpracované verze nic nepřipravují. Hustý formát archivu také ne.

## Ověření

- Stejná hra na stejné kopii před změnou a po ní: všechny řádky všech šesti tabulek jsou bajt po bajtu stejné (2 445
  textů, 282 revizí, 4 128 řádků indexu), ověřeno znovu na konečném kódu.
- Nové testy `test_gen2_save_ahead.py`: stejné bajty, jen tentýž text, neúspěch na pozadí, druhý krok bez uložení,
  neúspěšné a opakované uložení, obnovená pracovní verze, načtení a zavření,
  uložení dřív, než komprese začne.
- Nezávislá kontrola našla **vážnou chybu první podoby**: v nové kariéře bez jediné události by první příkaz skončil
  výjimkou až po zápisu do žurnálu a kariéra by se musela otevřít znovu (data by se neztratila). Příčinou bylo čtení
  poslední události, které teď už kód nedělá. Našla i zbytečnou práci u jednotlivých zápasů a texty držené po zavření,
  obojí je také opravené.

## Cena

Jedna zakódovaná kopie textu navíc do konce komprese, u největšího kola asi 46 MB asi na sekundu.

## Měření kliknutími v Chromiu

Volný stroj, `fast` a obě volby zapnuté, prvních 8 akcí, sekunda mezi provedením a uložením (`--deciding 1`), jeden běh:

| | provedení | uložení | celkem čekání |
|---|---:|---:|---:|
| před změnou (`d8133d918`) | 2,08 s | 1,87 s | 5,86 s |
| první podoba, komprese hned | 2,36 s | 1,41 s | 5,74 s |
| **konečná, začátek za 0,3 s** | **2,08 s** | **1,40 s** | **5,40 s** |

- První podoba měla i ABBA na 12 akcích bez přestávky před uložením: celkem 8,52 a 8,52 s před změnou, 8,17 a 8,23 s po ní.
  Uložení 2,85/2,88 → 2,24/2,22 s, ale provedení 3,15/3,12 → 3,51/3,49 s. Komprese soutěžila o jádra se stránkou, a proto teď
  začíná později.
- Kdo klikne na Uložit okamžitě po provedení, nezíská nic: 8 uložení 2,14 s, před změnou 2,01 a 2,02 s.
- Text stránky byl ve všech krocích stejný.

**Je to malý zisk, asi 60 ms na jedno uložení.** Uložení už zbývá asi 0,13 s a většinu z toho tvoří stránka a zápis.
Konečná podoba je změřená jednou, Windows vůbec.
