import ctypes, time
from ctypes import wintypes
from PIL import ImageGrab
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
u.ShowWindow(hwnd, 5)  # SW_SHOW
u.SetForegroundWindow(hwnd)
time.sleep(1.2)
r = wintypes.RECT()
u.GetWindowRect(hwnd, ctypes.byref(r))
print('窗口屏幕区域:', r.left, r.top, r.right, r.bottom)
# 截地址栏区域（客户区 y=44 顶部，含外圈阴影）
img = ImageGrab.grab((r.left + 140, r.top + 38, r.left + 700, r.top + 76))
img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_addr.png')
# 采样地址栏外圈像素（上边阴影 y≈42，地址栏顶 y=44）
px = ImageGrab.grab((r.left + 200, r.top + 42, r.left + 500, r.top + 44))
colors = px.getcolors(1000)
print('地址栏上方 2px 区域颜色:', sorted(colors or [], reverse=True)[:6])
px2 = ImageGrab.grab((r.left + 200, r.top + 70, r.left + 500, r.top + 72))
print('地址栏下方 2px 区域颜色:', sorted(px2.getcolors(1000) or [], reverse=True)[:6])
