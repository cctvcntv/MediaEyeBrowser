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
class R(ctypes.Structure):
    _fields_ = [('l', ctypes.c_long), ('t', ctypes.c_long), ('r', ctypes.c_long), ('b', ctypes.c_long)]
def rect(h):
    r = R(); u.GetWindowRect(h, ctypes.byref(r)); return r
def q(sql, args=()):
    db = sqlite3.connect(DB); r = db.execute(sql, args).fetchall(); db.close(); return r
lv = None
for h in kids(hwnd):
    cid = u.GetDlgCtrlID(h)
    if cid == 6101: lv = h
    if cid == 5090: tog = h
vis = u.IsWindowVisible(lv)
print('情报流 ListView 可见:', vis)
if not vis:
    u.SendMessageW(tog, 0x00F5, 0, 0)  # ⚡ 展开右栏
    time.sleep(1.2)
    print('已点 ⚡ 展开，可见:', u.IsWindowVisible(lv))
r = rect(lv)
print('列表rect:', r.l, r.t, r.r, r.b)
u.SetForegroundWindow(hwnd); time.sleep(0.5)
# 行2 右键（行高24 → y 64 起第一行? 表头24 → 行1 24-48 行2 48-72）
y = r.t + 60
x = (r.l + r.r)//2
u.SetCursorPos(x, y); time.sleep(0.7)
u.mouse_event(8, 0, 0, 0, 0); time.sleep(0.08); u.mouse_event(16, 0, 0, 0, 0)
time.sleep(1.4)
from PIL import ImageGrab
img = ImageGrab.grab((x - 250, y - 10, x + 200, y + 240))
img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_menu3.png')
print('菜单截图已存')
# 键盘选择：项1 添加预警 → Down×2 到 标题加入过滤（项3；灰项2 可能被跳）
for _ in range(2):
    u.keybd_event(0x28, 0, 0, 0); time.sleep(0.15); u.keybd_event(0x28, 0, 2, 0); time.sleep(0.15)
u.keybd_event(0x0D, 0, 0, 0); time.sleep(0.15); u.keybd_event(0x0D, 0, 2, 0)
time.sleep(2.0)
kw = q('SELECT word FROM keywords WHERE type="filter" ORDER BY id DESC LIMIT 2')
print('过滤词库最新:', [k[0][:40] for k in kw])
print('应用存活:', bool(u.IsWindow(hwnd)))
