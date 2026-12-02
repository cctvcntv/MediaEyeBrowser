# -*- coding: utf-8 -*-
"""p247 验收：三个对话框的控件结构与尺寸
   ① 添加文件夹 …（菜单位置 12）→ 只有「名称/文件夹」无「网址」
   ② 添加网页 …（位置 11）→ 名称+网址
   ③ 修改 …（位置 3）→ 名称+网址
"""
import ctypes, ctypes.wintypes as wt, time, sys
from PIL import ImageGrab

u = ctypes.windll.user32
u.SetProcessDPIAware()
DPI = u.GetDpiForSystem() / 96.0
h = u.FindWindowW('MediaEyeBrowserClass', None)
u.ShowWindow(h, 9); u.SetWindowPos(h, -1, 0, 0, 0, 0, 0x0001 | 0x0002); u.SetForegroundWindow(h)
time.sleep(1.2)

def dlg():
    return u.FindWindowW('MEBmDlgClass', None)

def describe(dw, shot):
    r = wt.RECT(); u.GetWindowRect(dw, ctypes.byref(r))
    tb = ctypes.create_unicode_buffer(128); u.GetWindowTextW(dw, tb, 128)
    ctrls = []
    def cb(c, l):
        cn = ctypes.create_unicode_buffer(32); u.GetClassNameW(c, cn, 32)
        tx = ctypes.create_unicode_buffer(64); u.GetWindowTextW(c, tx, 64)
        cr = wt.RECT(); u.GetWindowRect(c, ctypes.byref(cr))
        if cn.value in ('Static', 'Edit', 'Button', 'ComboBox'):
            ctrls.append((cn.value, tx.value, cr.top - r.top))
        return True
    u.EnumChildWindows(dw, ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(cb), 0)
    ctrls.sort(key=lambda x: (x[2], x[0]))
    labels = [c[1] for c in ctrls if c[0] in ('Static',)]
    edits = [c for c in ctrls if c[0] == 'Edit']
    print('   标题=%r 尺寸=%dx%d（设计 %.0fx%.0f）' % (tb.value, r.right - r.left, r.bottom - r.top,
                                                  (r.right - r.left) / DPI, (r.bottom - r.top) / DPI))
    print('   标签=%s  输入框数=%d' % (labels, len(edits)))
    ImageGrab.grab(bbox=(r.left - 4, r.top - 4, r.right + 4, r.bottom + 4)).save(shot)
    return tb.value, len(edits), labels

def open_menu_and_click(pos):
    btn = u.GetDlgItem(h, 5000)
    br = wt.RECT(); u.GetWindowRect(btn, ctypes.byref(br))
    u.SetCursorPos((br.left + br.right) // 2, (br.top + br.bottom) // 2); time.sleep(0.35)
    u.mouse_event(0x0008, 0, 0, 0, 0); time.sleep(0.06); u.mouse_event(0x0010, 0, 0, 0, 0)
    time.sleep(1.0)
    mw = u.FindWindowW('#32768', None)
    if not mw:
        return '菜单未出现'
    hm = u.SendMessageW(mw, 0x01E1, 0, 0)
    rc = wt.RECT()
    if not u.GetMenuItemRect(h, hm, pos, ctypes.byref(rc)):
        u.PostMessageW(mw, 0x0100, 0x1B, 0); return 'pos 越界'
    u.SetCursorPos((rc.left + rc.right) // 2, (rc.top + rc.bottom) // 2); time.sleep(0.35)
    u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.1); u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(1.5)
    return None

cases = [(12, '添加文件夹', r'D:\AIbrower\MediaEyeBrowser\_dev\p247_dlg_folder.png'),
         (11, '添加网页', r'D:\AIbrower\MediaEyeBrowser\_dev\p247_dlg_web.png'),
         (3,  '修改收藏', r'D:\AIbrower\MediaEyeBrowser\_dev\p247_dlg_edit.png')]

for pos, name, shot in cases:
    err = open_menu_and_click(pos)
    if err:
        print('❌ %s：%s' % (name, err)); continue
    dw = dlg()
    if not dw:
        print('❌ %s：对话框未出现' % name); continue
    title, nedits, labels = describe(dw, shot)
    if name == '添加文件夹':
        ok = nedits == 1 and not any('网址' in x for x in labels)
    elif name == '添加网页':
        ok = nedits == 2 and any('网址' in x for x in labels) and any('名称' in x for x in labels)
    else:
        ok = nedits == 2 and any('网址' in x for x in labels)
    print('   → %s' % ('✅ 符合预期' if ok else '❌ 不符合预期'))
    u.PostMessageW(dw, 0x0010, 0, 0)      # WM_CLOSE
    time.sleep(0.8)
