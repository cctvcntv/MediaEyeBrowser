# -*- coding: utf-8 -*-
"""F7 修复：重启后 `streamBuf` 为空，而页面内容已入库（去重后不算新增）→
   右栏「实时信息」与面板信息流长期空白（用户现象：刷抖音"没有获取到实时信息"）。
   修法：启动时把最近入库的 N 条载入流缓冲，并在列表创建完成后立即填充一次。"""
import re

h = r'D:\AIbrower\MediaEyeBrowser\core.h'
c = r'D:\AIbrower\MediaEyeBrowser\core.cpp'
m = r'D:\AIbrower\MediaEyeBrowser\main.cpp'


def rep(path, old, new, tag, cnt=1):
    s = open(path, encoding='utf-8').read()
    n = s.count(old)
    assert n == cnt, '%s: %d' % (tag, n)
    open(path, 'w', encoding='utf-8', newline='').write(s.replace(old, new))
    print('ok:', tag)


# ① 声明
rep(h, '''    std::vector<Post> search(const std::string& kw, const std::string& platform, const std::string& sent, int limit);''',
    '''    std::vector<Post> search(const std::string& kw, const std::string& platform, const std::string& sent, int limit);
    void loadRecentStream(int limit = 200);   // 启动时把最近入库信息载入实时流缓冲（否则重启后右栏实时信息为空）''',
    'core.h 声明')

# ② 实现（紧随 search 之后）
rep(c, '''int AppCore::countAll() {''',
    '''// 启动时载入最近入库信息到实时流缓冲：页面内容已入库时（去重后不算"新增"），
// 若不载入则 streamBuf 为空 → 右栏「实时信息」与面板信息流长期空白（实测重启后必现）
void AppCore::loadRecentStream(int limit) {
    if (!m) return;
    if (!streamBuf.empty()) return;            // 已有数据不覆盖（避免打断正在累积的流）
    if (limit <= 0) limit = 200;
    streamBuf = search("", "", "", limit);     // 已按 id DESC 排序，与实时流"最新在前"一致
}

int AppCore::countAll() {''', 'core.cpp 实现')

# ③ 启动时载入
rep(m, '''    if (!AppCore::inst().init(u16to8(dir + L"mediaeye.db"))) {
        MessageBoxW(nullptr, L"数据库初始化失败", kAppTitle, MB_ICONERROR);
        return 1;
    }''',
    '''    if (!AppCore::inst().init(u16to8(dir + L"mediaeye.db"))) {
        MessageBoxW(nullptr, L"数据库初始化失败", kAppTitle, MB_ICONERROR);
        return 1;
    }
    AppCore::inst().loadRecentStream(200);   // 重启后右栏「实时信息」立即有内容（不用等新采集）''',
    '启动载入')

# ④ 列表创建完成后立即填充一次
rep(m, '''        col.cx = 122; col.pszText = (LPWSTR)L"链接";
        SendMessageW(g_streamList, LVM_INSERTCOLUMNW, 2, (LPARAM)&col);''',
    '''        col.cx = 122; col.pszText = (LPWSTR)L"链接";
        SendMessageW(g_streamList, LVM_INSERTCOLUMNW, 2, (LPARAM)&col);
        RefreshStreamList();   // 启动即填充（数据来自 loadRecentStream）''', '创建后填充')
print('F7 完成')
