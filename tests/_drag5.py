import ctypes, time, sqlite3
from ctypes import wintypes
ctypes.WinDLL('shcore').SetProcessDpiAwareness(2)
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
u.GetDlgItem.restype = wintypes.HWND
ME = u.FindWindowW(None, 'MediaEye 全网媒体智能监测')

def set_clip(text):
    k32 = ctypes.WinDLL('kernel32')
    k32.GlobalAlloc.restype = wintypes.HGLOBAL
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    u.OpenClipboard(0); u.EmptyClipboard()
    data = ctypes.create_unicode_buffer(text)
    h = k32.GlobalAlloc(0x0042, len(text)*2+2)  # GMEM_MOVEABLE
    p = k32.GlobalLock(h)
    ctypes.memmove(p, data, (len(text)+1)*2)
    k32.GlobalUnlock(h)
    u.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HGLOBAL]
    u.SetClipboardData(13, h)  # CF_UNICODETEXT
    u.CloseClipboard()

def keys(*vk):
    for v in vk:
        u.keybd_event(v,0,0,0); u.keybd_event(v,0,2,0)
    time.sleep(0.1)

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
        inp.ii.mi.dx = int(x * 65535 / 3840); inp.ii.mi.dy = int(y * 65535 / 2300)
        inp.ii.mi.dwFlags |= 0x8000 | 0x0001
    u.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))

def click(cx, cy):
    u.SetCursorPos(cx, cy); time.sleep(0.15)
    u.mouse_event(0x0002,0,0,0,0); time.sleep(0.05); u.mouse_event(0x0004,0,0,0,0); time.sleep(0.4)

def front():
    for _ in range(4):
        u.keybd_event(0x12,0,0,0); u.keybd_event(0x12,0,2,0); time.sleep(0.1)
        u.ShowWindow(ME,3); u.SetForegroundWindow(ME); time.sleep(0.35)
        if u.GetForegroundWindow()==ME: return True
    return False

front()
db = sqlite3.connect('mediaeye.db')
before = db.execute('SELECT COUNT(*) FROM alerts WHERE url LIKE "%dragtest123%"').fetchone()[0]
db.close()
print('拖前 dragtest 预警:', before)

# 1) 地址栏（逻辑 ~(500,58) → 物理(1250,145)）导航本地测试页
click(1250, 145)
keys(0x11, 0x41)  # Ctrl+A
set_clip('file:///D:/AIbrower/MediaEyeBrowser/qa_dragtest.html')
keys(0x11, 0x56)  # Ctrl+V
keys(0x0D)        # Enter
time.sleep(3.5)
print('已导航测试页')

# 2) 展开右栏
mg = u.GetDlgItem(ME, 5090)
r = wintypes.RECT(); u.GetWindowRect(mg, ctypes.byref(r))
click((r.left+r.right)//2, (r.top+r.bottom)//2)
time.sleep(1.5)

# 3) 拖链接（页面逻辑区：链接 top:80px 高150 → 逻辑(60+450, 106+80+75)=(510,261) 物理(1275,652)）
sx, sy = 1275, 652
tx, ty = 3560, 1700  # 右栏预警列表
smouse(0x8000 | 0x0001 | 0x0002, sx, sy)
time.sleep(0.4)
for i in range(1, 51):
    x = sx + int((tx - sx) * i / 50)
    y = sy + int((ty - sy) * i / 50)
    smouse(0x8000 | 0x0001, x, y)
    time.sleep(0.03)
time.sleep(0.5)
smouse(0x8000 | 0x0001 | 0x0004, tx, ty)
time.sleep(1.5)

db = sqlite3.connect('mediaeye.db')
n = db.execute('SELECT COUNT(*) FROM alerts WHERE url LIKE "%dragtest123%"').fetchone()[0]
row = db.execute('SELECT id,platform,title,url FROM alerts WHERE url LIKE "%dragtest123%" ORDER BY id DESC LIMIT 1').fetchone()
db.close()
print('拖后 dragtest 预警:', before, '->', n)
print('最新:', row)
