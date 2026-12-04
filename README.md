# VVDPark W3 — Flask / Jinja / PostgreSQL

Rozšírenie existujúceho projektu, nie nová aplikácia. Platby, refundácie, snímače, kamera, rampa a doručovanie sú **školské simulátory**. Verzia pre obhajobu W3 pridáva kreditný denník, editovateľné pásma, intervalovú kapacitu bez skorého miesta, plán garáže a periodické spracovanie. Aktuálny stav hostingu a URL sú v DEPLOYMENT.md. Úplný audit: `FINAL_AUDIT.md`; výsledky: `TEST_RESULTS.md`; model: `MODEL_TO_CODE.md`.

## Windows / VS Code

Otvorte tento koreň projektu (app.py, booking.py, schema.sql), Python 3.12 a PostgreSQL 16/17 s dostupným btree_gist. Príkazy vykonávajte v termináli tohto priečinka.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:DATABASE_URL = 'postgresql://USER:PASSWORD@127.0.0.1:5432/parking'
$env:SECRET_KEY = (python -c "import secrets; print(secrets.token_hex(32))")
# Tento kľúč bezpečne uložte do konfigurácie prostredia a používajte aj po reštarte.
$env:PG_DUMP = 'D:\sql\bin\pg_dump.exe' # alebo vlastná cesta / pg_dump v PATH
.\.venv\Scripts\python.exe manage.py duplicates
.\.venv\Scripts\python.exe manage.py migrate
$env:PORT='5000'
$env:COOKIE_SECURE='0' # iba lokálne HTTP
.\.venv\Scripts\python.exe serve.py
```

Migrácia pred zmenou automaticky vytvorí custom-format backup do `.runtime/backups`. Ak záloha zlyhá, migrácia neprebehne. Normalizované duplicity migráciu zastavia, údaje nemaže. Výpis `duplicates` ukazuje skupiny ID, nie osobné údaje. Existujúce účty zostanú neaktívne: správca musí po overení vlastníka vydať aktivačný odkaz (pozri DEPLOYMENT.md). Heslá starých platných účtov sa nemenia. W2 seed s `!test-account-no-login` zámerne nemá prihlasovateľné heslo.

`python app.py` je iba lokálny vývojový server, debug=False. Pre bežný beh použite `serve.py` / Waitress. WSGI import nespúšťa migrácie ani seed.

## Bezpečný demo seed

Do samostatnej prezentačnej DB, až po migrácii:

```powershell
$env:DEMO_PASSWORD = 'ZVOLTE_VLASTNE_NAHODNE_HESLO_12_PLUS'
$env:ADMIN_PASSWORD = 'INE_NAHODNE_ADMIN_HESLO_12_PLUS'
.\.venv\Scripts\python.exe manage.py seed
Remove-Item Env:DEMO_PASSWORD
```

Vytvorí syntetické účty `demo@example.invalid` a `admin@example.invalid`, ich vlastné vozidlá, dve demo miesta a tarifu. Opakovanie **nemení heslá existujúcich účtov**. Seed nevymýšľa aktuálne signály. Správca v `/admin` odošle meranie pre každé aktívne miesto; po 60 s bez signálu ponuka nebude dostupná. Pri prezentácii obnovujte merania ručne cez jasne označený simulátor.

## Použitie

`/login` → vlastný `/profil` → `/rezervacia` → päťminútová ponuka + samostatné držanie kapacity → úspech/odmietnutie simulovanej platby → vlastný detail a `/historia`. Cena používa skutočné sekundy a Decimal ROUND_HALF_UP na centy. Bratislava v UI, UTC v spojeniach s DB; DST nejednoznačnosti sa odmietajú.

`/obsadenost` je verejný plán skutočných demo miest s podlažím, polohou, stavom a oddelenou dostupnosťou budúceho intervalu; obnovuje sa každých 5 s. Pridelené miesto je zvýraznené v detaile. `/admin` je iba pre správcu: snímače, nové verzie sadzby, jednotlivé kroky prejazdu, refundácie, no-show a simulated outbox. Aktivácia e-mailu sa potvrdzuje POSTom s CSRF; odkaz je dostupný iba správcovi v outboxe. `/upozornenia` nastavuje fyzický ukazovateľ a email/push, bez reálnej dopravy.

Kapacita sa rezervuje bez konkrétneho miesta. Miesto sa prideľuje najskôr 60 minút pred začiatkom pri prihlásení alebo výslovnej simulácii priblíženia do 500 m so súhlasom; inak pri začiatku periodickou úlohou. Obsadený alebo neoverený cieľ pri vjazde znamená čakanie, nie fiktívne voľné miesto. Priebeh recognition → permission → opened → passage má štyri samostatné udalosti. Až passage zapisuje entry_at/exit_at. Prekročenie ostáva samostatným dlhom; pri neoverených snímačoch pri výjazde vznikne pending_assessment a bezpečný výjazd ostane povolený.

## Automatizované testy

Vytvorte **samostatnú testovaciu DB s názvom končiacim `_test`**; testy zmažú iba jej schému public. Nepoužívajte prezentačnú DB. URL nesmie byť rovnaká ako DATABASE_URL.

```powershell
$env:TEST_DATABASE_URL='postgresql://USER:PASSWORD@127.0.0.1:5432/parking_w3_test'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Bez TEST_DATABASE_URL testy odmietnu pokračovať. Testy používajú skutočnú PostgreSQL, nie SQLite. `requirements-dev.txt` pridáva Playwright na reprodukciu browser dôkazov. Výsledky starých W2 testov v `OVERENIE.md`, `tests/realny_vysledok.txt` a pôvodné `screenshots/` sú výlučne historické. Nové dôkazy sú v `evidence/`.

## Hosting / Linux

Pozri `DEPLOYMENT.md`: rovnaké requirements, environment DATABASE_URL/SECRET_KEY/PORT, `python manage.py migrate` pred `python serve.py`, HTTPS cez hosting proxy a COOKIE_SECURE=1. `python scripts/release.py` vykoná test → backup/migrate → voliteľný provider deploy argv. Bez nakonfigurovaného deploy oznámi, že tento beh nepublikoval novú verziu. GitHub CI skutočne vykonal 59 testov; dôkaz ci_status.json a github_ci.log v evidence/defense.

Docker: `docker compose up --build`; kontajner webu pred WSGI spustením zavolá migrácie. Demo seed je stále explicitný. Docker build a WSGI beh boli overené na Railway; lokálny Docker daemon sa nepoužil. Existujúci dbdata volume nikdy neodstraňujte cez `down -v`.

## Schéma a zachovanie histórie

`migrations/001_w2.sql` je pôvodná schéma, 002–006 sú zmeny W3 vrátane dokončenia pre obhajobu. `schema.sql` je schema-only export zo skutočnej Railway PostgreSQL 18.7 vrátane záznamov verzií migrácií, určený pre prázdnu DB. Na existujúcej DB používajte iba migrate. `schema_a_testovacie_udaje.sql` je historický W2 artefakt, nie aktuálny W3 deploy. Aktuálny diagram je odvodený z metadát DB v `evidence/DATABASE_ERD.mmd`.

## Kredit, tarify a pozadie — dokončenie pre obhajobu

`/kredit` umožňuje explicitné simulované dobitie s UUID idempotencie a zobrazuje nemenný denník. `wallet` je kontrolovaná projekcia denníka; zostatok nemôže klesnúť pod nulu. Platba má metódu simulacia alebo kredit. Úspešná refundácia kreditnej platby vráti kredit do toho istého účtu; refundácia brány nevytvára kredit. Opakovanie požiadavky nespôsobí ďalší pohyb.

Správca vytvára novú nemennú verziu sadzby aj JSON pásiem `{from,to,factor}`. Pásma musia v uvedenom poradí pokryť celé 0–100 bez medzier/prekrytí, faktory sú kladné. Horný bod patrí nasledujúcemu pásmu okrem 100, ktorý patrí poslednému. Staré verzie/ponuky/sumy sa nemenia.

DB `capacity_peak` počíta maximálnu súbežnú záťaž zo všetkých hraníc intervalov, vrátane platných holdov. GiST zostáva pre vozidlo a pridelené miesto; DB triggery spolu so spoločným zámkom chránia agregovanú kapacitu aj zápisy mimo aplikácie. Miesto s prebiehajúcim vozidlom nie je prideľované ďalšiemu vodičovi ani po plánovanom konci. Pri neprístupnom cieli sa skúsi bezpečná alternatíva, inak čakanie/plná refundácia.

`serve.py` spúšťa jednu lokálnu periodickú slučku (10 s); viac procesov súbeh serializuje cez DB. Tick expiruje holdy, pri začiatku prideľuje, overuje no-show a vyhodnocuje upozornenia. Opakovanie nevytvára ďalšiu refundáciu/no-show/rovnaké upozornenie. Pri neistote vznikne jediná výzva správcovi. **Scheduler nemení fyzický signál.** Oddelený explicitný simulátor iba opakuje správcom zapnutý occupied/free signál; vypnutie spôsobí po 60 s neoverený stav. Pri spustení sú signály vypnuté.

Použite `python launch.py` pre hosting: migrácia so zálohou → voliteľný syntetický seed → WSGI a pozadie. BACKUP_DIR na hostingu smeruje na perzistentný `/backups`. PostgreSQL klient musí podporovať hlavnú verziu servera; Docker obsahuje klienta 18. Pôvodná lokálna DB sa nepoužíva na obhajobu.

Na Railway majú demo a admin rozdielne stabilné heslá v DEMO_PASSWORD / ADMIN_PASSWORD, bez hodnôt v git/ZIP. Lokálny read-only SQL klient pre túto DB: `scripts/show_cloud_database.ps1`; pgAdmin import `pgadmin_servers.json` (heslo načítajte súkromne z Railway, nie zo screenshotu). Aktuálne dôkazy obhajoby sú výhradne v `evidence/defense/`; pôvodné evidence/ a screenshots/ zachovávajú staršie overenia a nesmú nahradiť nové dôkazy.
