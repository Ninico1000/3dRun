"""Local HTTP server + browser UI.

The browser only parses/positions the STL (STLLoader.js) and POSTs raw float32
triangles; all slicing happens here in Python. Static files are served from web/.
"""
import http.server
import socketserver
import webbrowser
import threading
import io
import json
import re
import sys
from urllib.parse import urlparse, parse_qs

import numpy as np
from PIL import Image  # noqa: F401  (kept for parity / future use)

from .config import WEB_DIR, DEFAULT_PORT
from . import pxlfile
from .slicer import slice_triangles
from .reconstruct import reconstruct_stl, classify_kinds

_OPENED = {'layers': [], 'manifest': '', 'kinds': ''}


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    # ---- helpers ----
    def _send(self, body, content_type='text/html; charset=utf-8', extra=None):
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _send_path(self, path, content_type):
        try:
            self._send(path.read_bytes(), content_type)
        except FileNotFoundError:
            self.send_error(404)

    def _error(self, exc):
        msg = str(exc).encode()
        self.send_response(500)
        self.send_header('Content-Length', str(len(msg)))
        self.end_headers()
        self.wfile.write(msg)

    # ---- GET ----
    def do_GET(self):
        p = urlparse(self.path).path
        if p in ('/', '/index.html'):
            return self._send_path(WEB_DIR / 'index.html', 'text/html; charset=utf-8')
        if p.startswith('/lib/'):
            name = p[5:]
            if '/' in name or '\\' in name or '..' in name:
                return self.send_error(404)
            return self._send_path(WEB_DIR / 'lib' / name, 'application/javascript')
        if p == '/layer':
            i = int(parse_qs(urlparse(self.path).query).get('i', ['0'])[0])
            if 0 <= i < len(_OPENED['layers']):
                return self._send(_OPENED['layers'][i], 'image/png')
            return self.send_error(404)
        if p == '/reconstruct':
            if not _OPENED['layers']:
                return self.send_error(404)
            try:
                print("  reconstructing mesh from layers ...", flush=True)
                stl = reconstruct_stl(_OPENED['layers'], _OPENED['kinds'])
                return self._send(stl, 'application/octet-stream',
                                  {'Content-Disposition': 'attachment; filename="reconstruction.stl"'})
            except Exception as e:
                return self._error(e)
        self.send_error(404)

    # ---- POST ----
    def do_POST(self):
        p = urlparse(self.path)
        if p.path == '/open':
            try:
                raw = self.rfile.read(int(self.headers.get('Content-Length', 0)))
                layers, man = pxlfile.read(raw)
                kinds = classify_kinds(layers)
                _OPENED.update(layers=layers, manifest=man, kinds=kinds)
                print(f"  opened .pxl: {len(layers)} layers", flush=True)
                return self._send(json.dumps({'count': len(layers), 'manifest': man, 'kinds': kinds}).encode(),
                                  'application/json')
            except Exception as e:
                return self._error(e)

        if p.path != '/slice':
            return self.send_error(404)
        try:
            q = parse_qs(p.query)
            ss = max(1, min(4, int(q.get('ss', ['2'])[0])))
            sfx = float(q.get('sfx', ['1'])[0])
            sfy = float(q.get('sfy', ['1'])[0])
            base = max(0, int(q.get('base', ['70'])[0]))
            grid = float(q.get('grid', ['3'])[0])
            infill = q.get('infill', ['0'])[0] == '1'
            do_supports = q.get('sup', ['1'])[0] == '1'
            cell = float(q.get('cell', ['2.5'])[0])
            wall = float(q.get('wall', ['0.6'])[0])
            job = re.sub(r'[^A-Za-z0-9_-]', '_', q.get('job', ['custom'])[0]) or 'custom'
            raw = self.rfile.read(int(self.headers.get('Content-Length', 0)))
            tris = np.frombuffer(raw, dtype=np.float32).reshape(-1, 3, 3)
            print(f"  slicing {len(tris)} triangles (ss={ss} base={base} grid={grid} infill={infill}) ...",
                  flush=True)
            data, n = slice_triangles(tris, ss, sfx, sfy, job, base_layers=base, grid_mm=grid,
                                      do_infill=infill, cell_mm=cell, wall_mm=wall, do_supports=do_supports,
                                      progress=lambda i, t: print(f"\r  part layer {i}/{t}", end='', flush=True))
            print(f"\r  done: {n} layers, {len(data) / 1e6:.1f} MB        ", flush=True)
            self._send(data, 'application/octet-stream',
                       {'Content-Disposition': f'attachment; filename="{job}.pxl"', 'X-Layers': str(n)})
        except Exception as e:
            self._error(e)


def main(port=DEFAULT_PORT):
    for candidate in range(port, port + 20):
        try:
            httpd = socketserver.ThreadingTCPServer(("127.0.0.1", candidate), Handler)
            port = candidate
            break
        except OSError:
            continue
    else:
        sys.exit("No free port.")
    url = f"http://127.0.0.1:{port}"
    print(f"FabPro PXL Slicer running:  {url}\n(Ctrl+C to quit)")
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped.")
