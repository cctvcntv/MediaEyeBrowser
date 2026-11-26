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
def focus():
    g = GTI(); g.cbSize = ctypes.sizeof(GTI)
    u.GetGUIThreadInfo(pid.value, ctypes.byref(g))
    return g.hwndFocus
u.SetForegroundWindow(hwnd); time.sleep(0.6)
print('初始焦点 cid:', u.GetDlgCtrlID(focus()) if focus() else 0)
def press(vk):
    u.keybd_event(vk, 0, 0, 0); u.keybd_event(vk, 0, 2, 0)
    time.sleep(0.3)
def ctrl(key):
    u.keybd_event(0x11, 0, 0, 0); u.keybd_event(key, 0, 0, 0)
    u.keybd_event(key, 0, 2, 0); u.keybd_event(0x11, 0, 2, 0)
    time.sleep(0.5)
# Ctrl+L
ctrl(0x4C)
f = focus(); print('Ctrl+L → 焦点 cid:', u.GetDlgCtrlID(f), 'PASS' if u.GetDlgCtrlID(f) == 2010 else 'FAIL')
# 地址栏输入网址回车 → 应导航（焦点在编辑框内发字）
for ch in 'bilibili.com':
    ctypes.windll.user32.keybd_event(0, 0, 0, 0)
    u.SendMessageW(f, 0x0102, ord(ch), 0) if f else None
time.sleep(0.3)
press(0x0D)
time.sleep(7)
# 地址栏应有 bilibili
b = ctypes.create_unicode_buffer(256)
for h in ctypes.wintypes.HWND: pass
print('回车后地址栏内容验证（需枚举 EDIT2010）')
# Esc → Ctrl+L 再来（失焦场景）
press(0x1B)
ctrl(0x4C)
f = focus(); print('失焦后 Ctrl+L → 焦点 cid:', u.GetDlgCtrlID(f), 'PASS' if u.GetDlgCtrlID(f) == 2010 else 'FAIL')
