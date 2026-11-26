import ctypes, time
from ctypes import wintypes
from PIL import ImageGrab
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
u.ShowWindow(hwnd, 5)
u.SetForegroundWindow(hwnd)
time.sleep(1.0)
r = wintypes.RECT()
u.GetWindowRect(hwnd, ctypes.byref(r))
img = ImageGrab.grab((r.left, r.top, r.right, r.top + 120))
img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_now.png')
print('已存 qa_now.png, 窗口:', r.left, r.top, r.right, r.bottom)
