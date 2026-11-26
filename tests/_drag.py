import ctypes, time, sqlite3
from ctypes import wintypes
ctypes.WinDLL('shcore').SetProcessDpiAwareness(2)
u = ctypes.WinDLL('user32'); gdi = ctypes.WinDLL('gdi32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
u.GetDlgItem.restype = wintypes.HWND
ME = u.FindWindowW(None, 'MediaEye 全网媒体智能监测')

def front():
    for _ in range(4):
        u.keybd_event(0x12, 0, 0, 0); u.keybd_event(0x12, 0, 2, 0); time.sleep(0.1)
        u.ShowWindow(ME, 3); u.SetForegroundWindow(ME); time.sleep(0.35)
        if u.GetForegroundWindow() == ME: return True
    return False

def click(cx, cy):
    u.SetCursorPos(cx, cy); time.sleep(0.15)
    u.mouse_event(0x0002,0,0,0,0); time.sleep(0.05)
    u.mouse_event(0x0004,0,0,0,0); time.sleep(0.5)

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

front()
# 记录拖拽前最后一条预警
db = sqlite3.connect('mediaeye.db')
before = db.execute('SELECT COUNT(*) FROM alerts').fetchone()[0]
db.close()
print('拖前预警数:', before)
# 打开百度热搜收藏（找文字含"百度"的收藏按钮）
target = None
for i in range(5000, 5015):
    b = u.GetDlgItem(ME, i)
    if not b: continue
    n = ctypes.create_unicode_buffer(128)
    u.GetWindowTextW(b, n, 128)
    if '百度' in n.value: target = (i, n.value); break
if not target:
    print('未找到百度按钮'); raise SystemExit
print('打开:', target)
b = u.GetDlgItem(ME, target[0])
r = wintypes.RECT(); u.GetWindowRect(b, ctypes.byref(r))
click((r.left+r.right)//2, (r.top+r.bottom)//2)
time.sleep(7)  # 页面加载
# 展开右栏
mg = u.GetDlgItem(ME, 5090)
r = wintypes.RECT(); u.GetWindowRect(mg, ctypes.byref(r))
click((r.left+r.right)//2, (r.top+r.bottom)//2)
time.sleep(1.5)
pw(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_drag1.png')
print('saved qa_drag1')
