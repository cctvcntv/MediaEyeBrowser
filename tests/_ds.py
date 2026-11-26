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

def click(cx, cy):
    u.SetCursorPos(cx, cy); time.sleep(0.15)
    u.mouse_event(0x0002,0,0,0,0); time.sleep(0.05)
    u.mouse_event(0x0004,0,0,0,0); time.sleep(0.5)

# 1) 展开情报流右栏
mg = u.GetDlgItem(h, 5090)
r = wintypes.RECT(); u.GetWindowRect(mg, ctypes.byref(r))
click((r.left+r.right)//2, (r.top+r.bottom)//2)
time.sleep(0.8)

# 2) 点 AI研究(5000) → 面板
b = u.GetDlgItem(h, 5000)
r = wintypes.RECT(); u.GetWindowRect(b, ctypes.byref(r))
click((r.left+r.right)//2, (r.top+r.bottom)//2)
time.sleep(0.6)

# 3) 面板 DeepSeek 行（第一行）物理位置：按钮下方
l_left = r.left/2.5; l_bot = r.bottom/2.5
row_y = int((l_bot + 2 + 6 + 18)*2.5)
row_x = int((l_left + 170)*2.5)
print('点 DeepSeek 行物理:', row_x, row_y)
click(row_x, row_y)
time.sleep(6)  # 导航 + 延迟提取(2.2s) + 提取

from PIL import ImageGrab
img = ImageGrab.grab()
img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_ds.png')
print('saved')
