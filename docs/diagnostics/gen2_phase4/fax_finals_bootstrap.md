# Nový testovací Run FAX v5 s plánem Finals

[Diagnostická větev](https://github.com/Jasmetk0/squash-tour-beta/tree/work/phase4-fax-finals-bootstrap-20261214) vychází přímo z `91a0d79e3863424b7a30bc9ca1b4381595c98148`. Jde o nezávislou interní historii. Původní W2, W60, ID revizí ani archiv v4 se nemění. Stav staré historie a důvod pro nový začátek popisuje [ověření původní 080](https://github.com/Jasmetk0/squash-tour-beta/blob/cba6f6b8a27b26094fb60a0381d6859b03a50daa/docs/diagnostics/gen2_phase4/fax_finals.md).

## Vstup a autority

Kopie světa `official_fax_world`, 1 000 hráčů, seed počáteční populace 200001, `native_v87.v1`, původní `fax_reference_opening_v1.json` a bodové tabulky z `tests/api/fax_reference_points.py`. Na této větvi je navíc volba `finals_plan`. Tři soubory odpovědné za plán, tvorbu kalendáře a stav akceptace a oba testovací JSON mají stejné Git bloby jako [#2084 na 93cf1df3](https://github.com/Jasmetk0/squash-tour-beta/tree/93cf1df39367698039c2abce27f6866e83771097). Při kombinaci s v5 zůstala zachována větev pro nativní počáteční populaci, kontrola otisku náhledu i zákaz běžného vyřízení Finals přes přihlášky. Chybějící volitelný plán se ze serializace vynechává.

Samostatná testovací konfigurace z #2084 dává na 80. pozici `FAX-ACCEPT-WT-FINALS`. Předpokládá zveřejnění ve W60, hru ve W61, 8 účastníků bez kvalifikačního pavouku a dva nasazené. Race používá Best 15 Gold a Platinum a přímé vstupy vítězů 003 a 004. Hodnoty platí jen pro tuto výslovně vybranou zkoušku. Datum v plánu nedokládá skutečné oznámení.

## Co proběhlo

[49242092057 / 151490831500](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49242092057/job/151490831500) na `5604dab4d9637df09f75165e9597c87d93d1015f` prošel. [Kontrolní záznamy](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49242092057/artifacts/16730017396) jsou v tomto repozitáři k dispozici po dobu retence.

| Ověření | Výsledek |
| --- | --- |
| Testy původního kalendáře a pravidelných termínů | 16/16 |
| Preview | Stejný World, různé kalendáře. Chybějící plán a změna Best 15 na 12 při potvrzení původního náhledu skončily 409. Žádný Run před platným potvrzením. |
| Materializace a první nový proces | 1 000 hráčů, 874 úvodních profesionálů, čistá Saved revize `saved-revision-2f855c3bf8984e1fa3d31b2a6a309c68` |
| Předstartovní historie | 4 111 přihlášek, 11 oznámených edic 001–011. Předstartovní příkaz `history-eleven-notice` zapsal vlastní revizi `saved-revision-57621573b99943c99ef8c43f5d58acca` |
| Druhý restart | Shoda historie s uvedenou revizí, kontrola otisku a čistého draftu, všech 80 dvojic edice a týden, 75 pravidelných plánů, 11 oznámení |
| Ochrana Finals | Řádné přihlášky nemohou nahradit Race. Odmítnuté předčasné snapshoty Race i pole. Bez veřejného oznámení Finals, zmrazeného Race či potvrzeného účastníka. |

[První pokus 49241717475](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49241717475/job/151489586675) na `6668c38ef3268435b4c546cba8ca63bbc4492919` skončil chybou závěrečného kontrolního skriptu. Po Save předstartovní historie nesou 005–008 doplněné vazby termínů. Přímý plánovač kontrolující vstup před založením Runu proto 005 odmítl. Změna se týká jen kontroly, která nyní stejně jako v5 volá `regular_entry_sources` a vyžaduje původní zdrojové otisky.

## Závislost při vzniku nového Runu

Oba běhy měly stejný náhled `9f180ae8db02ffe4afc5a6fc3fe0f02a388df65c0684d0306e222fde23ce7d34`, kalendář i seed populace. S různými identitami Runu a Branch vzniklo 885 a 874 úvodních profesionálů a následně 4 131 a 4 111 přihlášek. Rozdíl vznikl už před zahájením sezony.

[Adopce populace](https://github.com/Jasmetk0/squash-tour-beta/blob/5604dab4d9637df09f75165e9597c87d93d1015f/src/beta_engine/application/calendar_initial_world_adoption_service.py#L216-L224) předává ID Runu a historické Branch do [úvodní evidence Turn Pro](https://github.com/Jasmetk0/squash-tour-beta/blob/5604dab4d9637df09f75165e9597c87d93d1015f/src/beta_engine/application/calendar_initial_world.py#L170-L184). [Rozhodování od 15 let](https://github.com/Jasmetk0/squash-tour-beta/blob/5604dab4d9637df09f75165e9597c87d93d1015f/src/beta_engine/application/fax_preseason.py#L56-L91) pracuje s vnímáním hráče a úspěchem prvního týdenního pokusu. Do [deterministického losu](https://github.com/Jasmetk0/squash-tour-beta/blob/5604dab4d9637df09f75165e9597c87d93d1015f/src/beta_engine/domain/players/turn_pro_model.py#L188-L202) vstupuje seed, Run, Branch, hráč a cílový týden. Dvě různá založení nedokládají izolovaný účinek jednoho ID. Opakování totožného Saved vstupu ani citlivost na identitu losu 004 se tímto testem neměří.

## Další závislosti

- [#2089 na 0851a240](https://github.com/Jasmetk0/squash-tour-beta/pull/2089) vlastní rozpis v2 bez kvalifikačního kola a jeho vztah k v10/v11. Změny v `native_canonical_draw_adoption.py`, `calendar_tour.py` a `native_canonical_knockout.py` je nutné sladit s v5. Zachovat stávající kvalifikace a vazbu na `live_qualification`.
- [#2091 na 23a072cc](https://github.com/Jasmetk0/squash-tour-beta/pull/2091) na #2089 navazuje čtením konkrétního Saved Draw a ověřením pole, náhrad a formátu. Ke kontrole patří zejména souběžné úpravy `saved_fax_knockout_feeders.py`. Ani tento krok neřeší ověření dřívějšího zveřejnění při pozdější adopci.
- Obě změny jsou mimo tento předstartovní test. Následuje validace přihlášek, losy, zdravotní stav a přijetí na Tour přes standardní v5 příkazy. Před delším během připravit podporu zveřejnění ve W60 a zmrazení Race z úplných výsledků proti správné publikaci. Při W61 je nutný skutečný Saved Draw, potvrzení, zápasy, kontrola bodových příspěvků, přechod sezony, Save, restart a nezávislý replay.

## Opakování

Z kořene ověřené revize spustit po instalaci uzamčených závislostí ve stejném prostředí jako workflow. Každý příkaz spouští nový proces, skutečný HTTP server a stejné izolované SQLite úložiště.

```sh
export PYTHONPATH=src:. PYTHONHASHSEED=0 BETA_ENGINE_MATCH_WORKERS=0
work=$(mktemp -d)
for stage in create restart history check
do
  python -u tools/phase4_fax_bootstrap.py "$stage" "$work/new-run" || exit 1
done
```

[Strojově čitelný souhrn](fax_finals_bootstrap.json) odděluje vstupní verze a výsledky. Workflow uchovává jen kontrolní záznamy. Opakování založí jiné identity Runu a Saved revizí. Nedává příslib shody sportovního vývoje mezi dvěma nezávislými Runy.

Interní fiktivní zkouška, bez nových závislostí nebo externích dat. Větev není připravena ke sloučení. Nejde o uvolnění produktu k externímu vydání.
