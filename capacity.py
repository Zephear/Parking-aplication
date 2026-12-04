"""M3: physical observations are independent of interval capacity."""
from datetime import datetime, timezone
from decimal import Decimal

LOCK = 7624102

def lock(cur):
    cur.execute('SELECT pg_advisory_xact_lock(%s)', (LOCK,))
    cur.execute('UPDATE capacity_hold SET active=false WHERE active AND expires_at<=clock_timestamp()')

def physical(cur, now=None):
    now = now or datetime.now(timezone.utc)
    cur.execute('SELECT m.*,s.occupied,s.observed_at FROM parkovacie_miesto m LEFT JOIN sensor_state s ON s.slot_id=m.id ORDER BY m.id')
    rows = cur.fetchall()
    active = [r for r in rows if r['aktivne']]
    for r in rows:
        r['verified'] = r['observed_at'] is not None and 0 <= (now-r['observed_at']).total_seconds() <= 60
        r['state'] = 'vyradené' if not r['aktivne'] else 'neoverené' if not r['verified'] else 'obsadené' if r['occupied'] else 'voľné'
    reliable = bool(active) and all(r['verified'] for r in active)
    occupancy = Decimal(sum(bool(r['occupied']) for r in active))*100/len(active) if reliable else None
    return rows, occupancy

def observe(cur, event_id, slot_id, occupied, observed_at):
    now = datetime.now(timezone.utc)
    if observed_at > now or observed_at.tzinfo is None:
        raise ValueError('Meranie nemôže byť z budúcnosti.')
    cur.execute('SELECT * FROM sensor_event WHERE event_id=%s', (event_id,))
    old = cur.fetchone()
    if old:
        if (old['slot_id'], old['occupied'], old['observed_at']) != (slot_id, occupied, observed_at):
            raise ValueError('ID udalosti už má iný obsah.')
        return
    cur.execute('INSERT INTO sensor_event VALUES(%s,%s,%s,%s)', (event_id,slot_id,occupied,observed_at))
    cur.execute('INSERT INTO sensor_state VALUES(%s,%s,%s,%s) ON CONFLICT(slot_id) DO UPDATE SET occupied=excluded.occupied,observed_at=excluded.observed_at,event_id=excluded.event_id WHERE excluded.observed_at>sensor_state.observed_at', (slot_id,occupied,observed_at,event_id))

def available(cur, start, end, vehicle_id=None, skip_quote=None, skip_res=None):
    if vehicle_id:
        cur.execute("SELECT 1 FROM rezervacia WHERE vozidlo_id=%s AND stav IN ('potvrdena','prebieha') AND (%s IS NULL OR id<>%s) AND tstzrange(zaciatok,koniec,'[)') && tstzrange(%s,%s,'[)') UNION ALL SELECT 1 FROM capacity_hold WHERE vehicle_id=%s AND active AND expires_at>clock_timestamp() AND (%s IS NULL OR quote_id<>%s) AND tstzrange(starts_at,ends_at,'[)') && tstzrange(%s,%s,'[)')", (vehicle_id,skip_res,skip_res,start,end,vehicle_id,skip_quote,skip_quote,start,end))
        if cur.fetchone(): raise ValueError('Vozidlo už má rezerváciu alebo držanie kapacity.')
    cur.execute('SELECT (SELECT count(*) FROM parkovacie_miesto WHERE aktivne)-capacity_peak(%s,%s,%s,%s) AS free',(start,end,skip_res,skip_quote))
    return [dict(id=None) for _ in range(max(0,cur.fetchone()['free']))]


def assign(cur,rid,now=None,login_trigger=False):
    from datetime import timedelta
    lock(cur); now=now or datetime.now(timezone.utc)
    cur.execute('SELECT * FROM rezervacia WHERE id=%s FOR UPDATE',(rid,)); r=cur.fetchone()
    if not r or r['stav']!='potvrdena' or r['entry_at'] or now>=r['koniec']: return None
    if now<r['zaciatok'] and (not login_trigger or now<r['zaciatok']-timedelta(minutes=60)): return None
    rows,_=physical(cur,now)
    candidates=[s for s in rows if s['state']=='voľné']
    candidates.sort(key=lambda s:(s['entry_distance'],s['oznacenie']))
    # Keep an already valid assignment; only replace a blocked/invalid one.
    candidates.sort(key=lambda s:s['id']!=r['miesto_id'])
    for slot in candidates:
        cur.execute("SELECT 1 FROM rezervacia WHERE id<>%s AND miesto_id=%s AND (stav='prebieha' OR (stav='potvrdena' AND tstzrange(zaciatok,koniec,'[)') && tstzrange(%s,%s,'[)'))) UNION ALL SELECT 1 FROM capacity_hold WHERE slot_id=%s AND active AND expires_at>clock_timestamp() AND tstzrange(starts_at,ends_at,'[)') && tstzrange(%s,%s,'[)')",(rid,slot['id'],r['zaciatok'],r['koniec'],slot['id'],r['zaciatok'],r['koniec']))
        if cur.fetchone(): continue
        if slot['id']!=r['miesto_id']: cur.execute('UPDATE rezervacia SET miesto_id=%s WHERE id=%s',(slot['id'],rid))
        return slot['id']
    return None


def assign_for_user(cur,uid,now=None):
    cur.execute("SELECT r.id FROM rezervacia r JOIN vozidlo v ON v.id=r.vozidlo_id WHERE v.pouzivatel_id=%s AND r.stav='potvrdena' ORDER BY r.zaciatok,r.id",(uid,))
    for r in cur.fetchall(): assign(cur,r['id'],now,login_trigger=True)
