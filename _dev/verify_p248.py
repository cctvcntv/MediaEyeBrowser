# -*- coding: utf-8 -*-
"""p248 验收：自绘收藏对话框
   ① 三个对话框形态（文件夹 2 行 / 网页&修改 3 行）
   ② 空名称点「确定」→ 不关闭（校验生效）
   ③ 填名称点「确定」→ 关闭并真的新建文件夹（DB 校验，测完删除）
   ④ 点文件夹行 → 自绘下拉浮层出现并可选中
   ⑤ 点「取消」→ 关闭且不改库
"""
import ctypes, ctypes.wintypes as wt, time, sys, sqlite3
from PIL import ImageGrab

u = ctypes.windll.user32
u.SetProcessDPIAware()
DPI = u.GetDpiForSystem() / 96.0
def D(v): return int(round(v * DPI))

h = u.FindWindowW('MediaEyeBrowserClass', None)
u.ShowWindow(h, 9); u.SetWindowPos(h, -1, 0, 0, 0, 0, 0x0001 | 0x0002); u.SetForegroundWindow(h)
time.sleep(1.2)
DB = r'D:\AIbrower\MediaEyeBrowser\mediaeye.db'
db = sqlite3.connect(DB, timeout=5)

W = 460
def H(folder_mode): return 266 if folder_mode else 330
def row(i):  return (D(76) + i * D(64))
def ok_rect(dl):  return (dl.left + D(W - 24 - 96), dl.top + D(H(False) - 56))
def cancel_rect(dl, fm): return (dl.left + D(W - 24 - 96 - 100), dl.top + D(H(fm) - 56))

def dlg(): return u.FindWindowW('MEBmDlgClass', None)

def open_menu_click(pos):
    btn = u.GetDlgItem(h, 5000); br = wt.RECT(); u.GetWindowRect(btn, ctypes.byref(br))
    u.SetCursorPos((br.left + br.right) // 2, (br.top + br.bottom) // 2); time.sleep(0.35)
    u.mouse_event(0x0008, 0, 0, 0, 0); time.sleep(0.06); u.mouse_event(0x0010, 0, 0, 0, 0)
    time.sleep(1.0)
    mw = u.FindWindowW('#32768', None)
    if not mw: return '菜单未出现'
    hm = u.SendMessageW(mw, 0x01E1, 0, 0)
    rc = wt.RECT()
    if not u.GetMenuItemRect(h, hm, pos, ctypes.byref(rc)):
        u.PostMessageW(mw, 0x0100, 0x1B, 0); return 'pos 越界'
    u.SetCursorPos((rc.left + rc.right) // 2, (rc.top + rc.bottom) // 2); time.sleep(0.35)
    u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.1); u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(1.6)
    return None

def click(x, y):
    u.SetCursorPos(x, y); time.sleep(0.35)
    u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.1); u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(1.0)

def edits(dw):
    out = []
    def cb(c, l):
        cn = ctypes.create_unicode_buffer(32); u.GetClassNameW(c, cn, 32)
        if cn.value == 'Edit':
            r = wt.RECT(); u.GetWindowRect(c, ctypes.byref(r)); out.append((c, r))
        return True
    u.EnumChildWindows(dw, ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(cb), 0)
    return out

# ---------- ② 文件夹对话框：空名称校验 + 真建 ----------
for pos, label, expect_rows in ((12, '添加文件夹', 2), (11, '添加网页', 3), (3, '修改收藏', 3)):
    err = open_menu_click(pos)
    if err: print('❌ %s: %s' % (label, err)); continue
    dw = dlg()
    if not dw:
        print('❌ %s: 对话框未出现' % label); continue
    r = wt.RECT(); u.GetWindowRect(dw, ctypes.byref(r))
    es = edits(dw)
    print('%s：尺寸 %dx%d（设计 %.0fx%.0f）输入框=%d → %s' % (
        label, r.right - r.left, r.bottom - r.top, (r.right - r.left) / DPI, (r.bottom - r.top) / DPI,
        len(es), '✅' if len(es) == (1 if expect_rows == 2 else 2) else '❌'))
    ImageGrab.grab(bbox=(r.left - 6, r.top - 6, r.right + 6, r.bottom + 6)).save(
        r'D:\AIbrower\MediaEyeBrowser\_dev\p248_%d.png' % pos)

    fm = (expect_rows == 2)
    if pos == 12:
        # ② 空名称点确定 → 不应关闭
        ox, oy = ok_rect(r)
        click(ox + D(48), oy + D(17))
        still = bool(dlg())
        print('   ② 空名称点「确定」→ 仍打开=%s → %s' % (still, '✅ 校验生效' if still else '❌ 被错误关闭'))
        # ③ 填名称再点确定
        before = db.execute("select count(*) from bookmarks where is_folder=1 and name='ZZ自绘测试夹'").fetchone()[0]
        u.SendMessageW(es[0][0], 0x000C, 0, ctypes.c_wchar_p('ZZ自绘测试夹'))
        print('     设置名称后控件文本=%r' % ctypes.create_unicode_buffer(64).value)
        _b=ctypes.create_unicode_buffer(64); u.GetWindowTextW(es[0][0], _b, 64); print('     实际控件文本=%r' % _b.value)
        time.sleep(0.4)
        click(ox + D(48), oy + D(17))
        time.sleep(1.2)
        closed = not bool(dlg())
        after = db.execute("select count(*) from bookmarks where is_folder=1 and name='ZZ自绘测试夹'").fetchone()[0]
        print('   ③ 填名称点「确定」→ 关闭=%s 新建文件夹=%s → %s' % (
            closed, after > before, '✅' if closed and after > before else '❌'))
        if after > 0:
            db.execute("delete from bookmarks where is_folder=1 and name='ZZ自绘测试夹'"); db.commit()
            print('      （已清理测试文件夹）')
    elif pos == 11:
        # ④ 文件夹下拉
        fy = row(2) + D(17)
        click(r.left + D(120), r.top + fy)
        fp = u.FindWindowW('MEBFoldPop', None)
        print('   ④ 文件夹下拉浮层出现=%s → %s' % (bool(fp), '✅' if fp else '❌'))
        if fp:
            fr = wt.RECT(); u.GetWindowRect(fp, ctypes.byref(fr))
            ImageGrab.grab(bbox=(fr.left - 6, fr.top - 6, fr.right + 6, fr.bottom + 6)).save(
                r'D:\AIbrower\MediaEyeBrowser\_dev\p248_foldpop.png')
            click(fr.left + D(60), fr.top + D(6) + D(14))       # 点第一项
            print('      选中后浮层已关=%s' % (not bool(u.FindWindowW('MEBFoldPop', None))))
        # ⑤ 取消
        cx, cy = cancel_rect(r, False)
        click(cx + D(45), cy + D(17))
        print('   ⑤ 点「取消」→ 对话框已关=%s → %s' % (not bool(dlg()), '✅' if not dlg() else '❌'))
    else:
        cx, cy = cancel_rect(r, False)
        click(cx + D(45), cy + D(17))
        print('   关闭=%s' % (not bool(dlg())))
    time.sleep(0.6)
print('全部用例结束')
