# Generation II – rychlejší vstup do Finals (#2403)

**Draft / HOLD, 23. prosince 2026.** O sloučení rozhoduje Radim. Přepínač
`SQUASH_GEN2_FINALS_AHEAD=1` je ve výchozím stavu vypnutý. Základ je společný
kandidát #2399 (`45dfd4099`). Bez databází a jmen hráčů.

Vstup do Finals v 1. FAX sezóně trvá 13,7 s místo 62,6 s (−78 %). Týdny před ním
se nezpomalily. Všech 209 uložených revizí i konečný otisk stavu jsou shodné.

## Kde se minuta ztrácela

O přímé účasti na Finals rozhodují čtyři zápasy. Program je hledá v uzavřených
úsecích historie a přísně validuje všech 83 slotů, které v těch úsecích leží:
1,4 GB JSON a 1 470 zápasů. To bylo 47 z 60 sekund jediného příkazu.

## Co se mění

Uzavřený úsek se už nikdy nezmění. Po Save, který ho uložil, ho proto může
validovat jeden pomocný proces, zatímco sezóna běží dál. Vrací jen seznam ID
zápasů v každém slotu. Vstup do Finals pak odpovědi převezme stejnou cestou jako
`SQUASH_GEN2_ARCHIVE_FACTS`, který musí být zapnutý také.

| Kontrola | Dosud | S přepínačem |
|---|---|---|
| Úplná validace každého z 83 slotů | při vstupu do Finals | dřív, stejným kódem v pomocném procesu |
| Čtení řádku a důkaz SHA-256 při vstupu do Finals | ano | ano |
| Dekódování slotu s hledaným zápasem v hlavním procesu | ano | ano |
| Vlastník, vítěz, týden, seed a zdrojová revize | ano | ano |
| Úplný Replay | nezávislý | beze změny, odpovědi nepoužívá |

**Co se vzdává:** hlavní proces věří svému vlastnímu pomocnému procesu, že slot
bez hledaného zápasu prošel validací. Chyba by musela vzniknout za běhu programu,
protože bajty se při vstupu do Finals dokazují znovu. Stejnou důvěru už má
`SQUASH_GEN2_ARCHIVE_READERS`. `SQUASH_GEN2_ARCHIVE_FACTS=verify` validuje vše
znovu v hlavním procesu a při jiné odpovědi skončí chybou.

## Když něco nevyjde

- Poškozený nebo cizí slot nedostane odpověď. Vstup do Finals ho validuje sám a
  selže na stejném místě jako dosud.
- Vstup do Finals na pomocný proces nečeká. Co není hotové, udělá sám.
- Chyba pomocného procesu nikdy nezruší Save, který už je zapsaný.
- Běží nejvýš jeden pomocný proces. Nespustí se, když by strom procesů mohl
  překročit 8 GiB nebo není volné jádro, práce se pak zkusí po dalším Save.
- Zavření kariéry ho ukončí. Po násilném ukončení programu skončí sám u první
  odpovědi, kterou nemá kdo přečíst.
- Hotové odpovědi žijí jen v paměti. Po otevření kariéry uprostřed sezóny se
  dosavadní úseky validují znovu po prvním Save. Kdo otevře kariéru až těsně
  před Finals, čeká jako dosud.

## Párové měření

Stejný stroj (4 vCPU Intel Xeon 2,10 GHz, 16 GB RAM, CPython 3.12), kopie téže
databáze, S1 W35 až W55. Liší se jen tento přepínač, ostatní jsou zapnuté.

| Čas (s) | vypnuto | zapnuto | změna |
|---|---:|---:|---:|
| Vstup do Finals | 62,6 | 13,7 | −78 % |
| Zápasové sloty | 288,6 | 289,2 | 0 % |
| Přechody týdne (včetně Save) | 50,1 | 51,2 | +2 % |
| Celý běh včetně otevření a kontrol | 552,5 | 502,3 | −9 % |
| Špička hlavního procesu (MiB) | 2 896 | 2 890 | 0 % |
| Špička pomocného procesu (MiB) | – | 805 | |
| Špička celého stromu (MiB) | 2 891 | 3 298 | +14 % |

**Omezení.** Od každé varianty jeden běh, oba současně na čtyřech jádrech.
Paměť stromu je vzorkovaná dvakrát za sekundu. Zbylých 13,7 s je čtení a otisky
83 slotů, dekódování čtyř s hledanými zápasy a výpočet Race. Neměřil jsem delší kariéru,
Windows ani počítač se dvěma jádry.

## Testy

- `test_gen2_finals_ahead.py` (20): poškozený a smazaný řádek před i po validaci,
  cizí vlastník, neplatný slot, ztracený a pomalý proces, málo paměti, `verify`,
  Restore na stejně dlouhou historii, Replay bez práce navíc, zavření kariéry
  a skuteční potomci. V CI také na Windows a ARM.
- Navazující testy archivu a Finals: 71 prošlo.
- Nezávislé review nenašlo chybu v integritě. Osm připomínek k paměti, ukončování
  a zbytečné práci je vyřešených, u macOS jen popisem: bez levného údaje o volné
  paměti se tam nic nevaliduje předem.

## Můj komentář

Celková práce zůstává stejná, jen se přesunula na volné jádro. Na počítači
s jedním jádrem se proto nezmění nic. Doporučuji zapnout spolu s `ARCHIVE_FACTS`,
až společný kandidát projde akceptací.
