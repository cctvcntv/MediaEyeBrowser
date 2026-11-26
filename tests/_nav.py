import ctypes, time, sqlite3
from ctypes import wintypes
ctypes.WinDLL('shcore').SetProcessDpiAwareness(2)
u = ctypes.WinDLL('user32')
gdi = ctypes.WinDLL('gdi32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
u.GetDlgItem.restype = wintypes.HWND
ME = u.FindWindowW(None, 'MediaEye 全网媒体智能监测')
class INPUT(ctypes.Structure):
    class _II(ctypes.Union):
        class _MI(ctypes.Structure):
            _fields_ = [('dx', wintypes.DWORD), ('dy', wintypes.DWORD), ('mouseData', wintypes.DWORD),
                        ('dwFlags', wintypes.DWORD), ('time', wintypes.DWORD), ('dwExtraInfo', ctypes.POINTER(wintypes.ULONG))]
        _fields_ = [('mi', _MI)]
    _fields_ = [('type', wintypes.DWORD), ('ii', _II)]
def smouse(flags, x=None, y=None):
    inp = INPUT(); inp.type = 0
    inp.ii.mi.dwFlags = flags; inp.ii.mi.mouseData = 0; inp.ii.mi.time = 0; inp.ii.mi.dwExtraInfo = None
    if x is not None:
        inp.ii.mi.dx = int(x*65535/3840); inp.ii.mi.dy = int(y*65535/2300)
        inp.ii.mi.dwFlags |= 0x8000 | 0x0001
    u.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
def pw(path):
    r = wintypes.RECT(); u.GetWindowRect(ME, ctypes.byref(r))
    w, hh = r.right-r.left, r.bottom-r.top
    hdc = u.GetWindowDC(ME); mdc = gdi.CreateCompatibleDC(hdc)
    bmp = gdi.CreateCompatibleBitmap(hdc, w, hh); gdi.SelectObject(mdc, bmp)
    u.PrintWindow(ME, mdc, 2)
    class B(ctypes.Structure):
        _fields_=[('biSize',wintypes.DWORD),('biWidth',ctypes.c_long),('biHeight',ctypes.c_long),('biPlanes',wintypes.WORD),('biBitCount',wintypes.WORD),('biCompression',wintypes.DWORD),('biSizeImage',wintypes.DWORD),('biXPelsPerMeter',ctypes.c_long),('biYPelsPerMeter',ctypes.c_long),('biClrUsed',wintypes.DWORD),('biClrImportant',wintypes.DWORD)]
    bmi=B(); bmi.biSize=40; bmi.biWidth=w; bmi.biHeight=-hh; bmi.biPlanes=1; bmi.biBitCount=32
    buf=ctypes.create_string_buffer(w*hh*4)
    gdi.GetDIBits(mdc,bmp,0,hh,buf,ctypes.byref(bmi),0)
    from PIL import Image
    Image.frombuffer('RGBA',(w,hh),buf,'raw','BGRA',0,1).save(path)
    gdi.DeleteObject(bmp); gdi.DeleteDC(mdc); u.ReleaseDC(ME, hdc)
def front():
    for _ in range(4):
        u.keybd_event(0x12,0,0,0); u.keybd_event(0x12,0,2,0); time.sleep(0.1)
        u.SetForegroundWindow(ME); time.sleep(0.35)
        if u.GetForegroundWindow()==ME: return True
    return False

front()
# 用 Edit 控件直接导航：点 + → 新标签空白 → 地址栏控件 WM_SETTEXT + 回车键
plus = u.GetDlgItem(ME, 4100)
r = wintypes.RECT(); u.GetWindowRect(plus, ctypes.byref(r))
u.SetCursorPos((r.left+r.right)//2, (r.top+r.bottom)//2); time.sleep(0.1)
u.mouse_event(0x0002,0,0,0,0); time.sleep(0.04); u.mouse_event(0x0004,0,0,0,0)
time.sleep(1.5)
addr = u.GetDlgItem(ME, 2010)
print('addr hwnd:', bool(addr))
u.SetFocus(addr)
u.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, ctypes.c_void_p]
u.SendMessageW.restype = ctypes.c_longlong
u.SendMessageW(addr, 0x000C, 0, None)  # WM_SETTEXT 清空
url = 'file:///D:/AIbrower/MediaEyeBrowser/qa_dragtest.html'
buf = ctypes.create_unicode_buffer(url)
u.SendMessageW(addr, 0x000C, 0, ctypes.cast(buf, ctypes.c_void_p))  # WM_SETTEXT 设置
time.sleep(0.3)
u.keybd_event(0x0D,0,0,0); u.keybd_event(0x0D,0,2,0)  # Enter
time.sleep(3.5)
pw(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_d0.png')
print('navigated')
