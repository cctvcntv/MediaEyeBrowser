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
def kids(h):
    out = []
    u.EnumChildWindows(h, EnumProc(lambda hh, l: (out.append(hh), True)[1]), 0)
    return out
lv = None
for h in kids(hwnd):
    if u.GetDlgCtrlID(h) == 6101: lv = h; break
r = R(); u.GetWindowRect(lv, ctypes.byref(r))
# 抓 ListView 区域
img = ImageGrab.grab((r.l, r.t, r.r, r.b))
img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_lv_area.png')
w, h = img.size
px = img.load()
from collections import Counter
cnt = Counter()
for yy in range(0, h, 4):
    for xx in range(0, w, 4):
        cnt[px[xx, yy]] += 1
print('区域主色 Top6:', cnt.most_common(6))
# 文字/白行判断：统计近白像素
white = sum(v for c, v in cnt.items() if c[0] > 225 and c[1] > 225 and c[2] > 225)
dark = sum(v for c, v in cnt.items() if sum(c) < 300)
total = sum(cnt.values())
print('区域尺寸 %dx%d 近白占比 %.0f%% 深色占比 %.0f%%' % (w, h, 100*white/total, 100*dark/total))
