import ctypes, time
from ctypes import wintypes
ctypes.WinDLL('shcore').SetProcessDpiAwareness(2)
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
u.GetDlgItem.restype = wintypes.HWND
h = u.FindWindowW(None, 'MediaEye 全网媒体智能监测')
u.ShowWindow(h, 5); u.SetForegroundWindow(h); u.BringWindowToTop(h)
time.sleep(0.8)

class CI(ctypes.Structure):
    _fields_ = [('cbSize', ctypes.c_uint32), ('flags', ctypes.c_uint32), ('hCursor', wintypes.HANDLE), ('x', ctypes.c_long), ('y', ctypes.c_long)]
def cursor_name():
    ci = CI(); ci.cbSize = ctypes.sizeof(CI)
    u.GetCursorInfo(ctypes.byref(ci))
    arrow = u.LoadCursorW(None, 32512)
    hand = u.LoadCursorW(None, 32649)
    sizeall = u.LoadCursorW(None, 32646)
    if ci.hCursor == arrow: return 'ARROW(箭头)'
    if ci.hCursor == hand: return 'HAND(手)'
    if ci.hCursor == sizeall: return 'SIZEALL(四角)'
    return f'other({ci.hCursor:#x})'

def btn_center(cid):
    b = u.GetDlgItem(h, cid)
    r = wintypes.RECT(); u.GetWindowRect(b, ctypes.byref(r))
    return (r.left+r.right)//2, (r.top+r.bottom)//2

# 1) 找两个收藏项：5001(抖音) 打开，5004(知乎) 悬停
cx1, cy1 = btn_center(5001)
cx2, cy2 = btn_center(5004)
print(f'5001 中心物理: {cx1},{cy1} | 5004 中心物理: {cx2},{cy2}')

# 2) 点击 5001（打开网站）—— 真实点击
u.SetCursorPos(cx1, cy1); time.sleep(0.2)
u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.06)
u.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(2.5)  # 等网站打开

# 3) 悬停 5004（不点击），采样光标
u.SetCursorPos(cx2, cy2); time.sleep(0.4)
print('点击后悬停 5004 光标:', cursor_name())

# 4) 再移动到一个空白区，采样
u.SetCursorPos(200, 100); time.sleep(0.3)
print('移到顶部空白光标:', cursor_name())
