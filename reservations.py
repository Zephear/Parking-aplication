"""M2 services, callable independently of the web UI."""
import uuid
from datetime import datetime, timedelta, timezone
from flask import abort
from accounts import owned_vehicle
from capacity import lock, physical, available
from pricing import coefficient, cena, validate_interval

def offer(cur, uid, vid, tid, start, end, immediate=False):
    lock(cur)
    now=datetime.now(timezone.utc)
    if immediate: start=now
    validate_interval(start,end,now)
    owned_vehicle(cur,vid,uid)
    slots=available(cur,start,end,vid)
    if not slots: abort(409,'Žiadne voľné miesta. Platba sa nevykonala.')
    _,occupancy=physical(cur,now)
    if occupancy is None: abort(409,'Neoverené snímače: cenová ponuka nie je dostupná.')
    cur.execute('SELECT v.* FROM tariff_version v JOIN tarifa t ON t.id=v.tarifa_id WHERE t.id=%s AND t.aktivna ORDER BY v.id DESC LIMIT 1',(tid,))
    tariff=cur.fetchone()
    if not tariff: abort(400)
    factor=coefficient(occupancy,tariff['bands']); amount=cena(tariff['rate'],start,end,factor)
    qid=str(uuid.uuid4()); expires=now+timedelta(seconds=300); slot=None
    cur.execute('INSERT INTO quote VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *',
                (qid,uid,vid,slot,tid,tariff['id'],start,end,tariff['rate'],factor,occupancy,amount,expires,immediate))
    q=cur.fetchone()
    cur.execute('INSERT INTO capacity_hold(quote_id,slot_id,vehicle_id,starts_at,ends_at,expires_at) VALUES(%s,%s,%s,%s,%s,%s)',(qid,slot,vid,start,end,expires))
    return q

def own_reservation(cur, rid, uid, for_update=False):
    cur.execute('SELECT r.*,v.evc,m.oznacenie,p.stav AS platba_stav,p.metoda AS payment_method,p.id AS payment_id FROM rezervacia r JOIN vozidlo v ON v.id=r.vozidlo_id LEFT JOIN parkovacie_miesto m ON m.id=r.miesto_id JOIN platba p ON p.rezervacia_id=r.id WHERE r.id=%s AND v.pouzivatel_id=%s'+(' FOR UPDATE OF r' if for_update else ''),(rid,uid))
    r=cur.fetchone()
    if not r: abort(404)
    return r

def replace_vehicle(cur,rid,uid,vid):
    lock(cur); r=own_reservation(cur,rid,uid,True); owned_vehicle(cur,vid,uid)
    if r['stav']!='potvrdena' or r['zaciatok']<=datetime.now(timezone.utc): abort(409)
    if vid!=r['vozidlo_id']:
        available(cur,r['zaciatok'],r['koniec'],vid)
        cur.execute('UPDATE rezervacia SET vozidlo_id=%s WHERE id=%s',(vid,rid))

def history(cur,uid,filters):
    from decimal import Decimal
    from booking import miestny_cas
    sql='SELECT r.*,v.evc FROM rezervacia r JOIN vozidlo v ON v.id=r.vozidlo_id WHERE v.pouzivatel_id=%s'
    args=[uid]
    low=Decimal(filters.get('min') or '0'); high=Decimal(filters.get('max') or '99999999.99')
    if not low.is_finite() or not high.is_finite() or low>high or low<0: raise ValueError('Neplatné hranice ceny.')
    sql+=' AND r.cena BETWEEN %s AND %s'; args.extend([low,high])
    start=miestny_cas(filters['from']+'T00:00') if filters.get('from') else None
    end=miestny_cas((datetime.fromisoformat(filters['to']).date()+timedelta(days=1)).isoformat()+'T00:00') if filters.get('to') else None
    if start and end and start>=end: raise ValueError('Neplatné hranice dátumu.')
    if start: sql+=' AND r.zaciatok>=%s'; args.append(start)
    if end: sql+=' AND r.zaciatok<%s'; args.append(end)
    order={'price':'r.cena,r.id','price_desc':'r.cena DESC,r.id DESC','date_asc':'r.zaciatok,r.id','date':'r.zaciatok DESC,r.id DESC'}.get(filters.get('sort'),'r.zaciatok DESC,r.id DESC')
    cur.execute(sql+' ORDER BY '+order,args)
    return cur.fetchall()
