# -*- coding: utf-8 -*-
"""修正：PathRoundPoly 用 AngleArc 时凸角弧长方向不可控（顶角裂开、底角外翻小脚）。
   改为三次贝塞尔近似圆角（控制点系数 0.5523）——光滑、可控、无方向歧义；
   同时把圆角半径由 r/3 收到 r/5（用户要的是「三个角圆润一点」而非大圆角）。"""
p = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(p, encoding='utf-8').read()

old = '''    MoveToEx(dc, (int)ax[0], (int)ay[0], nullptr);
    for (int i = 0; i < n; ++i) {
        const double kPi = 3.14159265358979323846;
        double sa = atan2(ay[i] - pts[i].y, ax[i] - pts[i].x) * 180.0 / kPi;
        double sb = atan2(by[i] - pts[i].y, bx[i] - pts[i].x) * 180.0 / kPi;
        double sw = sb - sa;
        while (sw > 180.0) sw -= 360.0;          // 凸角取短弧（即圆角那一段）
        while (sw < -180.0) sw += 360.0;
        AngleArc(dc, pts[i].x, pts[i].y, (DWORD)rad, (float)sa, (float)sw);
    }
    CloseFigure(dc);'''
new = '''    MoveToEx(dc, (int)ax[0], (int)ay[0], nullptr);
    const double K = 0.5522847498;               // 三次贝塞尔逼近圆弧的控制点系数
    for (int i = 0; i < n; ++i) {
        if (i > 0) LineTo(dc, (int)ax[i], (int)ay[i]);      // 上一条边的剩余段
        POINT bc[3];
        bc[0].x = (LONG)(ax[i] + (pts[i].x - ax[i]) * K);   // 控制点 1
        bc[0].y = (LONG)(ay[i] + (pts[i].y - ay[i]) * K);
        bc[1].x = (LONG)(bx[i] + (pts[i].x - bx[i]) * K);   // 控制点 2
        bc[1].y = (LONG)(by[i] + (pts[i].y - by[i]) * K);
        bc[2].x = (LONG)bx[i];                              // 弧终点（本角另一侧切点）
        bc[2].y = (LONG)by[i];
        if (bc[0].x == (LONG)ax[i] && bc[0].y == (LONG)ay[i]) bc[0].x += 1;   // 防退化
        PolyBezierTo(dc, bc, 3);
    }
    CloseFigure(dc);'''
assert s.count(old) == 1, s.count(old)
s = s.replace(old, new, 1)

# 圆角半径：r/3 → r/5（更克制），下限 D(2)
oldr = '    const int rad = (std::max)(D(3), r / 3);                               // 三处一致的圆角半径'
newr = '    const int rad = (std::max)(D(2), r / 5);                               // 三处一致的圆角半径（圆润但不过头）'
assert s.count(oldr) == 1
s = s.replace(oldr, newr, 1)

open(p, 'w', encoding='utf-8', newline='').write(s)
print('ok: 贝塞尔圆角 + 半径 r/5')
