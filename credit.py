"""Atomic simulated credit ledger. Wallet is a DB-maintained projection only."""
import uuid
from decimal import Decimal

def wallet_lock(cur, uid):
    cur.execute('INSERT INTO wallet(user_id) VALUES(%s) ON CONFLICT DO NOTHING',(uid,))
    cur.execute('SELECT balance FROM wallet WHERE user_id=%s FOR UPDATE',(uid,))
    return cur.fetchone()['balance']

def top_up(cur,uid,request_id,amount):
    request_id=str(uuid.UUID(str(request_id)))
    amount=Decimal(str(amount))
    if not amount.is_finite() or not 0<amount<=10000 or amount!=amount.quantize(Decimal('.01')):
        raise ValueError('Simulované dobitie: 0,01 až 10 000 EUR v centoch.')
    wallet_lock(cur,uid)
    cur.execute('SELECT * FROM credit_movement WHERE request_id=%s',(request_id,))
    old=cur.fetchone()
    if old:
        if old['user_id']!=uid or old['reason']!='topup' or old['amount']!=amount:
            raise ValueError('ID požiadavky už má iný obsah.')
        return old['id']
    cur.execute("INSERT INTO credit_movement(user_id,request_id,amount,reason) VALUES(%s,%s,%s,'topup') RETURNING id",(uid,request_id,amount))
    return cur.fetchone()['id']

def debit(cur,uid,payment_id,amount):
    cur.execute("INSERT INTO credit_movement(user_id,request_id,amount,reason,payment_id) VALUES(%s,%s,%s,'payment',%s)",(uid,str(uuid.uuid5(uuid.NAMESPACE_URL,'vvdpark-payment:'+str(payment_id))),-amount,payment_id))

def refund_credit(cur,refund_id):
    cur.execute("SELECT f.*,v.pouzivatel_id,p.metoda FROM refund f JOIN platba p ON p.id=f.payment_id JOIN rezervacia r ON r.id=p.rezervacia_id JOIN vozidlo v ON v.id=r.vozidlo_id WHERE f.id=%s",(refund_id,))
    f=cur.fetchone()
    if f and f['metoda']=='kredit' and f['status']=='success':
        cur.execute("SELECT id FROM credit_movement WHERE refund_id=%s AND reason='refund'",(refund_id,))
        if cur.fetchone(): return
        wallet_lock(cur,f['pouzivatel_id'])
        cur.execute("INSERT INTO credit_movement(user_id,request_id,amount,reason,payment_id,refund_id) VALUES(%s,%s,%s,'refund',%s,%s)",(f['pouzivatel_id'],str(uuid.uuid5(uuid.NAMESPACE_URL,'vvdpark-refund:'+str(refund_id))),f['amount'],f['payment_id'],refund_id))
