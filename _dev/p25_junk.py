# -*- coding: utf-8 -*-
# p25: 提取结果过滤 UI 噪声标题（如「· 1周前」「搜索」「登录」等）
m = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(m, encoding='utf-8').read()
def rep(old, new, tag, n=1):
    global s
    assert s.count(old) == n, 'anchor x%d: %s' % (s.count(old), tag)
    s = s.replace(old, new)
    print('ok:', tag)

helper = '''// 提取结果噪声判定：UI 分隔符/相对时间/导航标签/纯符号 → 丢弃（避免「· 1周前」这类被当标题）
static bool IsJunkTitle(const std::string& t) {
    std::string x;
    for (char c : t) { if (c != ' ') x.push_back(c); }
    if (x.size() < 2) return true;
    if (x[0] == '\\xB7') return true;                       // 「·」开头的 UI 分隔行
    static const char* labels[] = { "搜索", "登录", "注册", "关注", "推荐", "首页", "热门", "直播", "同城",
                                    "朋友", "我的", "更多", "展开", "收起", "置顶", "广告", "下载", "客户端",
                                    "反馈", "设置", "分享", "收藏", "评论", "全选", "综合", "视频", "用户" };
    for (auto l : labels) if (x == l) return true;
    bool alldig = true;
    for (unsigned char c : x) {
        if (!(c >= '0' && c <= '9') && c != '.' && c != '%' && c != '-') { alldig = false; break; }
    }
    if (alldig) return true;
    // 相对时间：刚刚 / 3分钟前 / 1周前 / 昨天 / 前天 / 09-10
    if (x.find("前") != std::string::npos && x.size() <= 8) {
        bool hasDigit = false;
        for (char c : x) if (c >= '0' && c <= '9') hasDigit = true;
        if (hasDigit || x == "刚刚" || x == "昨天" || x == "前天") return true;
    }
    if (x == "刚刚" || x == "昨天" || x == "前天") return true;
    return false;
}

static void OnExtractResult(const std::string& jsonResult) {'''
rep('static void OnExtractResult(const std::string& jsonResult) {', helper, '1 helper')

# AI 过滤分支（12 空格缩进）
rep('''            std::string t = item.get("t") ? item.get("t")->str : "";
            if (t.empty()) continue;''',
    '''            std::string t = item.get("t") ? item.get("t")->str : "";
            if (t.empty() || IsJunkTitle(t)) continue;''',
    '2 loop1')

# 普通分支（8 空格缩进）
rep('''        std::string t = item.get("t") ? item.get("t")->str : "";
        if (t.empty()) continue;''',
    '''        std::string t = item.get("t") ? item.get("t")->str : "";
        if (t.empty() || IsJunkTitle(t)) continue;''',
    '3 loop2')

open(m, 'w', encoding='utf-8', newline='').write(s)
print('p25 ALL OK')
