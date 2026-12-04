# VVDPark W3 — overené Railway nasadenie

Verejná HTTPS URL: https://vvdpark-w3-production.up.railway.app
Verzia: W3-defense-2. Dátum overenia: 04.12.2026 (Europe/Bratislava; raw JSON používa UTC). Kódová revízia: 36387e3d8a000a7e08c50348eff6fc3f3700ea22. Nasledujúce dokumentačné commity nemenia aplikačnú logiku; skutočne nasadený hash sa vždy zobrazí na /healthz.

## Oddelené služby a rozsah oprávnení

Používateľ odsúhlasil projekt accomplished-vibrancy (3e8a6462-be7b-4b99-a132-ea063cfbe6e7), environment production. Nové služby: vvdpark-w3 (1cfdcfbb-7864-4763-bd18-93825f714ab7) a Postgres-iV_n (c10ce63a-c51f-4a61-862d-3814b17de781). Všetkých šesť pôvodných landing/CRM/bot/DB služieb má nezmenené deploymenty a source; dôkaz project_isolation.json. Žiadny plán/paid add-on sa neupgradoval; nové služby čerpajú existujúci účet podľa jeho tarifu/creditu. Služby nemajú naplánované zmazanie pred obhajobou.

GitHub: https://github.com/Zephear/Parking-aplication/tree/codex/w3-defense. Remote bol overený ako tento Flask/Jinja/PostgreSQL projekt, push aj CI prebehli. Source služby je pripnutý na túto vetvu; publikácia konkrétneho commitu sa vykoná explicitným deploy príkazom nižšie.

## Konfigurácia

Python 3.12, Waitress WSGI, PORT=8000, HTTPS ukončuje Railway proxy, COOKIE_SECURE=1, HttpOnly/SameSite=Lax, debug=False. Stabilný SECRET_KEY je iba v secrets. Demo a admin majú **rozdielne** stabilné DEMO_PASSWORD a ADMIN_PASSWORD, bez hodnôt v git/ZIP/reportoch. Účty: demo@example.invalid a admin@example.invalid. Heslá si vlastník načíta priamo v Railway Variables; ich hodnoty nezobrazujte na projektore.

DATABASE_URL ukazuje iba na novú internú DB. PostgreSQL 18.7, SSL=True a btree_gist 1.8 boli skutočne overené. sslmode=require šifruje spojenie s certifikátom poskytovateľa; nie je to overenie verejnou CA ako verify-full. Pôvodná lokálna DB na 5432 nebola resetovaná, migrovaná ani kopírovaná. Cloud obsahuje výlučne syntetické dáta.

Startup `python launch.py`: verzované migrácie so zálohou → idempotentný syntetický seed pri SEED_DEMO=1 → Waitress a periodická slučka. BACKUP_DIR=/backups je samostatný perzistentný volume webovej služby; databázová služba má vlastný dátový volume. Docker obsahuje pg_dump/pg_restore/psql 18 z oficiálneho PGDG repozitára, aby boli kompatibilné so serverom 18. Neopierame sa o starý railway.json; nastavenia konkrétnej služby sú scripts/railway_service.gql + railway_settings.json.

## Signály a obhajoba

Pri štarte seed nepridáva falošnú fyzickú obsadenosť. Správca v /admin výslovne zapína simulátor a volí signál occupied/free pre každé miesto. Zapnuté zariadenie opakuje tento istý signál každých 10 s, bez odvodzovania z rezervácií. Vypnutie po 60 s vedie k neoverenému stavu a jednorazovému upozorneniu správcu. Scheduler nemení senzor na voľný pri výjazde/no-show/storne. Na konci overenia správca explicitne nastavil oba demo signály na voľné, simulátor zapnutý.

Pred ukážkou: login admin → skontrolovať signály → login demo → kredit alebo brána → plánovaný interval (kapacita bez skorého miesta) → okamžitá rezervácia/pridelenie → simulované oddelené udalosti prejazdu → refund a denník. Pri neoverených signáloch sa cenová ponuka nevydá. Pri obsadenom cieli alternatíva, inak čakanie/plný refund. Kamera, rampa, doručovanie aj peniaze sú výslovné simulácie.

## SQL klient pre obhajobu

Import `pgadmin_servers.json` cez pgAdmin Tools → Import/Export Servers. Host autorack.proxy.rlwy.net, port 18069, maintenance DB railway, user postgres, SSL mode require. Heslo pre túto **novú** službu je PGPASSWORD v Railway Variables; do reportov ani screenshotov ho nekopírujte.

Bez pgAdmin: v PowerShell termináli tohto projektu spustite `scripts/show_cloud_database.ps1` po Railway CLI login. Súkromne načíta iba premenné novej DB, nezobrazuje heslo a otvorí lokálny read-only SQL klient na http://127.0.0.1:5002/tables. Ďalšie allowlist SELECTy: /reservations, /credit, /tariffs, /capacity, /refund_sources, /scheduler. Nie je to verejne publikovaný DB admin. Dôkazové SQL PNG pochádzajú z tohto klienta nad tou istou Railway DB, nie z nakreslených tabuliek.

## Update a rollback

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
git add <skontrolovane-subory>
git commit -m 'Popis overenej zmeny'
git push origin codex/w3-defense
$parkingCommit = git rev-parse HEAD
railway api --file scripts\railway_deploy.gql --raw-var serviceId=1cfdcfbb-7864-4763-bd18-93825f714ab7 --raw-var environmentId=fc179bcf-16da-4156-a26a-300ad1bab0da --raw-var "commitSha=$parkingCommit"
railway deployment list --service vvdpark-w3 --json
```

TEST_DATABASE_URL musí smerovať na oddelenú DB s koncovkou _test a nesmie byť DATABASE_URL aplikácie. Script scripts/release.py poskytuje test → backup/migrate → explicitný DEPLOY_ARGV_JSON gate; pg_dump pri priamom cloudovom migrate musí byť verzie 18. Praktický hostingový štart zabezpečuje migráciu/zálohu na serveri.

Cyklus VERSION W3-defense-1 → W3-defense-2 → test → commit/push → deploy → overenie verejného /healthz bol vykonaný za 354.310 s (5.91 min), vrátane overovaní medzi krokmi. Dôkaz update_cycle.json obsahuje predchádzajúci a nový hash, deployment ID a čas. Dodatočný dokladový commit môže meniť hash, verziu 2 a finančné snapshoty nemení.

Rollback kódu: tým istým deploy príkazom publikovať predchádzajúci overený kompatibilný SHA. Nepúšťať starý W2 init_db nad novou schémou. DB rollback: zastaviť zápisy a obnoviť dump do **novej** DB, overiť údaje, až potom prepnúť DATABASE_URL. Automatický deštruktívny down migration neexistuje.

## Skutočne overené zálohy, restore a reštart

Pred prvou migráciou bola získaná záloha samostatnej novej cloudovej DB. Po scenároch bol pg_dump custom-format z /backups/manual.dump obnovený do vvdpark_restore_test: 5 rezervácií, 5 platieb, 2 refundácie, 3 kreditné pohyby, 1 wallet a 2 verzie tarify; úplný finančný fingerprint zhodný. Následne sa ešte dokončil simulovaný gateway refund, čo je ďalšia zaznamenaná operácia, nie zmena historickej ceny. Zálohy obsahujú citlivé údaje a ostávajú súkromne mimo git/ZIP.

Schema-only export schema.sql z tejto DB bol importovaný do ďalšej novej vvdpark_schema_restore_test: 23 tabuliek, 6 migračných verzií a následný migrate bez čakajúcich zmien. ERD je odvodené z pg_catalog, nie z návrhu.

PostgreSQL aj web sa skutočne reštartovali. Finančný hash/counts sa zachovali a uložená podpísaná HTTPS session zostala platná; dôkaz persistence_before/after.json a PNG 20. Nie je to iba localhost curl.

Dokumentácia poskytovateľov: https://docs.railway.com/databases/postgresql ; https://www.postgresql.org/download/linux/debian/ ; https://docs.pylonsproject.org/projects/waitress/en/latest/reverse-proxy.html .
