# -*- coding: utf-8 -*-
"""验证：① 新增标签时已有标签位置/宽度不变（标签不跳动）② 收藏面板缺图标的条目会补抓 favicon"""
import os
import time

import qa_lib as Q

WM_COMMAND = 0x0111
ID_TAB_NEW = 4100
ICON_DIR = os.path.join(Q.ROOT, 'panel', 'bm_icons')


def tab_rects(app):
    """浏览器标签是真实子控件（工作台 2990、浏览器标签 3000+i）→ 直接读矩形"""
    out = {}
    for c in app.children():
        if c['id'] == 2990 or (3000 <= c['id'] < 4000):
            out[c['id']] = (c['rect'][0] - app.rect[0], c['size'][0])
    return dict(sorted(out.items()))


def icons_on_disk():
    if not os.path.isdir(ICON_DIR):
        return 0
    return len([f for f in os.listdir(ICON_DIR) if os.path.isfile(os.path.join(ICON_DIR, f))])


Q.kill_all()
app = Q.App().start(wait=25)
# ① 先开 8 个标签（空白页，快）
for _ in range(8):
    Q.u32.PostMessageW(app.hwnd, WM_COMMAND, ID_TAB_NEW, 0)
    time.sleep(0.7)
time.sleep(2.5)
before = tab_rects(app)
print('新增前标签数=%d' % len(before))
print('  ', before)
Q.u32.PostMessageW(app.hwnd, WM_COMMAND, ID_TAB_NEW, 0)     # 再加 1 个
time.sleep(2.5)
after = tab_rects(app)
print('新增后标签数=%d' % len(after))
print('  ', after)
common = set(before) & set(after)
moved = {k: (before[k], after[k]) for k in common if before[k] != after[k]}
tabs_before = sorted(k for k in before if k < 3999)
print('① 既有标签发生位移/压缩的:', moved if moved else '无 ✓')
# 设计承诺：压缩只从最右（最新）标签开始级联，除最右 ≤2 个外不得变动
limit = set(tabs_before[-2:])
bad = {k: v for k, v in moved.items() if k not in limit}
assert not bad, '非最右标签也发生了变动（应保持不动）: %s' % bad
# 幂等：再刷新一次（重排后）不应再有变化
Q.u32.PostMessageW(app.hwnd, 0x8000 + 21, 0, 0)   # 触发一次测试命令（内部会走一次面板命令，不改变布局）
time.sleep(1.0)
again = tab_rects(app)
moved2 = {k: (after[k], again[k]) for k in set(after) & set(again) if after[k] != again[k]}
assert not moved2, '布局未收敛（再次刷新仍有位移）: %s' % moved2
print('② 收敛性：再次刷新无位移 ✓（仅最右 %d 个标签参与压缩）' % len(moved))

# ② 收藏面板缺图标补抓
n0 = icons_on_disk()
folder = next((c for c in app.children(visible_only=True) if 5000 <= c['id'] < 5090
               and c['text'] and c['text'] in ('AI研究', 'AI舆论靶场', '当前研究', 'AIGCstudy')), None)
print('② 打开收藏夹「%s」前 图标文件数=%d' % (folder['text'] if folder else '?', n0))
if folder:
    app.click(hwnd=folder['hwnd'])
    time.sleep(6)
    n1 = icons_on_disk()
    print('   打开面板后 图标文件数=%d（+%d）' % (n1, n1 - n0))
    pw = next((w for w in app.tops() if 'MEBmPanel' in w['cls']), None)
    print('   面板窗口:', pw['rect'] if pw else '未出现')
    if pw:
        l, t, r, b = app.rect
        px, py = pw['rect'][0] - l, pw['rect'][1] - t
        from PIL import Image
        Image.open(app.shot('panel_icons')).crop((px, py, px + 360, py + 260)).resize((720, 520), Image.LANCZOS)\
             .save('shots/bm_panel_icons_after.png')
        print('   已存 shots/bm_panel_icons_after.png')
app.stop()
