'use strict';
document.querySelectorAll('form[data-time-form]').forEach(form => {
  const start = form.querySelector('[name="zaciatok"],[name="start"]');
  const end = form.querySelector('[name="koniec"],[name="end"]');
  const mode = form.querySelector('[name="teraz"]');
  const key = 'vvdpark-draft-' + form.dataset.draftKey;
  const fields = ['zaciatok','koniec','start','end','teraz','vozidlo','tarifa'];
  const state = form.querySelector('#draft-state');
  function wallNow() {
    const parts = Object.fromEntries(new Intl.DateTimeFormat('sv-SE', {timeZone:'Europe/Bratislava',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(new Date()).map(p=>[p.type,p.value]));
    return parts.year+'-'+parts.month+'-'+parts.day+'T'+parts.hour+':'+parts.minute;
  }
  function addMinutes(value, minutes) {
    const d = new Date(value + ':00Z');
    if (!Number.isFinite(d.getTime())) return '';
    d.setUTCMinutes(d.getUTCMinutes() + minutes);
    return d.toISOString().slice(0,16);
  }
  function format(value) {
    if (!value) return 'Vyberte dátum a čas';
    const [day,time]=value.split('T');
    return day.split('-').reverse().join('.')+' · '+time;
  }
  function render() {
    const immediate = mode && mode.value === '1';
    if (mode) {start.disabled=immediate;start.required=!immediate;}
    const bookingLink=document.getElementById('booking-link');
    if(bookingLink && new URL(bookingLink.href).pathname==='/rezervacia') {
      bookingLink.href='/rezervacia?'+new URLSearchParams({zaciatok:start.value,koniec:end.value});
    }
    const summaryStart=document.getElementById('summary-start');
    if (summaryStart) {
      summaryStart.textContent=immediate?'Teraz · čas určí server':format(start.value);
      document.getElementById('summary-end').textContent=format(end.value);
      const minutes=(Date.parse(end.value+':00Z')-Date.parse((immediate?wallNow():start.value)+':00Z'))/60000;
      document.getElementById('summary-duration').textContent=Number.isFinite(minutes)&&minutes>0?Math.floor(minutes/60)+' h '+Math.round(minutes%60)+' min':'Skontrolujte interval';
    }
  }
  function save() {
    const data={};fields.forEach(name=>{const el=form.elements.namedItem(name);if(el)data[name]=el.value;});
    try {sessionStorage.setItem(key,JSON.stringify(data));if(state)state.textContent='Koncept uložený v tejto karte.';} catch {if(state)state.textContent='Formulár sa automaticky neobnovuje.';}
    render();
  }
  // Submitted values and an explicit GET interval always win over the draft.
  if(form.dataset.posted!=='1' && !(['start','zaciatok'].some(key=>new URLSearchParams(location.search).has(key)))) {
    try {const data=JSON.parse(sessionStorage.getItem(key)||'null');if(data)fields.forEach(name=>{const el=form.elements.namedItem(name);if(el&&typeof data[name]==='string'&&(!el.options||Array.from(el.options).some(o=>o.value===data[name])))el.value=data[name];});} catch {}
  }
  if(!start.value)start.value=addMinutes(wallNow(),15);
  if(!end.value)end.value=addMinutes(start.value,120);
  form.addEventListener('input',save);form.addEventListener('change',save);
  form.querySelectorAll('[data-duration]').forEach(button=>button.addEventListener('click',()=>{
    const beginning=mode&&mode.value==='1'?wallNow():(start.value||wallNow());
    if(!start.value)start.value=beginning;
    end.value=addMinutes(beginning,Number(button.dataset.duration)*60);save();
  }));
  form.querySelectorAll('[data-day]').forEach(button=>button.addEventListener('click',()=>{
    if(mode)mode.value='0';
    start.value=addMinutes(addMinutes(wallNow(),15),Number(button.dataset.day)*1440);
    end.value=addMinutes(start.value,120);save();
  }));
  render();
});
document.querySelectorAll('.logout-form').forEach(form=>form.addEventListener('submit',()=>{
  try {Object.keys(sessionStorage).filter(key=>key.startsWith('vvdpark-draft-')).forEach(key=>sessionStorage.removeItem(key));}catch{}
}));
const livePanel=document.getElementById('live-occupancy');
if(livePanel) {
  let refreshing=false;
  async function refresh() {
    if(refreshing||document.hidden)return;
    refreshing=true;
    const status=document.getElementById('live-status');
    const controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),8000);
    try {
      const response=await fetch(livePanel.dataset.refreshUrl,{cache:'no-store',signal:controller.signal,headers:{'X-Requested-With':'fetch'}});
      if(!response.ok)throw new Error('Unavailable');
      const html=await response.text();
      const detailsOpen=Boolean(livePanel.querySelector('details[open]'));
      livePanel.innerHTML=html;
      if(detailsOpen)livePanel.querySelector('details')?.setAttribute('open','');
      status.classList.remove('error');
      status.textContent='● Aktualizované '+new Intl.DateTimeFormat('sk-SK',{hour:'2-digit',minute:'2-digit',second:'2-digit',timeZone:'Europe/Bratislava'}).format(new Date())+' · automaticky na pozadí';
    } catch {
      status.classList.add('error');
      status.textContent='Aktualizácia sa nepodarila. Zobrazený je posledný načítaný stav, nie overený aktuálny údaj.';
    } finally {clearTimeout(timeout);refreshing=false;}
  }
  setInterval(refresh,5000);
  document.getElementById('refresh-occupancy')?.addEventListener('click',refresh);
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh();});
}

