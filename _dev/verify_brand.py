# -*- coding: utf-8 -*-
"""验证：exe 内嵌新图标 / 窗口标题 / 面板 logo 引用"""
import ctypes, subprocess, time, os
from ctypes import wintypes as wt
from PIL import Image
import numpy as np

EXE = r'D:\AIbrower\MediaEyeBrowser\MediaEyeBrowser.exe'
PS = ['powershell', '-NoProfile', '-Command']

# ① 从 exe 提取关联图标（= Explorer/任务栏显示的那个）
subprocess.run(PS + ["Add-Type -AssemblyName System.Drawing; "
                     "$i=[System.Drawing.Icon]::ExtractAssociatedIcon('%s'); "
                     "$b=$i.ToBitmap(); $b.Save('D:\\AIbrower\\MediaEyeBrowser\\shots\\exe_icon.png')" % EXE],
               capture_output=True, timeout=120)
p = r'D:\AIbrower\MediaEyeBrowser\shots\exe_icon.png'
if os.path.exists(p):
    im = Image.open(p).convert('RGB')
    a = np.asarray(im, dtype=int)
    print('exe 图标: %s 平均色 %s' % (im.size, tuple(a.reshape(-1, 3).mean(axis=0).astype(int))))
    cyan = np.logical_and(a[:, :, 2] > 150, a[:, :, 1] > 120)
    print('   青色系像素占比 %.1f%%（科技蓝青配色特征）' % (100.0 * cyan.mean()))
else:
    print('未提取到 exe 图标')

# ② 与源图标对比
src = Image.open(r'D:\AIbrower\MediaEyeBrowser\app.ico').convert('RGB').resize(im.size)
b = np.asarray(src, dtype=int)
diff = np.abs(a - b).mean()
print('   exe 图标 vs app.ico 平均像素差 = %.1f（<40 视为同源）' % diff)

# ③ 启动程序，检查窗口标题
subprocess.run(PS + ["Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
time.sleep(2)
proc = subprocess.Popen([EXE], cwd=r'D:\AIbrower\MediaEyeBrowser')
time.sleep(11)
u = ctypes.WinDLL('user32')
u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
u.IsWindowVisible.restype = ctypes.c_bool
u.GetWindowRect.restype = ctypes.c_bool
hw = []


@ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
def cb(h, l):
    pp = wt.DWORD()
    u.GetWindowThreadProcessId(h, ctypes.byref(pp))
    if pp.value == proc.pid and u.IsWindowVisible(h):
        r = wt.RECT()
        u.GetWindowRect(h, ctypes.byref(r))
        hw.append((h, (r.right - r.left) * (r.bottom - r.top)))
    return True


u.EnumWindows(cb, 0)
h = max(hw, key=lambda x: x[1])[0]
buf = ctypes.create_unicode_buffer(256)
u.GetWindowTextW(h, buf, 256)
print('窗口标题 = %r' % buf.value)
cls_icon = u.GetClassLongPtrW(h, -14)   # GCLP_HICON
print('窗口类图标句柄 = %s（非 0 = 已设置自定义图标）' % cls_icon)

# ④ 面板 logo
html = open(r'D:\AIbrower\MediaEyeBrowser\panel\panel.html', encoding='utf-8').read()
print('panel.html 引用 logo.png =', 'logo.png' in html, '| 品牌文案 安全浏览器 =', '<b>安全浏览器</b>' in html)
print('panel/logo.png 存在 =', os.path.exists(r'D:\AIbrower\MediaEyeBrowser\panel\logo.png'))
subprocess.run(PS + ["Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
print('已结束程序')
