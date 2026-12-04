"""M5: explicitly simulated camera, barrier and confirmed passage."""
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from flask import abort
from accounts import normalize_plate
from capacity import lock, physical, assign
from pricing import coefficient

STAGES=('recognition','permission','opened','passage')

def event(cur,event_id,rid,plate,direction,stage,extra_paid=False,now=None):
    if direction not in ('entry','exit') or stage not in STAGES: raise ValueError('Neplatná udalosť.')
    lock(cur); now=now or datetime.now(timezone.utc)
    cur.execute('SELECT r.*,v.evc FROM rezervacia r JOIN vozidlo v ON v.id=r.vozidlo_id WHERE r.id=%s FOR UPDATE OF r',(rid,))
    r=cur.fetchone()
    if not r or r['evc']!=normalize_plate(plate): abort(404)
    cur.execute('SELECT * FROM passage_event WHERE event_id=%s',(event_id,))
    old=cur.fetchone()
    if old:
        if (old['reservation_id'],old['direction'],old['stage'])!=(rid,direction,stage): abort(409)
        return
    cur.execute('SELECT event_id FROM passage_event WHERE reservation_id=%s AND direction=%s AND stage=%s',(rid,direction,stage))
    if cur.fetchone(): return
    index=STAGES.index(stage)
    if index:
        cur.execute('SELECT 1 FROM passage_event WHERE reservation_id=%s AND direction=%s AND stage=%s',(rid,direction,STAGES[index-1]))
        if not cur.fetchone(): abort(409,'Najprv potvrďte predchádzajúci krok.')
    if direction=='entry':
        if r['stav']!='potvrdena' or not r['zaciatok']<=now<r['koniec']: abort(409,'Vjazd mimo platnej rezervácie.')
        if index>=1:
            assigned=assign(cur,rid,now,login_trigger=True)
            if assigned is None: abort(409,'Žiadne overené voľné miesto. Čakajte alebo požiadajte o plnú refundáciu.')
            r['miesto_id']=assigned
            rows,_=physical(cur,now)
            slot=next((x for x in rows if x['id']==r['miesto_id']),None)
            if not slot or slot['state']!='voľné': abort(409,'Miesto nie je overené ako voľné. Čakajte na správcu; vjazd nepovolený.')
            cur.execute("SELECT 1 FROM rezervacia WHERE miesto_id=%s AND stav='prebieha' AND id<>%s",(r['miesto_id'],rid))
            if cur.fetchone(): abort(409,'Predchádzajúce vozidlo neodišlo. Čakajte na správcu.')
        if stage=='passage':
            cur.execute("UPDATE rezervacia SET stav='prebieha',entry_at=%s WHERE id=%s",(now,rid))
    else:
        if r['stav']!='prebieha': abort(409,'Chýba potvrdený vjazd.')
        if stage=='passage':
            cur.execute("UPDATE rezervacia SET stav='ukoncena',exit_at=%s WHERE id=%s",(now,rid))
            if now>r['koniec']:
                # Overtime is separate from the original financial snapshot.
                cur.execute('SELECT * FROM tariff_version WHERE tarifa_id=%s ORDER BY id DESC LIMIT 1',(r['tarifa_id'],))
                tariff=cur.fetchone(); _,occupancy=physical(cur,now)
                factor=coefficient(occupancy,tariff['bands']) if occupancy is not None and tariff else None
                amount=(tariff['rate']*factor*Decimal(str((now-r['koniec']).total_seconds()))/3600).quantize(Decimal('.01'),rounding=ROUND_HALF_UP) if tariff and factor else None
                if amount is None or amount>0:
                    status='pending_assessment' if amount is None else 'paid_simulated' if extra_paid else 'unpaid'
                    cur.execute('INSERT INTO debt(reservation_id,amount,status,tariff_version_id,coefficient,occupancy) VALUES(%s,%s,%s,%s,%s,%s) ON CONFLICT(reservation_id) DO NOTHING',(rid,amount,status,tariff['id'] if tariff else None,factor,occupancy))
    cur.execute('INSERT INTO passage_event(event_id,reservation_id,direction,stage,created_at) VALUES(%s,%s,%s,%s,%s)',(event_id,rid,direction,stage,now))

def no_show(cur,rid,now=None):
    lock(cur); now=now or datetime.now(timezone.utc)
    cur.execute('SELECT * FROM rezervacia WHERE id=%s FOR UPDATE',(rid,)); r=cur.fetchone()
    if not r: abort(404)
    if r['stav']=='prepadnuta': return
    rows,_=physical(cur,now); slot=next((s for s in rows if s['id']==r['miesto_id']),None)
    if r['stav']!='potvrdena' or r['entry_at'] or (now-r['zaciatok']).total_seconds()<900 or not slot or slot['state']!='voľné':
        abort(409,'Nutné manuálne rozhodnutie; podmienky no-show nie sú splnené.')
    cur.execute("UPDATE rezervacia SET stav='prepadnuta' WHERE id=%s",(rid,))
    cur.execute("INSERT INTO outbox(user_id,kind,body,event_key) SELECT v.pouzivatel_id,'no_show',%s,%s FROM vozidlo v WHERE v.id=%s",('Simulácia: rezervácia '+str(rid)+' prepadla po overenom nepríchode.','no_show:'+str(rid),r['vozidlo_id']))
