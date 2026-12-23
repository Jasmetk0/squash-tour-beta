# Generation II – rychlejší Admin u dlouhých kariér

**Draft / HOLD, 24. prosince 2026.** O sloučení rozhoduje Radim.
Základ je společná větev #2406 (#2399 + #2402 + #2403 + #2404). Bez databází, jmen hráčů a lokálních cest.

## Co se mění

| Změna | Přepínač |
|---|---|
| Přehled neobsahuje žádný dokončený turnaj, ani z aktuální sezony. Jen je vypíše a načte je až po otevření. | `SQUASH_GEN2_HISTORY_ON_DEMAND=1` (z #2404) |
| Přehled vynechá starší žebříčky a úplné výsledky příkazů, jen uvede jejich počet. Náhled a provedení rozhodnutí o přihláškách nevrací celý neveřejný seznam přihlášek kariéry. | stejný |
| Stránky uložené historie (žebříček, hráči, výsledky, zápasy, přihlášky) neotevírají při každém kliknutí celou revizi znovu. | `SQUASH_GEN2_SAVED_READER=1` (nový) |
| Přehled znovu nedekóduje rozhodnutí o všech minulých Finals. | žádný |
| Vyhledání jednoho potvrzení v archivu dekóduje jen hledané potvrzení, ne všechna před ním. | žádný |

Oba přepínače jsou ve výchozím stavu vypnuté. Formát uložených dat, sportovní výsledky ani RNG se nemění.

Web: vybraný turnaj zůstane po dokončení v aktuální sezoně na stránce, web si ho sám načte. Ostatní
dokončené turnaje jsou v části „Dokončené turnaje“.

## Proč to bylo pomalé

- **Uložená historie.** Každá stránka otevřela celou revizi včetně nového důkazu všech minulých losů
  a Finals. Ten tvořil téměř celý čas (225 z 228 s pod profilerem). Samotné načtení revize trvá pár sekund.
- **Přehled uprostřed sezony.** Okno kariéry drží všechny žebříčky od nejstaršího otevřeného turnaje
  a u formátu přihlášek v1 i rozhodnutí s 85 tisíci přihláškami. Vše se posílalo po každém kroku znovu.
- **Přehled u dlouhé kariéry.** Rozhodnutí o každých minulých Finals se dekódovalo čtyřikrát, asi 0,2 s
  navíc za každou odehranou sezonu.

## Které záruky se mění

Bez přepínačů:

- Kontrola, zda minulá Finals mají uložené rozhodnutí a los, se ptá ověřeného adresáře klíčů. Obsah
  rozhodnutí se při ní nedekóduje. Úplně se dál ověřuje při otevření, Restore, Forku a auditu.
- Při hledání potvrzení se ostatní řádky dál ověří otiskem SHA-256, ale už se nedekódují.

S `SQUASH_GEN2_SAVED_READER=1`:

- Stránky aktuální uložené revize čte přímo otevřená kariéra, jen když nemá neuložené změny.
- Starší revize se načte s otisky a přísnou validací, ale **bez nového důkazu, že minulé losy a Finals
  plynou z archivních potvrzení**. Ten dál proběhne při otevření kariéry, Restore, Forku a auditu.
  Z takto načtené revize nejde nic obnovit, větvit ani simulovat.
- Načtená starší revize zůstane v paměti pro další stránky, vždy nejvýš jedna. Zahodí ji každý zápis
  do databáze (i z jiného procesu), každá chyba a každý příkaz Adminu.
- Detail zápasu plně ověří jen hledané zápasy, ostatní sloty úseku jen otiskem.
- Seznam turnajů s přihláškami ověří losy a rozhodnutí jen u zobrazené stránky.
- Viewer provede úplný důkaz každé revize jednou za běh serveru, ne při každém požadavku.

S `SQUASH_GEN2_HISTORY_ON_DEMAND=1` platí záruky z #2404, nově i pro aktuální sezonu: poškození
dokončeného turnaje se ukáže při jeho otevření, ne v přehledu.

Replay a audit zůstávají úplné a nezávislé.

