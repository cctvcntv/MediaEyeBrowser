import ctypes, time
from ctypes import wintypes
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
class R(ctypes.Structure):
    _fields_ = [('l', ctypes.c_long), ('t', ctypes.c_long), ('r', ctypes.c_long), ('b', ctypes.c_long)]
def kids(h):
    out = []
    u.EnumChildWindows(h, EnumProc(lambda hh, l: (out.append(hh), True)[1]), 0)
    return out
def rect(h):
    r = R(); u.GetWindowRect(h, ctypes.byref(r)); return r
# rightHost 与 各 host
hosts = {}
for h in kids(hwnd):
    cid = u.GetDlgCtrlID(h)
    if cid in (0,): continue
    cls = ctypes.create_unicode_buffer(64)
    u.GetClassNameW(h, cls, 64)
    hosts.setdefault(cid, []).append((h, cls.value))
# 找右栏宿主：STATIC 且位置靠右
for cid, arr in hosts.items():
    for h, cls in arr:
        r = rect(h)
        if r.l > 1000 and r.r <= 1450 and (r.b - r.t) > 300 and 'STATIC' in cls:
            print('候选右栏宿主 cid=%d class=%s rect=%d,%d-%d,%d visible=%d' % (cid, cls, r.l, r.t, r.r, r.b, u.IsWindowVisible(h)))
# WindowFromPoint 探测：点 (1283, 300) 属于谁
pt = ctypes.wintypes.POINT(1283, 300)
hw = u.WindowFromPoint(pt)
pid = wintypes.DWORD()
u.GetWindowThreadProcessId(hw, ctypes.byref(pid))
cls = ctypes.create_unicode_buffer(64)
u.GetClassNameW(hw, cls, 64)
print('屏幕(1283,300)处窗口:', hex(hw) if hw else 0, 'class=', cls.value, 'pid=', pid.value)
# ListView 可见性与 z序：GetWindow(hwnd,GW_HWNDPREV) 链上 rightHost 位置
lv = None
for h in kids(hwnd):
    if u.GetDlgCtrlID(h) == 6101: lv = h; break
print('ListView visible:', u.IsWindowVisible(lv))
r = rect(lv)
print('ListView rect:', r.l, r.t, r.r, r.b)
# 窗口链（子窗口 z 序 从顶到底）：列出 x 覆盖 1137 且 y 覆盖 177-503 的兄弟
top = u.GetWindow(hwnd, 5)  # GW_CHILD
z = []
h = u.GetWindow(hwnd, 5)
while h:
    r = rect(h)
    ov = not (r.r <= 1137 or r.l >= 1430 or r.b <= 177 or r.t >= 503)
    c = ctypes.create_unicode_buffer(64)
    u.GetClassNameW(h, c, 64)
    if ov:
        z.append((u.GetDlgCtrlID(h), c.value[:24], r.l, r.t, r.r, r.b))
    h = u.GetWindow(h, 2)  # GW_HWNDNEXT
print('与右栏区域重叠的子窗口(z序从顶):')
for e in z[:12]: print('  cid=%d class=%s rect=%d,%d-%d,%d' % e)
