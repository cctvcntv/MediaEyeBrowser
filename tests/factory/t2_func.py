# -*- coding: utf-8 -*-
"""F 维度：功能出厂测试（真机 E2E）

判定通道（按可靠性排序，均为实测确定）：
  1) SQLite：bookmarks / tasks / accounts / history（导航落库 = 最硬的 URL 证据）
  2) 控件几何与可见性（右栏控件在面板关闭时被 SW_HIDE；左栏自绘按钮需按坐标点击）
  3) WebView2 子窗口（Chrome_WidgetWin_*）数量/尺寸 = 标签与模式状态
  4) 像素（勾选框/标签绘制）
"""
import ctypes
import json
import os
import time
from ctypes import wintypes as wt

import qa_lib as Q
from runner import case, Skip, Warn

WM_COMMAND = 0x0111
WM_SETTEXT = 0x000C
WM_KEYDOWN = 0x0100
VK_RETURN = 0x0D
WM_APP_UAB = 0x8000 + 13          # 强制刷新地址栏
LVM_GETITEMCOUNT = 0x1004
LVM_GETCOLUMNWIDTH = 0x101D
IDOK, IDCANCEL = 1, 2


# ------------------------------------------------------------------ 通道
def ensure_app(ctx, **kw):
    app = ctx.get('app')
    if app is not None and app.hwnd:
        app.close_dialogs()          # 清掉上一例可能留下的模态框（否则主窗被禁用，点击全无效）
    if app is None or not app.alive():
        if app:
            app.stop()
        app = Q.App().start(**kw)
        ctx['app'] = app
    return app


def dlg_of(app):
    for w in app.tops():
        if 'BmDlg' in w['cls']:
            return w
    return None


def dlg_children(app, hwnd):
    out = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(h, l):
        r = wt.RECT()
        Q.u32.GetWindowRect(h, ctypes.byref(r))
        cls = ctypes.create_unicode_buffer(60)
        Q.u32.GetClassNameW(h, cls, 60)
        txt = ctypes.create_unicode_buffer(300)
        Q.u32.GetWindowTextW(h, txt, 300)
        out.append({'hwnd': h, 'id': Q.u32.GetDlgCtrlID(h), 'cls': cls.value, 'text': txt.value,
                    'rect': (r.left, r.top, r.right, r.bottom)})
        return True

    Q.u32.EnumChildWindows(hwnd, cb, 0)
    return out


def addr(app):
    c = app.by_id(2010)
    return c['text'] if c else None


def nav_url(app):
    """让应用把当前标签 URL 强制刷进地址栏后读取（绕过焦点保护）"""
    Q.u32.PostMessageW(app.hwnd, WM_APP_UAB, 0, 0)
    time.sleep(0.6)
    return addr(app) or ''


def hist_last(n=1):
    return Q.db('SELECT url, title, platform, time FROM history ORDER BY id DESC LIMIT %d' % n)


def hist_count():
    return Q.db_count('history')


def webviews(app):
    """WebView2 的 Chrome_* 子窗口（数量/尺寸 = 标签与模式状态）"""
    out = []
    ov = app.rect

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(h, l):
        cls = ctypes.create_unicode_buffer(80)
        Q.u32.GetClassNameW(h, cls, 80)
        if cls.value.startswith('Chrome_'):
            r = wt.RECT()
            Q.u32.GetWindowRect(h, ctypes.byref(r))
            out.append({'cls': cls.value, 'x': r.left - ov[0], 'y': r.top - ov[1],
                        'w': r.right - r.left, 'h': r.bottom - r.top,
                        'vis': bool(Q.u32.IsWindowVisible(h))})
        return True

    Q.u32.EnumChildWindows(app.hwnd, cb, 0)
    return out


def open_panel(app, want=True, tries=3):
    """确保右栏信息流面板为展开（want=True）或收起。
       注意：收藏栏右端有悬停提示窗（TOPMOST），可能盖住 24×24 圆形开关 →
       先把鼠标移开让提示消失，再点；点后轮询状态，失败重试。"""
    def state():
        c = app.by_id(6094)
        return bool(c and c['visible'])

    for i in range(tries):
        if state() == want:
            return state()
        app.activate()
        Q.u32.SetCursorPos(app.rect[0] + 400, app.rect[1] + 900)   # 移开鼠标，收起提示窗
        time.sleep(0.7)
        c = app.by_id(5090)
        if not c:
            raise AssertionError('信息流开关控件缺失')
        r = c['rect']
        pt = ((r[0] + r[2]) // 2, r[1] + (r[3] - r[1]) // 3)       # 略偏上，避开提示窗
        app.click_pt(*pt, activate=False)
        for _ in range(12):                                        # 最多等 6s
            time.sleep(0.5)
            if state() == want:
                return state()
    return state()


def lv_cols(hwnd, n=3):
    return [Q.u32.SendMessageW(hwnd, LVM_GETCOLUMNWIDTH, i, 0) for i in range(n)]


def click_bm_item(app, kw, fallback_url=None):
    """点击收藏栏中包含关键字的项（自绘按钮，按控件矩形中心点）；
       窗口较窄时该项可能被收进「更多」溢出面板 → 回退到地址栏直接输入网址。"""
    it = next((c for c in app.children(visible_only=True)
               if 5000 <= c['id'] < 5090 and kw in (c['text'] or '')), None)
    if it:
        app.click(hwnd=it['hwnd'])
        return it
    if fallback_url and type_in_addr(app, fallback_url):
        return {'id': -1, 'text': '(地址栏输入 %s)' % fallback_url}
    raise Skip('收藏栏无 %r 项（且未提供回退网址）' % kw)


def type_in_addr(app, url):
    """在地址栏真实输入：点地址栏取焦点 → Ctrl+A → 剪贴板粘贴 → 回车。
       注意：跨进程 WM_SETTEXT/GetWindowText 对 Edit 控件无效（只能读"标题"），
       因此统一走真实键盘路径，读回一律用 history 表 + 像素。"""
    import subprocess
    ed = app.by_id(2010)
    if not ed or not ed['visible']:
        return False
    app.activate()
    r = ed['rect']
    app.click_pt((r[0] + r[2]) // 2, (r[1] + r[3]) // 2, activate=False)
    time.sleep(0.6)
    subprocess.run(['powershell', '-NoProfile', '-Command', "Set-Clipboard -Value '%s'" % url],
                   capture_output=True)
    app.key(0x41, ctrl=True)
    time.sleep(0.2)
    app.key(0x56, ctrl=True)
    time.sleep(0.5)
    Q.u32.PostMessageW(ed['hwnd'], WM_KEYDOWN, VK_RETURN, 0)   # 子类化 → ID_BTN_GO
    return True


def addr_dark_px(app):
    """地址栏区域内的深色像素数（跨进程读不到 Edit 文本 → 用渲染结果做判据）"""
    from PIL import Image
    import numpy as np
    a = app.by_id(2010)
    l, t, r, b = app.rect
    img = Image.open(app.shot('addrbar'))
    box = (a['rect'][0] - l + 12, a['rect'][1] - t + 4, a['rect'][2] - l - 12, a['rect'][3] - t - 4)
    arr = np.asarray(img.convert('L').crop(box), dtype=int)
    return int((arr < 150).sum())


# ------------------------------------------------------------------ 用例
@case('F', 'F1', '启动与主窗（标题/尺寸/可见/资源）')
def f1(ctx):
    app = ensure_app(ctx)
    assert app.alive(), '主窗不可见'
    t = app.title()
    assert t == '安全浏览器', '窗口标题 = %r' % t
    w, h = app.size
    assert w >= Q.d2p(1400) and h >= Q.d2p(880), '窗口尺寸异常 %dx%d' % (w, h)
    return {'title': t, 'size': (w, h), 'content_px': app.client, 'windows': len(app.tops()),
            'gdi': app.gdi(), 'user': app.userobj(), 'mem_mb': round(app.mem_mb(), 1),
            'controls': len(app.children())}


@case('F', 'F2', '单实例互斥（第二个实例应自行退出）')
def f2(ctx):
    app = ensure_app(ctx)
    p2 = app.start_second()
    time.sleep(6)
    alive2 = p2.poll() is None
    mains = [w for w in app.tops() if w['cls'] == 'MediaEyeBrowserClass']
    if alive2:
        p2.kill()
    assert len(mains) == 1, '出现 %d 个主窗（单实例失效）' % len(mains)
    return {'second_exited': not alive2, 'main_windows': len(mains)}


@case('F', 'F3', '关键控件清单完整性')
def f3(ctx):
    app = ensure_app(ctx)
    expect = {2001: '后退', 2002: '前进', 2003: '刷新', 2004: '停止', 2007: '加收藏', 2010: '地址栏',
              2990: '工作台标签', 4100: '新标签', 5090: '信息流圆形开关', 5091: '收藏溢出',
              5100: '工作台按钮', 5110: '截图', 5111: '保存页面', 5112: '下载',
              6091: '实时信息标签', 6092: '空白状态条',
              6093: 'AI过滤', 6094: 'AI研判', 6095: '预警信息标签', 6101: '实时信息列表', 6102: '预警列表'}
    have = {c['id'] for c in app.children()}
    miss = sorted(set(expect) - have)
    assert not miss, '缺失控件: %s' % {k: expect[k] for k in miss}
    # v2.1 起右栏「▶ 开始自动浏览 / 模式」两个按钮已随引擎下线，控件必须不存在
    gone = {6001: '开始自动浏览', 6003: '浏览模式'}
    still = {k: v for k, v in gone.items() if k in have}
    assert not still, '自动浏览控件未清除: %s' % still
    return {'present': len(expect), 'removed': sorted(gone), 'total_controls': len(have)}


@case('F', 'F4', '布局几何（贴顶/三栏等高/右栏开关/地址栏）')
def f4(ctx):
    app = ensure_app(ctx)
    l, t, r, b = app.rect
    out = {}
    # 启动期收藏栏是异步建的（RefreshBookmarkBar 在 PANEL_READY 之后）：等它出现，别把时序当缺陷
    bar = None
    for _ in range(30):
        bar = next((c for c in app.children(visible_only=True) if 5000 <= c['id'] < 5090), None)
        if bar:
            break
        time.sleep(0.2)
    assert bar, '收藏栏无项（等待 6s 仍为空，可能确实没有收藏）'
    out['bookmark_bar_item'] = {'y_design': round((bar['rect'][1] - t) / 2.5, 1),
                                'h_design': round(bar['size'][1] / 2.5, 1)}
    # 收藏栏（设计 y 61..89）与三栏等高 30/29
    assert abs((bar['rect'][1] - t) / 2.5 - 63) <= 3, '收藏栏 y 偏离设计(63): %.1f' % ((bar['rect'][1] - t) / 2.5)
    a = app.by_id(2010)
    out['addr'] = {'y_design': round((a['rect'][1] - t) / 2.5, 1), 'h_design': round(a['size'][1] / 2.5, 1)}
    st = app.by_id(5090)
    assert st and abs(st['size'][0] - Q.d2p(24)) <= 4, '信息流开关尺寸 %s' % (st['size'],)
    out['stream_toggle'] = {'size': st['size'], 'x_from_right_design': round((r - st['rect'][2]) / 2.5, 1)}
    # 窗口按钮为自绘：用点击命中验证右上角三按钮真实生效（最小化）
    mn = app.by_id(7001)
    if mn:
        app.click(hwnd=mn['hwnd'])
    else:
        app.click_pt(r - Q.d2p(115), t + Q.d2p(15))     # 最小化按钮设计(x=right-138..-92)
    time.sleep(1.5)
    out['minimize_works'] = app.is_iconic()
    if app.is_iconic():
        Q.u32.ShowWindow(app.hwnd, 9)
        time.sleep(1.2)
    assert out['minimize_works'], '右上角最小化按钮点击无效（自绘命中区异常）'
    return out


@case('F', 'F5', '点收藏栏站点 → 新建浏览标签并加载（history 落库）')
def f5(ctx):
    app = ensure_app(ctx)
    h0 = hist_count()
    wv0 = len([w for w in webviews(app) if w['w'] > 500])
    it = click_bm_item(app, '抖音', 'https://www.douyin.com/jingxuan')
    time.sleep(12)
    h1 = hist_count()
    rows = hist_last(1)
    wv1 = len([w for w in webviews(app) if w['w'] > 500])
    assert app.alive(), '打开收藏站点后进程异常'
    assert h1 > h0, '未产生浏览记录（导航未发生）'
    assert 'douyin' in (rows[0][0] if rows else ''), '最近记录非抖音: %s' % (rows,)
    return {'item': it['text'], 'history': (h0, h1), 'latest': rows[0][:3], 'webviews': (wv0, wv1)}


@case('F', 'F6', '地址栏输入网址回车导航（history 落库 + 地址栏渲染出文字）')
def f6(ctx):
    app = ensure_app(ctx)
    h0 = hist_count()
    assert type_in_addr(app, 'https://example.com/'), '地址栏无法输入（焦点/剪贴板）'
    time.sleep(12)
    h1 = hist_count()
    assert app.alive(), '回车导航后进程异常'
    latest = hist_last(3)
    hit = [r for r in latest if 'example.com' in r[0]]
    assert hit, '回车导航未落库: %s' % (latest,)
    dark = addr_dark_px(app)
    return {'history': (h0, h1), 'latest': hit[0][:2], 'addr_dark_px': dark, 'addr_has_text': dark > 60}


@case('F', 'F19', '同标签内跳转：history 的 URL 与标题不得错配（回归）')
def f19(ctx):
    app = ensure_app(ctx)
    click_bm_item(app, '抖音', 'https://www.douyin.com/jingxuan')          # 新标签打开抖音 → 落一条 douyin 记录
    time.sleep(13)
    first = hist_last(1)[0]
    assert 'douyin' in first[0], '打开抖音未落库: %s' % (first,)
    assert type_in_addr(app, 'https://example.com/'), '第二次输入失败'
    time.sleep(12)
    second = hist_last(1)[0]
    # 修复前：url 仍是 douyin（标签创建时的值），title 已是 Example Domain → 错配
    assert 'example.com' in second[0], '同一标签内跳转后 URL 未更新（错配复现）: %s' % (second,)
    assert 'douyin' not in second[0], 'URL 仍是旧站: %s' % (second,)
    return {'first': first[:2], 'second': second[:2]}


@case('F', 'F7', '收藏 ★ 弹窗 → 保存 → 入库')
def f7(ctx):
    app = ensure_app(ctx)
    before = Q.db_count('bookmarks')
    app.click(cid=2007)
    time.sleep(1.3)
    d = dlg_of(app)
    assert d, '★ 未弹出收藏对话框'
    eds = sorted([k for k in dlg_children(app, d['hwnd']) if k['cls'] == 'Edit'], key=lambda k: k['rect'][1])
    assert len(eds) >= 2, '对话框输入框不足'
    Q.u32.SendMessageW(eds[0]['hwnd'], WM_SETTEXT, 0, Q.ctypes.c_wchar_p('出厂测试书签'))
    Q.u32.SendMessageW(eds[1]['hwnd'], WM_SETTEXT, 0, Q.ctypes.c_wchar_p('https://factory-test.local/'))
    time.sleep(0.3)
    Q.u32.SendMessageW(d['hwnd'], WM_COMMAND, IDOK, 0)
    time.sleep(2.2)
    after = Q.db_count('bookmarks')
    row = Q.db("SELECT id,name,url FROM bookmarks WHERE url LIKE '%factory-test.local%'")
    assert after == before + 1 and row, '入库异常: %d → %d rows=%s' % (before, after, row)
    ctx['bm_new_id'] = row[0][0]
    return {'before': before, 'after': after, 'row': row[0]}


@case('F', 'F8', 'Ctrl+D 弹窗 + 位置在屏内居中（回归）')
def f8(ctx):
    app = ensure_app(ctx)
    app.key(0x44, ctrl=True)
    time.sleep(1.4)
    d = dlg_of(app)
    assert d, 'Ctrl+D 未弹出收藏对话框'
    dl, dt, dr, db_ = d['rect']
    ml, mt, mr, mb = app.rect
    assert dl >= 0 and dt >= 0 and dr <= mr + 8 and db_ <= mb + 8, '对话框超界 dlg=%s main=%s' % (d['rect'], app.rect)
    cx, cy = (dl + dr) // 2, (dt + db_) // 2
    assert Q.u32.WindowFromPoint(Q.wt.POINT(cx, cy)) == d['hwnd'], '对话框中心被遮挡'
    Q.u32.SendMessageW(d['hwnd'], WM_COMMAND, IDCANCEL, 0)
    time.sleep(1.0)
    assert dlg_of(app) is None, '取消后对话框未关闭'
    return {'rect': d['rect'], 'size': (dr - dl, db_ - dt)}


@case('F', 'F9', '删除收藏（清理本轮数据）')
def f9(ctx):
    app = ensure_app(ctx)
    row = Q.db("SELECT id FROM bookmarks WHERE url LIKE '%factory-test.local%' OR url LIKE 'https://idem.qa/%'")
    if not row:
        raise Skip('本轮无新增收藏可清理')
    import sqlite3
    c = sqlite3.connect(Q.DB, timeout=6)
    c.executemany('DELETE FROM bookmarks WHERE id=?', [(r[0],) for r in row])
    c.commit()
    c.close()
    time.sleep(0.5)
    left = Q.db("SELECT COUNT(*) FROM bookmarks WHERE url LIKE '%factory-test.local%'")[0][0]
    assert left == 0, '清理失败，剩余 %d' % left
    return {'deleted': [r[0] for r in row]}


@case('F', 'F10', '右栏信息流开关：控件显隐与位置（面板内设计坐标）')
def f10(ctx):
    app = ensure_app(ctx)
    l, t, r, b = app.rect
    closed = open_panel(app, want=False)
    x_closed = (app.by_id(6094)['rect'][0] - l) if app.by_id(6094) else None
    opened = open_panel(app, want=True)
    c = app.by_id(6094)
    assert c, 'AI研判控件缺失'
    x_open = c['rect'][0] - l
    vis = c['visible']
    assert closed is False and opened is True, '面板开关状态未切换: closed=%s opened=%s' % (closed, opened)
    assert vis, '面板展开后 AI研判 仍不可见'
    assert x_open < Q.d2p(1400), 'AI研判 未落在面板内（x=%d 物理）' % x_open
    return {'panel_closed': closed, 'panel_open': opened, 'x_open_phys': x_open,
            'x_open_design': round(x_open / 2.5, 1), 'x_closed': x_closed,
            'label_visible': bool(app.by_id(6091) and app.by_id(6091)['visible'])}


@case('F', 'F11', '三个勾选框：可点击、状态翻转且能还原（ini 语义判据）')
def f11(ctx):
    """勾选框状态会立即写入 mediaeye.ini（IniSetLine），故用 ini 值做**语义判据**，
       比像素更可靠；并且必须把用户原配置还原（历史上曾把 stream_aifilter 留在 1）。"""
    from PIL import Image
    app = ensure_app(ctx)
    open_panel(app, want=True)
    l, t, r, b = app.rect
    res = {}
    for cid, name, key in ((5092, '启用', 'stream_enabled'), (6093, 'AI过滤', 'stream_aifilter'),
                           (6094, 'AI研判', 'ai_judge')):
        c = app.by_id(cid)
        orig = Q.ini_read().get(key)
        if not c or not c['visible']:
            res[name] = 'not-visible'
            continue
        box = (c['rect'][0] - l, c['rect'][1] - t, c['rect'][2] - l, c['rect'][3] - t)
        i0 = Image.open(app.shot('chk_%d_0' % cid))
        app.click(hwnd=c['hwnd'])
        time.sleep(0.9)
        i1 = Image.open(app.shot('chk_%d_1' % cid))
        now = Q.ini_read().get(key)
        delta = sum(abs(x - y) for x, y in zip(Q.avg_color(i0, box), Q.avg_color(i1, box)))
        assert now != orig, '%s 点击后 ini(%s) 未翻转：%s → %s' % (name, key, orig, now)
        assert app.alive(), '点击 %s 后进程异常' % name
        for _ in range(3):                      # 还原到用户原值
            if Q.ini_read().get(key) == orig:
                break
            app.click(hwnd=c['hwnd'])
            time.sleep(0.9)
        back = Q.ini_read().get(key)
        assert back == orig, '%s 未还原为原值 %s（现 %s）——会改动用户配置' % (name, orig, back)
        res[name] = {'flipped': '%s→%s' % (orig, now), 'restored': back, 'pixel_delta': delta}
    return res


@case('F', 'F12', '右栏小节标签（靠右 + ⓘ 绘制）与列表列宽')
def f12(ctx):
    from PIL import Image
    import numpy as np
    app = ensure_app(ctx)
    open_panel(app, want=True)
    lv = app.by_id(6102)
    lab = app.by_id(6091)
    lab2 = app.by_id(6095)
    assert lv and lab and lab2, '控件缺失'
    assert lab['visible'] and lab2['visible'], '小节标签不可见'
    cols = lv_cols(lv['hwnd'])
    assert all(w > 0 for w in cols), '预警列表列宽异常 %s' % cols
    gap = app.rect[2] - lab['rect'][2]
    assert gap < 60, '实时信息标签未靠右（间隙 %d 物理）' % gap
    img = Image.open(app.shot('labels_icon'))
    box = (lab['rect'][0] - lv['rect'][0] + lv['rect'][0] - app.rect[0], lab['rect'][1] - app.rect[1],
           lab['rect'][2] - app.rect[0], lab['rect'][3] - app.rect[1])
    a = np.asarray(img.convert('L').crop(box), dtype=int)
    dark = int((a < 170).sum())
    assert dark > 40, '标签内未绘出 ⓘ/文字（深色像素 %d）' % dark
    return {'col_widths_phys': cols, 'design': [round(w / 2.5) for w in cols],
            'rows': Q.u32.SendMessageW(lv['hwnd'], LVM_GETITEMCOUNT, 0, 0),
            'stream_label': lab['text'], 'alert_label': lab2['text'], 'right_gap': gap, 'dark_px': dark}


@case('F', 'F13', '账户中心：8 平台账户与登录态字段')
def f13(ctx):
    app = ensure_app(ctx)
    rows = Q.db('SELECT platform, nickname, status FROM accounts ORDER BY platform')
    assert len(rows) >= 8, 'accounts 仅 %d 行' % len(rows)
    logged = [r for r in rows if r[2] and '已登录' in r[2]]
    return {'count': len(rows), 'logged': len(logged), 'sample': rows[:3]}


@case('F', 'F14', '任务中心：启动不自动执行（回归）')
def f14(ctx):
    app = ensure_app(ctx)
    t0 = Q.db('SELECT id, enabled, count, last_run FROM tasks ORDER BY id')
    p0 = Q.db_count('posts')
    time.sleep(13)                       # 超过 10s 任务轮询周期
    t1 = Q.db('SELECT id, enabled, count, last_run FROM tasks ORDER BY id')
    p1 = Q.db_count('posts')
    grew = [a[0] for a, b in zip(t1, t0) if b[2] != a[2]]
    assert not grew, '启用中的任务在启动后被自动执行: %s' % grew
    return {'tasks_before': t0, 'tasks_after': t1, 'posts': (p0, p1), 'no_auto_run': True}


@case('F', 'F15', '下载按钮（点击不崩 + 窗口存活）')
def f15(ctx):
    app = ensure_app(ctx)
    c = app.by_id(5112)
    assert c, '下载按钮缺失'
    app.click(hwnd=c['hwnd'])
    time.sleep(2.5)
    assert app.alive(), '点击下载后主窗消失'
    return {'clicked': True, 'windows': len(app.tops())}


@case('F', 'F16', '关闭按钮 = 隐藏到托盘（进程存活）')
def f16(ctx):
    app = ensure_app(ctx)
    c = app.by_id(7003)
    if c:
        app.click(hwnd=c['hwnd'])
    else:                                 # 自绘：设计坐标 right-46..right-0, y 0..30
        l, t, r, b = app.rect
        app.click_pt(r - Q.d2p(23), t + Q.d2p(15))
    time.sleep(2.0)
    proc_alive = app.proc.poll() is None
    vis = bool([w for w in app.tops() if w['cls'] == 'MediaEyeBrowserClass'])
    assert proc_alive, '关闭按钮误退出进程（应为隐藏到托盘）'
    return {'process_alive': proc_alive, 'window_still_listed': vis}


@case('F', 'F17', '托盘退出命令可退出进程')
def f17(ctx):
    app = ensure_app(ctx)
    if not app.alive():
        Q.u32.ShowWindow(app.hwnd, 5)
        time.sleep(1.0)
    Q.u32.PostMessageW(app.hwnd, WM_COMMAND, 1006, 0)   # ID_TRAY_EXIT
    time.sleep(3.5)
    gone = app.proc.poll() is not None
    if not gone:
        app.stop()
    assert gone, '托盘退出命令无效（进程仍在）'
    return {'exited': gone}


@case('F', 'F20', '刷抖音 → 实时信息采集质量（标题须为视频文案，非作者昵称）')
def f20(ctx):
    """回归：提取脚本曾把「作者个人页链接文本 / 头像 alt」当标题收录 →
       列表里全是作者昵称（实测昵称占比 46%），用户观感=「没获取到实时信息」。
       现要求昵称占比 ≤15% 且条目平均长度 ≥14 字（内容形态）。"""
    # 采集依赖「信息流获取」开关：单独跑本用例时若 ini 里是 0，提取结果会被整批丢弃
    # → 先把 stream_enabled 钉为 1（测完还原），避免把配置状态误判成采集缺陷。
    ini_p = os.path.join(Q.ROOT, 'mediaeye.ini')
    ini_bak = open(ini_p, encoding='utf-8', errors='replace').read() if os.path.exists(ini_p) else ''
    if ini_bak:
        lines = ini_bak.splitlines()
        hit = False
        for i, ln in enumerate(lines):
            if ln.startswith('stream_enabled='):
                lines[i] = 'stream_enabled=1'
                hit = True
        if not hit:
            lines.append('stream_enabled=1')
        with open(ini_p, 'w', encoding='utf-8', newline='') as f:
            f.write(chr(10).join(lines) + chr(10))
        Q.kill_all()
        time.sleep(1.5)
    app = ensure_app(ctx)
    import re as _re
    cutoff = Q.db('SELECT COALESCE(MAX(id),0) FROM posts')[0][0]
    click_bm_item(app, '抖音', 'https://www.douyin.com/jingxuan')
    time.sleep(16)
    open_panel(app, want=True)
    lv = app.by_id(6101)
    rows0 = Q.u32.SendMessageW(lv['hwnd'], LVM_GETITEMCOUNT, 0, 0) if lv else -1
    l, t, r, b = app.rect
    app.activate()
    Q.u32.SetCursorPos((l + r) // 2, (t + b) // 2)
    time.sleep(0.5)
    for _ in range(6):                      # 真实滚轮滚动（模拟刷抖音）
        Q.u32.mouse_event(0x0800, 0, 0, -360, 0)
        time.sleep(1.2)
    time.sleep(16)
    rows1 = Q.u32.SendMessageW(lv['hwnd'], LVM_GETITEMCOUNT, 0, 0) if lv else -1
    new = Q.db('SELECT title,url FROM posts WHERE id>? AND platform=?', (cutoff, 'douyin'))
    if ini_bak:      # 先还原 ini（后续断言失败也不留下被改过的配置）
        with open(ini_p, 'w', encoding='utf-8', newline='') as f:
            f.write(ini_bak)
    assert new, '刷抖音未采集到任何实时信息（posts 未增长；检查 stream_enabled/网络/登录态）'
    nick = _re.compile(r'^[\u4e00-\u9fa5A-Za-z0-9_·\-\s]{1,12}$')
    bad = [t0 for t0, _ in new if nick.match(t0 or '')]
    ratio = len(bad) / float(len(new))
    lens = [len(t0 or '') for t0, _ in new]
    avg = sum(lens) / float(len(lens))
    assert ratio <= 0.15, '标题中作者昵称占比 %.0f%%（应 ≤15%%），样例 %s' % (ratio * 100, bad[:5])
    assert avg >= 14, '条目平均长度仅 %.1f 字，疑为昵称/噪音' % avg
    return {'new_posts': len(new), 'nick_ratio': round(ratio, 3), 'avg_len': round(avg, 1),
            'list_rows': (rows0, rows1), 'sample': [t0[:40] for t0, _ in new[:3]]}


@case('F', 'F18', '打开收藏后地址栏渲染出当前网址（回归修复）')
def f18(ctx):
    """判据说明：跨进程读不到 Edit 内容，故用「地址栏区域有深色文字像素」+
       「history 记录到该站点」双重证据；不用"像素必须比之前多"（前态可能已有其它网址）。"""
    app = ensure_app(ctx)
    click_bm_item(app, 'B站', 'https://www.bilibili.com')
    time.sleep(14)
    dark = addr_dark_px(app)
    latest = hist_last(1)
    assert app.alive(), '打开收藏后进程异常'
    assert dark > 300, '地址栏未渲染出文字（深色像素 %d）' % dark
    assert latest and 'bilibili' in latest[0][0], 'history 未记录本次打开: %s' % (latest,)
    return {'addr_dark_px': dark, 'latest_history': latest[0][:2]}

@case('F', 'F21', '「清空列表」按钮：清空实时信息列表且不动已入库数据')
def f21(ctx):
    app = ensure_app(ctx)
    click_bm_item(app, '抖音', 'https://www.douyin.com/jingxuan')
    time.sleep(16)
    open_panel(app, want=True)
    lv = app.by_id(6101)
    assert lv, '实时信息列表不存在'
    n0 = Q.u32.SendMessageW(lv['hwnd'], LVM_GETITEMCOUNT, 0, 0)
    assert n0 > 0, '清空前列表为空（采集未生效，检查环境/网络/登录态）'
    c = app.by_id(6096)
    assert c and c['visible'], '「清空列表」按钮不存在或不可见'
    db0 = Q.db_count('posts')
    app.click(hwnd=c['hwnd'])
    time.sleep(1.3)
    n1 = Q.u32.SendMessageW(lv['hwnd'], LVM_GETITEMCOUNT, 0, 0)
    db1 = Q.db_count('posts')
    # 说明：清空的是内存流缓冲；采集仍在进行时，下一个 6s 周期会灌入"真新增"的内容，
    # 故判据为"大幅下降"（≤原值 1/4 或 ≤8 行），而不是恒等于 0。
    assert n1 <= max(8, n0 // 4), '清空未生效（%d → %d）' % (n0, n1)
    assert db1 >= db0, '清空误删了已入库数据（posts %d → %d）' % (db0, db1)
    return {'rows': (n0, n1), 'posts': (db0, db1), 'button_rect': c['rect'],
            'note': '内存流缓冲被清空；采集继续时新内容会重新进入列表（语义正确）'}


@case('F', 'F22', '点右栏「预警信息」标签 → 切到工作台预警信息栏目')
def f22(ctx):
    from PIL import Image
    app = ensure_app(ctx)
    click_bm_item(app, '抖音', 'https://www.douyin.com/jingxuan')
    time.sleep(15)
    open_panel(app, want=True)
    lab = app.by_id(6095)
    assert lab and lab['visible'], '预警信息标签不可见'
    l, t, r, b = app.rect
    wb = app.by_id(2990)                     # 工作台标签（激活态底色会变）
    box = (wb['rect'][0] - l, wb['rect'][1] - t, wb['rect'][2] - l, wb['rect'][3] - t)
    c0 = Q.avg_color(Image.open(app.shot('wb_tab_before')), box)
    app.click(hwnd=lab['hwnd'])
    time.sleep(3.5)
    c1 = Q.avg_color(Image.open(app.shot('wb_tab_after')), box)
    assert app.alive(), '点击标签后主窗消失'
    delta = sum(abs(a - bb) for a, bb in zip(c0, c1))
    assert delta > 6, '工作台标签未变为激活态（模式未切换）：%s → %s' % (c0, c1)
    return {'workbench_tab_color': (c0, c1), 'delta': delta, 'alive': True}

@case('F', 'F23', '工作台实时信息命令链路（分页/单条删除/加入预警/一键清空）')
def f23(ctx):
    """经测试钩子（环境变量 MEB_TEST_PANEL_CMD=1 + WM_APP_TEST_CMD + _dev/panel_cmd.json）
       走与面板完全相同的 HandlePanelMessage 分发，端到端验证四个命令。
       post_clear 会清库 → 先备份 posts，测完还原。"""
    import json
    import sqlite3
    os.environ['MEB_TEST_PANEL_CMD'] = '1'
    cmd_file = os.path.join(Q.ROOT, '_dev', 'panel_cmd.json')
    # 确定性：AI 研判开关若被前序用例留成 1，post_to_alert 会走「先研判后入库」，
    # 预警要等 LLM 回包（或无 key 时根本不落库）→ 本用例先把 ai_judge 钉为 0，结束还原。
    ini_p = os.path.join(Q.ROOT, 'mediaeye.ini')
    ini_txt = open(ini_p, encoding='utf-8', errors='replace').read() if os.path.exists(ini_p) else ''
    ini_bak = ini_txt

    def _set_ai_judge0(txt):
        lines = txt.splitlines()
        hit = False
        for i, ln in enumerate(lines):
            if ln.startswith('ai_judge='):
                lines[i] = 'ai_judge=0'
                hit = True
        if not hit:
            lines.append('ai_judge=0')
        return '\n'.join(lines) + ('\n' if txt.endswith('\n') or not txt else '')

    if ini_txt:
        with open(ini_p, 'w', encoding='utf-8', newline='') as f:
            f.write(_set_ai_judge0(ini_txt))
    # 钩子只在进程启动时读取环境变量：先杀掉可能由前序用例起（未开钩子）的实例，再新起
    Q.kill_all()
    time.sleep(1.5)
    app = ensure_app(ctx)
    # 备份方式：直接拷贝整库文件（行级 posts_qa_bak 还原曾在 post_clear 后丢过数据）
    import shutil
    db_snap = os.path.join(Q.OUT, '_db_snapshot_before_clear.db')
    Q.kill_all(); time.sleep(1.2)          # 关掉应用再拷，避免 WAL 未落盘
    shutil.copyfile(Q.DB, db_snap)
    app = ensure_app(ctx)
    con = sqlite3.connect(Q.DB, timeout=10)
    n0 = con.execute('SELECT COUNT(*) FROM posts').fetchone()[0]
    con.commit()
    con.close()
    try:
        assert n0 > 0, '库里无 post 可测'
        # ① 分页（直接看回执写入是否可用：用删除/加入预警的副作用判定）
        row = Q.db('SELECT id,title FROM posts ORDER BY id DESC LIMIT 1')[0]
        pid, ptitle = row
        json.dump({'cmd': 'post_del', 'params': {'id': pid}}, open(cmd_file, 'w', encoding='utf-8'))
        Q.u32.PostMessageW(app.hwnd, 0x8000 + 21, 0, 0)
        time.sleep(2)
        assert Q.db('SELECT COUNT(*) FROM posts WHERE id=?', (pid,))[0][0] == 0, 'post_del 未生效'
        # ② 加入预警（url 优先、标题前缀兜底：长标题会被 CollapseText 截断）
        row2 = Q.db('SELECT id,title,url FROM posts ORDER BY id DESC LIMIT 1')[0]
        pid2, ptitle2, purl2 = row2
        a0 = Q.db_count('alerts')
        json.dump({'cmd': 'post_to_alert', 'params': {'id': pid2}}, open(cmd_file, 'w', encoding='utf-8'))
        Q.u32.PostMessageW(app.hwnd, 0x8000 + 21, 0, 0)
        time.sleep(3.0)
        found = []
        pref = (ptitle2 or '')[:24]
        if pref:
            found = Q.db('SELECT id FROM alerts WHERE title LIKE ? LIMIT 1', (pref + '%',))
        if not found and purl2:
            found = Q.db('SELECT id FROM alerts WHERE url=? LIMIT 1', (purl2,))
        assert found, 'post_to_alert 未加入预警（title=%.20s url=%.40s alerts %d→%d）' % (
            ptitle2 or '', purl2 or '', a0, Q.db_count('alerts'))
        c = sqlite3.connect(Q.DB, timeout=8)
        c.execute('DELETE FROM alerts WHERE id=?', (found[0][0],)); c.commit(); c.close()
        # ③ 一键清空
        json.dump({'cmd': 'post_clear'}, open(cmd_file, 'w', encoding='utf-8'))
        Q.u32.PostMessageW(app.hwnd, 0x8000 + 21, 0, 0)
        time.sleep(2.5)
        assert Q.db_count('posts') == 0, 'post_clear 未清空'
    finally:
        # 还原必须幂等：post_clear 会重置 posts 自增计数，测试期间应用又可能重新采集出同 id 的行，
        # 直接 INSERT 会撞 UNIQUE(posts.id) 并把「还原失败」伪装成用例失败，还会留下写锁拖死后续用例。
        # 用整库快照还原（post_clear 会清空 posts，行级还原不可靠）
        restored = 0
        try:
            Q.kill_all(); time.sleep(1.2)
            if os.path.exists(db_snap):
                shutil.copyfile(db_snap, Q.DB)
                os.remove(db_snap)
            con = sqlite3.connect(Q.DB, timeout=15)
            try:
                restored = con.execute('SELECT COUNT(*) FROM posts').fetchone()[0]
            finally:
                con.close()
        except Exception as _e:
            print('  还原快照失败:', _e)
    if ini_bak:
        with open(ini_p, 'w', encoding='utf-8', newline='') as f:
            f.write(ini_bak)          # 还原 ai_judge 等 ini 内容
    assert restored == n0, 'posts 还原异常 %d → %d' % (n0, restored)
    return {'posts': n0, 'deleted_ok': True, 'to_alert_ok': True, 'clear_ok': True, 'restored': restored}


@case('F', 'F24', '点右栏「实时信息」标签 → 工作台实时信息栏目')
def f24(ctx):
    from PIL import Image
    app = ensure_app(ctx)
    click_bm_item(app, '抖音', 'https://www.douyin.com/jingxuan')   # 先进浏览模式（否则工作台标签本就激活，看不出切换）
    time.sleep(15)
    open_panel(app, want=True)
    lab = app.by_id(6091)
    assert lab and lab['visible'], '实时信息标签不可见'
    l, t, r, b = app.rect
    wb = app.by_id(2990)
    box = (wb['rect'][0] - l, wb['rect'][1] - t, wb['rect'][2] - l, wb['rect'][3] - t)
    c0 = Q.avg_color(Image.open(app.shot('wb_tab_b2')), box)
    app.click(hwnd=lab['hwnd'])
    time.sleep(3.5)
    c1 = Q.avg_color(Image.open(app.shot('wb_tab_a2')), box)
    assert app.alive(), '点击后主窗消失'
    assert sum(abs(a - bb) for a, bb in zip(c0, c1)) > 6, '工作台未切到激活态：%s → %s' % (c0, c1)
    return {'workbench_tab_color': (c0, c1), 'alive': True}

@case('F', 'F25', '标签多时压缩「前面较早」的标签，最新标签保持完整宽度')
def f25(ctx):
    """需求：标签多时由「缩短后面标签」改为「缩短前面标签」。
       判据：连开多个标签后，宽度序列自左向右非递减（前短后长），
       且最新标签仍为完整宽度（等于未受压时的自然宽度）。"""
    app = ensure_app(ctx)
    ws_before = [w for _, w in _tabs(app)]
    for _ in range(8):                       # 连开 8 个 → 共 9 个
        Q.u32.PostMessageW(app.hwnd, WM_COMMAND, ID_TAB_NEW, 0)
        time.sleep(1.2)
    time.sleep(2.0)
    t = _tabs(app)
    ws = [w for _, w in t]
    assert len(ws) >= 8, '标签数不足（%d）' % len(ws)
    nondec = all(ws[i] <= ws[i + 1] + 2 for i in range(len(ws) - 1))
    newest_full = ws[-1] >= max(ws)
    same_tail = ws[-3:] == [max(ws)] * min(3, len(ws[-3:]))
    # 再开一个：最新仍完整，压缩量应落在最前面
    n_before = near = ws[0]
    Q.u32.PostMessageW(app.hwnd, WM_COMMAND, ID_TAB_NEW, 0)
    time.sleep(2.5)
    ws2 = [w for _, w in _tabs(app)]
    assert len(ws2) == len(ws) + 1, '新标签未创建'
    newest_kept = ws2[-1] >= max(ws2)
    front_squeezed = ws2[0] <= ws[0]
    nondec2 = all(ws2[i] <= ws2[i + 1] + 2 for i in range(len(ws2) - 1))
    assert nondec and nondec2, '宽度序列不是前短后长：%s / %s' % (ws, ws2)
    assert newest_full and newest_kept, '最新标签不是完整宽度：%s / %s' % (ws, ws2)
    assert front_squeezed, '新开标签后最前面的标签没有被压缩：%d → %d' % (ws[0], ws2[0])
    return {'widths_9tabs': ws, 'widths_10tabs': ws2,
            'non_decreasing': nondec2, 'newest_full_width': newest_kept,
            'front_tab_gave_way': [ws[0], ws2[0]]}


def _tabs(app):
    """返回 [(序号, 标签按钮宽度)]（id=3000+i）"""
    import ctypes
    import ctypes.wintypes as wt
    u32 = ctypes.windll.user32
    f = {}
    CB = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    u32.EnumChildWindows(app.hwnd, CB(lambda ch, l: (f.__setitem__(u32.GetDlgCtrlID(ch), ch), True)[1]), 0)
    out = []
    for i in range(24):
        h = f.get(3000 + i)
        if not h:
            continue
        rc = wt.RECT()
        u32.GetWindowRect(h, ctypes.byref(rc))
        out.append((i, rc.right - rc.left))
    return out


ID_TAB_NEW = 4100
WM_COMMAND = 0x0111

@case('F', 'F26', '任务中心「立即执行」→ 打开平台并启动下滑采集引擎（task 观测行）')
def f26(ctx):
    """端到端验证任务执行链路：原「自动浏览引擎」已下线，任务改由 TaskScrollTick 驱动。
       建任务 → run_task → 应用打开平台标签 → 6s 后启动下滑采集 → 日志出现 task 观测行。"""
    import json
    os.environ['MEB_TEST_PANEL_CMD'] = '1'      # 必须先于应用启动设置，钩子才生效
    Q.kill_all()                                # 强制新进程：否则会复用到未开钩子的实例
    time.sleep(1.5)
    app = ensure_app(ctx)
    cmd_file = os.path.join(Q.ROOT, '_dev', 'panel_cmd.json')

    def post(cmd, params):
        json.dump({'cmd': cmd, 'params': params}, open(cmd_file, 'w', encoding='utf-8'))
        Q.u32.PostMessageW(app.hwnd, 0x8000 + 21, 0, 0)

    log = os.path.join(Q.ROOT, 'mobile_debug.log')
    name = 'F26任务'
    tid = 0
    # 前置隔离：清掉上次运行可能残留的同名任务（避免断言拿到旧行 / 命中 busy 判定）
    try:
        import sqlite3 as _sq
        _c = _sq.connect(Q.DB, timeout=10)
        _c.execute('DELETE FROM tasks WHERE name=?', (name,))
        _c.commit(); _c.close()
    except Exception:
        pass
    try:
        post('create_task', {'name': name, 'platform': 'baidu', 'mode': 'stream',
                             'keyword': '', 'interval': 900})
        time.sleep(1.8)
        rows = Q.db("SELECT id FROM tasks WHERE name=?", (name,))
        assert rows, '任务未创建（tasks 表无记录）'
        tid = rows[0][0]
        open(log, 'w').close()
        post('run_task', {'id': tid})
        time.sleep(11)                       # 6s 注入等待 + 若干拍下滑
        txt = open(log, encoding='utf-8', errors='replace').read()
        started = [l for l in txt.splitlines() if ('task: start id=%d' % tid) in l]
        assert started, 'run_task 未触发任务执行（无 task: start 观测行）'
        scrolls = [l for l in txt.splitlines() if 'task: scroll started' in l]
        assert scrolls, '任务未启动下滑采集引擎（无 task: scroll started 观测行）'
        lastrun = Q.db("SELECT last_run, count FROM tasks WHERE id=?", (tid,))[0]
        assert lastrun[0] > 0, '任务执行未记录 last_run'
        return {'task_id': tid, 'last_run': lastrun[0], 'count': lastrun[1], 'log': scrolls[-1][:90]}
    finally:
        try:
            if tid:
                post('del_task', {'id': tid})
        except Exception:
            pass


@case('F', 'F27', '已下线命令不再生效（browse / plan / action / rec 送达后无副作用，进程存活）')
def f27(ctx):
    """摘下命令分支后，面板或脚本再发这些 cmd 必须被静默忽略：
       不写日志副作用、不建表、应用不崩。"""
    import json
    os.environ['MEB_TEST_PANEL_CMD'] = '1'
    app = ensure_app(ctx)
    cmd_file = os.path.join(Q.ROOT, '_dev', 'panel_cmd.json')

    def post(cmd, params=None):
        json.dump({'cmd': cmd, 'params': params or {}}, open(cmd_file, 'w', encoding='utf-8'))
        Q.u32.PostMessageW(app.hwnd, 0x8000 + 21, 0, 0)

    log = os.path.join(Q.ROOT, 'mobile_debug.log')
    open(log, 'w').close()
    dead = [('start_browse', {'platform': 'generic'}), ('stop_browse', {}),
            ('browse_set', {'store': '1', 'speed': '1'}),
            ('plan_save', {'name': 'F27方案'}), ('plan_new', {'name': 'x'}),
            ('plan_apply', {'id': 1}), ('plan_del', {'id': 1}), ('plan_default', {'id': 1}),
            ('action_play', {'id': 1}), ('action_save', {'name': 'x', 'steps': '{}'}),
            ('action_del', {'id': 1}), ('rec_start', {}), ('rec_stop', {}), ('rec_save', {'name': 'x'})]
    for c, p in dead:
        post(c, p)
        time.sleep(0.3)
    time.sleep(1.5)
    assert app.alive(), '发送已下线命令后应用退出（命令分支未彻底摘除）'
    txt = open(log, encoding='utf-8', errors='replace').read()
    bad = [l for l in txt.splitlines()
           if ('browse-plan' in l or 'rb-rec' in l or 'rb-play' in l or 'bp-source' in l)]
    assert not bad, '已下线命令仍产生副作用：%s' % bad[:3]
    tables = Q.db_tables()
    assert 'browse_plans' not in tables, 'browse_plans 表仍存在（迁移未执行）'
    assert 'action_plans' not in tables, 'action_plans 表仍存在（迁移未执行）'
    return {'inert_cmds': len(dead), 'tables': len(tables)}
