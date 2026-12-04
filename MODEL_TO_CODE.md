# Skutočné mapovanie AM / UC → kód → DB → test

Jeden modulárny Flask proces, spoločná PostgreSQL; nejde o mikroslužby. Tabuľka rozlišuje Application Component (M), Application Function (Python funkcia), Application Service (zmluva) a Data Object (tabuľky). ArchiMate vzťah: Component → Assignment → Function → Realization → Service → Serving → používateľ/správca. Access označuje R/W tabuľky; Flow sú konkrétne vstupy/výstupy nižšie. Pôvodné diagramy W1/W2 ani slovník F01–F31 sa týmto súborom neprečíslujú.

| Komponent / služba / UC | Skutočné funkcie | Vstup → výstup | Data Object (R/W) | Automatizované dôkazy |
|---|---|---|---|---|
| M1 Register používateľov; overiť identitu a vlastníctvo; UC.01–03 | app.py registracia, pouzivatelia; accounts.py install → login, activate, profile, add_vehicle, delete_vehicle; login_required, admin_required, owned_vehicle, issue_activation | email/heslo/token/uid/vid → relácia, oprávnenie alebo 400/403/404 | pouzivatel, vozidlo, activation, outbox, notification_setting | TC_01, TC_02, TC_03 P/N; csrf_owner_http; duplicate_migration_atomic |
| M2 Správa rezervácií; rezervovať a spravovať; UC.05/06/08/10 | reservations.py offer, own_reservation, replace_vehicle, history; booking.py install → rezervacia, platba, potvrdenie, cancel_reservation, change_vehicle, reservation_history | identita/vozidlo/interval/quote_id/operácia → ID, detail, história, stav | quote, capacity_hold, rezervacia, platba, refund | TC_05/06/08/10 P/N; adjacent_replacement; immediate; noshow_half_refund |
| M3 Správa kapacity; overovať merania a interval; UC.04/05/11 | capacity.py lock, available, physical, observe; simulation.py occupancy; migrations/003_integrity.sql cross_capacity_guard | interval/vozidlo/meranie UUID/čas → voľné intervaly, fyzické stavy/% alebo neoverené | parkovacie_miesto, sensor_event, sensor_state, capacity_hold, rezervacia | TC_04 P/N; last_slot_race (nezávislé DB spojenia); stale_quote_and_cross_hold; sensor_order_dedup |
| M4 Platby a tarify; vypočítať ponuku, simulovať úhradu/refund; UC.05/07/08/13 | pricing.py cena, coefficient, validate_interval, create_version; payments.py confirm, cancel, settle_refund; simulation.py admin | sadzba/sekundy/aktuálna fyzická obsadenosť → pevná cena/verzia/TTL; quote_id/výsledok → rezervácia a platba; storno → refund | tarifa, tariff_version, quote, rezervacia, platba, refund, debt | TC_07/08/13 P/N; time_DST_price_bands; TTL_and_expired_hold; database_guards; rollback; refund_limits; old_migration |
| M5 Riadenie prejazdu; simulovaný vstup/výstup; UC.11/12 | passage.py event, no_show; simulation.py admin | EČV/rid/smer/stage/UUID → povolenie, potvrdenie otvorenia, až potom entry_at/exit_at, samostatný doplatok | passage_event, rezervacia, sensor_state, debt, tariff_version, outbox | TC_11/12 P/N; exit_current_tariff_and_pending; noshow_half_refund |
| M6 Správa upozornení; nastaviť a simulovať odoslanie; UC.09 | notifications.py configure, dispatch; simulation.py notifications, admin; accounts.py issue_activation | uid/prah 0–100/email alebo push/aktuálny physical údaj → nastavenie a simulated outbox; dedup 60 min | notification_setting, outbox, sensor_state | TC_09 P/N; sensor_order_dedup |

## Dôležité invarianty

- Vlastník rezervácie sa odvodzuje cez vozidlo.pouzivatel_id. Prevody vozidiel na inú osobu nie sú implementované. Vyradenie vozidla je soft delete, história ostáva.
- quote uchováva rate, coefficient, occupancy, interval, version_id, expires_at a UUID request_id (id). capacity_hold je samostatný objekt; podpísaný token obsahuje len quote_id a identitu. quote aj tariff_version sú nemenné.
- Servery používajú UTC, UI Europe/Bratislava. Intervaly [a,b) a [b,c) sa neprekrývajú. TTL a držanie sú 300 sekúnd, nezávislé kontroly pri potvrdení. Expirácia sa vyhodnocuje lenivo pod zámkom, nie falošným potvrdením platby.
- GiST EXCLUDE chráni miesto aj vozidlo pre potvrdena/prebieha a aktívne držania. Spoločný advisory lock a cross-table DB triggery chránia aj kombináciu rezervácia/držanie. Deferred trigger over_platbu vyžaduje pôvodnú úspešnú platbu aj po zrušení/prejazde; zamietnutá má odmietnutú platbu.
- Formula 1 = historické začaté hodiny; formula 2 = sekundy/3600 × sadzba × koeficient. História sa neprepočítava. Stavové prechody nemôžu zmeniť finančný snapshot.
- Refund odkazuje na úspešnú pôvodnú platbu; UNIQUE payment_id povoľuje iba jednu refundáciu, teda žiadne viacnásobné čiastkové refundácie/retry po declined. Pending → success/declined nemení pôvodnú platbu. Výjazd má aktuálny tarifný snapshot v debt; pri nedôveryhodnej obsadenosti pending_assessment.

## Dokončenie pre obhajobu W3 (aktuálna realizácia)

| Modul / UC | Funkcia / služba | Tabuľky | Overenie |
|---|---|---|---|
| M2/M3, UC.05/06/11, S.05/07 | capacity.available → capacity_peak; capacity.assign, assign_for_user; jobs.tick | rezervacia, capacity_hold, parkovacie_miesto, sensor_state | capacity_sweep_*, capacity_holds_race_and_no_early_slot, assignment_window_nearest_and_alternative |
| M3, UC.04/06, S.08/13 | simulation.occupancy; frontend/garage_plan.html (podlažie, súradnice, signál, vlastné pridelenie) | parkovacie_miesto floor/map_x/map_y/entry_distance, sensor_state | UC.04/06 a skutočný browser dôkaz |
| M4, UC.07/08, S.12/15 | credit.top_up, wallet_lock, debit, refund_credit; payments.confirm/cancel/settle_refund | wallet, credit_movement, platba.metoda, refund | credit_*; simulated_gateway_refund_does_not_create_credit |
| M4, UC.13, S.10 | pricing.validate_bands/create_version/coefficient; DB validate_tariff_bands | tariff_version.bands JSONB; immutable quote snapshot | custom_tariff_bands_snapshot_and_db_validation; TC-13 |
| M2/M3/M5, UC.11, S.20 | capacity.assign (alternatíva); payments.cancel(unavailable_refund=True) | rezervacia.miesto_id (voliteľné do pridelenia), refund | full_refund_when_arrival_has_no_safe_slot; assignment_unknown_signal_never_opens |
| M2/M3/M6, S.14/16/17 | jobs.tick, start_background; explicitne samostatný jobs.simulator_tick | task_event, scheduler_run, sensor_simulation, outbox | scheduler_*; explicit_sensor_simulation_only |

Typy prvkov ostávajú Application Component → Function → Service → Data Object ako v tabuľke vyššie. Aktualizácia: quote.slot_id a capacity_hold.slot_id sú pri novom procese NULL; rezervovaná je agregovaná intervalová kapacita. Po zaplatení môže rezervacia.miesto_id ostať NULL, čo je riadny stav „Miesto ešte nie je pridelené“. Finančný snapshot je nemenný, identita miesta sa môže bezpečne priradiť/nahradiť pred potvrdeným vjazdom. Staré záznamy zostávajú zachované.

`wallet` sa neaktualizuje aplikačným UPDATE: AFTER INSERT trigger denníka uzamkne projekciu, overí referencie a kontroluje nezáporný stav. Ledger je nemenný; UNIQUE chráni UUID, debit platby a refund. Deferred triggery vyžadujú pri úspešnej kreditnej platbe/refundácii príslušný pohyb.

Stavový model a náležitosti chybových vetiev: STATE_MODEL.md. Zvyšné rozdiely sa posudzujú podľa konkrétneho S/UC v FINAL_AUDIT.md; staré obmedzenia kreditu, pevného pásmovania a skorého pridelenia už nie sú aktuálne.

Doplnenie S.16: jobs.tick upozorní správcu cez simulated outbox na každú epizódu neovereného snímača raz, s task_event dedup kľúčom. Automatizovaný dôkaz: test_scheduler_stale_sensor_alert_once_per_episode. scheduler_run.notifications zahŕňa tieto správy aj threshold upozornenia.
