import ctypes, time
from ctypes import wintypes
from PIL import ImageGrab
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
def kids(h):
    out = []
    u.EnumChildWindows(h, EnumProc(lambda hh, l: (out.append(hh), True)[1]), 0)
    return out
def gettxt(h):
    b = ctypes.create_unicode_buffer(64)
    u.GetWindowTextW(h, b, 64)
    return b.value
# 工作台
for h in kids(hwnd):
    t = gettxt(h)
    if '工作台' in t and 5000 <= u.GetDlgCtrlID(h) < 5100:
        u.SendMessageW(h, 0x00F5, 0, 0); break
time.sleep(2.5)
u.SetForegroundWindow(hwnd); time.sleep(0.4)
# 点左侧"预警信息"nav（第 3 项 ≈ y205）
u.SetCursorPos(95, 205); time.sleep(0.3)
u.mouse_event(2, 0, 0, 0, 0); time.sleep(0.05); u.mouse_event(4, 0, 0, 0, 0)
time.sleep(2.2)
img = ImageGrab.grab((230, 100, 1390, 900))
img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_alerts_final.png')
print('面板预警栏目截图已存 qa_alerts_final.png')
