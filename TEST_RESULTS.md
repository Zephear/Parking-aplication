# Reálne výsledky W3 — 04.12.2026

Testovaný commit: `54c2a29d5eeb8164a203e623b8388b5b9476216d`. Východisko: `828c5afbf13cff6cf7c667151f4df2b9f25e5980`.
Zdrojový digest: `be7102f424e1e2f44457fcb73cd87a8d601248d1524b0c09542a92cad2904d76` (manifest v evidence/source_manifest.json).

Príkaz: `python -m unittest discover -s tests -v`. Oddelená PostgreSQL `parking_w3_test`, Windows, Python 3.12.10, PostgreSQL 17.8, Flask 3.0.3, psycopg2-binary 2.9.9, Waitress 3.0.2. Dátum 04.12.2026, Europe/Bratislava; UTC časové značky v JSON dôkazoch.

**41 testov PASSED, 0 FAILED, 0 SKIPPED, 51.462 s, exit code 0.** Neupravený zlúčený stdout/stderr je `evidence/test_raw.log`; migračný stdout je kvôli bufferingu za unittest súhrnom. Výsledok patrí novému behu W3, nie historickému logu W2.

Po testovanom commite sa upravil iba generátor dokumentácie fyzického ERD (správne 0..1/1:N kardinality podľa nullable/UNIQUE) a vytvorili výsledkové artefakty; generátor bol spustený nad živou DB. Kód aplikácie a funkčných testov sa odvtedy nezmenil.

## 26 prípadov z pracovného PDF

PASSED nižšie znamená vykonaný konkrétny test-kейс v hraniciach simulátora. Neznamená úplné splnenie všetkých požiadaviek celého UC (napr. kredit v UC.07 nie je implementovaný).

| W3 test | Výsledok | Skutočný test v tests/test_booking.py |
|---|---|---|
| TC-01-P / UC.01 | PASSED | `test_TC_01_P_registration_activation` |
| TC-01-N / UC.01 | PASSED | `test_TC_01_N_duplicate` |
| TC-02-P / UC.02 | PASSED | `test_TC_02_P_login` |
| TC-02-N / UC.02 | PASSED | `test_TC_02_N_lockout` |
| TC-03-P / UC.03 | PASSED | `test_TC_03_P_profile` |
| TC-03-N / UC.03 | PASSED | `test_TC_03_N_foreign_vehicle` |
| TC-04-P / UC.04 | PASSED | `test_TC_04_P_physical` |
| TC-04-N / UC.04 | PASSED | `test_TC_04_N_stale` |
| TC-05-P / UC.05 | PASSED | `test_TC_05_P_booking` |
| TC-05-N / UC.05 | PASSED | `test_TC_05_N_full` |
| TC-06-P / UC.06 | PASSED | `test_TC_06_P_details` |
| TC-06-N / UC.06 | PASSED | `test_TC_06_N_foreign_detail` |
| TC-07-P / UC.07 | PASSED | `test_TC_07_P_idempotency` |
| TC-07-N / UC.07 | PASSED | `test_TC_07_N_decline` |
| TC-08-P / UC.08 | PASSED | `test_TC_08_P_cancel` |
| TC-08-N / UC.08 | PASSED | `test_TC_08_N_started` |
| TC-09-P / UC.09 | PASSED | `test_TC_09_P_notifications` |
| TC-09-N / UC.09 | PASSED | `test_TC_09_N_threshold` |
| TC-10-P / UC.10 | PASSED | `test_TC_10_P_history` |
| TC-10-N / UC.10 | PASSED | `test_TC_10_N_filters` |
| TC-11-P / UC.11 | PASSED | `test_TC_11_P_entry` |
| TC-11-N / UC.11 | PASSED | `test_TC_11_N_occupied` |
| TC-12-P / UC.12 | PASSED | `test_TC_12_P_exit` |
| TC-12-N / UC.12 | PASSED | `test_TC_12_N_safe_exit_debt` |
| TC-13-P / UC.13 | PASSED | `test_TC_13_P_tariff` |
| TC-13-N / UC.13 | PASSED | `test_TC_13_N_invalid_tariff` |

## Regresie

Ďalších 15 testov: TTL a uvoľnenie hold, susedné intervaly a výmena vozidla, CSRF/cudzia identita/HTTP úhrada, DB integrita, atómové odmietnutie duplicitnej migrácie, aktuálny výjazdový tarif a pending assessment, teraz, súbeh posledného miesta cez nezávislé DB spojenia, no-show a 50 % refund, migrácia W2 s historickou cenou 5 € za 61 minút, maximálna refundácia, rollback pri vložení rezervácie pred platbou, poradie signálov a outbox dedup, nedôveryhodná ponuka/cross-table hold, čas/DST/pásma.

## Ďalšie skutočne vykonané kontroly

| Kontrola | Výsledok / dôkaz |
|---|---|
| Edge/Playwright nad Waitress HTTP | PASSED; registrácia je overená automatizovane, browser scenáre login/admin/snímače/ponuka/úspech/odmietnutie/plná kapacita/storno/refund/prejazd a živý SQL; browser_run.json, browser_final.json |
| Backup → restore do novej DB | PASSED; 4 historické demo rezervácie a platby, rovnaký digest; backup_restore.json. Backup ostáva súkromne v .runtime/backups, nie v ZIP |
| PostgreSQL reštart | PASSED; database_before_restart.json a database_after_restart.json majú rovnaký digest 0dbe5220… |
| WSGI reštart a prihlásenie | PASSED; browser_final.json, zachované ID a stabilný kľúč |
| Schema-only restore + migrate no-op | PASSED; schema_restore.log EXIT_CODE=0, 5 verzií. Počiatočný problém search_path bol opravený; pôvodný neúspešný log ostal oddelený |
| Živá fyzická schéma | PASSED; 18 tabuliek a 25 FK v database_metadata.json a DATABASE_ERD.mmd. Finálnych 6 párov rezervácia/platba po ďalších browser odmietnutiach |
| Pôvodná DB používateľa na :5432 | BLOCKED — pripojenie s projektovými nastaveniami zlyhalo; žiadny reset, migrácia ani záloha tejto DB sa nevykonali |
| Externý hosting, verejná URL, vzdialený reštart/rollback | BLOCKED — nie je zvolený ani pripojený hosting |
| Kredit S.12 | BLOCKED — kniha pohybov nie je implementovaná |
| Neskoré pridelenie S.07 / skutočná mapa S.08 | BLOCKED — vedomé obmedzenia prototypu; skoré miesto a tabuľkový prehľad |
| Docker build/run | NOT RUN — Compose príkaz chýba, Docker daemon nie je dostupný; kontrola dostupnosti zlyhala |
| GitHub CI | NOT RUN — workflow pripravený, vzdialený beh sa nespustil |
| Reálne banky/zariadenia/e-mail/push | BLOCKED — mimo školského simulátora |

## Oddelené meranie odozvy

10 sekvenčných opakovaní na lokálnom Flask test client + obnovená PostgreSQL DB. Nezahŕňa sieť, renderovanie prehliadača, zaťaženie cloudu ani fyzické zariadenie. Surové vzorky: evidence/performance.json. Nie je to dôkaz splnenia produkčných SLA 3/5/10 sekúnd.

| Operácia | n | medián s | maximum s |
|---|---:|---:|---:|
| sensor_to_overview | 10 | 0.2378 | 0.3229 |
| quote | 10 | 0.0955 | 0.1252 |
| simulated_payment | 10 | 0.1715 | 0.2375 |

Otvorenie skutočnej rampy do 3 s: NOT RUN (žiadna fyzická rampa). Cloudové limity: BLOCKED. Funkčné PASSED ich nenahrádza.
