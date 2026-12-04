"""Real HTTPS browser evidence; synthetic demo only. Password stays in environment/private cache."""
import json,os,uuid
from datetime import datetime,timedelta
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE=os.environ.get('EVIDENCE_URL','https://vvdpark-w3-production.up.railway.app')
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'evidence/defense/screenshots';OUT.mkdir(parents=True,exist_ok=True)
password=os.environ.get('DEMO_PASSWORD')
if not password: password=json.loads((ROOT/'.runtime/cloud_secrets.json').read_text(encoding='utf-8'))['DEMO_PASSWORD']
admin_password=os.environ.get('ADMIN_PASSWORD')
if not admin_password: admin_password=json.loads((ROOT/'.runtime/cloud_secrets.json').read_text(encoding='utf-8')).get('ADMIN_PASSWORD',password)
meta={'at':datetime.now().astimezone().isoformat(),'url':BASE,'browser':'Edge / Playwright, HTTPS','reservations':{}}

with sync_playwright() as p:
    browser=p.chromium.launch(channel='msedge',headless=True)
    def page(): return browser.new_context(viewport={'width':1500,'height':1000},timezone_id='Europe/Bratislava').new_page()
    def shot(pg,name): pg.screenshot(path=str(OUT/name),full_page=True)
    def login(pg,email):
        pg.goto(BASE+'/login');pg.locator('[name=email]').fill(email);pg.locator('[name=heslo]').fill(admin_password if email=='admin@example.invalid' else password);pg.locator('button').click();pg.wait_for_url('**/profil')
    def post(pg,path,data):
        csrf=pg.locator('[name=csrf]').first.get_attribute('value')
        r=pg.request.post(BASE+path,form={'csrf':csrf,**data})
        assert r.status<400,(path,r.status,r.text()[:100])
        return r
    admin=page();admin.goto(BASE+'/login');shot(admin,'01_verejne_prihlasenie.png');login(admin,'admin@example.invalid');admin.goto(BASE+'/admin')
    def signal(slot,occupied):
        post(admin,'/admin',{'action':'simulator','slot':str(slot),'enabled':'1','occupied':'1' if occupied else '0'})
    for slot in (1,2): signal(slot,False)
    admin.reload();shot(admin,'02_admin_explicitny_simulator.png')
    user=page();login(user,'demo@example.invalid');user.goto(BASE+'/kredit')
    amount='20';key=str(uuid.uuid4())
    post(user,'/kredit',dict(request_id=key,amount=amount));post(user,'/kredit',dict(request_id=key,amount=amount));user.reload();shot(user,'03_kredit_dobitie_denik.png')
    user.goto(BASE+'/profil')
    plates=['DEF'+uuid.uuid4().hex[:8].upper() for _ in range(3)]
    for plate in plates: post(user,'/vozidlo',{'evc':plate})
    user.goto(BASE+'/rezervacia')
    vehicles={plate:user.locator('select[name=vozidlo] option',has_text=plate).get_attribute('value') for plate in plates}
    start=(datetime.now()+timedelta(days=2)).replace(hour=10,minute=0,second=0,microsecond=0)
    def quote(plate,immediate=False):
        user.goto(BASE+'/rezervacia');user.locator('[name=vozidlo]').select_option(vehicles[plate]);user.locator('[name=teraz]').select_option('1' if immediate else '0')
        if not immediate: user.locator('[name=zaciatok]').fill(start.isoformat(timespec='minutes'))
        end=datetime.now()+timedelta(hours=1) if immediate else start+timedelta(hours=2)
        user.locator('[name=koniec]').fill(end.isoformat(timespec='minutes'));user.locator('button',has_text='Overiť').click()
    def pay(method='simulacia',success=True):
        user.locator('[name=metoda]').select_option(method);user.locator('[value=uspech]' if success else '[value=odmietnutie]').click()
        assert '/rezervacia/' in user.url
        return int(user.url.rsplit('/',1)[1])
    quote(plates[0]);shot(user,'04_ponuka_a_intervalova_kapacita.png');rid=pay('kredit');meta['reservations']['credit_future']=rid
    assert 'Miesto ešte nie je pridelené' in user.content();shot(user,'05_zaplatena_bez_skoreho_miesta.png')
    # New tariff version; the earlier financial snapshot remains unchanged.
    bands=[dict(zip(('from','to','factor'),row)) for row in [(0,40,.8),(40,75,1.1),(75,100,1.4)]]
    post(admin,'/admin',{'action':'tariff','tariff':'1','rate':'3.00','bands':json.dumps(bands)})
    admin.reload();shot(admin,'06_editovatelne_verzie_tarifov.png')
    quote(plates[1]);declined=pay(success=False);meta['reservations']['declined']=declined;shot(user,'07_odmietnuta_platba.png')
    quote(plates[1]);second=pay();meta['reservations']['second_future']=second
    quote(plates[2]);assert 'Žiadne voľné miesta' in user.content();shot(user,'08_plna_intervalova_kapacita.png')
    user.goto(BASE+f'/rezervacia/{rid}');post(user,f'/rezervacia/{rid}/cancel',{});user.reload();shot(user,'09_storno_pending_refund.png')
    admin.reload()
    # Look up the refund ID visible in the actual administrative page.
    text=admin.locator('body').inner_text();import re
    refund_ids=re.findall(r'#(\d+) → platba',text);assert refund_ids
    fid=refund_ids[0];post(admin,'/admin',{'action':'refund','refund':fid,'success':'1'});meta['credit_refund_id']=int(fid)
    user.goto(BASE+'/kredit');shot(user,'10_kredit_refund_povodnym_sposobom.png')
    quote(plates[0],True);active=pay();meta['reservations']['passage']=active
    assert 'Vaše miesto' in user.content();shot(user,'11_pridelene_miesto_plan.png')
    # Block nearest place explicitly; permission must select the other safe place.
    signal(1,True);signal(2,False)
    for stage in ('recognition','permission','opened','passage'):
        post(admin,'/admin',{'action':'passage','event_id':str(uuid.uuid4()),'rid':str(active),'plate':plates[0],'direction':'entry','stage':stage})
    signal(2,True);user.reload();assert 'prebieha' in user.content();shot(user,'12_bezpecna_alternativa_a_vjazd.png')
    for stage in ('recognition','permission','opened','passage'):
        post(admin,'/admin',{'action':'passage','event_id':str(uuid.uuid4()),'rid':str(active),'plate':plates[0],'direction':'exit','stage':stage})
    user.reload();shot(user,'13_potvrdeny_vyjazd.png')
    user.goto(BASE+'/obsadenost');assert '100.00' in user.content();shot(user,'14_scheduler_nepredstiera_volny_snimac.png')
    quote(plates[0],True);blocked=pay();meta['reservations']['blocked_full_refund']=blocked
    assert 'Miesto ešte nie je pridelené' in user.content();shot(user,'15_cakanie_bez_volneho_miesta.png')
    post(user,f'/rezervacia/{blocked}/unavailable-refund',{});user.reload();shot(user,'16_plny_refund_pri_nedostupnosti.png')
    post(admin,'/admin',{'action':'tick'});post(admin,'/admin',{'action':'tick'});admin.reload();shot(admin,'17_periodicke_ulohy.png')
    for slot in (1,2): signal(slot,False)
    user.goto(BASE+'/obsadenost');shot(user,'18_plan_garaze_fyzicky_stav.png')
    # Future availability is separately queried and visibly labelled.
    user.goto(BASE+'/obsadenost?start='+start.isoformat(timespec='minutes')+'&end='+(start+timedelta(hours=2)).isoformat(timespec='minutes'));shot(user,'19_buduca_dostupnost_oddelene.png')
    Path('evidence/defense/browser_run.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
    browser.close()
print('Public HTTPS browser scenarios PASSED; 19 genuine PNG captures')
