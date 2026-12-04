"""Rezervacie: cela simulacia platby a pridelenie miesta v jednej transakcii."""
import math
import secrets
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import psycopg2
from psycopg2.extras import RealDictCursor
from flask import abort, redirect, render_template, request, session, url_for
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

ZONE = ZoneInfo('Europe/Bratislava')


from pricing import cena
from accounts import login_required
from flask import g

def miestny_cas(text):
    local = datetime.fromisoformat(text)
    if local.tzinfo is not None:
        raise ValueError('Použite miestny čas bez časového pásma.')
    aware = local.replace(tzinfo=ZONE)
    if aware.astimezone(timezone.utc).astimezone(ZONE).replace(tzinfo=None) != local:
        raise ValueError('Tento čas neexistuje pre prechod na letný čas.')
    if aware.utcoffset() != local.replace(tzinfo=ZONE, fold=1).utcoffset():
        raise ValueError('Nejednoznačný čas pri zmene času. Zvoľte iný čas.')
    return aware.astimezone(timezone.utc)


def install(app, db):
    def signer():
        return URLSafeTimedSerializer(app.secret_key, salt='rezervacia-v1')

    @app.before_request
    def csrf():
        session.setdefault('csrf', secrets.token_urlsafe(32))
        if request.method in ('POST','PUT','PATCH','DELETE') and not secrets.compare_digest(
            session['csrf'], request.form.get('csrf', '')
        ):
            abort(400, 'Neplatný formulár. Obnovte stránku.')

    @app.template_filter('skcas')
    def skcas(value):
        return value.astimezone(ZONE).strftime('%d.%m.%Y %H:%M')

    def result(title, message, status=200, row=None):
        return render_template('vysledok.html', title=title, message=message, row=row), status

    from reservations import offer, own_reservation, replace_vehicle, history
    from payments import confirm, cancel

    @app.route('/rezervacia', methods=['GET', 'POST'])
    @login_required
    def rezervacia():
        with db() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute('SELECT v.*,p.meno FROM vozidlo v JOIN pouzivatel p ON p.id=v.pouzivatel_id WHERE p.id=%s AND v.aktivne ORDER BY v.id',(g.user['id'],))
            vehicles=cur.fetchall()
            cur.execute('SELECT t.*,v.rate FROM tarifa t JOIN LATERAL(SELECT rate FROM tariff_version WHERE tarifa_id=t.id ORDER BY id DESC LIMIT 1)v ON true WHERE t.aktivna ORDER BY t.id')
            tariffs=cur.fetchall()
            error=None
            if request.method=='POST':
                try:
                    immediate=request.form.get('teraz')=='1'
                    start=datetime.now(timezone.utc) if immediate else miestny_cas(request.form['zaciatok'])
                    end=miestny_cas(request.form['koniec'])
                    q=offer(cur,g.user['id'],int(request.form['vozidlo']),int(request.form['tarifa']),start,end,immediate)
                    token=signer().dumps({'id':q['id'],'uid':g.user['id']})
                    return render_template('platba.html',token=token,amount=q['amount'],rate=q['rate'],factor=q['coefficient'],occupancy=q['occupancy'],version=q['version_id'],vehicle=next(v for v in vehicles if v['id']==q['vehicle_id']),start=q['starts_at'],end=q['ends_at'],free=1)
                except (ValueError, KeyError) as exc:
                    error=str(exc)
            return render_template('rezervacia.html',vozidla=vehicles,tarify=tariffs,error=error)

    @app.post('/platba')
    @login_required
    def platba():
        try:
            # DB expires_at is authoritative; old processed requests remain replayable.
            q=signer().loads(request.form.get('token',''))
            if q['uid']!=g.user['id']: abort(404)
            uuid.UUID(q['id'])
        except (BadSignature,KeyError,ValueError): abort(400,'Neplatná ponuka.')
        with db() as conn,conn.cursor(cursor_factory=RealDictCursor) as cur:
            rid=confirm(cur,g.user['id'],q['id'],request.form.get('rozhodnutie'),method=request.form.get('metoda','simulacia'))
        return redirect(url_for('potvrdenie',rid=rid))

    @app.get('/rezervacia/<int:rid>')
    @login_required
    def potvrdenie(rid):
        with db() as conn,conn.cursor(cursor_factory=RealDictCursor) as cur:
            row=own_reservation(cur,rid,g.user['id'])
            from capacity import assign
            assign(cur,rid,login_trigger=True)
            row=own_reservation(cur,rid,g.user['id'])
            cur.execute('SELECT * FROM refund WHERE payment_id=%s',(row['payment_id'],))
            refund=cur.fetchone()
            cur.execute('SELECT * FROM debt WHERE reservation_id=%s',(rid,))
            debt=cur.fetchone()
            from capacity import physical
            garage_rows,_=physical(cur)
        success=row['stav']!='zamietnuta'
        return render_template('vysledok.html',title='Detail rezervácie' if success and row['stav']!='potvrdena' else 'Rezervácia potvrdená' if success else 'Platba odmietnutá',message='Školská simulácia. Cena je nemenná; stav rezervácie: '+row['stav'],row=row,refund=refund,debt=debt,rows=garage_rows,assigned=row["miesto_id"])

    @app.post('/rezervacia/<int:rid>/cancel')
    @login_required
    def cancel_reservation(rid):
        with db() as conn,conn.cursor(cursor_factory=RealDictCursor) as cur: cancel(cur,rid,g.user['id'])
        return redirect(url_for('potvrdenie',rid=rid))

    @app.post('/rezervacia/<int:rid>/unavailable-refund')
    @login_required
    def unavailable_refund(rid):
        with db() as conn,conn.cursor(cursor_factory=RealDictCursor) as cur:
            cancel(cur,rid,g.user['id'],unavailable_refund=True)
        return redirect(url_for('potvrdenie',rid=rid))

    @app.post('/rezervacia/<int:rid>/arrival')
    @login_required
    def arrival(rid):
        if request.form.get('consent')!='1' or not 0<=int(request.form.get('distance','9999'))<=500: abort(400)
        from capacity import assign
        with db() as conn,conn.cursor(cursor_factory=RealDictCursor) as cur:
            own_reservation(cur,rid,g.user['id'])
            if assign(cur,rid,login_trigger=True) is None: abort(409,'Miesto zatiaľ nie je pripravené. Čakajte alebo žiadajte plnú refundáciu.')
        return redirect(url_for('potvrdenie',rid=rid))

    @app.post('/rezervacia/<int:rid>/vehicle')
    @login_required
    def change_vehicle(rid):
        with db() as conn,conn.cursor(cursor_factory=RealDictCursor) as cur: replace_vehicle(cur,rid,g.user['id'],int(request.form['vozidlo']))
        return redirect(url_for('potvrdenie',rid=rid))

    @app.get('/historia')
    @login_required
    def reservation_history():
        with db() as conn,conn.cursor(cursor_factory=RealDictCursor) as cur:
            rows=history(cur,g.user['id'],request.args)
        return render_template('history.html',rows=rows)
