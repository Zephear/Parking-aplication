# Audit dokončenia W3 pre obhajobu

Funkčné rozšírenia prešli 58 lokálnymi testami na PostgreSQL 17.8 (77.193 s). Nasadenie a cloudové overenie prebiehajú; táto fáza ich neoznačuje za hotové. Pôvodné požiadavky S.01–S.21 a UC.01–UC.13 ostávajú v REQUIREMENTS_BASELINE.md.

| Požiadavka | Skutočná implementácia | Stav / dôkaz |
|---|---|---|
| S.12 kredit | simulované top-up UUID, nemenný credit_movement, triggerom odvodený wallet, atómový debit a refund pôvodného spôsobu | implementované, credit_* testy vrátane súbehu |
| S.10 tarify | sadzba a editovateľné JSON pásma vo verzii; pokrytie 0–100 bez medzier/prekrytí; nemenné staré verzie | implementované; custom_tariff_bands_snapshot_and_db_validation |
| S.05/S.07 kapacita a neskoré miesto | capacity_peak vo všetkých podintervaloch vrátane holdov; DB lock/triggery + zachované GiST; miesto od T-60 iba pri prihlásení/priblížení, inak od T | implementované; sweep/race/assignment testy |
| S.08/S.13 plán | konkrétne demo miesta, floor/map_x/map_y/distance, fyzický stav, pridelenie a oddelený budúci interval | implementované; browser overenie sa dokončuje |
| S.20 blokované miesto | fyzicky overená alternatíva bez intervalového konfliktu; inak čakanie/plný refund | implementované; alternative/full_refund/unknown_signal testy |
| S.14/S.16/S.17 pozadie | tick každých 10 s: expirácie, assignment od T, podmienený no-show, upozornenia; review dedup; oddelený explicitný signal simulator | implementované; scheduler_* a explicit_sensor_simulation_only |
| Railway, migrácie/backup/persistencia | nové služby, SSL/extension overené, pre-migration backup získaný; ďalšie kroky prebiehajú | zatiaľ nie úplne overené |

## Zostávajúce presné rozdiely oproti pôvodnému rozsahu

- S.03/UC.03: profil mení telefón a vozidlá; editor mena/emailu a tokeny platobnej metódy chýbajú. Dôvod: školské úhrady sú simulované, nie napojenie brány. Táto časť požiadavky NIE JE splnená.
- S.11/UC.07: karta/Apple Pay/Google Pay sú nahradené výslovnou školskou simuláciou výsledku. Reálne brány NIE SÚ implementované, podľa odsúhlasených hraníc prototypu.
- S.07: poloha je explicitná simulácia vzdialenosti so súhlasom, nie GPS zariadenie. Služba prideľuje podľa skutočných demo súradníc/vzdialeností, nie geodetického plánu reálnej budovy.
- S.14/UC.09: e-mail/push majú simulated outbox; reálna doprava NIE JE implementovaná.
- S.16/S.20/S.21: kamera/snímače/rampa sú simulované. Reálne časové limity fyzických zariadení NIE SÚ preukázané funkčnými testami.
- S.21: pri neoverenej obsadenosti pri výjazde vzniká pending_assessment bez vymyslenej sumy; bezpečný výjazd je povolený. Neskorší administratívny uzáver tohto doplatku zatiaľ nemá samostatné UI.
- S.15: jedna refundácia na pôvodnú platbu; viacnásobné čiastkové refundácie/retry po declined nie sú podporované. Bežné storno a plná refundácia pri neprístupnom príchode sú implementované.
- E.05: produkčné retenčné lehoty a anonymizácia nie sú nastavené; na Railway sú iba syntetické dáta.

Dokumentovanie obmedzenia nie je dôkaz splnenia požiadavky. Mapa a stavový model sú MODEL_TO_CODE.md/STATE_MODEL.md; finálne cloudové fakty sa doplnia po vykonaní.
