"""Generate documentation from live PostgreSQL metadata, never from imagined tables."""
import hashlib,json,os
from pathlib import Path
from datetime import datetime,timezone
import psycopg2

def snapshot(url):
 with psycopg2.connect(url) as conn,conn.cursor() as cur:
  cur.execute('SELECT r.id,r.poziadavka,r.cena,r.stav,p.id,p.suma,p.stav FROM rezervacia r JOIN platba p ON p.rezervacia_id=r.id ORDER BY r.id')
  rows=cur.fetchall()
  return {'reservations':len(rows),'financial_digest':hashlib.sha256(json.dumps(rows,default=str).encode()).hexdigest()}

if __name__=='__main__':
 url=os.environ['DATABASE_URL']
 with psycopg2.connect(url) as c,c.cursor() as cur:
  cur.execute("SELECT table_name,column_name,data_type FROM information_schema.columns WHERE table_schema='public' ORDER BY table_name,ordinal_position")
  columns=cur.fetchall()
  cur.execute("SELECT c.conrelid::regclass::text,c.confrelid::regclass::text,c.conname FROM pg_constraint c JOIN pg_namespace n ON n.oid=c.connamespace WHERE c.contype='f' AND n.nspname='public' ORDER BY 1,2,3")
  fks=cur.fetchall(); cur.execute('SELECT version()'); version=cur.fetchone()[0]
 tables={}
 for table,col,typ in columns: tables.setdefault(table,[]).append((col,typ))
 lines=['erDiagram']
 for table,attrs in tables.items():
  lines.append('    '+table+' {')
  for col,typ in attrs: lines.append('        '+typ.replace(' ','_')+' '+col)
  lines.append('    }')
 for child,parent,name in fks: lines.append(f'    {parent} ||--o{{ {child} : "{name}"')
 Path('evidence/DATABASE_ERD.mmd').write_text('\n'.join(lines),encoding='utf-8')
 Path('evidence/database_metadata.json').write_text(json.dumps({'at':datetime.now(timezone.utc).isoformat(),'version':version,'tables':tables,'foreign_keys':fks,'snapshot':snapshot(url)},default=str,indent=2),encoding='utf-8')
 print(json.dumps({'tables':len(tables),'foreign_keys':len(fks),'snapshot':snapshot(url)},indent=2))
