"""Local, read-only V7 training preview. No production API or service worker."""
import json
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def page(production=True):
    html = (ROOT / 'web/index.html').read_text(encoding='utf8')
    anchor = '\nrefresh()\n'
    assert html.count(anchor) == 1
    for old,new in [("case 'left':pos--;stop();","case 'left':pos--;"),
                    ("case 'right':stop();","case 'right':"),
                    ("pos=+d.jump;stop()", "pos=+d.jump")]:
        assert html.count(old)==1
        html=html.replace(old,new)
    # Keep adjacent slides read-only. Only session() may persist the active position.
    session_start = html.index(' const r=rowsNow[pos],count=', html.index('function session()'))
    html = html[:session_start] + ' return sessionHTML(pos)\n}\nfunction sessionHTML(pos){\n' + html[session_start:]
    start = html.index("let html='<div class=hero>")
    end = html.index("$('body').innerHTML=html+'</article>'", start)
    listing = html[start:end]
    html = (html[:start] + "$('body').innerHTML=listHTML(j,rest,live)\n}\n"
            + "function listHTML(j,rest,live){\nconst [title,note,rows]=c.plans[j]\n"
            + listing + "return html+'</article>'" + html[end+len("$('body').innerHTML=html+'</article>'"):])
    script = (HERE / 'training.js').read_text(encoding='utf8')
    css = (HERE / 'training.css').read_text(encoding='utf8')
    if not production:
        html = '\n'.join(line for line in html.splitlines() if 'navigator.serviceWorker.register' not in line)
    return html.replace(anchor, '\n' + script + anchor).replace('</style>', css + '</style>', 1)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/':
            body, mime = page(production=False).encode(), 'text/html; charset=utf-8'
        elif self.path == '/api/plan':
            plans = json.loads((ROOT / 'seed.json').read_bytes())
            body = json.dumps(dict(version=1, base=self.server.base, kind=0, plans=plans)).encode()
            mime = 'application/json'
        elif self.path in ('/icon-180.png', '/icon-192.png', '/icon-512.png', '/manifest.webmanifest'):
            body = (ROOT / 'web' / self.path[1:]).read_bytes()
            mime = 'image/png' if self.path.endswith('png') else 'application/manifest+json'
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type', mime)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def server(port):
    http = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    http.base = date.today().isoformat()
    return http


if __name__ == '__main__':
    with server(18789) as http:
        print('http://127.0.0.1:18789/', flush=True)
        http.serve_forever()
