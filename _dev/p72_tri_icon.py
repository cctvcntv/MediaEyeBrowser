# -*- coding: utf-8 -*-
"""需求：信息流的图标由「圆形」改为「圆角三角形」（三个角圆润）。
   做法：GDI 路径 + ArcTo/AngleArc 画圆角凸多边形；内部小写 i 按三角形重心下移并缩小。"""
p = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(p, encoding='utf-8').read()

# 0) 需要 <cmath>（atan2/sqrt）
if '#include <cmath>' not in s:
    anchor = '#include <string>'
    assert s.count(anchor) >= 1, '未找到 <string> 头'
    s = s.replace(anchor, '#include <cmath>\n' + anchor, 1)
    print('ok: 补 <cmath>')

# 1) 整体替换 DrawInfoIcon（圆形 → 圆角三角形）
old_start = 'static void DrawInfoIcon(HDC dc, int cx, int cy, int rPx, COLORREF col, bool filled = false, COLORREF fillCol = 0) {'
old_end = '    SelectObject(dc, ob2);\n    DeleteObject(ib);\n}'
i = s.find(old_start)
assert i > 0, '未找到 DrawInfoIcon'
j = s.find(old_end, i)
assert j > i, '未找到 DrawInfoIcon 结尾'
j += len(old_end)

new = '''// 圆角凸多边形路径（屏幕坐标，顶点按顺时针）：每角沿两邻边内缩 rad，用 AngleArc 连弧
static void PathRoundPoly(HDC dc, const POINT* pts, int n, int rad) {
    if (rad < 1) rad = 1;
    double ax[8], ay[8], bx[8], by[8];
    for (int i = 0; i < n; ++i) {
        const POINT v = pts[i], p = pts[(i + n - 1) % n], q = pts[(i + 1) % n];
        double d1 = sqrt((double)(v.x - p.x) * (v.x - p.x) + (double)(v.y - p.y) * (v.y - p.y));
        double d2 = sqrt((double)(q.x - v.x) * (q.x - v.x) + (double)(q.y - v.y) * (q.y - v.y));
        if (d1 < 1.0) d1 = 1.0;
        if (d2 < 1.0) d2 = 1.0;
        ax[i] = v.x + (p.x - v.x) * rad / d1;   ay[i] = v.y + (p.y - v.y) * rad / d1;
        bx[i] = v.x + (q.x - v.x) * rad / d2;   by[i] = v.y + (q.y - v.y) * rad / d2;
    }
    MoveToEx(dc, (int)ax[0], (int)ay[0], nullptr);
    for (int i = 0; i < n; ++i) {
        const double kPi = 3.14159265358979323846;
        double sa = atan2(ay[i] - pts[i].y, ax[i] - pts[i].x) * 180.0 / kPi;
        double sb = atan2(by[i] - pts[i].y, bx[i] - pts[i].x) * 180.0 / kPi;
        double sw = sb - sa;
        while (sw > 180.0) sw -= 360.0;          // 凸角取短弧（即圆角那一段）
        while (sw < -180.0) sw += 360.0;
        AngleArc(dc, pts[i].x, pts[i].y, (DWORD)rad, (float)sa, (float)sw);
    }
    CloseFigure(dc);
}

// 信息流图标：圆角三角形（三个角圆润）+ 内部小写 i
static void DrawInfoIcon(HDC dc, int cx, int cy, int rPx, COLORREF col, bool filled = false, COLORREF fillCol = 0) {
    int r = rPx;
    if (r < 6) r = 6;
    POINT tri[3];
    tri[0].x = cx;                     tri[0].y = cy - r;                 // 顶角
    tri[1].x = cx + (int)(r * 0.95);   tri[1].y = cy + (int)(r * 0.70);   // 右下
    tri[2].x = cx - (int)(r * 0.95);   tri[2].y = cy + (int)(r * 0.70);   // 左下
    const int rad = (std::max)(D(3), r / 3);                               // 三处一致的圆角半径
    if (filled) {
        HBRUSH fb = CreateSolidBrush(fillCol);
        HPEN fp = CreatePen(PS_SOLID, 1, fillCol);
        HGDIOBJ ob = SelectObject(dc, fb);
        HGDIOBJ op = SelectObject(dc, fp);
        BeginPath(dc);
        PathRoundPoly(dc, tri, 3, rad);
        EndPath(dc);
        FillPath(dc);
        SelectObject(dc, ob);
        SelectObject(dc, op);
        DeleteObject(fb);
        DeleteObject(fp);
    } else {
        HPEN p = CreatePen(PS_SOLID, (std::max)(1, D(2)), col);
        HPEN op = (HPEN)SelectObject(dc, p);
        HBRUSH ob = (HBRUSH)SelectObject(dc, (HBRUSH)GetStockObject(NULL_BRUSH));
        BeginPath(dc);
        PathRoundPoly(dc, tri, 3, rad);
        EndPath(dc);
        StrokePath(dc);
        SelectObject(dc, ob);
        SelectObject(dc, op);
        DeleteObject(p);
    }
    // 小写 i：三角形可视重心偏下，故整体下移、按 0.72 缩小（避免贴着斜边）
    int dot = (std::max)(2, (int)(D(2) * 0.72));
    int iTop = cy - (int)(r * 0.30);
    HBRUSH ib = CreateSolidBrush(col);
    HGDIOBJ ob2 = SelectObject(dc, ib);
    Ellipse(dc, cx - dot / 2, iTop, cx - dot / 2 + dot + 1, iTop + dot + 1);
    RECT st = { cx - (std::max)(1, (int)(D(1) * 0.72)), iTop + dot + (std::max)(1, D(1)),
                cx + (std::max)(1, (int)(D(1) * 0.72)) + 1, iTop + dot + (int)(r * 0.62) };
    FillRect(dc, &st, ib);
    SelectObject(dc, ob2);
    DeleteObject(ib);
}'''
s = s[:i] + new + s[j:]
open(p, 'w', encoding='utf-8', newline='').write(s)
print('ok: DrawInfoIcon → 圆角三角形（PathRoundPoly 新增）')
