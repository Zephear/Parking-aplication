"""Hosting startup gate: versioned migration with backup, optional synthetic seed, WSGI."""
import os,runpy
from manage import migrate,seed
if __name__=='__main__':
    migrate(os.environ['DATABASE_URL'],os.environ.get('BACKUP_DIR','.runtime/backups'))
    if os.environ.get('SEED_DEMO')=='1': seed(os.environ['DATABASE_URL'])
    runpy.run_module('serve',run_name='__main__')
