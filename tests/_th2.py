import ctypes, time
from ctypes import wintypes
ctypes.WinDLL('shcore').SetProcessDpiAwareness(2)
u = ctypes.WinDLL('user32')
gdi = ctypes.WinDLL('gdi32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
ME = u.FindWindowW(None, 'MediaEye 全网媒体智能监测')
print('ME hwnd:', ME)

def pw_save(path):
    r = wintypes.RECT(); u.GetWindowRect(ME, ctypes.byref(r))
    w, hh = r.right-r.left, r.bottom-r.top
    hdc = u.GetWindowDC(ME)
    mdc = gdi.CreateCompatibleDC(hdc)
    bmp = gdi.CreateCompatibleBitmap(hdc, w, hh)
    gdi.SelectObject(mdc, bmp)
    u.PrintWindow(ME, mdc, 2)  # PW_RENDERFULLCONTENT
    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [('biSize',wintypes.DWORD),('biWidth',ctypes.c_long),('biHeight',ctypes.c_long),
                    ('biPlanes',wintypes.WORD),('biBitCount',wintypes.WORD),('biCompression',wintypes.DWORD),
                    ('biSizeImage',wintypes.DWORD),('biXPelsPerMeter',ctypes.c_long),('biYPelsPerMeter',ctypes.c_long),
                    ('biClrUsed',wintypes.DWORD),('biClrImportant',wintypes.DWORD)]
    bmi = BITMAPINFOHEADER(); bmi.biSize = 40; bmi.biWidth = w; bmi.biHeight = -hh
    bmi.biPlanes = 1; bmi.biBitCount = 32; bmi.biCompression = 0
    buf = ctypes.create_string_buffer(w*hh*4)
    gdi.GetDIBits(mdc, bmp, 0, hh, buf, ctypes.byref(bmi), 0)
    from PIL import Image
    img = Image.frombuffer('RGBA', (w,hh), buf, 'raw', 'BGRA', 0, 1)
    img.save(path)
    gdi.DeleteObject(bmp); gdi.DeleteDC(mdc); u.ReleaseDC(ME, hdc)
    return (r.left, r.top, w, hh)

def front():
    u.SetWindowPos(ME, -1, 0, 0, 0, 0, 0x0001|0x0002|0x0010)  # TOPMOST
    u.SetWindowPos(ME, -2, 0, 0, 0, 0, 0x0001|0x0002|0x0010)  # NOTOPMOST
    u.SetForegroundWindow(ME)
    time.sleep(0.6)
    return u.GetForegroundWindow() == ME

def click(cx, cy):
    u.SetCursorPos(cx, cy); time.sleep(0.12)
    u.mouse_event(0x0002,0,0,0,0); time.sleep(0.04)
    u.mouse_event(0x0004,0,0,0,0); time.sleep(0.9)

# 尝试点击"系统设置"（导航底部，多 y 探测避免漏）
print('前台:', front())
x0, y0, w, hh = pw_save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_t1.png')
print('窗口: x0=%d y0=%d w=%d h=%d (逻辑 %dx%d)' % (x0, y0, w, hh, w//2.5, hh//2.5))
# 导航最底项：窗口内逻辑 y ≈ 底部 40 之上引擎信息区上方。侧边导航从 ~110 到 h-70 逻辑
nav_y = y0 + int((hh/2.5 - 110)*2.5)
for yy in (nav_y-60, nav_y, nav_y+60):
    if u.GetForegroundWindow() != ME: front()
    click(x0 + int(150*2.5), yy)
    time.sleep(0.6)
pw_save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_t2.png')
print('nav_y 逻辑约:', hh/2.5 - 110)
