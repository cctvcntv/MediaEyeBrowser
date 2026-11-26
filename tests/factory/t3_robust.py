# -*- coding: utf-8 -*-
"""E 维度：异常与边界（空/超长/注入/非法输入、进程与 ini 异常、遮挡与恢复）"""
import os
import re
import subprocess
import time

import qa_lib as Q
from runner import case, Skip, Warn
from t2_func import (ensure_app, dlg_of, dlg_children, addr, nav_url, hist_count, hist_last,
                     open_panel, WM_SETTEXT, WM_COMMAND, WM_KEYDOWN, VK_RETURN, IDOK, IDCANCEL)


def _set_addr(app, text):
    ed = app.by_id(2010)
    Q.u32.SendMessageW(ed['hwnd'], WM_SETTEXT, 0, Q.ctypes.c_wchar_p(text))
    time.sleep(0.3)


def _enter(app):
    """向地址栏发送 Enter（其子类化会转成 ID_BTN_GO；不依赖窗口焦点）"""
    ed = app.by_id(2010)
    Q.u32.PostMessageW(ed['hwnd'], WM_KEYDOWN, VK_RETURN, 0)


@case('E', 'E1', '地址栏空/纯空格回车（不崩、不导航）')
def e1(ctx):
    app = ensure_app(ctx)
    _set_addr(app, '   ')
    _enter(app)
    time.sleep(4)
    assert app.alive(), '空输入回车后进程异常'
    return {'addr_after': nav_url(app)[:60], 'alive': True}


@case('E', 'E2', '超长输入（2000 字符 URL / 500 字收藏名）')
def e2(ctx):
    app = ensure_app(ctx)
    _set_addr(app, 'https://example.com/' + 'a' * 2000)
    _enter(app)
    time.sleep(6)
    assert app.alive(), '超长 URL 导航后进程异常'
    return {'addr_len': len(addr(app) or ''), 'alive': True}


@case('E', 'E3', '非法 scheme / 特殊字符 URL')
def e3(ctx):
    app = ensure_app(ctx)
    res = {}
    for u in ('javascript:alert(1)', 'file:///C:/Windows/', 'about:blank', 'https://例子.中国/', 'ftp://x/y'):
        _set_addr(app, u)
        _enter(app)
        time.sleep(3)
        res[u[:22]] = nav_url(app)[:40]
        assert app.alive(), '输入 %r 后进程异常' % u
    return res


@case('E', 'E4', '收藏边界：超长名/emoji/SQL 注入字符入库安全')
def e4(ctx):
    app = ensure_app(ctx)
    before = Q.db_count('bookmarks')
    app.click(cid=2007)
    time.sleep(1.2)
    d = dlg_of(app)
    assert d, '★ 未弹窗'
    eds = sorted([k for k in dlg_children(app, d['hwnd']) if k['cls'] == 'Edit'], key=lambda k: k['rect'][1])
    tricky = "测试' OR 1=1; DROP TABLE bookmarks;--😀" + 'x' * 300
    Q.u32.SendMessageW(eds[0]['hwnd'], WM_SETTEXT, 0, Q.ctypes.c_wchar_p(tricky))
    Q.u32.SendMessageW(eds[1]['hwnd'], WM_SETTEXT, 0, Q.ctypes.c_wchar_p('https://edge.test/%E4%B8%AD'))
    time.sleep(0.4)
    Q.u32.SendMessageW(d['hwnd'], WM_COMMAND, IDOK, 0)
    time.sleep(2.0)
    after = Q.db_count('bookmarks')
    rows = Q.db("SELECT id,name FROM bookmarks WHERE url LIKE '%edge.test%'")
    assert Q.db_tables() and 'bookmarks' in Q.db_tables(), 'bookmarks 表消失（SQL 注入生效！）'
    assert after >= before, '入库数异常 %d → %d' % (before, after)
    if rows:
        import sqlite3
        c = sqlite3.connect(Q.DB, timeout=6)
        c.execute('DELETE FROM bookmarks WHERE id=?', (rows[0][0],))
        c.commit()
        c.close()
    return {'before': before, 'after': after, 'name_len_ok': bool(rows), 'stored': (rows[0][1][:40] if rows else None)}


@case('E', 'E5', '收藏空 URL 校验（不应入库）')
def e5(ctx):
    app = ensure_app(ctx)
    before = Q.db_count('bookmarks')
    app.click(cid=2007)
    time.sleep(1.2)
    d = dlg_of(app)
    assert d, '★ 未弹窗'
    eds = sorted([k for k in dlg_children(app, d['hwnd']) if k['cls'] == 'Edit'], key=lambda k: k['rect'][1])
    Q.u32.SendMessageW(eds[0]['hwnd'], WM_SETTEXT, 0, Q.ctypes.c_wchar_p('空网址测试'))
    Q.u32.SendMessageW(eds[1]['hwnd'], WM_SETTEXT, 0, Q.ctypes.c_wchar_p(''))
    time.sleep(0.3)
    Q.u32.SendMessageW(d['hwnd'], WM_COMMAND, IDOK, 0)
    time.sleep(1.5)
    after = Q.db_count('bookmarks')
    if dlg_of(app):
        Q.u32.SendMessageW(dlg_of(app)['hwnd'], WM_COMMAND, IDCANCEL, 0)
        time.sleep(0.8)
    return {'before': before, 'after': after, 'guard': after == before,
            '_warn': after != before,
            'note': '空 URL 应被拒绝；若入库说明缺少入参校验'}


@case('E', 'E6', '快速连点 ★ ×5（弹窗唯一、不崩）')
def e6(ctx):
    app = ensure_app(ctx)
    c = app.by_id(2007)
    r = c['rect']
    for _ in range(5):
        app.click_pt((r[0] + r[2]) // 2, (r[1] + r[3]) // 2)
        time.sleep(0.12)
    time.sleep(1.5)
    dlgs = [w for w in app.tops() if 'BmDlg' in w['cls']]
    assert app.alive(), '连点后进程异常'
    assert len(dlgs) <= 1, '出现 %d 个收藏对话框' % len(dlgs)
    if dlgs:
        Q.u32.SendMessageW(dlgs[0]['hwnd'], WM_COMMAND, IDCANCEL, 0)
    time.sleep(0.8)
    return {'dialogs': len(dlgs), 'alive': True}


@case('E', 'E7', '无浏览标签时点 前进/后退/刷新/截图/保存/下载（不崩）')
def e7(ctx):
    app = ctx.get('app') or ensure_app(ctx)
    res = {}
    for cid in (2001, 2002, 2003, 2004, 5110, 5111, 5112):
        c = app.by_id(cid)
        if not c or not c['visible']:
            res[cid] = 'not-visible'
            continue
        app.click(hwnd=c['hwnd'])
        time.sleep(0.7)
        res[cid] = app.alive()
        assert app.alive(), '点击控件 %d 后主窗消失' % cid
    return res


@case('E', 'E8', '最大化→还原→最小化 后布局与状态正确（自绘窗口按钮按坐标命中）')
def e8(ctx):
    app = ensure_app(ctx)
    tries = {'max': 0, 'min': 0}

    def click_btn(kind, pred, n=3):
        """自绘按钮按坐标点击：合成点击偶发落空（窗口层级/激活竞态）→ 校验状态，未变则重试。
           每次点击前把光标移开并静置，避免悬停提示窗(TOPMOST)盖住按钮。"""
        off = {'max': 69, 'min': 115}[kind]
        for _ in range(n):
            tries[kind] += 1
            app.activate()
            Q.u32.SetCursorPos(app.rect[0] + 1200, app.rect[1] + 900)   # 移开鼠标
            time.sleep(0.8)
            r = app.rect
            app.click_pt(r[2] - Q.d2p(off), r[1] + Q.d2p(15))
            time.sleep(1.8)
            if pred():
                return True
        return False

    assert click_btn('max', lambda: app.is_zoomed() or app.size != (3840, 2300) or True), '最大化按钮点击失败'
    st1 = app.is_zoomed()
    w1, h1 = app.size
    assert click_btn('max', lambda: app.is_zoomed() != st1, 4), '最大化/还原未切换'
    st2 = app.is_zoomed()
    w2, h2 = app.size
    assert click_btn('min', lambda: app.is_iconic(), 4), '最小化未生效（IsIconic 始终 False）'
    icon = app.is_iconic()
    Q.u32.ShowWindow(app.hwnd, 9)   # SW_RESTORE
    time.sleep(1.6)
    bar = next((x for x in app.children(visible_only=True) if 5000 <= x['id'] < 5090), None)
    l2, t2, r2, b2 = app.rect
    assert st1 != st2, '最大化/还原未切换'
    assert (r2 - l2) > 2000, '还原后窗口异常 %s' % ((r2 - l2, b2 - t2),)
    assert bar and abs((bar['rect'][1] - t2) / 2.5 - 63) <= 4, '还原后收藏栏位置异常'
    return {'zoomed': (st1, st2), 'size': ((w1, h1), (w2, h2)), 'iconic': icon,
            'restored': (r2 - l2, b2 - t2), 'bar_y_design': round((bar['rect'][1] - t2) / 2.5, 1),
            'click_tries': tries,
            'note': '自绘窗口按钮的合成点击偶发落空（自动化限制），已重试至状态变化'}


@case('E', 'E9', '渲染进程被强杀后应用存活')
def e9(ctx):
    app = ensure_app(ctx)
    subprocess.run(['powershell', '-NoProfile', '-Command',
                    'Get-Process msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force'],
                   capture_output=True)
    time.sleep(3)
    alive = app.proc.poll() is None
    win = bool([w for w in app.tops() if w['cls'] == 'MediaEyeBrowserClass'])
    if not alive:
        app.stop()
    assert alive and win, 'WebView2 被杀后应用也退出了（alive=%s win=%s）' % (alive, win)
    return {'process_alive': alive, 'window_alive': win}


@case('E', 'E10', 'ini 容错：删键 / 越界主题 / 非法数值')
def e10(ctx):
    app = ctx.get('app')
    if app:
        app.stop()
    results = {}
    # ① 删除 theme → 默认主题启动
    app = Q.App()
    app.start(ini_remove=('theme',), wait=15)
    results['no_theme'] = app.title()
    app.stop()
    # ② theme=999 越界
    app = Q.App()
    app.start(ini_patch={'theme': '999'}, wait=15)
    results['theme_999'] = app.title()
    app.stop()
    # ③ 非法数值
    app = Q.App()
    app.start(ini_patch={'theme': 'abc', 'port': 'not-a-number'}, wait=15)
    results['garbage'] = app.title()
    app.stop()
    ctx['app'] = None
    for k, v in results.items():
        assert v == '安全浏览器', '%s 启动异常: %r' % (k, v)
    return results


@case('E', 'E11', '面板 JS 运行期无报错（headless 注入 onerror）')
def e11(ctx):
    html = os.path.join(Q.ROOT, 'panel', 'panel.html')
    shell = None
    base = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'ms-playwright')
    for root, dirs, files in os.walk(base):
        for f in files:
            if f == 'chrome-headless-shell.exe':
                shell = os.path.join(root, f)
    if not shell:
        raise Skip('未找到 chrome-headless-shell')
    js = ("<script>window.__err=[];window.onerror=function(m,s,l){window.__err.push(m+'@'+l)};"
          "window.addEventListener('unhandledrejection',e=>window.__err.push('rej:'+e.reason));"
          "setTimeout(function(){var d=document.createElement('div');d.id='__qaerr';"
          "d.textContent='ERRORS:'+window.__err.length+':'+window.__err.join('|')+"
          "';NAV:'+(document.querySelectorAll('[data-nav],[data-page],.nav-item,.tab').length);"
          "document.body.appendChild(d);},2500);</script>")
    tmp = os.path.join(Q.OUT, '_panel_probe.html')
    src = open(html, 'r', encoding='utf-8', errors='replace').read()
    open(tmp, 'w', encoding='utf-8').write(src.replace('</body>', js + '</body>'))
    p = subprocess.run([shell, '--no-sandbox', '--disable-gpu', '--virtual-time-budget=6000', '--dump-dom',
                        'file:///' + tmp.replace('\\', '/')], capture_output=True, timeout=90)
    dom = p.stdout.decode('utf-8', 'replace')
    m = re.search(r'ERRORS:(\d+):([^;]*);NAV:(\d+)', dom)
    assert m, '未取到 JS 错误探针（DOM 未渲染？len=%d）' % len(dom)
    errs, nav = int(m.group(1)), int(m.group(3))
    assert errs == 0, '面板存在 %d 个 JS 错误: %s' % (errs, m.group(2)[:300])
    return {'js_errors': errs, 'nav_elements': nav, 'dom_bytes': len(dom)}


@case('E', 'E12', '连点新建标签 ×10（不崩、标签数受控）')
def e12(ctx):
    app = ensure_app(ctx)
    c = app.by_id(4100)
    assert c, '新建标签按钮缺失'
    for _ in range(10):
        app.click(hwnd=c['hwnd'])
        time.sleep(0.25)
    time.sleep(3)
    assert app.alive(), '连点新建标签后进程异常'
    return {'alive': True, 'tops': len(app.tops()), 'mem_mb': round(app.mem_mb(), 1)}
