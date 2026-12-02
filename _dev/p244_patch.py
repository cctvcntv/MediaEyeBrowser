# -*- coding: utf-8 -*-
"""p244: 回退右键菜单到系统原生 TrackPopupMenu（功能优先）
   自绘菜单 MEBMenu 在「弹窗内二级菜单」场景下点击始终不生效（真实/合成鼠标均如此），
   先保证功能可用：四处菜单恢复原生弹出，业务分支代码不变。
   自绘外观改为后续用 MFT_OWNERDRAW（系统管输入 + 自绘外观）单独立项。
"""
import io, re
P = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(P, encoding='utf-8', newline='').read()

cnt = 0
# int r = MeMenuRunFrom(m, pt);   → 原生
pat_r = re.compile(r'int r = MeMenuRunFrom\(m, pt\);[^\n]*')
s, k1 = pat_r.subn('int r = (int)TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, g_hwnd, nullptr);   // 原生菜单（保证可点）', s)
cnt += k1
# int cmd = MeMenuRunFrom(m, pt);  → 原生
pat_c = re.compile(r'int cmd = MeMenuRunFrom\(m, pt\);[^\n]*')
s, k2 = pat_c.subn('int cmd = (int)TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, g_hwnd, nullptr);   // 原生菜单（保证可点）', s)
cnt += k2
print('回退 %d 处（r=%d, cmd=%d）' % (cnt, k1, k2))
print('剩余 MeMenuRunFrom 调用:', len(re.findall(r'MeMenuRunFrom\(m, pt\)', s)))
io.open(P, 'w', encoding='utf-8', newline='').write(s)
