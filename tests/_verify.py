import ctypes, time
from ctypes import wintypes
ctypes.WinDLL('shcore').SetProcessDpiAwareness(2)
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
u.GetDlgItem.restype = wintypes.HWND
u.GetWindowTextLengthW.restype = ctypes.c_int
h = u.FindWindowW(None, 'MediaEye 全网媒体智能监测')
u.ShowWindow(h, 5); u.SetForegroundWindow(h); u.BringWindowToTop(h)
time.sleep(0.8)

def btn_center_with(cid_range, key):
    for i in cid_range:
        b = u.GetDlgItem(h, i)
        if b:
            n = u.GetWindowTextLengthW(b)
            buf = ctypes.create_unicode_buffer(n+1)
            u.GetWindowTextW(b, buf, n+1)
            if key in buf.value:
                r = wintypes.RECT(); u.GetWindowRect(b, ctypes.byref(r))
                return (r.left+r.right)//2, (r.top+r.bottom)//2, buf.value
    return None

def click(cx, cy):
    u.SetCursorPos(cx, cy); time.sleep(0.15)
    u.mouse_event(0x0002,0,0,0,0); time.sleep(0.05)
    u.mouse_event(0x0004,0,0,0,0)

# 打开 中国军网 收藏
r = btn_center_with(range(5000, 5110), '军网')
print('军网按钮:', r)
if r:
    click(r[0], r[1])
    time.sleep(4)
# 打开情报流面板
mg = u.GetDlgItem(h, 5090)
if mg:
    rr = wintypes.RECT(); u.GetWindowRect(mg, ctypes.byref(rr))
    click((rr.left+rr.right)//2, (rr.top+rr.bottom)//2)
    print('已点情报流开关')
# 等采集周期
time.sleep(10)
from PIL import ImageGrab
img = ImageGrab.grab()
img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_stream.png')
print('saved')
