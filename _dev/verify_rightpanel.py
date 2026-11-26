# -*- coding: utf-8 -*-
"""验证右栏信息流面板三处改动：去掉「实时信息流」标签 / AI研判靠左+空白条隐藏 / 预警列表列宽"""
import ctypes, subprocess, time
from ctypes import wintypes as wt
from PIL import Image, ImageGrab

EXE = r'D:\AIbrower\MediaEyeBrowser\MediaEyeBrowser.exe'
PS = ['powershell', '-NoProfile', '-Command']
subprocess.run(PS + ["Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
time.sleep(2)
p = subprocess.Popen([EXE], cwd=r'D:\AIbrower\MediaEyeBrowser')
time.sleep(12)

u = ctypes.WinDLL('user32')
u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
u.IsWindowVisible.restype = ctypes.c_bool
u.GetWindowRect.restype = ctypes.c_bool
u.GetClientRect.restype = ctypes.c_bool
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
wr = wt.RECT()
u.GetWindowRect(h, ctypes.byref(wr))


def text_of(x):
    b = ctypes.create_unicode_buffer(128)
    u.GetWindowTextW(x, b, 128)
    return b.value


def kids(parent):
    out = []
    c = u.GetWindow(parent, 5)
    while c:
        r = wt.RECT()
        u.GetWindowRect(c, ctypes.byref(r))
        out.append((c, u.GetDlgCtrlID(c), (r.left - wr.left) / 2.5, (r.top - wr.top) / 2.5,
                    (r.right - r.left) / 2.5, (r.bottom - r.top) / 2.5, text_of(c)[:20],
                    bool(u.IsWindowVisible(c))))
        c = u.GetWindow(c, 2)
    return out


# 显示右栏：点收藏栏最右的「« 信息流」开关
mg = u.GetDlgItem(h, 5050)  # ID_BM_MANAGE 的实际值可能不同，先扫
if not mg:
    for cid in range(5000, 5120):
        b = u.GetDlgItem(h, cid)
        if b and '信息流' in text_of(b):
            mg = b
            break
if mg:
    mr = wt.RECT()
    u.GetWindowRect(mg, ctypes.byref(mr))
    print('信息流开关: id=%d 文本=%r' % (u.GetDlgCtrlID(mg), text_of(mg)))
    u.SetCursorPos((mr.left + mr.right) // 2, (mr.top + mr.bottom) // 2)
    time.sleep(0.3)
    u.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.06)
    u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(1.5)
else:
    print('未找到信息流开关按钮')

# 找 g_rightHost（宽度≈300 设计的 STATIC）
host = None
for c, cid, x, y, w, hh, t, vis in kids(h):
    if vis and abs(w - 300) < 6 and abs(x - 1236) < 8:
        host = c
        break
print('右栏宿主 =', host)
if host:
    print('右栏子控件（设计坐标）:')
    found_label = False
    for c, cid, x, y, w, hh, t, vis in kids(host):
        print('   id=%-6d x=%6.1f y=%6.1f w=%6.1f h=%5.1f vis=%-5s text=%r' % (cid, x, y, w, hh, vis, t))
        if '实时信息流' in t:
            found_label = True
    print('仍存在「实时信息流」标签 =', found_label)
    # 列宽
    al = None
    for c, cid, x, y, w, hh, t, vis in kids(host):
        if 'SysListView32' == (lambda z: (u.GetClassNameW(z, ctypes.create_unicode_buffer(64)), ctypes.create_unicode_buffer(64).value)[1])(c):
            pass
    st = u.GetDlgItem(h, 6101)
    if st:
        print('实时信息流列宽(物理):', [u.SendMessageW(st, 0x101D, i, 0) for i in range(3)])
    # 预警列表：右栏宿主下的第二个 ListView
    lvs = []
    c = u.GetWindow(host, 5)
    while c:
        b = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(c, b, 64)
        if b.value == 'SysListView32':
            lvs.append(c)
        c = u.GetWindow(c, 2)
    print('右栏 ListView 数 =', len(lvs))
    if len(lvs) >= 2:
        al = lvs[1]
    elif lvs:
        al = lvs[0]
    if al:
        wys = [u.SendMessageW(al, 0x101D, i, 0) for i in range(3)]
        print('预警列表列宽(物理) =', wys, ' 合计 =', sum(wys))
        print('   → 设计列宽 =', [round(x / 2.5) for x in wys])

img = ImageGrab.grab(bbox=(wr.right - 900, wr.top, wr.right, wr.top + 900), all_screens=True)
img.save('shots/right_panel.png')
print('已存 shots/right_panel.png')
subprocess.run(PS + ["Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
print('已结束程序')
