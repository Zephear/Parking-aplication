"""Local read-only SQL client for evidence; never part of the production app."""
import os
from datetime import datetime,timezone
from pathlib import Path
import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask,render_template_string,abort
from waitress import serve

app=Flask(__name__)
QUERIES={
 'tables':"SELECT table_name FROM information_schema.tables WHERE table_schema='public' ORDER BY table_name",
 'reservations':"SELECT r.id,v.evc,m.oznacenie,r.zaciatok,r.koniec,r.stav,r.cena,r.coefficient,r.tariff_version_id,p.id AS payment_id,p.suma,p.stav AS payment_status FROM rezervacia r JOIN vozidlo v ON v.id=r.vozidlo_id LEFT JOIN parkovacie_miesto m ON m.id=r.miesto_id JOIN platba p ON p.rezervacia_id=r.id ORDER BY r.id",
 'constraints':"SELECT conrelid::regclass AS tabulka,conname,pg_get_constraintdef(oid) AS definicia FROM pg_constraint WHERE conrelid IN ('rezervacia'::regclass,'capacity_hold'::regclass,'refund'::regclass) ORDER BY 1,2",
 'refunds':"SELECT * FROM refund ORDER BY id",
 'events':"SELECT reservation_id,direction,stage,created_at FROM passage_event ORDER BY created_at",
}
HTML='''<!doctype html><html lang="sk"><meta charset="utf-8"><style>body{font:16px Arial;margin:28px;color:#152336}table{border-collapse:collapse;font-size:14px}td,th{border:1px solid #bbb;padding:9px;text-align:left}th{background:#e8eef5}pre{white-space:pre-wrap;background:#f2f4f8;padding:18px}</style><h1>PostgreSQL – skutočný SELECT (W3)</h1><p>Lokálny SQL klient iba na čítanie • {{now}} • {{version}}</p><pre>{{query}}</pre><table>{% for r in rows %}{% if loop.first %}<tr>{% for key in r %}<th>{{key}}</th>{% endfor %}</tr>{% endif %}<tr>{% for value in r.values() %}<td>{{value}}</td>{% endfor %}</tr>{% endfor %}</table>'''
@app.get('/<name>')
def query(name):
 if name=='tests':
  return render_template_string(HTML,now=datetime.now(timezone.utc),version='Neupravený výstup unittest',query=Path('evidence/test_raw.log').read_text(encoding='utf-8-sig'),rows=[])
 if name not in QUERIES: abort(404)
 with psycopg2.connect(os.environ['DATABASE_URL'],options='-c timezone=UTC') as c,c.cursor(cursor_factory=RealDictCursor) as cur:
  c.set_session(readonly=True)
  cur.execute('SELECT version()'); version=cur.fetchone()['version'].split(',')[0]
  cur.execute(QUERIES[name]); rows=cur.fetchall()
 return render_template_string(HTML,now=datetime.now(timezone.utc),version=version,query=QUERIES[name],rows=rows)
if __name__=='__main__': serve(app,host='127.0.0.1',port=5002)
