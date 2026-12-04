# Fakty pre aktualizáciu finálneho PDF W3

Dátum: 04.12.2026. Aplikácia: https://vvdpark-w3-production.up.railway.app, verzia W3-defense-2. Zachované Python/Flask/Jinja/PostgreSQL; jeden modulárny proces M1–M6, nie mikroservisy. Zdrojová vetva: https://github.com/Zephear/Parking-aplication/tree/codex/w3-defense . Presný nasadený commit: verejný /healthz; finálny odovzdaný commit je v ZIP_AUDIT.json vedľa ZIPu.

## Nahradiť pôvodné plánované/zatiaľ neimplementované časti

- M4 / S.12: nemenný denník credit_movement, odvodený wallet, explicitné simulované dobitie s UUID, atómový debit a refund do pôvodného spôsobu platby. Súbeh a opakovanie nemôžu spôsobiť druhé čerpanie ani záporný zostatok.
- M4 / S.10: nové verzie sadzby a editovateľných JSON pásiem obsadenosti; server aj DB zakazujú medzery/prekrytia/nekladné faktory. Pôvodné quote/verzie a potvrdené sumy sú nemenné.
- M2/M3 / S.05/07: najskôr rezervácia celkovej intervalovej kapacity. capacity_peak používa všetky časové hranice potvrdených/prebiehajúcich intervalov a platných holdov. Konkrétne miesto je do neskorého pridelenia NULL. DB triggery + advisory lock nahrádzajú pôvodnú per-place ochranu agregovanej kapacity; GiST na vozidle a pridelenom mieste ostal.
- M3 / S.08/13: plán konkrétnych demo miest s podlažím, polohou, vzdialenosťou od vjazdu a fyzickým stavom; vlastné pridelenie má rámik. Budúca intervalová dostupnosť je samostatný ukazovateľ.
- M5 / S.20: pri blokovanom mieste sa skúša fyzicky overená bezpečná alternatíva. Bez nej čakanie alebo plná refundácia aj pri príchode. Vjazd na obsadené/neoverené miesto sa nepovolí.
- M2/M3/M6 / S.14/16/17: periodické spracovanie každých 10 s — expirácie, pridelenie od začiatku, podmienený no-show, upozornenia a jednorazový dohľad nad poruchou snímača. Neistý no-show vytvorí manuálny review. Opakovanie úlohy neduplikuje akcie. Signál mení iba výslovné ovládanie simulátora, nikdy stav rezervácie/scheduler.

## Dáta, nasadenie a dôkazy

Samostatné nové Railway služby vvdpark-w3 a Postgres-iV_n v používateľom zvolenom accomplished-vibrancy. Pôvodné šesť služieb aj stará lokálna DB ostali nedotknuté. Žiadny upgrade tarifu ani platený doplnok. PostgreSQL 18.7, SSL, btree_gist, 23 fyzických tabuliek/30 FK, 6 verzií migrácií. schema.sql + evidence/defense/DATABASE_ERD.md sú zo skutočnej DB.

Reálne vykonané: pozitívne/negatívne TC pre UC.01–13, regresie kreditu/súbehu/holdov/pásiem/role/TTL/DST/migrácií/rollbacku/prejazdov/periodických úloh; úplné výsledky a počty sú TEST_RESULTS.md. GitHub CI raw log je evidence/defense/github_ci.log. Nevydávať PASS konkrétneho testu za úplné splnenie všetkých požiadaviek UC.

Backup/restore zachoval finančný hash; schema-only restore má 23 tabuliek a migrate no-op. Reštart webu aj PostgreSQL zachoval údaje a existujúcu podpísanú session. Cyklus malá zmena VERSION → test → push → deploy → verejná URL je zdokumentovaný v update_cycle.json. Nové skutočné PNG 01–30 sú v evidence/defense/screenshots; popisy v SCREENSHOTS.md. Staré W2/počiatočné W3 snímky nesmú nahradiť tieto dôkazy.

## Čo nenazývať plne splneným

S.03: editor mena/e-mailu a reálne tokeny platobnej metódy chýbajú; profil mení telefón/vlastné vozidlá. S.11, S.14, S.16, S.20/21: reálne brány, doprava e-mail/push a fyzický hardvér nie sú pripojené; ide o schválené školské simulátory. Poloha je explicitná simulácia vzdialenosti so súhlasom, nie GPS zariadenie. Časové limity skutočných zariadení/produkčného zaťaženia nepreukazujú funkčné testy. Scheduler má 10 s interval, nejde o hard real-time. Pending assessment pri neoverenom výjazdovom doplatku zatiaľ nemá samostatné dokončovacie UI. Produkčná retencia/anonymizácia nie je nakonfigurovaná; cloud má len syntetické dáta. Podrobné presné odchýlky sú FINAL_AUDIT.md.

ID S.01–S.21 a UC.01–UC.13 sa nemenia. Pôvodné ArchiMate/UML PDF a slovník F01–F31 neboli prepisované: aktualizovať podľa skutočných MODEL_TO_CODE.md a STATE_MODEL.md. Farba v diagrame nenahrádza typ AM prvku.

Finálne počty: 59/59 testov lokálne (106.106 s), 59/59 Railway PostgreSQL 18.7 (241.951 s), 59/59 GitHub CI. Update cyklus 354.310 s (5.91 min vrátane overovaní medzi krokmi). Nová kontrola S.16 deduplikuje upozornenie správcu raz na epizódu neovereného snímača.
