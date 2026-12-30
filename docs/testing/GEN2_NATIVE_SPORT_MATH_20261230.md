# Kompilovaná aritmetika `sport-math.v3` v každém sestavení

30. prosince 2026, #2480. Mění jen `math_fast.hpp`, testy a popis. Žádný nový přepínač.

## Proč

Nové kariéry s `sport-math.v3` počítají mocniny, exponenciály, logaritmy a součty celými čísly, aby vyšly
stejně na každém počítači. Rychlá verze v C++ používala typ `_BitInt(384)`, který má jen Clang. Sestavení
přes GCC i MSVC ji bez upozornění vynechalo a počítalo v Pythonu. Aplikace pro Windows se sestavuje přes MSVC.

## Co se změnilo

Stejný výpočet pracuje se třemi 64bitovými slovy. Součin dvou slov dává `__int128` (GCC, Clang),
`_umul128` (MSVC x64), jinak čtyři 32bitové součiny. Tabulky dál přicházejí z Pythonu a jejich otisk se kontroluje.
Mimo povolený rozsah a v nejistém případě počítá Python jako dosud. Součet nad 1 024 členů počítá také Python,
dřív byla hranice 4 096. **Replay počítá vždy v Pythonu**, takže nezávislý důkaz zůstává.

## Shoda

- Náhodné vstupy všech velikostí, obě strany každé hranice tabulky a krajní součty: ve třech sestaveních
  (GCC, Clang, GCC bez 128bitových čísel) dohromady přes 1,9 milionu výsledků, každý stejný jako v Pythonu na poslední bit.
  Je to jednorázová laboratorní zkouška, testy v repozitáři jich srovnají asi 75 tisíc.
- Nezávislé čtení porovnalo dalších 4,7 milionu výsledků s Pythonem a 600 tisíc vnitřních operací přímo v C++, bez rozdílu.
- Na překladači závisí jen součin dvou slov. Modul ho při prvním použití porovná s obecným výpočtem a při neshodě počítá Python.
- AddressSanitizer a UndefinedBehaviorSanitizer v GCC bez nálezu, s 128bitovými čísly i bez nich.
- Odehraný týden dává stejný kořen kariéry jako dřív.

## Měření

FAX S1 W19, zápasové sloty, `sport-rng.v3`, profil `fast`, `MATCH_WORKERS=0`, GCC 13.3 O3, CPython 3.12.3, Linux.
Na dalších jádrech běžely testy.

| Pořadí | Dosud | Nově |
|---|---:|---:|
| A B | 11,81 s | 10,34 s |
| B A | 11,35 s | 9,73 s |

To je −12 a −14 % času. Kariér bez `sport-math.v3` se změna netýká.

MSVC, Windows a ARM jsem nespouštěl. Zapnutou aritmetiku tam ověří
`test_every_build_of_the_module_accelerates_sport_math`, protože jeho soubor `gen2-hybrid-platform.yml` spouští
na všech platformách bez možnosti přeskočení. Podrobný `test_gen2_native_sport_math.py` v tomto workflow zatím není,
workflow jsem neměnil.

## Odebrání

Vrátit `math_fast.hpp`. Uložená data na způsobu výpočtu nezávisí.
