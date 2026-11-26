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
def gui_focus():
    g = GTI(); g.cbSize = ctypes.sizeof(GTI)
    if u.GetGUIThreadInfo(pid.value, ctypes.byref(g)): return g.hwndFocus
    return 0
def ctrl_l_direct():
    # 直接投递 WM_KEYDOWN（模拟 Ctrl 按下状态）
    u.SendMessageW(hwnd, 0x0100, 0x4C, 0x001E0001)  # WM_KEYDOWN 'L' + Ctrl 状态位
    time.sleep(0.3)
print('初始焦点 cid:', u.GetDlgCtrlID(gui_focus()) if gui_focus() else 0)
ctrl_l_direct()
f = gui_focus()
print('Ctrl+L(投递) → 焦点 cid:', u.GetDlgCtrlID(f), 'PASS ✓' if f and u.GetDlgCtrlID(f) == 2010 else 'FAIL ✗')
# 直接向地址栏投 Enter（WM_KEYDOWN VK_RETURN）→ 走 AddrEditProc 导航当前文本
if f:
    u.SendMessageW(f, 0x0100, 0x0D, 1)  # WM_KEYDOWN Enter
    time.sleep(1)
    u.SendMessageW(f, 0x0101, 0x0D, 1)  # WM_KEYUP
    print('回车消息已投递（地址栏为空→走搜索/无动作，窗口应正常）')
print('应用存活:', bool(u.IsWindow(hwnd)))
