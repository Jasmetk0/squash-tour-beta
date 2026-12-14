# Generation II · Phase 6 · interní integrace

Rozhodnutí o merge zůstává Radimovi. Výchozí režim, sportovní pravidla, seedy, Viewer, požadavky na vydání a nezávislý replay zůstávají v platnosti.

**Aktuální návod.** [Lokální program a bezpečná obnova](local.md) jsou nyní připnuté na [aa7b74a3](https://github.com/Jasmetk0/squash-tour-beta/tree/aa7b74a3049066e662030af0f52ab79a4ac47466), který používá přímý interní server s volbou --web. [Druhé nezávislé ověření nativní obnovy na tomto SHA](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49319238039) prošlo. Zápisy níže jsou chronologické. Postup jednotlivých verzí nekombinovat.

## Uzavřený průchod staršího kandidáta

[7d69b599](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49312825236/job/151734695358) dokončil devět obnov, webové Finals ze skutečného uloženého W61 a nezávislý replay pevně připnuté kariéry včetně 730 kroků a 336 revizí. [Souhrn a otisky](fax-first.json). Ověřeno přesných 23 nativních Saved, posloupnost ledgeru a všechny otisky příkazů. Na původním pomocném serveru před výběrem bylo 79 uzavřených edic, 1 000 hráčů, obrazovka 12,603 s, Preview 37,789 s, Execute včetně aktualizace 78,338 s, Save s obnovením 0,150 s. První kontrolu klient přestal přijímat po změně. Nové ověření dokončil za 92,717 s. Ze samotné doby nelze odvodit poměr času procesů ani úsporu oproti nesrovnatelnému staršímu měření bez Finals. Přímý klient na aa7b74a3 zatím pokračuje po ověřené W52.

## Průběh dlouhých testů a kontrol

[Ověřené výsledky](quality.json) · [kontrola archivů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49332852302/job/151806480727). Všech devět výstupů FIFA na #2189 má stejné SHA-256 jako #2187. Všechny výsledky #2187 a #2190 jsou totožné bajt po bajtu. Totéž platí pro párové výsledky f119bb2c a aa7b74a3. #2190 dokončilo Fast CI za 22:47, 5 111 úspěchů, 5 přeskočení, nula překryvů. SonarCloud uspěl. #2169 na 924b982a prošlo Fast CI s 5 279 úspěchy a pěti přeskočeními. Trvá blokace 31 soubory v CodeScene.

[První prohlížečový průchod](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49312825236/job/151734695358) na původním 7d69b599 prošel na obnoveném S1 W61. Výběr osmi účastníků, překryv Preview se čtením historie, Execute, Save, restart a převzetí losu, tři sloty, potvrzení a přechod do S2 W1. Samostatná pevná reprodukce prošla obnovou po Finals i v S2 W2. Probíhá nezávislý replay. Přímý Admin na aa7b74a3 prošel obnovou W26 a pokračuje. Výsledky staršího serveru mu nepřičítat.

## Poslední ověřený integrační stav

**[Draft #2189](https://github.com/Jasmetk0/squash-tour-beta/pull/2189) na `aa7b74a3049066e662030af0f52ab79a4ac47466`** nad `43fb8b9019f3cdd877044fa1971e23da84304231` je kandidát před rozhodnutím o merge. Předkem je i aktuální #2169 `924b982acc7e7f914aa6549c239429609c2a69d7`. Neintegrovat zdrojové PR dvakrát. Časy níže patří [skutečnému Chromu](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49322630239/job/151769818830) na tomto SHA, W52 W4, 8 hráčů, dvě rozehrané edice, žádná uzavřená. [Síťové výsledky, čas UI, paměť](browser-verified.json).

| Proces | Server s | Obrazovka od startu s | První možná akce s | Preview s | Execute s obnovením s | Save s obnovením s |
|---|---:|---:|---:|---:|---:|---:|
| První | 4,220 | 5,564 | 5,629 | 0,055 | 0,687 | 0,064 |
| Po restartu | 4,545 | 5,328 | 5,378 | 0,059 | 0,923 | 0,092 |

- [229 backendových kontrol, skutečná změna při čtení, šest komponentových kontrol a prohlížeč](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49322630239) prošly. Obě akce skutečně změnily draft, následovaly potvrzení Save a nový úplný pohled. Nejvyšší pozorovaná souběžná paměť 1 951 387 648 B včetně prohlížeče a ovladače. Nejde o referenční počítač s Windows.
- [Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49322658832) trvala 20:38, 5 390 úspěchů, 5 přeskočení a žádný překryv. Nejpomalejší shard 9 trval 17:39. [Kontrola](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49327306762) potvrzuje SonarCloud na hlavě #2189. CodeScene se na tomto základu samostatně nehlásí. Na #2169 SonarCloud prošel, CodeScene stále blokuje 31 souborů oproti předchozím 32. [Přesné nálezy](codescene-final.json).
- [Párový test W2](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49314765833) prokázal úsporu 2,43 % pro dva konkrétní moduly. [Opačné pořadí](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49325006846) potvrdilo nezávislost a osm kontrol plánovače. [Draft #2190](https://github.com/Jasmetk0/squash-tour-beta/pull/2190) navazuje pouze na #2187. Do výsledku #2189 se úspora nezapočítává.
- Dlouhé běhy oddělit podle přesné verze. [7d69b599](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49312825236) pokračuje po obnově W39. [aa7b74a3](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49318977861) pokračuje po W5. Tyto průběžné výsledky neposkytují důkaz hry na konci sezony. Úplná data po doběhnutí zaniknou. Následující starší zápisy jsou průběžná historie.

## 1. Převzetí a společný základ

Ověřený buuk `e8fb488147ea606d6083334c53c3f381c972e970`. [Předání Phase 5](../gen2_phase5/README.md) na `355fa7455111c62d397fa92c6ebcf6521be31d94`. [Strojový stav a piny](status.json).

- [Společný strom devíti PR](https://github.com/Jasmetk0/squash-tour-beta/commit/43fb8b9019f3cdd877044fa1971e23da84304231) má 85 změněných cest. U všech devíti hlav GitHub potvrdil nulový počet chybějících commitů. Test migrace zachovává sdílenou přípravu i odmítnutí konkurenčního draftu. Dokumentace obsahuje oba dodatky.
- Doporučené pořadí pro vlastníka je #2171 → #2186, #2174, #2182, #2178, #2179, #2185, #2183 → #2187. Po každé změně cíle ověřit rozdíl a všechny povinné kontroly nového páru, zejména CodeScene po obou přesměrováních. #2168, #2180 a #2181 jsou předky #2183, #2172 je předkem #2174. Ověřeno přes compare. Zdroje zůstávají otevřené. Izolovaný společný strom neslučovat podruhé.
- [Interní kandidát Adminu a Finals](https://github.com/Jasmetk0/squash-tour-beta/commit/ada1fb6b340bd09518a92804eb857a7ee83e30c7) zachovává navíc předky #2169, vybrané Finals z [diagnostiky](https://github.com/Jasmetk0/squash-tour-beta/tree/a8b129234f449dd676c48413624edcc5b0e5580c) a čtení [aktivního okna](https://github.com/Jasmetk0/squash-tour-beta/tree/a0f5331e3fecbe768b374985bc1ca7b22e75b41e). Zachovává finální kontrolu vstupů do plánu losu, poslední verzi deníku a původní GET. Nový klient může vázat příkaz na X-Gen2-Snapshot. Testovací identifikátory zůstávají pouze v samostatných nástrojích.
- [První cílený běh](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49310556954) byl spuštěn. Ověření webu, praktická obnova a dlouhý běh jsou další kroky. Původní archiv Phase 5 obsahuje pouze doklady. Na tomto bodě není k dispozici trvalá kopie SQLite ani výsledky nové sezony.

## 2. Aktivní Admin, Finals a ověření obnovy

[Draft #2189](https://github.com/Jasmetk0/squash-tour-beta/pull/2189) na `7d69b5991d586cf0fd2c324ef5836071c025561a` míří do dočasného základu devíti PR. Všechny hlavy včetně #2169 `20b8119a72dd0ce2ebe922263025906d889dbcfe`, nové validace náhradníků a ovládání Adminu jsou jeho předky. K provedení testu se žádný zdrojový PR neuzavřel. Interní větev se nesmí začlenit duplicitně s jednotlivými PR. Veřejný repozitář není soukromé úložiště kariér.

[Cílené testy](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49312635237) na rodiči `68a47a27192263a7e893e5cef623cefc5f78496b` prošly. Liší se pouze podmínky spuštění a kontrola počátečního stavu ve workflow dlouhého běhu. 163 společných kontrol včetně obou stran výměny adresáře FIFA, 48 kontrol Finals, 7 integračních scénářů HTTP a 2 testy archivace. Frontend prošel 6 testy a sestavením. Negativní test vstupu X'00' na prvním pokusu očekával jiný text chyby. Zkrácený blok byl odmítnut a test nyní vyžaduje správnou příčinu.

### [První měření v Chromu](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49312635237/job/151734036746)

Ubuntu, 8 hráčů, W52, první sezona W4, dvě živé edice a žádná uzavřená. Gen I vytvořila skutečnou SQLite, migrace proběhla před měřením. V každém okně provedl prohlížeč náhled, explicitní potvrzení, Execute dalšího slotu, kontrolu draftu a samostatný Save. Druhý proces vyžadoval přesně hlavu z prvního uložení. [Přesné údaje](browser-small.json).

| Proces | Start s | První vykreslení od startu s | První akce od startu s | Preview s | Execute s obnovením s | Save s obnovením s |
|---|---:|---:|---:|---:|---:|---:|
| První | 3,807 | 13,798 | 14,064 | 0,277 | 0,478 | 0,163 |
| Nový | 4,375 | 5,050 | 5,082 | 0,051 | 0,742 | 0,077 |

Spouští se i nový Chrome. Součet RSS po 150 ms může započítat sdílené stránky opakovaně. Tento scénář neobsahuje pozdní FAX ani souběžné dlouhé čtení.

### Soukromá obnova a reprodukce

[Postup archivace a obnovy](https://github.com/Jasmetk0/squash-tour-beta/blob/7d69b5991d586cf0fd2c324ef5836071c025561a/docs/diagnostics/gen2_phase6/checkpoints.md) a [workflow se všemi příkazy](https://github.com/Jasmetk0/squash-tour-beta/blob/7d69b5991d586cf0fd2c324ef5836071c025561a/.github/workflows/phase6-fax.yml). Nativní obnova, migrace, Save s dosud otevřeným WAL, nezávislá obnova Gen II, replay od migrace, další slot a Save po restartu prošly na malé testovací kariéře. U cizího vlastníka, draftu, poškození nebo obsazeného cíle se obnova či archivace zastaví. Rozsah je jedna samostatná kariéra s jedinou Branch. Žádné zálohy na GitHubu ani stav trvalého uchování.

[Soukromý běh 1 000 hráčů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49312825236/job/151734695358) přímo na HEAD potvrdil zálohu a obnovu před startem. Pokračuje W1. Řízená hra má svůj obnovený soubor. Původní technické identity z [Phase 5](https://github.com/Jasmetk0/squash-tour-beta/blob/978db16018a57aa2e3444e3ca9e67a9fddb245f6/docs/diagnostics/gen2_phase5/fax_finals_identities.json) patří oddělené reprodukci. Případná chyba prohlížeče nesmí skrýt výsledek pravidel nebo replaye. Archivní porovnání kontroluje 23 nativních revizí, celou posloupnost L5 a otisk všech příkazů. Neuznávat pouhý součet zápasů.

### Kvalita a otevřená rozhodnutí

- [Ověření přesných hlav](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49313356100) potvrdilo SonarCloud na #2169 a chybu SonarCloud na dosavadním buuk. Na #2169 po oddělení validací změnil CodeScene hodnocení fax_native_opening z 6,90 na 7,55, fax_first_live_qualification z 6,90 na 7,11 a automatic_entry_validation z 7,79 na 8,03. Pod 10 zůstává 32 souborů. Další místa jsou _require_opening_sources, _require_live_cut a _require_distinct_actions. Nejsou zavedena žádná potlačení.
- Lokální pilot vyžaduje SQUASH_GEN2_READ_V2=1 a volbu gen2=active v konkrétní Branch. Přepnutí výchozí obrazovky, rozšíření viditelnosti a případná změna důvěry v dílčí čtení vyžadují souhlas vlastníka. Neověřený zbytek historie nelze označit za ověřený.
- Pro S2 chybí schválené vydání kalendáře, přecházející okna oznámení a přihlášek a příslušné autority. build_calendar, CALENDAR, plan_regular_entries, pending a Finals mají vazbu na první ročník. Je potřeba oddělit identity opakujících se týdnů a zachovat staré příkazy. Nevkládat zpětně chybějící oznámení do průchodu, který je nezahrnoval. S2 W2 neznamená odehranou druhou sezonu.

## 3. Stabilizace a místní uchování

[Kontrola při pozastaveném čtení](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49314695714/job/151741394898) nad stejným stromem src jako #2189 prošla. Test přidržel poslední asynchronní hranici a provedl skutečné Execute, Save i Restore. Všechny tři staré odpovědi se zastavily před vykreslením. Fork zachoval vlastní novější stav, obnovená větev novou hlavu i původní hodnoty. Nový server ověřil hráče, týden, slot, otisk checkpointu a oba otisky L5. Původní pokus porovnával otisk celé nativní Tour s odlišným otiskem manifestu L5. Opravený test kontroluje shodu po obnově vůči skutečnému L5 před prvním zápisem a stejný sportovní otisk i přes migraci. Řízené přidržení nedokládá čas přirozeného souběhu na pozdní historii.

[Lokální postup a další spuštění](local.md) doplňuje samostatný [ověřený pomocný program](https://github.com/Jasmetk0/squash-tour-beta/blob/3c95ac1381891e3633acefa1864cfc572b55771b/tools/phase6_private_run.py). [Dva soukromé adresáře](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49315283203/job/151743497803) a nezávislé obnovení předstartovní databáze FAX s 1 000 hráči. Shoda 145 711 104 B, zdrojového světa a dokladů. Úprava doprovodné evidence zastavila obnovu. Otisk manifestu a otisk balíčku pro pokračování jsou odlišné. Runner už soubor neuchovává.

[Stav kvality na 7d69b599](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49315875823) je červený. SonarCloud na původním buuk hlásí spolehlivost D a bezpečnost C. U #2189 jsou to E a D. [Samostatná změna](https://github.com/Jasmetk0/squash-tour-beta/commit/9d280d92fd9b1f6fbd40162a1bede28ffa2b4250) řeší čtyři připomínky odstraněním přeposílání HTTP, použitím společného lokálního původu, pevnou mezí pro stránku příspěvků a čekáním na ukončení procesu. Vyžaduje nové ověření. [Rozpis CodeScene](codescene.json) uvádí příklady metod z #2169 a počet dotčených pravidel v každém souboru.

### Přímé webové rozhraní

[Kontroly na f119bb2c](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49318012156) zahrnují 229 backendových testů, samostatné proložení čtení zápisem a obnovou, 6 komponentových testů, produkční sestavení webu a hraní v Chrome na skutečném serveru. Po obou Save byl navíc ověřen úplný pohled. [Přesné časy](browser-direct.json). W4 má 8 hráčů, 2 živé edice a žádnou uzavřenou. První vykreslení od spuštění 11,937 s, po restartu 5,113 s. Server 4,014 s a 4,418 s. Otevření zahrnuje i nový Chrome. Nevyvozovat z toho výkon W61. Na tomto SHA byly vyřešeny původní čtyři připomínky, ale [SonarCloud](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49318661267) znovu selhal na dvou chybějících kontrolách měřicích dat v ovladači Chromu.

[Přísná kontrola tří záznamů na každou akci](https://github.com/Jasmetk0/squash-tour-beta/commit/aa7b74a3049066e662030af0f52ab79a4ac47466) mění pouze ovladač. Na tomto SHA běží [samostatný průchod přímým Adminem](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49318977861). Původní 7d69b599 úspěšně obnovilo předstartovní stav i migrovanou W2, prošlo W2–W5 v režimu kontroly Python/C++ a pokračuje. Protože jsou soubory lokální, průchod jinou verzí vyžaduje samostatný běh.

[Fast CI prvního společného SHA](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49313079210) trvala 21:49 a nevynechala žádný přidělený případ. Z 5 392 různých uzlů 5 387 průchodů, pět plánovaných přeskočení, nula překryvů. Nejdelší shard 3 měl 19:08, samostatný modul dvou kontrol uzavření výsledků měl 968,52 s v tělech testů. Připravované [párové měření společného vstupu W2](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49314765833) je oddělené od této akceptace. [Další ochrana přihlášek](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49315799647) na 924b982a ověřila 144 kontrol a jednu nativní zkoušku jedenácti oznámení. Je obsažena v novém #2189, původní #2169 zůstává na 20b8119a.
