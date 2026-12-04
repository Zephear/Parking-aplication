"""Restore schema.sql only into a NEW *_schema_restore_test database."""
import json,os,subprocess,sys
from pathlib import Path
import psycopg2
from psycopg2 import sql
from psycopg2.extensions import parse_dsn,make_dsn
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from manage import migrate

if __name__=='__main__':
    target=sys.argv[1]
    if not target.endswith('_schema_restore_test'): raise SystemExit('Unsafe target name')
    source=os.environ['DATABASE_URL']
    c=psycopg2.connect(source);c.autocommit=True
    with c.cursor() as cur:
        cur.execute('SELECT 1 FROM pg_database WHERE datname=%s',(target,))
        if cur.fetchone(): raise SystemExit('Target exists; never overwrite it')
        cur.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(target)))
    c.close();dest=make_dsn(source,dbname=target)
    names={'dbname':'PGDATABASE','host':'PGHOST','port':'PGPORT','user':'PGUSER','password':'PGPASSWORD','sslmode':'PGSSLMODE'}
    env={**os.environ,**{names[k]:v for k,v in parse_dsn(dest).items() if k in names}}
    subprocess.run(['psql','--dbname',target,'-v','ON_ERROR_STOP=1','--file','schema.sql','--quiet'],env=env,check=True)
    migrate(dest)
    with psycopg2.connect(dest) as conn,conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema='public'");tables=cur.fetchone()[0]
        cur.execute('SELECT count(*) FROM schema_migration');versions=cur.fetchone()[0]
    assert tables==23 and versions==6
    print(json.dumps({'result':'PASSED','target_database':target,'tables':tables,'migration_versions':versions,'subsequent_migrate':'no pending migrations'},indent=2))
