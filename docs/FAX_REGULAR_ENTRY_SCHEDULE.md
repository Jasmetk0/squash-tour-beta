# FAX 005–079 v nové testovací kopii

Rozhodnutí z 12. 12. 2026 vychází z Radimova pověření zvolit postup podle
[Masteru v90](../SQUASH_ENGINE_MASTER_VISION.md) na `buuk e3bddaf57`.
Platí jen pro nově vytvořenou testovací kopii sezony 2000/2001 se 61 týdny
a startem v YW37. Původní 001–004 mají vlastní verze. Pozice 080 zůstává
mimo tento plán, v kombinaci s #2084 patří Finals. Staré uložené hry a
obecná pravidla zůstávají beze změny.

## Proč začínáme od nové kopie

[Vstupní SQLite z #2101](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48969981506/artifacts/16615489855)
je po čtvrtém turnaji na začátku W4. [Kontrola pouze pro čtení](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48975335357/job/150635387065)
ověřila totožnost Runu a větve, hash revize
`saved-revision-4aa8287322014cf18dafbfca09753a26` i otisky balíčků a životního cyklu.
Oba soubory z cest pytest měly shodný obsah. SHA-256 databáze před kontrolou
i po ní byl `3993336720131542cf62b7fd34440d7bee20f2422b71504bb679f92e85add0f4`.

V uložené historii jsou publikace YW31, YW32 a YW33. U 005 a 006 chybí
oznámení, termíny, konkrétní žebříček, přihlášky i nominace na volné karty.
Pro Gold potřebujeme 34 hráčů mimo WC, pro Platinum 50. Obě Edice mají po
dvou místech WC. Losy patří do W3. Dodatečné vložení událostí do W4 by
změnilo historii rozhodnutí hráčů. Kontrola ověřila podklady, neodehrála
další turnaj.

## Termíny a hranice

W je týden sezony, YW je týden kalendářního roku. W1 zde odpovídá YW37.
Sloupec Q označuje přihlašování do kvalifikace. První zápasy se hrají až
v týdnu uvedeném v posledním sloupci.

| Edice | Oznámení | Main | Publikace pro turnaj | Q a nominace WC | Los | Hra |
| --- | --- | --- | --- | --- | --- | --- |
| 005 Gold a 006 Platinum | YW32 | YW33–34 | YW34 | YW35 | W3 | W4 |
| 007 Gold | YW33 | YW34–35 | YW35 | YW36 | W4 | W5 |
| 008 Platinum | YW34 | YW35–36 | YW36 | W1 | W5 | W6 |
| 009 Gold a 010 Platinum | YW35 | YW36–W1 | W1 | W2 | W6 | W7 |
| 011 Gold | YW36 | W1–2 | W2 | W3 | W7 | W8 |
| 012 Platinum | W1 | W2–3 | W3 | W4 | W8 | W9 |
| 079 Gold | W52 | W53–54 | W54 | W55 | W59 | W60 |

Podle §§13.9, 15.1, 15.10 a 18.1 používáme výchozí dvoutýdenní Main,
navazující týden Q a společný los na začátku týdne před hrou. Oznámení
dostane celý týden před otevřením Main. Pro hru v týdnu T tedy volíme
oznámení T−8, Main T−7 až T−6, Q T−5, los T−1. Přesná délka předstihu
oznámení i nominace WC při uzávěrce Q jsou volby této kopie.

Po celý proces jedné Edice platí jediný žebříček publikovaný při otevření
týdne uzávěrky Main. Obsahuje výsledky dokončené do konce předchozího týdne.
Před W1 pokračuje stejný testovací Best 15 s doloženým Turn Pro, předchozím
pořadím a uloženými pravidly shody. Žádné fiktivní výsledky. Výchozí
bodování celého FAX tím neurčujeme (§9.1). Od W1 se používají skutečné
týdenní publikace Runu. Pro 009/010 je to W1 po YW36. Chybějící publikaci
nesmí zastoupit jiný žebříček.

- **005–007** mají všechny přihlášky a nominace před W1. Losy vzniknou
  až za hry. Jedna přihláška z Main platí i při přesunu do kvalifikace.
- **008–011** přecházejí přes začátek hry. V předhistorii může být jen to,
  co už skutečně nastalo. Ve W1 se řeší Q a WC pro 008, Main pro 009/010
  do uzávěrky, otevření Main pro 011 a veřejné oznámení 012. Pro W1 je nutné
  doložit veřejnou událost při otevření Runu. Kalendář sám ji nedokazuje.
- **012–079** řeší celý proces v Runu včetně oznámení. Viewer a hráčská AI
  získají informace až v okamžiku veřejné události. Body z 079 hrané ve W60
  se publikují ve W61 a nevstoupí zpětně do uzávěrky Finals Race ve W60.

## Přihlášky a způsobilost

Podle §§9.2, 12.1–2, 13.6 a 15.1 posuzujeme Turn Pro k původní přihlášce
a ke skutečné nominaci WC. V této kopii lze při rozhodování použít známé
datum narození a účinnou hranici automatického konce kariéry. Budoucí
výsledky, náhodná zranění ani dosud skryté turnaje nesmějí ovlivnit volbu.

V daném slotu musí všichni vycházet ze stejného veřejného stavu. Souběžné
možnosti vyhodnotí AI společně. Jedna preferovaná volba podle skóre je
zjednodušení testovací AI. Engine nesmí zavést limit jedné předběžné
přihlášky na týden ani odmítnout druhou jen kvůli stejnému týdnu. Při
kolizi rozhodují konkrétní čas, přesun a fáze závazku. Testovací turnajová
AI může nominovat dva dostupné profesionály pod čarou Q. Nesmí přidělit
WC hráči s přímým vstupem, obejít rezervy nebo doplnit chybějící rozhodnutí
zpětně. Zachovat odlišné fáze oprav a náhrad podle §§15.9–10.

## Rozhraní pro pokračování

`plan_regular_entries(events, clock)` z modulu `fax_reference_entry_schedule`
čte původní nezměněné Edice 005–079. Vrací termíny pro Admin bez zápisu.
`operations_due(plans, position)` seskupuje souběžné termíny. Není zdrojem
veřejného oznámení, přihlášky, rankingu ani losu. Všechny kroky od W1 musí
projít běžnými autoritami a restartem. Při chybějících podkladech se zastaví
dotčená operace a zůstane doložena poslední platná revize.

```sh
python -m pytest tests/application/test_fax_reference_entry_schedule.py
```

## history-seven

Pouze pro novou testovací kopii s `native_v87.v1` a původní dvojicí balíčků.
Po materializaci zavolej
`POST /admin/runs/{run_id}/branches/{branch_id}/packages/fax-opening/history-seven`
s `expected_revision_id` a `explicit_confirmation=true`. Nahrazuje volbu
`history` nebo `history-four` při vzniku kopie. Nelze ji použít na starší Save.
Odpověď obsahuje `saved_revision_id`, mapu `publications[event_id]` s otisky a
`applications["<event_id>:<main|qualification>"]` s počty. Samostatné pole
`publication` zůstává odkazem na YW31.

Pro navazující práci čti `following_plan(packages)` z `fax_opening_history`.
Verze balíčku `fax-opening-history-v1` ukládá do `provenance.following`
přesný plán `fax_test_following.v3`. Klíče `editions[event_id].draw` a
`.play` jsou týdny sezony pro 003–007. U 005–007 se úplné termíny při
zápisu i obnově odvozují pomocí `plan_regular_entries` na původním kalendáři.
Skutečný zdroj pro jednu Edici je `confirmed_binding(packages, entity, play)`.
Každá publikace má jediný záznam `fax_official_zero_source.v1` s vazbou
na předchozí otisk. W1 přebírá pořadí z YW35 a přidá nově způsobilé hráče.
Počáteční Race je nulová. AI porovná souběžné nabídky podle skóre a ID.
Volba jediné přihlášky na týden je strategií této kopie.

Po automatické validaci a Save všech sedmi oken YW30–36 následují `draw`,
`health`, `native` a běžný Tour Save. Pro 003–007 čte `adoptions` v příslušném
týdnu zmrazené pole `fax_following_field.v1` s WC a seedem. Losy 005/006
vzniknou ve W3 a 007 ve W4. Test `tests/api/test_fax_native_seven.py`
kontroluje 293 zápasů, 300 přidělení bodů a obnovu ve W6. Očekávaná další
překážka je `saved_draw_required:FAX-ACCEPT-WT-008`. Pro 008–010 bude
potřeba samostatná verze se skutečnou historií přes hranici W1, včetně
publikace YW36 a rozhodnutí za běhu. Tato verze jejich podklady nevytváří.

### Měření po chybě času

Volitelný vstup `diagnostic_run` ručního FAX workflow přijímá ID dřívějšího
ručního běhu téhož workflow, repozitáře a větve. Samostatné úlohy načtou
kopie artefaktů `following` a `seven`. Zalogují SHA, původní revizi,
SHA-256 databáze a čas prvního GET včetně vzorků ze zásobníku serveru.
Časy vnořených volání se překrývají. Při překročení limitu se po skončení
operace stav znovu načte. Překročení limitu vždy znamená neúspěch úlohy.
Kopie sedmi Edic může po přerušení pokračovat přes původní HTTP příkazy
a následně se otevře v dalším procesu. Každý příkaz po timeoutu musí
být doložen účtenkou nebo uloženou revizí. Zdrojový artefakt se nemění.

## Poslední Main před W1

Pro novou testovací kopii lze místo `history-seven` zvolit `history-eight-main`.
Oba příkazy vyžadují původní čistý pár balíčků. Při opakování nad již připravenou
historií systém vrátí 409. Dosavadní plány v1 až v3 zůstávají samostatné.
V nové verzi `fax_test_following.v4` řídí Main Edice 008 stejný postup jako
předchozí přihlášky. Oznámení je YW34, zahájení Main YW35 a uzávěrka YW36.
Publikace YW36 využívá dokončené podklady do YW35 a pořadí předchozího týdne.
Neobsahuje odhad odehraných výsledků ani bodů do Race.

Předstartovní příkaz končí před první operací ve W1. Ověřená historie obsahuje
pouze Main 008. Teprve ze skutečného uloženého Runu ve W1 má vzniknout Q a po
uzávěrce mohou následovat dvě nominace WC. Dokud tato část chybí, přechod týdne
vrací `live_qualification_required:FAX-ACCEPT-WT-008`. Los 008 patří do W5
a zápasy do W6. Příprava 009–011 přes počátek hry a oznámení 012 zůstávají
samostatnou prací. Uloženou v4 nepovažujte za dokončenou sezonu.

Samostatná kontrola ve workflow FAX vytváří 1 000 hráčů, ověřuje původní
přihlášky, načte všech šest publikací YW31–36, uloží nativní W1 a v novém
procesu ověří databázi, otisk vstupu pořadí, příznak chybějící Q i absenci
předčasného losu a WC pro 008. Příkaz lze zopakovat lokálně z kořene repozitáře.

```bash
PYTHONPATH=src:. GITHUB_EVENT_NAME=fax_reference_preparation python -m pytest -sv tests/api/test_fax_native_eight_main.py
```

### Náhled kvalifikace v první herní W1

Po Save nativního začátku a před prvním úkonem v týdnu lze v Admin API načíst
`GET /admin/runs/{run_id}/branches/{branch_id}/packages/fax-opening/live-qualification-preview?expected_revision_id={head}`.
Uvedená revize musí být aktuální, ověřená a bez rozpracovaných změn.
Náhled vyžaduje novou variantu v4, veřejné oznámení, právě otevřenou Q a
žebříček z uzávěrky YW36. Z aktuálního životního cyklu ověří Turn Pro
a dostupnost. Hráče s původní přihláškou Main vynechá už před novým výběrem.
Využije schválenou verzi nastavení Entry uloženou u této konkrétní populace.

Výstup obsahuje identifikátory kandidátů, otisky jejich rozhodnutí a zdrojů
a společný otisk náhledu. Žádnému kandidátovi nevzniká potvrzená přihláška,
místenka ani WC. Hráč přihlášený do Main může při sestavení pole sestoupit
do Q s původní přihláškou.

### Potvrzení přihlášek a převzetí losu 008

Na přesném uloženém začátku W1 varianty v4 použij jako první akci
`resolve-live-entry` v `POST .../calendar-tour/preview`. Pošli standardní
identitu příkazu, operátora, důvod, uloženou revizi a otisky Tour a checkpointu.
Pole `data` musí zůstat prázdné a `edition_id` musí být null. Server vybírá
všechny přihlášky ze stejného stavu. Použije původní seed populace.
Náhled `impact.entry` obsahuje původní otisk náhledu Q, úplný záznam validace,
otisk dávky přihlášek, pole, nominované WC a týden losu.

Po kontrole použij `POST .../calendar-tour/execute` se stejným příkazem,
`expected_preview_fingerprint` z náhledu Tour a `explicit_confirmation=true`.
Při ztrátě odpovědi identický potvrzený příkaz vrátí již uložený výsledek.
Změněný požadavek se stejným ID se zamítá. Následuje ruční
`POST .../calendar-tour/save`. Až poté lze převzít losy splatné ve W1.

První záznam v historii příkazů Tour nese rozhodnutí, validace a jejich
výsledek. Z `NativeEntryResolution` lze přes `to_validated_entry_slot()`
a `to_submission_batch()` obnovit přesnou dávku v2 na kalendáři Runu.
Hráč z Main si ponechá svou přihlášku i při sestupu do Q. Mezi NR se
porovnává nejdříve týden, poté slot, při shodě uložený token. Dvě WC
dostávají první dostupní pod čarou Q podle pravidel této testovací kopie.
Původní přihlášky a balíčky se nemění. Turn Pro nevzniká podáním přihlášky.

Při obnově se opakuje výpočet nad původní W1. Teprve na začátku W5 se ze
stejného pole a publikace YW36 sestaví los. Převzetí vyžaduje shodu se
záznamem W1 i aktivní profesionály k datu převzetí. Kontrola výpočtu pro W5
v testu s uzávěrkou W1 sama nedokládá odehrání čtyř týdnů. Starší varianty
historie, jiné kalendáře a rozehrané W1 nedostávají nová rozhodnutí zpětně.
Zpětný návrat vyžaduje kopii před novým příkazem, starší čtečka jej nezná.

```bash
PYTHONPATH=src:. python -m pytest -v tests/application/test_native_entry_qualification.py tests/api/test_fax_native_eight_main.py
```

## history-eleven-notice

Volitelná kopie v5 pro stejnou interní testovací sezonu s 1 000 hráči.
Na nové dvojici balíčků zvolte
`POST .../packages/fax-opening/history-eleven-notice` se stejnou kontrolou
aktuální revize a výslovným potvrzením. Uloženou v4 nelze doplnit. Změnily
by se zdroje, otisky a ID přihlášek společného slotu v YW36.

- V YW35 vznikají oznámení 009 a 010. V YW36 pro ně hráči vybírají
  z obou možností pro W7. Validace všech rozhodnutí sdílí jeden slot
  s kvalifikací 007. Při podání Main ještě není k dispozici publikace W1.
- Pro 011 existuje v YW36 veřejné oznámení. Její Main začíná až ve W1.
- Přesné uzávěrky a losy se počítají na kalendáři Runu. Ve W1 už lze
  ověřit společnou publikaci pro 009 a 010 po YW36. Pro 011 musí být
  publikace W2 zatím nedostupná.

Po validaci všech historických slotů, uložení losů a zdraví a ručním
uložení nativního začátku přečte Admin
`GET .../packages/fax-opening/opening-main-review?expected_revision_id={head}`.
Výstup slouží ke kontrole původu přihlášek a přesné publikace. Nevytváří
další účast, žebříček ani oprávnění k losu. Zjednodušený příkaz pouze pro
008 z v4 nesmí přeskočit další události ve W1.

```bash
PYTHONPATH=src:. python -m pytest -v tests/application/test_opening_main.py tests/api/test_fax_native_eleven_notice.py
```

### Společný příkaz ve W1 na kopii v5

V čisté uložené W1 zvolte v běžném příkazu Tour
`action="resolve-live-entry"` a `data={"scope":"fax-opening-week.v1"}`.
Prázdný vstup patří výhradně v4. Příkaz nepřijímá seznamy hráčů, pořadí,
volné karty ani události od klienta. Před losy projděte Preview, potvrzený
Execute a samostatný Save. Nový záznam `fax_opening_week.v1` vyžaduje
kompatibilní čtečku. Pro návrat použijte kopii před tímto příkazem.

- Oznámení 012 platí při otevření W1. Ve Vieweru se objeví po Save.
  Pro hráče se 012 může stát domácí příležitostí při přechodu do W2.
  Známé pořadatele 003–011 ověřujeme podle dřívějších oznámení, včetně
  turnajů, které zatím nemají převzatý los. Další skryté turnaje do této
  volby nevstupují.
- Rozhodnutí Q pro 008 a Main pro 011 sdílejí jeden otisk slotu a jednu
  dávku. Hráč smí podat obě přihlášky. Pole 008 čerpá jen z původních
  Main 008 a z nových Q 008. Žebříček 008 zůstává z YW36.
- Uzávěrky 009 a 010 používají společnou publikaci W1. Každá Edice má
  vlastní ověřitelnou vazbu. Po přechodu do W2 je Admin obnoví podle
  původního příkazu a přesného žebříčku W1. Pro 011 je rozhodná W2.
- Uložená W2 nabízí v Adminu `pending_opening_entry`. Živá rozhodnutí
  W2 zatím čekají na implementaci. Značka `opening_entry_required:W2`
  brání přeskočení tohoto kroku i předčasnému převzetí losu 004.

Pro rozšířený průchod se skutečnými zápasy a dalším restartem nastavte
při spuštění testu `FAX_VERIFY_OPENING_W2=1`. Běžný test končí po
kontrole první adopce losu ve W1. Platí původní limit jednotlivých
požadavků HTTP.

```bash
PYTHONPATH=src:. FAX_VERIFY_OPENING_W2=1 python -m pytest -sv tests/api/test_fax_native_eleven_notice.py
```
