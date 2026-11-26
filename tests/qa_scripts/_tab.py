import ctypes, time
from ctypes import wintypes
from PIL import ImageGrab
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
class R(ctypes.Structure):
    _fields_ = [('l', ctypes.c_long), ('t', ctypes.c_long), ('r', ctypes.c_long), ('b', ctypes.c_long)]
wr = R(); u.GetWindowRect(hwnd, ctypes.byref(wr))
print('窗口:', wr.l, wr.t, wr.r, wr.b)
# 找激活标签位置：标签按钮（3000+）激活者底色白
def kids(h):
    out = []
    u.EnumChildWindows(h, EnumProc(lambda hh, l: (out.append(hh), True)[1]), 0)
    return out
# 标签栏截图 顶部 40px 整宽
img = ImageGrab.grab((wr.l, wr.t, wr.r, wr.t + 40))
img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_tab_round.png')
px = img.load()
# 第一个标签从 x~4 起；激活标签假设 x 4..~180（B站）
for x in (4, 8, 14, 22, 40, 90):
    print('y=3 x=%d: %s' % (x, px[x, 3]))
    print('y=8 x=%d: %s' % (x, px[x, 8]))
# 顶部弧形检测：x=8（标签左角内）沿 y 向下扫，找白底起点与弧外栏色
row_white_start = None
for y in range(0, 36):
    c = px[8, y]
    if sum(c) > 660: row_white_start = y; break
print('x=8 白底起始 y:', row_white_start, '(弧顶下方才开始白=圆角 ✓)' if row_white_start and row_white_start > 2 else '(直角?)')
# 左角最外 x=2 沿 y 扫
arc = None
for y in range(0, 36):
    c = px[2, y]
    if sum(c) > 660: arc = y; break
print('x=2 白起始 y:', arc, '(大则弧外露明显)')
