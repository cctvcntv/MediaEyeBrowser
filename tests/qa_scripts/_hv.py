import ctypes, time
from ctypes import wintypes
from PIL import ImageGrab
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
u.ShowWindow(hwnd, 5); u.SetForegroundWindow(hwnd); time.sleep(1.0)
u.SendMessageW(u.GetDlgItem(hwnd, 4100), 0x00F5, 0, 0)  # 开标签
time.sleep(1.5)
back = u.GetDlgItem(hwnd, 2001)
r = wintypes.RECT(); u.GetWindowRect(back, ctypes.byref(r))
cx, cy = (r.left + r.right)//2, (r.top + r.bottom)//2
def px(x, y): return ImageGrab.grab((x, y, x+1, y+1)).getpixel((0,0))
# 鼠标移开，采样未 hover
u.SetCursorPos(r.left + r.right - 300, r.top + 400)
time.sleep(0.8)
print('未hover 后退按钮:', px(cx, cy))
print('未hover 工具栏空白:', px(cx + 50, cy))
# 鼠标移到按钮，hover
u.SetCursorPos(cx, cy)
time.sleep(0.4)
mid = px(cx, cy)  # 动画中间帧（~0.4s 应该在渐变中或已完成）
time.sleep(1.2)
done = px(cx, cy)  # hover 完成
print('hover中(0.4s) 按钮:', mid)
print('hover完成 按钮:', done)
# 截图 tooltip 区域
img = ImageGrab.grab((cx-10, cy+30, cx+220, cy+85))
img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_hover.png')
print('done')
