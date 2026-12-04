"""Verify native pg_dump restore into a NEW *_restore_test database, never the demo DB."""
import hashlib,json,os,subprocess,sys
from datetime import datetime,timezone
from pathlib import Path
import psycopg2
from psycopg2 import sql
from psycopg2.extensions import parse_dsn,make_dsn

TABLES=('rezervacia','platba','refund','credit_movement','wallet','tariff_version')
def fingerprint(url):
    state={}
    with psycopg2.connect(url) as c,c.cursor() as cur:
        for name in TABLES:
            cur.execute(sql.SQL('SELECT row_to_json(t) FROM (SELECT * FROM {} ORDER BY 1) t').format(sql.Identifier(name)))
            state[name]=[r[0] for r in cur.fetchall()]
    return {'counts':{k:len(v) for k,v in state.items()},'sha256':hashlib.sha256(json.dumps(state,default=str,sort_keys=True).encode()).hexdigest()}

if __name__=='__main__':
    backup_path,target=sys.argv[1:3]
    if not target.endswith('_restore_test'): raise SystemExit('Target must end in _restore_test')
    source=os.environ['DATABASE_URL']; params=parse_dsn(source)
    if params['dbname']==target: raise SystemExit('Cannot restore over source')
    c=psycopg2.connect(source);c.autocommit=True
    with c.cursor() as cur:
        cur.execute('SELECT 1 FROM pg_database WHERE datname=%s',(target,))
        if cur.fetchone(): raise SystemExit('Target already exists; choose a NEW restore-test DB')
        cur.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(target)))
    c.close();dest=make_dsn(source,dbname=target)
    names={'dbname':'PGDATABASE','host':'PGHOST','port':'PGPORT','user':'PGUSER','password':'PGPASSWORD','sslmode':'PGSSLMODE'}
    env={**os.environ,**{names[k]:v for k,v in parse_dsn(dest).items() if k in names}}
    subprocess.run(['pg_restore','--no-owner','--dbname',target,backup_path],env=env,check=True)
    a,b=fingerprint(source),fingerprint(dest)
    report={'at':datetime.now(timezone.utc).isoformat(),'target_database':target,'source':a,'restored':b,'result':'PASSED' if a==b else 'FAILED','backup_bytes':Path(backup_path).stat().st_size}
    print(json.dumps(report,indent=2))
    if a!=b: raise SystemExit(1)
