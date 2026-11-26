import ctypes, time
from ctypes import wintypes
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
print('hwnd:', hwnd)
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
found = {}
def cb(h, l):
    cid = u.GetDlgCtrlID(h)
    if cid in (2990, 3000, 3001, 4100):
        r = wintypes.RECT()
        u.GetWindowRect(h, ctypes.byref(r))
        found[cid] = (r.left, r.top, r.right - r.left, r.bottom - r.top)
    return True
u.EnumChildWindows(hwnd, EnumProc(cb), 0)
for k in sorted(found):
    print('id=%d  rect=%s' % (k, found[k]))
