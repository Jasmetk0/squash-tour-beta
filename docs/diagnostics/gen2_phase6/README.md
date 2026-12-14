# Generation II · Phase 6 · interní integrace

Rozhodnutí o merge zůstává Radimovi. Výchozí režim, sportovní pravidla, seedy, Viewer, požadavky na vydání a nezávislý replay zůstávají v platnosti.

## 1. Převzetí a společný základ

Ověřený buuk `e8fb488147ea606d6083334c53c3f381c972e970`. [Předání Phase 5](../gen2_phase5/README.md) na `355fa7455111c62d397fa92c6ebcf6521be31d94`. [Strojový stav a piny](status.json).

- [Společný strom devíti PR](https://github.com/Jasmetk0/squash-tour-beta/commit/43fb8b9019f3cdd877044fa1971e23da84304231) má 85 změněných cest. U všech devíti hlav GitHub potvrdil nulový počet chybějících commitů. Test migrace zachovává sdílenou přípravu i odmítnutí konkurenčního draftu. Dokumentace obsahuje oba dodatky.
- Doporučené pořadí pro vlastníka je #2171 → #2186, #2174, #2182, #2178, #2179, #2185, #2183 → #2187. Po každé změně cíle ověřit rozdíl a všechny povinné kontroly nového páru, zejména CodeScene po obou přesměrováních. #2168, #2180 a #2181 jsou předky #2183, #2172 je předkem #2174. Ověřeno přes compare. Zdroje zůstávají otevřené. Izolovaný společný strom neslučovat podruhé.
- [Interní kandidát Adminu a Finals](https://github.com/Jasmetk0/squash-tour-beta/commit/ada1fb6b340bd09518a92804eb857a7ee83e30c7) zachovává navíc předky #2169, vybrané Finals z [diagnostiky](https://github.com/Jasmetk0/squash-tour-beta/tree/a8b129234f449dd676c48413624edcc5b0e5580c) a čtení [aktivního okna](https://github.com/Jasmetk0/squash-tour-beta/tree/a0f5331e3fecbe768b374985bc1ca7b22e75b41e). Zachovává finální kontrolu vstupů do plánu losu, poslední verzi deníku a původní GET. Nový klient může vázat příkaz na X-Gen2-Snapshot. Testovací identifikátory zůstávají pouze v samostatných nástrojích.
- [První cílený běh](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49310556954) byl spuštěn. Ověření webu, praktická obnova a dlouhý běh jsou další kroky. Původní archiv Phase 5 obsahuje pouze doklady. Na tomto bodě není k dispozici trvalá kopie SQLite ani výsledky nové sezony.
