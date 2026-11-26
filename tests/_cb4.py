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

# 清理误加项 37/38
db = sqlite3.connect('D:/AIbrower/MediaEyeBrowser/mediaeye.db')
db.execute("DELETE FROM bookmarks WHERE id IN (37,38)"); db.commit(); db.close()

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

combo = u.GetDlgItem(dlg, 205)
# 打印下拉当前项数
cnt = u.SendMessageW(combo, 0x0146, 0, 0)  # CB_GETCOUNT
cur = u.SendMessageW(combo, 0x0147, 0, 0)  # CB_GETCURSEL
print(f'下拉项数={cnt} 当前选中={cur}')
# 选中第 2 项（index 1 = AI研究，itemdata=28）
r = u.SendMessageW(combo, 0x014E, 1, 0)  # CB_SETCURSEL=1
print('CB_SETCURSEL(1) ->', r)
u.SendMessageW(combo, 0x0149, 0, 0)  # CB_GETITEMDATA(0) 无意义,占位
data = u.SendMessageW(combo, 0x0149, 1, 0)  # CB_GETITEMDATA index1
print('index1 itemdata =', data)
time.sleep(0.3)
# 点确定
okx = dr.left + int(234*2.5); oky = dr.top + int(60 + 163*2.5)
click(okx, oky)
time.sleep(1.2)

db = sqlite3.connect('D:/AIbrower/MediaEyeBrowser/mediaeye.db')
row = db.execute("SELECT id,name,parent_id,is_folder,sort FROM bookmarks WHERE name LIKE '%DeepSeek%' ORDER BY id DESC LIMIT 1").fetchone()
print('DB 最新 DeepSeek 收藏:', row)
db.close()
