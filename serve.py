"""Provider-independent WSGI entry point (Windows and Linux)."""
import os
from waitress import serve
from app import app
if __name__=='__main__':
    from app import db
    from jobs import start_background
    if os.environ.get('SCHEDULER_ENABLED','1')=='1': start_background(db)
    serve(app,host=os.environ.get('BIND_HOST','0.0.0.0'),port=int(os.environ.get('PORT','5000')),
          url_scheme='https' if os.environ.get('COOKIE_SECURE')=='1' else 'http')
