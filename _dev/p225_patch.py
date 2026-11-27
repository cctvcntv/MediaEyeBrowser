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

# 网页标签 ✕：自身 hover 也算（否则鼠标移到 ✕ 上时 tab 的 ME_HOT 清空 → ✕ 消失）
old = '''        bool active = (idx == g_activeTab);
        int hoverProg = 0;
        if (HWND owner = (idx >= 0) ? GetDlgItem(g_hwnd, 3000 + idx) : nullptr) {   // 跟随所属标签的 hover
            auto it = g_hoverAnim.find(owner);
            if (it != g_hoverAnim.end()) hoverProg = it->second;
        }'''
new = '''        bool active = (idx == g_activeTab);
        int hoverProg = 0;
        if (HWND owner = (idx >= 0) ? GetDlgItem(g_hwnd, 3000 + idx) : nullptr) {   // 跟随所属标签的 hover
            auto it = g_hoverAnim.find(owner);
            if (it != g_hoverAnim.end()) hoverProg = it->second;
        }
        // ✕ 自身的 hover 也要算：鼠标从标签移到 ✕ 上时，标签的 ME_HOT 会清空，
        // 若只看标签状态，✕ 会在指针压上来的一瞬间消失（用户反馈的现象）
        if (GetPropW(ds->hwndItem, L"ME_HOT") != nullptr) hoverProg = 100;'''
rep(old, new, '✕ 区：自身 hover 计入')

# 工作台 ✕ 同样处理
old2 = '''        bool active = g_consoleMode;
        int hoverProg = 0;
        if (HWND owner = GetDlgItem(g_hwnd, ID_TAB_WORKBENCH)) {
            auto it = g_hoverAnim.find(owner);
            if (it != g_hoverAnim.end()) hoverProg = it->second;
        }'''
new2 = '''        bool active = g_consoleMode;
        int hoverProg = 0;
        if (HWND owner = GetDlgItem(g_hwnd, ID_TAB_WORKBENCH)) {
            auto it = g_hoverAnim.find(owner);
            if (it != g_hoverAnim.end()) hoverProg = it->second;
        }
        if (GetPropW(ds->hwndItem, L"ME_HOT") != nullptr) hoverProg = 100;   // 自身 hover 计入'''
rep(old2, new2, '工作台 ✕：自身 hover 计入')

# ✕ 可见性判定：用 hoverProg（已含自身 hover）而不是 tabHot2
rep('''        {   // Chrome：✕ 只在激活标签或鼠标真在该标签上时显现；hover 时带圆形底
            bool tabHot2 = false;
            if (HWND ownerTab2 = GetDlgItem(g_hwnd, 3000 + idx))
                tabHot2 = GetPropW(ownerTab2, L"ME_HOT") != nullptr;
            if (active || tabHot2) {
                int ccx = (r.left + r.right) / 2, ccy = (r.top + r.bottom) / 2;
                if (tabHot2) {''',
'''        {   // Chrome：✕ 只在激活标签或鼠标在标签/✕ 上时显现；hover 时带圆形底
            bool tabHot2 = (hoverProg > 0);
            if (active || tabHot2) {
                int ccx = (r.left + r.right) / 2, ccy = (r.top + r.bottom) / 2;
                if (tabHot2) {''',
    '✕ 可见性用 hoverProg')

# 工作台 ✕ 可见性同步
rep('''        bool tabHot = false;
        if (HWND ownerTab = GetDlgItem(g_hwnd, ID_TAB_WORKBENCH))
            tabHot = GetPropW(ownerTab, L"ME_HOT") != nullptr;
        if (active || tabHot) {''',
'''        bool tabHot = (hoverProg > 0);
        if (active || tabHot) {''',
    '工作台 ✕ 可见性用 hoverProg')

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('done')
