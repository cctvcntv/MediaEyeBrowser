# -*- coding: utf-8 -*-
"""验证：仅工作台标签时，地址栏输入网址回车 → 新开标签并导航"""
import ctypes, subprocess, time
from ctypes import wintypes as wt

EXE = r'D:\AIbrower\MediaEyeBrowser\MediaEyeBrowser.exe'
PS = ['powershell', '-NoProfile', '-Command']
subprocess.run(PS + ["Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
time.sleep(2)

p = subprocess.Popen([EXE], cwd=r'D:\AIbrower\MediaEyeBrowser')
print('pid =', p.pid)
time.sleep(12)

u = ctypes.WinDLL('user32')
u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
u.IsWindowVisible.restype = ctypes.c_bool
u.GetWindowRect.restype = ctypes.c_bool
hw = []


@ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
def cb(h, l):
    pp = wt.DWORD()
    u.GetWindowThreadProcessId(h, ctypes.byref(pp))
    if pp.value == p.pid and u.IsWindowVisible(h):
        r = wt.RECT()
        u.GetWindowRect(h, ctypes.byref(r))
        hw.append((h, (r.right - r.left) * (r.bottom - r.top)))
    return True


u.EnumWindows(cb, 0)
h = max(hw, key=lambda x: x[1])[0]
u.SetForegroundWindow(h)
time.sleep(0.8)


def tabinfo():
    txt = []
    for cid in range(3000, 3006):
        b = u.GetDlgItem(h, cid)
        if not b:
            continue
        buf = ctypes.create_unicode_buffer(128)
        u.GetWindowTextW(b, buf, 128)
        txt.append((cid, buf.value))
    return txt


print('回车前：浏览器标签 =', tabinfo() or '（无，仅工作台标签）')
edit = u.GetDlgItem(h, 2010)
if not edit:
    print('地址栏控件未找到（id 2010）')
    raise SystemExit(1)

url = 'example.com'
u.SendMessageW(edit, 0x000C, 0, ctypes.c_wchar_p(url))   # WM_SETTEXT（跨进程会 marshal）
time.sleep(0.5)
buf = ctypes.create_unicode_buffer(256)
u.GetWindowTextW(edit, buf, 256)
print('已写入地址栏：%r' % buf.value)

u.PostMessageW(edit, 0x0100, 13, 0)   # WM_KEYDOWN VK_RETURN → 触发 ID_BTN_GO
time.sleep(0.4)
u.PostMessageW(edit, 0x0101, 13, 0)
print('已发送回车，等待导航 ...')
for t in range(1, 7):
    time.sleep(2)
    ti = tabinfo()
    print('  +%2ds 标签 = %s' % (t * 2, ti if ti else '（无）'))
    if ti and any('example' in (x[1] or '').lower() or 'Example' in (x[1] or '') for x in ti):
        print('  → 已导航到目标站点（标签标题命中）')
        break

# 顺手记录地址栏最终内容
u.GetWindowTextW(edit, buf, 256)
print('导航后地址栏 = %r' % buf.value)
subprocess.run(PS + ["Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
print('已结束程序')
