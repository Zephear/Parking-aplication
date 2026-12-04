# Nasadenie VVDPark W3

Stav 04.12.2026: overené lokálne Windows / Waitress / PostgreSQL 17.8. Verejná URL: **žiadna**. Externý deploy, verejný reštart a vzdialený rollback nie sú vykonané. Verziu testovaného zdrojového stromu identifikuje `evidence/test_environment.json`.

## Čo potrebujeme od vlastníka hostingu

Vyberte existujúci projekt/account s Python 3.12 alebo Docker web service a trvalou PostgreSQL 16/17. Poskytnite prístup cez prihlásený účet/integráciu alebo vykonajte nižšie uvedené kroky sami. Potrebné sú práva na nasadenie, environment secrets, migrácie a zálohu, HTTPS URL a PostgreSQL s btree_gist a SSL. Heslá neposielajte do chatu. Na vytvorenie platených zdrojov treba osobitne odsúhlasený rozpočet; žiadne neboli vytvorené.

## Prvý release

1. Rozbaľte čistý ZIP / checkout konkrétneho commitu. `pip install -r requirements.txt`. Zabezpečte pg_dump kompatibilný s verziou servera (PG_DUMP alebo PATH).
2. V secrets nastavte stabilný náhodný SECRET_KEY (aspoň 32 znakov), DATABASE_URL vrátane `sslmode=verify-full` a CA podľa poskytovateľa, PORT dodaný hostingom a COOKIE_SECURE=1. Waitress nepodporuje TLS priamo; HTTPS ukončuje dôveryhodná proxy hostingu. `serve.py` pre toto nastavenie generuje https URL bez dôvery k ľubovoľným forwarded hlavičkám.
3. `python manage.py preflight` skontroluje btree_gist a SSL spojenie. Tento príkaz treba spustiť na zvolenom hostingu; lokálny nešifrovaný test nie je potvrdenie cloudovej kompatibility. Následne `python manage.py duplicates`.
4. Zabezpečte perzistentný/externý chránený adresár pre zálohy: `python manage.py migrate --backup-dir /secure/backups`. Migrácie sú transakčné a serializované; backup obsahuje citlivé údaje, nikdy ho nepridávajte do git/ZIP. Pri použití release fázy Procfile nastavte trvalé umiestnenie záloh alebo ich po vytvorení bezpečne archivujte mimo efemérneho kontajnera.
5. Iba pre demo nastavte DEMO_PASSWORD a spustite `python manage.py seed`; potom premennú odstráňte. Nikdy neseedujte reálnych ľudí. Správca je `admin@example.invalid`. Pri existujúcom účte seed neprepíše heslo.
6. Štart: `python serve.py`; WSGI objekt je aj `app:app`. Migráciu nespúšťajte v každom workeri ani pri HTTP požiadavke. `/healthz` vracia stav DB a verziu W3, bez secrets. Debug je vypnutý.
7. Otestujte HTTPS URL z iného zariadenia/prehliadača: registrácia/aktivácia, login, owner isolation, dva čerstvé simulated signály, úspech/odmietnutie platby, plná kapacita, refundácia a bezpečný prejazd. Snímky a logy musia patriť konkrétnej publikovanej verzii.
8. Reštartujte web aj DB službu so zachovaním persistent storage; porovnajte ID a finančné sumy. Zapíšte URL, commit, dátum a výsledok. Nenechávajte automatické zmazanie služby pred prezentáciou.

## Aktualizácia jedným postupom

V prostredí s oddeleným TEST_DATABASE_URL (`*_test`) a DATABASE_URL aplikácie:

```sh
python scripts/release.py
```

Skript vykoná unittest → migrate so zálohou → voliteľný explicitný provider príkaz v `DEPLOY_ARGV_JSON` (JSON pole argv, bez shellu). Napríklad použite skutočný CLI príkaz svojho projektu, až po overení oprávnení. Bez neho skončí lokálna brána a výslovne oznámi chýbajúci deploy. Vytvorenie CI workflow nie je dôkaz úspešného CI behu. Pred aktualizáciou commitnite overenú zmenu a zapíšte hash; po deploy overte novú verziu na URL. Repetícia malá zmena → test → commit → cloud deploy → verejná URL/dĺžka: **BLOCKED – hosting nie je pripojený**.

## Rollback

Pri zmene iba kódu znovu nasaďte predchádzajúci overený commit/image. Migrácie W3 sú dopĺňajúce; nevracajte kód W2 nad W3 DB, pretože starý init_db by preinštaloval staré triggery. Pri DB havárii zastavte zápisy, obnovte `pg_restore --no-owner --dbname=NOVÁ_DB before_w3_....dump`, overte SELECTy a až potom prepnite DATABASE_URL. Obnovenie cez existujúcu DB môže zahodiť nové údaje; automatický down migration preto neposkytujeme. Lokálne obnovenie zálohy aj reštart boli overené, cloudový rollback nie.

## Staré účty

Migrácia zachová heslo aj identitu, ale aktivny=false neobíde potvrdenie vlastníka. Po overení správca v dôveryhodnej konzole zavolá `accounts.issue_activation(cur, user_id)` v transakcii. Odkaz sa uloží do súkromného simulated outboxu; neposkytujte ho verejným cudzím používateľom. Ak starý účet nemá platný hash hesla (historický TEST seed), vytvorte nový syntetický demo účet alebo vykonajte riadený reset po overení vlastníctva; migrácia heslo nenahrádza.

## Overené / neoverené

Lokálne: 18 tabuliek, 25 FK; backup/restore, schema-only restore a zachovanie finančného digestu po reštarte. Pôvodná databáza na porte 5432 nebola dostupná s nastaveniami projektu a nebola migrovaná ani zálohovaná. Jej aktualizácia vyžaduje správnu DATABASE_URL, následne migrate so zálohou. Testovací klaster na porte 55433 je oddelený a dostupný iba na loopback; jeho trust konfigurácia nie je konfiguráciou hostingu.

Dokumentácia: [Waitress proxy/HTTPS](https://docs.pylonsproject.org/projects/waitress/en/latest/reverse-proxy.html), [PostgreSQL SSL](https://www.postgresql.org/docs/17/libpq-ssl.html), [btree_gist](https://www.postgresql.org/docs/17/btree-gist.html).
