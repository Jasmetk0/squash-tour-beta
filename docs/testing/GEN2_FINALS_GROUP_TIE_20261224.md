# Generation II – úplná shoda ve skupině Finals

**Draft, 24. prosince 2026.** Základ je společný kandidát #2412 (`f1df5bc7a`). O sloučení rozhoduje Radim.

## Co rozhodl Master

§15.14 platí beze změny a řešení určuje jednoznačně: když nerozhodnou výhry, body, vzájemný zápas
ani poměry her a míčků, vznikne viditelné upozornění a dohledatelný záznam. Postup čeká na výslovné
řešení Adminem. Automatický los, ID hráče, Race ani jiné skryté pravidlo nerozhoduje.
Tato změna proto nepřidává sportovní pravidlo ani RNG.

## Co bylo špatně

Doména shodu poznala a zablokovala další slot (`group_tie_resolution_required:<edice>`). Příkaz
`resolve-group-tie` existoval, ale runtime Gen II ho odmítal a stránka kariéry ho nenabízela.
Kariéra se tak zastavila bez možnosti pokračovat.

## Co se změnilo

- `runtime_l2.py`: příkaz projde běžnou cestou Preview, Execute a Save. Přijme jen přesný aktuální případ,
  úplné pořadí shodných hráčů a důvod, a to nad uloženými výsledky.
- `calendar_tour_evidence.py`: evidence turnaje s rozhodnutou shodou nese `group_tie_decisions`
  (případ, pořadí, důvod) i po uzavření týdne. Bez rozhodnutí klíč chybí a odpověď je stejná jako dřív.
- Stránka Gen II kariéry: upozornění, výběr pořadí a povinný důvod. Nic není předvybráno. Před provedením
  následuje kontrola. Rozhodnutí se zobrazuje u rozehraného i dokončeného turnaje.

Žádný nový přepínač, formát uložených dat ani změna existujících kariér.

## Co bylo ověřeno

| Kontrola | Výsledek |
|---|---|
| `tests/api/test_gen2_finals_group_tie.py` v pěti režimech regresního workflow | prošlo |
| Kariéra bez shody proti `f1df5bc7a`, profil zapnutý i vypnutý | 40 revizí, kořeny, hlavičky, otisky všech bloků i přehled shodné |
| Kariéra vytvořená na `f1df5bc7a`, plný Replay na nové verzi | prošlo |
| `test_gen2_native_finals_reservation.py`, vypnuto (vše) a profil (`restore`, `season`) | prošlo |
| Webové testy Gen II, kontrola typů a build | prošlo |

Test shody používá skutečné HTTP a SQLite. Tři hráči se navzájem porazí v kruhu a všichni prohrají se
čtvrtým, vždy 2:0 se stejným počtem míčků poraženého. Výsledky jsou úplné zápasy MatchEngine, hledá se
jen jejich seed. Test pokrývá odmítnutí neúplného, opakovaného, cizího a zastaralého rozhodnutí,
restart s neuloženým rozhodnutím, dohrání, Replay, Fork s jiným rozhodnutím a Restore před i za rozhodnutí.

V párovém běhu jsou náhodná ID uložených revizí nahrazena čítačem, jinak by se dva běhy lišily vždy.

## Meze

- Pomocné procesy v testu nehrají sloty se zápasy shodné skupiny, protože neznají hledané seedy.
  Příkaz samotný na nich nezávisí.
- Formulář je ověřen testy komponent s nahrazenou odpovědí serveru, ne v prohlížeči nad skutečnou shodou.
- Samostatná experimentální cesta `gen2_native_fork_admin` příkaz dál nenabízí. Fork z kariéry
  jde jinou cestou a je pokrytý.
- Odstoupení hráče ze skupiny (`withdraw-group`) runtime Gen II dál odmítá. Není součástí této změny.
