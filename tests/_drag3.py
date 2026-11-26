import ctypes, time, sqlite3
from ctypes import wintypes
ctypes.WinDLL('shcore').SetProcessDpiAwareness(2)
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
ME = u.FindWindowW(None, 'MediaEye 全网媒体智能监测')

class INPUT(ctypes.Structure):
    class _II(ctypes.Union):
        class _MI(ctypes.Structure):
            _fields_ = [('dx', wintypes.DWORD), ('dy', wintypes.DWORD), ('mouseData', wintypes.DWORD),
                        ('dwFlags', wintypes.DWORD), ('time', wintypes.DWORD), ('dwExtraInfo', ctypes.POINTER(wintypes.ULONG))]
        _fields_ = [('mi', _MI)]
    _fields_ = [('type', wintypes.DWORD), ('ii', _II)]

def smouse(flags, x=None, y=None):
    inp = INPUT()
    inp.type = 0  # INPUT_MOUSE
    inp.ii.mi.dwFlags = flags
    inp.ii.mi.mouseData = 0
    inp.ii.mi.time = 0
    inp.ii.mi.dwExtraInfo = None
    if x is not None and y is not None:
        # 绝对归一化坐标 (0-65535)
        inp.ii.mi.dx = int(x * 65535 / 3840)
        inp.ii.mi.dy = int(y * 65535 / 2300)
        inp.ii.mi.dwFlags |= 0x8000 | 0x0001  # ABSOLUTE|MOVE
    u.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))

def front():
    for _ in range(4):
        u.keybd_event(0x12, 0, 0, 0); u.keybd_event(0x12, 0, 2, 0); time.sleep(0.1)
        u.SetForegroundWindow(ME); time.sleep(0.3)
        if u.GetForegroundWindow() == ME: return True
    return False

front()
db = sqlite3.connect('mediaeye.db')
before = db.execute('SELECT COUNT(*) FROM alerts').fetchone()[0]
db.close()
print('拖前总数:', before)

tx, ty = 3560, 1700
cands = [(150, 150), (260, 150), (150, 290), (700, 300), (500, 290)]
ok = False
for (sx, sy) in cands:
    smouse(0x8000 | 0x0001 | 0x0002, sx, sy)  # absolute+move+leftdown
    time.sleep(0.3)
    for i in range(1, 46):  # 真输入逐步移动（触发 drag）
        x = sx + int((tx - sx) * i / 45)
        y = sy + int((ty - sy) * i / 45)
        smouse(0x8000 | 0x0001, x, y)
        time.sleep(0.04)
    time.sleep(0.4)
    smouse(0x8000 | 0x0001 | 0x0004, tx, ty)  # leftup
    time.sleep(1.2)
    db = sqlite3.connect('mediaeye.db')
    n = db.execute('SELECT COUNT(*) FROM alerts').fetchone()[0]
    db.close()
    if n > before:
        print(f'候选 {(sx,sy)} 拖入成功! {before} -> {n}')
        ok = True
        break
    print(f'候选 {(sx,sy)} 无变化')
print('结果:', '成功' if ok else '失败')
