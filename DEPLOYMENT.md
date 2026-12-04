# Nasadenie W3 pre obhajobu — stav prípravy

Cieľ odsúhlasený používateľom: Railway projekt accomplished-vibrancy. Menia sa iba nové služby vvdpark-w3 (1cfdcfbb-7864-4763-bd18-93825f714ab7) a Postgres-iV_n (c10ce63a-c51f-4a61-862d-3814b17de781); pôvodné CRM/landing/bot/DB služby sa nemenia. Žiadny upgrade tarifu ani platený doplnok nebol pripojený. Používa sa existujúci účet/credit a jeho agentový limit.

Aplikácia: Docker Python 3.12/Waitress, PORT=8000, HTTPS cez Railway proxy, stabilný SECRET_KEY v secrets, COOKIE_SECURE=1, interná samostatná DATABASE_URL so sslmode=require. Railway PostgreSQL 18.7 potvrdila SSL=True a dostupné btree_gist. Poskytovateľ používa vlastný certifikát: require šifruje spojenie, neposkytuje overenie verejnou CA ako verify-full. Pôvodná lokálna DB sa neresetuje ani neimportuje.

Startup `python launch.py`: migrácie so zálohou v perzistentnom /backups → explicitný syntetický seed (SEED_DEMO=1) → WSGI a 10 s periodické úlohy. Stabilné demo heslo je iba v Railway secrets; seed existujúce heslá neprepisuje. Signály sa nezapínajú seedom; správca ich musí výslovne nastaviť v /admin.

GitHub source: Zephear/Parking-aplication, branch codex/w3-defense. Railway nastavenia sa aplikujú iba na vyššie uvedený nový serviceId cez scripts/railway_service.gql + scripts/railway_settings.json. Starý railway.json sa nepoužíva. CI obsahuje skutočné PostgreSQL testy; stav konkrétneho behu a výsledky nasadenia sa doplnia po overení verejného URL.

Z lokálneho terminálu: git push origin codex/w3-defense → Railway GitHub deploy; sledovanie `railway deployment list --service vvdpark-w3 --json`, `railway logs --service vvdpark-w3`. /healthz uvádza verziu VERSION a RAILWAY_GIT_COMMIT_SHA. Rollback: redeploy predchádzajúceho overeného commitu; pri databázovej havárii obnoviť backup do novej samostatnej DB a prepnúť DATABASE_URL po kontrole údajov. Starý W2 kód nespúšťať nad W3 DB.

Verejná URL, konkrétny commit, backup/restore, reštart a aktualizačný cyklus: overovanie prebieha; nie sú zatiaľ vykázané ako dokončené. Finálne výsledky budú v evidence/defense a TEST_RESULTS.md.
