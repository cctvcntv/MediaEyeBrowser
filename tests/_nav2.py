import ctypes, time
from ctypes import wintypes
ctypes.WinDLL('shcore').SetProcessDpiAwareness(2)
u = ctypes.WinDLL('user32'); gdi = ctypes.WinDLL('gdi32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
ME = u.FindWindowW(None, 'MediaEye 全网媒体智能监测')
def front():
    for _ in range(4):
        u.keybd_event(0x12,0,0,0); u.keybd_event(0x12,0,2,0); time.sleep(0.1)
        u.SetForegroundWindow(ME); time.sleep(0.35)
        if u.GetForegroundWindow()==ME: return True
    return False
def click(cx, cy):
    u.SetCursorPos(cx, cy); time.sleep(0.12)
    u.mouse_event(0x0002,0,0,0,0); time.sleep(0.04); u.mouse_event(0x0004,0,0,0,0); time.sleep(1.3)
def shot(path):
    from PIL import ImageGrab
    ImageGrab.grab().save(path)
front()
# 依次尝试 y=320 380 440 500（预警/分析），每步截图
ys = [320, 400, 480, 560]
for i, y in enumerate(ys):
    front()
    click(170, y)
    shot(rf'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_nav{i}.png')
    print('shot', i, 'y=', y)
