# FAX — předběžný geografický podklad (Woorld FAX)

**Stav: velmi předběžný návrh, bez schválení konkrétních zemí, názvů, populací či hranic.**
Vlastník 11. 12. 2026 předal export se slovy „tak toto je třeba hodně předběžná geografie, fakt hodně předběžná“. Tento přehled je analytická poznámka, nikoli nový canon, finální World Package nebo potvrzení katalogu B2.

## Identita zdroje

- Soubor poskytnutý v zakládajícím návrhovém chatu: `woorld-fax-2026-12-11(1).json`.
- Formát `woorld-fax`, exportní verze 5, exportováno 2026-12-11T16:52:14.734Z.
- SHA-256 původních bajtů: `ab05da17f09138672a40ba5e898fceaf1855bf006e6166877f83d49c780bdbc2`.
- Úplný soubor se tímto zápisem nepublikuje ani neimportuje do repozitáře. Ukládáme pouze shrnutí pro společnou tvorbu.

## Inventura exportu

| Pracovní název kontinentu | Počet zemí | Součet evidovaných populací 2020 | Kontinentální cíl 2020 |
| --- | ---: | ---: | ---: |
| Africana | 14 | 741 720 000 | neuveden |
| Amazonia | 7 | 395 000 000 | neuveden |
| Asiana | 17 | 3 982 000 000 | neuveden |
| Europia | 21 | 916 860 836 | 1 287 543 064 |
| Indiana | 7 | 839 000 000 | 959 000 000 |
| Oceanica | 2 | 71 000 000 | neuveden |
| Celkem | 68 | 6 945 580 836 | světový cíl 12 892 401 238 |

Součet používá nejvýše jeden údaj pro každou zemi v roce 2020: kde existuje údaj `official`, má pro účely této inventury přednost před `proposed`. To není pravidlo enginu ani schválení hodnoty. Dvě země bez údaje nejsou započtené, nikoliv prohlášené za liduprázdné. Rozdíl od pracovního světového cíle je 5 946 820 402 (součet pokrývá 53,8734 % cíle). Rozdíly od kontinentálních cílů: Europia 370 682 228, Indiana 120 000 000. Žádný z rozdílů automaticky nedoplňujeme.

- 80 populačních záznamů, 70 pro rok 2020; 4 záznamy jsou v exportu označené `official`, zbývající 76 `proposed`. Tato označení nepovyšujeme na schválení pro Squash Engine.
- Bogemia, Germanica, Hungarica a Polandica mají obě varianty populace 2020. Byzantica a Illyrica nemají žádný populační záznam.
- Jen Germanica má údaje i mimo 2020 (po pěti letech 1970–2015, všechny `proposed`; rok 2000: 161 500 000). Pro výchozí sezonu 2000/01 a historické kohorty proto nemáme souvislé podklady celého světa.
- Všech šest kontinentů a 67 zemí nemá vyplněný `officialName`. Výjimka: pracovní Arabic Egyptica, oficiální název v exportu Maghira. U všech kontinentů je `plannedCountries` 0; nelze z toho odvozovat plánovaný konečný počet zemí.
- Export neobsahuje skutečnou mapovou geometrii, rozlohy, města, sousedství, Travel Region/Timezone Area ani squashové ratingy. Obsahuje hierarchii kontinentů a zemí, pracovní názvy, barvy kontinentů a populační záznamy.
- Stávající World Package a Master zůstávají samostatné zdroje. Podobnost názvů není potvrzená identita; například Polandica z exportu a Polandia v dosavadní dokumentaci vyžadují výslovné spárování před převodem. Nepřepisujeme existující kódy ani nepřiřazujeme exportní UUID automaticky.

## FAX-GEO-001 — vztah k Zemi

**Stav: potvrzený pracovní směr, nadále revidovatelný návrh.**
Dne 11. 12. 2026 byl Radim dotázán, zda FAX má geograficky připomínat Zemi s vlastními státy a hranicemi, nebo mít úplně odlišný tvar a rozmístění kontinentů. Odpověděl: „jako tak napůl“.

Pracovní interpretace: FAX nemá být ani pouhou přejmenovanou Zemí, ani zcela od Země odtrženým světem. Část inspirace může být rozpoznatelná, ale vlastní geografie, historie a uspořádání států mají dostatek tvůrčí volnosti. Nejde o matematický poměr 50:50.

**Zatím otevřeno:** přesný počet a názvy kontinentů, jejich tvary, vzájemná poloha, státní hranice, ostrovy, názvy zemí a rozsah inspirace konkrétními pozemskými regiony. Šest pracovních kontinentů z exportu slouží jako vstup, ne jako závazný konečný počet.

## Doporučení k další diskusi (nepotvrzeno)

Na základě FAX-GEO-001 nejprve rozpracovat makrogeografii a zvážit, zda zachovat šest pracovních kontinentů, změnit jejich členění nebo navrhnout další kontinent. Potom rozpracovat jeden kontinent (doporučení Europia, protože obsahuje nejvíc zemí a několik již známých FAX názvů). Až poté postupně řešit demografii, období před 2000, sportovní prostředí a cestovní geografii. Pracovní cíl 2020 i všechny počty mohou být změněny.

Je potvrzen pouze pracovní tvůrčí směr, nikoli konkrétní geografický obsah. Žádné země ani parametry se nepřevádějí do produkčních dat.
