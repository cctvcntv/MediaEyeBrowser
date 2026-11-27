import io
p = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(p, encoding='utf-8', newline='').read()

def rep(a, b, tag, cnt=1):
    global s
    if s.count(a) != cnt:
        print('[FAIL]', tag, s.count(a))
        return False
    s = s.replace(a, b, cnt)
    print('[ok]', tag)
    return True

# ① 对比度兜底：任何主题下保证图标与背景至少 3:1
rep('static COLORREF BlendCol(',
    '''// 前景色兜底：与背景对比度不足 3:1 时改用深/浅中性色（WCAG 非文本 ≥3:1）
static COLORREF ContrastFg(COLORREF bg, COLORREF prefer) {
    auto lum = [](COLORREF c) {
        auto f = [](double x) { x /= 255.0; return x <= 0.03928 ? x / 12.92 : pow((x + 0.055) / 1.055, 2.4); };
        double r = f((double)(c & 0xFF)), g = f((double)((c >> 8) & 0xFF)), b = f((double)((c >> 16) & 0xFF));
        return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    double lb = lum(bg), lf = lum(prefer);
    double hi = lb > lf ? lb : lf, lo = lb > lf ? lf : lb;
    if ((hi + 0.05) / (lo + 0.05) >= 3.0) return prefer;
    return lb > 0.45 ? RGB(60, 64, 67) : RGB(232, 234, 237);
}

static COLORREF BlendCol(''', '对比度兜底 ContrastFg')

# ② 网页标签 ✕：用兜底色 + hover 圆底加深
rep('''            if (active || tabHot2) {
                int ccx = (r.left + r.right) / 2, ccy = (r.top + r.bottom) / 2;
                if (tabHot2) {
                    int rr2 = D(9);
                    COLORREF hbg = BlendCol(active ? g_chromeActive : g_chromeBar, g_chromeTextOn, 12);''',
'''            if (active || tabHot2) {
                int ccx = (r.left + r.right) / 2, ccy = (r.top + r.bottom) / 2;
                if (tabHot2) {
                    int rr2 = D(9);
                    COLORREF hbg = BlendCol(active ? g_chromeActive : g_chromeBar, g_chromeTextOn, 16);''',
    '✕ hover 圆底加深')
rep('''                DrawX(dc, ccx, ccy, 4, g_chromeIcon);
            }
        }
        return true;
    }
    if (id >= ID_BM_BASE && id < ID_BM_MANAGE) {''',
'''                DrawX(dc, ccx, ccy, 4, ContrastFg(active ? g_chromeActive : g_chromeBar, g_chromeIcon));   // 保证与底色有 3:1
            }
        }
        return true;
    }
    if (id >= ID_BM_BASE && id < ID_BM_MANAGE) {''', '网页标签 ✕ 对比度')

# ③ 工作台标签 ✕ 同样兜底
rep('''            DrawX(dc, ccx, ccy, 4, g_chromeIcon);
        }
        return true;
    }
    if (id >= 3000 && id < 4000) {''',
'''            DrawX(dc, ccx, ccy, 4, ContrastFg(active ? g_chromeActive : g_chromeBar, g_chromeIcon));
        }
        return true;
    }
    if (id >= 3000 && id < 4000) {''', '工作台 ✕ 对比度')

# ④ 「＋」新建标签：加条底色 + hover 圆底（Chrome 观感）
rep('''    if (id == ID_TAB_NEW) {
        // ＋：紧跟在最后一个标签后
        DrawPlus(dc, (r.left + r.right) / 2, (r.top + r.bottom) / 2, 6, g_chromeIcon);
        return true;
    }''',
'''    if (id == ID_TAB_NEW) {
        // ＋：紧跟在最后一个标签后（Chrome：条底色 + hover 圆底）
        int hp = 0;
        auto ha = g_hoverAnim.find(ds->hwndItem);
        if (ha != g_hoverAnim.end()) hp = ha->second;
        HBRUSH bb = CreateSolidBrush(g_chromeBar);
        FillRect(dc, &r, bb);
        DeleteObject(bb);
        int cx = (r.left + r.right) / 2, cy = (r.top + r.bottom) / 2;
        if (hp > 3) {
            int rad = D(13);
            COLORREF hc = BlendCol(g_chromeBar, g_chromeTextOn, 10 * hp / 100);
            HBRUSH hb = CreateSolidBrush(hc);
            HPEN hpn = CreatePen(PS_SOLID, 1, hc);
            HGDIOBJ o1 = SelectObject(dc, hb), o2 = (HGDIOBJ)SelectObject(dc, hpn);
            Ellipse(dc, cx - rad, cy - rad, cx + rad + 1, cy + rad + 1);
            SelectObject(dc, o1); SelectObject(dc, o2);
            DeleteObject(hb); DeleteObject(hpn);
        }
        DrawPlus(dc, cx, cy, 6, ContrastFg(g_chromeBar, g_chromeIcon));
        return true;
    }''', '＋ 按钮 hover 圆底')

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('done')
