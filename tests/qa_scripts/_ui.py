import ctypes, time
from ctypes import wintypes
from PIL import ImageGrab
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
u.SetForegroundWindow(hwnd)
time.sleep(0.6)
# 打开一个网站标签，让顶部三栏 + 地址栏阴影可见
u.SendMessageW(u.GetDlgItem(hwnd, 4100), 0x00F5, 0, 0)  # 新建标签
time.sleep(1.5)
addr = u.GetDlgItem(hwnd, 2010)
u.SendMessageW(addr, 0x000C, 0, 'https://www.baidu.com')
u.SendMessageW(u.GetDlgItem(hwnd, 2006), 0x0111, 0, 0)  # GO
time.sleep(3.5)
img = ImageGrab.grab((u.GetSystemMetrics(0)//2-700, 0, u.GetSystemMetrics(0)//2+700, 130))
img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_ui_v2.png')
print('截图已存 qa_ui_v2.png, 窗口尺寸:', u.GetSystemMetrics(0), 'x', u.GetSystemMetrics(1))
