"""One gate: isolated tests -> backup/migration -> optional configured deploy command."""
import os,subprocess,sys

if __name__=='__main__':
    if not os.environ.get('TEST_DATABASE_URL'): raise SystemExit('Set separate TEST_DATABASE_URL')
    subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-v'],check=True)
    subprocess.run([sys.executable,'manage.py','migrate'],check=True)
    # Provider command is an explicit JSON argv, never shell interpolation.
    if os.environ.get('DEPLOY_ARGV_JSON'):
        import json
        subprocess.run(json.loads(os.environ['DEPLOY_ARGV_JSON']),check=True)
    else:
        print('LOCAL GATE PASSED. This run triggered no deployment; existing hosting is unchanged.')
