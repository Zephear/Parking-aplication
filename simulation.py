"""Administrative UI for explicit hardware/payment/notification simulation."""
import uuid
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
    @app.get('/obsadenost')
    def occupancy():
        with db() as conn,conn.cursor(cursor_factory=RealDictCursor) as cur:
            rows,pct=physical(cur)
            cur.execute("SELECT count(*) AS n FROM rezervacia WHERE stav IN ('potvrdena','prebieha') AND zaciatok<=now() AND koniec>now()")
            reserved=cur.fetchone()['n']
        return render_template('occupancy.html',rows=rows,pct=pct,reserved=reserved)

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
                    # The canonical continuous bands are fixed and versioned by code.
                    if request.form.get('bands','0,30,70,90,100')!='0,30,70,90,100': raise ValueError('Pásma musia byť 0,30,70,90,100.')
                    create_version(cur,int(request.form['tariff']),request.form['rate'])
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
        return render_template('admin.html',rows=rows,pct=pct,tariffs=tariffs,refunds=refunds,events=events,debts=debts,event_id=str(uuid.uuid4()))
