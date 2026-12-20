"""ЕМРО local API. The SQLite database is stored separately from the UI in data/emro.sqlite3."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import json, sqlite3

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
DB = DATA / 'emro.sqlite3'
DATA.mkdir(exist_ok=True)

def connect():
    con = sqlite3.connect(DB)
    con.execute('CREATE TABLE IF NOT EXISTS app_state (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)')
    con.commit()
    return con

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)
    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if self.path == '/api/db':
            with connect() as con:
                row = con.execute('SELECT payload FROM app_state WHERE id=1').fetchone()
            self.send_json(200, {'database': json.loads(row[0]) if row else None})
            return
        if self.path.startswith('/api/'):
            self.send_json(404, {'error':'Not found'}); return
        super().do_GET()
    def do_PUT(self):
        if self.path != '/api/db':
            self.send_json(404, {'error':'Not found'}); return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if length > 12_000_000:
                self.send_json(413, {'error':'Payload too large'}); return
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict) or not isinstance(payload.get('materials'), list):
                self.send_json(400, {'error':'Invalid database payload'}); return
            with connect() as con:
                con.execute('INSERT INTO app_state(id,payload,updated_at) VALUES(1,?,CURRENT_TIMESTAMP) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload, updated_at=CURRENT_TIMESTAMP', (json.dumps(payload, ensure_ascii=False),))
            self.send_json(200, {'ok':True})
        except (ValueError, json.JSONDecodeError) as exc:
            self.send_json(400, {'error':'Invalid JSON'})
    def log_message(self, fmt, *args):
        print('%s - %s' % (self.address_string(), fmt % args))

if __name__ == '__main__':
    print(f'ЕМРО API: http://0.0.0.0:4173 (SQLite: {DB})')
    ThreadingHTTPServer(('0.0.0.0', 4173), Handler).serve_forever()
