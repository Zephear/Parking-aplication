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

def available(cur, start, end, vehicle_id=None):
    if vehicle_id:
        cur.execute("SELECT 1 FROM rezervacia WHERE vozidlo_id=%s AND stav IN ('potvrdena','prebieha') AND tstzrange(zaciatok,koniec,'[)') && tstzrange(%s,%s,'[)') UNION ALL SELECT 1 FROM capacity_hold WHERE vehicle_id=%s AND active AND tstzrange(starts_at,ends_at,'[)') && tstzrange(%s,%s,'[)')", (vehicle_id,start,end,vehicle_id,start,end))
        if cur.fetchone():
            raise ValueError('Vozidlo už má rezerváciu alebo držanie kapacity.')
    cur.execute("SELECT m.id FROM parkovacie_miesto m WHERE aktivne AND NOT EXISTS(SELECT 1 FROM rezervacia r WHERE r.miesto_id=m.id AND r.stav IN ('potvrdena','prebieha') AND tstzrange(r.zaciatok,r.koniec,'[)') && tstzrange(%s,%s,'[)')) AND NOT EXISTS(SELECT 1 FROM capacity_hold h WHERE h.slot_id=m.id AND h.active AND tstzrange(h.starts_at,h.ends_at,'[)') && tstzrange(%s,%s,'[)')) ORDER BY m.id", (start,end,start,end))
    return cur.fetchall()
