import ctypes, time, sqlite3
from ctypes import wintypes
from PIL import ImageGrab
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
    b = ctypes.create_unicode_buffer(128)
    u.GetWindowTextW(h, b, 128)
    return b.value
DB = r'D:\AIbrower\MediaEyeBrowser\mediaeye.db'
def q(sql, args=()):
    db = sqlite3.connect(DB); r = db.execute(sql, args).fetchall(); db.close(); return r
# 打开 B站 → 滚动加载 → 新条目带链接率
for h in kids(hwnd):
    t = gettxt(h)
    if 'B站' in t and 5000 <= u.GetDlgCtrlID(h) < 5100:
        u.SendMessageW(h, 0x00F5, 0, 0); print('开B站'); break
time.sleep(15)
# 模拟滚动几次触发新内容（真实滚轮）
class R(ctypes.Structure):
    _fields_ = [('l', ctypes.c_long), ('t', ctypes.c_long), ('r', ctypes.c_long), ('b', ctypes.c_long)]
wr = R(); u.GetWindowRect(hwnd, ctypes.byref(wr))
u.SetForegroundWindow(hwnd)
for _ in range(6):
    u.SetCursorPos(wr.l + 500, wr.t + 400)
    time.sleep(0.3)
    u.mouse_event(0x0800, 0, 0, -600, 0)  # 滚轮下
    time.sleep(2.2)
time.sleep(6)
rows = q('SELECT title,url FROM posts WHERE time >= ? ORDER BY id DESC LIMIT 80', ('2026-09-03 20:0',))
total = len(rows)
withurl = sum(1 for t, uu in rows if uu)
print('本轮新采集 %d 条 | 带链接 %d 条 (%.0f%%) | 无链接 %d 条' % (total, withurl, 100*withurl/max(total,1), total-withurl))
# 无链接样例（是否都是短正文/时间类）
nolink = [(t[:30], uu) for t, uu in rows if not uu][:5]
print('无链接样例:', nolink)
# 重复链接检查（同链接是否对应同内容块 —— 允许同卡片标题+正文同链）
from collections import Counter
cc = Counter(uu for t, uu in rows if uu)
dup = {k: v for k, v in cc.items() if v > 3}
print('链接重复>3条的组数:', len(dup), '(同卡片多段共享属正常)')
# 工作台截图（新导航栏目）
u.SendMessageW(hwnd, 0x00F5, 0, 0) if False else None
# 切工作台看导航
for h in kids(hwnd):
    t = gettxt(h)
    if '工作台' in t and 5000 <= u.GetDlgCtrlID(h) < 5100:
        u.SendMessageW(h, 0x00F5, 0, 0); break
time.sleep(2.5)
img = ImageGrab.grab((0, 0, 1440, 920))
img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_work_nav.png')
print('工作台截图已存')
