# CP-056: skutečná kliknutí v prohlížeči, celá sada testů s oběma volbami

1. 1. 2027, Linux, 4 jádra. Kariéra FAX ve 2. sezoně (S2 W18, první akce je přechod na W19), sestavený Admin, skutečný server a Chromium.

## Jak se měřilo

`tools/gen2_phase2/browser_play.py STROM KOPIE RUN BRANCH --steps 12` spustí spravovanou aplikaci nad kopií kariéry a
kliká jako uživatel: 1 s pauza, kontrola příkazu, 2 s čtení, provedení, hned uložení. Čas běží uvnitř stránky od
kliknutí do překreslení, obsahuje tedy i přenos, kontrolu odpovědi a React. `SHOWN=prefix` uloží text stránky po každém
kroku.

## Čekání na stejných 12 akcí

Pořadí běhů: `buuk` bez profilu, `buuk` `fast`, sestava s volbami, sestava, sestava, sestava s volbami, `buuk` `fast`.
Nic jiného neběželo. `buuk` bez profilu je jeden běh, ostatní dva.

| | otevření | kontrola | provedení | uložení | 12 akcí celkem |
|---|---:|---:|---:|---:|---:|
| `buuk` bez profilu (dnešní výchozí stav) | 161 s | 14,9 s | 107,4 s | 16,6 s | **139,0 s** |
| `buuk`, `SQUASH_GEN2_PROFILE=fast` | 49 / 53 s | 6,5 / 7,0 s | 11,9 / 12,5 s | 7,4 / 7,7 s | **25,7 / 27,2 s** |
| sestava I1 + CP-032 až CP-052, `fast` | 48 / 49 s | 5,4 / 5,5 s | 6,5 / 6,6 s | 3,9 / 4,0 s | **15,8 / 16,0 s** |
| totéž + `HELD_WEEKS` + `PREVIEW_AHEAD` | 16 / 16 s | 2,6 / 2,5 s | 3,4 / 3,3 s | 3,0 / 2,9 s | **9,0 / 8,8 s** |

Největší jednotlivé čekání: 57,8 s (první přechod týdne v `buuk` bez profilu), s `fast` 3,6 až 3,9 s, sestava 2,9 s,
s volbami 1,9 s. Ve všech případech jde o první akci po otevření.
Z těch 1,9 s je asi 1,3 s fronta (odhad, na serveru bez stránky trvá první kontrola 0,57 s): stránka si hned po otevření sama vyžádá dokončený turnaj a první kliknutí čeká za ním.
Kdo si kariéru chvíli prohlíží, tuto část nepocítí.

Prohlížeč sám přidá ke kliknutí asi 0,1 s. Čekání dělá server, další práce na něm má tedy smysl i pro uživatele.

Text stránky je mezi `buuk` s `fast` a sestavou s volbami stejný ve všech 12 krocích. Bez profilu je po prvním kroku
stejný také, jen mu chybí seznam dokončených turnajů, které profil načítá až po otevření.

## Nalezená chyba volby PREVIEW_AHEAD

Po provedení příkazu začal Admin 50 ms po stránce chystat náhled dalšího kola nad neuloženou verzí. Uložení ale posune
uloženou revizi, takže se příprava zahodila, a kliknutí na Uložit na ni mezitím čekalo. Dřívější měření ukládala bez
mezery, proto to neukázala. Vedle běžící sady testů trvalo samotné uložení na serveru 1,96 a 1,44 s, po opravě 0,63
a 0,88 s.

Oprava: nad neuloženou verzí se připravuje, jen když uživatel naposledy pokračoval bez uložení. Každé uložení tuto
domněnku vrátí. Uložení navíc zruší rozdělanou přípravu. Test: nic se nespočítá mezi provedením a uložením.

## Celá sada testů

439 souborů `tests/experiment_gen2` a Gen II v `tests/api` na stromu `9be92b816` s oběma volbami zapnutými: 433 souborů
prošlo, šest selhalo.

| Soubor | Příčina | Stav |
|---|---|---|
| `test_phase6_checkpoint`, `test_gen2_manual_checkpoint`, `test_gen2_checkpoint_portability`, `test_gen2_manual_saved_history_portability` | nástroj vyžaduje čistý checkout, laboratorní strom nebyl commitnutý | v čistém stromu se zapnutými volbami prošly |
| `test_gen2_closing_v2` | čte týdny přímo z paměti a předpokládá vypnuté `HELD_WEEKS` | bez voleb prošel |
| `test_gen2_inspection_integrity` | zkušební runtime bez `store`, chyba v mé sadě CP-054 (jen ve variantě `ahead`) | test doplněn, prošel |

Devět nejdelších souborů běží zvlášť na opraveném stromu: ke dni zápisu běží, výsledek bude v CP-057.

## Sestava

`sh tools/gen2_phase2/compose_all.sh SLOZKA [held] [ahead]`: bez voleb beze změny `8cb9dee03`, `held` `b556c7edf`, `ahead`
`39d0392bc`, obě `d8133d918`. Volby zůstávají vypnuté.

## Co změřené není

Windows, 8 GiB, jiný prohlížeč než Chromium. Kliknutí dřív než 2 s po náhledu mají z přípravy menší užitek.
