import ctypes, time
from ctypes import wintypes
from PIL import ImageGrab
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
u.ShowWindow(hwnd, 5); u.SetForegroundWindow(hwnd); time.sleep(1.0)
r = wintypes.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r))
# 后退按钮中心 (20, 57)，相对窗口左上角
u.SetCursorPos(r.left + 20, r.top + 57)
time.sleep(1.5)  # 静止 1.5s 等待 tooltip
# 截图按钮下方区域看 tooltip
img = ImageGrab.grab((r.left + 10, r.top + 70, r.left + 400, r.top + 130))
img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_tip.png')
# 采样后退按钮背景（hover 稳定后）
px = ImageGrab.grab((r.left+20, r.top+57, r.left+21, r.top+58)).getpixel((0,0))
print('后退按钮背景:', px)
print('tooltip 窗口存在:', bool(u.FindWindowW('STATIC', None)))
# 找 tooltip 窗口（类 STATIC，标题非空）
def enum_cb(h, l):
    if u.IsWindowVisible(h):
        b = ctypes.create_unicode_buffer(128)
        u.GetWindowTextW(h, b, 128)
        if b.value:
            print('  可见窗口:', hex(h), repr(b.value[:40]))
    return True
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
u.EnumWindows(EnumProc(enum_cb), 0)
print('已存 qa_tip.png')
