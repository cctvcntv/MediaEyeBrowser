import ctypes, time, sqlite3
from ctypes import wintypes
ctypes.WinDLL('shcore').SetProcessDpiAwareness(2)
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
u.GetDlgItem.restype = wintypes.HWND
ME = u.FindWindowW(None, 'MediaEye 全网媒体智能监测')

class INPUT(ctypes.Structure):
    class _II(ctypes.Union):
        class _MI(ctypes.Structure):
            _fields_ = [('dx', wintypes.DWORD), ('dy', wintypes.DWORD), ('mouseData', wintypes.DWORD),
                        ('dwFlags', wintypes.DWORD), ('time', wintypes.DWORD), ('dwExtraInfo', ctypes.POINTER(wintypes.ULONG))]
        _fields_ = [('mi', _MI)]
    _fields_ = [('type', wintypes.DWORD), ('ii', _II)]

def smouse(flags, x=None, y=None):
    inp = INPUT(); inp.type = 0
    inp.ii.mi.dwFlags = flags; inp.ii.mi.mouseData = 0; inp.ii.mi.time = 0; inp.ii.mi.dwExtraInfo = None
    if x is not None:
        inp.ii.mi.dx = int(x * 65535 / 3840); inp.ii.mi.dy = int(y * 65535 / 2300)
        inp.ii.mi.dwFlags |= 0x8000 | 0x0001
    u.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))

def click(cx, cy):
    u.SetCursorPos(cx, cy); time.sleep(0.15)
    u.mouse_event(0x0002,0,0,0,0); time.sleep(0.05); u.mouse_event(0x0004,0,0,0,0); time.sleep(0.4)

def front():
    for _ in range(4):
        u.keybd_event(0x12,0,0,0); u.keybd_event(0x12,0,2,0); time.sleep(0.1)
        u.ShowWindow(ME,3); u.SetForegroundWindow(ME); time.sleep(0.35)
        if u.GetForegroundWindow()==ME: return True
    return False

front()
# 地址栏导航到本地测试页：地址栏在逻辑(400,58) → 物理(1000,145)
click(1000, 145)
u.keybd_event(0x11,0,0,0); u.keybd_event(0x41,0,0,0); u.keybd_event(0x41,0,2,0); u.keybd_event(0x11,0,2,0)  # Ctrl+A
time.sleep(0.2)
for ch in 'file:///D:/AIbrower/MediaEyeBrowser/qa_dragtest.html':
    u.keybd_event(0, 0, 0, 0)  # 占位防抖
    u.keybd_event(ord(ch.upper()), 0, 0, 0); u.keybd_event(ord(ch.upper()), 0, 2, 0)
    time.sleep(0.015)
# VK 映射: 上面的直接 ord 只对字母数字有效; 冒号/斜杠需 VK + shift
u.keybd_event(0x0D,0,0,0); u.keybd_event(0x0D,0,2,0)  # Enter
time.sleep(3)
print('导航发送')
