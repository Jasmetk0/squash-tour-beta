# Revize #2189 nad buuk

Základ je `642e209574408af660c8c44713e6e6133812aad9`. Porovnávaný [návrh #2189](https://github.com/Jasmetk0/squash-tour-beta/pull/2189) má SHA `60c378bf209b559c3809a7a6c0225aba5ee52089`. [Souborový přehled](inventory.json) uvádí 166 souborů, 23 021 přidaných a 309 odebraných řádků a otisky souborů. Obě stránky seznamu z PR se shodují v cestách a otiscích se samostatným porovnáním commitů. Počty řádků jsou z detailu PR. [První sestavení](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49414765946) navíc prokázalo obsahovou shodu původního základu s buuk a očekávaný výsledek třícestného porovnání.

#2169 je předkem #2189. Devět základních změn je již v buuk včetně #2186 a #2187. Opětovné přidání by otevřelo již vyřešený překryv v gen2_admin.py. Žádný z předchozích výsledků nekryje nový commit po přesměrování nebo změně obsahu.

## Hranice odpovědnosti

| Oblast | Riziko při posouzení samotného #2189 | Samostatný důkaz nebo změna |
| --- | --- | --- |
| Saved, Working Draft a migrace | Dvě větve se shodným sportovním stavem mohou mít různé ukazatele. Samotný HEAD nevylučuje nový zápis do journalu. | [#2206](ownership.json) kontroluje vlastníka a porovnává stav i po získání zámku. Obnova ze společného předka musí zůstat možná. |
| Přihlášky před začátkem sezony | Shoda jednotlivých dat nezaručuje úplnost podepsané sady ani konzistenci opakovaného požadavku. | [#2200, #2212](entry.json) kontrolují celou sadu včetně slotu a auditu. #2201 se týká pouze opakovaných veřejných podkladů ve stejném požadavku. |
| Race, los a výsledky | Je nutné doložit zdrojový los, konkrétní titulový zápas, vlastnictví, seed, rozpad bodů, platnost, W60 a potvrzení W61. | #2198 → #2202 → #2210. Na obou stranách musí zůstat kontrola původu. Cizí náhled nikdy nepřebírá roli důkazu. |
| Aktivní Admin | Dlouhé čtení může blokovat příkaz a při změně pozice vrátit zastaralý výsledek. | [#2204](overlap.json) řeší kooperativní čtení, [#2196](admin-history.json) dekódování, [#2213](startup.json) start. [#2215](admin-page.json) je navíc pro větší stránky. |
| Zápasový slot | Přenos částečného výsledku nebo jiného objektu při alternativní serializaci musí selhat před zápisem. | [#2208 a #2199](match.json) oddělují kontrolu od úspor kopírování. |
| Vstupy žebříčku | Úspora v izolovaném výpočtu nemusí zkrátit celý týden. | [#2214](ranking.json) má přímý základ buuk. Nemění pravidla. |
| Hranice sezon | W61 musí v rozšířené variantě zvládnout zároveň Finals i losy následující sezony. | [#2205 → #2211](fax.json) pro řízené vstupy. Živý společný kalendář vyžaduje samostatnou akceptaci. |
| Nástroje pro FIFA | Rozdíl obsahuje také čtyři soubory čtení konzistentní devítidílné publikace. | Zachovat rezervaci po dobu čtení. Oblast nerozšiřovat o změnu ukládání ani souběžnou práci #2194. |

## Závislosti a střety

- Údaje o větvích v kontrolách popisují technickou základnu rozdílu. Žádnou větev jiného pracovníka není nutné přepisovat. Variantu #2210 posuzovat i s jejími dvěma předky nad #2189. Totéž platí pro #2211 nad #2205. Součet počtů testů jednotlivých PR není počtem unikátních testů.
- Při společném sestavení #2202 a #2208 se potkávají dva účely v L5Runtime.execute. U W61 musí zůstat kontrola v confirming(self). U ostatních příkazů se nesmí vrátit zkratka při vypnutém reuse_result_bytes. [Postup pro oddělený dočasný checkout](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49416803741) porovnává přesný původ obou úseků, izoluje zbývající změny a odmítne neznámou kombinaci. Žádný commit z tohoto lokálního skládání nebyl odeslán na vzdálenou větev.
- [Sonar na buuk](sonar.json) a návrhy #2197, #2203 a #2209 mají vlastní rozsah. Nejsou obsažené v dočasné sestavě sezony. Další větve pro úložiště a obecné testy stojí stranou.
- U nového cílového SHA znovu zjistit základ, zkontrolovat změny v dotčených funkcích a zopakovat dotčené společné testy. Při změně zdroje, seedu, serializace nebo obsahu příkazu porovnat i celou veřejnou projekci a příslušnou historii po restartu.

## Co brání schválení

[CodeScene](https://github.com/Jasmetk0/squash-tour-beta/runs/152036984323) na #2189 hlásí 61 souborů pod prahem a 14 kritických. 79 aktivních vláken recenze se nepřekrývá přesně s tímto seznamem. Inventář obsahuje obě množiny zvlášť. Žádná výjimka z #2192 se nepřenáší, žádná připomínka se zde neoznačuje automaticky za vyřešenou. Otevřené jsou zejména provázané autority v pravidelných losech, složitost předstartovní přípravy a ověřování přechodů. Podstatné jsou podmínky, které napříč moduly rozhodují o vlastnictví nebo přijetí vstupu.

Zelený Fast CI nebo Sonar na dílčí větvi nenahrazuje hodnocení výsledného rozdílu nad buuk. Přeskočená úloha zůstává bez výsledku. Žádnou integraci ani změnu výchozího runtime toto předání neschvaluje.
