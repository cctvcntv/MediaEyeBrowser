import ctypes, time
from ctypes import wintypes
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
def kids(h):
    out = []
    u.EnumChildWindows(h, EnumProc(lambda hh, l: (out.append(hh), True)[1]), 0)
    return out
def gettxt(h):
    b = ctypes.create_unicode_buffer(128)
    u.GetWindowTextW(h, b, 128)
    return b.value
class R(ctypes.Structure):
    _fields_ = [('l', ctypes.c_long), ('t', ctypes.c_long), ('r', ctypes.c_long), ('b', ctypes.c_long)]
def rect(h):
    r = R(); u.GetWindowRect(h, ctypes.byref(r)); return r
# 开B站
for h in kids(hwnd):
    t = gettxt(h)
    if 'B站' in t and 5000 <= u.GetDlgCtrlID(h) < 5100:
        u.SendMessageW(h, 0x00F5, 0, 0); print('开B站'); break
time.sleep(13)
lv = None
for h in kids(hwnd):
    if u.GetDlgCtrlID(h) == 6101: lv = h; break
print('ListView:', bool(lv))
r = rect(lv)
u.SetForegroundWindow(hwnd); time.sleep(0.5)
u.SetCursorPos((r.l + r.r)//2, r.t + 42)
alive = True
for i in range(6):
    time.sleep(1)
    if not u.IsWindow(hwnd): alive = False; break
print('悬停6秒 进程存活:', alive)
# 抓自绘提示窗（主窗子级 popup —— 找文字含 网址 或 无链接 的顶层/子级窗）
found = []
def cb(h, l):
    b = ctypes.create_unicode_buffer(300)
    n = u.GetWindowTextW(h, b, 300)
    t = b.value
    if n and ('网址' in t or '无链接' in t or 'http' in t):
        found.append(t[:120])
    return True
u.EnumWindows(EnumProc(cb), 0)
print('提示窗文本:', found[:2] if found else '未见（悬停位置可能无行）')
u.SetCursorPos(300, 500); time.sleep(1)
print('移开后存活:', bool(u.IsWindow(hwnd)))
