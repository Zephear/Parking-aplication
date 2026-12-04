"""M6: physical occupancy notifications to a simulated outbox only."""
from capacity import lock, physical

def configure(cur,uid,threshold,channel):
    try: threshold=int(threshold)
    except (ValueError,TypeError): raise ValueError('Zadajte celý prah 0–100.')
    if not 0<=threshold<=100 or channel not in ('email','push'): raise ValueError('Prah 0–100 a kanál email/push.')
    cur.execute("INSERT INTO notification_setting(user_id,threshold,channel) VALUES(%s,%s,%s) ON CONFLICT(user_id) DO UPDATE SET threshold=excluded.threshold,channel=excluded.channel",(uid,threshold,channel))

def dispatch(cur):
    lock(cur); _,occupancy=physical(cur)
    if occupancy is None: return 0
    cur.execute('SELECT * FROM notification_setting WHERE threshold<=%s',(occupancy,))
    settings=cur.fetchall(); sent=0
    for s in settings:
        key='physical:'+str(s['threshold'])
        cur.execute("SELECT 1 FROM outbox WHERE user_id=%s AND event_key=%s AND created_at>now()-interval '60 minutes'",(s['user_id'],key))
        if cur.fetchone(): continue
        cur.execute("INSERT INTO outbox(user_id,kind,body,event_key,channel) VALUES(%s,'occupancy',%s,%s,%s)",(s['user_id'],f'Simulácia: fyzická obsadenosť {occupancy:.2f} %',key,s['channel'])); sent+=1
    return sent
