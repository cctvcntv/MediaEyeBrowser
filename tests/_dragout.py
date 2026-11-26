import ctypes, time, sqlite3
from ctypes import wintypes
ctypes.WinDLL('shcore').SetProcessDpiAwareness(2)
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
u.GetDlgItem.restype = wintypes.HWND
h = u.FindWindowW(None, 'MediaEye 全网媒体智能监测')
u.ShowWindow(h, 5); u.SetForegroundWindow(h); u.BringWindowToTop(h)
time.sleep(0.8)
SCALE = 2.5

db = sqlite3.connect('D:/AIbrower/MediaEyeBrowser/mediaeye.db')
before = db.execute("SELECT id,parent_id FROM bookmarks WHERE name='DeepSeek'").fetchone()
print('拖出前 DeepSeek:', before)
db.close()

# 点击 AI研究(5000) 弹出面板
b = u.GetDlgItem(h, 5000)
r = wintypes.RECT(); u.GetWindowRect(b, ctypes.byref(r))
b_left, b_right, b_top, b_bot = r.left, r.right, r.top, r.bottom
cx, cy = (r.left+r.right)//2, (r.top+r.bottom)//2
u.SetCursorPos(cx, cy); time.sleep(0.2)
u.mouse_event(0x0002,0,0,0,0); time.sleep(0.05)
u.mouse_event(0x0004,0,0,0,0)
time.sleep(0.8)

# 面板逻辑位置：left=按钮left(逻辑), top=按钮bottom(逻辑)+2
l_left = b_left/SCALE
l_top = b_bot/SCALE + 2
# DeepSeek 第一行中心逻辑 y = top + 6(pad) + 18(行半)  （无返回行，初始层）
row_cy_log = l_top + 6 + 18
row_cx_log = l_left + 170
px, py = int(row_cx_log*SCALE), int(row_cy_log*SCALE)
print(f'面板第一行(DeepSeek)物理: {px},{py}')

# 按住并向上拖到收藏栏（y≈215 物理）
u.SetCursorPos(px, py); time.sleep(0.25)
u.mouse_event(0x0002,0,0,0,0); time.sleep(0.15)
steps = 8
tx, ty = int(row_cx_log*SCALE), 215
for i in range(1, steps+1):
    u.SetCursorPos(int(px+(tx-px)*i/steps), int(py+(ty-py)*i/steps)); time.sleep(0.05)
time.sleep(0.2)
u.mouse_event(0x0004,0,0,0,0)
time.sleep(0.8)

db = sqlite3.connect('D:/AIbrower/MediaEyeBrowser/mediaeye.db')
after = db.execute("SELECT id,parent_id,sort FROM bookmarks WHERE name='DeepSeek'").fetchone()
print('拖出后 DeepSeek:', after)
kids = db.execute("SELECT name FROM bookmarks WHERE parent_id=28").fetchall()
print('AI研究 剩余子项:', [k[0] for k in kids])
db.close()
