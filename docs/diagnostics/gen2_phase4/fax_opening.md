# Nový FAX v5 · přechod do W2 s plánem Finals

[Založení varianty](fax_finals_bootstrap.md) zůstává reprodukovatelné samostatně. Tento test začíná znovu čistou přípravou světa a kalendáře. Přebírá přesný kalendář s otiskem `8e34ba0142a04cae97f702fab5d3da8dd0ffa1cbd092094bba153672678fbb51` a vlastními identitami Runu a Branch. Pokračování se vztahuje k této nové větvi. Nepřepisuje v5 s běžnou 080 ani starší v4.

## Zkouška

- Příprava probíhá přes HTTP s izolovanými balíčky a SQLite. Registrace skutečných přihlášek probíhá před W1. Před validací musí být pokus o los odmítnut a předchozí SQLite musí zůstat nezměněná.
- Každé ze sedmi oken YW30–36 má vlastní Preview, validace a výslovný Save. Po ověření čistého stavu následují losy a samostatný Save zdravotního stavu.
- Při W1 se kontroluje otevření na důvěryhodných datech, společné přihlášky, autorita nasazení a publicita. Před uložením nesmí Viewer prozradit ani počáteční oznámení. Až po Save je vidět 012.
- Po restartu se ověřuje původní příkaz W1 a jeho neopakovatelnost s novým ID. Společný rozpis zajišťuje souběžnost zápasů. Oba výsledky se potvrzují samostatně a přechod do W2 má vlastní Save.
- Nový proces kontroluje hráče, aktuální zdraví, formu, únavu, všechna utkání, výměny, výsledky a přiřazení bodů. Ověřují se skutečné podklady Official i další chystané operace W2. Náhledy pro Viewer nesmí publikovat Finals dříve, než nastane jejich veřejné oznámení.

## Výsledky

[Průchod 49243113552 / 151494239338](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49243113552/job/151494239338) prošel na kódu `587c523e0b81d835c7e26cffbfeee4526cd1101b`. [Archiv dokladů 16731088831](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49243113552/artifacts/16731088831) a [workflow](https://github.com/Jasmetk0/squash-tour-beta/blob/587c523e0b81d835c7e26cffbfeee4526cd1101b/.github/workflows/phase4-fax-opening.yml) doplňují trvalé souhrny.

- Prošlo 16 testů kalendáře. Z 1 000 hráčů vstoupilo do sezony 882 profesionálů. V sedmi oknech se uložilo 579, 412, 598, 689, 562, 582 a 705 validací, celkem 4 127.
- Následují oddělené revize losu, zdraví, otevřené W1 a společných přihlášek. W1 zpracovala 126 kvalifikačních žádostí 008, uzavření 009/010 se 430 a 159 přihláškami, 427 přihlášek na 011 a oznámení 012.
- Po restartu bylo ve W2 na řadě oznámení 013/014, Main 012, uzávěrka 011 a kvalifikace 009/010. Právě zde zkouška skončila. Ve veřejných odpovědích za W1 a W2 se nedostala ven identita dosud neoznámených Finals.

| Stav po čerstvém restartu W2 | Nový Run s plánem Finals | Starší archivní v5 |
| --- | --- | --- |
| Saved | `saved-revision-af74598161e34b58a04c4ec9824b05bd` | `saved-revision-c8f3b91f9cb349dabdc28d3f1a8b0a89` |
| Zápasy 001 + 002 | 35 + 51 | 35 + 51 |
| Body 001 + 002 | 6 270 + 13 212 | 6 410 + 13 203 |
| Příspěvky a součet | 88 za 19 482 | 88 za 19 613 |
| První nativní Admin GET | 98,0 s | 99,7 s |

Obě nativní odpovědi se vešly do limitu 120 s. Měření na dvou rozdílných historiích nevypovídá o rychlosti Gen II. Zápasy a body byly ověřeny proti příslušnému vlastnímu zdroji. Oddělená větev pro společný Main-only los má [vlastní zkoušky a hranice](https://github.com/Jasmetk0/squash-tour-beta/blob/a2abfb0bbedbfb3535e5d5b3dffc7c92534d8d6a/docs/diagnostics/gen2_phase4/fax_main_only.md).

## Meze důkazu

Jedná se o standardní nativní HTTP/SQLite před migrací do Gen II. FAX v5 je označení schváleného úvodního scénáře. Uložený plán Finals není skutečné oznámení ve W60, zmrazený Race ani získaný los. Nové W2 s vlastním Runem nelze porovnávat s původním Runem jako dvojici benchmarků na shodných vstupech.

Zdroj původního W2 je archiv 16627639243. Odpovídá člen `test_eleven_notice_slot_and_li0/pair.db` se SHA-256 `da7f46973544fa257e1fcbc4b4fa5207c1669ddcccce30053cae6bc225e6ba1c`. Program ověřuje archiv, jednotlivý člen, Saved identitu, vstupní otisky a chování po restartu na oddělené kopii. U původního W2 zůstává závěrečná edice Platinum s 24 místy v kvalifikaci.

## Reprodukce

Spustit příkazy z kořene uvedené verze s uzamčenými závislostmi z příslušného workflow. Každý krok má vlastní proces a používá stejnou soukromou složku. Pro nezávislou zkoušku původního W2 ověřit dřívější vstup postupem ve workflow a použít poslední volitelný krok `original`.

```sh
export PYTHONPATH=src:. PYTHONHASHSEED=0 BETA_ENGINE_MATCH_WORKERS=0
work=$(mktemp -d)
for stage in create restart history check
do
  python -u tools/phase4_fax_bootstrap.py "$stage" "$work/new-run" || exit 1
done
for stage in validate draw native joint play verify
do
  python -u tools/phase4_fax_play.py "$stage" "$work/new-run" || exit 1
done
```

[Záznam kroků](fax_opening.json) uvádí verze, vstupy, počty a stav vydání. V repozitáři jsou jen souhrny, bez nového souboru SQLite nebo výpisu hráčů. Obnovení stejné nové větve vyžaduje samostatně uchovanou databázi z uvedeného průchodu. Nový průchod vytvoří nové identity.

Interní zkouška bez nových závislostí nebo externích dat. Vydání produktu i merge zůstávají na vlastníkovi.
