import ctypes, time, sqlite3
from ctypes import wintypes
ctypes.WinDLL('shcore').SetProcessDpiAwareness(2)
u = ctypes.WinDLL('user32'); gdi = ctypes.WinDLL('gdi32')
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
        u.ShowWindow(ME,3); u.SetForegroundWindow(ME); time.sleep(0.35)
        if u.GetForegroundWindow()==ME: return True
    return False
def set_clip(text):
    k32 = ctypes.WinDLL('kernel32')
    k32.GlobalAlloc.restype = wintypes.HGLOBAL
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    u.OpenClipboard(0); u.EmptyClipboard()
    data = ctypes.create_unicode_buffer(text)
    h = k32.GlobalAlloc(0x0042, len(text)*2+2)
    p = k32.GlobalLock(h)
    ctypes.memmove(p, data, (len(text)+1)*2)
    k32.GlobalUnlock(h)
    u.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HGLOBAL]
    u.SetClipboardData(13, h)
    u.CloseClipboard()
def keys(*vks):
    for v in vks:
        u.keybd_event(v,0,0,0); u.keybd_event(v,0,2,0)
    time.sleep(0.1)
def click(cx, cy):
    u.SetCursorPos(cx, cy); time.sleep(0.15)
    u.mouse_event(0x0002,0,0,0,0); time.sleep(0.05); u.mouse_event(0x0004,0,0,0,0); time.sleep(0.5)

front()
plus = u.GetDlgItem(ME, 4100)
r = wintypes.RECT(); u.GetWindowRect(plus, ctypes.byref(r))
click((r.left+r.right)//2, (r.top+r.bottom)//2)
time.sleep(1.2)
click(1250, 145)
keys(0x11, 0x41)
set_clip('file:///D:/AIbrower/MediaEyeBrowser/qa_dragtest.html')
keys(0x11, 0x56); keys(0x0D)
time.sleep(3.5)
# 展开右栏
mg = u.GetDlgItem(ME, 5090)
r = wintypes.RECT(); u.GetWindowRect(mg, ctypes.byref(r))
click((r.left+r.right)//2, (r.top+r.bottom)//2)
time.sleep(1.2)
pw(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_d0.png')  # 页面确认

db = sqlite3.connect('mediaeye.db')
db.execute("DELETE FROM alerts WHERE url LIKE '%dragtest123%'")
db.commit(); db.close()

# 拖链接
sx, sy, tx, ty = 1275, 652, 3560, 1700
smouse(0x8000|0x0001|0x0002, sx, sy)
time.sleep(0.4)
for i in range(1, 13):  # 先移一小段
    smouse(0x8000|0x0001, sx+int(600*i/12), sy+int(200*i/12))
    time.sleep(0.05)
time.sleep(0.3)
pw(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_d1.png')  # 拖影检查
for i in range(13, 46):
    smouse(0x8000|0x0001, sx+int((tx-sx)*i/45), sy+int((ty-sy)*i/45))
    time.sleep(0.03)
time.sleep(0.4)
smouse(0x8000|0x0001|0x0004, tx, ty)
time.sleep(1.5)
db = sqlite3.connect('mediaeye.db')
rows = db.execute("SELECT id,title,url FROM alerts WHERE url LIKE '%dragtest123%' ORDER BY id DESC LIMIT 2").fetchall()
print('结果:', rows)
db.close()
