import ctypes, time
from ctypes import wintypes
from PIL import ImageGrab
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
u.ShowWindow(hwnd, 5); u.SetForegroundWindow(hwnd); time.sleep(1.0)
# 1. 点＋开标签（进入浏览模式）
u.SendMessageW(u.GetDlgItem(hwnd, 4100), 0x00F5, 0, 0)
time.sleep(1.5)
# 2. 后退按钮精确屏幕位置
back = u.GetDlgItem(hwnd, 2001)
r = wintypes.RECT(); u.GetWindowRect(back, ctypes.byref(r))
cx, cy = (r.left + r.right)//2, (r.top + r.bottom)//2
print('后退按钮屏幕中心:', cx, cy)
# 3. 移动鼠标到按钮中心，静止
u.SetCursorPos(cx, cy)
time.sleep(2.0)
# 4. 采样按钮背景
px = ImageGrab.grab((cx, cy, cx+1, cy+1)).getpixel((0,0))
print('后退按钮背景(hover后):', px)
# 5. 截图 tooltip 区域
img = ImageGrab.grab((cx-10, cy+30, cx+200, cy+80))
img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_tip2.png')
# 6. 找 tooltip 顶层窗口（WS_EX_TOOLWINDOW）
def enum_cb(h, l):
    if u.IsWindowVisible(h):
        ex = u.GetWindowLongW(h, -20)  # GWL_EXSTYLE
        if ex & 0x80:  # WS_EX_TOOLWINDOW
            b = ctypes.create_unicode_buffer(128)
            u.GetWindowTextW(h, b, 128)
            print('  TOOLWINDOW:', hex(h), repr(b.value[:50]))
    return True
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
u.EnumWindows(EnumProc(enum_cb), 0)
print('done')
