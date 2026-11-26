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

# 打开 DeepSeek 网页（AI研究面板第一项）
b = u.GetDlgItem(h, 5000)
r = wintypes.RECT(); u.GetWindowRect(b, ctypes.byref(r))
click((r.left+r.right)//2, (r.top+r.bottom)//2)
time.sleep(0.6)
row_y = int(((r.bottom/2.5) + 2 + 6 + 18)*2.5)
row_x = int(((r.left/2.5) + 170)*2.5)
click(row_x, row_y)
time.sleep(5)

# ⭐ 打开添加收藏弹窗
star = u.GetDlgItem(h, 2007)
sr = wintypes.RECT(); u.GetWindowRect(star, ctypes.byref(sr))
click((sr.left+sr.right)//2, (sr.top+sr.bottom)//2)
time.sleep(1.0)

# 找弹窗（类 MEBmDlgClass）
import ctypes.wintypes as wt
dlg = None
def cb(w, lp):
    global dlg
    buf = ctypes.create_unicode_buffer(64)
    u.GetClassNameW(w, buf, 64)
    if buf.value == 'MEBmDlgClass':
        dlg = w; return False
    return True
u.EnumWindows(ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(cb), 0)
time.sleep(0.3)
if not dlg:
    print('弹窗未找到'); raise SystemExit
dr = wintypes.RECT(); u.GetWindowRect(dlg, ctypes.byref(dr))
print('弹窗 rect:', dr.left, dr.top, dr.right, dr.bottom)
# 物理坐标换算：弹窗 2.5x，客户区在窗口内（标题栏下约 30 物理/12 逻辑）
cbx = dr.left + int((84 + 152)*2.5)   # 下拉中心 x（客户 84+304/2）
cby = dr.top + int((97 + 12 + 30)*2.5) # 客户 y + 标题栏
# 点下拉展开
click(cbx, cby)
time.sleep(0.8)
from PIL import ImageGrab
img = ImageGrab.grab()
img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_cb.png')
print('combo saved at', cbx, cby)
