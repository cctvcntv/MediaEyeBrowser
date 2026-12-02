# -*- coding: utf-8 -*-
"""p240 验收：
 ① 弹窗锚点是否在文件夹按钮正下方
 ② » 溢出是否走自绘弹窗（类 MEBBmPop）
 ③ 标签右键 / 收藏栏条目右键 是否走自绘菜单（类 MEBMenu，不再是 #32768）
"""
import ctypes, ctypes.wintypes as wt, time, sys, sqlite3
from PIL import ImageGrab

u = ctypes.windll.user32
u.SetProcessDPIAware()
DPI = u.GetDpiForSystem() / 96.0
h = u.FindWindowW('MediaEyeBrowserClass', None)
if not h:
    print('未找到主窗口'); sys.exit(1)
u.ShowWindow(h, 9); u.SetWindowPos(h, -1, 0, 0, 0, 0, 0x0001 | 0x0002); u.SetForegroundWindow(h)
time.sleep(1.0)

db = sqlite3.connect(r'D:\AIbrower\MediaEyeBrowser\mediaeye.db', timeout=5)
root = db.execute('select id,name,is_folder from bookmarks where parent_id=0 order by sort,id').fetchall()
fidx = [i for i, r in enumerate(root) if r[2] == 1][0]
btn = u.GetDlgItem(h, 5000 + fidx)
br = wt.RECT(); u.GetWindowRect(btn, ctypes.byref(br))
print('文件夹按钮: 名称=%s 矩形=(%d,%d,%d,%d)' % (root[fidx][1][:10], br.left, br.top, br.right, br.bottom))

# ① 点开弹窗
u.SetCursorPos((br.left + br.right) // 2, (br.top + br.bottom) // 2)
time.sleep(0.3)
u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.06); u.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(0.8)
pop = u.FindWindowW('MEBBmPop', None)
if pop:
    pr = wt.RECT(); u.GetWindowRect(pop, ctypes.byref(pr))
    dx = pr.left - br.left
    dy = pr.top - br.bottom
    ok = (abs(dx) <= int(4 * DPI)) and (0 <= dy <= int(12 * DPI))
    print('① 弹窗位置: 左上=(%d,%d) 相对按钮 Δx=%d Δy=%d → %s' % (pr.left, pr.top, dx, dy, '✅ 在按钮正下方' if ok else '❌ 位置不对'))
    ImageGrab.grab(bbox=(br.left - 10, br.top - 10, max(pr.right, br.right) + 20, pr.bottom + 20)).save(
        r'D:\AIbrower\MediaEyeBrowser\_dev\p240_pop_anchor.png')
    u.PostMessageW(pop, 0x0010, 0, 0); time.sleep(0.3)   # WM_CLOSE 关闭
else:
    print('① ❌ 弹窗未出现')

# ② » 溢出按钮
more = u.GetDlgItem(h, 5091)
if more and u.IsWindowVisible(more):
    mr = wt.RECT(); u.GetWindowRect(more, ctypes.byref(mr))
    u.SetCursorPos((mr.left + mr.right) // 2, (mr.top + mr.bottom) // 2); time.sleep(0.3)
    u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.06); u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(0.7)
    op = u.FindWindowW('MEBBmPop', None)
    native = u.FindWindowW('#32768', None)
    print('② » 溢出: 自绘弹窗=%s 原生菜单=%s → %s' % (
        bool(op and u.IsWindowVisible(op)), bool(native),
        '✅ 已改自绘' if op and u.IsWindowVisible(op) and not native else '❌ 仍是原生/未弹出'))
    if op and u.IsWindowVisible(op):
        orc = wt.RECT(); u.GetWindowRect(op, ctypes.byref(orc))
        u.PostMessageW(op, 0x0010, 0, 0); time.sleep(0.3)
else:
    print('② » 溢出按钮不可见（收藏未溢出），跳过')

# ③ 收藏栏条目右键
site = u.GetDlgItem(h, 5000)      # 第一个条目
sr = wt.RECT(); u.GetWindowRect(site, ctypes.byref(sr))
u.SetCursorPos((sr.left + sr.right) // 2, (sr.top + sr.bottom) // 2); time.sleep(0.35)
u.mouse_event(0x0008, 0, 0, 0, 0); time.sleep(0.05); u.mouse_event(0x0010, 0, 0, 0, 0)
time.sleep(0.9)
me = u.FindWindowW('MEBMenu', None)
nat = u.FindWindowW('#32768', None)
print('③ 收藏栏条目右键: 自绘菜单=%s 原生菜单=%s → %s' % (
    bool(me and u.IsWindowVisible(me)), bool(nat),
    '✅ 自绘' if me and u.IsWindowVisible(me) else '❌ 未出现/仍是原生'))
if me and u.IsWindowVisible(me):
    mec = wt.RECT(); u.GetWindowRect(me, ctypes.byref(mec))
    ImageGrab.grab(bbox=(mec.left - 6, mec.top - 6, mec.right + 6, mec.bottom + 6)).save(
        r'D:\AIbrower\MediaEyeBrowser\_dev\p240_ctxmenu.png')
    u.PostMessageW(me, 0x0100, 0x1B, 0)   # Esc
    time.sleep(0.4)
