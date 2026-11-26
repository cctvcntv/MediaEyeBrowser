# -*- coding: utf-8 -*-
"""伪装取证 + 方案命令落库验证（一次跑完）
1) ua_profile=4 / 0 各开一个本地"打印 UA/viewport"页面并截屏
2) 通过 MEB_TEST_PANEL_CMD 钩子投递 plan_save / plan_assign / plan_default / plan_del，查 SQLite 验证
"""
import http.server
import json
import os
import socketserver
import sqlite3
import threading
import time

from PIL import Image

import qa_lib as Q

ROOT = Q.ROOT
INI = os.path.join(ROOT, 'mediaeye.ini')
CMD = os.path.join(ROOT, '_dev', 'panel_cmd.json')
DB = os.path.join(ROOT, 'mediaeye.db')

PAGE = """<!doctype html><meta charset="utf-8">
<body style="margin:0;background:#fff;color:#111;font-family:'Microsoft YaHei'">
<div id="o" style="padding:36px"></div>
<script>
var ua = navigator.userAgent;
var mob = /Android|iPhone|Mobile|HarmonyOS|HuaweiBrowser/i.test(ua);
document.getElementById('o').innerHTML =
  '<div style="font-size:58px;font-weight:700;color:' + (mob ? '#0a8a0a' : '#c00000') + '">' +
  (mob ? 'MOBILE 移动版 UA' : 'DESKTOP 桌面版 UA') + '</div>' +
  '<div style="font-size:22px;margin-top:14px">UA = ' + ua + '</div>' +
  '<div style="font-size:22px;margin-top:8px">viewport = ' + innerWidth + ' x ' + innerHeight +
  ' | dpr = ' + devicePixelRatio + ' | touch = ' + ('ontouchstart' in window) + '</div>';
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


def ini_get(k, d=''):
    for line in open(INI, encoding='utf-8', errors='replace'):
        if line.strip().startswith(k + '='):
            return line.split('=', 1)[1].strip()
    return d


def ini_set(k, v):
    lines = open(INI, encoding='utf-8', errors='replace').read().split('\n')
    hit = False
    for i, l in enumerate(lines):
        if l.strip().startswith(k + '='):
            lines[i] = '%s=%s' % (k, v)
            hit = True
    if not hit:
        lines.append('%s=%s' % (k, v))
    open(INI, 'w', encoding='utf-8', newline='').write('\n'.join(lines))


def db_one(sql, args=()):
    c = sqlite3.connect(DB)
    try:
        return c.execute(sql, args).fetchall()
    finally:
        c.close()


def shot_page(tag):
    best = None
    for _ in range(4):
        app.activate()
        time.sleep(0.7)
        l, t, r, b = app.rect
        img = Image.open(app.shot('sp_%s' % tag)).convert('RGB').crop((l, t, r, b))
        small = img.resize((80, 50))
        px = small.load()
        ink = sum(1 for y in range(50) for x in range(80)
                  if abs(px[x, y][0] - 255) + abs(px[x, y][1] - 255) + abs(px[x, y][2] - 255) > 40)
        if best is None or ink > best[0]:
            best = (ink, img)
    ink, img = best
    out = os.path.join(Q.SHOTS, 'spoof_%s.png' % tag)
    img.resize((img.width // 2, img.height // 2)).save(out)
    return ink, out


srv = socketserver.TCPServer(('127.0.0.1', 8899), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
os.environ['MEB_TEST_PANEL_CMD'] = '1'

orig = ini_get('ua_profile', '0')
app = None
try:
    # ---------- A. 伪装 ----------
    for prof, tag in (('4', 'android'), ('0', 'native')):
        ini_set('ua_profile', prof)
        Q.kill_all()
        time.sleep(1)
        app = Q.App().start(wait=22)
        time.sleep(2)
        json.dump({"cmd": "open_url", "params": {"url": "http://127.0.0.1:8899/", "platform": ""}},
                  open(CMD, 'w', encoding='utf-8'))
        Q.u32.PostMessageW(app.hwnd, 0x8000 + 21, 0, 0)
        time.sleep(6)
        json.dump({"cmd": "close_work", "params": {}}, open(CMD, 'w', encoding='utf-8'))
        Q.u32.PostMessageW(app.hwnd, 0x8000 + 21, 0, 0)
        time.sleep(5)
        ink, out = shot_page(tag)
        print('[伪装] %-7s 非白像素=%-4d → %s' % (tag, ink, out))
        app.stop()
        app = None
        time.sleep(1)

    # ---------- B. 方案命令落库 ----------
    ini_set('ua_profile', '4')
    Q.kill_all()
    time.sleep(1)
    app = Q.App().start(wait=22)
    time.sleep(2)
    before = db_one("SELECT COUNT(*) FROM browse_plans")[0][0]
    bm = db_one("SELECT id,name FROM bookmarks WHERE is_folder=0 AND url<>'' LIMIT 1")
    bmId = bm[0][0] if bm else 0
    print('\n[方案] 初始方案数=%d，测试收藏=%s' % (before, bm[0] if bm else None))

    def send(cmd, params, wait=1.6):
        json.dump({"cmd": cmd, "params": params}, open(CMD, 'w', encoding='utf-8'))
        Q.u32.PostMessageW(app.hwnd, 0x8000 + 21, 0, 0)
        time.sleep(wait)

    send('plan_save', {"id": 0, "name": "QA-站点专属", "site": "127.0.0.1",
                       "speed": 2, "readSec": 2, "dwellMax": 1, "scrollMin": 70, "scrollMax": 100,
                       "backPct": 10, "clickPct": 5, "topPct": 5, "deepMin": 4, "deepMax": 8,
                       "mouseSpeed": 9, "keyPct": 40, "extractSec": 3, "store": 0,
                       "backMin": 2, "backMax": 6, "scrollSmooth": 1, "clickLinks": 1,
                       "mouseMove": 1, "anthropo": 1, "maxMin": 2}, 2.0)
    rows = db_one("SELECT id,name,site,builtin,cfg FROM browse_plans WHERE name='QA-站点专属'")
    print('  plan_save →', '新建成功 id=%s site=%s builtin=%s' % (rows[0][0], rows[0][2], rows[0][3]) if rows else '失败')
    newId = rows[0][0] if rows else 0
    cfg = rows[0][4] if rows else ''
    print('    cfg 抽查: keyPct=40 →', 'keyPct=40' in cfg, '| store=0 →', 'store=0' in cfg)

    if newId and bmId:
        send('plan_assign', {"bmId": bmId, "planId": newId})
        got = db_one("SELECT plan_id FROM bookmarks WHERE id=?", (bmId,))
        print('  plan_assign → bookmarks.plan_id =', got[0][0] if got else '?', '(期望 %d)' % newId)

    send('plan_default', {"id": newId})
    dflt = db_one("SELECT id,name FROM browse_plans WHERE is_default=1")
    print('  plan_default →', dflt)

    send('plan_del', {"id": newId})           # 默认方案不可删
    still = db_one("SELECT COUNT(*) FROM browse_plans WHERE id=?", (newId,))[0][0]
    print('  plan_del(默认) → 仍存在=%s（期望 True，默认方案拒删）' % bool(still))

    send('plan_del', {"id": 1})               # 内置不可删
    b1 = db_one("SELECT COUNT(*) FROM browse_plans WHERE id=1")[0][0]
    print('  plan_del(内置) → 仍存在=%s（期望 True）' % bool(b1))

    # 复原：默认改回 2，删除 QA 方案，收藏解绑
    send('plan_default', {"id": 2})
    if bmId:
        send('plan_assign', {"bmId": bmId, "planId": 0})
    if newId:
        send('plan_del', {"id": newId}, 2.0)
    print('  复原后默认=', db_one("SELECT id,name FROM browse_plans WHERE is_default=1"),
          '| 方案数=', db_one("SELECT COUNT(*) FROM browse_plans")[0][0],
          '| 测试收藏 plan_id=', db_one("SELECT plan_id FROM bookmarks WHERE id=?", (bmId,))[0][0] if bmId else '-')
finally:
    if app:
        app.stop()
    ini_set('ua_profile', orig)
    srv.shutdown()
    print('\n已恢复 ua_profile =', orig)
