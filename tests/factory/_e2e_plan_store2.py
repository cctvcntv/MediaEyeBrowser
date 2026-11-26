# -*- coding: utf-8 -*-
"""E2E v2：两个不同页面各跑一次（排除去重），并用 mobile_debug 的方案观测行确认真实生效方案"""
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
LOG = os.path.join(ROOT, 'mobile_debug.log')


def page(tag, start):
    arts = ''.join(
        '<div><a href="http://127.0.0.1:8899/%s/%d">%s测试文章 %d：某地通报安全隐患整改进展情况</a>'
        '<p>第 %d 段：联合检查组对重点场所逐项排查，问题清单当场交办，限期整改并向社会公布结果。</p></div>'
        % (tag, i, tag.upper(), i, i) for i in range(start, start + 20))
    return ('<!doctype html><meta charset="utf-8"><title>%s 内容页</title><body>%s</body>' % (tag, arts)).encode('utf-8')


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        b = page('b' if self.path.startswith('/b') else 'a', 101 if self.path.startswith('/b') else 1)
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
ini_set('stream_enabled', '1')
ini_set('ua_profile', '0')
Q.kill_all()
time.sleep(1)
app = Q.App().start(wait=22)
time.sleep(2.5)


def hook(cmd, params, wait=1.4):
    json.dump({"cmd": cmd, "params": params}, open(CMD, 'w', encoding='utf-8'))
    Q.u32.PostMessageW(app.hwnd, 0x8000 + 21, 0, 0)
    time.sleep(wait)


def count():
    return db("SELECT COUNT(*) FROM posts")[0][0]


def tail_log():
    if not os.path.exists(LOG):
        return []
    return [l for l in open(LOG, encoding='utf-8', errors='replace').read().split('\n') if 'browse-plan' in l][-2:]


base = {"speed": 1, "readSec": 2, "dwellMax": 1, "scrollMin": 60, "scrollMax": 95,
        "backMin": 3, "backMax": 10, "backPct": 15, "clickPct": 0, "topPct": 5,
        "deepMin": 4, "deepMax": 8, "mouseSpeed": 8, "keyPct": 0, "extractSec": 3,
        "maxMin": 2, "anthropo": 1, "mouseMove": 1, "clickLinks": 1, "scrollSmooth": 1}
res = {}
try:
    for tag, path, store in (('a', '/a', 0), ('b', '/b', 1)):
        url = 'http://127.0.0.1:8899' + path
        hook('bm_add', {"name": "QA站" + tag, "url": url, "platform": "generic"}, 1.6)
        rows = db("SELECT id FROM bookmarks WHERE url=? ORDER BY id DESC LIMIT 1", (url,))
        bmId = rows[0][0] if rows else 0
        name = 'QA-STOR%d' % store
        hook('plan_save', dict(base, name=name, site='127.0.0.1', store=store), 1.8)
        pid = db("SELECT id FROM browse_plans WHERE name=?", (name,))
        pid = pid[0][0] if pid else 0
        hook('plan_assign', {"bmId": bmId, "planId": pid}, 1.0)
        before = count()
        hook('open_url', {"url": url, "platform": "generic"}, 6.0)
        hook('close_work', {}, 1.2)
        hook('start_browse', {"platform": "generic"}, 1.2)
        print('  [%s store=%d] 绑定计划=%s 起始 posts=%d；日志：%s' % (tag, store, pid, before, tail_log()[-1:]))
        time.sleep(24)
        hook('stop_browse', {}, 1.2)
        after = count()
        res[tag] = after - before
        print('  [%s store=%d] 结束 posts=%d → 增量 %+d' % (tag, store, after, after - before))
    print('\n结果: store=0 增量=%+d（期望 0） / store=1 增量=%+d（期望 >0）' % (res['a'], res['b']))
    print('判定:', 'PASS' if res['a'] == 0 and res['b'] > 0 else 'FAIL')
finally:
    try:
        for (bid,) in db("SELECT id FROM bookmarks WHERE url LIKE 'http://127.0.0.1:8899/%'"):
            hook('plan_assign', {"bmId": bid, "planId": 0}, 0.6)
            hook('bm_del', {"id": bid}, 0.6)
        for (pid,) in db("SELECT id FROM browse_plans WHERE name LIKE 'QA-%'"):
            hook('plan_del', {"id": pid}, 0.6)
        hook('plan_default', {"id": 2}, 0.6)
    except Exception as e:
        print('清理异常', e)
    app.stop()
    ini_set('stream_enabled', snap['stream'])
    ini_set('ua_profile', snap['ua'])
    srv.shutdown()
    print('清理: QA方案残留=%d 默认=%s ini(ua=%s stream=%s)'
          % (db("SELECT COUNT(*) FROM browse_plans WHERE name LIKE 'QA-%'")[0][0],
             db("SELECT name FROM browse_plans WHERE is_default=1"), ini_get('ua_profile'), ini_get('stream_enabled')))
