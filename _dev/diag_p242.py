# -*- coding: utf-8 -*-
"""诊断：弹窗条目左键 / 右键菜单「在新标签页中打开」到底有没有生效
   观察点：弹窗是否关闭、地址栏文本是否变化、网页子窗口数量是否变化、日志尾行"""
import ctypes, ctypes.wintypes as wt, time, sys, sqlite3, io

u = ctypes.windll.user32
u.SetProcessDPIAware()
DPI = u.GetDpiForSystem() / 96.0
def S(v): return int(round(v * DPI))

h = u.FindWindowW('MediaEyeBrowserClass', None)
u.ShowWindow(h, 9); u.SetWindowPos(h, -1, 0, 0, 0, 0, 0x0001 | 0x0002); u.SetForegroundWindow(h)
time.sleep(1.0)

def addr_text():
    ed = u.GetDlgItem(h, 2010)
    if not ed: return '<无地址栏>'
    buf = ctypes.create_unicode_buffer(512)
    u.SendMessageW(ed, 0x000D, 512, ctypes.byref(buf))   # WM_GETTEXT
    return buf.value

def child_kinds():
    kinds = {}
    def cb(c, l):
        cn = ctypes.create_unicode_buffer(128)
        u.GetClassNameW(c, cn, 128)
        kinds[cn.value] = kinds.get(cn.value, 0) + 1
        return True
    u.EnumChildWindows(h, ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(cb), 0)
    return kinds

db = sqlite3.connect(r'D:\AIbrower\MediaEyeBrowser\mediaeye.db', timeout=5)
root = db.execute('select id,name,is_folder from bookmarks where parent_id=0 order by sort,id').fetchall()
fidx = [i for i, r in enumerate(root) if r[2] == 1][0]
fid = root[fidx][0]
kids = db.execute('select id,name,url,is_folder from bookmarks where parent_id=? order by sort,id', (fid,)).fetchall()
print('文件夹 %s 子项: %s' % (root[fidx][1][:10], [(k[1][:8], '夹' if k[3] else k[2][:28]) for k in kids]))

btn = u.GetDlgItem(h, 5000 + fidx)
br = wt.RECT(); u.GetWindowRect(btn, ctypes.byref(br))
before_addr, before_kinds = addr_text(), child_kinds()
print('点击前 地址栏=%r 子窗口类=%s' % (before_addr, {k: v for k, v in before_kinds.items() if 'WebView' in k or 'Chrome' in k}))

# 打开弹窗
u.SetCursorPos((br.left + br.right) // 2, (br.top + br.bottom) // 2); time.sleep(0.3)
u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.06); u.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(0.8)
pop = u.FindWindowW('MEBBmPop', None)
if not pop:
    print('❌ 弹窗未打开'); sys.exit(1)
pr = wt.RECT(); u.GetWindowRect(pop, ctypes.byref(pr))

# 左键点第 1 行
rowH, pad = S(30), S(6)
cx = pr.left + (pr.right - pr.left) // 2
cy = pr.top + pad + rowH // 2
u.SetCursorPos(cx, cy); time.sleep(0.4)      # 先 hover 建立 g_bmPopHot
print('hover 后弹窗仍在=%s' % bool(u.FindWindowW('MEBBmPop', None)))
u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.08); u.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(2.5)
print('左键点第1行后：弹窗已关闭=%s 地址栏=%r' % (not bool(u.FindWindowW('MEBBmPop', None)), addr_text()))
print('   子窗口类=', {k: v for k, v in child_kinds().items() if 'WebView' in k or 'Chrome' in k})
print('   预期第1项 URL =', kids[0][2][:40])

# 重新打开 → 右键 → 选「在新标签页中打开」
u.SetCursorPos((br.left + br.right) // 2, (br.top + br.bottom) // 2); time.sleep(0.3)
u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.06); u.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(0.8)
pop = u.FindWindowW('MEBBmPop', None)
if not pop:
    print('❌ 第二次弹窗未打开'); sys.exit(1)
pr = wt.RECT(); u.GetWindowRect(pop, ctypes.byref(pr))
u.SetCursorPos(pr.left + (pr.right - pr.left) // 2, pr.top + pad + rowH // 2); time.sleep(0.4)
u.mouse_event(0x0008, 0, 0, 0, 0); time.sleep(0.06); u.mouse_event(0x0010, 0, 0, 0, 0)
time.sleep(0.9)
menu = u.FindWindowW('MEBMenu', None)
if not menu:
    print('❌ 右键菜单未出现'); sys.exit(1)
mr = wt.RECT(); u.GetWindowRect(menu, ctypes.byref(mr))
print('右键菜单矩形=(%d,%d) %dx%d' % (mr.left, mr.top, mr.right - mr.left, mr.bottom - mr.top))
# 计算「在新标签页中打开」= 第 2 项 → y = top + pad + 1*rowH + rowH/2
mx = mr.left + (mr.right - mr.left) // 2
my = mr.top + pad + rowH + rowH // 2
u.SetCursorPos(mx, my); time.sleep(0.5)
u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.08); u.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(2.5)
print('点「在新标签页中打开」后：菜单已关=%s 地址栏=%r' % (not bool(u.FindWindowW('MEBMenu', None)), addr_text()))
print('   子窗口类=', {k: v for k, v in child_kinds().items() if 'WebView' in k or 'Chrome' in k})

# 日志尾
try:
    t = io.open(r'D:\AIbrower\MediaEyeBrowser\logs\app.log', encoding='utf-8', errors='replace').read().splitlines()
    print('--- 日志尾 12 行')
    for ln in t[-12:]: print('   ', ln[:150])
except Exception as e:
    print('读日志失败', e)
