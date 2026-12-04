# Reálne výsledky W3 pre obhajobu — 04.12.2026

Verzia W3-defense-2; testovaný aplikačný commit `36387e3d8a000a7e08c50348eff6fc3f3700ea22`, vetva codex/w3-defense. Nasledujúci odovzdávací commit aktualizuje dokumentáciu/dôkazy a pomocné nástroje, nie aplikačnú logiku; skutočný runtime hash je na verejnom /healthz.

**59/59 PASSED, 0 FAILED, 0 SKIPPED, exit 0** lokálne na PostgreSQL 17.8 (106.106 s) a na samostatnej Railway PostgreSQL 18.7 (241.951 s). Príkaz: `python -m unittest discover -s tests -v`. Windows/Python 3.12.10/Flask 3.0.3/psycopg2 2.9.9/Waitress 3.0.2. Test DB vvdpark_w3_test je oddelená od demo DB railway. Raw stdout/stderr: evidence/defense/local_test_run.log a cloud_test_run.log. Migračný stdout môže byť za unittest súhrnom kvôli bufferingu.

[GitHub CI #4 — SUCCESS](https://github.com/Zephear/Parking-aplication/actions/runs/47375253178) vykonal rovnakých 59 testov na Linuxe/PostgreSQL 17. Raw decoded job log: evidence/defense/github_ci.log.

## 26 testových prípadov z pracovného PDF

PASS patrí konkrétnemu vykonanému scenáru v školskom simulátore, nie všetkým podpožiadavkám celého UC.

| W3 test | Lokálna PG17 | Railway PG18 | Automatizovaný test |
|---|---|---|---|
| TC-01-P / UC.01 | PASSED | PASSED | `test_TC_01_P_registration_activation` |
| TC-01-N / UC.01 | PASSED | PASSED | `test_TC_01_N_duplicate` |
| TC-02-P / UC.02 | PASSED | PASSED | `test_TC_02_P_login` |
| TC-02-N / UC.02 | PASSED | PASSED | `test_TC_02_N_lockout` |
| TC-03-P / UC.03 | PASSED | PASSED | `test_TC_03_P_profile` |
| TC-03-N / UC.03 | PASSED | PASSED | `test_TC_03_N_foreign_vehicle` |
| TC-04-P / UC.04 | PASSED | PASSED | `test_TC_04_P_physical` |
| TC-04-N / UC.04 | PASSED | PASSED | `test_TC_04_N_stale` |
| TC-05-P / UC.05 | PASSED | PASSED | `test_TC_05_P_booking` |
| TC-05-N / UC.05 | PASSED | PASSED | `test_TC_05_N_full` |
| TC-06-P / UC.06 | PASSED | PASSED | `test_TC_06_P_details` |
| TC-06-N / UC.06 | PASSED | PASSED | `test_TC_06_N_foreign_detail` |
| TC-07-P / UC.07 | PASSED | PASSED | `test_TC_07_P_idempotency` |
| TC-07-N / UC.07 | PASSED | PASSED | `test_TC_07_N_decline` |
| TC-08-P / UC.08 | PASSED | PASSED | `test_TC_08_P_cancel` |
| TC-08-N / UC.08 | PASSED | PASSED | `test_TC_08_N_started` |
| TC-09-P / UC.09 | PASSED | PASSED | `test_TC_09_P_notifications` |
| TC-09-N / UC.09 | PASSED | PASSED | `test_TC_09_N_threshold` |
| TC-10-P / UC.10 | PASSED | PASSED | `test_TC_10_P_history` |
| TC-10-N / UC.10 | PASSED | PASSED | `test_TC_10_N_filters` |
| TC-11-P / UC.11 | PASSED | PASSED | `test_TC_11_P_entry` |
| TC-11-N / UC.11 | PASSED | PASSED | `test_TC_11_N_occupied` |
| TC-12-P / UC.12 | PASSED | PASSED | `test_TC_12_P_exit` |
| TC-12-N / UC.12 | PASSED | PASSED | `test_TC_12_N_safe_exit_debt` |
| TC-13-P / UC.13 | PASSED | PASSED | `test_TC_13_P_tariff` |
| TC-13-N / UC.13 | PASSED | PASSED | `test_TC_13_N_invalid_tariff` |

## Ďalších 33 regresií

CSRF, vlastníctvo, UUID replay, TTL, DST, hranice, history guard, rollback medzi rezerváciou a platbou, migrácia W2/duplicitné identity a zachovanie starej sumy ostali. Nové testy: sweep všetkých podintervalov vrátane holdov/hraníc; nezávislé súbežné spojenia na poslednú kapacitu; kredit top-up/spend/refund replay a nezáporný stav; refund pôvodného spôsobu; JSON pásma a nemenná stará ponuka; 60 min assignment, bezpečná alternatíva, plný blocked refund; opakovaný tick/no-show/review, explicitný signál a upozornenie na každú epizódu poruchy raz. Úplné mená sú v raw logoch.

## Ďalšie skutočne vykonané overenia

| Kontrola | Výsledok / dôkaz |
|---|---|
| Verejný HTTPS Edge/Playwright | PASSED; 30 PNG, browser_run.json: kredit, tarify, kapacita, neskoré miesto, alternatíva, prejazdy, dva druhy refundácie a oddelené ukazovatele |
| Odlišné admin/demo heslá a seed | PASSED; demo heslo neotvorí admin účet; seed_roles.json dokazuje opakovateľnosť a odlišné hashované heslá |
| Cloud backup/restore | PASSED; backup_restore.json, rovnaké počty a SHA256 finančných záznamov v novej vvdpark_restore_test |
| Schema-only restore | PASSED; schema_restore.json, 23 tabuliek/6 verzií a ďalší migrate no-op v novej DB |
| DB aj WSGI reštart | PASSED; persistence_before/after.json, rovnaký finančný hash; pôvodná podpísaná HTTPS session ostala platná |
| Malá zmena → test → push → deploy → URL | PASSED; update_cycle.json, VERSION 1 → 2; 354.310 s vrátane overovaní medzi krokmi |
| Izolácia Railway projektu | PASSED; project_isolation.json: šesť pôvodných služieb nezmenilo deployment/source |
| Docker/WSGI/cloud | PASSED na Railway; lokálny Docker daemon sa nepoužil |

Počiatočný cloudový beh mal jednu FAILED časovú fixture: 61 s sa rátalo od začiatku pomalšieho setupu. Test sa opravil na posledný skutočný timestamp signálu +61 s a nasledujúce úplné behy prešli. Pôvodný neúspešný raw log ostal cloud_initial_fixture_failure.log a nie je vykázaný ako PASS. Doplnkový browser capture potreboval znovu vyplniť email po odmietnutom formulári; nejde o zlyhanie rolí.

## Merania a hranice dôkazu

https_timings.json: 10 sekvenčných HTTPS GETov každého endpointu, Windows klient → Railway EU, bez konkurenčného zaťaženia. Health median 0.103 s/max 0.234 s; obsadenosť median 0.092 s/max 0.124 s. Je to konkrétna vzorka, nie produkčné SLA ani čas fyzickej rampy. Staré performance.json je lokálne meranie staršieho kroku.

**NOT RUN / BLOCKED:** reálna brána/karta/Apple/Google Pay, fyzická kamera/rampa/snímače, GPS, reálna email/push doprava, produkčná retencia a hard real-time limity 3/5/10 s pri dohodnutom zaťažení. Tieto hranice sa nepočítajú medzi 59 PASSED. S.03 editor mena/emailu a tokeny platobnej metódy chýbajú; pozri FINAL_AUDIT.md. Opis obmedzenia neznamená splnenie požiadavky.
