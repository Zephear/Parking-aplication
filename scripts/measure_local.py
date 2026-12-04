"""Local Flask/PG timings in a restored *_test DB; not a production benchmark."""
import json,os,statistics,time,uuid
from datetime import datetime,timedelta,timezone
from pathlib import Path
from psycopg2.extensions import parse_dsn
if not parse_dsn(os.environ['DATABASE_URL'])['dbname'].endswith('_test'):
 raise RuntimeError('Use dedicated restored *_test database')
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import app,db
from psycopg2.extras import RealDictCursor
from booking import ZONE

app.config['TESTING']=True
with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur:
 cur.execute("SELECT id FROM pouzivatel WHERE email='demo@example.invalid'"); uid=cur.fetchone()['id']
 cur.execute("SELECT id FROM pouzivatel WHERE email='admin@example.invalid'"); aid=cur.fetchone()['id']
 cur.execute('SELECT id FROM vozidlo WHERE pouzivatel_id=%s ORDER BY id LIMIT 1',(uid,)); vid=cur.fetchone()['id']
def client(uid):
 c=app.test_client()
 with c.session_transaction() as s: s['uid']=uid; s['csrf']='perf'
 return c
user=client(uid); admin=client(aid); samples={'sensor_to_overview':[],'quote':[],'simulated_payment':[]}
for i in range(10):
 t=time.perf_counter()
 for slot in (1,2):
  r=admin.post('/admin',data=dict(csrf='perf',action='sensor',slot=slot,occupied='0',event_id=str(uuid.uuid4())))
  assert r.status_code==302
 assert user.get('/obsadenost').status_code==200
 samples['sensor_to_overview'].append(time.perf_counter()-t)
 start=(datetime.now(timezone.utc)+timedelta(days=5+i)).replace(minute=0,second=0,microsecond=0)
 data=dict(csrf='perf',vozidlo=vid,tarifa=1,zaciatok=start.astimezone(ZONE).strftime('%Y-%m-%dT%H:%M'),koniec=(start+timedelta(hours=1)).astimezone(ZONE).strftime('%Y-%m-%dT%H:%M'))
 t=time.perf_counter(); r=user.post('/rezervacia',data=data); assert r.status_code==200
 samples['quote'].append(time.perf_counter()-t)
 import re
 token=re.search(r'name="token" value="([^"]+)"',r.text)[1]
 t=time.perf_counter(); r=user.post('/platba',data=dict(csrf='perf',token=token,rozhodnutie='odmietnutie'),follow_redirects=True); assert r.status_code==200
 samples['simulated_payment'].append(time.perf_counter()-t)
report={'at':datetime.now(timezone.utc).isoformat(),'conditions':'Windows, Python 3.12, PostgreSQL 17.8, local Flask test client; sequential, synthetic data; excludes network/browser/device latency; not evidence for hosting SLAs','results':{k:{'n':len(v),'median_seconds':statistics.median(v),'max_seconds':max(v),'samples_seconds':v} for k,v in samples.items()},'barrier_3s':'NOT MEASURED: manual simulated stages, no physical barrier'}
Path('evidence/performance.json').write_text(json.dumps(report,indent=2),encoding='utf-8'); print(json.dumps(report,indent=2))
