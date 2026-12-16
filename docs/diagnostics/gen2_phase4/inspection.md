# Studená inspekce, interní návrh fáze 4

## Rozsah změny v #2186

Základ je #2171 `2047d7b91530b10b4ef10f92072ae915ba5bf60c`. [Kód](https://github.com/Jasmetk0/squash-tour-beta/pull/2186/files) zachovává plnou odpověď Adminu i stávající uložení. Na starší v5 diagnostice `91a0d79e3863424b7a30bc9ca1b4381595c98148` má `NativeCanonicalDrawBinding` navíc vazbu `live_qualification`. Kontrolní běh 49240997012 pracuje s touto vazbou. Nevyžaduje instalaci #2176 ani žádného nového důkazu důvěry.

| Fáze | Původní W2 | Prototyp W2 |
|---|---:|---:|
| Start po zdravý server | 9,020 s | 9,522 s |
| Z toho připojení k L5Store | 0,00051 s | 0,00056 s |
| Z toho otevření runtime | 5,077 s | 5,279 s |
| První GET | 15,719 s | 8,861 s |
| Živá projekce | 0,086 s | 0,091 s |
| Ověření adresářů historie | 0,00020 s | 0,00020 s |
| Čtení a rozbalení bloků | 0,221 s | 0,223 s |
| Načtení a doménová validace událostí včetně jejich čtení | 10,453 s | 4,359 s |
| Dokončené turnaje | 0,224 s | 0,116 s |
| Kontrola edic, výsledků a příprava důkazů | 4,149 s | 3,486 s |
| Celá obnova historických řádků | 15,066 s | 8,160 s |
| Připojení historie včetně platnosti příspěvků | 0,00123 s | 0,00139 s |
| Serializace schématu odpovědi | 0,165 s | 0,183 s |
| Vykreslení těla JSON | 0,024 s | 0,026 s |
| Opakovaný GET | 0,642 s | 0,656 s |

[Zdrojová měření](profile.json) na 1 000 hráčích, 2 edicích, 86 zápasech. Časy jsou vnořené. Tělo JSON bylo měřeno při dokončení původní odpovědi, čítač se vypsal při dalším požadavku. Transport a dekódování klientem se měří zvlášť v dlouhém běhu. První sloupec [49238798709](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49238798709/job/151480021258), druhý [49239926537](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49239926537/job/151483717031) bez workerů a sdílení otisků. Odlišné stroje a stejný otisk celé odpovědi. Druhý job po měření selhal na volitelném dotazu na cgroup. Uvedené časy jsou získané bez cProfile, cProfile byl opakován na nové instanci. Z jeho časů nelze odvozovat přesný rozpad W60.

V #2171 se proces po startu dostane na živý stav téměř konstantně. Až první GET obchází uzavřené týdny. Každý slot se nejdřív celý načetl přes `json.loads` kvůli verzi, potom ještě jednou přes model. Znovu se sestavoval shodný plán losu, soupiska a úplné otisky záznamů každé výměny pro zápas i turnaj. Původní profil napočítal 40 volání sestavení plánu a 86 výpočtů otisku zápasu navíc k oběma turnajům. Historické náklady rostou přibližně s objemem utkání. U W13–W60 vycházelo 9,50 až 10,31 s na potvrzenou edici. Opakovaná inspekce už využívá ověřené kompaktní řádky v procesu.

## Co musí platit při čtení

1. Ověřit adresáře, návaznost segmentů a akumulované otisky v aktuálním okně. Kontrolovat vlastníka, otisk každého čteného bloku a neměnnost aktivního headu. Přechod mezi týdny slouží čtečce jako hranice, stejně jako v #2171. Jeho úplná sémantika se ověřuje nezávislým replayem.
2. V soukromém týdnu přečíst nejdřív pouze verzi události a poté validovat celý odehraný záznam. Platný plán lze použít znovu pouze při shodě celého serializovaného vstupu a losu. Otisk každého zápasu se spočítá z nově validovaného objektu. Stejné bajty se použijí v otisku turnaje. Vše zahodit při opuštění týdne i při výjimce.
3. Číst souběžně výhradně z kompletního uloženého prefixu. Nejvýše čtyři samostatné procesy čtou SQLite v režimu `mode=ro`. Segmenty musí pokrýt tutéž posloupnost. Rozdělení uvnitř týdne znamená návrat k sekvenčnímu ověření. Pořadí vychází z autorit, nikoli z rychlosti procesů. Chybějící nebo duplicitní edice se odmítají. Nelze-li založit procesy, cesta může zopakovat celé čtení sériově. Samotné časování nedokazuje počet použitých procesů.
4. Výsledky spojit s živým stavem a přepočítat započtení podle aktuální publikace. Před publikací zkontrolovat změnu SQLite a aktuální head. Při Restore nebo cizím zápisu předchozí cache nesmí sloužit jako důkaz. Nové uzávěrky načítat jako přírůstek. Vlastníci nerozehraných draftů čtou i neveřejné čekající bloky v procesu.
5. Plný replay bez kotvy zůstává samostatný. Na malém skutečném průchodu [49242291065](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49242291065/job/151491497791) `dc68a151e35d9fe80a06e2ec7f90f6f5ade9f488` proběhlo dvojí Restore, odmítnutí cizího cíle, replay 5 příkazů přes 7 revizí, restart a dvě HTTP 409 po poškození z druhého připojení. [Windows](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49242551303/job/151492354262) a [ARM64](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49242716276/job/151492899390) prošly po pěti cílených kontrolách včetně skutečného spuštění čtecích procesů. První ARM job neměl na základu #2171 příslušný instalační soubor. Druhý použil totožný lock z #2174. Nešlo o kompletní sezonu na těchto platformách.

## Skutečné čtení z UI a návrh pro velkou historii

[Admin panel](https://github.com/Jasmetk0/squash-tour-beta/blob/91a0d79e3863424b7a30bc9ca1b4381595c98148/web/src/pages/CalendarTourPanel.tsx) volá GET celé Tour a Execute s `include_inspection=true`. Pro karty iteruje přes `state.editions`, k nim zobrazuje důkazy a vítěze. Bodové příspěvky jednotlivce otevírá až tlačítkem v řádku žebříčku. [Viewer](https://github.com/Jasmetk0/squash-tour-beta/blob/91a0d79e3863424b7a30bc9ca1b4381595c98148/web/src/api/viewerSignedSeason.ts) má zvláštní rozhraní pro přehled a detail uzavřených sezon. [Router](https://github.com/Jasmetk0/squash-tour-beta/blob/91a0d79e3863424b7a30bc9ca1b4381595c98148/src/beta_engine/api/routers/viewer_calendar_tour.py) čte Saved Viewer Branch s omezením publikace. Dedikovaný [Gen II Admin](https://github.com/Jasmetk0/squash-tour-beta/blob/91a0d79e3863424b7a30bc9ca1b4381595c98148/src/beta_engine/api/gen2_admin.py) tyto Viewer routy vůbec nemá. Čas Adminu nepopisuje výkon Vieweru, shoda s UI byla prověřena na úrovni volání API a zdrojového kódu.

**Ke schválení před změnou kontraktu.** Nechat plný GET kompatibilní. Přidat samostatnou verzovanou aktivní projekci a číst historické edice a příspěvky jednotlivce až podle výběru. Stránka musí být navázána na Run, Branch, head, otisk Tour a příslušný draft, u Vieweru výlučně na uložený a publikovaný stav. Při změně identity přerušit čtení a znovu načíst konzistentní snímek. U neověřené části explicitně uvést rozsah ověření. Závislá operace musí počkat na doménovou validaci všech svých vstupů. Žádné tvrzení o platnosti zbytku archivu před ověřením. Persistentní index může být jen pomůcka k nalezení záznamu, nikdy sám nedokazuje úplnost či správnost. #2186 tento jiný kontrakt nezavádí.

U párového běhu W5 je SQLite stejná, ale druhý checkout nemusí mít přeložený volitelný writer. Inspekce historického prefixu běží mimo aktivní rozsah writeru. Měření proto dokládá rozdíl mezi dvěma skutečnými konfiguracemi a neodděluje účinek jednotlivých optimalizací. Sledovat ještě špičku paměti celého stromu procesů, odezvu na slabém stroji a chování při delších historiích. Nezahajovat externí vydání ani měnit pravidla či seedy.
