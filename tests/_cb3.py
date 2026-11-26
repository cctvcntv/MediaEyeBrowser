import ctypes, time, sqlite3
from ctypes import wintypes
ctypes.WinDLL('shcore').SetProcessDpiAwareness(2)
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
u.GetDlgItem.restype = wintypes.HWND
h = u.FindWindowW(None, 'MediaEye 全网媒体智能监测')
u.ShowWindow(h, 5); u.SetForegroundWindow(h); u.BringWindowToTop(h)
time.sleep(0.7)

def click(cx, cy):
    u.SetCursorPos(cx, cy); time.sleep(0.15)
    u.mouse_event(0x0002,0,0,0,0); time.sleep(0.05)
    u.mouse_event(0x0004,0,0,0,0); time.sleep(0.5)

# 清理误加项
db = sqlite3.connect('D:/AIbrower/MediaEyeBrowser/mediaeye.db')
db.execute("DELETE FROM bookmarks WHERE id=37"); db.commit(); db.close()

# 当前 DeepSeek 标签应还开着 → 直接 ⭐ 打开弹窗
star = u.GetDlgItem(h, 2007)
sr = wintypes.RECT(); u.GetWindowRect(star, ctypes.byref(sr))
click((sr.left+sr.right)//2, (sr.top+sr.bottom)//2)
time.sleep(1.0)

import ctypes.wintypes as wt
dlg = None
def cb(w, lp):
    global dlg
    buf = ctypes.create_unicode_buffer(64)
    u.GetClassNameW(w, buf, 64)
    if buf.value == 'MEBmDlgClass':
        dlg = w; return False
    return True
u.EnumWindows(ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(cb), 0)
if not dlg:
    print('弹窗未找到'); raise SystemExit
dr = wintypes.RECT(); u.GetWindowRect(dlg, ctypes.byref(dr))
# 点下拉展开
cx = dr.left + int((84 + 152)*2.5)
combo_bot = dr.top + int(60 + (97+25)*2.5)
click(cx, combo_bot - 20)
time.sleep(0.8)
# 第二项 AI研究 中心：combo 底 + 30px（第二行中心，行高50px/2.5x=20逻辑）
click(cx, combo_bot + 30)
time.sleep(0.6)
# 确定
okx = dr.left + int(234*2.5); oky = dr.top + int(60 + 163*2.5)
click(okx, oky)
time.sleep(1.2)

db = sqlite3.connect('D:/AIbrower/MediaEyeBrowser/mediaeye.db')
row = db.execute("SELECT id,name,parent_id,is_folder,sort FROM bookmarks WHERE name LIKE '%DeepSeek%' ORDER BY id DESC LIMIT 1").fetchone()
print('DB 最新 DeepSeek 收藏:', row)
db.close()
