# -*- coding: utf-8 -*-
"""p239 验收：① 弹窗外观 ② 条目右键菜单 ③ 弹窗内拖动排序（写回 sort，测完还原）"""
import ctypes, ctypes.wintypes as wt, time, sys, sqlite3
from PIL import ImageGrab

u = ctypes.windll.user32
u.SetProcessDPIAware()
DPI = u.GetDpiForSystem() / 96.0
def S(v): return int(round(v * DPI))

DB = r'D:\AIbrower\MediaEyeBrowser\mediaeye.db'
h = u.FindWindowW('MediaEyeBrowserClass', None)
if not h:
    print('未找到主窗口'); sys.exit(1)
u.ShowWindow(h, 9); u.SetWindowPos(h, -1, 0, 0, 0, 0, 0x0001 | 0x0002); u.SetForegroundWindow(h)
time.sleep(1.0)

db = sqlite3.connect(DB, timeout=5)
# 选一个有 >=3 个子项的文件夹；没有就用 2 个的
folders = db.execute("select id,name from bookmarks where parent_id=0 and is_folder=1 order by sort,id").fetchall()
target = None
for fid, name in folders:
    kids = db.execute("select id,name,sort from bookmarks where parent_id=? order by sort,id", (fid,)).fetchall()
    if len(kids) >= 2:
        target = (fid, name, kids); break
if not target:
    print('没有含 >=2 子项的文件夹，跳过'); sys.exit(1)
fid, fname, kids = target
print('目标文件夹: %s (id=%d) 子项 %d 个: %s' % (fname, fid, len(kids), [k[1][:10] for k in kids]))
snapshot = [(k[0], k[2]) for k in kids]

# 根级 index → 按钮 id
root = db.execute('select id from bookmarks where parent_id=0 order by sort,id').fetchall()
idx = [i for i, r in enumerate(root) if r[0] == fid][0]
btn = u.GetDlgItem(h, 5000 + idx)
br = wt.RECT(); u.GetWindowRect(btn, ctypes.byref(br))
u.SetCursorPos((br.left + br.right) // 2, (br.top + br.bottom) // 2)
time.sleep(0.3)
u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.06); u.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(0.8)
pop = u.FindWindowW('MEBBmPop', None)
if not pop:
    print('❌ 弹窗未创建'); sys.exit(1)
pr = wt.RECT(); u.GetWindowRect(pop, ctypes.byref(pr))
print('① 弹窗: 可见=%s 尺寸=%dx%d（设计 %.0fx%.0f）' % (
    u.IsWindowVisible(pop), pr.right - pr.left, pr.bottom - pr.top,
    (pr.right - pr.left) / DPI, (pr.bottom - pr.top) / DPI))
ImageGrab.grab(bbox=(pr.left - 8, pr.top - 8, pr.right + 8, pr.bottom + 8)).save(
    r'D:\AIbrower\MediaEyeBrowser\_dev\bmpop_v2_open.png')

rowH, pad = S(30), S(6)
def row_pos(i):
    return pr.left + S(60), pr.top + pad + i * rowH + rowH // 2

# ---------- ② 条目右键菜单 ----------
x, y = row_pos(0)
u.SetCursorPos(x, y); time.sleep(0.35)
u.mouse_event(0x0008, 0, 0, 0, 0); time.sleep(0.05); u.mouse_event(0x0010, 0, 0, 0, 0)  # RBUTTONDOWN/UP
time.sleep(0.8)
menu = u.FindWindowW('#32768', None)
print('② 条目右键: 菜单窗口=%s 可见=%s → %s' % (menu, u.IsWindowVisible(menu) if menu else '-',
                                              '✅ 有右键菜单' if menu and u.IsWindowVisible(menu) else '❌ 无菜单'))
if menu and u.IsWindowVisible(menu):
    mr = wt.RECT(); u.GetWindowRect(menu, ctypes.byref(mr))
    mg = u.GetMenu(u.GetWindowLongPtrW(menu, -16)) if False else 0
    ImageGrab.grab(bbox=(mr.left - 4, mr.top - 4, mr.right + 4, mr.bottom + 4)).save(
        r'D:\AIbrower\MediaEyeBrowser\_dev\bmpop_ctxmenu.png')
    u.PostMessageW(menu, 0x0100, 0x1B, 0)   # Esc 关菜单
    time.sleep(0.4)

# ---------- ③ 拖动排序 ----------
# 重新打开弹窗（右键已关闭它）
u.SetCursorPos((br.left + br.right) // 2, (br.top + br.bottom) // 2)
time.sleep(0.25)
u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.06); u.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(0.7)
pop = u.FindWindowW('MEBBmPop', None)
if not pop:
    print('❌ 拖拽前弹窗未重新出现'); sys.exit(1)
pr = wt.RECT(); u.GetWindowRect(pop, ctypes.byref(pr))
sx, sy = row_pos(1)          # 抓第 2 行
tx, ty = row_pos(0)          # 拖到第 1 行
u.SetCursorPos(sx, sy); time.sleep(0.25)
u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.15)
for k in range(1, 11):       # 分步移动，触发 >6px 阈值与插入线
    u.SetCursorPos(sx + (tx - sx) * k // 10, sy + (ty - sy) * k // 10)
    time.sleep(0.05)
time.sleep(0.15)
u.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(1.0)
after = db.execute("select id,name,sort from bookmarks where parent_id=? order by sort,id", (fid,)).fetchall()
changed = [(a[0], b[0]) for a, b in zip(snapshot, [(k[0], k[2]) for k in after]) if a[0] != b[0]]
same_order = [k[0] for k in after] == [k[0] for k in kids]
print('③ 拖动排序: 顺序是否变化=%s' % ('否' if same_order else '是'))
print('   拖前顺序:', [k[1][:8] for k in kids])
print('   拖后顺序:', [k[1][:8] for k in after])
print('   → %s' % ('❌ 未生效' if same_order else '✅ 拖动排序生效并写库'))

# 还原 sort
for bid, srt in snapshot:
    db.execute('update bookmarks set sort=? where id=?', (srt, bid))
db.commit()
print('④ 已还原 sort 原始值')
print('DB 现状:', db.execute("select id,sort from bookmarks where parent_id=? order by sort,id", (fid,)).fetchall())
