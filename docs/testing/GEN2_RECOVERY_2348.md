# Generation II – otevření kariéry, kontrola historie a Restore (#2348)

**Draft / HOLD, 21. prosince 2026.** O sloučení rozhoduje Radim.
[Záznamy jednotlivých běhů](results/gen2_recovery_2348.json) obsahují identity,
časování, profily a kontroly. Bez databází, jmen hráčů, zápisů výměn a lokálních cest.

Ve čtvrtém měřeném okně W52 trval start Adminu při 72 hráčích 5,16 → 3,14 s
a při 160 hráčích 6,72 → 4,25 s. Po započtení prvního zobrazení se celkové
čekání v hlavní sérii zkrátilo o 17,8 % a 5,5 %. Restore do uzávěrky Finals
zrychlil o 22,9 % a 11,4 %. Největší zbývající náklad je první zobrazení
uzavřených edic. Audit checkpointu potřebuje podstatně méně dočasné paměti.
Časová úspora auditu není konzistentní.

## Srovnatelnost

Referencí A je přesně #2347 `6face151eabdfffa5a65b18b854209a15f8b9d81`,
strom `6b76bcbd25140b5924e93e41ce2f7f0c46a67e2d`. Obsahuje #2346
`70f3c1672b911f3676be444d693a953d9ab6cade` a #2344. Vzdálený
`buuk@fa4cd02dc5227768f75b3d12d3501a40ded30a68` je předek A (0/283).
[Kompozice #2328](GEN2_PERFORMANCE_COMBINED_20261220.md) zahrnuje čtení edic
#2324, dekódování okna #2326 a práci s pamětí #2327. Zachováváme ji i následující
#2329 a #2330. Historické Finals z #2335
`2b451b32c6907499467b275080df1c64cbe10e75` sloužily jako podklad pro kontroly,
sourozenecká větev zůstává samostatná. Změna v souboru portfolia se týká výhradně
ověřování uložených rezervací. Pravidla Entry/Draw, sloty a generátory náhody jsou beze změny.

Finální měřený engine B je `fef139a58e0b465b76a5b03f97e88ba1737f4462`,
strom `03756d04510ffd05760ca71e55f53f31f9055d10`,
`src` = `6a5d524f619b4ea2c9413f8e7602533b33445aeb`. Následují jen nástroje,
testy, evidence a přesné zařazení jednoho JSON do backendové matice.
JSON uvádí SHA i stromy všech měřených mezikroků. U diagnostiky se při exportu
odstranila adresa funkce z popisku cProfile. Formátování skriptů a doplnění názvu
nové funkce pro profil nemění hranice měření.

[Noční běh #2344](GEN2_OVERNIGHT_ENDURANCE_20261221.md) uvádí pro 1 040 hráčů
317,20 → 752,15 s za nový runtime, 61,17 → 116,45 s za audit a 121,29 → 820,927 s
za Restore do různých cílů. Soukromé checkpointy nebyly k dispozici. Zde měříme
řízené kariéry s odlišnou hustotou soutěží. Časy nelze přenášet mezi těmito sadami.

- Dva nezávislé nativní Runy, `official_fax_world`, seed 802, 72 a 160 hráčů,
  kalendář W52, offset 1, rok 2030, čtyři plánované sezóny. Opakovaná geometrie
  ze stávajícího testu rezervací, dvě běžné edice a Finals v W10 na sezónu.
  Vytvoření s potvrzením, skutečné příkazy a Save po každém, průběžný SQLite backup
  v W11. Hráči, žebříčky a doklady se přirozeně mění.
- Ordinaly 10, 62, 114, 166 odpovídají S0 až S3, vždy po stejném turnaji.
  HEAD `rev-000039/119/199/279`, cíl `rev-000030/110/190/270`.
  Vždy přesně devět předků zpět na uzávěrku před posledním přijetím do Finals,
  rozdíl jednoho týdne. Starší cíle ověřujeme zvlášť. Nejde o čtyři celé sezóny.
- [Kontrola #2345](GEN2_ENTRY_DRAW_2345.md) s 72 hráči, W61 a 11 edicemi
  odděluje velikost aktivního okna od délky archivu. Krátký pilot v o=6, potom
  o=22 a 42. Stejné stáří cíle v revizích, bez Finals. Tyto řádky se nepočítají
  do růstu W52.

## Kde vzniká čekání

1. Nový proces (`fresh`) začíná po importu, kopii, kontrole SHA-256 a přečtení
   identifikátorů. Zahrnuje `create_gen2_admin_app`, kontrolu SQLite, startup
   lifespan a otevření L5. Načítá se vlastník, větev, hlavičky, manifesty, souhrn
   uzavřených dat a živé okno. Runtime ověřuje kanonickou reprezentaci, vazby na
   zdroj, doklady, rezervace a sportovní důkazy. První GET (`inspect`) je přímé
   volání skutečné obsluhy včetně sestavení odpovědi. Přenášení po síti, klient
   a start interpretu se neměří. Pouze tyto dva disjunktní časy tvoří `ready`.
2. Po fyzickém zavření, odstranění referencí a GC následuje nový `L5Store`
   a `L5Runtime.open` ve stejném procesu (`same`). Všechny kopie před otevřením
   prošly čtením a kontrolou bajtů. OS cache je zahřátá, bez pokusu o vyprázdnění.
3. `checkpoint` znovu spočítá otisk soutěžního checkpointu čtením všech výskytů
   událostí od začátku včetně aktivního konce. Ověří také uložený mezistav na
   hranici archivu. `history` samostatně provede K-27 nad uloženými dvojicemi
   Lifecycle/Health, jejich návazností, přirozeným vývojem, narozeními, prefixem
   a přihláškami. Samostatný `replay_audit(from_anchor=False)` navíc znovu
   vykoná příkazy od počátku. Jen ten zde dokládá úplný replay měřené větve.
4. `preview` volá `_restore_review`, zkontroluje čistotu, dosažitelnost předka,
   vlastníka a verzi. `confirm` zopakuje review a porovná celou odpověď, verzi
   i cílový kořen. Benchmark volá stejný `L5Runtime.restore` s ověřenou verzí
   a pevným novým ID `recovery-benchmark`, aby šly porovnat i kořeny. HTTP POST
   používá UUID, kontroluje výslovný souhlas a zahazuje odvozenou projekci.
   Tuto obálku pokrývají samostatné HTTP testy.
5. `restore` znovu ověří pozici a předky, v odděleném runtime dekóduje přesný
   cíl a provede K-27 před zápisem. V `_clean_branch_write` pod zámkem uloží
   novou revizi s původním HEAD jako rodičem, aktualizuje ukazatel pod podmínkou
   shody a přečte hlavičku. Tento vnořený interval je `persistence`. Po commitu
   stále proběhne nezávislé `_load_head`. Po fyzickém zavření měří
   `reopen` další otevření obnovené kariéry.
   Čas transakce se k Restore nepřičítá. Kontroly shody po operacích jsou mimo časy.

## Profil a volba změn

Samostatné diagnostické procesy mají odlišnou režii a mohly sdílet CPU s jinou
diagnostikou. V JSON je u funkce počet volání, vlastní čas a čas včetně potomků
v sekundách. Časy GC i volaných funkcí se mohou překrývat. Z diagnostiky
nepočítáme zrychlení. Následující časy jsou pro A, 72 hráčů, o=166.

- Startup 5,549 s, z toho ověření živých zdrojů 4,647 s a v něm čtyři
  `grouped_matches` 2,518 s. Vlastní čas validátoru JSON 1,268 s (3 499 volání),
  `iterencode` 0,474 s, zlib 0,331 s. V B je 1 162 volání validátoru,
  stále 20 dekódování `_accepted` a 282 čtení hlaviček.
- První projekce Adminu 17,182 s. Dekódování 217 uzavřených událostí
  8,128 s včetně potomků, GC 4,716 s. Vlastní čas přístupu k enumům 2,543 s,
  `to_python` 2,359 s, validace JSON 2,101 s, nativního writeru 0,922 s.
  Obě verze udělaly 26 158 volání writeru pro 108 628 405 B. Zde se znovu
  ověřuje i uzavřená historie pro uživatelský pohled.
- Audit checkpointu 0,826 s, z toho vlastní čas zlib 0,434 s, průběžný hash
  0,160 s a samostatné SHA-256 0,143 s. K-27 četl 167 týdenních párů.
  Restore 8,204 s, obě načtení hlavy celkem 7,074 s včetně ověření živých
  zdrojů 5,829 s. Samostatný K-27 1,110 s. Transakce 0,0028 s.

SQLite v témže scénáři. Počítají se příkazy SELECT a vrácené řádky sledovaných
spojení, komprimované sloupce `body` a ověřené rozbalené bajty z čítačů L5.
Čísla vyjadřují logickou práci, fyzické čtení z disku se neměřilo.

| Operace | SELECT A → B | Řádky A → B | Bloby A → B | Komprimované bajty A → B | Rozbalené bajty A → B |
|---|---:|---:|---:|---:|---:|
| Startup | 6 988 → 2 394 | 8 685 → 4 093 | 8 327 → 3 731 | 18 895 556 → 7 790 606 | 104 572 098 → 48 759 510 |
| GET | 892 → 892 | 895 → 895 | 860 → 860 | 24 396 967 → 24 396 967 | 172 365 855 → 172 365 855 |
| Checkpoint | 337 → 389 | 389 → 389 | 388 → 388 | 23 563 563 → 23 563 563 | 169 370 177 → 169 370 177 |
| K-27 | 342 → 342 | 1 008 → 1 008 | 1 006 → 1 006 | 1 465 473 → 1 465 473 | 7 027 354 → 7 027 354 |
| Restore | 11 518 → 5 070 | 14 933 → 8 491 | 13 937 → 7 485 | 29 533 544 → 14 759 904 | 160 887 832 → 86 854 928 |

### 1. Aktivní okno a čtení zápasů – `0038df720`

Pilot o=22 ukázal při otevření 2,774 s z 5,813 s v cyklickém GC, z toho
2,529 s v sedmi průchodech nejstarší generací. Velká část grafu zůstává živá.
Během synchronního dekódování checkpointu a jednotlivých událostí při
vyhledávání vítězů používáme existující `paused_cyclic_gc`. Referenční počítání
a všechny validace pokračují. Zanoření u každé události obsluhuje existující
rozpočet 30 s. Je to procesní zásah s možným odkladem sběru cyklů i pro jiná
vlákna. Limit se kontroluje na hranicích, jedna událost může trvat déle.
Původní stav se vrátí i při chybě. Politika `_closed_week` sdíleného HTTP
procesu v projekci edic zůstává beze změny.

ABBA proti A v o=22 zkrátilo startup 6,495 → 4,338 s a `same` 6,176 → 4,318 s.
Restore 8,996 → 8,769 s. V o=166 naopak `same` +2,2 % a GET +3,7 %.
V o=62 Restore +1,8 %. Malé aktivní okno nevysvětlovalo růst počtu čtení.

### 2. Uzavřené Finals – `4001df699`

Pro každou rezervaci se znovu četly všechny přechody kvůli publikaci i uzávěrce,
celý proud dokladů kvůli jedinečnosti dokončení a opakované prefixy žebříčků.
Jeden lokální průchod pro nejvýše čtyři ukončené Finals ověří všechny doklady
včetně pozdních duplicit nad sjednocením přesně vyžadovaných edic, dekóduje
všechny přechody a použije existující `rankings_at` pro oznámení a uzávěrky.
Výsledky jsou vybírány podle konkrétní edice a týdne. Každá sezóna dál samostatně
ověřuje publikaci, původ příkazu, vlastnictví, životní cyklus, body, vítěze,
Race, výběr i los. Přechody stále zabírají paměť podle délky historie. Limit čtyř
omezuje počet současně držených sad výsledků a žebříčků (nejvýše osm).

Bez sdílení mezi dvěma načteními, bez diskové cache. Pouze čistá pozice mimo
transakci a replay, minimálně dvě uzavřené rezervace. Aktivní a budoucí cíle
zůstávají na jednotlivé cestě. Před a po dávce se ověřuje HEAD nebo kotva
odděleného předka, soubor a pozice včetně `data_version`, `total_changes`,
Run, ukazatele, sportovní větve, kořene a stavu draftu. Změny vedou k odmítnutí.
Verze SQLite sama nic neautentizuje.

ABBA proti A v o=166 přineslo 4,522 → 3,545 s při startupu, 4,020 → 2,634 s
pro `same`, 8,655 → 7,187 s pro Restore a 20,680 → 19,133 s pro `ready`.
V o=62 vyšel `same` o 9,9 % a Restore o 5,8 % horší. V o=10 nelze dávku využít,
přesto se naměřilo 0,620 → 0,893 s za Restore (+43,9 %). Dvě opakování na
variantu mají zřetelný rozptyl. Na krátkých operacích nelze změnu samotné
implementace odlišit od rozptylu pouhým poměrem průměrů.

### 3. Průběžný audit checkpointu – `fef139a58`

Původní audit držel rozbalené texty celého segmentu nebo aktivního okna
a opět je kódoval a spojoval s oddělovačem. B čte po jedné události a předává
hashovací funkci stejné bajty ve stejném pořadí včetně každého opakování.
Sdílená dekomprese ověřuje velikost, konec proudu, přebytečná data a digest.
ASCII je platné UTF-8, ostatní bajty musejí projít přísným dekódováním.
Kontrola navíc váže délku, hranici a kořen uzavřené sekvence k manifestu
a kontroluje identitu a návaznost segmentů. Cenou je více SELECT a případná
opakovaná dekomprese duplicit.

V samostatném `tracemalloc` klesla špička nově sledované paměti auditu při
o=166 z 27 847 104 na 8 844 475 B (−68,2 %), v o=22 z 36 180 040 na
8 101 757 B (−77,6 %). Při o=166 naopak startup 31,57 → 32,47 MB,
Restore 32,04 → 32,61 MB, GET 87,54 → 87,55 MB. Měření začíná znovu
pro každou operaci, nezahrnuje všechny nativní alokace. Paměť procesu
je uvedena samostatně.

## Párová měření bez profileru

Každá skupina má pořadí A1, B1, B2, A2. Každý vstup v každém kroku běžel
v novém procesu na pevném CPU. Nezávislé vstupy souběžně, další krok až po
doběhnutí celé skupiny. Bez souběžné simulace, testů, SQL trace, cProfile
nebo tracemalloc. V tabulkách jsou průměry dvou měření na variantu, procenta
jsou 100 × (B/A − 1). Záporné hodnoty znamenají kratší dobu. V žádné skupině
se nevybírá lepší pokus. V JSON jsou i jednotlivé časy CPU, RSS na začátku
a konci každé operace a průběžné maximum procesu v KiB. Vnořená transakce má
jen čas. Peak je průměr procesních maxim včetně startu, importů a všech operací.

| Hráčů / o | DB MiB | Uzavřené + živé události | Startup (s) | GET (s) | Celkem do Adminu (s) | Nový runtime (s) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 72 / 10 | 3,9 | 22+1 | 1,53 → 1,12 | 4,62 → 4,49 | 6,15 → 5,61 (-8,7 %) | 1,07 → 1,19 (+10,7 %) |
| 72 / 62 | 13,3 | 87+1 | 2,34 → 1,95 | 8,82 → 8,91 | 11,16 → 10,85 (-2,8 %) | 2,44 → 1,33 (-45,5 %) |
| 72 / 114 | 22,8 | 152+1 | 2,87 → 2,34 | 11,19 → 11,15 | 14,05 → 13,48 (-4,0 %) | 2,73 → 1,94 (-28,9 %) |
| 72 / 166 | 32,5 | 217+1 | 5,16 → 3,14 | 18,30 → 16,14 | 23,46 → 19,28 (-17,8 %) | 3,46 → 2,58 (-25,5 %) |
| 160 / 10 | 5,6 | 22+1 | 1,67 → 1,58 | 4,48 → 4,36 | 6,15 → 5,94 (-3,4 %) | 1,46 → 0,97 (-33,4 %) |
| 160 / 62 | 21,5 | 87+1 | 2,98 → 2,66 | 8,88 → 8,41 | 11,86 → 11,07 (-6,6 %) | 2,52 → 2,54 (+0,7 %) |
| 160 / 114 | 37,8 | 152+1 | 4,94 → 3,27 | 13,86 → 13,96 | 18,80 → 17,23 (-8,3 %) | 3,84 → 3,28 (-14,5 %) |
| 160 / 166 | 53,8 | 217+1 | 6,72 → 4,25 | 17,93 → 19,05 | 24,65 → 23,30 (-5,5 %) | 6,33 → 3,92 (-38,0 %) |
| 72 / 22 | 6,0 | 7+31 | 7,65 → 4,74 | 1,99 → 2,05 | 9,65 → 6,80 (-29,6 %) | 8,66 → 4,96 (-42,7 %) |
| 72 / 42 | 12,9 | 7+71 | 12,29 → 9,67 | 3,75 → 3,54 | 16,03 → 13,21 (-17,6 %) | 13,23 → 11,47 (-13,3 %) |

| Hráčů / o | Audit checkpointu (s) | K-27 (s) | Restore (s) | Otevření po Restore (s) |
| ---: | ---: | ---: | ---: | ---: |
| 72 / 10 | 0,129 → 0,096 (-25,0 %) | 0,082 → 0,074 | 0,750 → 0,601 (-19,8 %) | 0,597 → 0,369 |
| 72 / 62 | 0,384 → 0,250 (-34,8 %) | 0,646 → 0,365 | 2,951 → 2,115 (-28,3 %) | 1,225 → 0,878 |
| 72 / 114 | 0,585 → 0,447 (-23,7 %) | 0,708 → 0,751 | 4,446 → 3,570 (-19,7 %) | 1,703 → 1,381 |
| 72 / 166 | 0,631 → 0,636 (+0,7 %) | 0,935 → 1,009 | 6,346 → 4,890 (-22,9 %) | 2,796 → 2,193 |
| 160 / 10 | 0,152 → 0,119 (-21,6 %) | 0,149 → 0,140 | 1,283 → 1,001 (-21,9 %) | 0,478 → 0,496 |
| 160 / 62 | 0,626 → 0,497 (-20,6 %) | 1,004 → 0,853 | 4,310 → 4,052 (-6,0 %) | 1,965 → 1,480 |
| 160 / 114 | 1,050 → 0,830 (-20,9 %) | 1,665 → 1,578 | 7,687 → 5,985 (-22,1 %) | 2,647 → 2,251 |
| 160 / 166 | 1,195 → 1,069 (-10,5 %) | 2,309 → 2,397 | 11,535 → 10,220 (-11,4 %) | 4,942 → 3,640 |
| 72 / 22 | 0,357 → 0,110 (-69,2 %) | 0,283 → 0,131 | 9,147 → 8,621 (-5,8 %) | 4,060 → 3,873 |
| 72 / 42 | 0,440 → 0,420 (-4,5 %) | 0,276 → 0,387 | 33,611 → 28,653 (-14,8 %) | 13,963 → 10,785 |

Detail obou nejhlubších srovnatelných vstupů W52. Všechny časy jsou v sekundách.

| Operace | 72 čas | 72 CPU | 160 čas | 160 CPU |
| ---: | ---: | ---: | ---: | ---: |
| fresh | 5,1586 → 3,1392 | 5,0789 → 3,1107 | 6,7205 → 4,2549 | 6,6130 → 4,1868 |
| inspect | 18,3039 → 16,1432 | 18,1291 → 16,0551 | 17,9277 → 19,0487 | 17,7399 → 18,9863 |
| ready | 23,4625 → 19,2824 | 23,2079 → 19,1658 | 24,6482 → 23,3036 | 24,3528 → 23,1731 |
| same | 3,4603 → 2,5790 | 3,4490 → 2,5665 | 6,3310 → 3,9228 | 6,2341 → 3,8987 |
| checkpoint | 0,6314 → 0,6361 | 0,6314 → 0,6188 | 1,1945 → 1,0693 | 1,1900 → 1,0692 |
| history | 0,9348 → 1,0090 | 0,9326 → 1,0057 | 2,3092 → 2,3966 | 2,2890 → 2,3803 |
| preview | 0,0120 → 0,0126 | 0,0120 → 0,0126 | 0,0128 → 0,0141 | 0,0128 → 0,0141 |
| confirm | 0,0119 → 0,0122 | 0,0119 → 0,0122 | 0,0126 → 0,0137 | 0,0126 → 0,0137 |
| persistence | 0,0048 → 0,0042 | 0,0013 → 0,0011 | 0,0095 → 0,0075 | 0,0027 → 0,0027 |
| restore | 6,3456 → 4,8904 | 6,3114 → 4,8343 | 11,5355 → 10,2202 | 11,3959 → 9,9567 |
| reopen | 2,7955 → 2,1933 | 2,7853 → 2,1642 | 4,9415 → 3,6396 | 4,8874 → 3,6029 |

| Hráčů / o | RSS po startupu (MiB) | RSS po GET (MiB) | RSS po Restore (MiB) | Peak (MiB) |
| ---: | ---: | ---: | ---: | ---: |
| 72 / 10 | 161,4 → 161,4 | 214,6 → 214,9 | 206,2 → 213,0 | 237,2 → 237,1 |
| 72 / 62 | 165,2 → 165,3 | 213,3 → 212,3 | 217,2 → 216,4 | 238,3 → 239,2 |
| 72 / 114 | 169,1 → 168,2 | 229,2 → 228,6 | 218,8 → 228,1 | 242,0 → 242,4 |
| 72 / 166 | 172,1 → 173,3 | 232,0 → 231,7 | 219,4 → 231,7 | 242,3 → 242,1 |
| 160 / 10 | 171,1 → 172,3 | 229,7 → 230,1 | 221,0 → 227,2 | 258,2 → 258,1 |
| 160 / 62 | 177,1 → 178,7 | 243,3 → 243,4 | 229,5 → 242,5 | 259,4 → 259,4 |
| 160 / 114 | 182,0 → 183,5 | 251,2 → 251,8 | 237,7 → 251,9 | 268,0 → 267,9 |
| 160 / 166 | 183,8 → 185,8 | 251,3 → 252,2 | 238,0 → 252,3 | 267,9 → 267,8 |
| 72 / 22 | 293,2 → 293,5 | 292,4 → 292,6 | 578,5 → 579,0 | 666,0 → 666,2 |
| 72 / 42 | 469,7 → 470,4 | 482,1 → 482,5 | 1188,5 → 1184,7 | 1372,0 → 1372,3 |

Od první do čtvrté uzávěrky stoupl počet událostí z 23 na 218.
Startup na obou velikostech čte postupně 284, 1 871, 4 525 a 8 327 blobů v A,
v B 284, 1 271, 2 396 a 3 731. Restore čte 389, 2 665, 7 153 a 13 937 v A
oproti 389, 2 665, 4 723 a 7 485 v B. Úspora se objeví o jednu sezónu
později, protože cíl leží před posledním přijetím. Ve druhém cíli je tedy
jediné uzavřené Finals. K-27 na zdrojové hlavě vyžaduje v obou verzích
11, 63, 115 a 167 týdenních dvojic.

Ve čtvrtém okně při 72 hráčích vzrostl čas K-27 o 7,9 % a při 160 hráčích
o 3,8 %. Čas GET se změnil o −11,8 % a +6,3 %. Kód těchto operací se
neměnil a měření může ovlivnit stav haldy po předchozích operacích i
proměnlivá rychlost sdíleného stroje. Krátká review se prodloužila o zlomky
až jednotky ms. U 160 hráčů trvaly samotné pokusy Restore v pořadí ABBA
11,22 / 11,33 / 9,11 / 11,85 s. První pár zde úsporu nepotvrdil.

V kontrole W61 o=42 se `same` zkrátilo o 13,3 % a Restore o 14,8 %,
K-27 naopak trval o 39,9 % déle (0,276 → 0,387 s). Sedmdesát jedna živých
událostí vede v obou verzích při Restore ke špičce kolem 1,34 GiB na 12,9 MiB
souboru. Zůstává nutné ověřit cílový stav odděleně od právě otevřeného.
Ve W52 o=166 se špička RSS vzhledem k A téměř nezměnila, ale po Restore
bylo v B rezidentních o 12,3 a 14,3 MiB více. Nižší dočasná alokace auditu
tedy nezaručuje snížení rezidentní paměti později v témže procesu.

### Opakování při nižším souběhu

Kvůli rozptylu jsme zopakovali celé ABBA jen pro dvojici nejhlubších W52
vstupů, tentokrát dva souběžné procesy místo čtyř. Uvádíme zvlášť, bez
nahrazování původní série. Celkem je v JSON 20 čtveřic, tedy 80 samostatně
časovaných procesů, a 12 diagnostických běhů.

| Hráčů | Startup (s) | Do Adminu (s) | Nový runtime (s) | Checkpoint (s) | K-27 (s) | Restore (s) |
|---:|---:|---:|---:|---:|---:|---:|
| 72 | 3,97 → 2,74 | 18,71 → 17,01 | 3,85 → 2,42 | 0,686 → 0,573 | 0,991 → 0,980 | 6,81 → 5,09 (−25,2 %) |
| 160 | 5,60 → 3,69 | 22,89 → 20,06 | 5,69 → 3,63 | 1,154 → 1,048 | 2,161 → 2,200 | 12,56 → 9,08 (−27,7 %) |

V obou sériích se při obou velikostech zkrátil startup a otevření nového
runtime o více než 20 %. Na celé cestě do Adminu byla úspora 5,5 až 17,8 %.
Pro K-27 se žádný stabilní přínos neprokázal.

## Ověření a omezení

- Každá dvojice vychází z bajtově totožné kopie. Porovnáváme SHA-256 souboru,
  Run, větev, ID i celé kořeny zdrojové a cílové revize, otisk posloupnosti
  všech předků, všechny komponenty, summary, facts, checkpoint, tour, pořadí
  a nový Saved kořen po Restore a novém otevření. Předchozí řetězec zůstane
  dosažitelný beze změny. JSON ukládá shodnou identitu jednou na vstup.
- `test_recovery_career` na oddělených kopiích obnoví první i poslední uzávěrku,
  porovná původní cílové komponenty, fakta, žebříček, předchozí Finals a sourozence.
  Při o=166 je u prvního cíle skryto všech 60 zápasů Finals. U posledního se
  zachovalo 45 a skrylo 15. Neobjeví se budoucí žebříček, body, přijetí ani
  detail zápasu. Skutečné `resolve-live-entry` pro přijetí do Finals a Save
  po restartu vracejí stejnou identitu jako pokračování bez přerušení po Restore.
  V poli `restored` a `continued` následují ID, root, checkpoint, tour,
  ranking a facts. Testy kontrolují i zamítnutí cizího Runu a předka druhé větve,
  zastaralé review po zápisu jiného spojení a rollback při chybě mezi vložením
  revize a posunem ukazatele.
- Záměrně poškozené kopie s potvrzeným zápisem do manifestu, summary, dokladů,
  přechodů nebo událostí jsou odmítnuty. Malé testy navíc pokrývají změny
  pozice během čtení, rollback, duplicity, přechod mezi dávkami, obnovení stavu GC při chybě,
  UTF-8, zlib, xz, chybějící blob, záměnu hashe i mezistavu a přímé porovnání
  s otiskem celého dokumentu včetně duplicit a vícebajtových znaků.
- Úplný replay bez kotvy pro o=10 na A i B měl 39 revizí a 39 kroků po
  počáteční revizi. Na B v o=62 po obnově poslední uzávěrky a dalším Save
  prošlo od počátku 121 revizí a 120 kroků. Restore sám nemá simulační krok.
  U hlubších vstupů jsme ověřili identitu a historii výše popsanými kontrolami,
  úplný replay tam netvrdíme. V těchto řízených vstupech nebylo narození.
- Na obou 72členných vstupech o=62 a 166 byla shoda s kontrolou na A
  přesná pro oba cíle včetně Save po Restore. Kontrola obou cílů prošla
  rovněž na B pro 160 hráčů v o=166. Prošel i samostatný smoke s vypnutým
  C++ writerem. Lokálně prošla sada 130 cílených testů a po rozšíření
  samostatných 44 testů včetně 31 kontraktů obnovy. Sady se překrývají.
  Další tři HTTP testy pokryly Admin Restore, historii a větvení.
  Prošlo také 137 testů výběru Fast CI včetně negativní kontroly neznámého JSON. Výsledek vzdálených kontrol patří ke konkrétnímu SHA v Draft PR.
- Otevřené zůstává dlouhodobé chování při souběhu více klientů, studená
  disková cache, větší počet dávek s reálnou hustotou turnajů a skutečný
  referenční Run s 1 040 hráči. Především první zobrazení Adminu stále
  zpracovává uzavřené výměny. Další měření by mělo izolovat projekci
  `edition_inspection` na stejném HEAD a ověřit shodu celého odpovědního těla
  i selhání po poškození libovolného uzavřeného týdne. Každá další dávka
  uzavřených Finals znovu čte historii. Nevydáváme pozorovaný růst za důkaz
  složitosti. Samostatně zůstává akceptace 25 sezón FAX, delší konfigurace
  50 sezón a ATP 2000–2026. Beze změny formátu Saved, migrace, pravidel
  nebo veřejné distribuce.

## Reprodukce

Debian 13 x86-64, kvóta 4 CPU, 16 GiB, CPython 3.12.14, Pydantic 2.14.2,
pydantic-core 2.50.2, SQLAlchemy 2.1.6. Čerstvé prostředí s
`python -m pip install -r .github/requirements/fast-ci-linux.lock.txt`
a `python -m pip check`. A a B jsou absolutní cesty k checkoutům reference
a tohoto PR. D je nový neveřejný pracovní adresář mimo Git. Používejte
pouze nově vytvořené syntetické vstupy. Podle dostupných CPU upravte afinitu
stejně pro všechny kroky. V měření omezila afinita také počet čteček Adminu na jednu.

```bash
set -euo pipefail
export PYTHONHASHSEED=0 SQUASH_GEN2_CPP_CANONICAL=on SQUASH_GEN2_SLOT_WORKERS=1
export TMPDIR="$D"
for root in "$A" "$B"; do
  cd "$root"
  python tools/build_gen2_canonical.py
  python tools/build_gen2_canonical.py --check
  sha256sum src/beta_engine/experiment_gen2/_g2_canonical*.so
done
# Použít stejnou binárku v obou stromech.
cd "$A"
export PYTHONPATH="$A/src:$A"
python "$B/tools/make_gen2_entry_depth.py" "$D/pilot"
python "$B/tools/make_gen2_recovery_depth.py" "$D/career"
python "$B/tools/make_gen2_recovery_depth.py" "$D/wide" --players 160
mkdir "$D/results"

measure_recovery() {
  local other=$1 group=$2 root leg item core path
  shift 2
  for leg in A1 B1 B2 A2; do
    case "$leg" in A*) root="$A" ;; B*) root="$other" ;; esac
    cd "$root"
    export PYTHONPATH="$root/src:$root"
    pids=()
    for item in "$@"; do
      core=${item%%:*}
      path=${item#*:}
      taskset -c "$core" python "$B/tools/bench_gen2_recovery.py" "$D/$path.sqlite" \
        > "$D/results/$group$leg-${path##*/}" &
      pids+=("$!")
    done
    for pid in "${pids[@]}"; do wait "$pid"; done
  done
  for item in "$@"; do
    python "$B/tools/compare_gen2_recovery.py" "$D/results/$group"{A1,B1,B2,A2}"-${item##*/}"
  done
}

measure_recovery "$B" final 0:career/166 1:pilot/22 2:career/62 3:career/10
measure_recovery "$B" wide 0:wide/166 1:wide/114 2:wide/62 3:wide/10
measure_recovery "$B" extra 0:career/114 1:pilot/42
# Kontrolní série jen pro o=166, oba vstupy v každém kroku souběžně.
for leg in A1 B1 B2 A2; do
  case "$leg" in A*) root="$A" ;; B*) root="$B" ;; esac
  cd "$root"
  export PYTHONPATH="$root/src:$root"
  taskset -c 0 python "$B/tools/bench_gen2_recovery.py" "$D/career/166.sqlite" > "$D/results/repeat72$leg-166" &
  first=$!
  taskset -c 1 python "$B/tools/bench_gen2_recovery.py" "$D/wide/166.sqlite" > "$D/results/repeat160$leg-166" &
  second=$!
  wait "$first"
  wait "$second"
done
for count in 72 160; do
  python "$B/tools/compare_gen2_recovery.py" "$D/results/repeat$count"{A1,B1,B2,A2}-166
done
```

Mezikroky `gc` a `batch` lze přehrát stejnou funkcí s odpovídajícím
checkoutem místo prvního argumentu. `gc` používá vstupy skupiny `final`,
`batch` používá všechny čtyři hloubky `career`. Výchozí režim je časování.
Diagnostiku pouštějte odděleně na obou verzích, pro každý vstup v novém procesu.
Fyzický SHA-256 po vlastní regeneraci se může lišit podle SQLite. Pro daný pár
musí být totožný, včetně logické Saved identity.

```bash
for root in "$A" "$B"; do
  cd "$root"
  export PYTHONPATH="$root/src:$root"
  taskset -c 0 python "$B/tools/bench_gen2_recovery.py" "$D/career/10.sqlite" --mode profile --replay
  for window in career/62 career/166 pilot/22; do
    taskset -c 0 python "$B/tools/bench_gen2_recovery.py" "$D/$window.sqlite" --mode profile
  done
  for window in career/166 pilot/22; do
    taskset -c 0 python "$B/tools/bench_gen2_recovery.py" "$D/$window.sqlite" --mode alloc
  done
done
cd "$B"
export PYTHONPATH="$B/src:$B"
python -m tests.experiment_gen2.test_recovery_career "$D/career/62.sqlite" --replay
python -m tests.experiment_gen2.test_recovery_career "$D/career/166.sqlite"
python -m tests.experiment_gen2.test_recovery_career "$D/wide/166.sqlite"
for depth in 62 166; do
  (cd "$A" && PYTHONPATH="$A/src:$A" python "$B/tests/experiment_gen2/test_recovery_career.py" "$D/career/$depth.sqlite")
done
SQUASH_GEN2_CPP_CANONICAL=off python -m pytest -o addopts= -q tests/experiment_gen2/test_recovery_career.py
python -m pytest -o addopts= -q tests/tools/test_fast_ci_scope.py
python -m pytest -o addopts= -q tests/experiment_gen2/{test_recovery_history,test_batched_edition_history,test_replay_cache_retention}.py tests/api/test_l5_replay_cache_eviction.py
python -m pytest -o addopts= -q tests/experiment_gen2/{test_gen2_l5_corruption_matrix,test_gen2_l5_resilience,test_gen2_l5_resilience_phase2,test_grouped_finals_match_history,test_l5_streaming_decode,test_native_finals_admission,test_native_finals_draw,test_native_finals_reservation,test_gen2_native_encoding}.py tests/infrastructure/{test_gen2_history_directory,test_native_long_run_read_proofs}.py
python -m pytest -o addopts= -q tests/api/{test_gen2_admin_restore,test_gen2_history_restore,test_gen2_fork_history}.py
```
