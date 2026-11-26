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

# 点 AI研究(5000) → 面板 → DeepSeek 行打开网页
b = u.GetDlgItem(h, 5000)
r = wintypes.RECT(); u.GetWindowRect(b, ctypes.byref(r))
click((r.left+r.right)//2, (r.top+r.bottom)//2)
time.sleep(0.6)
row_y = int(((r.bottom/2.5) + 2 + 6 + 18)*2.5)
row_x = int(((r.left/2.5) + 170)*2.5)
click(row_x, row_y)
time.sleep(6)  # 导航加载

# 点 ⭐ 收藏(2007) → 添加收藏弹窗
star = u.GetDlgItem(h, 2007)
sr = wintypes.RECT()
if star and u.GetWindowRect(star, ctypes.byref(sr)):
    click((sr.left+sr.right)//2, (sr.top+sr.bottom)//2)
time.sleep(1.0)
from PIL import ImageGrab
img = ImageGrab.grab()
img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_dlg.png')
print('dlg saved')
