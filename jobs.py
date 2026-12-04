"""Idempotent periodic lifecycle tasks. Never invents a physical signal."""
import logging,threading,uuid
from datetime import datetime,timezone
from psycopg2.extras import RealDictCursor
from werkzeug.exceptions import Conflict
from capacity import lock,assign,physical
from passage import no_show
from notifications import dispatch

def tick(cur,now=None):
    now=now or datetime.now(timezone.utc)
    cur.execute('SELECT pg_advisory_xact_lock(7624102)')
    cur.execute('UPDATE capacity_hold SET active=false WHERE active AND expires_at<=%s',(now,)); expired=cur.rowcount
    cur.execute("SELECT id FROM rezervacia WHERE stav='potvrdena' AND zaciatok<=%s AND koniec>%s ORDER BY zaciatok,id",(now,now))
    for r in cur.fetchall(): assign(cur,r['id'],now)
    cur.execute("SELECT id FROM rezervacia WHERE stav='potvrdena' AND entry_at IS NULL AND zaciatok<=%s-interval '15 minutes' ORDER BY id",(now,))
    no_shows=0
    for r in cur.fetchall():
        try:
            no_show(cur,r['id'],now); no_shows+=1
        except Conflict:
            key='no-show-review:'+str(r['id'])
            cur.execute('INSERT INTO task_event(key) VALUES(%s) ON CONFLICT DO NOTHING RETURNING key',(key,))
            if cur.fetchone():
                cur.execute("INSERT INTO outbox(user_id,kind,body,event_key) SELECT id,'review',%s,%s FROM pouzivatel WHERE rola='admin'",('Simulácia: rezervácia '+str(r['id'])+' vyžaduje ručné rozhodnutie no-show (neoverené/obsadené/nepridelené miesto).',key))
    sent=dispatch(cur)
    rows,_=physical(cur,now)
    for slot in rows:
        if slot['state']!='neoverené': continue
        key='sensor-fault:'+str(slot['id'])+':'+str(slot['observed_at'])
        cur.execute('INSERT INTO task_event(key) VALUES(%s) ON CONFLICT DO NOTHING RETURNING key',(key,))
        if cur.fetchone():
            cur.execute("INSERT INTO outbox(user_id,kind,body,event_key) SELECT id,'sensor_fault',%s,%s FROM pouzivatel WHERE rola='admin'",('Simulácia: snímač miesta '+slot['oznacenie']+' je neoverený; miesto nie je použiteľné na nový vjazd.',key))
            sent+=cur.rowcount
    cur.execute('INSERT INTO scheduler_run(holds_expired,no_shows,notifications) VALUES(%s,%s,%s)',(expired,no_shows,sent))
    return dict(holds_expired=expired,no_shows=no_shows,notifications=sent)

def simulator_tick(cur):
    """Only a separately enabled simulated device repeats the operator's signal."""
    from capacity import observe
    lock(cur)
    cur.execute('SELECT * FROM sensor_simulation WHERE enabled ORDER BY slot_id')
    for s in cur.fetchall(): observe(cur,str(uuid.uuid4()),s['slot_id'],s['occupied'],datetime.now(timezone.utc))

def start_background(db):
    def run():
        while not stop.wait(10):
            try:
                # Device simulation is separate from lifecycle scheduling and opt-in per slot.
                with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: simulator_tick(cur)
                with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: tick(cur)
            except Exception: logging.exception('Periodic VVDPark processing failed')
    stop=threading.Event()
    threading.Thread(target=run,name='vvdpark-periodic',daemon=True).start()
    return stop
