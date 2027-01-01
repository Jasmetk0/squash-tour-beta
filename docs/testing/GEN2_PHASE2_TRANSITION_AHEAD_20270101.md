# CP-053: přechod týdne připravený předem

1. 1. 2027, Linux, 4 jádra, `SQUASH_GEN2_PROFILE=fast`, skutečná kariéra FAX uprostřed 2. sezony. Doplňuje CP-052
(`GEN2_PHASE2_ROUND_AHEAD_20261231.md`) a patří do stejné volby `SQUASH_GEN2_PREVIEW_AHEAD=1`, která zůstává vypnutá.

## Co se mění

Náhled přechodu trvá asi 0,4 s a téměř celý ho tvoří `_transition_candidate`: vývoj hráčů, žebříček, stav hráčů a
zdraví. Klient volí pro přechod náhodné `command_id`, proto se dosud nepřipravoval. Výpočet nativního přechodu ale
čte z příkazu jen druh akce a seed. Ověřeno čtením kódu a porovnáním náhledů i nových týdnů pro různá označení,
včetně přechodu sezony.

Admin proto po stránce bez překážek přechodu připraví náhled s vlastním označením. Výsledek výpočtu se podrží a další
náhled ho použije, jen když se příkaz liší nejvýš v `command_id` a poloha, stav i checkpoint jsou tytéž. Při použití:

- všechny kontroly příkazu a polohy proběhnou znovu, například už použité označení,
- každý uložený text, který výpočet četl, se znovu přečte z databáze a ověří (asi 126 textů, 4 ms),
- znovu se spočítá otisk náhledu a celého nového týdne (7,6 MB, asi 28 ms). Neshoda náhled odmítne.

Nic se nepodrží při Replay, u starších podob přechodu, u interních náhledů (`preview()` vydává své objekty volajícímu)
a když by nebylo jasné, co výpočet četl. Potvrzení, Restore, přepnutí větve a zavření kariéry výsledek uvolní.

## Měření

34 akcí ve 3 týdnech, pauza 1 s před náhledem a 0,7 s před potvrzením, pauzy v časech nejsou. Otisky po každé akci
stejné ve všech bězích.

| | CP-052 | první verze | po kontrole |
|---|---|---|---|
| náhled přechodu, týden 80 a 81 | 0,40 s | 0,03 s | **0,06 s** |
| celá hra | 22,4 / 22,1 s | 22,6 / 22,7 / 21,0 s | 22,8 s |

První tři hodnoty jsou z pořadí A B B A a dalšího běhu B. **V součtu krátké hry se zisk nepozná.** Stroj kolísal asi
o 5 % i v týdnu 79, kde obě verze dělají totéž. Úspora je asi 0,35 s na týden, za sezonu FAX tedy odhadem 20 s, a to
jen když si hráč stránku aspoň půl sekundy prohlíží. První akce po otevření kariéry se nepřipravuje.

## Negativní výsledek: stránka po každém kroku

Stránka má 2 až 3,7 MB JSON a skládá se 40 až 150 ms. Největší opakovaná položka je kontrola postupu pavoukem
(0,76 s z asi 24 s ve 24 akcích, 3 %). Je to kontrola dat v paměti, proto zůstává. Zbytek je rovnoměrný.

## Nezávislá kontrola

V běžné hře nenašla cestu k uložení špatných dat. Našla čtyři slabiny první verze, všechny opravené:

1. Hlavní test neprováděl potvrzení z podrženého výsledku. Teď ano, sedm přechodů včetně přechodu sezony. Tři záměrně
   vložené chyby v kódu nové testy odhalí.
2. Změněný nový týden by se přijal, otisk měl jen náhled.
3. Poškození databáze mimo SQLite mezi přípravou a kliknutím by se nahlásilo později nebo vůbec.
4. Starý výsledek zůstával v paměti během nového výpočtu.

Zbývá: mezi náhledem a potvrzením se připravená data znovu neověřují. Tak se už dnes chová každý uchovaný náhled v
`buuk` a tato změna to nemění.

## Testy

Na složené sestavě se zapnutou volbou i bez ní, 20 běhů souborů, žádná chyba.

Sestava: `sh tools/gen2_phase2/compose_all.sh SLOZKA held ahead`, strom tehdy `6a23ada2b`, jen `ahead` `ad7b05ac2` (dnešní viz CP-054).

## Neověřeno

Windows, 8 GiB, skutečný prohlížeč, kariéry s narozením nových hráčů během hry.
