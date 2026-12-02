# -*- coding: utf-8 -*-
"""验证 p239 自绘收藏夹弹窗：真实点击「AI研究」文件夹 → 抓弹窗截图 → 报告几何与条目数。"""
import ctypes, ctypes.wintypes as wt, time, sys
from PIL import ImageGrab

u = ctypes.windll.user32
u.SetProcessDPIAware()
h = u.FindWindowW('MediaEyeBrowserClass', None)
if not h:
    print('未找到主窗口'); sys.exit(1)
u.ShowWindow(h, 9); u.SetWindowPos(h, -1, 0, 0, 0, 0, 0x0001 | 0x0002); u.SetForegroundWindow(h)
time.sleep(1.0)

# 找「AI研究」文件夹按钮：根级第 index 个（与 RefreshBookmarkBar 一致）
import sqlite3
c = sqlite3.connect(r'D:\AIbrower\MediaEyeBrowser\mediaeye.db', timeout=5)
root = c.execute('select id,name,is_folder from bookmarks where parent_id=0 order by sort,id').fetchall()
target_idx = None
for i, r in enumerate(root):
    if r[2] == 1:
        print('根级文件夹 index=%d id=%d name=%s' % (i, r[0], r[1]))
        if target_idx is None:
            target_idx = i
btn = u.GetDlgItem(h, 5000 + target_idx)
if not btn:
    print('未找到文件夹按钮（可能已被挤入 » 溢出菜单）'); sys.exit(1)
r = wt.RECT(); u.GetWindowRect(btn, ctypes.byref(r))
print('文件夹按钮矩形:', (r.left, r.top, r.right, r.bottom))

# 真实点击
u.SetCursorPos((r.left + r.right) // 2, (r.top + r.bottom) // 2)
time.sleep(0.3)
u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.06); u.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(0.9)

# 找弹窗：类名 MEBBmPop
pop = u.FindWindowW('MEBBmPop', None)
print('弹窗句柄:', pop, '可见:', u.IsWindowVisible(pop) if pop else '-')
if not pop:
    print('❌ 弹窗未创建'); sys.exit(1)
pr = wt.RECT(); u.GetWindowRect(pop, ctypes.byref(pr))
print('弹窗矩形:', (pr.left, pr.top, pr.right - pr.left, pr.bottom - pr.top))
ImageGrab.grab(bbox=(pr.left - 6, pr.top - 6, pr.right + 6, pr.bottom + 6)).save(
    r'D:\AIbrower\MediaEyeBrowser\_dev\bmpop_open.png')
print('已存 _dev/bmpop_open.png')

# hover 第二行（检查药丸高亮）
rowH = int(round(30 * (u.GetDpiForSystem() / 96.0)))
pad = int(round(6 * (u.GetDpiForSystem() / 96.0)))
u.SetCursorPos(pr.left + (pr.right - pr.left) // 2, pr.top + pad + rowH + rowH // 2)
time.sleep(0.5)
ImageGrab.grab(bbox=(pr.left - 6, pr.top - 6, pr.right + 6, pr.bottom + 6)).save(
    r'D:\AIbrower\MediaEyeBrowser\_dev\bmpop_hover.png')
print('已存 _dev/bmpop_hover.png（第二条 hover）')
