import ctypes, time, sqlite3
from ctypes import wintypes
ctypes.WinDLL('shcore').SetProcessDpiAwareness(2)
u = ctypes.WinDLL('user32')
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
def front():
    for _ in range(4):
        u.keybd_event(0x12,0,0,0); u.keybd_event(0x12,0,2,0); time.sleep(0.1)
        u.SetForegroundWindow(ME); time.sleep(0.35)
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
# 1) 点「+」新建空白标签 → 导航测试页（确保网页标签 active）
plus = u.GetDlgItem(ME, 4100)
if plus:
    r = wintypes.RECT(); u.GetWindowRect(plus, ctypes.byref(r))
    click((r.left+r.right)//2, (r.top+r.bottom)//2)
    time.sleep(1.2)
click(1250, 145)
keys(0x11, 0x41)
set_clip('file:///D:/AIbrower/MediaEyeBrowser/qa_dragtest.html')
keys(0x11, 0x56); keys(0x0D)
time.sleep(3.5)
# 2) 确保右栏展开
mg = u.GetDlgItem(ME, 5090)
r = wintypes.RECT(); u.GetWindowRect(mg, ctypes.byref(r))
click((r.left+r.right)//2, (r.top+r.bottom)//2)
time.sleep(1.2)
# 3) 清掉上次 dragtest 预警以便计数
db = sqlite3.connect('mediaeye.db')
db.execute("DELETE FROM alerts WHERE url LIKE '%dragtest123%' OR url LIKE '%999888777%' OR title LIKE '%拖拽测试页%'")
db.commit(); db.close()

def drag(sx, sy, tx, ty):
    smouse(0x8000|0x0001|0x0002, sx, sy)
    time.sleep(0.35)
    for i in range(1, 46):
        smouse(0x8000|0x0001, sx+int((tx-sx)*i/45), sy+int((ty-sy)*i/45))
        time.sleep(0.03)
    time.sleep(0.4)
    smouse(0x8000|0x0001|0x0004, tx, ty)
    time.sleep(1.5)

# 4) 拖链接（a#L 逻辑(60..960,106+80..236)中心(510, 106+155)=(510,261) → 物理(1275,652)）→ 预警列表(3560,1700)
drag(1275, 652, 3560, 1700)
db = sqlite3.connect('mediaeye.db')
rows = db.execute("SELECT id,platform,title,note,url FROM alerts WHERE url LIKE '%dragtest123%' ORDER BY id DESC LIMIT 2").fetchall()
print('拖链接结果:')
for rw in rows: print(' ', rw)
db.close()
