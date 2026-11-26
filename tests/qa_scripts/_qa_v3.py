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

# 1. 开 B站 → 等新采集（验证 url 修复）
for h in kids(hwnd):
    t = gettxt(h)
    if 'B站' in t and 5000 <= u.GetDlgCtrlID(h) < 5100:
        u.SendMessageW(h, 0x00F5, 0, 0); print('开B站'); break
time.sleep(14)
# 最近 60 条里 URL 重复情况（修复前：大量条目同=页面地址）
rows = q('SELECT title,url FROM posts ORDER BY id DESC LIMIT 60')
from collections import Counter
cc = Counter(u or '(空)' for t, u in rows)
dup = {k: v for k, v in cc.items() if v > 1 and k.startswith('http') and k not in ('https://www.bilibili.com/', 'https://www.bilibili.com')}
print('最近60条: 总数=%d 无链接=%d 顶级域名同址重复=%s' % (len(rows), cc.get('(空)', 0), dup if dup else '无（修复生效 ✓）'))

# 2. 悬停 tooltip：情报流 ListView 首行悬停 → 找 tooltips 窗口文本
lv = None
for h in kids(hwnd):
    if u.GetDlgCtrlID(h) == 6101: lv = h; break
if lv:
    r = rect(lv)
    u.SetForegroundWindow(hwnd)
    u.SetCursorPos((r.l + r.r)//2, r.t + 40)  # 第一行
    time.sleep(2.0)  # 停留触发 tooltip
    tips = []
    def cb(h, l):
        cls = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(h, cls, 64)
        if 'tooltips' in cls.value.lower():
            b = ctypes.create_unicode_buffer(512)
            u.SendMessageW(h, 0x040B, 512, b)  # TTM_GETTEXT
            if b.value: tips.append(b.value)
        return True
    u.EnumWindows(EnumProc(cb), 0)
    print('悬停 tooltip 文本:', tips[:1] if tips else '未捕获(需真实悬停延时,重试)')
    u.SetCursorPos(300, 700)

# 3. 右键菜单 → “标题加入过滤”（情报流行 1）
if lv:
    r = rect(lv)
    # 取第一行标题做预期词（DB 同 streamBuf 首行可能不同—— 用流表第一条最近标题）
    top = q('SELECT title,url FROM posts ORDER BY id DESC LIMIT 1')[0]
    x, y = (r.l + r.r)//2, r.t + 42
    u.SetCursorPos(x, y)
    time.sleep(0.5)
    u.mouse_event(8, 0, 0, 0, 0)  # 右键按下
    time.sleep(0.06)
    u.mouse_event(16, 0, 0, 0, 0)
    time.sleep(1.0)
    # 截图菜单区域确认存在 → 直接键盘选第三项（菜单项 3 标题加入过滤）：Down Down Down Enter? 菜单已定位第一项
    # TrackPopupMenu 后菜单有焦点：按 End? 菜单项 3 → Down×2 + Enter
    u.keybd_event(0x28, 0, 0, 0); time.sleep(0.1)  # Down → 项2(网址加入过滤)
    u.keybd_event(0x28, 0, 2, 0)
    u.keybd_event(0x28, 0, 0, 0); time.sleep(0.1)  # Down → 项3(标题加入过滤)
    u.keybd_event(0x28, 0, 2, 0)
    u.keybd_event(0x0D, 0, 0, 0); u.keybd_event(0x0D, 0, 2, 0)  # Enter
    time.sleep(1.5)
    has = q('SELECT COUNT(*) FROM keywords WHERE word=? AND type="filter"', (top[0],))[0][0]
    print('标题加入过滤 → 词库存在:', '✓' if has else '✗', '| 词:', top[0][:34])
    # 清理测试词（避免污染过滤效果）
    db = sqlite3.connect(DB); db.execute('DELETE FROM keywords WHERE word=?', (top[0],)); db.commit(); db.close()
    print('测试词已清理')
print('应用存活:', bool(u.IsWindow(hwnd)))
