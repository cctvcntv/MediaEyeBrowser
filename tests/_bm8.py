import ctypes, time, os
from ctypes import wintypes
ctypes.WinDLL('shcore').SetProcessDpiAwareness(2)
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
u.GetDlgItem.restype = wintypes.HWND
h = u.FindWindowW(None, 'MediaEye 全网媒体智能监测')
u.ShowWindow(h, 5); u.SetForegroundWindow(h); u.BringWindowToTop(h)
time.sleep(0.7)

def click(cx, cy):
    u.SetCursorPos(cx, cy); time.sleep(0.15)
    u.mouse_event(0x0002,0,0,0,0); time.sleep(0.05)
    u.mouse_event(0x0004,0,0,0,0); time.sleep(0.4)

# 百度热搜 = id 8，按钮 id = 5000 + 排序位。先找到文字含"百度热搜"的收藏栏按钮
found = None
for i in range(5000, 5020):
    b = u.GetDlgItem(h, i)
    if not b: continue
    n = ctypes.create_unicode_buffer(128)
    u.GetWindowTextW(b, n, 128)
    if '百度热搜' in n.value:
        found = b; print(f'找到按钮 {i}: {n.value}'); break
if not found:
    print('未找到百度热搜按钮'); raise SystemExit
r = wintypes.RECT(); u.GetWindowRect(found, ctypes.byref(r))
print('打开前 bm_8.ico:', os.path.exists('icons/bm_8.ico'))
click((r.left+r.right)//2, (r.top+r.bottom)//2)
print('已打开, 等 GetFavicon(约5-8s)...')
for _ in range(10):
    time.sleep(2)
    if os.path.exists('icons/bm_8.ico'):
        print('bm_8.ico 已生成, 大小', os.path.getsize('icons/bm_8.ico'))
        break
else:
    print('10s 后仍未生成 bm_8.ico')
from PIL import ImageGrab
img = ImageGrab.grab(); img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_bm8.png')
print('saved')
