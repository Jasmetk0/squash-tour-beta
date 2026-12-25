# Úspornější uložení velkých textů po sloupcích (24. 12. 2026)

**Stav:** experiment, výchozí stav vypnuto (`SQUASH_GEN2_COLUMN_BODIES=1` zapíná zápis). Nic v tomto PR nemění sport, RNG,
texty záznamů, jejich otisky, kořeny ani hlavičky. Není to nový formát zápasové historie, jen jiný obal téhož textu na disku.

## Proč

Po dvou FAX sezónách (1 040 hráčů, 152 turnajů) tvoří zápasové sloty asi 70 % databáze. Každý slot je kanonický JSON s mnoha
stejnými objekty za sebou. zlib vidí jen 32 KiB zpět, takže opakované názvy polí, otisky a seznamy hráčů ukládá stále znovu.

## Co se mění

Tělo s hlavičkou `G2C1` drží tentýž text rozložený po polích: hodnoty jednoho pole stojí vedle sebe, názvy polí jsou jednou,
objekt nebo seznam od 48 bajtů, který se v textu opakuje, je odkaz a každý SHA-256 je jednou jako 32 bajtů. Výsledek komprimuje
zlib jako dosud. Žádná hodnota se nepřevádí, čísla si drží své znaky. Přesný popis je v `column_body.py`.

- **Integrita:** zapisovač výsledek hned znovu rozloží a porovná s původním textem, jinak uloží zlib. Každé čtení dál ověřuje
  SHA-256 celého textu. Model důvěry se nemění.
- **Čtení bez přeloženého modulu:** úplný dekodér je i v Pythonu (asi 44 MB textu za sekundu). Zápis bez modulu zůstává zlib.
- **Nevratnost:** engine starší než tato změna takto uloženou kariéru neotevře a ohlásí nečitelný blob. Zpětný převod není.
- **Existující kariéra** se dá převést nástrojem `tools/compact_gen2_history.py KARIÉRA.sqlite --columns --vacuum`.

## Naměřeno

Skutečná kariéra po dvou celých FAX sezónách, stejná databáze, stejný stroj (4 jádra), společný profil přepínačů:

| | dnes (zlib) | po sloupcích |
|---|---:|---:|
| Databáze | 1 562 MiB | 770 MiB (−51 %) |
| Převod nástrojem (3 vlákna) | – | 136 s |

Otevření, audit a Restore v novém procesu, pořadí zlib, sloupce, sloupce, zlib:

| | zlib 1. / 2. | sloupce 1. / 2. |
|---|---:|---:|
| Studené otevření | 90,3 / 89,2 s | 85,7 / 86,5 s |
| Audit posledního stavu | 20,5 / 19,6 s | 16,0 / 16,6 s |
| Restore | 27,3 / 27,3 s | 24,6 / 25,2 s |
| CPU celkem | 184,9 / 181,1 s | 162,4 / 165,4 s |
| Špička paměti | 1 927 / 1 879 MiB | 1 884 / 1 871 MiB |

Kořeny HEAD i obnovené revize jsou ve všech čtyřech bězích stejné.

Vzorek šesti velkých slotů (82 MB textu), jedno vlákno: zápis 890 ms proti 829 ms (rozložení se zpětnou kontrolou 424 ms, zlib
466 ms), čtení 108 ms proti 165 ms bez SHA-256, které stojí v obou případech stejně.

### Dvě celé simulované sezóny

[Běh 51666044433](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51666044433), v každé úloze oba způsoby na stejném stroji, 5 258 zápasů
za sezónu, společný profil přepínačů:

| | sloupce první: sloupce / zlib | zlib první: sloupce / zlib |
|---|---:|---:|
| Sezóna 1 | 731 / 702 s | 734 / 726 s |
| Sezóna 2 | 760 / 740 s | 760 / 771 s |
| Z toho Save, sezóna 1 a 2 | 79, 85 / 62, 67 s | 78, 83 / 60, 65 s |
| CPU hlavního procesu, sezóna 1 a 2 | 663, 692 / 677, 715 s | 667, 692 / 703, 749 s |
| Špička stromu procesů | 4 385 / 4 397 MiB | 4 367 / 4 385 MiB |
| Databáze po 2 sezónách | 769 / 1 562 MiB | 769 / 1 562 MiB |
| Studené otevření | 97,4 / 100,5 s | 98,1 / 103,0 s |
| Audit | 17,5 / 21,3 s | 17,7 / 21,6 s |
| Restore | 27,9 / 30,6 s | 28,2 / 31,5 s |

- Kořeny a žebříčky jsou v obou pořadích stejné. Po Restore dohraná část má stejné žebříčky a populaci.
- **Úplný Replay** kariéry uložené po sloupcích prošel bez přepínačů a bez audit anchoru: 1 201 shodných revizí, 5 202 s, špička
  jednoho procesu 6 486 MiB.
- **Cena:** Save je o 17 až 18 s za sezónu pomalejší, protože se text rozkládá a hned zpětně ověřuje. Celá sezóna vyšla o −1,3 až +4,1 %
  jinak, za obě pořadí dohromady +1,6 %. Stejné běhy se mezi sebou liší až o 4 %, takže přesněji to z tohoto měření říct nejde.
- Předem stanovené kritérium pro zařazení do výkonnostního profilu (každá sezóna do 4 %) **těsně nevyšlo**: jedna ze čtyř sezón má +4,1 %.
  Proto přepínač do společného profilu nenavrhuji. Dává smysl jako samostatná volba pro dlouhé kariéry, kde rozhoduje disk.
- Dřívější běh 51659367271 jako měření sloupců neplatí, přepínač se v něm omylem nezapnul. Ukazuje jen běžný rozptyl.

## Srovnání s `DENSE_ARCHIVE` (xz)

Stejná kariéra měla s xz 932 MiB po převodu za 11 až 15 minut a otevírání i Restore zpomalila. Uložení po sloupcích je menší
a čtení nezpomaluje. Jsou-li zapnuté oba přepínače, přednost mají sloupce.

## Ověřeno

- `tests/experiment_gen2/test_column_body.py`: tisíce náhodných textů tam a zpět oběma dekodéry, poškozená těla, nepravdivé velikosti,
  málo paměti, provoz bez modulu, skutečná kariéra se Save, Restore a úplným Replay se stejnými kořeny a bez modulu, převod nástrojem.
- Nezávislá revize s ASan a UBSan (asi 470 tisíc vstupů do zapisovače a stejně do dekodéru) nenašla chybu dat ani přístup mimo
  paměť. Našla sedm menších věcí, všechny jsou vyřešené: počty v poškozené hlavičce si už nemohou vyžádat paměť, nedostatek paměti při
  rozložení nezruší Save, testy běží i na Windows a ARM a nevratnost je napsaná v nástroji. Po opravě proběhl fuzz znovu (128 tisíc
  vstupů každým směrem) bez nálezu.

## Omezení

- Texty blízko 2 GiB nebyly zkoušené.
- Zbytek velikosti jsou skoro jen náhodné číslice (hody, semena, únava), bez ztráty už se výrazně nezmenší. Další úspora by
  vyžadovala neopakovat seznam 1 040 hráčů v každém slotu, tedy nový formát historie, a ten zatím není schválený.
