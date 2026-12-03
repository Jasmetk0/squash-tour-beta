# Engine speed experiment 08 — DO NOT MERGE

**Experimentální Draft.** Tento PR a jeho experimentální cílová větev slouží k měření. Případná produkční změna projde samostatným PR a kontrolou vlastníka.

- Repozitář `Jasmetk0/squash-tour-beta`
- Tvoje pracovní větev `experiment/engine-speed-20261203-08`
- Experimentální cíl PR `experiment/engine-speed-20261203-baseline`
- Společný výchozí commit z `buuk` `be945627247998984b065050d9f473dd9bd172cd`

## Zadání

Zkus radikálně snížit práci nutnou pro první ověřený Tour Inspect po restartu. Prozkoumej například načítání jen dosažitelné části historie, jiný index nebo samostatnou odvozenou projekci. Volbu řešení si udělej sám. Změř čerstvý proces, první HTTP odpověď, paměť a náklady případné přípravy. Plnou shodu odpovědi a reakci na poškozený zdroj dolož zvlášť, pokud prototyp používá novou cestu ověření.

Přečti `AGENTS.md` a části Masteru a testovací metodiky vztahující se k cestě, kterou vybereš. Pracuj jen na své pracovní větvi a aktualizuj tento Draft. Výchozí větev, běžné PR, #1979, #1980 a ATP balíčky ponech v jejich vlastním pracovním proudu. Draft ponech otevřený bez auto-merge. Žádné zásahy do sdílených CI workflow nebo spuštění nočních matic kvůli tomuto pokusu.

## První kolo

1. Vyber skutečný bottleneck a co nejkratší opakovatelný případ, ve kterém se dá pozorovat. Použij existující harness nebo snapshot, pokud je dostupný. Zaznamenej co přesně případ měří a kolik práce se skutečně provedlo.
2. Udělej jednu funkční variantu, i kdyby vyžadovala velký přepis. První benchmarky dělej krátké a lokálně, kde je to možné. Pokud potřebuješ hostovaný běh, použij krátkou cílenou diagnostiku. Přípravný commit sám o sobě spouští jen existující GitHub kontroly podle pravidel repozitáře.
3. Porovnej A/B na stejném stroji, se stejnými vstupy, seedy a počátečním stavem. Uveď commity, příkazy, počet opakování, wall time, CPU, peak RSS a shodu ověřitelných výstupů. Započti přípravu potřebnou pro rychlou cestu. Pokud prototyp zjednodušil výsledky, přesunul práci nebo používá jiný formát, popiš přesný rozdíl a označ měření za omezený experiment.
4. Výsledek připiš do popisu PR nebo tohoto souboru. Uveď, co prokazuje a kde zatím chybí důkaz. Velký přínos navrhni k reálné integraci se zachováním sportovních pravidel, determinismu, správné historie a obnovitelnosti Save. Za zmínku stojí i ověřený negativní výsledek.

Stav při založení: připravené zadání a větev. Prototyp a měření čekají na řešitele.
