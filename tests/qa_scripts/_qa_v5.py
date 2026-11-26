import ctypes, time, sqlite3
from ctypes import wintypes
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
DB = r'D:\AIbrower\MediaEyeBrowser\mediaeye.db'
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
def kids(h):
    out = []
    u.EnumChildWindows(h, EnumProc(lambda hh, l: (out.append(hh), True)[1]), 0)
    return out
def gettxt(h):
    b = ctypes.create_unicode_buffer(128)
    u.GetWindowTextW(h, b, 128)
    return b.value
class R(ctypes.Structure):
    _fields_ = [('l', ctypes.c_long), ('t', ctypes.c_long), ('r', ctypes.c_long), ('b', ctypes.c_long)]
def rect(h):
    r = R(); u.GetWindowRect(h, ctypes.byref(r)); return r
def q(sql, args=()):
    db = sqlite3.connect(DB); r = db.execute(sql, args).fetchall(); db.close(); return r
def grab_tip():
    out = []
    def cb(h, l):
        b = ctypes.create_unicode_buffer(300)
        n = u.GetWindowTextW(h, b, 300)
        if n and ('网址' in b.value or '无链接' in b.value): out.append(b.value[:150])
        return True
    u.EnumWindows(EnumProc(cb), 0)
    return out
lv = None
for h in kids(hwnd):
    if u.GetDlgCtrlID(h) == 6101: lv = h; break
r = rect(lv)
u.SetForegroundWindow(hwnd); time.sleep(0.4)
# 逐行悬停找带链接的行（最多 6 行）
found_url = None
for i in range(6):
    y = r.t + 44 + i * 24
    u.SetCursorPos((r.l + r.r)//2, y)
    time.sleep(1.2)
    ts = grab_tip()
    if ts and '网址' in ts[0]:
        found_url = ts[0]
        break
print('带链接行提示:', found_url[:100] if found_url else '前6行均无链接(正常,正文段落为主)')
u.SetCursorPos(300, 500); time.sleep(0.5)
# 右键某行 → 键盘逐项走“标题加入过滤”
u.SetCursorPos((r.l + r.r)//2, r.t + 44)
time.sleep(0.6)
u.mouse_event(8, 0, 0, 0, 0); time.sleep(0.08); u.mouse_event(16, 0, 0, 0, 0)
time.sleep(1.0)
from PIL import ImageGrab
pt = (ctypes.wintypes.POINT and None) or None
class POINT(ctypes.Structure):
    _fields_ = [('x', ctypes.c_long), ('y', ctypes.c_long)]
p = POINT(); u.GetCursorPos(ctypes.byref(p))
img = ImageGrab.grab((p.x - 240, p.y - 20, p.x + 320, p.y + 230))
img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_menu_v2.png')
# 键盘: Down(2) 到项3 标题加入过滤 → Enter
for _ in range(2):
    u.keybd_event(0x28, 0, 0, 0); time.sleep(0.12); u.keybd_event(0x28, 0, 2, 0); time.sleep(0.12)
u.keybd_event(0x0D, 0, 0, 0); time.sleep(0.12); u.keybd_event(0x0D, 0, 2, 0)
time.sleep(1.8)
kw = q('SELECT word,type FROM keywords WHERE type="filter" ORDER BY id DESC LIMIT 2')
print('过滤词库最新:', [(k[0][:40], k[1]) for k in kw])
print('存活:', bool(u.IsWindow(hwnd)))
# 清理本轮测试加入的过滤词（保留原有词）
db = sqlite3.connect(DB)
old = [w[0] for w in db.execute("SELECT word FROM keywords WHERE type='filter'").fetchall()]
print('当前全部 filter 词数:', len(old))
db.close()
