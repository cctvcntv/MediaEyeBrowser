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
# 开 B站（情报流行有数据才能悬停）
for h in kids(hwnd):
    t = gettxt(h)
    if 'B站' in t and 5000 <= u.GetDlgCtrlID(h) < 5100:
        u.SendMessageW(h, 0x00F5, 0, 0); break
time.sleep(12)
lv = None
for h in kids(hwnd):
    if u.GetDlgCtrlID(h) == 6101: lv = h; break
print('ListView:', bool(lv), '窗口存活:', bool(u.IsWindow(hwnd)))
if lv:
    r = rect(lv)
    u.SetForegroundWindow(hwnd)
    # 悬停第 2 行 4 秒（tooltip 触发 + 观察崩溃）
    u.SetCursorPos((r.l + r.r)//2, r.t + 62)
    for i in range(4):
        time.sleep(1)
        print('  %ds 悬停中... 进程活:', bool(u.IsWindow(hwnd)))
        if not u.IsWindow(hwnd): break
    # 捕获 tooltip（ListView 子级 + 顶层）
    tips = []
    def cb(h, l):
        cls = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(h, cls, 64)
        if 'tooltips' in cls.value.lower():
            b = ctypes.create_unicode_buffer(512)
            u.SendMessageW(h, 0x040B, 512, b)
            if b.value: tips.append(b.value)
        return True
    u.EnumWindows(EnumProc(cb), 0)
    for sub in kids(hwnd):
        cb(sub, 0)
    print('tooltip 文本:', tips[:2] if tips else '无')
    u.SetCursorPos(300, 600)
print('最终存活:', bool(u.IsWindow(hwnd)))
