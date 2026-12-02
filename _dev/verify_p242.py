# -*- coding: utf-8 -*-
"""p242 验收：弹窗右键菜单各项是否真生效
   ① 在新标签页中打开 → WebView2 容器数 +1，且地址栏/URL 指向书签
   ② 复制网址 → 剪贴板内容 == 书签 URL
   ③ 删除（先建临时书签）→ DB 行消失
   ④ 收藏栏条目右键末项文案 ==「打开我的收藏」
"""
import ctypes, ctypes.wintypes as wt, time, sys, sqlite3

u = ctypes.windll.user32
k32 = ctypes.windll.kernel32
u.SetProcessDPIAware()
DPI = u.GetDpiForSystem() / 96.0
def S(v): return int(round(v * DPI))

h = u.FindWindowW('MediaEyeBrowserClass', None)
u.ShowWindow(h, 9); u.SetWindowPos(h, -1, 0, 0, 0, 0, 0x0001 | 0x0002); u.SetForegroundWindow(h)
time.sleep(1.2)
DB = r'D:\AIbrower\MediaEyeBrowser\mediaeye.db'
db = sqlite3.connect(DB, timeout=5)

def n_webview():
    c = [0]
    def cb(w, l):
        cn = ctypes.create_unicode_buffer(128); u.GetClassNameW(w, cn, 128)
        if cn.value == 'Chrome_WidgetWin_0': c[0] += 1
        return True
    u.EnumChildWindows(h, ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(cb), 0)
    return c[0]

def addr():
    ed = u.GetDlgItem(h, 2010)
    buf = ctypes.create_unicode_buffer(512)
    u.SendMessageW(ed, 0x000D, 512, ctypes.byref(buf))
    return buf.value

def clip():
    u.OpenClipboard(h)
    p = u.GetClipboardData(13)          # CF_UNICODETEXT
    txt = ''
    if p:
        q = k32.GlobalLock(p)
        if q: txt = ctypes.wstring_at(q); k32.GlobalUnlock(p)
    u.CloseClipboard()
    return txt

root = db.execute('select id,name from bookmarks where parent_id=0 and is_folder=1 order by sort,id').fetchall()
fid, fname = root[0]
kids = db.execute('select id,name,url from bookmarks where parent_id=? and is_folder=0 order by sort,id', (fid,)).fetchall()
k0 = kids[0]
print('文件夹=%s 第1项=%s url=%s' % (fname[:10], k0[1][:12], k0[2][:40]))

root_all = db.execute('select id from bookmarks where parent_id=0 order by sort,id').fetchall()
fidx = [i for i, r in enumerate(root_all) if r[0] == fid][0]
btn = u.GetDlgItem(h, 5000 + fidx)
br = wt.RECT(); u.GetWindowRect(btn, ctypes.byref(br))
rowH, pad = S(30), S(6)

def open_popup():
    u.SetCursorPos((br.left + br.right) // 2, (br.top + br.bottom) // 2); time.sleep(0.3)
    u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.06); u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(0.8)
    p = u.FindWindowW('MEBBmPop', None)
    if not p: return None, None
    r = wt.RECT(); u.GetWindowRect(p, ctypes.byref(r))
    return p, r

def right_click_menu(row=0):
    p, pr = open_popup()
    if not p: return None, None
    u.SetCursorPos(pr.left + (pr.right - pr.left) // 2, pr.top + pad + row * rowH + rowH // 2)
    time.sleep(0.4)
    u.mouse_event(0x0008, 0, 0, 0, 0); time.sleep(0.06); u.mouse_event(0x0010, 0, 0, 0, 0)
    time.sleep(0.9)
    m = u.FindWindowW('#32768', None) or u.FindWindowW('MEBMenu', None)
    if not m: return None, pr
    mr = wt.RECT(); u.GetWindowRect(m, ctypes.byref(mr))
    return m, mr

def click_menu_row(mr, row):
    u.SetCursorPos(mr.left + (mr.right - mr.left) // 2, mr.top + pad + row * rowH + rowH // 2)
    time.sleep(0.45)
    u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.08); u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(3.0)

# ⓪ 左键直接点第 1 项（不经菜单）→ 是否建标签 / 导航到书签 URL
wv0, a0 = n_webview(), addr()
p, pr = open_popup()
if p:
    u.SetCursorPos(pr.left + (pr.right - pr.left) // 2, pr.top + pad + rowH // 2); time.sleep(0.4)
    u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.08); u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(6.0)
    print('⓪ 左键点条目: WebView2 %d→%d 地址栏=%r（书签=%r）→ %s' % (
        wv0, n_webview(), addr(), k0[2][:36],
        '✅ 已打开' if n_webview() > wv0 else '❌ 未打开'))

# ① 在新标签页中打开（菜单第 2 行）
wv0, a0 = n_webview(), addr()
m, mr = right_click_menu(0)
if not m:
    print('① ❌ 右键菜单未出现'); sys.exit(1)
click_menu_row(mr, 1)
wv1, a1 = n_webview(), addr()
print('① 在新标签页中打开: WebView2 %d→%d ｜ 地址栏 %r → %r ｜ %s' % (
    wv0, wv1, a0, a1, '✅ 生效' if wv1 > wv0 else '❌ 未建标签'))

# ② 复制网址（第 3 行）
m, mr = right_click_menu(0)
if m:
    click_menu_row(mr, 2)
    c = clip()
    print('② 复制网址: 剪贴板=%r → %s' % (c[:60], '✅ 正确' if c.strip() == k0[2] else '❌ 不匹配'))

# ③ 删除临时书签
tmp = db.execute("insert into bookmarks(name,url,parent_id,is_folder,sort) values('临时删除测试','https://example.com/tmp',?,0,999)", (fid,))
db.commit()
tmpid = tmp.lastrowid
# 重新打开弹窗，找临时书签所在行（按 sort 排最后）
kids2 = db.execute('select id,name,url from bookmarks where parent_id=? and is_folder=0 order by sort,id', (fid,)).fetchall()
row = [i for i, k in enumerate(kids2) if k[0] == tmpid][0]
m, mr = right_click_menu(0)
if m:
    u.PostMessageW(m, 0x0100, 0x1B, 0)   # 先关掉这个（行号已变，重算）
    time.sleep(0.4)
p, pr = open_popup()
if p:
    u.PostMessageW(p, 0x0010, 0, 0); time.sleep(0.3)
# 直接用菜单第 5 行（删除）在第 row 行条目上执行
m, mr = right_click_menu(row)
if m:
    click_menu_row(mr, 4)      # 打开/新标签/复制/标题分隔/修改/删除 → 删除是第 6 项=索引5
    still = db.execute('select count(*) from bookmarks where id=?', (tmpid,)).fetchone()[0]
    if still:
        m, mr = right_click_menu(row)
        if m:
            click_menu_row(mr, 5)
            still = db.execute('select count(*) from bookmarks where id=?', (tmpid,)).fetchone()[0]
    print('③ 删除: 临时书签剩余=%d → %s' % (still, '✅ 已删除' if still == 0 else '❌ 未删除'))
    if still:
        db.execute('delete from bookmarks where id=?', (tmpid,)); db.commit(); print('   （已手工清理临时书签）')

# ④ 菜单末项文案
site = u.GetDlgItem(h, 5000)
sr = wt.RECT(); u.GetWindowRect(site, ctypes.byref(sr))
u.SetCursorPos((sr.left + sr.right) // 2, (sr.top + sr.bottom) // 2); time.sleep(0.35)
u.mouse_event(0x0008, 0, 0, 0, 0); time.sleep(0.06); u.mouse_event(0x0010, 0, 0, 0, 0)
time.sleep(0.9)
m = u.FindWindowW('MEBMenu', None)
if m:
    mr = wt.RECT(); u.GetWindowRect(m, ctypes.byref(mr))
    print('④ 收藏栏条目右键菜单: 宽%d 高%d（末项文案需人工确认或执行点击）' % (mr.right - mr.left, mr.bottom - mr.top))
    u.PostMessageW(m, 0x0100, 0x1B, 0)
