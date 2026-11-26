import ctypes, time, sqlite3
from ctypes import wintypes
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
def kids(h):
    out = []
    u.EnumChildWindows(h, EnumProc(lambda hh, l: (out.append(hh), True)[1]), 0)
    return out
def gettxt(h):
    b = ctypes.create_unicode_buffer(64)
    u.GetWindowTextW(h, b, 64)
    return b.value
DB = r'D:\AIbrower\MediaEyeBrowser\mediaeye.db'
def cnt():
    db = sqlite3.connect(DB); n = db.execute('SELECT COUNT(*) FROM alerts').fetchone()[0]; db.close(); return n
# 开头条（军事/时政新闻多 → 敏感词 军/政 命中率高）
for h in kids(hwnd):
    t = gettxt(h)
    if '头条' in t and 5000 <= u.GetDlgCtrlID(h) < 5100:
        u.SendMessageW(h, 0x00F5, 0, 0); print('开头条'); break
time.sleep(20)
n1 = cnt(); print('20s 后 alerts:', n1)
time.sleep(30)
n2 = cnt(); print('再 30s 后 alerts:', n2, '| 新增', n2 - n1, '（第二轮同页应主要被排重拦截）')
# 检查新行有无 -图N 碎片
db = sqlite3.connect(DB)
fig = db.execute("SELECT COUNT(*) FROM alerts WHERE title LIKE '%-图%'").fetchone()[0]
print('残留 -图 碎片行:', fig)
db.close()
