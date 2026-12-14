# Generation II · Phase 8

Interní průběžné předání. [Stav](status.json) · [Připnutý základ](foundation.json) · [Sonar na buuk](sonar.json) · [Phase 7](https://github.com/Jasmetk0/squash-tour-beta/blob/038348c85d13369fbbd9b2c5f1c0adb5c29e003b/docs/diagnostics/gen2_phase7/README.md)

Základ je buuk 642e209574408af660c8c44713e6e6133812aad9. #2189 obsahuje #2169 a navazuje na stejný obsah stromu jako začleněné #2192. Devět základních změn znovu nepřidávat. GitHub uvádí u #2189 i starší pomocný merge commit nad 43fb8b90. Jeho kontroly nejsou akceptací současné dvojice. O merge rozhoduje výhradně vlastník.

- [#2198](https://github.com/Jasmetk0/squash-tour-beta/pull/2198) nad #2189 kontroluje historii po Restore, vlastnictví a titulový zápas. [34 cílených kontrol a jedna skutečná migrace s obnovou a replayem](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49411023274) prošly.
- [#2202](https://github.com/Jasmetk0/squash-tour-beta/pull/2202) nad #2198 používá výsledek jediné interní přípravy při potvrzení Finals. [46 kontrol a samostatná integrace](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49411672869) prošly. Skutečné [porovnání W5 a W61](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49412062325) zatím bez výsledku.
- [SonarCloud](sonar.json) zachycuje hodnocení C na buuk. Zelený výsledek dílčího PR nezavírá nález na základní větvi.

Zůstávají otevřené společné kontroly, CodeScene na #2189, celková bezpečnost buuk, další kandidáti Phase 8 a cílové Windows. Žádné zveřejnění dat, změna výchozího režimu nebo víceletá akceptace.
