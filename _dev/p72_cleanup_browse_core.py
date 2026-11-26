# -*- coding: utf-8 -*-
"""p72: 清理 core 层的浏览方案 / 录制方案（表 + API + 字段）"""
import io, sys

CH = r'D:\AIbrower\MediaEyeBrowser\core.h'
CC = r'D:\AIbrower\MediaEyeBrowser\core.cpp'


def rep(path, old, new, tag):
    s = io.open(path, 'r', encoding='utf-8').read()
    if s.count(old) != 1:
        print('[FAIL] %s count=%d' % (tag, s.count(old))); sys.exit(1)
    s = s.replace(old, new)
    io.open(path, 'w', encoding='utf-8').write(s)
    print('[ok] %s' % tag)


def cut(path, start, end, tag):
    s = io.open(path, 'r', encoding='utf-8').read()
    i = s.find(start)
    if i < 0 or s.count(start) != 1:
        print('[FAIL] %s count=%d' % (tag, s.count(start))); sys.exit(1)
    j = s.find(end, i + len(start))
    if j < 0:
        print('[FAIL] %s end missing' % tag); sys.exit(1)
    n = s[i:j].count('\n')
    s = s[:i] + s[j:]
    io.open(path, 'w', encoding='utf-8').write(s)
    print('[ok] %s: -%d lines' % (tag, n))


# ---------------- core.h ----------------
rep(CH, """    int parentId = 0;      // 父文件夹 id（0=根级）
    bool isFolder = false; // 是否为文件夹（子收藏夹）
    int planId = 0;   // 专属浏览方案（0=跟随默认方案）
""", """    int parentId = 0;      // 父文件夹 id（0=根级）
    bool isFolder = false; // 是否为文件夹（子收藏夹）
""", 'core.h Bookmark.planId')

cut(CH, "    // ---- 浏览状态 ----", "    std::vector<Post> streamBuf;", 'core.h browse state + plans + action plans')

rep(CH, """    // ---- 行为参数 ----
    int scrollIntervalMs = 2000;
    int extractEvery = 5;
    bool storePosts = false;  // 实时情报流是否写入数据库（默认仅内存流；可在系统设置开启入库）
""", """    // ---- 行为参数 ----
    bool storePosts = false;  // 实时情报流是否写入数据库（默认仅内存流；采集任务执行时置真）
""", 'core.h behavior params')

# ---------------- core.cpp ----------------
cut(CC, "        // 多方案：browse_plans 表 + bookmarks.plan_id", "        // 账号中心：记录最近一次登录态检测时间", 'core.cpp browse_plans schema')

rep(CC, """            sqlite3_exec(db, "CREATE TABLE IF NOT EXISTS action_plans(id INTEGER PRIMARY KEY AUTOINCREMENT,"
                             "name TEXT, site TEXT, steps TEXT, created_at TEXT);", nullptr, nullptr, nullptr);
""", "", 'core.cpp action_plans schema')

rep(CC, '"SELECT id,name,url,platform,sort,parent_id,is_folder,plan_id FROM bookmarks ORDER BY sort,id"',
    '"SELECT id,name,url,platform,sort,parent_id,is_folder FROM bookmarks ORDER BY sort,id"', 'core.cpp bookmarks select')
rep(CC, """        b.isFolder = sqlite3_column_int(st, 6) != 0;
        b.planId = sqlite3_column_int(st, 7);
""", """        b.isFolder = sqlite3_column_int(st, 6) != 0;
""", 'core.cpp bookmarks planId read')

cut(CC, "// ================= 浏览方案（多方案 + 站点专属） =================", "// ================= 全文累积 =================",
    'core.cpp plan engine')

# 一次性迁移：删掉已下线的表（老库升级路径）
rep(CC, """        // 旧库兼容：keywords 升级""", """        // 2026-11 清场：自动浏览/录制回放下线 → 删除遗留表（数据已无 UI 入口，避免僵尸 schema）
        sqlite3_exec(db, "DROP TABLE IF EXISTS browse_plans", nullptr, nullptr, nullptr);
        sqlite3_exec(db, "DROP TABLE IF EXISTS action_plans", nullptr, nullptr, nullptr);
        // 旧库兼容：keywords 升级""", 'core.cpp drop legacy tables')

print('done')
