import ctypes, time
from ctypes import wintypes
ctypes.WinDLL('shcore').SetProcessDpiAwareness(2)
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
u.GetDlgItem.restype = wintypes.HWND
h = u.FindWindowW(None, 'MediaEye 全网媒体智能监测')
u.ShowWindow(h, 5); u.SetForegroundWindow(h); u.BringWindowToTop(h)
time.sleep(1.0)
def click(cx, cy):
    u.SetCursorPos(cx, cy); time.sleep(0.15)
    u.mouse_event(0x0002,0,0,0,0); time.sleep(0.05)
    u.mouse_event(0x0004,0,0,0,0); time.sleep(0.6)
from PIL import ImageGrab
img = ImageGrab.grab(); img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_th0.png')
print('saved 初始状态')
