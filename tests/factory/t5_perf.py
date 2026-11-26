# -*- coding: utf-8 -*-
"""P 维度：性能 / 幂等 / 资源稳定性"""
import os
import sqlite3
import time

import qa_lib as Q
from runner import case, Skip, Warn
from t2_func import (ensure_app, addr, nav_url, hist_count, hist_last, type_in_addr,
                     WM_SETTEXT, WM_KEYDOWN, VK_RETURN)


@case('P', 'P1', '冷启动耗时与资源基线')
def p1(ctx):
    app = ctx.get('app')
    if app:
        app.stop()
    a = Q.App().start(wait=30)
    base = {'startup_s': round(a.startup_s, 2), 'mem_mb': round(a.mem_mb(), 1), 'gdi': a.gdi(),
            'user': a.userobj(), 'controls': len(a.children())}
    ctx['app'] = a
    assert a.startup_s < 20, '冷启动 %.1fs 超时' % a.startup_s
    assert a.gdi() < 400, '启动即占用 GDI %d' % a.gdi()
    return base


@case('P', 'P2', '反复开关右栏 30 次：句柄/内存不泄漏')
def p2(ctx):
    app = ensure_app(ctx)
    time.sleep(2.5)          # 等启动期后台工作（账号巡检/图标预取/WebView2 初始化）落定，避免与开关点击抢 UI 线程
    c = app.by_id(5090)
    assert c, '信息流开关（5090）未创建：主窗控件缺失'
    g0, u0, m0 = app.gdi(), app.userobj(), app.mem_mb()
    for i in range(30):
        app.click(hwnd=c['hwnd'])
        time.sleep(0.18)
    time.sleep(2)
    g1, u1, m1 = app.gdi(), app.userobj(), app.mem_mb()
    assert app.alive(), '反复开关右栏后进程异常'
    assert g1 - g0 <= 40, 'GDI 句柄增长 %d（%d→%d）' % (g1 - g0, g0, g1)
    assert u1 - u0 <= 40, 'USER 句柄增长 %d（%d→%d）' % (u1 - u0, u0, u1)
    assert m1 - m0 <= 120, '内存增长 %.1f MB' % (m1 - m0)
    return {'gdi': (g0, g1), 'user': (u0, u1), 'mem_mb': (round(m0, 1), round(m1, 1))}


@case('P', 'P3', '重复导航幂等（同 URL ×5）')
def p3(ctx):
    app = ensure_app(ctx)
    h0 = hist_count()
    for i in range(5):
        type_in_addr(app, 'https://example.com/')
        time.sleep(3.5)
    h1 = hist_count()
    assert h1 > h0, '重复导航未产生浏览记录（%d → %d）' % (h0, h1)
    assert app.alive(), '重复导航后进程异常'
    return {'history': (h0, h1), 'latest': hist_last(1)[0][:2], 'mem_mb': round(app.mem_mb(), 1)}


@case('P', 'P4', '大数据量：预警 500 行时启动与列表承载')
def p4(ctx):
    app = ctx.get('app')
    if app:
        app.stop()
    conn = sqlite3.connect(Q.DB, timeout=8)
    now = int(time.time())
    conn.executemany(
        'INSERT INTO alerts(platform,title,url,severity,time,author) VALUES(?,?,?,?,?,?)',
        [('__qa_bulk', 'QA压测%d' % i, 'https://qa.test/%d' % i, 1, now, 'qa') for i in range(500)])
    conn.commit()
    conn.close()
    a = Q.App().start(wait=30)
    lv = a.by_id(6102)
    rows = Q.u32.SendMessageW(lv['hwnd'], 0x1004, 0, 0) if lv else -1
    out = {'startup_s': round(a.startup_s, 2), 'mem_mb': round(a.mem_mb(), 1), 'listview_rows': rows,
           'note': '列表有 100 行显示上限（500 行数据不得导致崩溃）'}
    a.stop()
    conn = sqlite3.connect(Q.DB, timeout=8)
    conn.execute("DELETE FROM alerts WHERE platform='__qa_bulk'")
    conn.commit()
    conn.close()
    ctx['app'] = None
    assert out['startup_s'] < 20, '有 500 行预警时启动 %.1fs（疑崩溃/卡死）' % out['startup_s']
    assert rows <= 1000, '列表行数异常 %s' % rows
    return out


@case('P', 'P5', '重复保存相同收藏的行为一致性')
def p5(ctx):
    app = ensure_app(ctx)
    from t2_func import dlg_of, dlg_children, WM_COMMAND, IDOK
    before = Q.db_count('bookmarks')
    for k in range(2):
        app.click(cid=2007)
        time.sleep(1.1)
        d = dlg_of(app)
        assert d, '★ 未弹窗'
        eds = sorted([x for x in dlg_children(app, d['hwnd']) if x['cls'] == 'Edit'], key=lambda x: x['rect'][1])
        Q.u32.SendMessageW(eds[0]['hwnd'], WM_SETTEXT, 0, Q.ctypes.c_wchar_p('QA幂等书签'))
        Q.u32.SendMessageW(eds[1]['hwnd'], WM_SETTEXT, 0, Q.ctypes.c_wchar_p('https://idem.qa/1'))
        time.sleep(0.3)
        Q.u32.SendMessageW(d['hwnd'], WM_COMMAND, IDOK, 0)
        time.sleep(1.5)
    after = Q.db_count('bookmarks')
    dup = Q.db("SELECT COUNT(*) FROM bookmarks WHERE url='https://idem.qa/1'")[0][0]
    conn = sqlite3.connect(Q.DB, timeout=8)
    conn.execute("DELETE FROM bookmarks WHERE url='https://idem.qa/1'")
    conn.commit()
    conn.close()
    assert dup == 1, '同 URL 重复保存产生 %d 行（幂等性缺陷）' % dup
    return {'before': before, 'after': after, 'same_url_rows': dup, 'idempotent': True}


@case('P', 'P6', '长时运行稳定性（60s 空转采样）')
def p6(ctx):
    app = ensure_app(ctx)
    samples = []
    for i in range(6):
        time.sleep(10)
        samples.append({'t': (i + 1) * 10, 'mem': round(app.mem_mb(), 1), 'gdi': app.gdi(), 'user': app.userobj(),
                        'alive': app.alive()})
        assert app.alive(), '第 %ds 采样时进程已退出' % ((i + 1) * 10)
    g = [s['gdi'] for s in samples]
    m = [s['mem'] for s in samples]
    drift_g = max(g) - min(g)
    drift_m = max(m) - min(m)
    return {'samples': samples, 'gdi_drift': drift_g, 'mem_drift_mb': round(drift_m, 1),
            '_warn': drift_m > 60}
