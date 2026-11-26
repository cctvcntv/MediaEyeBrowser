import ctypes, time, sqlite3
user32 = ctypes.windll.user32
hwnd = user32.FindWindowW('MediaEyeBrowserClass', None)
P = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
def enum():
    out = []
    user32.EnumChildWindows(hwnd, P(lambda h, l: (out.append(h), True)[1]), 0)
    return out
def gettxt(h):
    t = ctypes.create_unicode_buffer(128)
    user32.GetWindowTextW(h, t, 128)
    return t.value
def geturl():
    for h in enum():
        if user32.GetDlgCtrlID(h) == 2010:
            t = ctypes.create_unicode_buffer(1024)
            user32.SendMessageW(h, 0x000D, 1024, t)
            return t.value
    return ''
for h in enum():
    t = gettxt(h)
    if 'B站' in t and user32.GetDlgCtrlID(h) >= 5000:
        user32.SendMessageW(h, 0x00F5, 0, 0); print('点 B站:', t); break
else:
    print('收藏栏未找到 B站，列出收藏栏按钮文本:')
    for h in enum():
        cid = user32.GetDlgCtrlID(h)
        if 5000 <= cid <= 5200:
            print('  ', cid, gettxt(h))
time.sleep(9)
start = None
for h in enum():
    if user32.GetDlgCtrlID(h) == 6001: start = h; break
if start: user32.SendMessageW(start, 0x00F5, 0, 0); print('▶ 已点')
db = sqlite3.connect(r'D:\AIbrower\MediaEyeBrowser\mediaeye.db')
n0 = db.execute('SELECT COUNT(*) FROM posts').fetchone()[0]
db.close()
seen = []
print('起点 posts:', n0)
for i in range(14):
    time.sleep(6)
    db = sqlite3.connect(r'D:\AIbrower\MediaEyeBrowser\mediaeye.db')
    n = db.execute('SELECT COUNT(*) FROM posts').fetchone()[0]
    db.close()
    u = geturl()
    mark = '  <<<' if seen and u != seen[-1] else ''
    seen.append(u)
    print('%3ds posts=%+d url=%s%s' % ((i+1)*6, n - n0, u[:68], mark))
uq = []
for u in seen:
    if u not in uq: uq.append(u)
print('不同 URL:', len(uq))
for u in uq[:10]: print('  ', u[:95])
