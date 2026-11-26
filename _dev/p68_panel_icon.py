# -*- coding: utf-8 -*-
"""需求②：收藏栏文件夹/「更多收藏」面板里，网站图标偏小且与文字紧挨 →
   图标 16→20 设计像素、左边距 6→8、文字起点 32→40（留 12px 间距）；
   文件夹图标 18→22；无图标时的占位方块同步放大。"""
f = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(f, encoding='utf-8').read()


def rep(old, new, tag, cnt=1):
    global s
    n = s.count(old)
    assert n == cnt, '%s: %d' % (tag, n)
    s = s.replace(old, new)
    open(f, 'w', encoding='utf-8', newline='').write(s)
    print('ok:', tag)


# ① 文件夹图标 18 → 22（保持垂直居中：top = cy - 11）
rep('''                DrawFolderIcon(dc, ir.left + D(5), cy - D(9), 18, RGB(236, 190, 84), RGB(198, 145, 40));''',
    '''                DrawFolderIcon(dc, ir.left + D(8), cy - D(11), 22, RGB(236, 190, 84), RGB(198, 145, 40));''',
    '文件夹图标放大')

# ② 网站图标 16 → 20（左 8，垂直居中 cy-10）
rep('''                    g.DrawImage(ic, (INT)ir.left + D(6), (INT)cy - D(8), D(16), D(16));''',
    '''                    g.DrawImage(ic, (INT)ir.left + D(8), (INT)cy - D(10), D(20), D(20));''',
    '网站图标放大')

# ③ 无图标占位方块 6..22 → 8..28（20 宽），字母矩形同步
rep('''                    HRGN cr = CreateRoundRectRgn(ir.left + 6, cy - 8, ir.left + 22, cy + 8, 4, 4);''',
    '''                    HRGN cr = CreateRoundRectRgn(ir.left + D(8), cy - D(10), ir.left + D(28), cy + D(10), D(5), D(5));''',
    '占位方块放大')
rep('''                    RECT lr = { ir.left + 6, ir.top, ir.left + 22, ir.bottom };''',
    '''                    RECT lr = { ir.left + D(8), ir.top, ir.left + D(28), ir.bottom };''',
    '占位字母矩形')

# ④ 文字起点 32 → 40（图标 8+20=28，再留 12 间距）
rep('''            RECT tr = { ir.left + 32, ir.top, ir.right - 24, ir.bottom };''',
    '''            RECT tr = { ir.left + D(40), ir.top, ir.right - 24, ir.bottom };''',
    '文字起点与间距')
print('面板行图标/间距调整完成')
