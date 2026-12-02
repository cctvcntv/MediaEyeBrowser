# -*- coding: utf-8 -*-
"""p245 验收：ownerdraw 菜单 ① 外观截图 ② 点击是否生效（用 MN_GETHMENU + GetMenuItemRect 精确定位）
   用临时书签验证「删除」真实执行，测完清理。"""
import ctypes, ctypes.wintypes as wt, time, sys, sqlite3
from PIL import ImageGrab

u = ctypes.windll.user32
u.SetProcessDPIAware()
DPI = u.GetDpiForSystem() / 96.0
h = u.FindWindowW('MediaEyeBrowserClass', None)
u.ShowWindow(h, 9); u.SetWindowPos(h, -1, 0, 0, 0, 0, 0x0001 | 0x0002); u.SetForegroundWindow(h)
time.sleep(1.2)
DB = r'D:\AIbrower\MediaEyeBrowser\mediaeye.db'
db = sqlite3.connect(DB, timeout=5)

# 临时书签放到根级最后
cur = db.execute("insert into bookmarks(name,url,parent_id,is_folder,sort) values('ZZ临时菜单测试','https://example.com/menu-test',0,0,999)") if False else None
try:
    cur = db.execute("insert into bookmarks(name,url,parent_id,is_folder,sort) values('ZZ临时菜单测试','https://example.com/menu-test',0,0,999)")
    db.commit(); tmpid = cur.lastrowid
except Exception:
    db.execute("delete from bookmarks where name='ZZ临时菜单测试'"); db.commit()
    cur = db.execute("insert into bookmarks(name,url,parent_id,is_folder,sort) values('ZZ临时菜单测试','https://example.com/menu-test',0,0,999)")
    db.commit(); tmpid = cur.lastrowid
print('临时书签 id=%d' % tmpid)
u.PostMessageW(h, 0x8000 + 5, 0, 0)   # 尽量触发刷新（无则忽略）
time.sleep(1.2)

root = db.execute('select id,name from bookmarks where parent_id=0 order by sort,id').fetchall()
idx = [i for i, r in enumerate(root) if r[0] == tmpid]
if not idx:
    print('❌ 收藏栏未包含临时书签（列表未刷新）'); sys.exit(1)
i = idx[0]
btn = u.GetDlgItem(h, 5000 + i)
if not btn:
    print('❌ 找不到第 %d 个收藏栏按钮（可能被挤进 » 溢出）' % i); sys.exit(1)
br = wt.RECT(); u.GetWindowRect(btn, ctypes.byref(br))
u.SetCursorPos((br.left + br.right) // 2, (br.top + br.bottom) // 2); time.sleep(0.35)
u.mouse_event(0x0008, 0, 0, 0, 0); time.sleep(0.06); u.mouse_event(0x0010, 0, 0, 0, 0)
time.sleep(1.0)

mw = u.FindWindowW('#32768', None)
if not mw:
    print('❌ 菜单未出现'); db.execute('delete from bookmarks where id=?', (tmpid,)); db.commit(); sys.exit(1)
mr = wt.RECT(); u.GetWindowRect(mw, ctypes.byref(mr))
ImageGrab.grab(bbox=(mr.left - 6, mr.top - 6, mr.right + 6, mr.bottom + 6)).save(
    r'D:\AIbrower\MediaEyeBrowser\_dev\p245_menu.png')
print('① 菜单窗口 #32768 尺寸=%dx%d（已存 p245_menu.png）' % (mr.right - mr.left, mr.bottom - mr.top))

# 取 HMENU 与各项矩形
hm = u.SendMessageW(mw, 0x01E1, 0, 0)     # MN_GETHMENU
print('　 HMENU=%s' % hm)
target = None
if hm:
    cnt = u.GetMenuItemCount(hm)
    words = []
    for pos in range(cnt):
        buf = ctypes.create_unicode_buffer(128)
        u.GetMenuStringW(hm, pos, buf, 127, 0x00000400)   # MF_BYPOSITION
        rect = wt.RECT()
        ok = u.GetMenuItemRect(h, hm, pos, ctypes.byref(rect))
        words.append((pos, buf.value, ok))
        if '删除' == buf.value.strip():
            target = (pos, rect)
    print('　 项列表:', [(p, t) for p, t, _ in words])
if not target:
    print('② ❌ 未找到「删除」项（ownerdraw 项可能读不到文案，改按位置点）')
    u.PostMessageW(mw, 0x0100, 0x1B, 0)
else:
    pos, rc = target
    cx, cy = (rc.left + rc.right) // 2, (rc.top + rc.bottom) // 2
    print('② 点「删除」: pos=%d 矩形=(%d,%d,%d,%d) 点击=(%d,%d)' % (pos, rc.left, rc.top, rc.right, rc.bottom, cx, cy))
    u.SetCursorPos(cx, cy); time.sleep(0.35)
    u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.08); u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(1.8)
    still = db.execute('select count(*) from bookmarks where id=?', (tmpid,)).fetchone()[0]
    print('③ 结果: 临时书签剩余=%d → %s' % (still, '✅ ownerdraw 菜单点击生效' if still == 0 else '❌ 点击未生效'))
    if still:
        db.execute('delete from bookmarks where id=?', (tmpid,)); db.commit(); print('　 （已手工清理）')
