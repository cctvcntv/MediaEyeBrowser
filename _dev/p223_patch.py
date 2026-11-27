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

# ① 标签本体形状：只圆左上角 + 右上与底部保持方角；严格贴合标签高度（去掉 +D(12) 越界）
old_tab = '''    {
        HRGN rg = CreateRoundRectRgn(r.left, r.top, r.right + 1, r.bottom + D(12), D(9), D(9));   // 左上大圆角
        // 右侧改方角：本标签底色与右侧 ✕ 按钮底色必须拼成"一个形状"，
        // 否则两处上圆角之间会露出一条标签栏底色（用户看到"两个连着的圆角"）
        {
            HRGN rq = CreateRectRgn((r.left + r.right) / 2, r.top, r.right + 1, r.bottom + D(12));
            CombineRgn(rg, rg, rq, RGN_OR);
            DeleteObject(rq);
        }
        HBRUSH br = CreateSolidBrush(bg);
        FillRgn(dc, rg, br);
        DeleteObject(rg);
        DeleteObject(br);
        // 底部改直角（覆盖圆角下弧）
        HBRUSH br2 = CreateSolidBrush(bg);
        RECT bt = { r.left, r.bottom - D(4), r.right, r.bottom };
        FillRect(dc, &bt, br2);
        DeleteObject(br2);
    }'''

new_tab = '''    {
        // Chrome 标签形状：上半圆角（半径≈10）+ 底部方角，高度严格等于标签高度
        const int rad = D(10);
        HRGN rg = CreateRoundRectRgn(r.left, r.top, r.right + 1, r.bottom + 1, rad, rad);
        {   // 右半改方角：与右侧 ✕ 区块拼成"一个形状"
            HRGN rq = CreateRectRgn((r.left + r.right) / 2, r.top, r.right + 1, r.bottom + 1);
            CombineRgn(rg, rg, rq, RGN_OR);
            DeleteObject(rq);
        }
        {   // 底部改方角：避免圆角下弧在标签栏留下缺口/色块
            HRGN rq2 = CreateRectRgn(r.left, r.bottom - rad, r.right + 1, r.bottom + 1);
            CombineRgn(rg, rg, rq2, RGN_OR);
            DeleteObject(rq2);
        }
        HBRUSH br = CreateSolidBrush(bg);
        FillRgn(dc, rg, br);
        DeleteObject(rg);
        DeleteObject(br);
    }'''

rep(old_tab, new_tab, '标签形状：半圆上角 + 方底 + 不越界')

# ② 关闭按钮区：必须真正 FillRgn（原来 region 建了却从没填充 → 露出标签栏底色 = 灰色方块）
old_close = '''        {
            COLORREF bg = active ? g_chromeActive : BlendCol(g_chromeBar, g_chromeTextOn, 7 * hoverProg / 100);
            HBRUSH br = CreateSolidBrush(bg);
            RECT fr = { r.left - D(1), r.top, r.right + D(1), r.bottom };
            HRGN frg = CreateRoundRectRgn(fr.left, fr.top, fr.right, fr.bottom + D(12), D(9), D(9));
            {   // 左侧方角：与所属标签的底色无缝衔接（不留缺口）
                HRGN fq = CreateRectRgn(fr.left, fr.top, (fr.left + fr.right) / 2, fr.bottom + D(12));
                CombineRgn(frg, frg, fq, RGN_OR);
                DeleteObject(fq);
            }
            DeleteObject(br);
            HBRUSH br2 = CreateSolidBrush(bg);
            RECT bt = { r.left, r.bottom - D(4), r.right, r.bottom };
            FillRect(dc, &bt, br2);
            DeleteObject(br2);
        }'''

new_close = '''        {
            // 与左侧标签同底色、同高度；左半方角、右上圆角、底部方角 —— 两块拼成一个 Chrome 标签
            COLORREF bg = active ? g_chromeActive : BlendCol(g_chromeBar, g_chromeTextOn, 7 * hoverProg / 100);
            const int rad = D(10);
            HRGN frg = CreateRoundRectRgn(r.left, r.top, r.right + 1, r.bottom + 1, rad, rad);
            {   // 左半方角
                HRGN fq = CreateRectRgn(r.left, r.top, (r.left + r.right) / 2, r.bottom + 1);
                CombineRgn(frg, frg, fq, RGN_OR);
                DeleteObject(fq);
            }
            {   // 底部方角
                HRGN fq2 = CreateRectRgn(r.left, r.bottom - rad, r.right + 1, r.bottom + 1);
                CombineRgn(frg, frg, fq2, RGN_OR);
                DeleteObject(fq2);
            }
            HBRUSH br = CreateSolidBrush(bg);
            FillRgn(dc, frg, br);
            DeleteObject(br);
            DeleteObject(frg);
        }'''

rep(old_close, new_close, '关闭区：真正填充 + 右上圆角 + 方底')

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('done')
