import os
import re
import time
import secrets
from contextlib import contextmanager
from decimal import DecimalException

import psycopg2
import psycopg2.extras
from flask import Flask, flash, redirect, render_template, request, url_for, session, g, abort
from werkzeug.security import generate_password_hash
from werkzeug.exceptions import HTTPException

app = Flask(__name__, template_folder="frontend")
app.secret_key = os.environ.get("SECRET_KEY")
if not app.secret_key or len(app.secret_key) < 32:
    raise RuntimeError("Set a stable SECRET_KEY of at least 32 characters")
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE") == "1",
                  MAX_CONTENT_LENGTH=64*1024)
from accounts import admin_required, issue_activation, normalize_plate
from accounts import install as install_accounts
install_accounts(app, db=lambda: db())
DATABASE_URL = os.environ['DATABASE_URL']


@contextmanager
def db():
    conn=psycopg2.connect(DATABASE_URL,connect_timeout=5,options='-c timezone=UTC')
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db():
    from manage import migrate
    migrate(DATABASE_URL)



def db_info():
    try:
        with db() as conn, conn.cursor() as cur:
            cur.execute("SELECT version()")
            ver = cur.fetchone()[0].split(",")[0]
        return True, ver
    except psycopg2.Error:
        return False, "Pripojenie sa nepodarilo. Skontrolujte konfiguráciu servera."


@app.route("/", methods=["GET", "POST"])
def registracia():
    if request.method == "POST":
        meno = request.form.get("meno", "").strip()
        email = request.form.get("email", "").strip().lower()
        telefon = request.form.get("telefon", "").strip()
        heslo = request.form.get("heslo", "")
        evc = re.sub(r"\s+", "", request.form.get("evc", "")).upper()

        chyby = []
        if not meno or len(meno)>100:
            chyby.append("Zadajte meno.")
        if len(email)>150 or not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            chyby.append("Zadajte platnú e-mailovú adresu.")
        if not telefon or len(telefon)>30:
            chyby.append("Zadajte telefónne číslo.")
        if len(heslo) < 8:
            chyby.append("Heslo musí mať minimálne 8 znakov.")
        if not re.fullmatch(r"[A-Z0-9-]{1,15}", evc):
            chyby.append("Zadajte aspoň jednu poznávaciu značku.")

        if not chyby:
            try:
                with db() as conn, conn.cursor() as cur:
                    cur.execute(
                        "INSERT INTO pouzivatel (meno, email, telefon, heslo_hash) "
                        "VALUES (%s,%s,%s,%s) RETURNING id",
                        (meno, email, telefon, generate_password_hash(heslo)),
                    )
                    uid = cur.fetchone()[0]
                    cur.execute("INSERT INTO vozidlo (pouzivatel_id, evc) VALUES (%s,%s)", (uid, evc))
                    issue_activation(cur, uid)
                session['pending_activation_uid'] = uid
                flash('Účet bol vytvorený. Pred prihlásením potvrďte aktiváciu cez simulovaný e-mail nižšie.', 'ok')
                return redirect(url_for("login"))
            except psycopg2.errors.UniqueViolation:
                chyby.append("Používateľ s týmto e-mailom už existuje.")
        for c in chyby:
            flash(c, "err")
    ok, info = db_info()
    return render_template("registracia.html", db_ok=ok, db_info=info)


@app.route("/pouzivatelia")
@admin_required
def pouzivatelia():
    with db() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(
            "SELECT p.id, p.meno, p.email, p.telefon, coalesce(w.balance,0) AS kredit, p.vytvoreny, "
            "string_agg(v.evc, ', ') AS evc "
            "FROM pouzivatel p LEFT JOIN vozidlo v ON v.pouzivatel_id = p.id LEFT JOIN wallet w ON w.user_id=p.id "
            "GROUP BY p.id,w.balance ORDER BY p.id DESC"
        )
        rows = cur.fetchall()
    ok, info = db_info()
    return render_template("pouzivatelia.html", rows=rows, db_ok=ok, db_info=info)


from booking import install
install(app, db)
from simulation import install as install_simulation
install_simulation(app,db)

@app.errorhandler(HTTPException)
def request_error(error):
    titles={400:'Neplatná požiadavka',403:'Prístup zamietnutý',404:'Záznam nie je dostupný',409:'Konflikt požiadavky'}
    message=error.description
    if error.code==404: message='Požadovaný záznam nie je dostupný.'
    if error.code==403: message='Táto funkcia je dostupná iba správcovi.'
    title='Žiadne voľné miesta' if 'Žiadne voľné miesta' in message else titles.get(error.code,'Požiadavka sa nepodarila')
    return render_template('vysledok.html',title=title,message=message,row=None),error.code

@app.errorhandler(ValueError)
def invalid_input(error):
    return render_template('vysledok.html',title='Neplatný vstup',message=str(error),row=None),400

@app.errorhandler(DecimalException)
def invalid_decimal(error):
    return render_template('vysledok.html',title='Neplatný vstup',message='Zadajte platnú číselnú hodnotu.',row=None),400

@app.errorhandler(psycopg2.IntegrityError)
def integrity_error(error):
    return render_template('vysledok.html',title='Konflikt údajov',message='Duplicitné údaje alebo konflikt rezervácie. Obnovte formulár.',row=None),409

@app.get('/healthz')
def health():
    ok,_=db_info()
    from pathlib import Path
    version=Path(__file__).with_name('VERSION').read_text(encoding='utf-8').strip()
    return {'status':'ok' if ok else 'unavailable','version':version,
            'commit':os.environ.get('RAILWAY_GIT_COMMIT_SHA',os.environ.get('APP_COMMIT','local'))},200 if ok else 503

@app.errorhandler(psycopg2.OperationalError)
def databaza_nedostupna(error):
    return render_template("vysledok.html", title="Databáza je nedostupná",
                           message="Skúste to neskôr. Kontaktujte správcu prototypu.", row=None), 503

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT",5000)), debug=False)
