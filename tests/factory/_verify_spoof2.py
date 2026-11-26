# -*- coding: utf-8 -*-
"""伪装验证：本地起一个打印 UA 的页面，分别在 ua_profile=4/0 下打开并截屏（置前后重试）"""
import http.server
import json
import os
import socketserver
import threading
import time

from PIL import Image

import qa_lib as Q

ROOT = Q.ROOT
INI = os.path.join(ROOT, 'mediaeye.ini')
CMD = os.path.join(ROOT, '_dev', 'panel_cmd.json')

PAGE = """<!doctype html><meta charset=utf-8>
<body style="margin:0;background:#fff;color:#000;font:700 40px/1.5 'Microsoft YaHei',monospace">
<div id=ua style="padding:40px"></div>
<script>
var ua = navigator.userAgent;
var mob = /Android|iPhone|Mobile|HarmonyOS|HuaweiBrowser/i.test(ua);
document.getElementById('ua').innerHTML =
  '<div style="font-size:56px;color:' + (mob ? '#0a0' : '#c00') + '">' +
  (mob ? 'MOBILE-VIEW 移动版' : 'DESKTOP-VIEW 桌面版') + '</div>' +
  '<div style="font-size:26px;margin-top:18px">UA: ' + ua + '</div>' +
  '<div style="font-size:26px">viewport: ' + innerWidth + 'x' + innerHeight +
  ' | touch: ' + ('ontouchstart' in window) + '</div>';
document.title = mob ? 'MOBILE' : 'DESKTOP';
</script></body>"""


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        b = PAGE.encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def log_message(self, *a):
        pass


def read_ini():
    d = {}
    for line in open(INI, encoding='utf-8', errors='replace'):
        if '=' in line and not line.strip().startswith(';'):
            k, v = line.split('=', 1)
            d[k.strip()] = v.strip()
    return d


def set_ini(key, val):
    lines = open(INI, encoding='utf-8', errors='replace').read().split('\n')
    hit = False
    for i, l in enumerate(lines):
        if l.strip().startswith(key + '='):
            lines[i] = '%s=%s' % (key, val)
            hit = True
    if not hit:
        lines.append('%s=%s' % (key, val))
    open(INI, 'w', encoding='utf-8', newline='').write('\n'.join(lines))


srv = socketserver.TCPServer(('127.0.0.1', 8899), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
print('本地 UA 页面: http://127.0.0.1:8899/')

orig = read_ini().get('ua_profile', '0')
json.dump({"cmd": "open_url", "params": {"url": "http://127.0.0.1:8899/", "platform": ""}},
          open(CMD, 'w', encoding='utf-8'))
env_note = None
try:
    for prof, tag in (('4', 'android'), ('0', 'native')):
        set_ini('ua_profile', prof)
        Q.kill_all()
        time.sleep(1)
        app = Q.App().start(wait=22)
        os.environ['MEB_TEST_PANEL_CMD'] = '1'
        Q.u32.PostMessageW(app.hwnd, 0x8000 + 21, 0, 0)
        time.sleep(8)
        best = None
        for k in range(4):                       # 置前 + 重试，避开冻结/错窗口帧
            app.activate()
            time.sleep(0.8)
            p = app.shot('sp_%s_%d' % (tag, k))
            img = Image.open(p).convert('RGB')
            l, t, r, b = app.rect
            crop = img.crop((l, t, r, b))
            px = crop.resize((60, 40)).load()
            ink = sum(1 for y in range(40) for x in range(60)
                      if abs(px[x, y][0] - 255) + abs(px[x, y][1] - 255) + abs(px[x, y][2] - 255) > 60)
            if best is None or ink > best[0]:
                best = (ink, crop)
        ink, crop = best
        out = os.path.join(Q.SHOTS, 'spoof_%s.png' % tag)
        crop.resize((crop.width // 2, crop.height // 2)).save(out)
        print('%s: 非白像素=%d → %s' % (tag, ink, out))
        app.stop()
finally:
    set_ini('ua_profile', orig)
    srv.shutdown()
    print('已恢复 ua_profile =', orig)
