# -*- coding: utf-8 -*-
"""p126b: 平台识别下沉到 core（成员函数版）+ 历史数据规范化"""
import io
import sys

ROOT = r'D:\AIbrower\MediaEyeBrowser'
MAIN = ROOT + r'\main.cpp'
CORE = ROOT + r'\core.cpp'
COREH = ROOT + r'\core.h'

s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()
start = s.find('// ==================== 平台识别（域名 → 平台 id / 中文名） ====================')
if start < 0:
    print('[FAIL] main.cpp 平台块未找到'); sys.exit(1)
gstart = s.find('static std::string PlatGuess', start)
i = s.find('{', gstart)
depth, j = 0, i
while j < len(s):
    if s[j] == '{':
        depth += 1
    elif s[j] == '}':
        depth -= 1
        if depth == 0:
            break
    j += 1
block = s[start:j + 1]
if 'kPlatformDefs' not in block or 'PlatformFromUrl' not in block:
    print('[FAIL] 摘取异常'); sys.exit(1)
s = s[:start] + s[j + 1:]
io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
print('[ok] main.cpp 摘除平台块 (%d 字符)' % len(block))

core_block = (block.replace('static std::wstring PlatZh(', 'std::wstring PlatZh(')
                   .replace('static std::string PlatformFromUrl(', 'std::string PlatformFromUrl(')
                   .replace('static std::string PlatGuess(', 'std::string PlatGuess(')
                   .replace('    { "81.cn",            "mil81",       L"中国军网" },',
                            '    { "81.cn",            "mil81",       L"中国军网" },\n'
                            '    { "mil.cn",           "mil81",       L"中国军网" },'))
# 去掉文件级 static 表的前置注释里"static"（保留 static const 以免外部链接冲突）——保持不变即可

# core.h：自由函数声明 + 成员函数声明
h = io.open(COREH, 'r', encoding='utf-8', newline='').read()
if 'PlatformFromUrl' not in h:
    anchor = 'std::wstring u8to16(const std::string& s);'
    if h.count(anchor) != 1:
        print('[FAIL] core.h anchor'); sys.exit(1)
    h = h.replace(anchor,
                  '// 平台识别（域名 → 平台 id / 中文名），main 与 core 共用同一张表\n'
                  'std::string  PlatformFromUrl(const std::string& url);\n'
                  'std::string  PlatGuess(const std::string& url);\n'
                  'std::wstring PlatZh(const std::string& platformId);\n\n' + anchor)
    io.open(COREH, 'w', encoding='utf-8', newline='').write(h)
    print('[ok] core.h 自由函数声明')

if 'normalizePlatforms' not in h:
    # 在 AppCore 类里插入（跟随 platformDist 声明）
    anchor2 = 'platformDist'
    k = h.find(anchor2)
    if k < 0:
        print('[FAIL] core.h platformDist 未找到'); sys.exit(1)
    ls = h.rfind('\n', 0, k) + 1
    h = h[:ls] + '    int normalizePlatforms();   // 历史数据平台规范化（幂等）\n' + h[ls:]
    io.open(COREH, 'w', encoding='utf-8', newline='').write(h)
    print('[ok] core.h 成员函数声明')

c = io.open(CORE, 'r', encoding='utf-8', newline='').read()
normalize = r'''
// 历史数据规范化：platform 为空 / 存的是裸域名 → 按 url 重算（custom* 保留）
int AppCore::normalizePlatforms() {
    if (!m) return 0;
    sqlite3* db = m->db;
    if (!db) return 0;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(db, "SELECT id,COALESCE(platform,''),COALESCE(url,'') FROM posts",
                           -1, &st, nullptr) != SQLITE_OK)
        return 0;
    std::vector<std::pair<long long, std::string>> fix;
    while (sqlite3_step(st) == SQLITE_ROW) {
        long long id = sqlite3_column_int64(st, 0);
        const unsigned char* pt = sqlite3_column_text(st, 1);
        const unsigned char* ut = sqlite3_column_text(st, 2);
        std::string plat = pt ? (const char*)pt : "";
        std::string url  = ut ? (const char*)ut : "";
        if (plat.rfind("custom", 0) == 0) continue;          // 自定义站点保留
        if (url.empty()) continue;
        std::string want = PlatformFromUrl(url);
        if (want == "generic") {
            if (!plat.empty()) continue;                     // 已有平台名就留着
        }
        if (want != plat) fix.emplace_back(id, want);
    }
    sqlite3_finalize(st);
    if (fix.empty()) return 0;
    sqlite3_exec(db, "BEGIN", nullptr, nullptr, nullptr);
    sqlite3_stmt* up = nullptr;
    if (sqlite3_prepare_v2(db, "UPDATE posts SET platform=?1 WHERE id=?2", -1, &up, nullptr) == SQLITE_OK) {
        for (auto& kv : fix) {
            sqlite3_bind_text(up, 1, kv.second.c_str(), -1, SQLITE_TRANSIENT);
            sqlite3_bind_int64(up, 2, kv.first);
            sqlite3_step(up);
            sqlite3_reset(up);
        }
        sqlite3_finalize(up);
    }
    sqlite3_exec(db, "COMMIT", nullptr, nullptr, nullptr);
    return (int)fix.size();
}
'''
if 'normalizePlatforms' not in c:
    anchor = 'std::vector<std::pair<std::string, int>> AppCore::platformDist() {'
    if c.count(anchor) != 1:
        print('[FAIL] core.cpp platformDist anchor'); sys.exit(1)
    c = c.replace(anchor, core_block + '\n' + normalize + '\n' + anchor)
    print('[ok] core.cpp 平台表 + normalizePlatforms')

if 'normalizePlatforms();' not in c:
    anchor2 = 'sqlite3_exec(db, "ALTER TABLE alerts ADD COLUMN content TEXT", nullptr, nullptr, nullptr);'
    if c.count(anchor2) != 1:
        print('[FAIL] init 调用点'); sys.exit(1)
    call = ('    // 平台规范化（幂等）：把历史遗留的空平台 / 裸域名纠正为正式平台 id\n'
            '    { int nFix = normalizePlatforms();\n'
            '      if (nFix) { std::string msg = "platform-normalized: " + std::to_string(nFix) + "\\n";\n'
            '                  OutputDebugStringA(msg.c_str());\n'
            '                  if (FILE* f = fopen("mobile_debug.log", "a")) { fputs(msg.c_str(), f); fclose(f); } } }\n')
    c = c.replace(anchor2, call + anchor2)
    print('[ok] init 调用 normalizePlatforms')

io.open(CORE, 'w', encoding='utf-8', newline='').write(c)
print('done')
