import ctypes, time, os
from ctypes import wintypes
u = ctypes.WinDLL('user32', use_last_error=True)
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
u.GetDlgCtrlID.restype = ctypes.c_int
u.GetDlgCtrlID.argtypes = [wintypes.HWND]
u.GetClassNameW.restype = wintypes.LPSTR  # 不重要，仅探测用
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
print('hwnd:', hwnd)

kids = []
def ecb(h, l):
    kids.append(h); return True
u.EnumChildWindows(hwnd, EnumProc(ecb), 0)

class R(ctypes.Structure):
    _fields_ = [('l', ctypes.c_long), ('t', ctypes.c_long), ('r', ctypes.c_long), ('b', ctypes.c_long)]
def rect(cid):
    for h in kids:
        if u.GetDlgCtrlID(h) == cid:
            r = R(); u.GetWindowRect(h, ctypes.byref(r)); return r
    return None

def find_dlgs(timeout=8):
    t0 = time.time()
    while time.time() - t0 < timeout:
        out = []
        def cb(h, l):
            buf = ctypes.create_unicode_buffer(64)
            u.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
            u.GetClassNameW(h, buf, 64)
            if buf.value == '#32770': out.append(h)
            return True
        u.EnumWindows(EnumProc(cb), 0)
        if out: return out
        time.sleep(0.4)
    return []

# 真实点击 📷 5110
u.SetForegroundWindow(hwnd); time.sleep(0.6)
r = rect(5110)
print('📷rect:', (r.l, r.t) if r else None)
if r:
    u.SetCursorPos((r.l + r.r)//2, (r.t + r.b)//2)
    time.sleep(0.4)
    u.mouse_event(2, 0, 0, 0, 0); time.sleep(0.08); u.mouse_event(4, 0, 0, 0, 0)
    ds = find_dlgs()
    print('另存为对话框:', '出现 ✓ 数量=%d' % len(ds) if ds else '未出现 ✗')
    if ds:
        # 关掉（Esc）
        u.SetForegroundWindow(ds[0]); time.sleep(0.5)
        u.keybd_event(0x1B, 0, 0, 0); u.keybd_event(0x1B, 0, 2, 0)
        time.sleep(1.5)
# 检查 capture 目录无新增
cap = r'D:\AIbrower\MediaEyeBrowser\captures'
print('captures 现状(最近3):', sorted(os.listdir(cap))[-3:])
print('应用存活:', bool(u.IsWindow(hwnd)))
