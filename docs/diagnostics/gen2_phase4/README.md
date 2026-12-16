# Gen II · fáze 4 · hratelnost a škálování, 14. 12. 2026

**První GET po W60 v interním Adminu se vešel do limitu.** Doba od připraveného serveru k dekódované odpovědi klesla z 812,404 na **108,673 s**. Čas se zkrátil o 86,62 % a do limitu zbývalo 11,327 s. Samotné spuštění trvalo 8,023 s, včetně prvního požadavku 116,696 s. Opakování 1,456 s. První otevření stále trvá téměř dvě minuty. Měřeno jednou na pozdní historii, bez garance pro slabší zařízení.

**Sezona nebyla přijata.** Původní kalendář neobsahuje skutečné Finals. Historii s plánem Finals se podařilo samostatně ověřit po otevření W2. Podrobnosti jsou níže.

**Žádný merge.** Rozhodnutí o začlenění zůstává na Radimovi. [#2177](https://github.com/Jasmetk0/squash-tour-beta/pull/2177) obsahuje jen dokumentaci. Navazuje na [fázi 3](../gen2_phase3/README.md) z `409dd17b02e029babc286e33f27a8426a5e986b8` a [fázi 2](../gen2_phase2/README.md). Tento záznam má pro fázi 4 přednost.

## Admin a skutečná historie FAX v5

[Draft #2186](https://github.com/Jasmetk0/squash-tour-beta/pull/2186) `a2ff8f68107c52fb036cb67bc71837eea31b5c0f` přímo nad #2171. [Samostatné ověření kompatibilní v5](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49240997012/job/151487207767) je na `1d1b07a27c4f72f5b48faa7dcd1bec251d1fc73a`, z původního diagnostického stromu `91a0d79e3863424b7a30bc9ca1b4381595c98148`. V5 má navíc aktivní vazbu live_qualification. Celý diagnostický strom nezačleňovat. [Výchozí evidence](baseline.json), [všechny nové kontrolní body včetně SHA a měření HTTP](v5-results.json), [profilace, dopady a návrh samostatného čtení historie](inspection.md).

| Dokončeno | Edice | Stavy včetně migrace | Původní GET | Nový GET | Další GET | Pokles času |
|---|---:|---:|---:|---:|---:|---:|
| W5 | 7 | 23 | 60,64 s | 12,01 s | 1,04 s | 80,19 % |
| W13 | 18 | 69 | 178,38 s | 28,03 s | 0,92 s | 84,29 % |
| W26 | 35 | 142 | 332,53 s | 49,54 s | 1,06 s | 85,10 % |
| W39 | 52 | 215 | 536,21 s | 72,78 s | 1,33 s | 86,43 % |
| W52 | 69 | 288 | 705,13 s | 95,31 s | 1,27 s | 86,48 % |
| W60 | 79 | 331 | 812,40 s | 108,67 s | 1,46 s | 86,62 % |

Srovnání v tabulce používá shodné vstupní hodnoty, původní čísla z 49181250025 a nová z 49240997012 na různých instancích. Samostatný pár W5 na jednom stroji a téže kopii byl 60,431 → 12,013 s, opakování 0,943 → 1,038 s. Referenční checkout neměl zaručený přeložený writer. [Ověření archivů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49257759474/job/151543655751) potvrzuje stejnou SQLite po bajtech, posloupnost Saved ID, kořenů a příkazů, sportovní otisky i úplnou odpověď v každém ze šesti bodů. Odpověď po W60 měla 6 884 957 B. Hlavičky po 108,610 s, přenos 0,0035 s, klientské dekódování 0,060 s.

Původní obnova historie znovu převáděla rozsáhlá data každého slotu a opakovaně ověřovala totožný plán losu a kódovala záznamy zápasů. #2186 nejprve zjišťuje typ události bez druhého úplného stromu objektů, ověřuje celé odehrané události a sdílí shodné výpočty jen během soukromého zpracování daného týdne. Delší uložené prefixy lze ověřovat až ve čtyřech oddělených procesech. Úplná autorita, účtování výsledků, kontrola vlastníka a možnost nezávislého replaye zůstávají. Žádné zkrácení odpovědi, posun limitu ani #2176. Počet skutečně využitých procesů a součet jejich špiček RAM se v dlouhém běhu nesbíraly.

### Co přesně se podařilo reprodukovat

- Zdroj 16627639243, člen `test_eleven_notice_slot_and_li0/pair.db`, SHA-256 `da7f46973544fa257e1fcbc4b4fa5207c1669ddcccce30053cae6bc225e6ba1c`. Pět archivů nočního běhu obsahovalo pouze JSON. Skript znovu provedl migraci z W2 se stejnými uloženými vstupy. Pevná ID patří výhradně zkušebnímu případu. W3–W13 opět přesné proti Pythonu. W3–W60 přidalo 444 slotů, 3 268 zápasů a 192 250 výměn.
- Na W61 je otevřený Run pro 1 000 hráčů, potvrzeny všechny edice 001–079 včetně převzaté historie. Stav `gen2-saved-ec7b64c2081a5c3fb401b50b1a4f597e`, kořen `6121e4e03adef59f132b3c713636e7d60593975ca3eb5bc5b87ede0e846e7adb`. Databáze 573 505 536 B, SHA-256 `6e0ccbc6420eeee0545b088107d521ddeb5554f322b703abc96cd5cc17603cae`. [Archiv 16736826166](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49240997012/artifacts/16736826166) před replayem obsahuje doklady. Samotná DB zůstala na dočasném stroji. Nezveřejňovat samotnou SQLite.
- **Nezávislý replay v čistém Pythonu prošel bez kotvy** za 2 350,693 s. Ověřeno všech 722 příkazů přes 330 revizí po migraci, cílový HEAD i otevření W61. Prošlo všech 12 původních časových kontrol a ověření zdrojů. Jedinou neúspěšnou kontrolou zůstalo přísné porovnání s odlišným, neúplným archivem. Běh 49240997012 je proto červený. [Finální doklady 16739776933](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49240997012/artifacts/16739776933) mají SHA-256 `0b0c7b3336871bb22a6e6524873e8aca4ed719cdc7ef7d44f363653c7d995024`. [Nezávislá kontrola 49264658608](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49264658608/job/151567147194) na `80d4346c26a13f8f23de5e61d86542871421dd9c` ověřila stažený archiv, délku i návaznost historie, počty příkazů, dvanáct časů a výsledek replaye. Všech 22 společných souhrnů před a po auditu se při porovnání podle názvů souborů shoduje. Dlouhá diagnostika je uzavřená.
- [Reprodukční workflow](https://github.com/Jasmetk0/squash-tour-beta/blob/1d1b07a27c4f72f5b48faa7dcd1bec251d1fc73a/.github/workflows/phase4-full.yml) připíná Python 3.11.16, uzamčené závislosti, PYTHONHASHSEED=0, pracovní procesy výpočtu zápasů 0, C++ verify/on a nezávislý Python off. Uložené JSON budou mít omezenou dobu dostupnosti. Pro další běh používat jen zdroj s odpovídajícím digestem, nikdy nedoplňovat v4 nebo scházející dvě ID jiného pokusu odhadem.

## Závislost vývoje na historii

[Pokus 49239110745](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49239110745/job/151481042344) v čistém Pythonu na `502713fb91b4fa4b9e7c644e22af18fd5e41a9fa` izoloval jedno ID zdroje losu 004. [Důkaz W3–W7 a návrh kompatibility](https://github.com/Jasmetk0/squash-tour-beta/tree/f8109f1e2a61d820532a24a3f001ba2217ceb09a/docs/diagnostics/gen2_phase4_identity).

1. Jiný původ losu změní vazbu Saved, otisk provedení, snímek slotu, otisk příkazu a kotvu zápisu zápasu. Celý záznam vstupuje do otisku checkpointu. Přímý seed kanonického zápasu se nemění.
2. Týdenní vývoj zahrnuje otisk checkpointu do vstupu BLAKE2b pro jednotlivé atributy. Ve W3 mělo všech 51 zápasů stejných 2 769 výměn. Po vývoji se lišilo 156 atributů u 141 hráčů. Čtyři křížové výpočty prokázaly, že samotná výměna otisku reprodukuje druhý vývoj.
3. Ve W7 změněný kontext mental 77→78 a clutch 79→80 stačil při stejném seedu, hráčích, zdraví i společné kotvě ke změně třetího gamu 11:5 → 11:3. Celkem 53 → 51 výměn, stejný vítěz. Pokus neizoloval samostatný vliv každé z obou hodnot.

**Jiný archiv má jinou posloupnost rozdílů.** V obou zachovaných bězích se shoduje všech 63 přidělených ID W3–W13. Už W3 má jiný kořen a otisk Tour při shodě hráčů a skóre. Rodičovský kořen se propisuje do zdrojové vazby dalšího losu. W4 se liší hráči, W9 poprvé počet výměn. Dvě původní W2 ID scházejí. Izolovaná změna 004 prokazuje mechanismus, neurčuje chybějící údaje. Nezávisle založené Runy navíc používají Run a Branch už při předsezonním Turn Pro. Garance stejného Saved vstupu podle §17.4 zůstává. Nezávislost na technických identitách vyžaduje samostatné rozhodnutí pro novou verzi. Bez změny dosavadních seedů a historií.

## Tři různé doklady pro Finals

1. **Původní W60.** [Zdrojová kontrola](fax_finals.md) našla na pozici 080 běžný Platinum 32/24. Předstartovní plán #2084 s Finals 8/0 mění otisky všech 79 předchozích událostí. Race lze nad zachovanými výsledky pouze diagnosticky promítnout. Rozhodná W60 po W59 má 918 hráčů, 3 432 příspěvků, 772 243 bodů z 001–078. Edice 079 se zveřejnila až ve W61. Přímá místa vítězů 004 a 003, dalších šest podle Race, další pořadí 9–11. Chybí historické oznámení a uzamčení Race. Nebyla provedena skutečná nabídka náhradníkovi. Preview dalšího slotu i přechodu do nové sezony odmítlo nevyřešenou W61 a nezměnilo uložený stav.
2. **Nový kalendář od založení.** [Příprava](fax_finals_bootstrap.md), [skutečná W1 a restart do W2](fax_opening.md) na `587c523e0b81d835c7e26cffbfeee4526cd1101b`, [49243113552](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49243113552/job/151494239338). 1 000 hráčů, 4 127 validací v sedmi oknech, losy, zdravotní stav, 86 zápasů, 88 příspěvků, 19 482 bodů. Po restartu potvrzeny stav, Viewer a přihlášky. Otevření původní W2 s 19 613 body prošlo beze změny. Tato nová nativní historie zatím končí otevřením W2. Dřívější samotná zkouška přípravy s 4 111 přihláškami byla další nezávislý Run.
3. **Komponentní ověření.** [Cesta #2089/#2091](fax_main_only.md) na `2c5b7a51e045fd12ca268ec3065bee4fff447d2a`, [49245065076](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49245065076). 108 kontrol a 9 oddělených syntetických testů. Ověřen v10, v11, dvojí náhrada, 4+2+1 a 5 600 bodů. Předčasné přijetí bez publikace a pozdní přijetí bez doloženého oznámení odmítnuto. Chybí úplný skutečný průchod Finals, přechod sezony a pokračování v S2.

## Integrační pořadí a další práce

[Kontrola všech stránek](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49257759474/job/151543655751) a [SHA, přesné počty, CodeScene a důkazy Fast CI](quality.json). `buuk` zůstal `e8fb488147ea606d6083334c53c3f381c972e970`. Před každým začleněním znovu ověřit základ a povinné kontroly.

| Větev nebo PR | Ověřená hranice |
|---|---|
| #2183, #2178, #2179, #2182, #2174, #2171 | V tomto pořadí zůstávají otevřené a clean. W80 49164769904/151241716566 prošla. Zrušení #2174 nahradily 49164683328 a 49164682842. Neintegrovat znovu #2168, #2180, #2181 ani #2172. |
| #2186 `a2ff8f68107c52fb036cb67bc71837eea31b5c0f` | Draft nad #2171, 5 105 passed a 5 skipped. Ověřit po začlenění základu, zejména peak RSS stromu procesů, odezvu pomalejšího stroje a historii přes více sezon. |
| #2169 `245c026515fb572f66d2b77018112fc2c1b8b01d` | Draft, **nezačleňovat**. 15 souborů upraveno po kontrole vstupů a původu. [150 testů a skutečná W2](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49241902216) na diagnostickém potomkovi. 5 258 passed a 5 skipped. CodeScene 151500412404 stále 32 souborů pod 10 oproti 33. Native Entry 6,40 → 8,28. Obsahuje předky #2171, #2174 a #2182. |
| #2185 `a98b396b29dc716fcf044d4eeb2d149cd28a0911` | Draft nad buuk, 5 121 passed a 5 skipped. Omezení 1–100 let platí před načtením dat i uvnitř služby. Validace historie zemí už přímo hlídala celá čísla 1955–2026. Potvrzeni oba volající z validace balíčku a Earth builderu. |
| #2184 `5c8df0689457e68bb11fd31630ee317cb44bfb07` | Volitelný E nad #2174, 5 106 passed a 5 skipped. Ponechat vypnutý mimo integrační frontu. Python je reference i fallback. |

U všech čtyř nových nebo aktualizovaných PR nulový překryv testů. Přeskočená akceptace zůstává otevřená. [Sonar na buuk](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49239224644/job/151481413230) ověřen pro původní e8fb488, 79 chyb a 229 bezpečnostních hlášení, 21 a 38 na novém kódu. Zkontrolovat S6680 AaItqhEg2mVAkOzn-xA7 a AaItqhEa2mVAkOzn-xA6 po integraci. Výsledek po merge dosud neexistuje.

### Měření enginu a FIFA

[Podrobná data](engine-fifa.json). [D/E/E/D na finálních SHA](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49244122667/job/151497627118) pro 1 040 hráčů, 16 edic a 5 týdnů dala 217,045 → 215,110 s (−0,89 %), samotná hra −0,22 %, replay −2,58 %. Všechny příkazy (290), zápasy (342), Save (194), kořeny a restart se shodují v tomto páru. Vstup i CPU se liší od DEFFED 49173180122, kde F vůči E ušetřil 0,34 % ve dvou opačně vycházejících dvojicích. F, G, #2176 a rankingový experiment mimo integraci. Zachovat A, B, C a D odděleně podle [předchozí metodiky](../gen2_phase3/README.md). Rekord 1,408× z jiného 104týdenního měření na tyto verze nepřenášet.

FIFA `df560161101bb88196b87d33f204bfa0c0c6fe7c` na [pracovní větvi](https://github.com/Jasmetk0/squash-tour-beta/tree/df560161101bb88196b87d33f204bfa0c0c6fe7c) nad #2183, bez PR matice. Z profilovaných 115,070 s připadlo 112,451 s na opakovanou validaci zdrojů. ABBA 133,189 → 27,686 s, pokles 79,21 %. Shoda 9/9 souborů i výstupu konzole, 16 kontrol a [66 dalších](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49244001941/job/151497207628). Změny mezi exporty i uprostřed odmítnuty před přepsáním starého výstupu. Dvě kontroly nemohou vyloučit přechodnou změnu vrácenou mezi čteními. Devět souborů netvoří atomickou transakci. Čas celé CI pod 20 minut zatím nedoložen. Samostatná diagnostika 57 HTTP kroků při forku FIFA zabrala 677,197 s, z toho 10 Save 201,231 s, 7 čtení pozice 118,850 s a vytvoření větve 42,320 s. Jiný stroj proti 855,46 s. Změna samotného forku neřeší největší náklad.

### Nejbližší bezpečné kroky

- Ověřit #2186 po rozhodnutí vlastníka o #2171. Pro měření celé cesty ponechat autoritativní GET včetně úplné historie. Oddělenou aktivní projekci a stránkování z [návrhu](inspection.md) zavést až po schválení hranic viditelnosti a validace.
- V nové větvi s Finals propojit zveřejnění ve W60, přesný Saved původ, potvrzený Race, náhrady a W61. Vytvořit trvale dostupný neveřejný kontrolní bod nového Runu. Bez něj se při opakovaném založení změní identity. Nikdy nedopisovat chybějící údaje v4 nebo starší v5.
- U #2169 začít zbývajícími metodami saved_opening_draw, _choices a _check_history podle quality.json. Po integraci předků znovu ověřit CodeScene a plné kontroly mimo Draft. Nepřenášet diagnostická workflow do buuk.

Pouze pro interní pre-alpha. Bez změny oprávnění k vydání, práv k datům či externí distribuci. Nezačínat Gen III.
