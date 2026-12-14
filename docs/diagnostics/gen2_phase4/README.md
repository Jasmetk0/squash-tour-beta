# Gen II · etapa 4 · hratelnost a škálování, 14. 12. 2026

Předání v #2177, navazuje na [fázi 3](../gen2_phase3/README.md) na `409dd17b02e029babc286e33f27a8426a5e986b8` a [měření fáze 2](../gen2_phase2/README.md). O merge rozhoduje Radim. Interní vývoj bez povolení k externímu vydání.

## Převzetí v 08:54 SEČ

[Úplné stránky kontrol a SonarCloud](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49239224644/job/151481413230) na `e9faa4279f839842a22c48394f3f1737c4705454`. [Strojově čitelné SHA, výsledky a kontrolní body](baseline.json).

- `buuk` stále `e8fb488147ea606d6083334c53c3f381c972e970`. V tomto pořadí #2183, #2178, #2179, #2182, #2174 a #2171 mají stav clean a jsou otevřené. W80 49164769904/151241716566 prošla. Zrušené běhy #2174 pokrývají 49164683328 a 49164682842 na totožném HEAD. Po změně základu ověřit znovu. Nepřidávat samostatně #2168, #2180, #2181 ani #2172.
- #2169 `e38b0e289964cceb4a1f144d88d46d041fc3daee` zůstává Draft, CodeScene 151282110424 selhala. Obsahuje předky #2171, #2174, #2182. Nové vyhodnocení na buuk po jejich integraci dosud není dostupné.
- SonarCloud na buuk, analýza 13. 12. 20:51:40 UTC, 79 chyb a 229 bezpečnostních hlášení, z toho 21 a 38 na novém kódu. S6680 AaItqhEg2mVAkOzn-xA7 má již kontrolu 1955–2026 před iterací včetně přímých volajících z validace balíčku a Earth builderu. AaItqhEa2mVAkOzn-xA6 mělo omezení 1–100 let pouze v HTTP. #2185 `46a9a785df01cb3df8a3f5042eda53965094827a` hlídá totéž uvnitř služby. [27 přímých a API testů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49239224644/job/151481412664) prošlo v diagnostickém potomkovi. Neuzavírat hlášení bez výsledku na cílové větvi.

## FAX v5

[Noční běh 49181250025](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49181250025/job/151294422772) na `91a0d79e3863424b7a30bc9ca1b4381595c98148` skončil červeně. Dokončena W60, otevřena W61, 79 z 80 potvrzených edic, 1 000 hráčů. Replay 722 příkazů a 330 revizí bez kotvy prošel. Překročení 120 s od W13 a rozdíly proti jiným vstupům archivu od W4 trvají. W3–W13 Python a hybrid se stejnými vstupy shodné. Žádné dopisování v4. SQLite zůstává na dočasném stroji, veřejné artefakty jsou pouze výstupní doklady.

- [Profilace a kontrola obsahu ZIP](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49238798709) na `7efc722438d7ffe5859673d848d8d44d46d7877f` běží. Další krok je měření úplné odpovědi a správnosti na původní historii, s ověřením kořenů i obsahu a původním limitem 120 s.
- [Kontrola skutečného zdroje W2](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49238767615/job/151479921264) na `37810fc7c981f22cf6fcca538b9a1299ad3793b5` našla 080 PLATINUM 32/24. #2084 vyžaduje samostatnou finálovou edici od založení. Nepřepisovat uložený kalendář a neoznačovat za akceptovanou sezonu.
- [Izolace identity](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49239110745) na `502713fb91b4fa4b9e7c644e22af18fd5e41a9fa` běží. #2184 `5c8df0689457e68bb11fd31630ee317cb44bfb07` nad #2174 ověřuje jednodušší E. F, G, #2176 a rankingový experiment ponechat mimo integraci.
