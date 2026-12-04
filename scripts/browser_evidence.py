"""Capture real browser pages. Requires local seed and fresh simulated signals."""
import json,os,uuid
from datetime import datetime,timedelta
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'evidence'/'screenshots'; OUT.mkdir(parents=True,exist_ok=True)
PASSWORD=os.environ['DEMO_PASSWORD']
BASE=os.environ.get('EVIDENCE_URL','http://127.0.0.1:5001')
def snap(page,name): page.screenshot(path=str(OUT/name),full_page=True)
def login(page,email):
 page.goto(BASE+'/login'); page.locator('[name=email]').fill(email); page.locator('[name=heslo]').fill(PASSWORD); page.locator('button').click(); page.wait_for_url('**/profil')
def post(page,path,data):
 token=page.locator('[name=csrf]').first.get_attribute('value')
 r=page.request.post(BASE+path,form={'csrf':token,**data})
 if r.status>=400: raise RuntimeError(f'{path}: {r.status} {r.text()[:150]}')
 return r
with sync_playwright() as p:
 browser=p.chromium.launch(channel='msedge',headless=True)
 ctx=browser.new_context(viewport={'width':1440,'height':1000},timezone_id='Europe/Bratislava')
 page=ctx.new_page(); page.goto(BASE+'/login'); snap(page,'01_prihlasenie.png')
 login(page,'admin@example.invalid'); page.goto(BASE+'/admin')
 for slot in ('1','2'): post(page,'/admin',{'action':'sensor','slot':slot,'occupied':'0','event_id':str(uuid.uuid4())})
 page.reload(); snap(page,'02_sprava_snimace.png')
 page.goto(BASE+'/obsadenost'); snap(page,'03_fyzicka_obsadenost.png')
 userctx=browser.new_context(viewport={'width':1440,'height':1000},timezone_id='Europe/Bratislava'); u=userctx.new_page(); login(u,'demo@example.invalid')
 u.goto(BASE+'/profil'); post(u,'/vozidlo',{'evc':'DEMO002'}); post(u,'/vozidlo',{'evc':'DEMO003'})
 start=(datetime.now()+timedelta(days=1)).replace(hour=10,minute=0,second=0,microsecond=0)
 def quote(index=0,immediate=False):
  u.goto(BASE+'/rezervacia'); u.locator('[name=vozidlo]').select_option(index=index)
  u.locator('[name=teraz]').select_option('1' if immediate else '0')
  if not immediate: u.locator('[name=zaciatok]').fill(start.isoformat(timespec='minutes'))
  end=datetime.now()+timedelta(hours=1) if immediate else start+timedelta(hours=2)
  u.locator('[name=koniec]').fill(end.isoformat(timespec='minutes')); u.locator('button',has_text='Overiť').click()
 quote(); snap(u,'04_cenova_ponuka.png'); u.locator('[value=uspech]').click(); snap(u,'05_uspesna_rezervacia.png'); success=int(u.url.rsplit('/',1)[1])
 quote(1); u.locator('[value=odmietnutie]').click(); snap(u,'06_odmietnuta_platba.png')
 quote(1); u.locator('[value=uspech]').click()
 quote(2); snap(u,'07_plna_kapacita.png'); assert 'Žiadne voľné miesta' in u.content()
 u.goto(BASE+f'/rezervacia/{success}'); u.locator('button',has_text='Zrušiť').click(); snap(u,'08_storno_refundacia.png')
 # An immediate booking drives actual separate entry and exit event submissions.
 quote(0,True); u.locator('[value=uspech]').click(); passage_rid=int(u.url.rsplit('/',1)[1])
 page.goto(BASE+'/admin')
 for direction in ('entry','exit'):
  for stage in ('recognition','permission','opened','passage'):
   post(page,'/admin',{'action':'passage','event_id':str(uuid.uuid4()),'rid':str(passage_rid),'plate':'DEMO001','direction':direction,'stage':stage,'extra_paid':'0'})
 u.reload(); snap(u,'09_potvrdeny_prejazd.png')
 page.goto(BASE+'/admin'); snap(page,'10_admin_prejazdy_refundacie.png')
 for route,name in [('tables','11_postgresql_tabulky.png'),('reservations','12_postgresql_rezervacie_platby.png'),('constraints','13_postgresql_obmedzenia.png'),('tests','14_automatizovane_testy.png')]:
  page.goto('http://127.0.0.1:5002/'+route); snap(page,name)
 (ROOT/'evidence/browser_run.json').write_text(json.dumps({'at':datetime.now().astimezone().isoformat(),'browser':'Edge / Playwright','url':BASE,'success_reservation':success,'passage_reservation':passage_rid,'screenshots':14},indent=2),encoding='utf-8')
 browser.close()
print('Browser scenarios and 14 real screenshots completed')
