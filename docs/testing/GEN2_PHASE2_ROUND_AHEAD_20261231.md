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
