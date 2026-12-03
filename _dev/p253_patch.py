# -*- coding: utf-8 -*-
"""p253: 翻译图标改为「译」单字 + 与邻位图标同尺寸 + 跟随主题配色；取消自动翻译

1 图标：单字「译」，字体与 键鼠/保存/截图/下载 同位字体；关闭=主题图标色，开启=主题主色 + 淡主色药丸
2 取消自动翻译：移除 NavigationCompleted 自动钩子、右键菜单「自动翻译其他语种页面」、tooltip 相关文案
3 保留 translate_auto 键的读取（旧配置不报错），但不再生效
"""
import io, sys

MAIN = r"D:\AIbrower\MediaEyeBrowser\main.cpp"
src = io.open(MAIN, encoding="utf-8", newline="").read()
applied = []


def rep(old, new, tag, count=1):
    global src
    n = src.count(old)
    if n != count:
        print("[FAIL] %s 期望 %d 实际 %d" % (tag, count, n))
        print("       %r" % (old[:140],))
        sys.exit(1)
    src = src.replace(old, new, count)
    applied.append(tag)


# ---------------- 1 图标绘制：文A → 单字「译」，主题配色 ----------------
old_draw = '''        if (id == ID_BTN_TRANS) {
            // 「文A」合成图标：左侧「文」右侧「A」，开启=主色+淡主色底，关闭=灰
            COLORREF ink = g_trOn ? g_chromeAcc : g_chromeTextOff;
            int cy = (r.top + r.bottom) / 2;
            if (g_trOn) {
                HBRUSH ab = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeAcc, 16));
                HRGN ar = CreateRoundRectRgn(r.left + D(2), r.top + D(3), r.right - D(2), r.bottom - D(3), D(7), D(7));
                FillRgn(dc, ar, ab);
                DeleteObject(ar);
                DeleteObject(ab);
            }
            HFONT f1 = GetFontBar();
            HFONT of1 = (HFONT)SelectObject(dc, f1);
            SetBkMode(dc, TRANSPARENT);
            SetTextColor(dc, ink);
            RECT rw = { r.left, r.top, r.left + (r.right - r.left) * 58 / 100, r.bottom };
            DrawTextW(dc, L"文", -1, &rw, DT_CENTER | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX);
            HFONT f2 = GetFontBar();
            HFONT of2 = (HFONT)SelectObject(dc, f2);
            RECT ra = { r.left + (r.right - r.left) * 52 / 100, r.top + D(2), r.right - D(3), r.bottom + D(2) };
            DrawTextW(dc, L"A", -1, &ra, DT_CENTER | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX);
            SelectObject(dc, of2);
            SelectObject(dc, of1);
            return true;
        }
'''
new_draw = '''        if (id == ID_BTN_TRANS) {
            // 单字「译」：尺寸与 🖱/💾/📷/📥 同位图标一致；颜色全部跟随当前主题
            //   关闭 = 主题图标色（与邻位图标同色）；开启 = 主题主色 + 淡主色药丸底
            bool hotT = GetPropW(ds->hwndItem, L"ME_HOT") != nullptr;
            COLORREF ink = g_trOn ? g_chromeAcc : (hotT || pressed ? g_chromeTextOn : g_chromeIcon);
            int hoverT = 0;
            {
                auto ht = g_hoverAnim.find(ds->hwndItem);
                if (ht != g_hoverAnim.end()) hoverT = ht->second;
            }
            COLORREF bgT = g_chromeActive;
            if (pressed) bgT = BlendCol(g_chromeActive, g_chromeAcc, 16);
            else if (g_trOn) bgT = BlendCol(g_chromeActive, g_chromeAcc, 14);
            else if (hoverT > 0) bgT = BlendCol(g_chromeActive, g_chromeTextOn, 7 * hoverT / 100);
            HBRUSH bk = CreateSolidBrush(bgT);
            FillRect(dc, &r, bk);
            DeleteObject(bk);
            if (g_trOn) {   // 开启态：药丸底 + 主色下缘，视觉与主题一致（不引入新色）
                HBRUSH pb2 = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeAcc, 14));
                HRGN pr2 = CreateRoundRectRgn(r.left + D(2), r.top + D(3), r.right - D(2), r.bottom - D(2), D(8), D(8));
                FillRgn(dc, pr2, pb2);
                DeleteObject(pr2);
                DeleteObject(pb2);
            }
            SetBkMode(dc, TRANSPARENT);
            SetTextColor(dc, ink);
            HFONT fT = GetFontBar();
            HFONT ofT = (HFONT)SelectObject(dc, fT);
            RECT rt2 = r;
            DrawTextW(dc, L"译", -1, &rt2, DT_CENTER | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX);
            SelectObject(dc, ofT);
            return true;
        }
'''
rep(old_draw, new_draw, "1 图标改为「译」+主题色")

# ---------------- 2 取消自动翻译 ----------------
# 2a 导航完成钩子
old_hook = '''                            // 自动翻译：开关+自动均开启时，等首屏渲染完再翻（其他语种才翻，中文页静默跳过）
                            if (g_trOn && g_trAuto) {
                                std::thread([tabId]() {
                                    Sleep(1200);
                                    if (g_hwnd) PostMessageW(g_hwnd, WM_APP_TRANS_AUTO, (WPARAM)tabId, 0);
                                }).detach();
                            }
'''
rep(old_hook, "", "2a 移除自动翻译钩子")

# 2b 消息分支
rep('''    case WM_APP_TRANS_AUTO:
        if (g_trOn && g_trAuto) TransRunTab((int)wp, true);
        return 0;
''', "", "2b 移除 WM_APP_TRANS_AUTO 分支")

# 2c 右键菜单去掉「自动翻译」
old_menu = '''    AppendOwned(m, 2, L"还原原文", true, false);
    AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
    AppendOwned(m, 3, L"自动翻译其他语种页面", true, g_trAuto);
    AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
    AppendOwned(m, 4, g_trOn ? L"关闭翻译" : L"开启翻译", true, false);
    AppendOwned(m, 5, L"翻译服务：检测状态", true, false);'''
new_menu = '''    AppendOwned(m, 2, L"还原原文", true, false);
    AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
    AppendOwned(m, 4, g_trOn ? L"关闭翻译" : L"开启翻译", true, false);
    AppendOwned(m, 5, L"翻译服务：检测状态", true, false);'''
rep(old_menu, new_menu, "2c 菜单去自动翻译")

old_cmd = '''    else if (cmd == 3) {
        g_trAuto = !g_trAuto;
        IniSetLine("translate_auto", g_trAuto ? "1" : "0");
        ToastMsg(g_trAuto ? "已开启：打开其他语种页面时自动翻译" : "已关闭自动翻译");
        if (g_trAuto && !g_trOn) TransSetOn(true);
    }
'''
rep(old_cmd, "", "2d 移除自动翻译命令分支")

# 2e tooltip 文案去掉右键设置以外的自动翻译暗示
rep('''    else if (id == ID_BTN_TRANS) return g_trOn ? L"网页翻译：已开启（本地离线，点击关闭 · 右键设置）"
                                               : L"一键翻译为中文（本地离线，点击开启 · 右键设置）";''',
    '''    else if (id == ID_BTN_TRANS) return g_trOn ? L"翻译：已开启（本地离线）· 点击关闭"
                                               : L"一键翻译为中文（本地离线）· 点击开启";''',
    "2e tooltip 文案")

# 2f 开关提示语去掉自动翻译提示
rep('        ToastMsg(g_trAuto ? "网页翻译已开启（自动翻译：开）" : "网页翻译已开启（本地离线）");',
    '        ToastMsg("翻译已开启（本地离线模型）");',
    "2f 开关提示")

io.open(MAIN, "w", encoding="utf-8", newline="").write(src)
print("[OK] main.cpp 已更新，应用 %d 处：" % len(applied))
for a in applied:
    print("     -", a)
