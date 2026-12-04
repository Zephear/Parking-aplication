"""Explicit versioned migrations and safe operations, independent of WSGI import."""
import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path
from datetime import datetime,timezone
import psycopg2

ROOT=Path(__file__).resolve().parent

def backup(url,target):
    binary=os.environ.get('PG_DUMP') or shutil.which('pg_dump')
    if not binary: raise RuntimeError('Set PG_DUMP to pg_dump executable; backup is mandatory')
    Path(target).parent.mkdir(parents=True,exist_ok=True)
    from psycopg2.extensions import parse_dsn
    params=parse_dsn(url)
    names={'dbname':'PGDATABASE','host':'PGHOST','port':'PGPORT','user':'PGUSER','password':'PGPASSWORD','sslmode':'PGSSLMODE'}
    env={**os.environ,**{names[k]:v for k,v in params.items() if k in names}}
    subprocess.run([binary,'--no-password','--format=custom','--file',str(target)],env=env,check=True,timeout=60)

def migrate(url,backup_dir=None):
    with psycopg2.connect(url) as conn,conn.cursor() as cur:
        cur.execute('SELECT pg_advisory_xact_lock(7624101)')
        cur.execute('CREATE TABLE IF NOT EXISTS schema_migration(version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())')
        cur.execute('SELECT version FROM schema_migration'); done={r[0] for r in cur.fetchall()}
        pending=[p for p in sorted((ROOT/'migrations').glob('*.sql')) if p.name not in done]
        if not pending: return
        # A separate backup connection sees committed pre-migration data only.
        if backup_dir:
            backup(url,Path(backup_dir)/('before_w3_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')+'.dump'))
        for path in pending:
            sql=path.read_text(encoding='utf-8-sig').replace('BEGIN;','').replace('COMMIT;','')
            cur.execute(sql)
            cur.execute('INSERT INTO schema_migration(version) VALUES(%s)',(path.name,))
            print('Applied',path.name)

def duplicates(url):
    with psycopg2.connect(url) as conn,conn.cursor() as cur:
        for table,expr in [('pouzivatel','lower(trim(email))'),('vozidlo',"upper(regexp_replace(evc,'\\s','','g'))")]:
            cur.execute(f'SELECT array_agg(id) FROM {table} GROUP BY {expr} HAVING count(*)>1')
            print(table,'duplicate ID groups:',cur.fetchall())

def seed(url):
    from werkzeug.security import generate_password_hash
    password=os.environ.get('DEMO_PASSWORD')
    if not password or len(password)<12: raise RuntimeError('Set DEMO_PASSWORD (12+ characters); never commit it')
    admin_password=os.environ.get('ADMIN_PASSWORD') or password
    if len(admin_password)<12: raise RuntimeError('ADMIN_PASSWORD must have 12+ characters')
    with psycopg2.connect(url) as conn,conn.cursor() as cur:
        cur.execute((ROOT/'seed.sql').read_text(encoding='utf-8-sig'))
        for email,role,plate in [('demo@example.invalid','user','DEMO001'),('admin@example.invalid','admin','ADMIN001')]:
            cur.execute('INSERT INTO pouzivatel(meno,email,telefon,heslo_hash,rola,aktivny) VALUES(%s,%s,%s,%s,%s,true) ON CONFLICT(email) DO NOTHING RETURNING id',('TEST '+role,email,'TEST',generate_password_hash(admin_password if role=='admin' else password),role))
            row=cur.fetchone()
            if row: cur.execute('INSERT INTO vozidlo(pouzivatel_id,evc) VALUES(%s,%s)',(row[0],plate))
        cur.execute('INSERT INTO tariff_version(tarifa_id,rate) SELECT t.id,t.cena_za_hodinu FROM tarifa t WHERE NOT EXISTS(SELECT 1 FROM tariff_version v WHERE v.tarifa_id=t.id)')
    print('Demo seed completed; existing credentials and observations unchanged')

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('command',choices=['migrate','duplicates','seed','backup','preflight']); parser.add_argument('--backup-dir',default='.runtime/backups'); args=parser.parse_args()
    url=os.environ['DATABASE_URL']
    if args.command=='migrate': migrate(url,args.backup_dir)
    elif args.command=='duplicates': duplicates(url)
    elif args.command=='seed': seed(url)
    elif args.command=='preflight':
        with psycopg2.connect(url) as conn,conn.cursor() as cur:
            cur.execute("SELECT default_version FROM pg_available_extensions WHERE name='btree_gist'")
            if not cur.fetchone(): raise RuntimeError('Hosting lacks btree_gist')
            cur.execute('SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()'); ssl=cur.fetchone()[0]
            print('btree_gist available; connection SSL:',ssl)
            if os.environ.get('COOKIE_SECURE')=='1' and not ssl: raise RuntimeError('Hosting preflight requires verified PostgreSQL SSL connection')
    else: backup(url,Path(args.backup_dir)/'manual.dump')
