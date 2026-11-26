# -*- coding: utf-8 -*-
"""只让「信息流」按钮的图标变圆角三角形；标签前的 ⓘ 小图标（D(5)=5 设计像素）保持圆形。
   做法：三角形实现改名 DrawInfoTri（仅信息流按钮调用），恢复原圆形 DrawInfoIcon。"""
p = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(p, encoding='utf-8').read()

# 1) 三角版改名
old_hdr = '// 信息流图标：圆角三角形（三个角圆润）+ 内部小写 i\nstatic void DrawInfoIcon(HDC dc, int cx, int cy, int rPx, COLORREF col, bool filled = false, COLORREF fillCol = 0) {'
assert s.count(old_hdr) == 1
s = s.replace(old_hdr,
              '// 信息流按钮图标：圆角三角形（三个角圆润）+ 内部小写 i\nstatic void DrawInfoTri(HDC dc, int cx, int cy, int rPx, COLORREF col, bool filled = false, COLORREF fillCol = 0) {', 1)

# 2) 恢复圆形版（标签前的 ⓘ 小图标用）
circle = '''
// 小尺寸信息图标：圆形（标签「实时信息/预警信息」前缀用，5 设计像素下圆最清晰）
static void DrawInfoIcon(HDC dc, int cx, int cy, int rPx, COLORREF col, bool filled = false, COLORREF fillCol = 0) {
    int r = rPx;
    if (r < 6) r = 6;
    if (filled) {
        HBRUSH fb = CreateSolidBrush(fillCol);
        HPEN fp = CreatePen(PS_SOLID, 1, fillCol);
        HGDIOBJ ob = SelectObject(dc, fb);
        HGDIOBJ op = SelectObject(dc, fp);
        Ellipse(dc, cx - r, cy - r, cx + r, cy + r);
        SelectObject(dc, ob);
        SelectObject(dc, op);
        DeleteObject(fb);
        DeleteObject(fp);
    } else {
        HPEN p = CreatePen(PS_SOLID, max(1, D(2)), col);
        HPEN op = (HPEN)SelectObject(dc, p);
        HBRUSH ob = (HBRUSH)SelectObject(dc, (HBRUSH)GetStockObject(NULL_BRUSH));
        Ellipse(dc, cx - r, cy - r, cx + r, cy + r);
        SelectObject(dc, ob);
        SelectObject(dc, op);
        DeleteObject(p);
    }
    HBRUSH ib = CreateSolidBrush(col);
    HGDIOBJ ob2 = SelectObject(dc, ib);
    int dot = (std::max)(2, D(2));
    int dotY = cy - r + D(3);
    Ellipse(dc, cx - dot / 2, dotY, cx - dot / 2 + dot + 1, dotY + dot + 1);
    RECT st = { cx - (std::max)(1, D(1)), cy, cx + (std::max)(1, D(1)) + 1, cy + r - D(3) };
    FillRect(dc, &st, ib);
    SelectObject(dc, ob2);
    DeleteObject(ib);
}

// 圆角凸多边形路径'''
anchor = '\n// 圆角凸多边形路径'
assert s.count(anchor) == 1
s = s.replace(anchor, circle, 1)

# 3) 信息流按钮调用点改用三角版
old_call = 'DrawInfoIcon(dc, ccx, ccy, rad, open ? g_chromeActive : ring, open, g_chromeAcc);'
assert s.count(old_call) == 1
s = s.replace(old_call, 'DrawInfoTri(dc, ccx, ccy, rad, open ? g_chromeActive : ring, open, g_chromeAcc);', 1)

open(p, 'w', encoding='utf-8', newline='').write(s)
print('ok: DrawInfoTri(三角形,信息流按钮) / DrawInfoIcon(圆形,标签ⓘ)')
