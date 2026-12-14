# První odezva a úplné čtení v5

Měřeno na původní historii s běžnou Platinum 080, 1 000 hráčů, W60 dokončena a W61 otevřena. Tato databáze nemá plán Finals. [Nová historie s Finals](README.md) je samostatný Run.

## Co jsme změřili

[Spuštění](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49274888249/job/151602353985) na `96a32369b056bb4a0153f1366cfa914774990e3a`, [ověření ZIP](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49293055072/job/151665202352), [otisky a data před replayem](v5-http.json). Vstupem je původní databáze v5 W2 z archivu 16627639243, původní ID revizí a reference 16713153341. Workflow `.github/workflows/phase5-full.yml` obsahuje digest vstupu a verifikaci. Celá pozdní SQLite se nikam neodesílá. Opakování vyžaduje dostupnost autentického vstupu a hashů, z reportů samotných nelze rekonstruovat celou databázi.

Všechny hranice měly přesně stejné SQLite, posloupnost Saved, kontrolované sportovní údaje a otisk úplné odpovědi jako reference. Zvolený klient čeká i na případně opožděnou odpověď, samostatná kontrola odmítá každý GET nad původních 120 s. Měřil se první GET po novém spuštění procesu. Systémová cache souborů se nečistila.

| Dokončeno | Edice | Start původní cesty s | Celý GET s | Opakovaný s | SQLite MiB |
|---|---:|---:|---:|---:|---:|
| W05 | 7 | 7,519 | 12,256 | 1,033 | 48,0 |
| W13 | 18 | 7,269 | 28,451 | 0,886 | 121,8 |
| W26 | 35 | 7,268 | 50,474 | 0,986 | 236,6 |
| W39 | 52 | 7,269 | 75,122 | 1,287 | 356,3 |
| W52 | 69 | 7,267 | 98,599 | 1,147 | 475,2 |
| W60 | 79 | 7,269 | 110,624 | 1,358 | 546,9 |

### První užitečný pohled a následné načtení historie

Měření na nové kopii a v dalším čerstvém procesu. Aktivní čas od startu zahrnuje čekání na zdraví serveru, HTTP přenos a dekódování. Je to čas k použitelným datům API. Vykreslení v prohlížeči ani zápis sportovního rozhodnutí do něj nepatří. Zkouška Preview proběhla zvlášť. Na W5 a W13 bylo možné připravit povinné přihlášky. Ve W61 se správně zobrazila blokace. Test pokusu o další slot skončil podle očekávání 409.

| W | Start s | První aktivní GET s | Aktivní od startu s | Opakovaný aktivní s | Při kontrole celé historie s | Katalog ms | Detail s | Celý v2 GET s | RSS stromu GiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| W05 | 7,519 | 0,648 | 8,168 | 0,614 | 1,277 | 32,806 | 8,585 | 11,951 | 2,939 |
| W13 | 7,520 | 0,651 | 8,172 | 0,587 | 1,452 | 32,148 | 8,902 | 29,462 | 3,283 |
| W60 | 7,268 | 0,598 | 7,867 | 0,574 | 1,095 | 33,441 | 8,564 | 111,291 | 3,503 |

Zkušební cesta po aktivním stavu požádala o jednu edici, potom o úplný pohled. Další klient během ověřování současně požádal o celý pohled a třetí o aktivní stav. Obě úplné odpovědi byly shodné s původním API. Opakovaný detail i příspěvky odpovídají údajům ve stejném úplném snímku. Celý v2 GET z tohoto scénáře není měřením úplně prvního požadavku po startu.

Na W60 má aktivní odpověď 120 915 B, běžná úplná 6 884 957 B. Čtyři procesy čtečky, po ukončení nezůstal žádný potomek. RSS je vzorkovaný součet všech procesů po 80 ms, sdílené stránky může počítat víckrát. Zkoušku s jedním a dvěma jádry zachycuje [W5](w5-and-checks.json). Tato čísla nejsou garancí latence pro počítač s jinými prostředky.

## Replay a rozdílné vstupy

[Ověření závěrečného archivu 16759436264](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49300749713/job/151692081646) porovnalo digest ZIP. Všech 29 jednotlivých reportů je po dekódování identických s měřením před replayem. Nezávislý replay v Pythonu bez kotvy trval 2 392,634 s, 722 příkazů, 330 revizí. Hlava `gen2-saved-ec7b64c2081a5c3fb401b50b1a4f597e`, kořen `6121e4e03adef59f132b3c713636e7d60593975ca3eb5bc5b87ede0e846e7adb`, SHA-256 SQLite `6e0ccbc6420eeee0545b088107d521ddeb5554f322b703abc96cd5cc17603cae`, 573 505 536 B.

Přísná archivní kontrola zůstala jedinou červenou kontrolou workflow. Na shodném vstupu Python a hybrid W3–W13 souhlasí. Proti jinému archivu se shodla W3, ve W4–W8 se lišily otisky hráčů, ve W9–W13 i počty výměn. Podrobné odlišení najdete v [experimentu s identitou historie](https://github.com/Jasmetk0/squash-tour-beta/tree/a93496de0961380eb3feda3bbaef4d284027ec25/docs/diagnostics/gen2_phase5_seeds). Zachovat obě samostatná porovnání a původní algoritmus.

## Interpretace

- Pod 10 s od startu k aktivním datům a pod 1 s pro samostatné opakované čtení na všech třech měřených hranicích. Při souběžné úplné kontrole nebyl sekundový cíl splněn. Neodečítat procenta mezi pohledy s rozdílným rozsahem ověření.
- Celý studený GET po W60 splňuje 120 s. Zůstal nad 30 s. Dřívější měření fáze 4 bylo 108,673 s. U tohoto měření se čas lehce zvýšil. Nemáme opakované páry na totožném stroji, které by změnu připsaly konkrétní úpravě kódu.
- [Aktivní projekce](active.md) je izolovaný prototyp. Dlouhý běh vznikl ještě před sdílením zámku s původní cestou, přesunem detailu do odděleného procesu, kontrolou konkurujícího Draftu a dodatečnou kontrolou úplnosti živých edic. Tyto následné změny mají samostatné cílené testy. Čtyři moduly pro čtení a validaci uzavřených segmentů mají stejný obsah jako finální #2186 `d409f68a1e9d6c643e99f835cceca9809ab11adb`. Diagnostická verze navíc potřebuje živou kvalifikaci v kanonickém losu a FAX kroky v Adminu. Výkon dlouhého běhu nelze vydávat za opakované měření na finálním HEAD PR.
- Navazující test pilotního rozhraní má odlišit dostupnost aktivní stránky, konkrétní operaci, úplnou historii a čekání během souběhu. Nepovolovat změny pravomocí ani zveřejnění údajů přes Viewer bez samostatného schválení.