"""Administrative UI for explicit hardware/payment/notification simulation."""
import uuid
import json
from datetime import datetime,timezone
from flask import g,request,render_template,redirect,url_for,abort
from psycopg2.extras import RealDictCursor
from accounts import admin_required,login_required
from capacity import physical,observe,lock
from pricing import create_version
from notifications import configure,dispatch
from passage import event,no_show
from payments import settle_refund

def install(app,db):
    @app.route('/kredit',methods=['GET','POST'])
    @login_required
    def credit():
        from credit import top_up,wallet_lock
        with db() as conn,conn.cursor(cursor_factory=RealDictCursor) as cur:
            if request.method=='POST':
                top_up(cur,g.user['id'],request.form.get('request_id'),request.form.get('amount'))
                return redirect(url_for('credit'))
            balance=wallet_lock(cur,g.user['id'])
            cur.execute('SELECT * FROM credit_movement WHERE user_id=%s ORDER BY id DESC',(g.user['id'],)); movements=cur.fetchall()
        return render_template('credit.html',balance=balance,movements=movements,request_id=str(uuid.uuid4()))

    @app.get('/obsadenost')
    def occupancy():
        with db() as conn,conn.cursor(cursor_factory=RealDictCursor) as cur:
            rows,pct=physical(cur)
            future_free=None
            if request.args.get('start') and request.args.get('end'):
                from booking import miestny_cas
                from pricing import validate_interval
                from capacity import available
                start,end=miestny_cas(request.args['start']),miestny_cas(request.args['end'])
                validate_interval(start,end)
                future_free=len(available(cur,start,end))
            cur.execute("SELECT count(*) AS n FROM rezervacia WHERE stav IN ('potvrdena','prebieha') AND zaciatok<=now() AND koniec>now()")
            reserved=cur.fetchone()['n']
        return render_template('occupancy.html',rows=rows,pct=pct,reserved=reserved,future_free=future_free)

    @app.get('/obsadenost/stav')
    def occupancy_status():
        # Refresh only the read-only panel; never replace the surrounding form.
        with db() as conn,conn.cursor(cursor_factory=RealDictCursor) as cur:
            rows,pct=physical(cur)
            cur.execute("SELECT count(*) AS n FROM rezervacia WHERE stav IN ('potvrdena','prebieha') AND zaciatok<=now() AND koniec>now()")
            reserved=cur.fetchone()['n']
        return app.response_class(render_template('occupancy_live.html',rows=rows,pct=pct,reserved=reserved),headers={'Cache-Control':'no-store'})

    @app.route('/upozornenia',methods=['GET','POST'])
    @login_required
    def notifications():
        with db() as conn,conn.cursor(cursor_factory=RealDictCursor) as cur:
            if request.method=='POST': configure(cur,g.user['id'],request.form.get('threshold'),request.form.get('channel'))
            cur.execute('SELECT * FROM notification_setting WHERE user_id=%s',(g.user['id'],)); setting=cur.fetchone()
            cur.execute("SELECT body,channel,created_at FROM outbox WHERE user_id=%s AND kind='occupancy' ORDER BY id DESC",(g.user['id'],))
            return render_template('notifications.html',setting=setting,rows=cur.fetchall())

    @app.route('/admin',methods=['GET','POST'])
    @admin_required
    def admin():
        with db() as conn,conn.cursor(cursor_factory=RealDictCursor) as cur:
            if request.method=='POST':
                action=request.form.get('action')
                if action=='sensor':
                    lock(cur)
                    observe(cur,str(uuid.UUID(request.form['event_id'])),int(request.form['slot']),request.form.get('occupied')=='1',datetime.now(timezone.utc))
                    dispatch(cur)
                elif action=='tariff':
                    raw=request.form.get('bands','')
                    try: bands=json.loads(raw) if raw else None
                    except json.JSONDecodeError: raise ValueError('Pásma musia byť platné JSON pole from/to/factor.')
                    create_version(cur,int(request.form['tariff']),request.form['rate'],bands)
                elif action=='simulator':
                    lock(cur)
                    cur.execute('INSERT INTO sensor_simulation(slot_id,enabled,occupied) VALUES(%s,%s,%s) ON CONFLICT(slot_id) DO UPDATE SET enabled=excluded.enabled,occupied=excluded.occupied',(int(request.form['slot']),request.form.get('enabled')=='1',request.form.get('occupied')=='1'))
                    from jobs import simulator_tick
                    simulator_tick(cur)
                elif action=='tick':
                    from jobs import tick
                    tick(cur)
                elif action=='passage': event(cur,str(uuid.UUID(request.form['event_id'])),int(request.form['rid']),request.form['plate'],request.form['direction'],request.form['stage'],request.form.get('extra_paid')=='1')
                elif action=='no_show': no_show(cur,int(request.form['rid']))
                elif action=='refund': settle_refund(cur,int(request.form['refund']),request.form.get('success')=='1')
                elif action=='notify': dispatch(cur)
                elif action=='slot':
                    lock(cur); slot=int(request.form['slot'])
                    cur.execute("SELECT 1 FROM rezervacia WHERE miesto_id=%s AND stav IN ('potvrdena','prebieha') UNION ALL SELECT 1 FROM capacity_hold WHERE slot_id=%s AND active",(slot,slot))
                    if cur.fetchone(): abort(409,'Miesto má rezerváciu alebo držanie.')
                    cur.execute('UPDATE parkovacie_miesto SET aktivne=%s WHERE id=%s',(request.form.get('active')=='1',slot))
                else: abort(400)
                return redirect(url_for('admin'))
            rows,pct=physical(cur)
            cur.execute('SELECT * FROM tariff_version ORDER BY id DESC'); tariffs=cur.fetchall()
            cur.execute('SELECT * FROM refund ORDER BY id DESC'); refunds=cur.fetchall()
            cur.execute('SELECT * FROM passage_event ORDER BY created_at DESC LIMIT 50'); events=cur.fetchall()
            cur.execute('SELECT * FROM debt ORDER BY id DESC'); debts=cur.fetchall()
            cur.execute('SELECT * FROM sensor_simulation ORDER BY slot_id'); simulations=cur.fetchall()
            cur.execute('SELECT * FROM scheduler_run ORDER BY id DESC LIMIT 10'); runs=cur.fetchall()
        return render_template('admin.html',rows=rows,pct=pct,tariffs=tariffs,refunds=refunds,events=events,debts=debts,simulations=simulations,runs=runs,event_id=str(uuid.uuid4()))
