import ctypes, time
from ctypes import wintypes
from PIL import ImageGrab
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
u.ShowWindow(hwnd, 5); u.SetForegroundWindow(hwnd); time.sleep(1.0)
# 打开一个标签，显示标签栏 + 地址栏
u.SendMessageW(u.GetDlgItem(hwnd, 4100), 0x00F5, 0, 0)  # ＋
time.sleep(1.5)
u.SendMessageW(u.GetDlgItem(hwnd, 4100), 0x00F5, 0, 0)  # 再来一个，制造多标签
time.sleep(1.5)
r = wintypes.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r))
img = ImageGrab.grab((r.left, r.top, r.right, r.top + 110))
img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_chrome.png')
print('已存 qa_chrome.png')
