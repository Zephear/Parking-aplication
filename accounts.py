"""M1: authentication, activation and ownership."""
import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone
from functools import wraps
from flask import abort, g, redirect, render_template, request, session, url_for
from psycopg2.extras import RealDictCursor
from werkzeug.security import check_password_hash

def normalize_plate(value):
    value = re.sub(r'\s+', '', value).upper()
    if not re.fullmatch(r'[A-Z0-9-]{1,15}', value):
        raise ValueError('Neplatná EČV.')
    return value

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not g.user:
            return redirect(url_for('login'))
        return fn(*args, **kwargs)
    return wrapped

def admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapped(*args, **kwargs):
        if g.user['rola'] != 'admin': abort(403)
        return fn(*args, **kwargs)
    return wrapped

def owned_vehicle(cur, vid, uid):
    cur.execute('SELECT * FROM vozidlo WHERE id=%s AND pouzivatel_id=%s AND aktivne', (vid,uid))
    row=cur.fetchone()
    if not row: abort(404)
    return row

def issue_activation(cur, uid):
    token=secrets.token_urlsafe(32)
    cur.execute("INSERT INTO activation VALUES(%s,%s,now()+interval '1 day',NULL)", (hashlib.sha256(token.encode()).hexdigest(),uid))
    cur.execute("INSERT INTO outbox(user_id,kind,body) VALUES(%s,'activation',%s)", (uid,'Simulovaný e-mail: /aktivacia/'+token))
    cur.execute("INSERT INTO notification_setting(user_id,threshold,channel) VALUES(%s,80,'email') ON CONFLICT(user_id) DO NOTHING",(uid,))

def install(app, db):
    @app.before_request
    def load_user():
        g.user=None
        if session.get('uid'):
            with db() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute('SELECT id,meno,email,telefon,rola FROM pouzivatel WHERE id=%s AND aktivny', (session['uid'],))
                g.user=cur.fetchone()

    @app.route('/login',methods=['GET','POST'])
    def login():
        error=None
        if request.method=='POST':
            with db() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute('SELECT * FROM pouzivatel WHERE email=%s FOR UPDATE', (request.form.get('email','').strip().lower(),))
                u=cur.fetchone(); now=datetime.now(timezone.utc)
                if u and u['locked_until'] and u['locked_until']>now:
                    error='Účet je dočasne blokovaný (15 minút).'
                elif u and check_password_hash(u['heslo_hash'],request.form.get('heslo','')) and u['aktivny']:
                    cur.execute('UPDATE pouzivatel SET failures=0,locked_until=NULL WHERE id=%s',(u['id'],))
                    from capacity import assign_for_user
                    assign_for_user(cur,u['id'])
                    session.clear(); session['uid']=u['id']; session['csrf']=secrets.token_urlsafe(32)
                    return redirect(url_for('profile'))
                elif u and not u['aktivny'] and check_password_hash(u['heslo_hash'],request.form.get('heslo','')):
                    session['pending_activation_uid']=u['id']
                    error='Účet ešte nie je aktivovaný. Otvorte simulovaný aktivačný e-mail nižšie a potvrďte aktiváciu.'
                else:
                    if u:
                        failures=(0 if u['locked_until'] and u['locked_until']<=now else u['failures'])+1
                        cur.execute('UPDATE pouzivatel SET failures=%s,locked_until=%s WHERE id=%s',(failures,now+timedelta(minutes=15) if failures>=5 else None,u['id']))
                    error='Neplatné prihlasovacie údaje alebo neaktívny účet.'
        return render_template('login.html',error=error)

    @app.route('/registracia/aktivacia',methods=['GET','POST'])
    def registration_activation():
        # A signed registration session or a correct password identifies this
        # account. Never expose the shared administrative outbox to visitors.
        uid=session.get('pending_activation_uid')
        if not uid: abort(403)
        with db() as conn,conn.cursor() as cur:
            cur.execute('SELECT aktivny FROM pouzivatel WHERE id=%s FOR UPDATE',(uid,))
            user=cur.fetchone()
            if not user: abort(404)
            if user[0]:
                session.pop('pending_activation_uid',None)
                return redirect(url_for('login'))
            cur.execute("SELECT body FROM outbox WHERE user_id=%s AND kind='activation' ORDER BY id DESC LIMIT 1",(uid,))
            mail=cur.fetchone(); path=mail[0].split(': ',1)[1] if mail else None
            valid=False
            if path and path.startswith('/aktivacia/'):
                digest=hashlib.sha256(path.rsplit('/',1)[1].encode()).hexdigest()
                cur.execute('SELECT 1 FROM activation WHERE token_hash=%s AND user_id=%s AND used_at IS NULL AND expires_at>now()',(digest,uid))
                valid=bool(cur.fetchone())
            if request.method=='POST' and not valid:
                issue_activation(cur,uid)
                cur.execute("SELECT body FROM outbox WHERE user_id=%s AND kind='activation' ORDER BY id DESC LIMIT 1",(uid,))
                path=cur.fetchone()[0].split(': ',1)[1];valid=True
        return render_template('registration_activation.html',activation_path=path if valid else None)

    @app.post('/logout')
    def logout():
        session.clear()
        return redirect(url_for('login'))

    @app.route('/aktivacia/<token>',methods=['GET','POST'])
    def activate(token):
        if request.method=='GET': return render_template('activate.html')
        with db() as conn,conn.cursor() as cur:
            cur.execute('UPDATE activation SET used_at=now() WHERE token_hash=%s AND used_at IS NULL AND expires_at>now() RETURNING user_id',(hashlib.sha256(token.encode()).hexdigest(),))
            row=cur.fetchone()
            if not row: abort(400)
            cur.execute('UPDATE pouzivatel SET aktivny=true WHERE id=%s',(row[0],))
        if session.get('pending_activation_uid')==row[0]: session.pop('pending_activation_uid',None)
        return redirect(url_for('login'))

    @app.route('/profil',methods=['GET','POST'])
    @login_required
    def profile():
        with db() as conn,conn.cursor(cursor_factory=RealDictCursor) as cur:
            if request.method=='POST':
                phone=request.form.get('telefon','').strip()
                if not phone or len(phone)>30: abort(400)
                cur.execute('UPDATE pouzivatel SET telefon=%s WHERE id=%s',(phone,g.user['id']))
                return redirect(url_for('profile'))
            cur.execute('SELECT * FROM vozidlo WHERE pouzivatel_id=%s AND aktivne ORDER BY id',(g.user['id'],))
            return render_template('profile.html',vehicles=cur.fetchall())

    @app.post('/vozidlo')
    @login_required
    def add_vehicle():
        plate=normalize_plate(request.form.get('evc',''))
        with db() as conn,conn.cursor() as cur:
            cur.execute('INSERT INTO vozidlo(pouzivatel_id,evc) VALUES(%s,%s)',(g.user['id'],plate))
        return redirect(url_for('profile'))

    @app.post('/vozidlo/<int:vid>/delete')
    @login_required
    def delete_vehicle(vid):
        from capacity import lock
        with db() as conn,conn.cursor(cursor_factory=RealDictCursor) as cur:
            lock(cur); owned_vehicle(cur,vid,g.user['id'])
            cur.execute("SELECT 1 FROM rezervacia WHERE vozidlo_id=%s AND stav IN ('potvrdena','prebieha') UNION ALL SELECT 1 FROM capacity_hold WHERE vehicle_id=%s AND active",(vid,vid))
            if cur.fetchone(): abort(409)
            # Soft deletion preserves all foreign keys and historical ownership.
            cur.execute('UPDATE vozidlo SET aktivne=false WHERE id=%s',(vid,))
        return redirect(url_for('profile'))

    @app.get('/admin/outbox')
    @admin_required
    def activation_outbox():
        with db() as conn,conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute('SELECT id,user_id,kind,body,channel,created_at FROM outbox ORDER BY id DESC LIMIT 100')
            return render_template('records.html',title='Simulovaný outbox (iba správca)',rows=cur.fetchall())
