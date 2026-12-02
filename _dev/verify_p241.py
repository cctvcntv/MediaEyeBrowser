# -*- coding: utf-8 -*-
"""验证：弹窗内条目右键 → 自绘菜单出现，且弹窗本身不消失（菜单期间两者共存）"""
import ctypes, ctypes.wintypes as wt, time, sys, sqlite3
from PIL import ImageGrab

u = ctypes.windll.user32
u.SetProcessDPIAware()
DPI = u.GetDpiForSystem() / 96.0
def S(v): return int(round(v * DPI))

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

u.SetCursorPos((br.left + br.right) // 2, (br.top + br.bottom) // 2); time.sleep(0.3)
u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.06); u.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(0.8)
pop = u.FindWindowW('MEBBmPop', None)
if not pop:
    print('❌ 弹窗未打开'); sys.exit(1)
pr = wt.RECT(); u.GetWindowRect(pop, ctypes.byref(pr))
print('弹窗已打开: (%d,%d) %dx%d' % (pr.left, pr.top, pr.right - pr.left, pr.bottom - pr.top))

# 右键第 1 行
rowH, pad = S(30), S(6)
cx = pr.left + (pr.right - pr.left) // 2
cy = pr.top + pad + rowH // 2
u.SetCursorPos(cx, cy); time.sleep(0.35)
u.mouse_event(0x0008, 0, 0, 0, 0); time.sleep(0.05); u.mouse_event(0x0010, 0, 0, 0, 0)
time.sleep(1.0)

pop2 = u.FindWindowW('MEBBmPop', None)
menu = u.FindWindowW('MEBMenu', None)
native = u.FindWindowW('#32768', None)
print('右键后：弹窗存在=%s 可见=%s ｜ 自绘菜单=%s 可见=%s ｜ 原生菜单=%s' % (
    bool(pop2), bool(pop2 and u.IsWindowVisible(pop2)),
    bool(menu), bool(menu and u.IsWindowVisible(menu)), bool(native)))
ok = bool(pop2 and u.IsWindowVisible(pop2)) and bool(menu and u.IsWindowVisible(menu))
print('结论:', '✅ 右键菜单弹出且弹窗未消失' if ok else '❌ 仍然有问题')

if menu and u.IsWindowVisible(menu):
    mr = wt.RECT(); u.GetWindowRect(menu, ctypes.byref(mr))
    box = (min(pr.left, mr.left) - 8, min(pr.top, mr.top) - 8,
           max(pr.right, mr.right) + 8, max(pr.bottom, mr.bottom) + 8)
    ImageGrab.grab(bbox=box).save(r'D:\AIbrower\MediaEyeBrowser\_dev\p241_pop_and_menu.png')
    print('已存 _dev/p241_pop_and_menu.png（弹窗 + 右键菜单同框）')
    u.PostMessageW(menu, 0x0100, 0x1B, 0)      # Esc 关菜单
    time.sleep(0.5)
    pop3 = u.FindWindowW('MEBBmPop', None)
    print('Esc 关菜单后：弹窗仍在=%s（预期：关菜单不该连带关弹窗）' % bool(pop3 and u.IsWindowVisible(pop3)))
    if pop3:
        u.PostMessageW(pop3, 0x0010, 0, 0)
