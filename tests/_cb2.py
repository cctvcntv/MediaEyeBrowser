import ctypes, time, sqlite3
from ctypes import wintypes
ctypes.WinDLL('shcore').SetProcessDpiAwareness(2)
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
h = u.FindWindowW(None, 'MediaEye 全网媒体智能监测')

def click(cx, cy):
    u.SetCursorPos(cx, cy); time.sleep(0.15)
    u.mouse_event(0x0002,0,0,0,0); time.sleep(0.05)
    u.mouse_event(0x0004,0,0,0,0); time.sleep(0.5)

# 弹窗 rect（延续上个脚本状态：弹窗已打开且下拉已展开）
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
    print('弹窗未找到（可能已关闭）'); raise SystemExit
dr = wintypes.RECT(); u.GetWindowRect(dlg, ctypes.byref(dr))
cx = dr.left + int((84 + 152)*2.5)  # 下拉中心
combo_bottom = dr.top + int(60 + 97*2.5 + 25*2.5)  # 客户97+25 底
item2_y = combo_bottom + int(20*2.5)  # 第2项 AI研究
print('点 AI研究 项:', cx, item2_y)
click(cx, item2_y)
time.sleep(0.5)

# 确定按钮（客户 190..278, 148..178 → 中心 234,163）
okx = dr.left + int(234*2.5)
oky = dr.top + int(60 + 163*2.5)
print('点确定:', okx, oky)
click(okx, oky)
time.sleep(1.2)

db = sqlite3.connect('D:/AIbrower/MediaEyeBrowser/mediaeye.db')
row = db.execute("SELECT id,name,parent_id,is_folder,sort FROM bookmarks WHERE name LIKE '%DeepSeek%' ORDER BY id DESC LIMIT 1").fetchone()
print('DB 最新 DeepSeek 收藏:', row)
db.close()
