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
# 开B站
for h in kids(hwnd):
    t = gettxt(h)
    if 'B站' in t and 5000 <= u.GetDlgCtrlID(h) < 5100:
        u.SendMessageW(h, 0x00F5, 0, 0); print('开B站'); break
time.sleep(13)
n0 = q('SELECT COUNT(*) FROM posts WHERE time >= ?', ('2026-09-03 19:50',))[0][0]
print('新采集(19:50后):', n0, '条')
lv = None
for h in kids(hwnd):
    if u.GetDlgCtrlID(h) == 6101: lv = h; break
print('情报流 ListView:', bool(lv))
# 找一个带 url 的行悬停（新数据 url 多数空—— 找 DB 有链接的新条目行号不匹配流列表 —— 直接悬停首行（tooltip 显示"正文段落，无独立链接"或 url）
r = rect(lv)
u.SetForegroundWindow(hwnd); time.sleep(0.4)
u.SetCursorPos((r.l + r.r)//2, r.t + 40)
time.sleep(2.2)
# 枚举 ListView 的所有后代找 tooltips_class32 子窗口
tip_txt = []
def walk(h):
    for c in kids(h):
        cls = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(c, cls, 64)
        if 'tooltips_class32' in cls.value:
            b = ctypes.create_unicode_buffer(512)
            u.SendMessageW(c, 0x040B, 512, b)  # TTM_GETTEXT
            if b.value: tip_txt.append(b.value)
        walk(c)
walk(lv)
if not tip_txt:
    # 也查顶层
    def cb(h, l):
        cls = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(h, cls, 64)
        if 'tooltips_class32' in cls.value:
            b = ctypes.create_unicode_buffer(512)
            u.SendMessageW(h, 0x040B, 512, b)
            if b.value: tip_txt.append(b.value)
        return True
    u.EnumWindows(EnumProc(cb), 0)
print('悬停 tooltip:', tip_txt[:1] if tip_txt else '未捕获')
u.SetCursorPos(200, 700); time.sleep(0.5)
# 右键第一行 → 截屏确认菜单
x, y = (r.l + r.r)//2, r.t + 42
u.SetCursorPos(x, y); time.sleep(0.6)
u.mouse_event(8, 0, 0, 0, 0); time.sleep(0.08); u.mouse_event(16, 0, 0, 0, 0)
time.sleep(1.2)
from PIL import ImageGrab
img = ImageGrab.grab((x-260, y-30, x+330, y+190))
img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_rclick_menu.png')
print('右键菜单截图已存 qa_rclick_menu.png（人工核对）')
# 键盘选第 3 项 标题加入过滤
u.keybd_event(0x28, 0, 0, 0); time.sleep(0.15); u.keybd_event(0x28, 0, 2, 0)
u.keybd_event(0x28, 0, 0, 0); time.sleep(0.15); u.keybd_event(0x28, 0, 2, 0)
u.keybd_event(0x0D, 0, 0, 0); time.sleep(0.15); u.keybd_event(0x0D, 0, 2, 0)
time.sleep(1.6)
kw = q('SELECT word FROM keywords WHERE type="filter" ORDER BY id DESC LIMIT 3')
print('过滤词库最新3条:', [k[0][:36] for k in kw])
print('应用存活:', bool(u.IsWindow(hwnd)))
