# -*- coding: utf-8 -*-
"""需求①：打开收藏站点（新增标签）时，已打开的标签不再重排跳动。
   根因：RefreshTabBar 在「标签总宽 > 可用宽」时对所有标签等比收缩 → 标签多时
   新增一个标签会让已有标签全部变窄/位移（用户现象：标签跳动）。
   改为：① 每个标签的宽度只在首次创建时按标题计算并**固化**（tabW），之后窗口/标签数变化不重算；
        ② 总宽超预算时，只从**最新（最右）**的标签开始压缩，直到放得下（下限 MINW）；
        ③ 仍放不下才动更早的标签（不可避免时）。
   附带：收藏夹文件夹/更多收藏面板打开时，对缺少图标的条目补一次 favicon 抓取，
        图标到达后立即重绘面板（此前一直是首字母占位方块）。"""
h = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(h, encoding='utf-8').read()


def rep(old, new, tag, cnt=1):
    global s
    n = s.count(old)
    assert n == cnt, '%s: %d' % (tag, n)
    s = s.replace(old, new)
    open(h, 'w', encoding='utf-8', newline='').write(s)
    print('ok:', tag)


# ① BrowserTab 增加固化宽度字段
rep('''    int tabId;''', '''    int tabId;
    int tabW = 0;          // 标签宽度（首次创建时固化，避免新增标签时已有标签重排）''', 'BrowserTab.tabW')

i = s.find('static void RefreshTabBar() {')
j = s.find('static void RefreshTabBar() {', i + 10)
seg = s[i:j]
old_nat = '''    // 1) 自然宽度（按标题长度，上下限 60-250）
    std::vector<int> ws(n);
    long long nat = 0;
    for (int i = 0; i < n; i++) {
        int w = TextWDesign(g_tabs[i].title, UiFont()) + 56;   // 实测文字宽（中文不再被低估）
        if (w < 130) w = 130;
        if (w > MAXW) w = MAXW;
        ws[i] = w;
        nat += w;
    }'''
assert seg.count(old_nat) == 1, 'anchor 宽度计算'
new_nat = '''    // 1) 宽度：首次创建时按标题计算并固化到 g_tabs[i].tabW；之后不再重算
    //    （重算会让已有标签在新增/增删标签时整体变宽变窄 → 用户看到"标签跳动"）
    std::vector<int> ws(n);
    for (int i = 0; i < n; i++) {
        if (g_tabs[i].tabW <= 0) {
            int w = TextWDesign(g_tabs[i].title, UiFont()) + 56;   // 实测文字宽（中文不再被低估）
            if (w < 130) w = 130;
            if (w > MAXW) w = MAXW;
            g_tabs[i].tabW = w;
        }
        ws[i] = g_tabs[i].tabW;
    }
    long long nat = 0;
    for (int i = 0; i < n; i++) nat += ws[i];
    // 1b) 超预算时只压缩"最新（最右）"的标签，保证已打开标签位置不动
    {
        long long fixedW = (long long)TABSPACE * n + PLUSW + x0 + (g_workbenchTab ? WBW + TABSPACE : 0);
        long long over = nat + fixedW - maxRight;
        for (int i = n - 1; i >= 0 && over > 0; i--) {          // 从最右往左压
            int cut = (int)(over > (ws[i] - MINW) ? (ws[i] - MINW) : over);
            if (cut > 0) { ws[i] -= cut; over -= cut; }
        }
    }'''
s = s.replace(old_nat, new_nat, 1)
open(h, 'w', encoding='utf-8', newline='').write(s)
print('ok: 标签宽度固化 + 只压缩新标签')

# ② 收藏面板补图标：打开面板时为缺图标条目补抓，图标到达即重绘面板
rep('''static void BmPanelOpen(const std::vector<Bookmark>& items, RECT anchor) {''',
    '''static void FetchIconAsync(int bmId, const std::string& url);
static void BmPanelOpen(const std::vector<Bookmark>& items, RECT anchor) {
    // 面板里常有缺 favicon 的条目（显示首字母占位方块）→ 打开面板时补抓一次，到达即重绘
    for (auto& b : items)
        if (!b.isFolder && !b.url.empty() && !g_iconCache.count(b.id)) FetchIconAsync(b.id, b.url);''',
    '面板补图标')

rep('''    case WM_APP_ICON_READY: {''',
    '''    case WM_APP_ICON_READY: {
        if (g_bmPanelHwnd && IsWindowVisible(g_bmPanelHwnd)) InvalidateRect(g_bmPanelHwnd, nullptr, TRUE);''',
    '图标到达重绘面板')
print('完成')
