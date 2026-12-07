"""W3 tests: reset only a dedicated database ending in _test."""
import os,re,unittest,uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
import psycopg2
from psycopg2.extensions import parse_dsn
from psycopg2.extras import RealDictCursor
from werkzeug.security import generate_password_hash
URL=os.environ['TEST_DATABASE_URL']
if not parse_dsn(URL)['dbname'].endswith('_test') or URL==os.environ.get('DATABASE_URL'):
    raise RuntimeError('Refusing to reset application database; use separate *_test DB')
os.environ['DATABASE_URL']=URL
os.environ.setdefault('SECRET_KEY','test-only-secret-key-000000000000000000')
from app import app,db
from manage import migrate
from booking import ZONE,miestny_cas
from pricing import cena,coefficient,validate_interval
from reservations import offer,replace_vehicle
from payments import confirm,cancel,settle_refund
from capacity import observe,physical
from passage import event,no_show
from notifications import configure,dispatch
from werkzeug.exceptions import Conflict,BadRequest

class W3Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  # Reuse only the administrative fixture connection. Race/service calls below
  # still open separate independent connections through db().
  cls.fixture_connection=psycopg2.connect(URL,options='-c timezone=UTC')
 @classmethod
 def tearDownClass(cls): cls.fixture_connection.close()
 def sql(self,sql,args=(),one=False):
  with self.fixture_connection as c,c.cursor(cursor_factory=RealDictCursor) as cur:
   cur.execute(sql,args)
   if cur.description: return cur.fetchone() if one else cur.fetchall()
 def setUp(self):
  app.config.update(TESTING=True)
  self.sql('DROP SCHEMA public CASCADE; CREATE SCHEMA public'); migrate(URL)
  self.now=datetime.now(timezone.utc); self.start=self.now+timedelta(hours=2); self.end=self.start+timedelta(hours=2)
  h=generate_password_hash('test-password-123')
  for i,role in [(1,'user'),(2,'user'),(3,'admin')]:
   self.sql('INSERT INTO pouzivatel(id,meno,email,telefon,heslo_hash,rola,aktivny) VALUES(%s,%s,%s,%s,%s,%s,true)',(i,'TEST '+str(i),f'{i}@example.invalid','TEST',h,role))
   self.sql('INSERT INTO vozidlo(id,pouzivatel_id,evc) VALUES(%s,%s,%s)',(i,i,f'TEST00{i}'))
  self.sql("SELECT setval('pouzivatel_id_seq',3),setval('vozidlo_id_seq',3)")
  self.sql("INSERT INTO parkovacie_miesto(oznacenie) VALUES('TEST-A01'),('TEST-A02'); INSERT INTO tarifa(nazov,cena_za_hodinu) VALUES('TEST',2.50); INSERT INTO tariff_version(tarifa_id,rate) VALUES(1,2.50)")
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur:
   for slot in (1,2): observe(cur,str(uuid.uuid4()),slot,False,datetime.now(timezone.utc))
 def client(self,uid=1):
  c=app.test_client(); c.get('/login')
  with c.session_transaction() as s:
   if uid: s['uid']=uid
   s['csrf']='test-csrf'
  return c
 def post(self,c,path,**data): return c.post(path,data={'csrf':'test-csrf',**data})
 def q(self,uid=1,vid=None,start=None,end=None,immediate=False):
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: return offer(cur,uid,vid or uid,1,start or self.start,end or self.end,immediate)
 def pay(self,q,uid=1,decision='uspech',**kw):
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: return confirm(cur,uid,q['id'],decision,**kw)
 def passage(self,rid,direction,now):
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur:
   for stage in ('recognition','permission','opened','passage'): event(cur,str(uuid.uuid4()),rid,'TEST001',direction,stage,now=now)

 def test_TC_01_P_registration_activation(self):
  c=self.client(None)
  r=self.post(c,'/',meno='TEST new',email=' NEW@EXAMPLE.INVALID ',telefon='TEST',heslo='test-password-123',evc=' new 001 ')
  self.assertEqual(r.status_code,302)
  u=self.sql("SELECT * FROM pouzivatel WHERE email='new@example.invalid'",one=True); self.assertFalse(u['aktivny'])
  link=self.sql('SELECT body FROM outbox WHERE user_id=%s',(u['id'],),True)['body'].split(': ',1)[1]
  self.assertEqual(self.post(c,link).status_code,302); self.assertEqual(self.post(c,link).status_code,400)
  self.assertEqual(self.client().get('/admin/outbox').status_code,403)
 def test_TC_01_N_duplicate(self):
  self.post(self.client(None),'/',meno='TEST',email=' 1@EXAMPLE.INVALID ',telefon='TEST',heslo='test-password',evc='OTHER')
  self.assertEqual(self.sql('SELECT count(*) n FROM pouzivatel',one=True)['n'],3)
  self.assertEqual(self.sql('SELECT count(*) n FROM vozidlo',one=True)['n'],3)
 def test_TC_02_P_login(self):
  c=self.client(None); self.assertEqual(self.post(c,'/login',email='1@example.invalid',heslo='test-password-123').status_code,302)
  self.assertIn('1@example.invalid',c.get('/profil').text)
  self.assertEqual(c.get('/pouzivatelia').status_code,403); self.assertEqual(self.client(3).get('/pouzivatelia').status_code,200)
 def test_TC_02_N_lockout(self):
  c=self.client(None)
  for _ in range(5): self.post(c,'/login',email='1@example.invalid',heslo='bad')
  r=self.sql('SELECT failures,locked_until FROM pouzivatel WHERE id=1',one=True)
  self.assertEqual(r['failures'],5); self.assertGreater((r['locked_until']-datetime.now(timezone.utc)).total_seconds(),890)
  self.assertEqual(self.post(c,'/login',email='1@example.invalid',heslo='test-password-123').status_code,200)
  self.sql("UPDATE pouzivatel SET locked_until=now()-interval '1 second' WHERE id=1")
  self.assertEqual(self.post(c,'/login',email='1@example.invalid',heslo='test-password-123').status_code,302)
  self.assertEqual(self.sql('SELECT failures FROM pouzivatel WHERE id=1',one=True)['failures'],0)
 def test_TC_03_P_profile(self):
  c=self.client(); self.assertEqual(self.post(c,'/profil',telefon='NEW').status_code,302)
  self.assertEqual(self.post(c,'/vozidlo',evc=' new 01 ').status_code,302)
  self.assertEqual(self.sql('SELECT evc FROM vozidlo WHERE pouzivatel_id=1 ORDER BY id DESC',one=True)['evc'],'NEW01')
  self.assertIn('NEW',c.get('/profil').text)
 def test_TC_03_N_foreign_vehicle(self):
  self.assertEqual(self.post(self.client(2),'/vozidlo/1/delete').status_code,404)
  self.assertTrue(self.sql('SELECT aktivne FROM vozidlo WHERE id=1',one=True)['aktivne'])
 def test_TC_04_P_physical(self):
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: observe(cur,str(uuid.uuid4()),1,True,datetime.now(timezone.utc))
  self.assertIn('50.00 %',app.test_client().get('/obsadenost').text)
 def test_TC_04_N_stale(self):
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur:
   cur.execute('SELECT max(observed_at) AS latest FROM sensor_state'); latest=cur.fetchone()['latest']
   rows,pct=physical(cur,latest+timedelta(seconds=61)); self.assertIsNone(pct); self.assertTrue(all(r['state']=='neoverené' for r in rows))
 def test_TC_05_P_booking(self):
  rid=self.pay(self.q()); r=self.sql('SELECT * FROM rezervacia WHERE id=%s',(rid,),True)
  self.assertEqual(r['stav'],'potvrdena'); self.assertEqual(r['cena'],Decimal('4.50'))
  self.assertEqual(self.sql('SELECT suma FROM platba WHERE rezervacia_id=%s',(rid,),True)['suma'],r['cena'])
 def test_TC_05_N_full(self):
  self.pay(self.q()); self.pay(self.q(2),2)
  with self.assertRaises(Conflict): self.q(3)
  self.assertEqual(self.sql('SELECT count(*) n FROM platba',one=True)['n'],2)
 def test_TC_06_P_details(self):
  rid=self.pay(self.q()); r=self.client().get(f'/rezervacia/{rid}')
  self.assertEqual(r.status_code,200); self.assertIn('Miesto ešte nie je pridelené',r.text); self.assertIn('4.50',r.text)
  self.assertIsNone(self.sql('SELECT miesto_id FROM rezervacia WHERE id=%s',(rid,),True)['miesto_id'])
 def test_TC_06_N_foreign_detail(self):
  rid=self.pay(self.q()); self.assertEqual(self.client(2).get(f'/rezervacia/{rid}').status_code,404)
  self.assertEqual(self.post(self.client(2),f'/rezervacia/{rid}/cancel').status_code,404)
 def test_TC_07_P_idempotency(self):
  q=self.q(); rid=self.pay(q); self.assertEqual(self.pay(q,decision='odmietnutie'),rid)
  self.assertEqual(self.sql('SELECT count(*) n FROM platba',one=True)['n'],1)
 def test_TC_07_N_decline(self):
  q=self.q(); rid=self.pay(q,decision='odmietnutie'); self.assertEqual(self.pay(q),rid)
  self.assertEqual(self.sql('SELECT stav,miesto_id FROM rezervacia WHERE id=%s',(rid,),True),{'stav':'zamietnuta','miesto_id':None})
  self.assertEqual(self.sql('SELECT stav FROM platba',one=True)['stav'],'odmietnuta'); self.pay(self.q())
 def test_TC_08_P_cancel(self):
  rid=self.pay(self.q())
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur:
   cancel(cur,rid,1); cancel(cur,rid,1); cur.execute('SELECT * FROM refund'); r=cur.fetchone(); settle_refund(cur,r['id'],True)
  self.assertEqual(r['amount'],Decimal('4.50')); self.assertEqual(self.sql('SELECT status FROM refund',one=True)['status'],'success')
  self.assertEqual(self.sql('SELECT stav FROM rezervacia',one=True)['stav'],'zrusena')
 def test_TC_08_N_started(self):
  rid=self.pay(self.q())
  with self.assertRaises(Conflict):
   with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: cancel(cur,rid,1,self.start)
  self.assertEqual(self.sql('SELECT count(*) n FROM refund',one=True)['n'],0)
 def test_TC_09_P_notifications(self):
  self.assertEqual(self.post(self.client(),'/upozornenia',threshold='80',channel='email').status_code,200)
  self.assertEqual(self.sql('SELECT threshold,channel FROM notification_setting',one=True),{'threshold':80,'channel':'email'})
 def test_TC_09_N_threshold(self):
  c=self.client(); self.post(c,'/upozornenia',threshold='80',channel='email')
  self.assertEqual(self.post(c,'/upozornenia',threshold='101',channel='email').status_code,400)
  self.assertEqual(self.sql('SELECT threshold FROM notification_setting',one=True)['threshold'],80)
 def test_TC_10_P_history(self):
  self.pay(self.q()); self.pay(self.q(2),2)
  # UI date filters use Bratislava calendar dates, not the UTC fixture date.
  day=self.start.astimezone(ZONE).date().isoformat()
  r=self.client().get('/historia?min=4&max=5&sort=price&from='+day+'&to='+day)
  self.assertEqual(r.status_code,200); self.assertIn('TEST001',r.text); self.assertNotIn('TEST002',r.text)
 def test_TC_10_N_filters(self): self.assertEqual(self.client().get('/historia?min=100&max=10').status_code,400)
 def test_TC_11_P_entry(self):
  rid=self.pay(self.q()); t=self.start; self.sql('UPDATE sensor_state SET observed_at=%s',(t,))
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur:
   for stage in ('recognition','permission','opened'): event(cur,str(uuid.uuid4()),rid,'TEST001','entry',stage,now=t)
   cur.execute('SELECT entry_at FROM rezervacia'); self.assertIsNone(cur.fetchone()['entry_at'])
   eid=str(uuid.uuid4()); event(cur,eid,rid,'TEST001','entry','passage',now=t); event(cur,eid,rid,'TEST001','entry','passage',now=t)
  self.assertEqual(self.sql('SELECT stav,entry_at FROM rezervacia',one=True),{'stav':'prebieha','entry_at':t})
 def test_TC_11_N_occupied(self):
  rid=self.pay(self.q()); self.sql('UPDATE sensor_state SET occupied=true,observed_at=%s',(self.start,))
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: event(cur,str(uuid.uuid4()),rid,'TEST001','entry','recognition',now=self.start)
  with self.assertRaises(Conflict):
   with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: event(cur,str(uuid.uuid4()),rid,'TEST001','entry','permission',now=self.start)
  self.assertIsNone(self.sql('SELECT entry_at FROM rezervacia',one=True)['entry_at'])
 def test_TC_12_P_exit(self):
  rid=self.pay(self.q()); self.sql('UPDATE sensor_state SET observed_at=%s',(self.start,))
  self.passage(rid,'entry',self.start); self.passage(rid,'exit',self.end-timedelta(seconds=1))
  self.assertEqual(self.sql('SELECT stav FROM rezervacia',one=True)['stav'],'ukoncena')
  self.assertEqual(self.sql('SELECT count(*) n FROM debt',one=True)['n'],0)
 def test_TC_12_N_safe_exit_debt(self):
  rid=self.pay(self.q()); self.sql('UPDATE sensor_state SET observed_at=%s',(self.start,))
  self.passage(rid,'entry',self.start)
  self.sql('UPDATE sensor_state SET observed_at=%s',(self.end+timedelta(hours=1),))
  self.passage(rid,'exit',self.end+timedelta(hours=1))
  self.assertEqual(self.sql('SELECT status,amount FROM debt',one=True),{'status':'unpaid','amount':Decimal('2.25')})
  self.assertEqual(self.sql('SELECT cena FROM rezervacia',one=True)['cena'],Decimal('4.50'))
 def test_TC_13_P_tariff(self):
  self.pay(self.q()); self.assertEqual(self.post(self.client(3),'/admin',action='tariff',tariff=1,rate='9').status_code,302)
  self.assertEqual(self.q(2)['amount'],Decimal('16.20')); self.assertEqual(self.sql('SELECT cena FROM rezervacia',one=True)['cena'],Decimal('4.50'))
 def test_TC_13_N_invalid_tariff(self):
  c=self.client(3)
  for data in [dict(rate='0',bands='0,30,70,90,100'),dict(rate='3',bands='0,40,30,100')]: self.assertEqual(self.post(c,'/admin',action='tariff',tariff=1,**data).status_code,400)
  self.assertEqual(self.sql('SELECT count(*) n FROM tariff_version',one=True)['n'],1)

 def test_regression_time_DST_price_bands(self):
  for mins,valid in [(29,False),(30,True),(10080,True),(10081,False)]:
   if valid: validate_interval(self.start,self.start+timedelta(minutes=mins),self.now)
   else:
    with self.assertRaises(ValueError): validate_interval(self.start,self.start+timedelta(minutes=mins),self.now)
  validate_interval(self.now+timedelta(days=30),self.now+timedelta(days=30,hours=1),self.now)
  for start in [self.now-timedelta(seconds=1),self.now+timedelta(days=30,seconds=1)]:
   with self.assertRaises(ValueError): validate_interval(start,start+timedelta(hours=1),self.now)
  for t in ['2027-03-28T02:30','2027-10-31T02:30']:
   with self.assertRaises(ValueError): miestny_cas(t)
  self.assertEqual(cena(Decimal('2.50'),self.start,self.start+timedelta(minutes=61)),Decimal('2.54'))
  self.assertEqual([coefficient(x) for x in ['29.99','30','69.99','70','89.99','90','100']],list(map(Decimal,['.9','1','1','1.25','1.25','1.5','1.5'])))
 def test_regression_csrf_owner_http(self):
  c=self.client(); self.assertEqual(c.post('/platba').status_code,400)
  self.assertEqual(self.post(c,'/platba',token='tampered',rozhodnutie='uspech').status_code,400)
  data=dict(tarifa=1,zaciatok=self.start.astimezone(ZONE).strftime('%Y-%m-%dT%H:%M'),koniec=self.end.astimezone(ZONE).strftime('%Y-%m-%dT%H:%M'))
  self.assertEqual(self.post(c,'/rezervacia',vozidlo=2,**data).status_code,404)
  r=self.post(c,'/rezervacia',vozidlo=1,**data); token=re.search(r'name="token" value="([^"]+)"',r.text)[1]
  self.assertEqual(self.post(self.client(2),'/platba',token=token,rozhodnutie='uspech').status_code,404)
  self.assertEqual(self.post(c,'/platba',token=token,rozhodnutie='uspech',cena='0.01').status_code,302)
 def test_regression_TTL_and_expired_hold(self):
  q=self.q()
  class Future(datetime):
   @classmethod
   def now(cls,tz=None): return q['expires_at']+timedelta(seconds=1)
  with patch('payments.datetime',Future):
   with self.assertRaises(BadRequest): self.pay(q)
  self.sql("UPDATE capacity_hold SET expires_at=now()-interval '1 second'"); q2=self.q(2); self.assertEqual(q2['slot_id'],q['slot_id'])
  with self.assertRaises(Conflict): self.pay(q)
 def test_regression_last_slot_race(self):
  self.pay(self.q())
  def reserve(uid):
   try: return self.pay(self.q(uid),uid)
   except Conflict: return None
  with ThreadPoolExecutor(2) as pool: results=list(pool.map(reserve,[2,3]))
  self.assertEqual(sum(r is not None for r in results),1)
  self.assertEqual(self.sql("SELECT count(*) n FROM rezervacia WHERE stav='potvrdena'",one=True)['n'],2)
 def test_regression_rollback(self):
  q=self.q()
  with self.assertRaises(RuntimeError): self.pay(q,fail_after_reservation=True)
  self.assertEqual(self.sql('SELECT count(*) n FROM rezervacia',one=True)['n'],0)
  self.assertEqual(self.sql('SELECT count(*) n FROM platba',one=True)['n'],0); self.pay(q)
 def test_regression_database_guards(self):
  rid=self.pay(self.q())
  for sql,args in [('UPDATE rezervacia SET cena=99 WHERE id=%s',(rid,)),('DELETE FROM platba WHERE rezervacia_id=%s',(rid,)),('UPDATE tariff_version SET rate=99',()),("UPDATE rezervacia SET stav='ukoncena' WHERE id=%s",(rid,))]:
   with self.assertRaises(psycopg2.errors.CheckViolation): self.sql(sql,args)
  with self.assertRaises(psycopg2.errors.ExclusionViolation):
   self.sql('INSERT INTO rezervacia(poziadavka,vozidlo_id,miesto_id,tarifa_id,zaciatok,koniec,sadzba,cena,stav,formula_version,tariff_version_id,coefficient,occupancy,quote_expires_at) SELECT %s,vozidlo_id,miesto_id,tarifa_id,zaciatok,koniec,sadzba,cena,stav,formula_version,tariff_version_id,coefficient,occupancy,quote_expires_at FROM rezervacia WHERE id=%s',(str(uuid.uuid4()),rid))
  with self.assertRaises(psycopg2.errors.CheckViolation): self.sql("INSERT INTO rezervacia(poziadavka,vozidlo_id,miesto_id,tarifa_id,zaciatok,koniec,sadzba,cena,stav) VALUES(%s,2,2,1,%s,%s,2.50,5,'potvrdena')",(str(uuid.uuid4()),self.start,self.end))
 def test_regression_adjacent_replacement(self):
  rid=self.pay(self.q()); self.pay(self.q(start=self.end,end=self.end+timedelta(hours=1)))
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur:
   cur.execute("INSERT INTO vozidlo(pouzivatel_id,evc) VALUES(1,'NEWCAR') RETURNING id"); vid=cur.fetchone()['id']; replace_vehicle(cur,rid,1,vid)
  self.assertEqual(self.sql('SELECT vozidlo_id FROM rezervacia WHERE id=%s',(rid,),True)['vozidlo_id'],vid)
  self.assertEqual(self.post(self.client(),f'/vozidlo/{vid}/delete').status_code,409)
 def test_regression_sensor_order_dedup(self):
  t=datetime.now(timezone.utc)
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur:
   eid=str(uuid.uuid4()); observe(cur,eid,1,True,t); observe(cur,eid,1,True,t); observe(cur,str(uuid.uuid4()),1,False,t-timedelta(seconds=10))
   cur.execute('SELECT occupied FROM sensor_state WHERE slot_id=1'); self.assertTrue(cur.fetchone()['occupied'])
   configure(cur,1,20,'email'); self.assertEqual(dispatch(cur),1); self.assertEqual(dispatch(cur),0)
 def test_regression_noshow_half_refund(self):
  rid=self.pay(self.q())
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: cancel(cur,rid,1,self.start-timedelta(minutes=59))
  self.assertEqual(self.sql('SELECT amount FROM refund',one=True)['amount'],Decimal('2.25'))
  rid=self.pay(self.q()); t=self.start+timedelta(minutes=16)
  with self.assertRaises(Conflict):
   with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: no_show(cur,rid,t)
  self.sql('UPDATE sensor_state SET observed_at=%s',(t,))
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur:
   from capacity import assign
   assign(cur,rid,t)
   no_show(cur,rid,t)
  self.assertEqual(self.sql('SELECT stav FROM rezervacia WHERE id=%s',(rid,),True)['stav'],'prepadnuta')
 def test_regression_immediate(self): self.pay(self.q(start=self.now-timedelta(hours=1),end=datetime.now(timezone.utc)+timedelta(hours=1),immediate=True))
 def test_regression_refund_limits(self):
  rid=self.pay(self.q())
  payment=self.sql('SELECT id FROM platba WHERE rezervacia_id=%s',(rid,),True)['id']
  with self.assertRaises(psycopg2.errors.CheckViolation): self.sql("INSERT INTO refund(payment_id,amount,status) VALUES(%s,99,'success')",(payment,))
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: cancel(cur,rid,1)
  with self.assertRaises(psycopg2.errors.UniqueViolation): self.sql("INSERT INTO refund(payment_id,amount,status) VALUES(%s,1,'success')",(payment,))
 def test_regression_stale_quote_and_cross_hold(self):
  q=self.q(); self.q(2)
  with self.assertRaises(psycopg2.errors.ExclusionViolation):
   self.sql("INSERT INTO rezervacia(poziadavka,vozidlo_id,miesto_id,tarifa_id,zaciatok,koniec,sadzba,cena,stav) VALUES(%s,3,NULL,1,%s,%s,2.50,5,'potvrdena')",(str(uuid.uuid4()),self.start,self.end))
  self.sql('UPDATE capacity_hold SET active=false')
  self.sql('UPDATE sensor_state SET observed_at=observed_at-interval \'61 seconds\'')
  with self.assertRaises(Conflict): self.q(3)
 def test_regression_exit_current_tariff_and_pending(self):
  rid=self.pay(self.q()); self.sql('UPDATE sensor_state SET observed_at=%s',(self.start,)); self.passage(rid,'entry',self.start)
  self.sql('INSERT INTO tariff_version(tarifa_id,rate) VALUES(1,10)')
  self.sql('UPDATE sensor_state SET observed_at=%s',(self.end+timedelta(hours=1),))
  self.passage(rid,'exit',self.end+timedelta(hours=1))
  self.assertEqual(self.sql('SELECT amount FROM debt',one=True)['amount'],Decimal('9.00'))
  # A second arrival with unverifiable exit occupancy still leaves safely.
  self.sql('UPDATE sensor_state SET observed_at=now()')
  s=self.end+timedelta(hours=2); rid=self.pay(self.q(start=s,end=s+timedelta(hours=1)))
  self.sql('UPDATE sensor_state SET observed_at=%s',(s,)); self.passage(rid,'entry',s)
  self.passage(rid,'exit',s+timedelta(hours=2))
  self.assertEqual(self.sql('SELECT amount,status FROM debt WHERE reservation_id=%s',(rid,),True),{'amount':None,'status':'pending_assessment'})
 def test_regression_duplicate_migration_atomic(self):
  self.sql('DROP SCHEMA public CASCADE; CREATE SCHEMA public'); self.sql(Path('migrations/001_w2.sql').read_text(encoding='utf-8-sig'))
  self.sql("INSERT INTO pouzivatel(meno,email,telefon,heslo_hash) VALUES('TEST','same@example.invalid','TEST','!none'),('TEST','SAME@example.invalid','TEST','!none')")
  with self.assertRaises(psycopg2.Error): migrate(URL)
  self.assertEqual(self.sql('SELECT count(*) n FROM pouzivatel',one=True)['n'],2)
  self.assertEqual(self.sql("SELECT count(*) n FROM information_schema.columns WHERE table_name='pouzivatel' AND column_name='rola'",one=True)['n'],0)
 def test_regression_old_migration(self):
  self.sql('DROP SCHEMA public CASCADE; CREATE SCHEMA public'); self.sql(Path('migrations/001_w2.sql').read_text(encoding='utf-8-sig'))
  self.sql("INSERT INTO pouzivatel VALUES(1,'TEST old','old@example.invalid','TEST','!no-login',0,now()); INSERT INTO vozidlo VALUES(1,1,'OLD001'); INSERT INTO parkovacie_miesto VALUES(1,'OLD',true); INSERT INTO tarifa VALUES(1,'OLD',2.50,'EUR',true)")
  with db() as c,c.cursor() as cur:
   cur.execute("INSERT INTO rezervacia(poziadavka,vozidlo_id,miesto_id,tarifa_id,zaciatok,koniec,sadzba,cena,stav) VALUES(%s,1,1,1,%s,%s,2.50,5,'potvrdena') RETURNING id",(str(uuid.uuid4()),self.start,self.start+timedelta(minutes=61)))
   rid=cur.fetchone()[0]; cur.execute("INSERT INTO platba(rezervacia_id,suma,stav) VALUES(%s,5,'uspesna')",(rid,))
  migrate(URL); migrate(URL)
  self.assertEqual(self.sql('SELECT cena,formula_version FROM rezervacia',one=True),{'cena':Decimal('5.00'),'formula_version':1})
  self.assertEqual(self.sql('SELECT evc FROM vozidlo',one=True)['evc'],'OLD001')

 def test_credit_topup_replay_and_immutable_ledger(self):
  from credit import top_up
  key=str(uuid.uuid4())
  for _ in range(2):
   with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: top_up(cur,1,key,'10')
  self.assertEqual(self.sql('SELECT balance FROM wallet WHERE user_id=1',one=True)['balance'],Decimal('10'))
  self.assertEqual(self.sql('SELECT count(*) n FROM credit_movement',one=True)['n'],1)
  for stmt in ['UPDATE wallet SET balance=99','DELETE FROM credit_movement','UPDATE credit_movement SET amount=99']:
   with self.assertRaises(psycopg2.errors.CheckViolation): self.sql(stmt)
  self.sql("INSERT INTO credit_movement(user_id,request_id,amount,reason) VALUES(1,%s,10,'topup') ON CONFLICT(request_id) DO NOTHING",(key,))
  self.assertEqual(self.sql('SELECT balance FROM wallet WHERE user_id=1',one=True)['balance'],Decimal('10'))

 def test_credit_payment_refund_source_and_replay(self):
  from credit import top_up
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: top_up(cur,1,str(uuid.uuid4()),'10')
  q=self.q(); rid=self.pay(q,method='kredit'); self.assertEqual(self.pay(q,method='kredit'),rid)
  self.assertEqual(self.sql('SELECT balance FROM wallet',one=True)['balance'],Decimal('5.50'))
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur:
   cancel(cur,rid,1); cur.execute('SELECT id FROM refund'); fid=cur.fetchone()['id']; settle_refund(cur,fid,True); settle_refund(cur,fid,True)
  self.assertEqual(self.sql('SELECT balance FROM wallet',one=True)['balance'],Decimal('10'))
  self.assertEqual(self.sql("SELECT count(*) n FROM credit_movement WHERE reason='refund'",one=True)['n'],1)

 def test_credit_insufficient_no_negative(self):
  rid=self.pay(self.q(),method='kredit')
  self.assertEqual(self.sql('SELECT stav FROM rezervacia WHERE id=%s',(rid,),True)['stav'],'zamietnuta')
  self.assertEqual(self.sql('SELECT balance FROM wallet',one=True)['balance'],0)
  self.assertEqual(self.sql('SELECT count(*) n FROM credit_movement',one=True)['n'],0)

 def test_credit_concurrent_spend(self):
  from credit import top_up
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: top_up(cur,1,str(uuid.uuid4()),'5')
  self.sql("INSERT INTO vozidlo(id,pouzivatel_id,evc) VALUES(4,1,'SECOND')")
  a,b=self.q(),self.q(vid=4)
  with ThreadPoolExecutor(2) as pool: list(pool.map(lambda q:self.pay(q,method='kredit'),[a,b]))
  self.assertEqual(self.sql("SELECT count(*) n FROM platba WHERE stav='uspesna'",one=True)['n'],1)
  self.assertEqual(self.sql('SELECT balance FROM wallet',one=True)['balance'],Decimal('.50'))

 def test_credit_concurrent_topup(self):
  from credit import top_up
  key=str(uuid.uuid4())
  def add(_):
   with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: return top_up(cur,1,key,'12')
  with ThreadPoolExecutor(2) as pool: ids=list(pool.map(add,[1,2]))
  self.assertEqual(ids[0],ids[1]); self.assertEqual(self.sql('SELECT balance FROM wallet',one=True)['balance'],12)

 def test_simulated_gateway_refund_does_not_create_credit(self):
  rid=self.pay(self.q())
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur:
   cancel(cur,rid,1); cur.execute('SELECT id FROM refund'); settle_refund(cur,cur.fetchone()['id'],True)
  self.assertEqual(self.sql('SELECT count(*) n FROM credit_movement',one=True)['n'],0)

 def test_custom_tariff_bands_snapshot_and_db_validation(self):
  from pricing import create_version,validate_bands
  old=self.q(); bands=[{'from':0,'to':50,'factor':2},{'from':50,'to':100,'factor':3}]
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: create_version(cur,1,3,bands)
  self.assertEqual(self.q(2)['amount'],Decimal('12'))
  self.assertEqual(self.sql('SELECT cena FROM rezervacia WHERE id=%s',(self.pay(old),),True)['cena'],Decimal('4.50'))
  for bad in [[{'from':0,'to':50,'factor':1},{'from':51,'to':100,'factor':1}],[{'from':0,'to':60,'factor':1},{'from':50,'to':100,'factor':1}],[{'from':0,'to':100,'factor':0}]]:
   with self.assertRaises(ValueError): validate_bands(bad)
   import json
   with self.assertRaises(psycopg2.errors.CheckViolation): self.sql('INSERT INTO tariff_version(tarifa_id,rate,bands) VALUES(1,3,%s)',(json.dumps(bad),))
  self.assertEqual(coefficient(Decimal('50'),bands),Decimal('3'))
  self.assertEqual(coefficient(Decimal('100'),bands),Decimal('3'))

 def test_capacity_sweep_not_total_overlap_count(self):
  # Three reservations overlap the query overall but at most one at any instant.
  self.pay(self.q(start=self.start,end=self.start+timedelta(hours=1)))
  self.pay(self.q(2,start=self.start+timedelta(hours=1),end=self.start+timedelta(hours=2)),2)
  self.pay(self.q(3,start=self.start+timedelta(hours=2),end=self.start+timedelta(hours=3)),3)
  self.sql("INSERT INTO vozidlo(id,pouzivatel_id,evc) VALUES(4,1,'FOURTH')")
  self.pay(self.q(vid=4,start=self.start,end=self.start+timedelta(hours=3)))
  self.assertEqual(self.sql("SELECT capacity_peak(%s,%s) n",(self.start,self.start+timedelta(hours=3)),True)['n'],2)

 def test_capacity_sweep_rejects_middle_subinterval(self):
  self.pay(self.q(start=self.start+timedelta(hours=1),end=self.start+timedelta(hours=2)))
  self.q(2,start=self.start+timedelta(minutes=90),end=self.start+timedelta(minutes=150))
  with self.assertRaises(Conflict): self.q(3,start=self.start,end=self.start+timedelta(hours=3))
  with self.assertRaises(psycopg2.errors.CheckViolation): self.sql('UPDATE parkovacie_miesto SET aktivne=false WHERE id=2')

 def test_capacity_holds_race_and_no_early_slot(self):
  self.sql('UPDATE parkovacie_miesto SET aktivne=false WHERE id=2')
  def quote(uid):
   try: return self.q(uid)
   except Conflict: return None
  with ThreadPoolExecutor(2) as pool: qs=list(pool.map(quote,[1,2]))
  valid=[q for q in qs if q]; self.assertEqual(len(valid),1); self.assertIsNone(valid[0]['slot_id'])
  rid=self.pay(valid[0],uid=valid[0]['user_id']); self.assertIsNone(self.sql('SELECT miesto_id FROM rezervacia WHERE id=%s',(rid,),True)['miesto_id'])

 def test_assignment_window_nearest_and_alternative(self):
  from capacity import assign
  rid=self.pay(self.q())
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: self.assertIsNone(assign(cur,rid,self.now,True))
  t=self.start-timedelta(minutes=60); self.sql('UPDATE sensor_state SET observed_at=%s',(t,))
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur:
   self.assertIsNone(assign(cur,rid,t,False)); self.assertEqual(assign(cur,rid,t,True),1)
  self.sql('UPDATE sensor_state SET occupied=true WHERE slot_id=1')
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: self.assertEqual(assign(cur,rid,t,True),2)

 def test_full_refund_when_arrival_has_no_safe_slot(self):
  rid=self.pay(self.q()); self.sql('UPDATE sensor_state SET occupied=true,observed_at=%s',(self.start,))
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: cancel(cur,rid,1,self.start,unavailable_refund=True)
  self.assertEqual(self.sql('SELECT amount FROM refund',one=True)['amount'],Decimal('4.50'))
  self.assertEqual(self.sql('SELECT stav FROM rezervacia',one=True)['stav'],'zrusena')

 def test_scheduler_replay_no_sensor_invention(self):
  from jobs import tick
  rid=self.pay(self.q()); t=self.start+timedelta(minutes=16)
  self.sql('UPDATE sensor_state SET observed_at=%s',(t,))
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: first=tick(cur,t); second=tick(cur,t)
  self.assertEqual(first['no_shows'],1); self.assertEqual(second['no_shows'],0)
  self.assertEqual(self.sql("SELECT count(*) n FROM outbox WHERE kind='no_show'",one=True)['n'],1)
  self.assertEqual(self.sql('SELECT observed_at FROM sensor_state WHERE slot_id=1',one=True)['observed_at'],t)

 def test_scheduler_stale_review_and_expiry_once(self):
  from jobs import tick
  rid=self.pay(self.q()); self.q(2)
  t=self.start+timedelta(minutes=16)
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: first=tick(cur,t); second=tick(cur,t)
  self.assertEqual(first['holds_expired'],1); self.assertEqual(second['holds_expired'],0)
  self.assertEqual(self.sql('SELECT stav FROM rezervacia WHERE id=%s',(rid,),True)['stav'],'potvrdena')
  self.assertEqual(self.sql("SELECT count(*) n FROM outbox WHERE kind='review'",one=True)['n'],1)

 def test_explicit_sensor_simulation_only(self):
  from jobs import tick,simulator_tick
  self.sql('UPDATE sensor_state SET occupied=true')
  before=self.sql('SELECT * FROM sensor_state ORDER BY slot_id')
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: tick(cur); simulator_tick(cur)
  self.assertEqual(before,self.sql('SELECT * FROM sensor_state ORDER BY slot_id'))
  self.sql('INSERT INTO sensor_simulation VALUES(1,true,true)')
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: simulator_tick(cur)
  self.assertTrue(self.sql('SELECT occupied FROM sensor_state WHERE slot_id=1',one=True)['occupied'])

 def test_credit_http_owner_and_invalid_request(self):
  c=self.client(); self.assertEqual(c.get('/kredit').status_code,200)
  self.assertEqual(self.post(c,'/kredit',request_id=str(uuid.uuid4()),amount='-5').status_code,400)
  key=str(uuid.uuid4()); self.assertEqual(self.post(c,'/kredit',request_id=key,amount='8',user_id=2).status_code,302)
  self.assertEqual(self.sql('SELECT user_id,balance FROM wallet WHERE user_id=1',one=True),{'user_id':1,'balance':Decimal('8')})

 def test_assignment_unknown_signal_never_opens(self):
  from capacity import assign
  rid=self.pay(self.q())
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: self.assertIsNone(assign(cur,rid,self.start))
  self.assertIsNone(self.sql('SELECT entry_at FROM rezervacia',one=True)['entry_at'])

 def test_scheduler_stale_sensor_alert_once_per_episode(self):
  from jobs import tick
  self.sql("UPDATE sensor_state SET observed_at=now()-interval '61 seconds' WHERE slot_id=1")
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: tick(cur); tick(cur)
  self.assertEqual(self.sql("SELECT count(*) n FROM outbox WHERE kind='sensor_fault'",one=True)['n'],1)
  self.sql("UPDATE sensor_state SET observed_at=now()-interval '62 seconds' WHERE slot_id=1")
  with db() as c,c.cursor(cursor_factory=RealDictCursor) as cur: tick(cur)
  self.assertEqual(self.sql("SELECT count(*) n FROM outbox WHERE kind='sensor_fault'",one=True)['n'],2)

 def test_registration_self_activation_session_and_isolation(self):
  c=self.client(None)
  self.assertEqual(self.post(c,'/',meno='TEST activation',email='activation@example.invalid',telefon='TEST',heslo='test-password-123',evc='ACT001').status_code,302)
  self.assertIn(b'/registracia/aktivacia',c.get('/login').data)
  self.assertEqual(self.client(None).get('/registracia/aktivacia').status_code,403)
  page=c.get('/registracia/aktivacia');self.assertEqual(page.status_code,200)
  path=re.search(rb'href="(/aktivacia/[^"]+)"',page.data).group(1).decode()
  self.assertEqual(self.post(c,'/login',email='activation@example.invalid',heslo='test-password-123').status_code,200)
  self.assertEqual(self.post(c,path).status_code,302)
  self.assertEqual(self.post(c,path).status_code,400)
  self.assertEqual(self.post(c,'/login',email='activation@example.invalid',heslo='test-password-123').status_code,302)
  self.assertEqual(c.get('/profil').status_code,200)

 def test_activation_recovery_requires_password_and_renews_expired_link(self):
  c=self.client(None)
  self.post(c,'/',meno='TEST expired',email='expired@example.invalid',telefon='TEST',heslo='test-password-123',evc='ACT002')
  self.sql("UPDATE activation SET expires_at=now()-interval '1 second'")
  fresh=self.client(None)
  self.post(fresh,'/login',email='expired@example.invalid',heslo='wrong')
  self.assertEqual(fresh.get('/registracia/aktivacia').status_code,403)
  self.post(fresh,'/login',email='expired@example.invalid',heslo='test-password-123')
  self.assertNotIn(b'href="/aktivacia/',fresh.get('/registracia/aktivacia').data)
  self.assertEqual(fresh.post('/registracia/aktivacia').status_code,400)
  page=self.post(fresh,'/registracia/aktivacia')
  path=re.search(rb'href="(/aktivacia/[^"]+)"',page.data).group(1).decode()
  self.assertEqual(self.post(fresh,path).status_code,302)
  self.assertTrue(self.sql("SELECT aktivny FROM pouzivatel WHERE email='expired@example.invalid'",one=True)['aktivny'])

 def test_occupancy_fragment_refresh_never_replaces_forms(self):
  c=self.client(None)
  page=c.get('/obsadenost')
  self.assertEqual(page.status_code,200)
  self.assertNotIn(b'http-equiv="refresh"',page.data)
  fragment=c.get('/obsadenost/stav')
  self.assertEqual(fragment.status_code,200)
  self.assertEqual(fragment.headers['Cache-Control'],'no-store')
  self.assertNotIn(b'<form',fragment.data)
  self.assertNotIn(b'<script',fragment.data)
  self.assertIn(b'TEST-A01',fragment.data)
  self.sql("UPDATE sensor_state SET observed_at=now()-interval '61 seconds'")
  self.assertIn('neoverené'.encode(),c.get('/obsadenost/stav').data)

 def test_booking_invalid_interval_retains_entered_values(self):
  c=self.client()
  start=self.start.strftime('%Y-%m-%dT%H:%M');end=(self.start-timedelta(hours=1)).strftime('%Y-%m-%dT%H:%M')
  response=self.post(c,'/rezervacia',vozidlo='1',tarifa='1',teraz='0',zaciatok=start,koniec=end)
  self.assertEqual(response.status_code,200)
  self.assertIn(('value="'+start+'"').encode(),response.data)
  self.assertIn(('value="'+end+'"').encode(),response.data)
  self.assertNotIn(b'http-equiv="refresh"',response.data)
  self.assertIn(b'data-posted="1"',response.data)

if __name__=='__main__': unittest.main(verbosity=2)
