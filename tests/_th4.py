import ctypes, time
from ctypes import wintypes
ctypes.WinDLL('shcore').SetProcessDpiAwareness(2)
u = ctypes.WinDLL('user32'); gdi = ctypes.WinDLL('gdi32')
u.FindWindowW.restype = wintypes.HWND
ME = u.FindWindowW(None, 'MediaEye 全网媒体智能监测')

def front():
    for _ in range(4):
        u.keybd_event(0x12, 0, 0, 0); u.keybd_event(0x12, 0, 2, 0); time.sleep(0.1)
        u.ShowWindow(ME, 3)  # SW_MAXIMIZE
        u.SetForegroundWindow(ME); time.sleep(0.4)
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
    print('pw saved', w, hh)

print('front:', front())
# 侧边栏逻辑宽 ~200。导航从 逻辑y≈108 起（品牌后），10 项到 ≈870
# 视觉探测：点 3 个候选 y，然后 PrintWindow 看哪页
for yy in (818, 840, 862):
    if u.GetForegroundWindow() != ME: front()
    click(int(120*2.5), int(yy*2.5))
pw(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_t4.png')
