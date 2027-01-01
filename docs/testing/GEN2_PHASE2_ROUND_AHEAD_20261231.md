# CP-052: využít chvíle, kdy hráč čte

31. 12. 2026, Linux, 4 jádra, `SQUASH_GEN2_PROFILE=fast`, skutečná kariéra FAX uprostřed 2. sezony.

## 1. Pomocníci hrají i mezi náhledem a potvrzením

Náhled kola předá zápasy pomocným procesům, aby začaly hrát, než hráč výsledek potvrdí. Každý ale dostal jen dva
zápasy. Hotový výsledek má asi 220 kB, do roury se nevejde, a proces proto čekal, až ho někdo přečte. Z 23 zápasů
průměrného kola se tak předalo 7 a dopředu se odehrály nejvýš asi 4.

Změna v `match_workers.py`:

- Po náhledu dostane proces až `AHEAD = 8` zápasů. Při samotném potvrzení zůstávají dva.
- Výsledky z procesu odesílá vlákno, hra na jejich přečtení nečeká.
- Stejný náhled otevřený znovu si odehranou práci ponechá. Při jiném náhledu se výsledky opuštěného zahodí hned.
- Když hlavní proces skončí, pomocník nezačaté zápasy zahodí.

Beze změny: počet a start pomocníků, rozpočet paměti, limity, kontrolní součet, otisk zápasu, pořadí a Replay (ten
pomocníky nepoužívá). Závěr laboratoře R (#2492) platí dál, jde jen o využití pomocníků, kteří už běží.

## 2. Náhled připravený předem (`SQUASH_GEN2_PREVIEW_AHEAD=1`, vypnuto)

Admin krátce po odeslání stránky požádá běh o náhled akce, kterou stránka nabízí, přesně jako kdyby ho hráč otevřel a
zavřel. Stejný požadavek pak dostane náhled, který se tak jako tak uchovává pro potvrzení, pod stejným klíčem (poloha
Saved i Draft, počítadla SQLite, celý příkaz). Jiný požadavek se počítá jako dnes.

- Rozhodnutí o přihláškách a losy mají příkaz předem známý, náhled je hotový celý.
- U kola si klient volí nové označení příkazu. Náhled se proto počítá znovu, ale z už připraveného kola, a pomocníci
  mezitím hrají.
- Potvrzení turnaje se nepřipravuje. Přechod týdne přidává CP-053.
- Podobu příkazu (seed, popisek, důvod) se Admin učí z posledního náhledu, první akce po otevření se proto nezrychlí.
- Nic se nepřipravuje, dokud má hráč otevřený náhled k potvrzení. Požadavek, který přijde dřív, přípravu zruší.
- Cena: příprava běží ve stejném vlákně jako požadavky. Kdo do sekundy po stránce otevře něco jiného, počká na její
  konec, u rozhodnutí o přihláškách asi 1 s. Proto je to volba a ne výchozí stav.

## Měření

45 akcí ve 4 týdnech, z toho 28 kol, pauza 1 s před náhledem a 0,7 s před potvrzením, pauzy v časech nejsou. Pořadí
A B C C B A na tichém stroji, stejné otisky po každé akci ve všech šesti bězích.

| | dnes (A) | pomocníci v pauze (B) | a připravený náhled (C) |
|---|---|---|---|
| čekání celkem | 37,9 / 37,8 s | 36,3 / 35,8 s | **30,8 / 30,9 s** |
| potvrzení kola | 0,48 / 0,48 s | 0,41 / 0,39 s | 0,40 / 0,40 s |
| náhled kola | 0,09 / 0,10 s | 0,10 / 0,09 s | 0,02 / 0,02 s |
| náhled rozhodnutí o přihláškách | 0,94 / 0,92 s | 0,94 / 1,02 s | 0,05 / 0,05 s |
| náhled losu | 0,27 / 0,27 s | 0,28 / 0,27 s | 0,01 / 0,01 s |
| Save po kole | 0,08 / 0,08 s | 0,09 / 0,08 s | 0,10 / 0,09 s |

Po opravách z kontroly jeden další běh C: 29,8 s, stejné otisky.

Bez jakékoli pauzy se potvrzení kola nezmění (0,64 a 0,76 proti 0,68 a 0,75 s).

## Negativní výsledek: otevření v desáté sezoně

Zbývajících asi 120 s s `HELD_WEEKS` jsem profiloval včetně podřízených procesů. Všechna čtyři jádra jsou vytížená po
celou dobu (tři procesy po 112 s, hlavní 130 s CPU). Asi dvě třetiny jsou přísná kontrola zápasů všech minulých sezon,
asi 13 % čtení a SHA-256. Dvojí práci jsem nenašel. Zkrátit to jde jen změnou důvěry v už ověřená data
(`VERIFIED_HEADS`), a o té rozhoduje Radim.

## Nezávislá kontrola

Žádné přijetí špatného náhledu ani zápasu nenašla. Pět nálezů, všechny opravené. Vlastní test nemá pořadí
odeslání stránky a uvolnění náhledu při Restore:

1. Se zapnutou volbou a `VERIFIED_HEADS=background` stejný náhled neohlásil neúspěšnou kontrolu minulé sezony
   (potvrzení a Save ji odmítly dál). Teď ji ohlásí.
2. Kdo se na náhled díval přes minutu a pak otevřel jiný, přišel do konce sezení o pomocníky. Zavlekla to první
   verze této změny (`edb7b01c2`), `buuk` tím netrpí. Obsah zůstal správně.
3. Zpoždění přípravy se počítalo ještě před sestavením stránky.
4. Uchovaný náhled zůstával v paměti při Restore a po zavření kariéry.
5. Příprava nebrala ohled na krok jiné kariéry ani na otevřenou starší pozici. V obou případech se teď vynechá.

## Oprava testu

`test_a_damaged_or_missing_answer_is_calculated_here[damaged]` čekal na pozdrav, který už přišel. Zkoušel proto 60 s
limit místo poškozené odpovědi. Teď poškodí skutečnou odpověď a ověří důvod v logu (61 s → pod 2 s).

## Neověřeno

Windows, 8 GiB, skutečný prohlížeč. Délka pauz hráče je předpoklad, s kratší pauzou je zisk menší.

# Celá sezona se všemi zrychleními (1. ledna 2027, CP-059)

Druhá sezona FAX přes Admin, 524 kroků, `fast`, Linux, 4 jádra, 5 GiB pro program, po jednom běhu. Hráč mezi kroky čeká
1 s nad náhledem, 0,5 s nad výsledkem a 1 s po uložení (`PAUSE=1,0.5,1` v `player_season.py`). Pauzy v časech nejsou.

| | `buuk` `ecdf78ffa` (31. 12., bez pauz, dva běhy) | sestava bez voleb `e44cf8cec` | s `HELD_WEEKS` a `PREVIEW_AHEAD` `4f062be0b` |
|---|---:|---:|---:|
| čekání celkem | 971 / 978 s | 436 s | **252 s** |
| příkazy (náhled, potvrzení, uložení) | 493 / 498 s | 302 s | 125 s |
| stránky | 478 / 480 s | 134 s | 127 s |
| medián kroku | 1,4 s | 0,6 s | 0,3 s |
| devět kroků z deseti pod | 3,3 / 3,2 s | 1,7 s | 1,0 s |
| nejdelší krok | 54 / 51 s | 4,8 s | 3,3 s |
| otevření po dohrané sezoně | 56 / 52 s | 22 s | 17 s |
| nejvyšší paměť hlavního procesu | 3,2 / 3,0 GiB | 2,9 GiB | 1,7 GiB |

`buuk` při pauzách nic nepřipravuje, jeho časy na nich proto nezávisí. To je úsudek z kódu, s pauzami neměřený.

Kořen, otisk Tour i checkpointu jsou ve všech sloupcích stejné po každém z 524 kroků.

Co zbývá, je ploché:

- **Přechod týdne, potvrzení 0,38 s.** Podezření, že uzavření týdne zbytečně prochází všechny turnaje v okně
  (`cp.tournaments` v `_close_history`), se nepotvrdilo: projekce se v tomto kroku berou z paměti a otisk se počítá jen
  u právě uzavíraných turnajů (0,13 s, ochrana dat).
- **Rozhodnutí o přihláškách, potvrzení 0,33 s.** Polovina je zápis a kontrola jediné účtenky s 10,9 MB textu. Nativní
  zápis by ušetřil nejvýš 5 s za sezonu.
- **Stránky** tvoří polovinu zbytku, 0,12 s na jedno čtení, dvě čtení na krok.
