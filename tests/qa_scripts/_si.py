import ctypes, time
from ctypes import wintypes
from PIL import ImageGrab
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
u.ShowWindow(hwnd, 5); u.SetForegroundWindow(hwnd); time.sleep(1.0)
u.SendMessageW(u.GetDlgItem(hwnd, 4100), 0x00F5, 0, 0)  # 开标签
time.sleep(1.5)
back = u.GetDlgItem(hwnd, 2001)
r = wintypes.RECT(); u.GetWindowRect(back, ctypes.byref(r))
cx, cy = (r.left + r.right)//2, (r.top + r.bottom)//2
def px(x, y): return ImageGrab.grab((x, y, x+1, y+1)).getpixel((0,0))
# 鼠标移开采样
u.SetCursorPos(cx + 200, cy + 200); time.sleep(0.6)
before = px(cx, cy)
# SendInput 移动鼠标到按钮（触发真实 WM_MOUSEMOVE）
u.SetCursorPos(cx, cy); time.sleep(0.2)
# 真实 mouse move 抖动一下触发 WM_MOUSEMOVE
class POINT(ctypes.Structure):
    _fields_ = [('x', ctypes.c_long), ('y', ctypes.c_long)]
class MOUSEINPUT(ctypes.Structure):
    _fields_ = [('dx', ctypes.c_long), ('dy', ctypes.c_long), ('mouseData', ctypes.c_ulong),
                ('dwFlags', ctypes.c_ulong), ('time', ctypes.c_ulong), ('dwExtraInfo', ctypes.POINTER(ctypes.c_ulong))]
class INPUT(ctypes.Structure):
    class _I(ctypes.Union):
        _fields_ = [('mi', MOUSEINPUT)]
    _fields_ = [('type', ctypes.c_ulong), ('i', _I)]
mi = MOUSEINPUT(cx, cy, 0, 0x0001, 0, None)  # MOUSEEVENTF_MOVE (absolute off)
inp = INPUT(1, INPUT._I(mi))
ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
time.sleep(1.0)
after = px(cx, cy)
print('未hover:', before)
print('hover后:', after)
# 找 tooltip
def cb(h, l):
    if u.IsWindowVisible(h) and (u.GetWindowLongW(h, -20) & 0x80):
        b = ctypes.create_unicode_buffer(128); u.GetWindowTextW(h, b, 128)
        if b.value: print('  tooltip:', repr(b.value[:40]))
    return True
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
u.EnumWindows(EnumProc(cb), 0)
print('done')
