# -*- coding: utf-8 -*-
"""实验用空壳网关 v2：占住 127.0.0.1:8086，记录客户端请求。

与 v1 的区别：
- `/health` 直接回 `health.json`（从真实网关抓下来的响应），头也照抄真实网关；
- 其余路径一律回 200 `{}`（只为把客户端请求骗过来记录，不保证它能用）；
- 每个请求记 method / path / headers / body（hex 前 4096 字节 + latin1 预览）。

用法：
    python -B work/ef27-gateway-clone/fake_gateway.py [--port 8086]
"""
import argparse
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
LOG = os.path.join(ROOT, '_data', 'logs', 'fake-gateway.log')
HEALTH = os.path.join(HERE, 'health.json')

_lock = threading.Lock()


def log(obj):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with _lock:
        with open(LOG, 'a', encoding='utf-8') as f:
            f.write(json.dumps(obj, ensure_ascii=False) + '\n')


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def _send(self, status, body):
        self.send_response(status)
        self.send_header('Server', 'BaseHTTP/0.6 Python/3.12.14')
        self.send_header('Date', self.date_time_string())
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Connection', 'close')
        self.end_headers()
        self.wfile.write(body)

    def _handle(self, method):
        n = int(self.headers.get('Content-Length') or 0)
        body = self.rfile.read(n) if n else b''
        try:
            preview = body.decode('utf-8')
        except UnicodeDecodeError:
            preview = body.decode('latin1')
        log({
            't': time.strftime('%H:%M:%S'),
            'method': method,
            'path': self.path,
            'len': n,
            'body_utf8': preview[:3000],
            'body_hex': body[:4096].hex(),
            'headers': {k: v for k, v in self.headers.items()},
        })
        if self.path.split('?')[0] == '/health':
            with open(HEALTH, 'rb') as f:
                data = f.read()
            self._send(200, data)
        else:
            self._send(200, b'{}')

    def do_POST(self):
        self._handle('POST')

    def do_GET(self):
        self._handle('GET')

    def log_message(self, *a):
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=8086)
    args = ap.parse_args()
    srv = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    log({'t': time.strftime('%H:%M:%S'), 'event': 'listen', 'port': args.port})
    print('listening', args.port, flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == '__main__':
    main()
