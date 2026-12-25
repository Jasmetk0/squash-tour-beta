# Návod na kontrolu předání

Toto je dokumentační větev. Stav v [hlavním předání](../../HANDOFF.md) a [posledním odečtu GitHubu](STATUS.md) má pro aktuální pořadí přednost před dřívějšími lokálními zprávami v jednotlivých podsložkách. Přesná měření v těchto zprávách zůstávají platná pro jejich původní revize. Dokumentace obsahuje historické diagnostické programy. Část je vázaná na konkrétní otisk a obsah měřeného stromu. Nespouštěj nad nimi hromadně změny formátování, automatické opravy ani testy nad skutečnými kariérami.

## Kontrola obsahu

Z kořene čistého checkoutu této větve, bez přístupu ke službám a bez simulace, lze ověřit [soupis SHA-256](SHA256SUMS). Soupis je vztažený ke kořeni repozitáře, nezahrnuje sám sebe a neprokazuje původ z GitHubu. Před jeho použitím ověř i SHA obsahujícího commitu z odkazu v předání.

```bash
set -euo pipefail
d=docs/diagnostics/test_suite22_overnight/handoff
sha256sum --quiet --check "$d/final/SHA256SUMS"
(cd "$d/frontend" && python -B verify.py)
(cd "$d/migrations" && python -B verify.py)
(cd "$d/parallel" && python -B verify.py)
(cd "$d/parallel/field" && python -B verify.py)
(cd "$d/actions" && python -B verify_w52.py)
(cd "$d/calendar" && python -B -O verify.py)
(cd "$d/hosted" && node verify.mjs)
```

Ověřeno lokálně na Pythonu 3.11.16 a Node 20.20.2. U běžných Python skriptů ponechat aserce zapnuté. Přepínač -O zde patří pouze ke kontrole Calendar s explicitními výjimkami. Výsledek každého příkazu platí pro jeho vstupní data. U [tří upravených čteček výstupů](review/schedule-verify.json) se výstup shoduje po bajtech. Původní pinovaný check_proposal.py zůstal nezměněný.

| Soubor | Obsah a interpretace |
| --- | --- |
| [github.json.gz](github.json.gz) | Záznamy records mají number, pin, reported_base_sha, merge_ref, when, checks, statuses, workflows. Každý zdroj se četl zvlášť, bez zahazování stejných názvů kontrol. earlier2241 je pouze dřívější pokus. |
| [trees.json](trees.json) | heads obsahuje přímé rodiče a seznamy změn, pairs průnik cest. Výsledek paths_disjoint je pouze průnik bez společné cesty. U clean je uložen výsledek simulace obsahu, u conflict seznam kolidujících cest. |
| [extended.json.gz](extended.json.gz) | plan.cases je úplná výchozí lokální soupiska. closed_groups uvádí fáze i průběh procesu. interrupted a unstarted nesmějí být započteny jako dokončené skupiny. |
| [Původní matice](../hosted/fast-replay.json.gz) a [dodatek #2241](slot-ci.json.gz) | První společný katalog pro 16 matic včetně #2192. Dodatek uchovává zvlášť identitu každého běhu #2241, pořadí ID, časované fáze a subtesty v jednotlivých shardech, kontroly ZIPů a časy úloh. Nepoužívat místo nových artefaktů. |
| [Přehled patchů](wip/patches.json) | Každý komprimovaný soubor je samostatný plný Git diff. [Návod](WIP.md) popisuje kontrolu a zvláštní závislost W30 D. Neaktivuje změny. |

Kontrolu výběru je třeba provést na každém novém integračním SHA. [#2223 a jeho skutečná kolekce](https://github.com/Jasmetk0/squash-tour-beta/blob/a36cabb07875ab55062b1194034d6f7ee9608a7a/docs/diagnostics/test_suite22_overnight/matrix/README.md) zahrnují samostatnou i kombinovanou změnu, přímé cíle, chybu společně zmenšených kolekcí, nedůvěryhodné prostředí a kontrolu rodičů. Na vývojovém pinu bylo pětkrát 5 202 zvolených ID, na oddělené kombinaci s plánovačem pětkrát 5 266. Historická chyba 5 098 → 3 tak nemá projít jako úspěch při shodě dvou zmenšených seznamů. Původní minimální seznam a svědky vazeb nesnižovat při obnově snímku. Následující případy jsou rovněž kontrolní seznam pro novou kombinaci. Netvrdím, že proběhly všechny současně nad finálními hlavami.

* Samotná produkce, samotný test a oba druhy změn současně. Kontrola musí zachovat úplnou výchozí kritickou kolekci i přímé cíle preflightu.
* Sdílená fixture, helper, dynamický import, závislost, konfigurace, marker, selector i workflow. Ověřit dosah automatických spouštěčů před samotným výběrem. Nevyvolané workflow žádný důkaz nedodává.
* Přejmenování, smazání, nová či neznámá změna, odlišný počet souborů, chybějící nebo vadný diff, neúplný checkout a změna základní větve během práce. Nejistá klasifikace vyžaduje širší výběr. Při neprokazatelném původu či chybě ověřovače musí rozhodnutí zůstat neúspěšné.
* Výsledek ověřovat včetně konkrétní platformy, prostředí, locku, aktivního runtime, vstupů, fixture, všech negativních případů, pořadí a fází. Jediný součet případů nezachytí shodný počet s jinou identitou.

## Neaktivní experimenty s vlastními revizemi

* [Zúžení Saved v2](https://github.com/Jasmetk0/squash-tour-beta/commit/c5f0bd64c4e160c88e29f65c0494ffca8b0a3323). Nula oprávněných historických vynechání ve vzorku. Původní glob ponechat.
* [Změna životnosti dat v Earth](https://github.com/Jasmetk0/squash-tour-beta/commit/673ee8a950fe8da3b01de5cf6e1dff606ac16293). Horší čas i CPU. [Záznamy](../../earth/README.md).
* [W2](https://github.com/Jasmetk0/squash-tour-beta/commit/75a3bf5cca8f632a6e854685cbef2c09f2cdf906). Riziko odlišných identit a vynechané nezávislé cesty. [Záznamy](../../w2/README.md).
* [Další ochrana cest SQLite](https://github.com/Jasmetk0/squash-tour-beta/commit/1f7a1572c4a9f96245b4c11bf1181dc963084a63). Není součástí #2231. [Samostatné hodnocení](../../storage-path-review/README.md).
* [Přesnější výběr frontendu](https://github.com/Jasmetk0/squash-tour-beta/commit/65dd868393676e8ae5a603f58520acc570e666af). Měl jiný účel než důkaz spuštění v #2229. Starší společný Vitest nelze převzít jako výsledek #2229.

Pro tyto experimenty se nepožaduje začlenění. Část zdrojů vyžaduje specializované vstupy nebo odlišný historický strom. Bez ověření použitých SHA neporovnávat jednotlivé doklady napříč generacemi.
