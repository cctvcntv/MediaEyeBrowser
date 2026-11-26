import ctypes, time
from ctypes import wintypes
ctypes.WinDLL('shcore').SetProcessDpiAwareness(2)
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
h = u.FindWindowW(None, 'MediaEye 全网媒体智能监测')
def click(cx, cy):
    u.SetCursorPos(cx, cy); time.sleep(0.15)
    u.mouse_event(0x0002,0,0,0,0); time.sleep(0.05)
    u.mouse_event(0x0004,0,0,0,0); time.sleep(1.0)
# 侧边栏底部的"系统设置"：多试几个 y
for y in (1980, 2050, 2120):
    click(340, y)
    time.sleep(0.8)
from PIL import ImageGrab
img = ImageGrab.grab(); img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_th1.png')
print('saved')
