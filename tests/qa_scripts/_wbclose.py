import ctypes, time
from ctypes import wintypes
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
def enumids():
    ids = {}
    def cb(h, l):
        cid = u.GetDlgCtrlID(h)
        if cid in (2990, 3999) or (3000 <= cid < 4000) or cid == 4100:
            r = wintypes.RECT(); u.GetWindowRect(h, ctypes.byref(r))
            ids[cid] = (r.left, r.top, r.right-r.left)
        return True
    u.EnumChildWindows(hwnd, EnumProc(cb), 0)
    return ids
print('关闭前:', sorted(enumids().items()))
# 模拟点击工作台标签 ✕（3999）
wc = u.GetDlgItem(hwnd, 3999)
u.SendMessageW(wc, 0x00F5, 0, 0)  # BM_CLICK
time.sleep(1.2)
print('关闭后:', sorted(enumids().items()))
# 再点收藏栏"工作台"图标重新打开
wb = u.GetDlgItem(hwnd, 5100)
if wb:
    u.SendMessageW(wb, 0x00F5, 0, 0)
    time.sleep(1.2)
    print('重新打开后:', sorted(enumids().items()))
