# -*- coding: utf-8 -*-
"""p149: 清理「标题是播放进度」的记录（如 "00:01 / 02:00"），并从源头拦住

现象：这类记录点开后页面当然和标题对不上（标题根本不是标题）。
修法：
1) 采集 JS：bestTitle 最终结果若是「纯时间/进度」→ 返回空（让位给下一个候选），
   cardMeta 里再兜一层；空标题时用第一条正文块做标题；
2) C++：RbOnContent 收到 progress 型标题时清空，入库时用首块文本兜底；
3) 库内历史数据：标题是进度的记录，改用全文首行做标题（没有正文的、且无链接的一并删除）。
"""
import io
import re
import sqlite3
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()


def step(old, new, tag, cnt=1):
    global s
    if s.count(old) != cnt:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new, cnt)
    io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


# ---- JS：进度型标题判空（bestTitle 返回后统一兜一层） ----
step("""    var title=bestTitle(c) || document.title || '';
    var url;
    if(aweme)          url = 'https://www.douyin.com/video/' + aweme;   // 真视频链接（身份稳定）""",
     """    var title=bestTitle(c) || '';
    // 进度/时长/纯数字行不是标题（"00:01 / 02:00"）→ 置空，交给正文首块兜底
    if(/^[\\d\\s:/.\\-]*\\d\\s*[:/]\\s*\\d[\\d\\s:/.]*$/.test(title)) title='';
    if(!title) title = document.title || '';
    var url;
    if(aweme)          url = 'https://www.douyin.com/video/' + aweme;   // 真视频链接（身份稳定）""",
     'JS 进度型标题判空')

# ---- C++：进度型标题清洗 + 首块兜底 ----
step("""    if (pageTitle.empty()) pageTitle = url;
    if (pageTitle.size() > 120) pageTitle = pageTitle.substr(0, 120);""",
     """    // 进度/时长类噪声不能当记录标题（现象：点开网页和标题完全对不上）
    if (LooksLikeProgressTitle(pageTitle)) pageTitle.clear();
    if (pageTitle.empty()) pageTitle = url;
    if (pageTitle.size() > 120) pageTitle = pageTitle.substr(0, 120);""",
     'C++ 清洗进度型标题')

# 新增判定函数（放在 IsJunkTitle 之后）
step("""static void AiGatePush(const std::string& pl, const std::string& ti, const std::string& au,
                       const std::string& ur, bool fromDrop, int kwSev);""",
     """// 「纯时间/进度」型文本：00:01 / 02:00、03:13、1:02:03、00:00/00:30 等 —— 不能当标题
static bool LooksLikeProgressTitle(const std::string& t) {
    std::string x;
    for (char c : t) { if (c != ' ' && c != '\\t') x.push_back(c); }
    if (x.empty() || x.size() > 24) return false;
    int digits = 0, colons = 0;
    for (char c : x) {
        if (c >= '0' && c <= '9') digits++;
        else if (c == ':') colons++;
        else if (c != '/' && c != '-' && c != '.' && c != '%') return false;
    }
    return digits >= 2 && colons >= 1;
}
static void AiGatePush(const std::string& pl, const std::string& ti, const std::string& au,
                       const std::string& ur, bool fromDrop, int kwSev);""",
     'LooksLikeProgressTitle')

# 入库时：标题仍是 URL / 空 → 用首块正文兜底
step("""        for (auto& b : blocks) C.appendContent(plat, pageTitle, url, b, nullptr);
    }""",
     """        // 标题兜底：仍是 url 或空 → 用首块正文当标题（比进度行/裸链接可读）
        const std::string t0 = blocks.empty() ? std::string() : blocks[0].substr(0, 60);
        if (!t0.empty() && (pageTitle == url || pageTitle.empty() || LooksLikeProgressTitle(pageTitle)))
            pageTitle = t0;
        for (auto& b : blocks) C.appendContent(plat, pageTitle, url, b, nullptr);
    }""",
     '入库标题首块兜底')

print('done')
