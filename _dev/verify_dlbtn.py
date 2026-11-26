# -*- coding: utf-8 -*-
"""验证下载按钮：位置 + 点击是否真的打开了 WebView2 默认下载界面"""
import ctypes, subprocess, time, os
from ctypes import wintypes as wt
from PIL import Image, ImageGrab

PS = ['powershell', '-NoProfile', '-Command']
subprocess.run(PS + ["Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
time.sleep(2)
dbg = r'D:\AIbrower\MediaEyeBrowser\mobile_debug.log'
if os.path.exists(dbg):
    os.remove(dbg)

p = subprocess.Popen([r'D:\AIbrower\MediaEyeBrowser\MediaEyeBrowser.exe'],
                     cwd=r'D:\AIbrower\MediaEyeBrowser')
print('pid =', p.pid)
time.sleep(12)

u = ctypes.WinDLL('user32')
u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
u.IsWindowVisible.restype = ctypes.c_bool
u.GetWindowRect.restype = ctypes.c_bool
pid = p.pid
hw = []


@ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
def cb(h, l):
    pp = wt.DWORD()
    u.GetWindowThreadProcessId(h, ctypes.byref(pp))
    if pp.value == pid and u.IsWindowVisible(h):
        r = wt.RECT()
        u.GetWindowRect(h, ctypes.byref(r))
        hw.append((h, (r.right - r.left) * (r.bottom - r.top)))
    return True


u.EnumWindows(cb, 0)
h = max(hw, key=lambda x: x[1])[0]
u.SetForegroundWindow(h)
time.sleep(0.8)
wr = wt.RECT()
u.GetWindowRect(h, ctypes.byref(wr))
print('右侧工具按钮（设计坐标 x/y/w/h）:')
for cid, nm in ((2007, '★收藏'), (5111, '💾保存'), (5110, '📷截图'), (5112, '📥下载')):
    c = u.GetDlgItem(h, cid)
    if not c:
        print('  %-6s 未找到' % nm)
        continue
    cr = wt.RECT()
    u.GetWindowRect(c, ctypes.byref(cr))
    print('  %-6s 设计 x=%6.1f y=%5.1f w=%5.1f h=%5.1f' % (
        nm, (cr.left - wr.left) / 2.5, (cr.top - wr.top) / 2.5,
        (cr.right - cr.left) / 2.5, (cr.bottom - cr.top) / 2.5))

c = u.GetDlgItem(h, 5112)
cr = wt.RECT()
u.GetWindowRect(c, ctypes.byref(cr))
cx, cy = (cr.left + cr.right) // 2, (cr.top + cr.bottom) // 2
print('点击 📥 按钮中心 物理(%d,%d)' % (cx, cy))
u.SetCursorPos(cx, cy)
time.sleep(0.3)
u.mouse_event(0x0002, 0, 0, 0, 0)
time.sleep(0.06)
u.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(2.5)

img = ImageGrab.grab(bbox=(wr.left, wr.top, wr.right, wr.top + 700), all_screens=True)
img.save('shots/dl_dialog.png')
print('已存 shots/dl_dialog.png')

print('--- mobile_debug.log 中的 dl: 行 ---')
if os.path.exists(dbg):
    with open(dbg, 'rb') as f:
        for line in f.read().decode('utf-8', errors='replace').splitlines():
            if line.startswith('dl:') or 'dl:' in line:
                print('  ', line)
else:
    print('   无日志文件')

subprocess.run(PS + ["Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
print('已结束程序')
