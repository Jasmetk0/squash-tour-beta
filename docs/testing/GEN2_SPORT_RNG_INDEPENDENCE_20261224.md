# Stejný seed, stejná kariéra: příčina závislosti na verzi Pythonu a návrh opravy

Stav k 24. 12. 2026, strom `a15006683` (Draft PR #2412). Tento dokument nic v kódu nemění.

## Zadání

Radim 24. 12. 2026 rozhodl:

- Stejný seed při stejných sportovních pravidlech a vstupních podmínkách má vytvořit stejnou kariéru
  nezávisle na verzi Pythonu a operačním systému.
- Změna přijde až po stabilizaci a integraci #2412, jako samostatný verzovaný RNG kontrakt.
- Verze Pythonu se dál eviduje kvůli diagnostice, ale nesmí ovlivnit sportovní náhodu nových kariér.
- Existující nativní kariéry Gen II si zachovají determinismus, Replay, Restore a Fork.

## Shrnutí

1. **Závislost na Pythonu má jen starší týdenní vývoj hráčů `checkpoint.v1`.** Nové kariéry standardně používají
   `logical-week.v2` a u nich je sport celé první sezóny v Pythonu 3.12.3 a 3.12.10 stejný (otisk `5211af9f`). Moje první zpráva
   v #2412 to tvrdila o všech nových kariérách. To bylo příliš široké a tady to opravuji.
2. **I ve výchozím režimu ale sport mění technická identita kariéry.** Stejný seed s jiným názvem kariéry dá jiný
   výsledek hned od založení. Stejně působí i formát uložení přihlášek, který se sportem nemá nic společného.
3. **Mezi operačními systémy zatím není známý rozdíl, ale není ani zaručená shoda.** Část modelu používá
   matematické funkce, jejichž poslední bity smí každý systém počítat jinak.

Nový kontrakt má proto oddělit sportovní náhodu od technické identity celé, nejen od verze Pythonu.

## Přesná příčina u `checkpoint.v1`

Cesta od textu verze k vývoji hráče:

| Krok | Místo v `src/beta_engine` |
|---|---|
| 1. `platform.python_version()` se uloží do náhledu výchozí populace | `application/run_calendar_initial_pool_preview_service.py`, `preview_snapshot` |
| 2. Otisk náhledu `preview_fingerprint` zahrnuje celý náhled, tedy i verzi | tamtéž, `RunCalendarInitialPoolPreview` |
| 3. Otisk přejde do výchozího světa (`source_fingerprint`, `bootstrap_fingerprint`) | `application/calendar_initial_world.py`, `build_calendar_initial_population` |
| 4. Otisk světa přejde do sportovního kořene a do otisku checkpointu | `experiment_gen2/native_creation.py`, `NativeSportingRoot` |
| 5. Každé losování změny atributu začíná textem `policy_id`, `checkpoint.fingerprint`, seed | `domain/players/calendar_sporting_week.py`, `develop_and_recover` |

Krok 5 je vlastní chyba návrhu: otisk celé uložené kariéry slouží jako materiál pro náhodu. Do losu se tak dostane
cokoli technického, co se do kariéry uloží. Verze Pythonu je jen jeden případ.

`logical-week.v2` losuje z verze kontraktu, logické polohy týdne, pravidel vývoje, seedu, hráče a atributu. Otisk
checkpointu nepoužívá, a proto se ho verze Pythonu netýká.

Stejný kód obsahuje i #2388 (`f932444ad`), nejde o regresi společného kandidáta.

## Co ještě vstupuje do náhody ve výchozím režimu

`run_id` je otisk názvu kariéry, kalendáře, World, balíčku turnajů a celého zadání včetně `weekly_rng`
a `entry_result_format` (`native_creation._identities`). Do sportu vstupuje na těchto místech:

| Losování | Obsahuje | Místo |
|---|---|---|
| Kdo je profesionálem už na startu | `run_id` | `turn_pro_model.initial_turn_pro_draw` |
| Týdenní přechod mezi profesionály | `run_id`, `branch_id` | `turn_pro_model.turn_pro_draw` |
| Jak hráč vnímá vlastní sílu | `run_id` | `turn_pro_perception._normal` |
| Rozhodnutí o pořadí hráčů bez bodů | `run_id`, u pozdějších profesionálů i `branch_id` | `turn_pro.*_tie_break_token` |

Losy turnajů, seedy zápasů ani přihlášky v procházených cestách FAX kariéry `run_id` nepoužívají.

## Měření

1 040 hráčů, seed 2030001, kombinace C, jeden stroj, Linux x64. Porovnává se sportovní zápis každého příkazu
z `tools/measure_gen2_integration.py` (`_sport`, otisky v něm jsou zakryté). U změněného názvu se zakrývají i samotná
ID kariéry.

| Porovnání | Rozsah | Shodné příkazy |
|---|---|---:|
| `checkpoint.v1`: 3.12.3 proti 3.12.10 | S0 a prvních 5 týdnů S1 | 36 ze 109 |
| `checkpoint.v1`: 3.12.10 s podvrženým textem „3.12.3“ proti skutečnému 3.12.3 | totéž | 109 ze 109 |
| `checkpoint.v1`: 3.12.3 s podvrženým textem „3.12.10“ proti skutečnému 3.12.10 | totéž | 107 ze 107 |
| `logical-week.v2`: 3.12.3 proti 3.12.10 | S0 a celá S1, 5 258 zápasů | 634 ze 634 |
| `logical-week.v2`: 3.11.15 proti 3.12.3 | S0 a prvních 5 týdnů S1 | 115 ze 115 |
| `logical-week.v2`: stejný seed, formát přihlášek v2 místo v1 | prvních 12 týdnů S0 | 0 z 12 |
| `logical-week.v2`: stejný seed, jiný název kariéry | S0 a prvních 5 týdnů S1 | 1 ze 115 |
| jiný název, ale čtyři losování z tabulky výše dostala původní ID | S0 a prvních 5 týdnů S1 | 115 ze 115 |

Poslední řádek je kontrola úplnosti: v měřeném úseku vysvětlují rozdíl mezi názvy právě ta čtyři losování.

**Replay v jiné verzi Pythonu.** Kariéry založené v 3.12.3 přehrál úplný Replay bez audit anchoru v 3.12.10:
`checkpoint.v1` 12 z 12 kroků, `logical-week.v2` 115 z 115 kroků. Nativní Replay začíná uloženým kořenem a výchozí populaci
znovu negeneruje. Omezení z mého prvního komentáře, že kariéra potřebuje původní verzi, platí jen pro starší přípravu
FAX v `fax_setup_population.build_initial_population`, ne pro nativní založení.

**Operační systémy.** Vlastní nové měření nemám. Dřívější běh do W14 (1 493 zápasů) měl stejný sport na Windows,
Linuxu x64 a ARM ([záznam kandidáta](../coordination/GEN2_INTEGRATION_CANDIDATE_2026_12_23.md)). Celá sezóna mezi
systémy porovnaná není.

## Kde může vzniknout rozdíl mezi systémy

- `turn_pro_model.py` a `turn_pro_perception.py` volají `exp`, `log`, `log1p`, `expm1` a `cos`,
  `domain/matches/stamina.py` a `match_engine.py` počítají mocniny `** 2.2` a `** 0.7`. Tyto funkce dodává systémová
  knihovna a poslední bit výsledku není mezi systémy zaručený. Los na hraně prahu by pak mohl dopadnout jinak.
- Python zaručuje mezi verzemi stejnou posloupnost jen u `random()`. Ostatní algoritmy modulu `random` se podle
  [dokumentace](https://docs.python.org/3/library/random.html#notes-on-reproducibility) smí měnit. Engine používá
  také `randint`, `uniform`, `choice` a `shuffle` (`core/rng.py`).

Jde o riziko z kódu, ne o pozorovanou chybu.

## Návrh: verzovaný kontrakt sportovní náhody

Pracovní název `sport-rng.v3`. Je to návrh ke schválení, nic z něj není napsané.

1. **Jeden sportovní klíč.** Nová kariéra uloží pole `sport_rng: "sport-rng.v3"`. Klíč je otisk verze kontraktu
   a seedu. Každé losování k němu přidá jen druh losu a logické údaje: hráče, týden, turnaj, zápas, atribut.
2. **Zakázané vstupy.** Do losu nesmí `run_id`, `branch_id`, ID revize nebo příkazu, otisk checkpointu, světa či
   náhledu, verze softwaru, formát uložení, název ani popisky. Čtyři losování z tabulky přejdou na sportovní klíč.
   `logical-week.v2` svou logiku zachová, jen dostane nový klíč.
3. **Verze Pythonu jako diagnostika.** Nový kontrakt ji z `preview_fingerprint` vyřadí a uloží čitelně vedle původu
   kariéry spolu se systémem a verzemi knihoven. Dnes je u nativní kariéry jen uvnitř otisku a zpětně ji přečíst nejde.
4. **Vlastní převod náhodných čísel.** Základ zůstane `random()`, které Python zaručuje. `randint`, `uniform`, `choice`
   a `shuffle` budou mít vlastní pevně popsaný algoritmus, stejný v Pythonu i v C++.
5. **Vlastní matematické funkce.** `exp`, `log`, `cos` a mocniny ve sportovním modelu nahradí jedna implementace jen
   ze sčítání, odčítání, násobení, dělení a odmocniny, které norma IEEE 754 určuje přesně. V C++ musí mít zakázané
   slučování operací (FMA). Pouhé zaokrouhlení výsledku nestačí, protože hrana zaokrouhlení zůstane citlivá.
   Tento krok je nejdražší a může zpomalit zápasy, proto má mít vlastní měření.
6. **Existující kariéry.** Chybějící pole znamená přesně dnešní chování. Restore a Fork verzi zdědí. Nic se nepřevádí
   a uložená data se nepřepisují. Neznámou verzi engine odmítne.
7. **Zapnutí.** Nejdřív volitelně, po akceptaci jako výchozí pro nové kariéry se souhlasem Radima.

Body 1 až 3 odstraní známé příčiny. Body 4 a 5 dávají záruku mezi systémy. Doporučuji je jako dva PR, ale vydat je pod
jednou verzí kontraktu, aby se sport nových kariér neměnil dvakrát.

## Akceptace

- Stejný sport celé FAX sezóny v Pythonu 3.11 a 3.12 na Windows, Linuxu x64 a ARM.
- Stejný sport při jiném názvu kariéry, v1 i v2 přihláškách, jiných ID příkazů a delším kalendáři.
- Test, který každému losování zkontroluje materiál a odmítne zakázaný vstup.
- Uložené vzorové kariéry `checkpoint.v1` a `logical-week.v2` projdou Replay, Restore a Fork beze změny otisků.
- Shoda Pythonu a C++ na krajních hodnotách nových funkcí a párové měření rychlosti celé sezóny.

## K rozhodnutí až při návrhu

- **Fork beze změny:** týdenní přechod mezi profesionály dnes losuje podle větve, takže nová větev může pokračovat
  jinak než původní. Má se neupravený Fork vyvíjet stejně? Doporučuji ano a jiný průběh nabídnout výslovnou volbou
  nového seedu. Mění to dnešní chování, proto rozhoduje Radim.
- **Změna pravidel:** podle návrhu změněné pravidlo nezmění náhodná čísla, jen to, co z nich vyjde. Porovnání dvou
  verzí pravidel pak ukáže jejich skutečný vliv.

## Neověřeno

Celá sezóna mezi operačními systémy, cesty mimo FAX kariéru a cena vlastních matematických funkcí.
