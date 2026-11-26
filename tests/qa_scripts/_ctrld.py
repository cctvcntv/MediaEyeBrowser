import ctypes, time
from ctypes import wintypes
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
print('主窗:', hwnd)
# 确保有活动浏览器标签：枚举 3000 系列确认标签存在
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
tabs = []
def cb(h, l):
    cid = u.GetDlgCtrlID(h)
    if 3000 <= cid < 4000:
        tabs.append(cid)
    return True
u.EnumChildWindows(hwnd, EnumProc(cb), 0)
print('浏览器标签数:', len(tabs), tabs)
# 模拟 Ctrl+D 热键（PostMessage WM_HOTKEY, wp=0xC0D0）
WM_HOTKEY = 0x0312
u.PostMessageW(hwnd, WM_HOTKEY, 0xC0D0, 0)
time.sleep(1.5)
dlg = u.FindWindowW('MEBmDlgClass', None)
print('对话框窗口:', dlg)
if dlg:
    # 读取对话框标题 + 编辑框内容
    buf = ctypes.create_unicode_buffer(128)
    u.GetWindowTextW(dlg, buf, 128)
    print('对话框标题:', buf.value)
    # 找编辑框（201/203）
    def enumdlg(h, l):
        cid = u.GetDlgCtrlID(h)
        if cid in (201, 203):
            b = ctypes.create_unicode_buffer(256)
            u.GetWindowTextW(h, b, 256)
            print('  控件%d = %r' % (cid, b.value[:60]))
        return True
    u.EnumChildWindows(dlg, EnumProc(enumdlg), 0)
    # 点取消关闭
    cancel = u.GetDlgItem(dlg, 2)  # IDCANCEL=2
    u.SendMessageW(cancel, 0x00F5, 0, 0)
    time.sleep(0.6)
    print('取消后对话框存在:', bool(u.FindWindowW('MEBmDlgClass', None)))
