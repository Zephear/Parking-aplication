# VVDPark W3 — Flask / Jinja / PostgreSQL

Rozšírenie existujúceho projektu, nie nová aplikácia. Platby, refundácie, snímače, kamera, rampa a doručovanie sú **školské simulátory**. Verejný hosting zatiaľ NIE JE nasadený. Úplný audit: `FINAL_AUDIT.md`; výsledky: `TEST_RESULTS.md`; model: `MODEL_TO_CODE.md`.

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
.\.venv\Scripts\python.exe manage.py seed
Remove-Item Env:DEMO_PASSWORD
```

Vytvorí syntetické účty `demo@example.invalid` a `admin@example.invalid`, ich vlastné vozidlá, dve demo miesta a tarifu. Opakovanie **nemení heslá existujúcich účtov**. Seed nevymýšľa aktuálne signály. Správca v `/admin` odošle meranie pre každé aktívne miesto; po 60 s bez signálu ponuka nebude dostupná. Pri prezentácii obnovujte merania ručne cez jasne označený simulátor.

## Použitie

`/login` → vlastný `/profil` → `/rezervacia` → päťminútová ponuka + samostatné držanie kapacity → úspech/odmietnutie simulovanej platby → vlastný detail a `/historia`. Cena používa skutočné sekundy a Decimal ROUND_HALF_UP na centy. Bratislava v UI, UTC v spojeniach s DB; DST nejednoznačnosti sa odmietajú.

`/obsadenost` je verejný tabuľkový prehľad reálnych demo miest, obnovuje sa každých 5 s; nejde o mapu garáže. `/admin` je iba pre správcu: snímače, nové verzie sadzby, jednotlivé kroky prejazdu, refundácie, no-show a simulated outbox. Aktivácia e-mailu sa potvrdzuje POSTom s CSRF; odkaz je dostupný iba správcovi v outboxe. `/upozornenia` nastavuje fyzický ukazovateľ a email/push, bez reálnej dopravy.

Miesto sa prideľuje vopred (obmedzenie S.07). Obsadený alebo neoverený cieľ pri vjazde znamená čakanie, nie fiktívne voľné miesto. Priebeh recognition → permission → opened → passage má štyri samostatné udalosti. Až passage zapisuje entry_at/exit_at. Prekročenie ostáva samostatným dlhom; pri neoverených snímačoch pri výjazde vznikne pending_assessment a bezpečný výjazd ostane povolený.

## Automatizované testy

Vytvorte **samostatnú testovaciu DB s názvom končiacim `_test`**; testy zmažú iba jej schému public. Nepoužívajte prezentačnú DB. URL nesmie byť rovnaká ako DATABASE_URL.

```powershell
$env:TEST_DATABASE_URL='postgresql://USER:PASSWORD@127.0.0.1:5432/parking_w3_test'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Bez TEST_DATABASE_URL testy odmietnu pokračovať. Testy používajú skutočnú PostgreSQL, nie SQLite. `requirements-dev.txt` pridáva Playwright na reprodukciu browser dôkazov. Výsledky starých W2 testov v `OVERENIE.md`, `tests/realny_vysledok.txt` a pôvodné `screenshots/` sú výlučne historické. Nové dôkazy sú v `evidence/`.

## Hosting / Linux

Pozri `DEPLOYMENT.md`: rovnaké requirements, environment DATABASE_URL/SECRET_KEY/PORT, `python manage.py migrate` pred `python serve.py`, HTTPS cez hosting proxy a COOKIE_SECURE=1. `python scripts/release.py` vykoná test → backup/migrate → voliteľný provider deploy argv. Bez nakonfigurovaného deploy výslovne vypíše, že hosting nebol nasadený. GitHub CI je pripravené, ale jeho vzdialený beh ešte nebol spustený.

Docker: `docker compose up --build`; kontajner webu pred WSGI spustením zavolá migrácie. Demo seed je stále explicitný. Docker build/run v tejto relácii NEBOL overený. Existujúci dbdata volume nikdy neodstraňujte cez `down -v`.

## Schéma a zachovanie histórie

`migrations/001_w2.sql` je pôvodná schéma, 002–005 sú zmeny W3. `schema.sql` je schema-only export zo skutočnej PostgreSQL 17.8 vrátane záznamov verzií migrácií, určený pre prázdnu DB. Na existujúcej DB používajte iba migrate. `schema_a_testovacie_udaje.sql` je historický W2 artefakt, nie aktuálny W3 deploy. Aktuálny diagram je odvodený z metadát DB v `evidence/DATABASE_ERD.mmd`.
