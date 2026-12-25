# Přehled noci 24. až 25. 12. 2026

Stav k 25. 12., 5:30 Prahy. Heady, výsledky kontrol a spojitelnost větví jsem ověřil přímo na GitHubu.
Naměřená čísla jsou z dokumentů jednotlivých PR. Pravidla, pasti a technické poznámky:
[GEN2_HANDOVER_2026_12_25.md](GEN2_HANDOVER_2026_12_25.md).

## 1. Stručně

- **Společná verze Gen II (#2412) je v `buuk`** jako `e1bed543f`, strom shodný s akceptovaným `379301063`. Přepínače jsou vypnuté.
- **Dlouhé testy našly skutečnou chybu**, kterou desetisezónní test nemohl zachytit: hráč, který ukončil kariéru, dostal místo ve Finals
  a kariéra se zastavila. Oprava je v #2420 a patří do `buuk` jako první.
- **25 ani 20 sezon se nedohrálo.** Ověřených je 18 sezon, v obou kariérách shodných. V 19. sezoně došli hráči na pevné pozice divokých karet.
- **Otevření kariéry po deseti sezonách se zkrátilo z 11 minut na 4,5 minuty** (#2418, vypnuto), za cenu větší paměti.
- **Nic dalšího není začleněné.** Šest nových PR čeká na rozhodnutí.

## 2. PR a jejich stav

Všechny míří přímo do `buuk`, jsou Draft a nezávislé na sobě. Fast CI Final a úplná regrese na nich neběžely,
protože se u Draft PR přeskakují. „Zelené“ znamená všechny kontroly, které se u Draftu spouštějí.

| PR | Head | Obsah | Výchozí stav | Kontroly |
|---|---|---|---|---|
| **#2420** | `00a5443cd` | oprava: místo ve Finals nedostane hráč, který ukončil kariéru | platí vždy, je to oprava podle Masteru 12.2 a 26.1 | zelené |
| #2414 | `0922fc074` | jeden profil `SQUASH_GEN2_PROFILE=fast` | vypnuto | zelené |
| #2417 | `02ac889a6` | levnější výpočet zápasu a zmrazení slotu | platí vždy, část jen s přepínači profilu | zelené |
| #2418 | `a388d1a19` | souběžné ověření minulých Finals při otevření | vypnuto | zelené kromě CodeScene |
| #2419 | `8ef7f6715` | nativní modul v aplikaci pro Windows, jinak Python | modul je přibalený, přepínače beze změny | zelené kromě CodeScene |
| #2416 | `e32451ae1` | databáze o polovinu menší | vypnuto | zelené kromě CodeScene |

CodeScene hlásí udržovatelnost (délku a větvení funkcí). Nic není potlačené.

**Spojitelnost, vyzkoušeno po dvojicích:** všechny dvojice se spojí bez konfliktu, kromě dvou malých s #2416:
`l5store.py` s #2418 (dva atributy vedle sebe, ponechat oba) a `tools/measure_gen2_integration.py` s #2414 (jen měřicí nástroj).
Čisté spojení textu ještě nedokazuje, že spolu větve fungují.

## 3. Dlouhé testy

| Běh | Strom | Výsledek |
|---|---|---|
| [51655264650](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51655264650) | `379301063` | neúplný, chyba ve 14. sezoně, 13 sezon ověřených |
| [51681204020](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51681204020) | `9883eee24` = `buuk` a oprava #2420 | neúplný, zastavení v 19. sezoně, **18 sezon ověřených** |

- **Shoda:** obě kariéry mají po všech 18 sezonách stejné kořeny i týdenní žebříčky. Sezony 1 až 10 sedí i s desetisezónním testem.
- **Zátěž neklesla:** aktivních hráčů ubylo z 1 022 na 659, každá sezona měla ale pořád 76 turnajů, 5 258 zápasů a žádný turnaj bez losu.
- **Čas na 1 000 zápasů** stoupl od 2. do 18. sezony ze 107 na 114 s v jedné kariéře a ze 110 na 119 s ve druhé. Od 10. sezony neroste.
- **Paměť** celého stromu procesů měla špičku 4 822 MiB a od 7. sezony neroste. Limit je 8 192 MiB.
- **Databáze** roste rovnoměrně asi o 750 MiB za sezonu, po 18 sezonách má 13,2 GiB. WAL nejvýš 13,5 MiB.
- **Po 18 sezonách:** studené otevření 895 s, Audit 179 s, Restore 345 s. Sezona dohraná po Restore je stejná jako původní.
  Tento strom neobsahuje zrychlení z #2418.

**Proč se 19. sezona zastavila:** referenční sezona FAX přiděluje divoké karty podle pevných pozic v pořadí přihlášených. Na jeden turnaj
se jich přihlásilo méně, než kolik nejvyšší pozice vyžaduje. Engine to odmítá záměrně a žádné náhradní pravidlo si nevymýšlí.
Je to důsledek populace bez nových hráčů, ale i mezera v pravidlech: Master připouští nevyužitou divokou kartu, pevné pozice ji neumějí.

Podrobně: [výsledky](https://github.com/Jasmetk0/squash-tour-beta/blob/claude/project-thread-4d5cx1-long-runs/docs/testing/GEN2_LONG_CAREERS_RESULTS_20261224.md).

## 4. Měření před a po

Každý řádek je samostatné měření na jiném úseku nebo stroji. **Procenta se nesmějí sčítat.**

| Co | Před | Po | Poznámka |
|---|---:|---:|---|
| #2418, první otevření po 10 sezonách | 657 a 659 s | 273 a 275 s | jeden stroj, obě pořadí, běh 51666684913 |
| #2418, Restore po 10 sezonách | 209 a 209 s | 95 a 100 s | paměť stromu při otevření 1,8 → 4,3 GiB, CPU asi o 30 % víc |
| #2414, S0 a S1 W1 až W12 | 732 a 784 s | 201 a 218 s | proti dnešnímu výchozímu stavu Adminu, kolísající stroj |
| #2414, špička paměti při hraní | 3 163 MiB | 1 832 MiB | stejný běh |
| #2417, celá S1 s profilem | 511 s | 486 s | jeden pár |
| #2419, 40 příkazů ve Windows | 128 a 118 s | 62 a 58 s | paměť 2,58 → 1,26 GiB, úsek kariéry, ne sezona |
| #2416, databáze po dvou sezonách | 1 562 MiB | 770 MiB | čas sezony −1,3 až +4,1 %, Save o 17 až 18 s za sezonu pomalejší |

**Oprava dřívějšího údaje:** profil popsaný v #2412 neobsahoval kompilovaný zápis (`CPP_CANONICAL=on`) a měření ho mělo zapnutý
i ve sloupci „vypnuto“. Skutečný výchozí stav Adminu je proto pomalejší, než #2412 uvádí. #2414 to napravuje.

## 5. Provedené testy

- **#2412 na `379301063`:** 11 378 testů prošlo, 25 přeskočeno, žádné selhání. Pět režimů, Fast CI Final, Windows, Linux x64, ARM
  a celá sezona ve Windows s profilem.
- **Úplný Replay bez přepínačů:** kariéra z #2417 (634 revizí, špička 5 889 MiB) a dvě sezony z #2416 (1 201 revizí, 6 486 MiB).
- **Nezávislé kontroly** mají #2416, #2417, #2418 a #2420. Jejich nálezy jsou opravené, opravy v #2418 už další kontrolu neměly.
- **Kariéra je stejná** s profilem i bez něj, s nativním modulem i bez něj a s novým otevíráním i se starým, vždy na měřeném úseku.

## 6. Nalezené a opravené chyby

1. Finals s hráčem, který ukončil kariéru (#2420).
2. Neuložená práce staršího enginu mezi výběrem do Finals a Save by po opravě zablokovala kariéru. Našla to nezávislá kontrola, opraveno v #2420.
3. Neúplný soubor nativního modulu ukončil ve Windows celý program (#2419).
4. Navrženému profilu chyběl kompilovaný zápis (#2414).

## 7. Co nepomohlo nebo se nepovedlo

- Příprava dalšího slotu hned po Save: asi 1 %, odstraněno.
- Zařazení #2416 do profilu: podmínka „každá sezona nejvýš o 4 % pomalejší“ těsně nevyšla.
- Dohrání 25 a 20 sezon s ubývající populací.

## 8. Rizika a co ověřené není

- **`buuk` teď obsahuje chybu, kterou opravuje #2420.** V testovací kariéře se projevila ve 14. sezoně, jinde to může být dřív.
- **Nové PR nebyly nikdy spuštěné společně.** Každý prošel jen samostatně.
- Celá sezona ve Windows s nativním modulem a profilem z #2414 neproběhla.
- Víc než 18 sezon, úplný Replay tak dlouhé kariéry a dlouhá kariéra ve Windows ověřené nejsou.
- #2418 zvyšuje paměť při otevření. Na počítači s málo volnou pamětí poběží otevření v jednom procesu a pomaleji.
- Skoro všechna měření FAX stojí na jednom seedu.
- S vypnutými přepínači může FAX kariéra v Adminu stále překročit 8 GiB.

## 9. Doporučený postup

1. **#2420 začlenit samostatně a jako první.** Předtím ho označit jako Ready a nechat projít Fast CI Final.
2. **#2414, #2417, #2418 a #2419 spojit do jednoho integračního PR** nad novým `buuk`, doplnit `ARCHIVE_READERS=load` do profilu
   a spustit jednou úplnou regresi, jednu sezonu FAX a jednu sezonu ve Windows s `fast`. Nezačleňovat je jednotlivě,
   aby se drahá akceptace neopakovala čtyřikrát.
3. **#2416 nechat zatím stranou.** Úspora je velká, ale kariéru už starší engine neotevře a převod zpět není.
4. **Potom rozhodnout o `fast` jako výchozím** v Adminu a ve Windows, s `off` jako návratem.
5. **Generační obměna** včetně pravidla pro divoké karty při málo přihlášených. Teprve potom opakovat test 25 sezon.
6. **Kontrakt sportovní náhody** zavést dřív, než vzniknou kariéry, které si lidé budou chtít nechat.

## 10. K rozhodnutí

| | Otázka | Možnosti a důsledky | Doporučení |
|---|---|---|---|
| 1 | Začlenit #2420? | Ano: dlouhé kariéry se na Finals nezastaví. Ne: chyba zůstává v `buuk`. | ano, první |
| 2 | Spojit výkonnostní PR do jednoho? | Jeden PR: jedna akceptace. Jednotlivě: menší změny, ale čtyři drahé akceptace. | jeden PR |
| 3 | Co má turnaj udělat, když není dost přihlášených na divoké karty? | Nechat kartu volnou, posunout pozici, nebo rozhodne Admin. Je to sportovní pravidlo. | nechat volnou, Master to připouští; řešit s generační obměnou |
| 4 | Kdy zapnout profil jako výchozí? | Hned po společné akceptaci, nebo až po delším používání. | po akceptaci a jedné sezoně ve Windows |
| 5 | Nabídnout #2416 jako volbu? | Ano: poloviční databáze, nevratné. Ne: databáze roste o 750 MiB za sezonu. | později, jako výslovná volba |
| 6 | Zavřít starší PR, které jsou celé v `buuk`? | #2360, #2391 až #2395, #2402 až #2404. Větve by zůstaly. | ano |

## 11. Můj názor na architekturu

- Engine drží správnost dobře: každá noční změna se dala ověřit porovnáním kořenů a chybu ve Finals odhalila dlouhá kariéra.
- Slabina je v pokrytí času. Akceptace končila deseti sezonami a obě zastavení přišla později. Levnější než další dlouhé běhy
  je malá kariéra s málo hráči a vysokým věkem, která tyto okraje projde za minuty. Doporučuji ji přidat do běžných testů.
- Pevné pozice divokých karet jsou zástupné řešení referenční sezony. Skutečná kariéra potřebuje pravidlo, které počítá s málo přihlášenými.
- Otevření dlouhé kariéry roste i s #2418, asi o 27 s na sezonu místo 69 s. Úplně ho odstraní jen jiný formát historie
  nebo jiný model důvěry. Obojí je rozhodnutí Radima.
- Simulace nemá další snadné zrychlení. Asi polovina času procesoru je výpočet zápasu v Pythonu.
