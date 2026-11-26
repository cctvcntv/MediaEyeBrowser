import ctypes, time
from ctypes import wintypes
from PIL import Image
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
    u.mouse_event(0x0004,0,0,0,0); time.sleep(1.2)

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
    Image.frombuffer('RGBA',(w,hh),buf,'raw','BGRA',0,1).save(path)
    gdi.DeleteObject(bmp); gdi.DeleteDC(mdc); u.ReleaseDC(ME, hdc)

pw(r'D:\AIbrower\MediaEyeBrowser\tests\reports\_scan.png')
im = Image.open(r'D:\AIbrower\MediaEyeBrowser\tests\reports\_scan.png').convert('RGB')
w, hh = im.size
# 找樱粉雾 sw 主色 #f4e7ec (244,231,236)：横向扫 y 250-450 物理找横向密集簇
target = (244,231,236)
px = im.load()
best = None
for y in range(int(200*2.5), int(900*2.5), 3):
    run = 0
    for x in range(int(400*2.5), w-10, 2):
        p = px[x, y]
        if abs(p[0]-target[0])<=5 and abs(p[1]-target[1])<=5 and abs(p[2]-target[2])<=5:
            run += 1
            if run == 12:  # 连续 24px ≈ 色块宽(50px 逻辑需 ~125px 物理? 20px*2.5=50) 保守 24px
                best = (x - run*2, y); break
        else: run = 0
    if best: break
print('色块定位:', best)
if best:
    # 卡中心 ≈ 色块左侧 + 色块组中心（3 sw 宽 ~200px 物理? 3*50+gap ≈ 170）上移 20
    card_x = best[0] + 90
    card_y = best[1] - 15
    print('点卡片:', card_x, card_y)
    if u.GetForegroundWindow() != ME: front()
    click(card_x, card_y)
    time.sleep(0.5)
    pw(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_t5.png')
    print('saved qa_t5')
