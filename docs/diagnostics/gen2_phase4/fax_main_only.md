# Návaznost Finals na v5 · rozpis a původ losu

Tato větev testuje souběh existujících autorit bez změn herních pravidel. Je oddělená od skutečného nativního průchodu W1 s plánem Finals. Nevznikla nová podepsaná W61 ani sezona.

## Rozsah

- [#2089](https://github.com/Jasmetk0/squash-tour-beta/pull/2089) dodává `native_canonical_round_schedule.v2` bez kvalifikace a společný výběr prvního hracího slotu. Staré rozpisy v1 vyžadují Q a používají své původní bajty.
- [#2091](https://github.com/Jasmetk0/squash-tour-beta/pull/2091) čte počáteční pole v10 a účinné pole v11, kontroluje uložené Race, formát, potvrzení náhradníků a přesnou topologii pavouku. Vstupy pro ATP W52 z předchozího #2079 zůstávají mimo tuto větev.
- Kořen v5 původně předával každý los generátoru úvodních přihlášek. U přesného vybraného plánu Finals nyní čte ověřený komponent Saved. Kontroluje shodu plánu s původem konkrétní verze balíčku a s otiskem kořene soutěže. Ostatní losy nadále používají své původní zdroje, včetně `live_qualification`. Ta nesmí přejít do Finals.
- Před W60 se nový los nemůže opírat o budoucí Race. Ve W61 dosavadní ochrana vyžaduje budoucí oznámení a odmítá nahrazení skutečného historického zveřejnění plánovaným datem.

## Rozdělení kontrol

[Původní běh 49244052061](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49244052061/job/151497384815) ověřil 108 původních a nových kontraktů. Dřívější W2 na této revizi prošla po obnovení z archivní kopie, skutečný HTTP Admin a Viewer. Potvrdilo se původních 35 + 51 zápasů, 88 příspěvků, 19 613 bodů, otisk Tour `ac3415033d0aeb66e4f36341bafceeb640eca06f9c0b3cac5635cf8d88f513eb` a původní Official. Celý běh skončil chybou při přípravě oddělené syntetické části. Validátor odmítl adresář konfigurací připojený symbolickým odkazem.

Ověření rozlišuje tři části.

1. Přímé testy kandidáta pro standardní Q a rozpis bez kvalifikace, topologii, vázané vstupy, přesnou kompatibilitu a zamítnutí nesprávných kombinací.
2. Otevření skutečného uloženého nativního W2 na oddělené kopii bez jakýchkoli náhrad kandidáta. Původní kalendář používá Platinum 080. Neprovádí se nová migrace ani simulace celé sezony.
3. Na izolované kopii se dočasně přidávají zkušební podklady z #2084, čtečka souhrnu z #2090 a dřívější komponentní zkouška `fe6f1974`. SQLite používá obnovené vstupy v10 (výchozí pole), v11 (odstoupení a náhradník po odmítnutí nabídky) a v11 se dvěma odstoupeními. Zahrnuté zdroje, jejich SHA a přesné výsledky uvádí [souhrn](fax_main_only.json). Vstupy pro Race, rámec kořene, hráči a datum jsou testovací data, která nevstupují do uloženého v5.

### Ověřená revize

Kód na `e2a68030ee63a31347c604f826be7e717cac8266` zůstal shodný. Na `2c5b7a51e045fd12ca268ec3065bee4fff447d2a` se změnila pouze organizace workflow. Konfigurace se fyzicky kopíruje a kontrola archivu běží odděleně. [108 přímých + 9 komponentních testů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49245065076/job/151500802123) prošlo. Běh obsahuje varování serializátoru a staršího rozhraní SQLAlchemy. Prahy a kontroly jsou zachované.

| Samostatný syntetický vstup | Odstoupení | Počet zápasů | Bodové příspěvky |
| --- | --- | --- | --- |
| v10 | Nikdo neodstoupil | 4 + 2 + 1 | 8 za 5 600 bodů |
| v11 | P12 odstoupil | 4 + 2 + 1 | 8 za 5 600 bodů |
| v11 s následnou změnou | P01 a následně P08 odstoupili | 4 + 2 + 1 | 8 za 5 600 bodů |

Test nového napojení čte obnovené komponenty z SQLite, ověřuje plán zdejší větve včetně původu verze a testuje zamítnutí jiného otisku soutěžního kořene, ztracené provenance, chybějícího losu, předčasné adopce W59 i pozdní adopce bez důkazu ve W61. Pro samostatnou komponentní hru používá přímo společný konstruktor edice. Odmítnutou adopci do nativní Tour nenahrazuje. Další nezávislé testy v tomto běhu znovu načetly globální sloty pro výpočet publikace S2 W1 i S2 W2 a pokaždé zopakovaly všech sedm utkání.

[Samostatný kontrolní běh archivu](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49245065076/job/151500801807) znovu potvrdil beze změny původní W2. Opakování vrací shodný souhrn, včetně otisků a počtů. Obě úlohy používají [připnutý postup](https://github.com/Jasmetk0/squash-tour-beta/blob/2c5b7a51e045fd12ca268ec3065bee4fff447d2a/.github/workflows/phase4-fax-draw-compatibility.yml).

## Příští krok

Při otevření W60 připravit a uložit skutečné oznámení Finals v historii v5. Doklad musí propojovat konkrétní verzi plánu, veřejný stav, Run, Branch a dosažitelný zdrojový Saved. Ověřit Race proti publikaci a výsledkům do W59, účastníkům i přesnému sledu náhrad. Při W61 navázat na toto zveřejnění a potvrzený los, s odmítnutím přenosu z jiné větve, změněné konfigurace nebo chybějícího kroku. Stávající kontrolu budoucího zveřejnění běžných turnajů zachovat.

Interní fiktivní zkouška bez nových závislostí nebo externích dat. Sloučení a externí vydání jsou samostatná rozhodnutí vlastníka.
