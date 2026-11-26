# -*- coding: utf-8 -*-
"""p126: 平台识别下沉到 core（main/core 共用一套），并做历史数据规范化
背景：库里存在 platform=''（852 条）、platform='81.mil.cn' / '127.0.0.1:8899'（旧逻辑把裸域名当平台）
     导致面板一律显示「通用」。现在：
     1) 表 + PlatformFromUrl/PlatZh/PlatGuess 移到 core.cpp，core.h 声明（DRY）；
     2) 新增 NormalizePlatforms()：按 url 重算 platform，空值 → generic，custom_* 不动；
     3) init() 里调用一次（幂等，仅日志输出改动条数）。
"""
import io
import sys

ROOT = r'D:\AIbrower\MediaEyeBrowser'
MAIN = ROOT + r'\main.cpp'
CORE = ROOT + r'\core.cpp'
COREH = ROOT + r'\core.h'

# ---------- 1) 从 main.cpp 摘出平台块 ----------
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()
start = s.find('// ==================== 平台识别（域名 → 平台 id / 中文名） ====================')
if start < 0:
    print('[FAIL] main.cpp 平台块未找到'); sys.exit(1)
end = s.find('// 收藏导入用：URL → 平台 id（未知返回空串，保持"无归属"语义）')
if end < 0:
    print('[FAIL] PlatGuess 注释未找到'); sys.exit(1)
# 找到 PlatGuess 函数结尾
i = s.find('{', s.find('static std::string PlatGuess', end))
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
    print('[FAIL] 摘取内容异常'); sys.exit(1)
s = s[:start] + s[j + 1:]
io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
print('[ok] main.cpp 摘除平台块 (%d 字符)' % len(block))

# 去掉 static 前缀，改写到 core.cpp
core_block = (block
              .replace('static const PlatformDef kPlatformDefs[]', 'static const PlatformDef kPlatformDefs[]')
              .replace('static std::wstring PlatZh(', 'std::wstring PlatZh(')
              .replace('static std::string PlatformFromUrl(', 'std::string PlatformFromUrl(')
              .replace('static std::string PlatGuess(', 'std::string PlatGuess('))

# ---------- 2) core.h 声明 ----------
h = io.open(COREH, 'r', encoding='utf-8', newline='').read()
decl = """// 平台识别（域名 → 平台 id / 中文名），main.cpp 与 core 共用同一张表
std::string  PlatformFromUrl(const std::string& url);
std::string  PlatGuess(const std::string& url);
std::wstring PlatZh(const std::string& platformId);
"""
if 'PlatformFromUrl' in h:
    print('[skip] core.h 已声明')
else:
    anchor = 'std::wstring u8to16(const std::string& s);'
    if h.count(anchor) != 1:
        print('[FAIL] core.h anchor'); sys.exit(1)
    h = h.replace(anchor, decl + '\n' + anchor)
    io.open(COREH, 'w', encoding='utf-8', newline='').write(h)
    print('[ok] core.h 声明')

# ---------- 3) core.cpp 插入表与函数 + 规范化 ----------
c = io.open(CORE, 'r', encoding='utf-8', newline='').read()
extra_row = '    { "mil.cn",          "mil81",       L"中国军网" },\n'
core_block = core_block.replace('    { "81.cn",            "mil81",       L"中国军网" },\n',
                                '    { "81.cn",            "mil81",       L"中国军网" },\n' + extra_row)

normalize = r'''
// 历史数据规范化：platform 为空 / 存的是裸域名 → 按 url 重算（custom_* 保留）
int NormalizePlatforms() {
    auto& C = AppCore::inst();
    sqlite3* db = C.db();
    if (!db) return 0;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(db, "SELECT id,COALESCE(platform,''),COALESCE(url,'') FROM posts", -1, &st, nullptr) != SQLITE_OK)
        return 0;
    std::vector<std::pair<long long, std::string>> fix;
    while (sqlite3_step(st) == SQLITE_ROW) {
        long long id = sqlite3_column_int64(st, 0);
        std::string plat = (const char*)sqlite3_column_text(st, 1) ? (const char*)sqlite3_column_text(st, 1) : "";
        std::string url = (const char*)sqlite3_column_text(st, 2) ? (const char*)sqlite3_column_text(st, 2) : "";
        if (plat.rfind("custom", 0) == 0) continue;            // 自定义站点保留
        std::string want = PlatformFromUrl(url);
        if (want == "generic") {
            if (plat.empty()) want = "generic";
            else continue;                                      // 保留已有（可能是老平台名）
        }
        if (want != plat) fix.emplace_back(id, want);
    }
    sqlite3_finalize(st);
    if (fix.empty()) return 0;
    sqlite3_exec(db, "BEGIN", nullptr, nullptr, nullptr);
    sqlite3_stmt* up = nullptr;
    sqlite3_prepare_v2(db, "UPDATE posts SET platform=?1 WHERE id=?2", -1, &up, nullptr);
    for (auto& kv : fix) {
        sqlite3_bind_text(up, 1, kv.second.c_str(), -1, SQLITE_TRANSIENT);
        sqlite3_bind_int64(up, 2, kv.first);
        sqlite3_step(up);
        sqlite3_reset(up);
    }
    sqlite3_finalize(up);
    sqlite3_exec(db, "COMMIT", nullptr, nullptr, nullptr);
    return (int)fix.size();
}
'''

if 'NormalizePlatforms' not in c:
    anchor = 'void AppCore::init() {'
    if c.count(anchor) != 1:
        print('[FAIL] core.cpp init anchor'); sys.exit(1)
    c = c.replace(anchor, core_block + '\n' + normalize + '\n' + anchor)
    print('[ok] core.cpp 平台表 + NormalizePlatforms')
else:
    print('[skip] core.cpp 已有 NormalizePlatforms')

# init() 里在建表之后调用一次
if 'NormalizePlatforms();' not in c:
    anchor2 = 'sqlite3_exec(db, "ALTER TABLE alerts ADD COLUMN content TEXT", nullptr, nullptr, nullptr);'
    if c.count(anchor2) != 1:
        print('[FAIL] init 调用点 anchor'); sys.exit(1)
    c = c.replace(anchor2,
                  '    // 平台规范化（幂等）：把历史遗留的空平台 / 裸域名纠正为正式平台 id\n'
                  '    { int n = NormalizePlatforms(); if (n) LogInfo(("platform-normalized: " + std::to_string(n)).c_str()); }\n'
                  + anchor2)
    print('[ok] init 调用 NormalizePlatforms')

io.open(CORE, 'w', encoding='utf-8', newline='').write(c)
print('done')
