# Squash Engine · Phase 7 · Konsolidace a efektivita

**Pracovní stav.** [Strojový přehled](status.json) · [Phase 6](../gen2_phase6/README.md) · [schválený směr #2191](https://github.com/Jasmetk0/squash-tour-beta/tree/ad73046437f1ec0bca2aac925b2d4df79ff315bd/docs). Rozhodnutí o merge zůstává Radimovi.

## Společný základ

[Ověření pomocí git merge-tree](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49398109134) bez změny větví potvrzuje devět předků [buuk](https://github.com/Jasmetk0/squash-tour-beta/commit/642e209574408af660c8c44713e6e6133812aad9) po #2171 a #2192. [Piny a kontroly](foundation.json). Obsah proti stromu 43fb8b90 z Phase 6 je totožný. #2186 a #2187 jsou v historii už zahrnuté, na původních mezivětvích označené jako začleněné. Nepřidávat znovu ani #2168, #2180, #2181 a #2172.

- [#2189](https://github.com/Jasmetk0/squash-tour-beta/pull/2189) nyní cílí přímo na buuk. Zkušební spojení má stejný strom jako 60c378bf. GitHub v době kontroly uváděl i starší testovací commit proti 43fb8b90. Shoda obsahu nenahrazuje nové kontroly aktuálního páru. #2169 na 924b982a je předkem #2189. Samostatně koliduje v gen2_admin.py. Použít jeden společný postup přes #2189, nekombinovat jej s dodatečnou aplikací #2169.
- CodeScene po přesměrování #2189 neprošlo. Výjimka vlastníka se týkala pouze #2192. Na buuk neprošel SonarCloud s hodnocením bezpečnosti C. Zachovat prahy, prověřit zejména kontrolu přihlášek, časové hranice a opakované čtení důkazů.
- [#2190](https://github.com/Jasmetk0/squash-tour-beta/pull/2190) má rovněž cíl buuk a samostatný rozsah sdílené přípravy W2. Kombinace ověřených hlav dokumentace #2191 a #2177 z Phase 6 se při porovnání spojila čistě i s #2190 a #2189. Poslední dokumentační změny znovu kontrolovat. [Statická kontrola druhého ročníku](season2.json) vychází na 40 Gold, 40 Platinum, Finals W61. Dvacet týdnů po dvou edicích, zbytek po jedné. Implementace nových identit, autorit a přihlášek s předstihem přes hranici roku zbývá. Původní povinný scénář je zachovaný.

## Test Suite 2.2

[Profil front a nákladů #2192](ci.json). Fast CI 25:13, nejdelší shard 11 měl 18:15, ale poslední skončil shard 7. Spustil se 458 s od začátku včetně 213 s čekání po vytvoření a běžel 1 046 s. Všech 13 shardů dohromady spotřebovalo 12 000 s. Při zachování naměřených startovních časů by ideální přiřazení nejdelších úloh na nejdřívější starty teoreticky posunulo konec výpočtů z 1 504 na 1 350 s. Jde o odhad bez garance pořadí ani cen jednotlivých runnerů. U Saved v2 W80 trvalo vlastní tělo testu 3 322,34 s, celý workflow 3 415 s. Zachovat povinné tři kalendáře, plný Restore, odkrytí chyb a původní timeouty.

[W6 a profil synchronních obslužných vláken](w6-profile.json). V hlavní fázi 107 čtení Inspect za 81,93 s. V samostatném profilu konkrétního Inspect bylo 1,43 z 2,33 s uvnitř dvou obranných kopií. U Execute se ověřuje kontext před zápisem i po něm. V Restore dvě kontroly linie, celkem 74 volání kontroly revize. Kumulativní časy obsahují volání vnořených funkcí. Profil serverové smyčky sám náklady pracovních vláken nezachytil. Úsporu počítat jen z běhu bez cProfile.

[Draft #2193](https://github.com/Jasmetk0/squash-tour-beta/pull/2193) testuje předání přesně ověřené odpovědi po Save přímo následujícímu kroku. [Párová měření](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49397847198) a [Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49399212682) probíhají. Legacy W6 i tři kontroly včetně odmítnutí chybné revize prošly. Dlouhé W52/W61/W80 vyžadují zvláštní závěrečnou kontrolu.
