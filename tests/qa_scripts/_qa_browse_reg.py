import ctypes, time, sqlite3
u = ctypes.WinDLL('user32')
from ctypes import wintypes
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
kids = []
u.EnumChildWindows(hwnd, EnumProc(lambda h, l: (kids.append(h), True)[1]), 0)
def gettxt(h):
    b = ctypes.create_unicode_buffer(128)
    u.GetWindowTextW(h, b, 128)
    return b.value
def url():
    for h in kids:
        if u.GetDlgCtrlID(h) == 2010:
            b = ctypes.create_unicode_buffer(512)
            u.SendMessageW(h, 0x000D, 512, b)
            return b.value
    return ''
DB = r'D:\AIbrower\MediaEyeBrowser\mediaeye.db'
def cnt():
    db = sqlite3.connect(DB); n = db.execute('SELECT COUNT(*) FROM posts').fetchone()[0]; db.close(); return n
# 确保 B站标签激活（现有标签或新开）
if 'bilibili.com' not in url():
    for h in kids:
        t = gettxt(h)
        if 'B站' in t and 5000 <= u.GetDlgCtrlID(h) < 5100:
            u.SendMessageW(h, 0x00F5, 0, 0); break
    time.sleep(10)
print('当前页:', url()[:50], '| posts:', cnt())
# 点 ▶ 自动浏览（6001）
for h in kids:
    if u.GetDlgCtrlID(h) == 6001:
        u.SendMessageW(h, 0x00F5, 0, 0)
        print('▶ 已点击'); break
n0 = cnt()
t_end = time.time() + 75
snaps = []
while time.time() < t_end:
    time.sleep(10)
    snaps.append((cnt(), url()[:44]))
for i, (n, uu) in enumerate(snaps):
    print('%ds posts +%d | %s' % ((i+1)*10, n - n0, uu))
diff_url = len(set(u for _, uu in snaps for u in [uu])) > 1
print('动作变化(点读/回顶等):', 'URL 有变化 ✓' if diff_url else '仅滚动（未遇点读属正常随机）')
# 停止
for h in kids:
    if u.GetDlgCtrlID(h) == 6002:
        u.SendMessageW(h, 0x00F5, 0, 0); print('■ 已停止'); break
time.sleep(1)
print('应用存活:', bool(u.IsWindow(hwnd)))
