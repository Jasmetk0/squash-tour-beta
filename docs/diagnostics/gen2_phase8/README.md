# Generation II · Phase 8

Interní předání pro vlastníka projektu k 15. prosinci 2026. [Stav a přesná SHA](status.json) · [Základ a výstup kontrol](foundation.json) · [Revize #2189](integration.md) · [Phase 7](https://github.com/Jasmetk0/squash-tour-beta/blob/038348c85d13369fbbd9b2c5f1c0adb5c29e003b/docs/diagnostics/gen2_phase7/README.md)

Základ `642e209574408af660c8c44713e6e6133812aad9` obsahuje samostatně začleněné #2171 a osm změn z #2192. #2189 na `60c378bf209b559c3809a7a6c0225aba5ee52089` již obsahuje #2169. Žádnou z nich podruhé nepřidávat. GitHub u #2189 vrací i dřívější pomocný commit nad 43fb8b90. Jeho kontroly nedokládají akceptaci aktuální dvojice. Všechny nové PR jsou návrhy. Rozhodnutí o merge zůstává vlastníkovi.

## Aktuální výsledek

[Celá zkouška 26 návrhů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49498740815/job/152383451892) prošla na stromu `c2e71cd8385af04333ff938f872b80f5f4f79861`. FAX s 1 000 hráči dokončil 80 edic, devět obnov a nezávislé přehrání 730 příkazů přes 336 revizí bez kotvy. Všechny tři kontroly proti Phase 6 jsou shodné. Po obnovení dokladu W61 se před převzetím losu odmítlo 17 ze 17 změněných kopií. V Chromu ověřeno do S2 W1, s pevnými ID do S2 W2. [Výsledky, nesplněné časové cíle a další postup](followup.md) · [Přesná evidence](joint-season.json).

[W61 v Chromu, porovnání verzí a kontrola výsledků](w61.md) · [Jednotlivá měření](w61-admin.json)

V oddělené párové zkoušce #2230 po souběžném čtení a Save se čekání na úplnou historii zkrátilo ze 108,83 na 47,17 s. Samotný druhý požadavek trval 8,28 s. Výchozí Python prošel celou zkouškou včetně restartu a S2 W1. Po opětovném spuštění zůstala úplná historie na 87,47 s.

[Společná sestava 26 návrhů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49498049776/job/152381068118) prošla 684 testy backendu, 12 testy klienta a sestavením webu. [Přehled přesných vstupů a překryvů](integration-map.json) rozlišuje dřívější sestavu 25 návrhů a následné přidání #2234. Změny na sedmi ze 14 kritických cest potřebují nové posouzení. CodeScene na #2189 stále neprošel.

[Nové kontroly, výkon a omezení](followup.md) pokrývají #2230, #2232 a [#2234](https://github.com/Jasmetk0/squash-tour-beta/pull/2234). Při překryvu se Save v kontrolovaném W52 klesl celkový čas o 47 až 49 %. V čerstvé instanci se přínos neopakoval. Na FAXu souhlasil do W8 po obnově i nezávislý replay s 85 příkazy přes 39 revizí v časné kontrole #2232. V řízené zkoušce Finals bylo odstraněno 15 selhání z 28 zkoušek poškozených vstupů.

## Původní noční měření

[Průběh sezony a nové pokusy](season.md) · [Párová měření, ověřené stromy a neúspěchy](acceptance.json) · [Sériový režim](serial-release.json) · [Aktuální kontroly jednotlivých PR](checks.json)

V obou nočních sestavách se shodují uložené revize, kořeny všech devíti obnov a přehrání 730 příkazů přes 336 revizí bez kotvy. Druhá sestava má dvě chyby. Zkouška předpokládala neprázdný seznam a Chrome na výchozím profilu po uložení nedokončil historii ve 120 s. [#2230](https://github.com/Jasmetk0/squash-tour-beta/pull/2230) zkouší využít hotovou kontrolu po opětovném ověření dat. [#2232](https://github.com/Jasmetk0/squash-tour-beta/pull/2232) řeší návaznost původních přihlášek a historických uzávěrek. Oba návrhy i následný #2234 vznikly po nočním měření.

## Pořadí technické revize

1. [#2206](ownership.json) řeší záměnu HEAD mezi větvemi se shodným sportovním stavem a cizí rozpracovaný zápis při Restore a Fork. #2200 a #2212 ověřují původ přihlášek a odmítají opakování nad neúplným nebo změněným stavem. [Důkazy přihlášek, včetně #2201](entry.json).
2. #2198 → #2202 → #2210 pokrývají kontrolu vítěze po Restore, nové ověření původu historie, jediné použití interního důkazu ve stejném potvrzovaném příkazu a autorizaci kvalifikace, hlavní soutěže a Finals. [Rozpad W5](champions.json) ukazuje náklady dekódování a validace, samotný lokátor je levný. Bez nového trvalého indexu. [#2218](closed-ranking.json) dodatečně chrání již jednou přečtené přihlášky a příspěvky do žebříčku. V posledním páru W52 stály tyto kontroly navíc 4,7 % času. [Párový běh meziverze](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49412062325) nezastupuje test opraveného SHA.
3. [#2199 a #2208](match.json) chrání před změněným výsledkem při předávání slotu a omezují kopie. Při kombinaci #2202 s #2208 je v execute nutné ponechat ochranu transakce a současně odebrat starou zkratku. [Jiný experiment s hashem](event-probe.json) nebyl vybrán. [#2214 a ranking](ranking.json) zrychluje výpočet žebříčku, bez prokázaného zrychlení celého týdne.
4. [#2204 a souběh](overlap.json) včetně [16 kontrol GC](admin-control.json) měří frontu a příkaz přes skutečné handlery se SQLite bez síťové vrstvy. [#2196 a historie](admin-history.json), [#2215 a stránkování](admin-page.json) a [#2213 a start v Chromu](startup.json) mají odlišné vstupy. Zisky nelze sčítat. Při velikosti stránky 1 nelze očekávat přínos vícepoložkového dávkování.
5. [#2205 → #2211](fax.json) zavádějí samostatnou variantu S2 a řízenou kontrolu kolizí ve W61. Dosud chybí živé zpracování obou kalendářů a společné ukotvení před W54. Nepřidávat zpětně k rozehrané W61. Původní reference zůstává na 80 edicích.
6. [Bezpečnost buuk](sonar.json) obsahuje rozpad všech 30 hlášení a rozsah #2197, #2203 a #2209. Vyžaduje novou analýzu cílové větve. Návrhy pro autory úložiště a testovací infrastruktury jsou v poli handoff v [záznamu](status.json).

## Společné ověření

[První složení](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49414765946) potvrdilo strom #2189 nad buuk `fdfbb63e2f63b77333fb778e349cec45630c5d37` a 230 testů nad dočasným stromem `bc98dd4e31bfee388508e014df0c37d25013dbcd`. Neobsahovalo #2208, #2211 ani #2212. [Rozšířené složení a sezona](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49416803741) přidávají tyto změny. Přesné vstupy a vyloučené větve jsou v poli expanded. [Další samostatné porovnání](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49430456974) přidává #2218 a [#2220](membership.json). U předchůdce #2220 opakovaná kontrola obou titulů W5 klesla z 8,192 na 0,671 s při stejném objemu ověřených dat. [Vyhodnocení včetně neúspěšných kroků](season.md).

Otevřené zůstávají CodeScene na #2189, bezpečnost buuk, samostatné závěrečné kontroly, cílová Windows a živá S2. Využíváme dočasné lokální stromy na runneru. Žádné zveřejnění databází, úprava výchozího režimu nebo víceletá akceptace.
