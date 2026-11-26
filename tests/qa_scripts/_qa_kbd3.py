import ctypes, time
from ctypes import wintypes
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
pid = wintypes.DWORD()
u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
class GTI(ctypes.Structure):
    _fields_ = [('cbSize', ctypes.c_uint), ('flags', ctypes.c_uint), ('hwndActive', wintypes.HWND),
                ('hwndFocus', wintypes.HWND), ('hwndCapture', wintypes.HWND),
                ('hwndMenuOwner', wintypes.HWND), ('hwndMoveSize', wintypes.HWND),
                ('hwndCaret', wintypes.HWND), ('rcCaret', ctypes.c_long * 4)]
def gf():
    g = GTI(); g.cbSize = ctypes.sizeof(GTI)
    if u.GetGUIThreadInfo(pid.value, ctypes.byref(g)): return g.hwndFocus
    return 0
def fg(hwnd):
    # Alt 技巧解除前台锁定
    u.keybd_event(0x12, 0, 0, 0)
    u.keybd_event(0x12, 0, 2, 0)
    u.SetForegroundWindow(hwnd)
    time.sleep(0.6)
fg(hwnd)
print('前台是否主窗:', u.GetForegroundWindow() == hwnd, '| 焦点 cid:', u.GetDlgCtrlID(gf()) if gf() else 0)
# 真实按键 Ctrl+L
u.keybd_event(0x11, 0, 0, 0); u.keybd_event(0x4C, 0, 0, 0)
u.keybd_event(0x4C, 0, 2, 0); u.keybd_event(0x11, 0, 2, 0)
time.sleep(0.6)
f = gf()
cid = u.GetDlgCtrlID(f) if f else 0
print('Ctrl+L → 焦点 cid:', cid, 'PASS ✓' if cid == 2010 else 'FAIL ✗')
# 再测地址栏已有焦点后 Tab 链（首个 Tab 后去向：地址栏→刷新按钮方向? 只是记录）
if cid == 2010:
    u.keybd_event(0x09, 0, 0, 0); u.keybd_event(0x09, 0, 2, 0)
    time.sleep(0.4)
    f2 = gf()
    cid2 = u.GetDlgCtrlID(f2) if f2 else 0
    print('地址栏焦点下按 Tab → 焦点 cid:', cid2, '(有效移出则>0)')
