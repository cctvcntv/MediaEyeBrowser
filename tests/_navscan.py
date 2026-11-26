import ctypes, time
from ctypes import wintypes
ctypes.WinDLL('shcore').SetProcessDpiAwareness(2)
u = ctypes.WinDLL('user32'); gdi = ctypes.WinDLL('gdi32')
u.FindWindowW.restype = wintypes.HWND
ME = u.FindWindowW(None, 'MediaEye \u5168\u7f51\u5a92\u4f53\u667a\u80fd\u76d1\u6d4b')
def front():
    for _ in range(3):
        u.keybd_event(0x12,0,0,0); u.keybd_event(0x12,0,2,0); time.sleep(0.1)
        u.SetForegroundWindow(ME); time.sleep(0.25)
        if u.GetForegroundWindow()==ME: return True
    return False
def click(cx, cy):
    u.SetCursorPos(cx, cy); time.sleep(0.15)
    u.mouse_event(0x0002,0,0,0,0); time.sleep(0.05); u.mouse_event(0x0004,0,0,0,0); time.sleep(1.3)
def strip():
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
    img = Image.frombuffer('RGBA',(w,hh),buf,'raw','BGRA',0,1)
    return img.crop((1150, 90, 3300, 420))
ys = list(range(260, 1660, 110))  # 物理 y，覆盖 104..664 逻辑
crops = []
for i, y in enumerate(ys):
    front()
    click(330, y)
    crops.append(strip())
from PIL import Image
w = max(c.width for c in crops)
W, H = w, 330*len(crops)
grid = Image.new('RGB', (W, H), 'white')
for i, c in enumerate(crops):
    c = c.convert('RGB').resize((w, 330))
    grid.paste(c, (0, i*330))
grid.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_grid.png')
print('grid saved', ys)
