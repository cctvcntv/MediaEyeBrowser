# -*- coding: utf-8 -*-
"""F1 代码质量修复（D1 静态扫描发现）：
   ① C4129 非法转义序列 ② sprintf → _snprintf_s ③ 移除 dl: 临时调试痕迹
   ④ 调试日志有界化（超过 2MB 轮转为 .1，避免安装目录无限增长）"""
f = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
c = r'D:\AIbrower\MediaEyeBrowser\core.cpp'


def rep(path, old, new, tag, cnt=1):
    s = open(path, encoding='utf-8').read()
    n = s.count(old)
    assert n == cnt, '%s: %d' % (tag, n)
    open(path, 'w', encoding='utf-8', newline='').write(s.replace(old, new))
    print('ok:', tag)


# ① C4129：\< 非法转义
rep(f, r'''    return t.find_first_of("\t\r\n\"\'\<>") == std::string::npos;''',
    r'''    return t.find_first_of("\t\r\n\"'<>") == std::string::npos;''', 'C4129 非法转义')

# ② sprintf → 有界格式化（core.cpp 三处）
rep(c, '''                else if ((unsigned char)c < 0x20) { char buf[8]; sprintf(buf, "\\\\u%04x", c); o << buf; }''',
    '''                else if ((unsigned char)c < 0x20) {
                    char buf[8];
                    _snprintf_s(buf, sizeof(buf), _TRUNCATE, "\\\\u%04x", (unsigned char)c);
                    o << buf;
                }''', 'sprintf→snprintf (unicode escape)')
rep(c, '''    char buf[32];
    sprintf(buf, "%04d-%02d-%02d %02d:%02d", st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute);
    return buf;''',
    '''    char buf[32];
    _snprintf_s(buf, sizeof(buf), _TRUNCATE, "%04d-%02d-%02d %02d:%02d",
                st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute);
    return buf;''', 'sprintf→snprintf (nowStr)')
rep(c, '''    char buf[16];
    sprintf(buf, "%08x", h);
    return buf;''',
    '''    char buf[16];
    _snprintf_s(buf, sizeof(buf), _TRUNCATE, "%08x", h);
    return buf;''', 'sprintf→snprintf (hashOf)')

# ③ 移除下载验证的临时调试痕迹
rep(f, '''                    char db2[120];
                    sprintf_s(db2, "dl: 1.5s 复核 IsDefaultDownloadDialogOpen=%d", (int)op);
                    MobileDebug(db2);
''', '''                    (void)op;   // 复核结果仅用于开发验证，不再写入调试日志
''', 'remove dl: 复核 trace')
rep(f, '''                char dbuf[200];
                sprintf_s(dbuf, "dl: OpenDefaultDownloadDialog hr=0x%08X open=%d", (unsigned)hr2, (int)open);
                MobileDebug(dbuf);
''', '''                (void)open;
''', 'remove dl: open trace')

# ④ 调试日志有界化：新增轮转助手 + 两处写入前调用
rep(f, '''static void MobileDebug(const char* s) {
    FILE* f = nullptr;
    if (_wfopen_s(&f, L"mobile_debug.log", L"ab") == 0 && f) {''',
    '''// 有界调试日志：单文件超过 2MB 时轮转为 <name>.1（只保留最近一份），避免安装目录无限增长
#define MEB_LOG_MAX_BYTES (2ULL * 1024ULL * 1024ULL)
static void LogRotateIfBig(const wchar_t* path) {
    WIN32_FILE_ATTRIBUTE_DATA fad = {};
    if (!GetFileAttributesExW(path, GetFileExInfoStandard, &fad)) return;   // 不存在则无需轮转
    ULARGE_INTEGER sz;
    sz.LowPart = fad.nFileSizeLow;
    sz.HighPart = fad.nFileSizeHigh;
    if (sz.QuadPart < MEB_LOG_MAX_BYTES) return;
    std::wstring bak = std::wstring(path) + L".1";
    MoveFileExW(path, bak.c_str(), MOVEFILE_REPLACE_EXISTING);
}

static void MobileDebug(const char* s) {
    if (!s) return;
    LogRotateIfBig(L"mobile_debug.log");
    FILE* f = nullptr;
    if (_wfopen_s(&f, L"mobile_debug.log", L"ab") == 0 && f) {''', 'LogRotateIfBig + MobileDebug')
rep(f, '''static void GateLog(const std::string& msg) {
    FILE* f = nullptr;
    if (_wfopen_s(&f, L"gate_debug.log", L"ab") == 0 && f) {''',
    '''static void GateLog(const std::string& msg) {
    LogRotateIfBig(L"gate_debug.log");
    FILE* f = nullptr;
    if (_wfopen_s(&f, L"gate_debug.log", L"ab") == 0 && f) {''', 'GateLog bounded')
print('F1 完成')
