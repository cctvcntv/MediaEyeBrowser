# -*- coding: utf-8 -*-
"""F5 修复（严重）：SQLite TEXT 列 NULL 未判 → std::string(nullptr) 未定义行为 → 启动崩溃。
   实测：alerts 表存在 sentiment/note 为 NULL 的行时，应用启动即崩（0xC000041D）。
   按 SOP 统一加 null-safe 读取器，替换所有「成员 = (const char*)sqlite3_column_text(...)」点。"""
import re

f = r'D:\AIbrower\MediaEyeBrowser\core.cpp'
s = open(f, encoding='utf-8').read()

# ① 插入 null-safe 列读取器（放在首个函数之前）
helper = '''// 安全读取 TEXT/列文本：sqlite3_column_text 对 NULL 返回 nullptr，
// 直接用 nullptr 构造 std::string 是未定义行为（实测会导致启动崩溃 0xC000041D）
static inline std::string ColStr(sqlite3_stmt* st, int i) {
    if (!st) return std::string();
    const unsigned char* t = sqlite3_column_text(st, i);
    return t ? std::string((const char*)t) : std::string();
}

'''
anchor = 'AppCore& AppCore::inst()'
assert s.count(anchor) == 1, ('anchor', s.count(anchor))
s = s.replace(anchor, helper + anchor, 1)

# ② 替换成员赋值点
pat = re.compile(r'^(\s*)(\w+)\.(\w+) = \(const char\*\)sqlite3_column_text\(st, (\d+)\);$', re.M)
n = 0


def sub(m):
    global n
    n += 1
    return '%s%s.%s = ColStr(st, %s);' % (m.group(1), m.group(2), m.group(3), m.group(4))


s = pat.sub(sub, s)
open(f, 'w', encoding='utf-8', newline='').write(s)
print('已替换成员赋值点:', n, '（ColStr 读取器已插入）')

# ③ 残留检查：仍是裸指针赋给 std::string 的地方
left = re.findall(r'^\s*\w+\.\w+ = \(const char\*\)sqlite3_column_text', s, re.M)
print('残留未替换:', len(left))
