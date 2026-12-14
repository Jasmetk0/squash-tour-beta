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

## Kontrolní bod před pozdní sezonou

[Reprodukce 49240997012](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49240997012/job/151487207767) běží na `1d1b07a27c4f72f5b48faa7dcd1bec251d1fc73a`. Vychází přímo z 91a0d79, veškeré autority a pravidla v5 jsou zachovány. Kontroly nad stejným vstupem, přísný jiný archiv a 120 sekund zůstávají oddělené. Po doběhu číst PHASE4_REPRODUCED, PHASE4_WIRE, V5_VERIFIED, doklady Finals a obě závěrečné brány jednotlivě. Neopakovat celý běh podle barvy.

- [Draft #2186](https://github.com/Jasmetk0/squash-tour-beta/pull/2186) `a2ff8f68107c52fb036cb67bc71837eea31b5c0f` nad #2171. [11 testů historie, 10 testů Adminu a úložiště](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49241092763/job/151487530183) prošlo. Odlišit od v5 diagnostiky, která má navíc live_qualification. Ověřit paměť, fallback a Windows, žádné rozhodnutí o začlenění.
- [Profilace dvou edic z W2](profile.json) na jediném původním vstupu, různé stroje. Vyhodnocení velkých záznamů začínalo dvojím rozbalením JSON do objektů, opakovaným ověřením stejného zdroje losu a samostatným kódováním hry pro turnaj i každou bodovou položku. První GET 15,719 s včetně 15,066 s obnovy historie. Prototyp před souběžným čtením a sdílením otisků 8,861 s se stejnou odpovědí. Tento diagnostický job po měření selhal na nedostupném souboru cgroup. Na původním W60 nebyla naměřena přesná časová skladba jednotlivých funkcí.
- Ověřený seznam a obsah všech pěti ZIP z 49181250025 je v [151480021258](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49238798709/job/151480021258). Jen JSON, žádné SQLite. W60 má 331 hlav včetně migračního základu, tedy 330 následných revizí. W3–W60 přidalo 444 slotů, 3 268 zápasů a 192 250 výměn.
- [Finals a alternativní start](fax_finals.md) a [původ důkazů](fax_finals.json). Čtyři nástroje v běhu jsou z 1ab777a2. Prestart na 99c58618 ověřil dopad změny kalendáře na všechny edice. Původní v5 zůstává uzamčena. [Nová větev předstartu](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49241717475) na `6668c38ef3268435b4c546cba8ca63bbc4492919` běží samostatně.
- #2185 nyní `a98b396b29dc716fcf044d4eeb2d149cd28a0911`, úprava parametrů testu po hlášení CodeScene 151481155601. Pro #2169 existuje nezávislý kandidát `245c026515fb572f66d2b77018112fc2c1b8b01d` na `work/phase4-fax-entry-authorities-20261214`. [Ověření vstupů a W2](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49241902216) na `b52a52d26c4b9d5f7416f26f1361b8856d745821` běží. Samotné refaktorování nezaručuje splnění CodeScene.
