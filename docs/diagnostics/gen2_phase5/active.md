# Zkušební čtení aktivního Adminu a uzavřených edic

Původní rozhraní zůstává celé. Nová cesta je určena výhradně pro lokální interní Admin na explicitně vybrané migraci Gen II. Přepnutí běžného klienta, přístup Vieweru a změna důvěry v data vyžadují zvláštní rozhodnutí vlastníka. Z této práce neplyne oprávnění k vydání.

## Reprodukce

Na [prototypu](https://github.com/Jasmetk0/squash-tour-beta/tree/9b18ba9eb14aacfe4112d2e7a598c1362d49079b) `9b18ba9eb14aacfe4112d2e7a598c1362d49079b` nad #2186 `c25435ea039ad49252b588aa253afbbfe8d2d9f0` spustit po běžné ověřené migraci, v izolovaném prostředí se zamčenými závislostmi. Použít vlastní čistou kopii důvěryhodné SQLite a původní hodnoty `RUN` a `BRANCH`. Zastavit ostatní zapisovatele.

```sh
PYTHONPATH=src:. SQUASH_GEN2_READ_V2=1 python -m beta_engine.experiment_gen2.internal serve "$DB" --run "$RUN" --branch "$BRANCH" --port 8012
```

Základ je `http://127.0.0.1:8012/admin/runs/{run}/branches/{branch}/calendar-tour`. Pod tímto základem volat GET. Bez přepínače cesty v2 neexistují. Staré Preview a Execute si zachovávají kontrolu očekávaného Saved, otisků a potvrzení. Save používá aktuální verzi draftu.

| Cesta | Co odpověď skutečně potvrzuje |
|---|---|
| `/v2/active` | Ověřené živé okno. Týden, hráči, blokace, další slot, živé edice a čelo posledního dostupného žebříčku. V diagnostice v5 také povinné přihlášky. Žádné tvrzení o správnosti celého uzavřeného prefixu. |
| `/v2/history?snapshot=S&start=0&size=20` | Stránka autorit z uzavřených edic, nejvýše 50. Neprokazuje odehrané zápasy. `played_evidence_verified` je false. |
| `/v2/history/0?snapshot=S` | První uzavřená edice s právě ověřeným důkazem průběhu a výsledků. Záporný nebo chybějící index znamená 404. |
| `/v2/players/{player_id}/contributions?snapshot=S&start=0&size=1` | Stránkování po uzavřených edicích, 1 až 4. Prázdná stránka nevylučuje další příspěvky. Pokračování určuje `next`. |
| `/v2/verified?snapshot=S` | Všechny důkazy edic. Obsah `data` musí souhlasit s původním GET. Úplný replay se spouští zvlášť. |

Hodnota `S` pochází z `snapshot` v aktivní odpovědi. Je to kontrola konzistence čtení. Nenahrazuje oprávnění ani autentizaci. Odpověď uvádí `verification`, `complete_edition_history` a `full_replay_performed`. Po zápisu znovu načíst aktivní okno. Při cizím zápisu znovu otevřít proces. Při chybě integrity zastavit příslušnou operaci. Pro edici bez kanonického umístění použít úplnou kontrolu a opakovat výběr na témže snímku. Chyba 409 nikdy sama o sobě nepotvrzuje správnost historie.

## Rozsah ověření a náklady

Před čtením i před vydáním odpovědi se kontroluje hlava, konec draftu a verze SQLite. Locator určuje, kde hledat. Pozice a otisky se ověří proti adresáři svázanému s aktuálním oknem. Následuje doménová kontrola uložené autority a průběhu. Jeden detail neověřuje neexistenci duplicit v nečtených segmentech. K tomu slouží celé čtení. Výsledky detailů zůstávají v paměti nejvýše pro 24 položek na snímek. Úplná historická projekce používá existující inkrementální čtečku. Změny mezi Restory nesmějí sdílet cizí výsledky.

Studená úplná kontrola nadále prochází historií. U stránky se ověřuje i adresář uzavřených otisků, takže ani zde neslibujeme konstantní cenu v počtu segmentů. V případě nedostatku paměti nebo CPU zůstává sériová cesta a během těžkého požadavku může blokovat. Původní synchronní GET zůstává synchronní. Nová cesta úplného ověření pracuje v soukromých procesech nad uzavřeným čistým zdrojem, pokud to dovolují rozpočet a hranice segmentů. Jeden zámek pro náročné cesty brání násobení poolů v jednom serveru. Více nezávislých instancí nemá společnou rezervaci RAM. Součet RSS může sdílené stránky počítat opakovaně. Vzorky po 80 ms mohou minout krátké špičky.

### Skutečný detail v5 W2

[49278193635 / 151613807444](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49278193635/job/151613807444) na `a0646b81cbcd9fba087f1dd3af94eb6f839500a6` použil stejný modul čtení jako `9b18ba9eb14aacfe4112d2e7a598c1362d49079b` s původní diagnostikou FAX. Jeden průchod v každé konfiguraci na stejné databázi, 1 000 hráčů, shoda úplných otisků i po restartu. Souběžný klient začal 650 ms po požadavku na detail. Liší se i přidělená CPU, výsledek tedy neizoluje samostatný efekt plánování.

| CPU | Procesů čtečky | První detail s | Aktivní GET při čtení detailu s | Opakovaný detail ms |
|---:|---:|---:|---:|---:|
| 4 | 1 | 6,530 | 0,431 | 1,60 |
| 1 | 0 | 8,386 | 8,170 | 1,60 |

### Syntetická víceletá zkouška

[49275791326 / 151605501628](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49275791326/job/151605501628), kód `5a4348ffda33cf6e53fcf01a88210ca33384ee76` nad původním izolovaným prototypem `5c94e72a1a720f387b70672001ebf90da2b1d155`, před přesunem detailu mimo HTTP vlákno. Plán `77ea3b7d5ae828e5d92f04505ee96d4d04e3b2db`. Skutečná migrace, SQLite, příkazy, zápasy, potvrzení, Save, sezónní přechody, po každé sezoně nový proces a ověření shody v2 s původním GET. Jeden Run W52, 32 hráčů, velikost pole 4, dvě souběžné edice v soutěžních týdnech. První sezona začíná na W4, po páté otevřena S6 W1. Tato zkouška nepředstavuje akceptaci FAX, ATP ani dvacetileté kariéry.

| Sezony | Edice | Zápasy | SQLite MiB | Start s | Od startu k aktivnímu s | Aktivní znovu ms | Poslední stránka ms | Úplný v2 GET s | RSS stromu MiB |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 96 | 288 | 41,4 | 4,725 | 4,738 | 5,93 | 22,74 | 10,182 | 754,9 |
| 2 | 196 | 588 | 95,3 | 4,724 | 4,737 | 6,06 | 24,55 | 20,031 | 767,7 |
| 3 | 296 | 888 | 150,9 | 4,925 | 4,939 | 8,71 | 25,94 | 30,167 | 789,1 |
| 4 | 396 | 1188 | 208,4 | 5,026 | 5,041 | 6,08 | 26,75 | 40,027 | 789,9 |
| 5 | 496 | 1488 | 267,4 | 5,126 | 5,140 | 6,11 | 34,36 | 49,583 | 792,7 |

Po pěti sezonách plný replay od migrace bez kotvy prošel za 497,341 s. Ověřil 3225 příkazů a 2237 revizí. Vstupní populace a losy jsou syntetické. Pro opakování použít uvedený commit včetně workflow `.github/workflows/phase5-synthetic.yml`. Oddělit čas do prvního stavu od času do první sportovní akce a od zobrazení ve skutečném prohlížeči. Měřil se proces, HTTP přenos a příslušné kontroly, nikoli doba vykreslení webu.

[Strojová data](scale.json) uvádějí měření po jednotlivých sezonách, otisky, výsledek replaye a současné požadavky W2. Další krok je měřit delší kalendáře se skutečnou hustotou přihlášek a nezávisle navrhnout způsob ověření adresáře při dílčím čtení. Viditelnost dat a pravidla potvrzení zůstávají beze změny.