import ctypes, time
from ctypes import wintypes
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
def send(cid, wp=0, lp=0):
    u.SendMessageW(u.GetDlgItem(hwnd, cid), 0x0111, wp, lp)  # WM_COMMAND
# 1. 新建空白标签
send(4100)  # ID_TAB_NEW
time.sleep(1.5)
# 2. 地址栏输入网址 + GO
addr = u.GetDlgItem(hwnd, 2010)
u.SendMessageW(addr, 0x000C, 0, 'https://www.baidu.com')  # WM_SETTEXT
send(2006)  # ID_BTN_GO
time.sleep(4.0)
# 3. 模拟 Ctrl+D
WM_HOTKEY = 0x0312
u.PostMessageW(hwnd, WM_HOTKEY, 0xC0D0, 0)
time.sleep(1.5)
dlg = u.FindWindowW('MEBmDlgClass', None)
print('对话框窗口:', dlg)
if dlg:
    buf = ctypes.create_unicode_buffer(128)
    u.GetWindowTextW(dlg, buf, 128)
    print('标题:', buf.value)
    EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def enumdlg(h, l):
        cid = u.GetDlgCtrlID(h)
        if cid in (201, 203):
            b = ctypes.create_unicode_buffer(256)
            u.GetWindowTextW(h, b, 256)
            print('  控件%d=%r' % (cid, b.value[:50]))
        return True
    u.EnumChildWindows(dlg, EnumProc(enumdlg), 0)
    u.SendMessageW(u.GetDlgItem(dlg, 2), 0x00F5, 0, 0)  # 取消
    time.sleep(0.6)
    print('取消后存在:', bool(u.FindWindowW('MEBmDlgClass', None)))
else:
    print('（未弹出 —— 可能导航未完成或无活动标签）')
