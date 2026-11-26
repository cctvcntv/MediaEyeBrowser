# -*- coding: utf-8 -*-
"""端到端：站点绑定「store=0 方案」浏览时不入库；绑定 store=1 方案时入库。
   用本地内容页（避免网络抖动），比对 posts 增量。测后清理方案/绑定/ini。"""
import http.server
import json
import os
import socketserver
import sqlite3
import threading
import time

import qa_lib as Q

ROOT = Q.ROOT
INI = os.path.join(ROOT, 'mediaeye.ini')
CMD = os.path.join(ROOT, '_dev', 'panel_cmd.json')
DB = os.path.join(ROOT, 'mediaeye.db')

ART = ''.join(
    '<div class="c"><a href="http://127.0.0.1:8899/a%d">本地测试文章 %d：某地开展安全生产专项检查并及时通报整改情况</a>'
    '<p>第 %d 段正文：为切实加强安全生产监管，相关部门组成联合检查组，对重点场所开展排查，'
    '发现问题立即整改，并将处理结果向社会公开，接受群众监督。</p></div>' % (i, i, i)
    for i in range(1, 26))
PAGE = ('<!doctype html><meta charset="utf-8"><title>本地测试内容站</title>'
        '<body style="font:16px/1.8 sans-serif;max-width:900px;margin:0 auto">'
        '<h1>本地测试内容站</h1>' + ART + '</body>')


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
    for l in open(INI, encoding='utf-8', errors='replace'):
        if l.strip().startswith(k + '='):
            return l.split('=', 1)[1].strip()
    return d


def ini_set(k, v):
    L = open(INI, encoding='utf-8', errors='replace').read().split('\n')
    hit = False
    for i, l in enumerate(L):
        if l.strip().startswith(k + '='):
            L[i] = '%s=%s' % (k, v)
            hit = True
    if not hit:
        L.append('%s=%s' % (k, v))
    open(INI, 'w', encoding='utf-8', newline='').write('\n'.join(L))


def db(sql, args=()):
    c = sqlite3.connect(DB)
    try:
        return c.execute(sql, args).fetchall()
    finally:
        c.close()


srv = socketserver.TCPServer(('127.0.0.1', 8899), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
os.environ['MEB_TEST_PANEL_CMD'] = '1'

snap = {'ua': ini_get('ua_profile', '0'), 'stream': ini_get('stream_enabled', '1')}
print('ini 快照:', snap)
ini_set('stream_enabled', '1')          # 需采集开启才能对比入库差异
ini_set('ua_profile', '0')              # 用桌面 UA，避免移动版页面结构影响提取

Q.kill_all()
time.sleep(1)
app = Q.App().start(wait=22)
time.sleep(2.5)


def hook(cmd, params, wait=1.6):
    json.dump({"cmd": cmd, "params": params}, open(CMD, 'w', encoding='utf-8'))
    Q.u32.PostMessageW(app.hwnd, 0x8000 + 21, 0, 0)
    time.sleep(wait)


def posts():
    return db("SELECT COUNT(*) FROM posts")[0][0]


base = {"speed": 1, "readSec": 2, "dwellMax": 1, "scrollMin": 60, "scrollMax": 95,
        "backMin": 3, "backMax": 10, "backPct": 15, "clickPct": 0, "topPct": 5,
        "deepMin": 4, "deepMax": 8, "mouseSpeed": 8, "keyPct": 0, "extractSec": 3,
        "maxMin": 2, "backMin2": 0}
try:
    # 建测试收藏
    hook('bm_add', {"name": "本地测试内容站", "url": "http://127.0.0.1:8899/", "platform": "generic"}, 2.0)
    rows = db("SELECT id FROM bookmarks WHERE url=? ORDER BY id DESC LIMIT 1", ("http://127.0.0.1:8899/",))
    bmId = rows[0][0] if rows else 0
    print('测试收藏 id =', bmId)

    results = {}
    for tag, store in (('STORE0', 0), ('STORE1', 1)):
        p = dict(base, name='QA-' + tag, site='127.0.0.1', store=store,
                 anthropo=1, mouseMove=1, clickLinks=1, scrollSmooth=1)
        p.pop('backMin2', None)
        hook('plan_save', p, 2.0)
        r = db("SELECT id FROM browse_plans WHERE name=?", ('QA-' + tag,))
        pid = r[0][0] if r else 0
        hook('plan_assign', {"bmId": bmId, "planId": pid}, 1.2)
        bound = db("SELECT plan_id FROM bookmarks WHERE id=?", (bmId,))[0][0]
        before = posts()
        hook('open_url', {"url": "http://127.0.0.1:8899/", "platform": "generic"}, 6.0)
        hook('close_work', {}, 1.5)
        hook('start_browse', {"platform": "generic"}, 1.5)
        print('  [%s] 绑定=%s 开始浏览，posts=%d' % (tag, bound, before))
        time.sleep(26)
        hook('stop_browse', {}, 1.5)
        after = posts()
        results[tag] = after - before
        print('  [%s] 结束 posts=%d → 增量 %+d' % (tag, after, after - before))

    print('\n结论: store=0 增量=%+d（期望 0），store=1 增量=%+d（期望 >0）'
          % (results['STORE0'], results['STORE1']))
    print('判定:', 'PASS' if results['STORE0'] == 0 and results['STORE1'] > 0 else '需复核')
finally:
    # 清理：解绑、删方案、删测试收藏
    try:
        rows = db("SELECT id FROM bookmarks WHERE url=?", ("http://127.0.0.1:8899/",))
        for (bid,) in rows:
            hook('plan_assign', {"bmId": bid, "planId": 0}, 0.8)
            hook('bm_del', {"id": bid}, 0.8)
        for (pid,) in db("SELECT id FROM browse_plans WHERE name LIKE 'QA-%'"):
            hook('plan_del', {"id": pid}, 0.8)
        hook('plan_default', {"id": 2}, 0.8)
    except Exception as e:
        print('清理异常:', e)
    app.stop()
    ini_set('stream_enabled', snap['stream'])
    ini_set('ua_profile', snap['ua'])
    srv.shutdown()
    left = db("SELECT COUNT(*) FROM browse_plans WHERE name LIKE 'QA-%'")[0][0]
    print('清理后：QA 方案残留=%d，默认=%s，ini 已恢复 ua=%s stream=%s'
          % (left, db("SELECT name FROM browse_plans WHERE is_default=1"), ini_get('ua_profile'), ini_get('stream_enabled')))
