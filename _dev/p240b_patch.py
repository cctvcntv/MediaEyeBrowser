# -*- coding: utf-8 -*-
"""p240b: 把剩余「主窗口/网页窗口」的右键菜单统一换成自绘 MEBMenu
   （保留书签管理器 g_bmmWnd 的原生菜单不动，避免影响另一个窗口的消息循环）"""
import io, re
P = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(P, encoding='utf-8', newline='').read()

# 1) 前置声明（4366 处使用早于定义）
anchor = 'static void BmPanelShowOverflow(RECT anchor) {'
decl = ('static int MeMenuRunFrom(HMENU m, POINT pt);   // 自绘右键菜单（定义见收藏夹弹窗区块前）\n')
if s.count(anchor) == 1 and 'static int MeMenuRunFrom(HMENU m, POINT pt);' not in s.split(anchor)[0]:
    s = s.replace(anchor, decl + anchor, 1)
    print('[ok] 补 MeMenuRunFrom 前置声明')
else:
    print('[skip] 前置声明已存在或锚点缺失')

# 2) 逐行替换：owner 为 g_hwnd / hwnd 的 TrackPopupMenu → MeMenuRunFrom(m, pt)
lines = s.split('\n')
cnt = 0
for i, ln in enumerate(lines):
    if 'TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y' not in ln:
        continue
    if 'g_bmmWnd' in ln:
        continue
    new = 'int r = MeMenuRunFrom(m, pt);   // 自绘右键菜单（圆角卡片 + hover 药丸）'
    indent = ln[:len(ln) - len(ln.lstrip())]
    lines[i] = indent + new
    cnt += 1
    print('  替换 line %d' % (i + 1))
s = '\n'.join(lines)
io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('共替换 %d 处 TrackPopupMenu' % cnt)
print('剩余 TrackPopupMenu:', len(re.findall(r'TrackPopupMenu', s)))
