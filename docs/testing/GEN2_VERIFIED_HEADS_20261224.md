# Generation II – neověřovat znovu archiv, který už ověřením prošel

**Draft / HOLD, 24. prosince 2026.** O sloučení i o zapnutí rozhoduje Radim.
Základ je společný kandidát #2399 (`9abf0938`). Bez databází, jmen hráčů a lokálních cest.

Přepínač `SQUASH_GEN2_VERIFIED_HEADS` je ve výchozím stavu vypnutý. Na konci třetí sezony
(1 763 revizí, 15 774 zápasů) se další otevření zkrátí z 57,6 na 3 s a jeho špička paměti
z 1 541 na 300 MiB, první Restore z 123 na 77 s. Saved identity jsou shodné.

## Proč

Každé načtení HEAD znovu ověřuje celou minulost: všechny archivní edice, losy a Finals od
první sezony (`native_qmain.verify_live_sources`). Na konci třetí sezony to je 43 ze 45 s
čistého načtení a s každou sezonou to roste. Restore načítá dvakrát, prohlížení starší revize
v Adminu také.

Výsledek ověření závisí jen na uloženém obsahu, jeho předcích a na kódu. Obsah i předky
jednoznačně určuje kořen revize: je to otisk hlavičky, která jmenuje otisky všech komponent
a kořen svého rodiče.

## Co přepínač dělá

Úspěšné úplné ověření zanechá záznam pro daný kořen. Další načtení stejného HEAD, nebo Restore
či Fork s obsahem prokazatelně shodným s takovým předkem, místo opakování:

1. projde a ověří celou linii revizí a dekóduje, validuje a otiskne aktivní okno jako dosud,
2. znovu přečte uložené bajty archivu a prokáže jejich otisky.

Když cokoli chybí nebo nesouhlasí, proběhne úplné ověření a to také ohlásí chybu. Neúspěch
se nikdy nezaznamená. Replay záznamy nepoužívá ani nevytváří.

| Hodnota | Kdo se počítá za ověřeného | Které bajty kontroluje další načtení | Kde je záznam |
|---|---|---|---|
| `process` | jen HEAD, který tento proces sám načetl a úplně ověřil | přesně ty, které četlo úplné ověření | v paměti procesu |
| `stored` | navíc HEAD ověřený dřívějším spuštěním a HEAD uložený přes Save z ověřeného stavu | **celou uzavřenou historii** a vše další, co četlo úplné ověření | navíc `<databáze>.verified` vedle kariéry |
| `verify` | nikdo, vždy proběhne úplné ověření a kontroluje se jím dřívější záznam | jako `stored` | jako `stored` |

Které stránky, segmenty a prvky do uzavřené historie patří, se neodvozuje ze záznamu, ale
pokaždé z adresářů samotného HEAD. Ztracené řádky záznamu proto kontrolu nezkrátí: chrání je
otisk celé množiny a HEAD bez úplného záznamu se bere jako neznámý.

Ze záznamu se bere otisk zabalených bajtů, který už jednou po rozbalení souhlasil. Neznámé
zabalení, třeba po kompakci databáze, se vždy rozbalí a porovná.

Soubor `.verified` je jen mezipaměť. Neobsahuje sportovní data, dá se kdykoli smazat a
poškozený, cizí nebo nečitelný se zahodí. Databáze kariéry se nemění. Změna jakéhokoli souboru
enginu, Pythonu, pydanticu nebo zkompilovaného modulu všechny záznamy zneplatní a první otevření
po aktualizaci tak ověří vše znovu.

## Co se mění na zárukách

**`process`:** ověření se neopakuje v témže procesu nad prokazatelně stejnými bajty. Rozdíl
by zachytil jen chybu samotného běžícího procesu, například vadnou paměť.

**`stored` mění model důvěry, a proto nesmí být výchozí bez Radimova souhlasu:**

- Otevření věří záznamu, že obsah už dřív prošel. Kdo může zapisovat do složky kariéry, může
  záznam podvrhnout a otevření pak neohlásí obsah, který má správné otisky, ale nesedí
  s pravidly. Podvrhnout lze i otisk zabalených bajtů. Stejnou důvěru už dnes má audit anchor
  (K-26). Najde to nezávislý Replay. Volitelně jde záznamy hlaviček podepsat místním klíčem
  mimo složku (`SQUASH_GEN2_VERIFIED_HEADS_KEY`). Podpis nekryje tabulku zabalených otisků.
- Po Save se nový HEAD počítá za ověřený, protože ho z ověřeného stavu spočítal sám engine.
  Chybu enginu, kterou by dnes odhalilo příští otevření, by odhalil až Replay, režim `verify`
  nebo první otevření po změně kódu.

**Co se zpřísňuje:** `stored` kontroluje při každém otevření bajty celé uzavřené historie. Dnešní
otevření čte jen část (na konci třetí sezony 713 MB z archivu, z událostí zápasů 498 z 1 951 MB)
a poškození ve zbytku hlásí až audit nebo čtení. Protože dnes takové poškození otevření
nezastaví, nezastaví ho ani tento režim: jen vypíše varování a záznam nevznikne.

**Co se nemění:** poškozený obsah historie, který úplné ověření čte, otevření zastaví, historická
data se validují při načtení a úplný Replay je beze změny.

**Výjimka:** pomocný index `l5_index` není součástí ověřené historie, je to jen ukazatel, kde
hledat. Úplné ověření ho používá, takže jeho rozbitou stránku dnes ohlásí už otevření. Se
záznamem se ohlásí až při prvním hledání nebo Save. Nesprávnou historii způsobit nemůže.

**Kdy záznam nevznikne:** kariéra, která při otevření ještě nemá žádnou uzavřenou edici, zůstává
bez záznamu po celou dobu tohoto otevření, takže první další otevření ověří vše. Zamčený soubor
záznamů stojí nejvýš asi 2 s čekání na jeden přístup.

## Restore nerozkládá totéž okno dvakrát

Restore nejdřív úplně ověří cílovou revizi na zvláštním čtenáři a po zápisu ji načte znovu.
Obsah je tentýž. V režimech `process` a `stored` druhé načtení převezme události, které první
před chvílí přísně zvalidovalo, pokud mají stejný otisk. Uložené bajty se přesto znovu čtou a
prokazují, každá událost se znovu zakóduje do otisku checkpointu a ten se porovná s hlavičkou.
Vynechá se jen druhá validace téhož textu. Převzaté události žijí jen po dobu Restore.

## Měření

Přirozená třísezónní FAX kariéra (formát přihlášek v2), konec třetí sezony, Restore na revizi
o 23 kroků zpět uprostřed rozehraného okna. Jeden stroj se 4 CPU, stejná databáze, kombinace
přepínačů C z #2399 a `FINALS_DIRECT_EVENTS=1`, data v paměti systému. Dvě kola: první nad #2399
v pořadí vypnuto, `stored`, druhé na konečném kódu s #2406 v opačném pořadí `stored`,
`process`, vypnuto a bez souběžné zátěže. Identity HEAD, auditu, obnovené i znovu otevřené
revize se ve všech bězích shodují.

| druhé kolo (první kolo) | vypnuto | `process` | `stored` |
|---|---:|---:|---:|
| první otevření bez záznamu | 59,3 s (57,6) | 54,3 s | 71,6 s (75,0) |
| audit checkpointu | 35,4 s (36,2) | 33,0 s | 34,4 s (36,3) |
| další otevření | 49,7 s (51,2) | 2,3 s | 2,9 s (2,9) |
| první Restore | 127,1 s (123,2) | 69,0 s | 79,4 s (77,3) |
| otevření po Restore | 62,0 s (56,7) | 21,8 s | 22,7 s (24,9) |
| špička paměti celého běhu | 2 503 MiB (2 497) | 2 493 MiB | 2 498 MiB (2 478) |

Samotná úprava „nerozkládá totéž okno dvakrát“ zkrátila první Restore ve `stored` z 95,6 na 77,3 s.

Save se záznamem ve `stored` uprostřed třetí sezony: medián 0,03 s z deseti kroků, nejdelší
0,6 s při přechodu týdne. Bez záznamu změřený není, takže podíl záznamu samotného neuvádím.

Nový proces s uloženým záznamem otevře konec třetí sezony za 3,1 až 3,2 s se špičkou 300 MiB.
Otevření uprostřed sezony trvá i se záznamem asi 22 až 30 s: hlavně to stojí rozklad a validace
rozehraného okna. To s délkou kariéry neroste.

**Cena:** úplně první otevření v režimu `stored` je o 12 až 18 s delší, protože jednou rozbalí
celou uzavřenou historii. Opakuje se po každé změně kódu enginu.

**Růst s délkou kariéry:** další otevření čte zabalené bajty celé historie, na konci třetí
sezony 2,1 GB. Z paměti systému to je asi 1,5 s, z disku o 150 MB/s asi 15 s. Lineární tedy
zůstává, jen s mnohem menší konstantou. Pro 25 sezon změřeno není.

## Testy

- `tests/experiment_gen2/test_verified_heads.py`: skutečná kariéra se dvěma Finals. Opakované
  otevření, restart, Restore, Fork, poškozený archiv (i slot, který dnešní ověření nečte),
  změna zabalení, cizí kód, cizí nebo příliš krátký klíč, poškozené, zkrácené a smazané
  záznamy, smazání záznamů za běhu. Po odehrání zbytku kariéry na prokázaném HEAD se
  porovná, že další načtení prokazuje vše, co čte úplné ověření.
- `test_recovery_career.py`: Restore, Fork, pokračování a poškozená data i v těchto režimech.
- Nezávislé review první verze našlo dvě závažné chyby režimu `stored` (ztracené řádky záznamu
  zkrátily kontrolu; po Save kontrola neobsáhla vše). Kvůli nim je modul přepsaný.
- Druhé nezávislé review přepsané verze: přijmout poškozenou historii se nepodařilo ani po
  Restore, Forku, odehrání dvou Finals, souběhu dvou procesů a plném disku. Našlo dvě situace,
  kdy `stored` zastavil čtení, které s vypnutým přepínačem projde: čtení ve spravovaném
  Vieweru a nečitelná stránka databáze v části historie, kterou otevření dnes nečte. Obě jsou
  opravené a mají test. Tyto opravy už další review neměly.
- Širší regrese: 131 souborů testů Gen II se zapnutým `stored`, 1 181 testů prošlo, 18 přeskočeno
  (hlavně testy v prohlížeči a jeden jen pro Windows), žádný nezůstal červený. 1 118 z nich běželo
  na kódu těsně před opravami z druhého review, 63 na opraveném. Jeden test dvou souběžných
  ručních kariér (`test_gen2_managed_recovery.py`) při plně vytíženém stroji jednou selhal. Deset
  opakování prošlo, z toho šest souběžně a jedno s vypnutým přepínačem. Test má pevné časové
  limity 10 až 45 s, takže přetížení je pravděpodobné, výpis selhání ale nemám.
  Testy v prohlížeči běžely v CI s přepínačem vypnutým.

## Co zůstává otevřené

- Windows: běží v CI jen jednotkové testy, velká kariéra na Windows měřená není.
- Úplné ověření samo zůstává lineární. Čte archiv jednou až dvakrát (potvrzení příkazů 2,4×),
  takže jeho přepis by přinesl nejvýš desítky procent a s uloženým záznamem je vzácné.
- Rozhodnutí o výchozím režimu. `process` záruky prakticky nemění a doporučuji ho zapnout jako
  první. `stored` je věc důvěry v soubor vedle kariéry.
