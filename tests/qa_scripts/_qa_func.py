import ctypes, time, sqlite3
user32 = ctypes.windll.user32
P = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
DB = r'D:\AIbrower\MediaEyeBrowser\mediaeye.db'
hwnd = user32.FindWindowW('MediaEyeBrowserClass', None)
def enum_child():
    out = []
    user32.EnumChildWindows(hwnd, P(lambda h, l: (out.append(h), True)[1]), 0)
    return out
def gettxt(h):
    t = ctypes.create_unicode_buffer(128)
    user32.GetWindowTextW(h, t, 128)
    return t.value
def geturl():
    for h in enum_child():
        if user32.GetDlgCtrlID(h) == 2010:
            t = ctypes.create_unicode_buffer(1024)
            user32.SendMessageW(h, 0x000D, 1024, t)
            return t.value
    return ''
def tabs():
    return sum(1 for h in enum_child() if 3000 <= user32.GetDlgCtrlID(h) < 4000)
def q(sql, args=()):
    db = sqlite3.connect(DB); r = db.execute(sql, args).fetchall(); db.close(); return r

# ---- 0 词库状态 ----
kw = q('SELECT word,type FROM keywords')
print('词库现有:', kw[:8], '共', len(kw), '条')

# ---- 1 敏感词注入（若未存在）----
SW = 'AI全民制作人'
if not q('SELECT 1 FROM keywords WHERE word=?', (SW,)):
    db = sqlite3.connect(DB); db.execute("INSERT INTO keywords(word,type) VALUES(?,'sensitive')", (SW,)); db.commit(); db.close()
    print('已注入敏感词:', SW)
else:
    print('敏感词已存在:', SW)
al0 = q('SELECT COUNT(*) FROM alerts')[0][0]
n0 = q('SELECT COUNT(*) FROM posts')[0][0]
print('alerts 起点:', al0, 'posts 起点:', n0)

# ---- 2 开 B站 ----
for h in enum_child():
    t = gettxt(h)
    if 'B站' in t and user32.GetDlgCtrlID(h) >= 5000:
        user32.SendMessageW(h, 0x00F5, 0, 0); print('已点 B站'); break
time.sleep(12)

n1 = q('SELECT COUNT(*) FROM posts')[0][0]
al1 = q('SELECT COUNT(*) FROM alerts')[0][0]
print('12s 后 posts: %+d, alerts: %+d' % (n1-n0, al1-al0))
new_al = q('SELECT platform,title,url FROM alerts WHERE note LIKE ? ORDER BY id DESC LIMIT 3', ('%敏感词命中%',))
print('新预警样例:', [(a[0], a[1][:34], (a[2] or '')[:60]) for a in new_al[:2]])

# ---- 3 数据质量抽查（最近 30 条）----
rows = q('SELECT title,url FROM posts ORDER BY id DESC LIMIT 30')
no_url = sum(1 for t, u in rows if not u)
empty_t = sum(1 for t, u in rows if not t or len(t) < 2)
dup = q('SELECT COUNT(*)-COUNT(DISTINCT hash) FROM posts')[0][0]
print('最近30条: 无链接=%d 空标题=%d | 全库 hash 重复=%d' % (no_url, empty_t, dup))
ln = [len(t) for t, u in rows]
print('标题长度 最小=%d 最大=%d' % (min(ln), max(ln)))
# 平台分布
for p, c in q('SELECT platform,COUNT(*) FROM posts GROUP BY platform ORDER BY 2 DESC LIMIT 5'):
    print('  平台', p, c)

# ---- 4 单击情报流第一行 → 新标签 ----
def find_lv():
    for h in enum_child():
        if user32.GetDlgCtrlID(h) == 6101: return h
    return None
lv = find_lv()
tabs0 = tabs()
if lv:
    class R(ctypes.Structure):
        _fields_ = [('l', ctypes.c_long), ('t', ctypes.c_long), ('r', ctypes.c_long), ('b', ctypes.c_long)]
    r = R(); user32.GetWindowRect(lv, ctypes.byref(r))
    user32.SetForegroundWindow(hwnd)
    user32.SetCursorPos((r.l+r.r)//2, r.t+42)  # 第一行（表头下）
    time.sleep(0.4)
    user32.mouse_event(2, 0, 0, 0, 0); time.sleep(0.05); user32.mouse_event(4, 0, 0, 0, 0)
    time.sleep(3)
    print('单击情报流行: 标签 %d → %d %s' % (tabs0, tabs(), '✓新标签' if tabs() > tabs0 else '✗未开'))
else:
    print('右栏收起或无 ListView → 跳过单击测试')

# ---- 5 无效 URL 容错 ----
time.sleep(1)
print('当前 URL:', geturl()[:60])
user32.keybd_event(0x11, 0, 0, 0); user32.keybd_event(0x4C, 0, 0, 0)  # Ctrl+L 聚焦地址栏
user32.keybd_event(0x4C, 0, 2, 0); user32.keybd_event(0x11, 0, 2, 0)
time.sleep(0.4)
# 输无效地址
def type_unicode(s):
    for ch in s:
        user32.keybd_event(0, 0, 0, 0)
        u = ctypes.create_unicode_buffer(ch)
        user32.SendMessageW(user32.GetFocus(), 0x0102, ord(ch), 0)  # WM_CHAR
time.sleep(0.3)
for ch in 'http://127.0.0.1:1/': user32.SendMessageW(user32.GetFocus(), 0x0102, ord(ch), 0)
time.sleep(0.3)
user32.keybd_event(0x0D, 0, 0, 0); user32.keybd_event(0x0D, 0, 2, 0)  # Enter
time.sleep(6)
print('无效 URL 导航后 URL:', geturl()[:50])
print('窗口仍存活:', bool(user32.IsWindow(hwnd)))
# 回到 B站恢复
for h in enum_child():
    t = gettxt(h)
    if 'B站' in t and user32.GetDlgCtrlID(h) >= 5000:
        user32.SendMessageW(h, 0x00F5, 0, 0); break
time.sleep(4)
print('恢复 B站后 URL:', geturl()[:50], 'posts:', q('SELECT COUNT(*) FROM posts')[0][0])
