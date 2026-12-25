# Párový benchmark verzí enginu

Nástroj `tools/paired_engine_bench` spustí dvě nebo více verzí Squash Enginu na
stejném počítači, se stejným světem a stejnými příkazy. Poměr časů vypíše jen
tehdy, když všechny verze odehrály prokazatelně stejnou sezonu.

Naměřené výsledky a historický přehled jsou v
[ENGINE_PERFORMANCE_HISTORY_2026_12.md](ENGINE_PERFORMANCE_HISTORY_2026_12.md).

## Rychlé spuštění

Potřebujete Python 3.12.10 a závislosti ze zámku pro daný systém, například
`.github/requirements/windows-preview-win-amd64.lock.txt`. Nic dalšího nástroj
nepotřebuje. Příkaz se spouští z kořene repozitáře:

```powershell
python -m tools.paired_engine_bench --version A=gen1@c1d3b8964c51805f86569b0d953caab271f3f8a7 --version B=gen2@fa4cd02dc5227768f75b3d12d3501a40ded30a68 --players 32 --born 16 --until-week 4 --order ABBA --work C:\bench\work --out C:\bench\out --name male
```

| Volba | Význam |
|---|---|
| `--version A=gen1@SHA` | Verze a generace. `gen1+http` nebo `gen2+http` měří přes skutečný HTTP server. |
| `--setting B:NÁZEV=1` | Nastavení prostředí jen pro jednu verzi. V reportu je vždy vidět. |
| `--order ABBA` | Pořadí průchodů. Pro tři verze `ABCCBA`, pro čtyři `ABCDDCBA`. |
| `--until-week` | Poslední odehraný týden, 3 až 51. |
| `--soft-seconds` | Po tomto čase průchod skončí na nejbližším Save. |
| `--hard-seconds` | Po tomto čase se průchod ukončí násilně a počítá se jako timeout. |
| `--memory-reserve-mib` | Průchod skončí na Save, když systému dojde volná paměť. |
| `--resume` | Použije hotové a ověřené průchody z předchozího spuštění. |

Výstupem je `<name>.json` pro stroje a `<name>.md` pro lidi. První stisk Ctrl+C
zastaví měření na nejbližším Save.

## Co se měří

Zátěž je první sezona historického giant benchmarku v profilu `compatible`:
60 turnajů v hlavní soutěži pro 4 nebo 8 hráčů, bez kvalifikace a bez Finals.
Kalendář je v nástroji přepsaný bez závislosti na enginu. Před každou stavbou
světa se porovná s původním souborem z `51dbde89`, jehož obsah hlídá SHA-256.

Postup jednoho měření:

1. **Export.** Každá verze se rozbalí z `git archive` do vlastní složky.
   Otisk složky se kontroluje před měřením i po něm.
2. **Společný svět.** Historický engine založí hráče, uloží prospekty a přejde
   do S0W3. Od S0W3 obě generace čtou stejný formát uloženého stavu.
3. **Převod pro Gen II.** Vlastní migrace Gen II převede tentýž uložený svět.
4. **Průchody.** Každý průchod běží v novém procesu nad novou kopií databáze.
   Průchody běží po sobě. Před každým a po každém se změří rychlost počítače.
5. **Ověření.** Další nový proces databázi znovu otevře a porovná konečný stav.
   U prvního průchodu každé verze zkontroluje i uloženou historii.

Klient dělá to, co Admin: `Preview → Execute → Inspect` a potom
`Save → Inspect`. Volá přímo produkční funkce za HTTP adresami, takže se HTTP
do výsledku nepočítá. Režim `+http` měří totéž přes server a slouží ke zjištění
ceny HTTP.

| Položka reportu | Obsah |
|---|---|
| Preview + Execute + Save | Hlavní údaj o výkonu enginu. |
| Inspect | Čtení stavu pro obrazovku Adminu. Uvádí se zvlášť. |
| Engine CPU | Procesorový čas stejných operací. |
| Peak RSS | Nejvyšší paměť procesu včetně načtení knihoven. |
| Database growth | Růst databáze po uzavření a sloučení WAL. |
| Bytes written | Všechny zápisy procesu na disk. |
| First open, Cold reopen | Otevření databáze v novém procesu. Do výkonu se nepočítají. |

Export, stavba světa, migrace, start Pythonu a režie nástroje jsou vždy mimo
hlavní údaj.

## Kdy jsou výsledky srovnatelné

Po každém Save se mezi průchody porovnává otisk celého sportovního stavu,
otisk potvrzených výsledků příkazů a pořadí uložených revizí. Po každém týdnu
se porovnávají i umístění, body, počty zápasů a výměn, žebříčky a vývoj hráčů.

| Verdikt | Význam |
|---|---|
| `comparable` | Všechny průchody doběhly, shodují se a prošly ověřením. |
| `comparable_prefix` | Některý průchod skončil dřív. Porovnává se jen společný uložený úsek. |
| `not_comparable` | Něco se liší nebo chybí důkaz. Report uvede důvod a poměr nevypíše. |

Každý poměr má navíc sílu důkazu:

- **Proven:** nejméně dva průchody každé verze, jejich rozsahy se nepřekrývají
  a rozdíl přesahuje 1 %. U časů musí být rozdíl navíc větší než dvojnásobek kolísání procesoru.
- **Indicative:** cokoli slabšího.

### Proč nástroj určuje názvy uložených revizí

Týdenní vývoj hráčů odvozuje náhodu z otisku checkpointu. V tomto otisku je
i ID uložené revize, které produkční engine losuje. Dva běhy se stejným seedem
se proto ve vývoji hráčů mírně liší. Nástroj dává oběma generacím stejnou řadu
ID, takže se dá porovnat úplně celý stav. Sportovní pravidla se tím nemění.

Otisk Tour stavu se mezi generacemi liší záměrně. Kontroluje se proto jen mezi
průchody stejné verze.

## Rozdíl mezi historickým a dnešním hodinovým testem

Tyto dvě zátěže nejsou totéž. Podíl jejich časů neříká nic o zrychlení enginu.

| | Historický giant, Gen I | Hodinový FAX test, Gen II |
|---|---|---|
| Engine | `c1d3b896` a další verze z listopadu | `baa65ef2`, nezačleněná integrační větev |
| Hráči | 1 000 syntetických, 80 narozených za sezonu | 1 040 z referenčního FAX světa |
| Kalendář | 52 týdnů, 60 turnajů | 61 týdnů, 76 turnajů |
| Formát turnaje | Hlavní soutěž pro 4 nebo 8 hráčů | Kvalifikace, hlavní soutěž a Finals se skupinami |
| Formát zápasu | Výchozí nastavení světa, v měření asi 43 výměn na zápas | Hlavně na tři vítězné sady |
| Přihlášky | Skript vybere hráče předem | Hráči se hlásí sami podle portfolia |
| První zápasy | Týden 4 první sezony | Až druhá sezona, první je přípravná |
| Zápasy v sezoně | 272 | 5 258 |
| Uložené revize | Saved v2, po každém kroku | L5, po každém týdnu a slotu |
| Start | Gen I přes Admin | Nativní založení v Gen II bez Gen I |
| Přístup | Skutečné HTTP a jeho 120s timeout | Přímé volání v procesu |
| Zapisovač | Python | Volitelný zapisovač v C++ |
| Co se měří | Bloky plán, hra a přechod včetně Save | Preview, Execute a Save každého příkazu |
| Počítače | Hostované runnery, tři systémy | Čtyři linuxové runnery |

Společná reference proto používá historický kalendář, který umí obě generace.
Opačný směr není možný: Gen I nemá kvalifikaci v editions v2, portfolio
přihlášek ani Finals v rozsahu FAX.

## Omezení

- Měří se první sezona od S0W3. Založení světa a první dva týdny zůstávají mimo,
  protože starší formát checkpointu Gen II nepřevezme.
- Zátěž nemá kvalifikaci, Finals, Restore, fork ani přechod sezony.
- Na počítači bez překladače C++ běží Gen II s výchozím zapisovačem v Pythonu.
- Kontrola historie se mezi generacemi liší. Gen II přehraje celou historii od
  migrace, Gen I ověří podepsanou linii uložených revizí.
- Výsledek platí pro daný počítač, počet hráčů a úsek sezony. Delší historie
  může poměr změnit, protože Gen I s historií zpomaluje.

## Historická data

Artefakty listopadových běhů už vypršely. Logy úloh jsou zatím dostupné
a obsahují stejná telemetrická data:

```powershell
python -m tools.paired_engine_bench.history SLOZKA_S_LOGY --out historie.json
```

Do výstupu jdou jen součty a časy. Jména ani ID hráčů se neukládají. Volba
`--same-engine` spočítá rozptyl běhů, které měly stejný engine a lišily se jen
počítačem.
