import ctypes, time
from ctypes import wintypes
from PIL import ImageGrab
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
lv = None
for h in kids(hwnd):
    if u.GetDlgCtrlID(h) == 6101: lv = h; break
r = R(); u.GetWindowRect(lv, ctypes.byref(r))
print('ListView 屏幕rect: %d,%d → %d,%d' % (r.l, r.t, r.r, r.b))
wr = R(); u.GetWindowRect(hwnd, ctypes.byref(wr))
print('主窗 rect:', wr.l, wr.t, wr.r, wr.b)
u.SetForegroundWindow(hwnd); time.sleep(0.4)
# 行1 中心右键
x, y = (r.l + r.r)//2, r.t + 40
u.SetCursorPos(x, y); time.sleep(0.7)
u.mouse_event(8, 0, 0, 0, 0); time.sleep(0.08); u.mouse_event(16, 0, 0, 0, 0)
time.sleep(1.3)
img = ImageGrab.grab((wr.l, wr.t, wr.r, wr.b))
img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_menu_full.png')
print('全窗截图已存（含菜单若弹出）')
