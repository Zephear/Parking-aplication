# Finálny audit obhajobovej W3 verzie — 04.12.2026

Verejná URL: https://vvdpark-w3-production.up.railway.app, W3-defense-2. 59/59 testov lokálne, 59/59 v Railway PostgreSQL 18.7 a GitHub CI prešli. Pôvodné ID S.01–S.21 a UC.01–13 ostávajú zachované. Tvrdenie o konkrétnom PASS nenahrádza chýbajúcu externú/produkčnú časť požiadavky.

| Bod pokračovania | Skutočná implementácia a dôkaz | Stav |
|---|---|---|
| Kredit S.12 | credit.py, nemenný denník, triggerom odvodený wallet, atómový debit a refund pôvodného spôsobu; credit_* a PNG 03/10/24/27 | implementované a overené |
| Tarify S.10 | editovateľné JSON pásma 0–100 bez medzier/prekrytí v nemennej verzii; DB + server validácia; staré quote/sumy nemení; PNG 06/25 | implementované a overené |
| Kapacita S.05/07 | capacity_peak vo všetkých podintervaloch vrátane platných holdov, global lock/DB triggery; GiST zostali pre vozidlo/pridelené miesto; sweep/race testy | implementované a overené; produkčné SLA zvlášť |
| Neskoré miesto S.07 | do pridelenia NULL; najskôr T-60 pri prihlásení/priblížení so súhlasom, inak od T v ticku; physical free/nearest/tie label | implementované a overené; simulovaná poloha, 10 s tick |
| Plán S.08/13 | konkrétne demo miesta, floor/coordinates/distance, signál a vlastné pridelenie; budúca intervalová dostupnosť oddelene | implementované a overené; PNG 05/11/18/19 |
| Blokované miesto S.20 | overená bezpečná alternatíva; inak čakanie/plný refund aj pri príchode; PNG 12/15/16/27 | implementované a overené |
| Periodické hold/no-show/notifications | jobs.tick každých 10 s, review pri neistote, dedup refund/no-show/threshold/fault epizódy; scheduler_* | implementované a overené |
| Žiadny vymyslený fyzický signál | oddelený explicitný simulator_tick opakuje iba správcom nastavené occupied/free; rezervácia/scheduler signál nemenia; PNG 14/17 | implementované a overené |
| Baseline/model/stavy/ERD | ID zachované; MODEL_TO_CODE/STATE_MODEL; schema.sql a ERD zo živej DB, 23 tabuliek a 30 FK | aktualizované |
| Oddelená cloud DB bez resetu lokálnej | nové service ID c10ce63a…; iba syntetické dáta, žiadny import starej lokálnej DB | vykonané |
| Migrácie/backup/restore/persistencia | 6 verzií, backup_restore/schema_restore/persistence JSON, finančný hash zhodný a session platná | vykonané |
| SQL klient na obhajobu | pgadmin_servers.json bez hesla; show_cloud_database.ps1; skutočné allowlist SELECT PNG 22–29 | pripravený a skutočne použitý |
| GitHub remote/commit/push/CI | Zephear/Parking-aplication, codex/w3-defense; raw CI log a ci_status.json | vykonané |
| Railway cieľ a oddelené služby | používateľ vybral accomplished-vibrancy; nové vvdpark-w3/Postgres-iV_n; project_isolation.json potvrdzuje všetkých 6 pôvodných služieb bez zmeny deployment/source | vykonané |
| Existujúci tarif/credit | žiadny upgrade ani platený doplnok; iba požadované nové služby/volumes v existujúcom účte; bez automatického zmazania | dodržané |
| Secrets/WSGI/HTTPS/migrácie/URL | stabilný SECRET_KEY, odlišné admin/demo heslá, Secure cookies, /backups volume, PostgreSQL SSL=True, verejný /healthz | nastavené a overené |
| Testy/reštart/update cyklus | 59/59 v oboch DB a CI; skutočný DB+web restart; VERSION 1→2/test/push/deploy/URL v update_cycle.json | vykonané |
| Výstupy | čistý git archive ZIP, URL/commit, raw logy, aktuálna schéma, 30 PNG a W3_CHANGES_FOR_PDF.md | pripravené |

## Presné zostávajúce rozdiely (nie plne splnené)

| Požiadavka | Realizované správanie | Chýbajúca časť a dôvod |
|---|---|---|
| S.03 / UC.03 | vlastný telefón, vozidlá, vyradenie bez aktívnej rezervácie, bezpečná výmena | editor mena/emailu a tokeny platobnej metódy nie sú implementované; školský rozsah sa sústreďuje na parkovací proces a simulovanú bránu |
| S.01 / S.11 / UC.01/07 | aktivácia, úhrada/odmietnutie, credit a refund sú reálne uložené v DB | e-mail aktivácie a karta/Apple/Google Pay sú výslovné simulácie, nie externé integrácie; odsúhlasené hranice prototypu |
| S.07 | neskoré priradenie podľa vzdialenosti demo miest; priblíženie 0–500 m so súhlasom | poloha je výslovná simulácia, nie GPS zariadenie; tick každých 10 s nie je hard real-time presne v T |
| S.08 | skutočný demo plán dvoch miest na podlaží 0 | nie geodetická mapa skutočnej garáže; používateľ žiadal demo plán |
| S.14 / UC.09 | periodické vyhodnotenie a dedup email/push simulated outbox | reálna doprava email/push nie je pripojená; školský simulátor |
| S.16/S.20/S.21 | explicitné merania/poruchy, jednorazové upozornenie správcu, 4 oddelené udalosti prejazdu, bezpečný výjazd | fyzické zariadenia nie sú pripojené; nemožno dokazovať ich odozvu funkčným PASS |
| S.05/13/16/20/21 limity | konkrétne lokálne/cloudové vzorky v TEST_RESULTS | produkčné 3/5/10 s pri dohodnutom zaťažení a reálnych rozhraniach nie sú preukázané; nezamieňať s testovou dobou |
| S.17 | tick prepadne po T+15 iba bez entry a pri overenom voľnom pridelenom mieste, inak dedup manuálny review | po výpadku procesu sa vykoná až po reštarte; bez dôveryhodného dôkazu miesto nevyčistí |
| S.21 | samostatný doplatok podľa aktuálneho tarifu; pri neoverenom vstupe pending_assessment bez vymyslenej sumy, výjazd povolený | pending assessment zatiaľ nemá samostatné dokončovacie UI |
| S.15 | jedna refundácia na pôvodnú platbu, 100/50 % a plný unavailable refund, pending→success/declined | viacnásobné čiastkové refundácie/retry po declined nie sú podporované |
| E.05 | role/vlastníctvo a syntetické údaje | produkčná retencia a anonymizácia nie sú nakonfigurované; cloud nie je určený pre reálne osobné údaje |

## Súlad a korekcie dôkazov

Východisko 828c5af zodpovedalo pracovným problémom W3. Dostupný starší Parking-aplication-main.zip sa líšil; žiadny archív (1).zip sa nenašiel. AGENTS.md v projekte ani predkoch nebol. Pôvodná lokálna DB na 5432 sa nemenila; testy používajú oddelený klaster/DB. História formula_version=1 ostala bez prepočtu; nové sumy sú formula 2.

Počiatočný cloudový test stale fixture zlyhal kvôli sieťovej dobe setupu; opravil sa odpočet od posledného merania, nasledujúci celý beh prešiel. Raw neúspešný log ostal oddelený. Staré W2 a počiatočné W3 snímky sú historické; aktuálne dôkazy sú len evidence/defense. Samotné napísanie obmedzenia sa nikde nepočíta ako splnenie jeho chýbajúcej časti.

Pôvodné PDF/ArchiMate diagramy a slovník F01–F31 sa neprepisovali. W3_CHANGES_FOR_PDF.md poskytuje fakty na ich aktualizáciu podľa skutočných MODEL_TO_CODE.md/STATE_MODEL.md. Finálne PDF nie je súčasťou tejto implementačnej požiadavky.
