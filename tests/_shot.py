import ctypes, time
from ctypes import wintypes
ctypes.WinDLL('shcore').SetProcessDpiAwareness(2)
u = ctypes.WinDLL('user32'); gdi = ctypes.WinDLL('gdi32')
u.FindWindowW.restype = wintypes.HWND
ME = u.FindWindowW(None, 'MediaEye 全网媒体智能监测')

def front():
    for _ in range(4):
        u.keybd_event(0x12, 0, 0, 0); u.keybd_event(0x12, 0, 2, 0); time.sleep(0.1)
        u.ShowWindow(ME, 3); u.SetForegroundWindow(ME); time.sleep(0.35)
        if u.GetForegroundWindow() == ME: return True
    return False

def click(cx, cy):
    u.SetCursorPos(cx, cy); time.sleep(0.12)
    u.mouse_event(0x0002,0,0,0,0); time.sleep(0.04)
    u.mouse_event(0x0004,0,0,0,0); time.sleep(1.0)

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
    print('pw', path)

if not front(): raise SystemExit
time.sleep(3)  # 等 bm_icons 返回
pw(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_home.png')
