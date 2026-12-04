"""M4 simulated payment and refund transactions; never accepts browser amounts."""
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from flask import abort
from accounts import owned_vehicle
from capacity import lock
from reservations import own_reservation

def confirm(cur,uid,qid,decision,fail_after_reservation=False):
    if decision not in ('uspech','odmietnutie'): abort(400)
    lock(cur)
    cur.execute('SELECT * FROM quote WHERE id=%s AND user_id=%s',(qid,uid))
    q=cur.fetchone()
    if not q: abort(404)
    cur.execute('SELECT id FROM rezervacia WHERE poziadavka=%s',(qid,))
    old=cur.fetchone()
    if old: return old['id']
    now=datetime.now(timezone.utc)
    if q['expires_at']<=now or (not q['immediate'] and q['starts_at']<=now) or q['ends_at']<=now:
        abort(400,'Ponuka vypršala. Vytvorte novú ponuku.')
    owned_vehicle(cur,q['vehicle_id'],uid)
    cur.execute('SELECT * FROM capacity_hold WHERE quote_id=%s AND active AND expires_at>clock_timestamp() FOR UPDATE',(qid,))
    if not cur.fetchone(): abort(409,'Držanie kapacity vypršalo.')
    cur.execute("SELECT 1 FROM parkovacie_miesto WHERE id=%s AND aktivne AND NOT EXISTS(SELECT 1 FROM rezervacia WHERE miesto_id=%s AND stav IN ('potvrdena','prebieha') AND tstzrange(zaciatok,koniec,'[)') && tstzrange(%s,%s,'[)'))",(q['slot_id'],q['slot_id'],q['starts_at'],q['ends_at']))
    if not cur.fetchone(): abort(409,'Kapacita sa zmenila.')
    success=decision=='uspech'
    cur.execute("INSERT INTO rezervacia(poziadavka,vozidlo_id,miesto_id,tarifa_id,zaciatok,koniec,sadzba,cena,stav,testovaci,formula_version,tariff_version_id,coefficient,occupancy,quote_expires_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,true,2,%s,%s,%s,%s) RETURNING id",(qid,q['vehicle_id'],q['slot_id'] if success else None,q['tariff_id'],q['starts_at'],q['ends_at'],q['rate'],q['amount'],'potvrdena' if success else 'zamietnuta',q['version_id'],q['coefficient'],q['occupancy'],q['expires_at']))
    rid=cur.fetchone()['id']
    if fail_after_reservation: raise RuntimeError('Injected failure before payment')
    cur.execute('INSERT INTO platba(rezervacia_id,suma,stav) VALUES(%s,%s,%s)',(rid,q['amount'],'uspesna' if success else 'odmietnuta'))
    cur.execute('UPDATE capacity_hold SET active=false WHERE quote_id=%s',(qid,))
    return rid

def cancel(cur,rid,uid,now=None):
    lock(cur); r=own_reservation(cur,rid,uid,True)
    if r['stav']=='zrusena': return
    now=now or datetime.now(timezone.utc)
    if r['stav']!='potvrdena' or r['zaciatok']<=now: abort(409,'Storno je možné iba pred začiatkom.')
    factor=Decimal('1') if (r['zaciatok']-now).total_seconds()>=3600 else Decimal('.5')
    amount=(r['cena']*factor).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
    cur.execute("UPDATE rezervacia SET stav='zrusena' WHERE id=%s",(rid,))
    cur.execute("INSERT INTO refund(payment_id,amount,status) VALUES(%s,%s,'pending') ON CONFLICT(payment_id) DO NOTHING",(r['payment_id'],amount))

def settle_refund(cur,refund_id,success):
    cur.execute("UPDATE refund SET status=%s WHERE id=%s AND status='pending'",('success' if success else 'declined',refund_id))
