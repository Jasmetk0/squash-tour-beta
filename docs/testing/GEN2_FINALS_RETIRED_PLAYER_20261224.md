# Hráč, který ukončil kariéru, se dostal do Finals (24. 12. 2026)

**Stav:** oprava připravená v Draft PR, nemergovat bez souhlasu Radima. Bez přepínače, protože jde o chybu.

## Co se stalo

Obě noční kariéry ([běh 51655264650](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51655264650), strom `379301063`) se zastavily ve
14. sezóně před prvním zápasem Finals s chybou `Retired player cannot play`. Kariéra se odsud nedala dohrát.

Účastníky Finals vybírá pořadí Race. Do Race patří i hráč, který v sezóně získal body a pak ve 46 letech automaticky ukončil
kariéru. Výběr na to nehleděl a dal mu místo, zápas ho pak správně odmítl. Prvních 13 sezón se to nestalo, protože tak starý hráč
nebyl v první osmičce. Testovací kariéra stárne (nejlepší stovka měla po 13 sezónách průměr 41 let), ale stát se to může v každé
dlouhé kariéře.

## Pravidlo

Nové sportovní pravidlo není potřeba, Master už rozhodl:

- 12.2: hráč ve 46 letech automaticky končí,
- 26.1: uvolněné místo, i po držiteli přímého vstupu, dostane další způsobilý dostupný hráč podle uloženého pořadí Race.

Běžné turnaje hráče, který skončí do začátku hraní, nepřihlašují už dnes. Finals teď používají stejnou funkci
`eligible_native_identities` k týdnu, kdy se hrají.

## Co se mění

- Race zůstává beze změny, je v něm vidět, kde hráč skončil. Místo ve Finals a nasazení dostanou další hráči z Race.
- Rozhodnutí zapíše `passed_over_player_ids`, přehled přihlášek ukáže `passed_over` s důvodem `retired`. Stránka v administraci to
  zatím nezobrazuje.
- Když nikdo přeskočený není, pole se neukládá. Všechny dosavadní kariéry s hratelnými Finals mají stejné texty, otisky i kořeny.
- **Kariéra uložená se starším výběrem** se dál otevře a její rozhodnutí zůstane, jak bylo. Dohrát tato Finals nejde, ale jde Restore na verzi
  před výběrem účastníků, a odtud nový výběr přeskočí hráče, který skončil. Replay takové kariéry zopakuje obě rozhodnutí, každé podle
  pravidla, se kterým bylo uložené. Záznam jen určí, které pravidlo platilo, výsledek se odvodí a porovná jako dřív.

## Ověřeno

- `tests/api/test_gen2_finals_retired_player.py`: malá skutečná kariéra, kde v týdnu uzávěrky skončí vítěz turnaje s přímým vstupem i sedmý
  hráč Race. Finals se dohrají, Save, nové otevření a úplný Replay sedí. Druhý test vytvoří kariéru se starším výběrem, ověří stejnou chybu,
  otevření, Restore, pokračování a úplný Replay.
- `tests/experiment_gen2/test_native_finals_draw.py`: výběr beze změny, když nikdo nechybí, náhrada za Race i přímý vstup, málo hráčů v Race.

Retirement věk je uložené pravidlo kariéry. Testy používají 25 let, aby silný hráč skončil přesně v týdnu uzávěrky.

## Omezení

- Hráč, který místo dostane, ho v Gen II vždy přijme. Master náhradníkovi dovoluje odmítnout, to engine zatím u žádného výběru Finals neumí.
- Neuložený výběr potvrzený starším enginem (proces skončil mezi výběrem a Save) se po otevření obnoví tak, jak byl potvrzený, protože
  jeho otisk jiný výsledek nepřipouští. Dál platí totéž co pro uloženou kariéru se starším výběrem: po Save pomůže Restore. Na tento případ
  upozornila nezávislá revize, předtím taková kariéra po otevření odmítala další práci.
- Důvod `retired` popisuje stav v týdnu Finals. Je-li uzávěrka dřív, může hráč v den výběru ještě hrát.
- Starší samostatná cesta `fax_finals_race.py` pro historickou referenční sezónu se nemění.
