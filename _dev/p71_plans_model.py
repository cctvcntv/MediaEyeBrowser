# -*- coding: utf-8 -*-
"""多方案浏览：阶段1 — 数据模型 + DB（browse_plans 表、bookmarks.plan_id、内置 4 方案、按站点解析）"""
import io

H = r'D:\AIbrower\MediaEyeBrowser\core.h'
C = r'D:\AIbrower\MediaEyeBrowser\core.cpp'


def rep(path, old, new, tag, count=1):
    s = open(path, encoding='utf-8', errors='replace').read()
    assert s.count(old) == count, '%s: 锚点命中 %d 次' % (tag, s.count(old))
    s = s.replace(old, new, count)
    open(path, 'w', encoding='utf-8', newline='').write(s)   # 每步立即落盘
    print('ok:', tag)


# ---------- core.h：Bookmark.planId ----------
rep(H, '''struct Bookmark {''',
    '''struct Bookmark {''', 'Bookmark 定位') if False else None
s = open(H, encoding='utf-8', errors='replace').read()
i = s.find('struct Bookmark {')
j = s.find('};', i)
seg = s[i:j]
assert 'int sort' in seg or 'sort' in seg, 'Bookmark 结构未找到 sort 字段'
if 'planId' not in seg:
    newseg = seg.rstrip() + '\n    int planId = 0;   // 专属浏览方案（0=跟随默认方案）\n'
    s = s[:i] + newseg + s[j:]
    open(H, 'w', encoding='utf-8', newline='').write(s)
    print('ok: Bookmark.planId')
else:
    print('skip: Bookmark.planId 已存在')

# ---------- core.h：扩展 BrowseParams ----------
rep(H, '''        bool mouseMove = true;  // 鼠标平滑移动模拟
    };
    BrowseParams bp;''',
    '''        bool mouseMove = true;  // 鼠标平滑移动模拟
        // ---- 多方案扩展：滚动 / 点击 / 移动 / 各动作时长 / 键盘 ----
        int dwellMax = 3;                        // 每屏停留额外随机 0..dwellMax 秒
        int scrollMin = 45, scrollMax = 95;      // 翻屏幅度（占视口 %）
        bool scrollSmooth = true;                // 平滑滚动（关=瞬时跳）
        int backMin = 4, backMax = 16;           // 回看幅度 %
        int backPct = 19;                        // 回看概率 %
        int clickPct = 18;                       // 点读详情概率 %
        int topPct = 8;                          // 回到页顶概率 %
        int deepMin = 9, deepMax = 16;           // 详情页深读秒
        int mouseSpeed = 6;                      // 鼠标移动速度 1..10（越大越快）
        int keyPct = 0;                          // 键盘翻页（PageDown/空格）占比 %
        int extractSec = 4;                      // 采集间隔秒
        bool store = false;                      // 实时情报入库保存
    };
    BrowseParams bp;

    // ---- 浏览方案（多方案 + 站点专属） ----
    struct BrowsePlan {
        int id = 0;
        std::string name;
        std::string site;        // 方案自身绑定的域名（空=通用方案）
        bool builtin = false;    // 内置预设（不可删除）
        bool isDefault = false;  // 默认方案（未匹配站点时使用）
        BrowseParams p;
    };
    std::vector<BrowsePlan> plans;
    int activePlanId = 0;             // 本次浏览生效的方案
    std::string activePlanName;       // 生效方案名（状态栏展示）
    void loadPlans();                                  // 读库（空库则写入内置预设）
    int savePlan(BrowsePlan& pl);                      // 新增/更新，返回方案 id
    bool delPlan(int id);                              // 删除（内置/默认/末个 拒删）
    bool setDefaultPlan(int id);
    bool assignPlan(int bookmarkId, int planId);        // 收藏项绑定方案（0=跟随默认）
    const BrowsePlan* planForUrl(const std::string& url); // 站点专属优先，否则默认
    const BrowsePlan* defaultPlan();
    std::string planCfgString(const BrowsePlan& pl);    // 便于推送到面板调试''','core.h BrowseParams/BrowsePlan')

# ---------- core.cpp：listBookmarks 带 plan_id ----------
rep(C, '''    if (sqlite3_prepare_v2(m->db, "SELECT id,name,url,platform,sort,parent_id,is_folder FROM bookmarks ORDER BY sort,id", -1, &st, nullptr) != SQLITE_OK) return out;''',
    '''    if (sqlite3_prepare_v2(m->db, "SELECT id,name,url,platform,sort,parent_id,is_folder,plan_id FROM bookmarks ORDER BY sort,id", -1, &st, nullptr) != SQLITE_OK) return out;''',
    'listBookmarks 查询加 plan_id')
rep(C, '''        b.isFolder = sqlite3_column_int(st, 6) != 0;
        out.push_back(b);''',
    '''        b.isFolder = sqlite3_column_int(st, 6) != 0;
        b.planId = sqlite3_column_int(st, 7);
        out.push_back(b);''', 'listBookmarks 读 plan_id')

# ---------- core.cpp：建表 + 迁移（放在书签迁移块之后） ----------
rep(C, '''            if (!hasCol("is_folder")) sqlite3_exec(db, "ALTER TABLE bookmarks ADD COLUMN is_folder INTEGER DEFAULT 0", nullptr, nullptr, nullptr);
        }''',
    '''            if (!hasCol("is_folder")) sqlite3_exec(db, "ALTER TABLE bookmarks ADD COLUMN is_folder INTEGER DEFAULT 0", nullptr, nullptr, nullptr);
        }
        // 多方案：browse_plans 表 + bookmarks.plan_id
        {
            sqlite3_exec(db,
                "CREATE TABLE IF NOT EXISTS browse_plans(id INTEGER PRIMARY KEY AUTOINCREMENT,"
                "name TEXT, site TEXT DEFAULT '', cfg TEXT DEFAULT '', builtin INTEGER DEFAULT 0,"
                "is_default INTEGER DEFAULT 0, ctime TEXT);", nullptr, nullptr, nullptr);
            bool hasPlan = false;
            sqlite3_stmt* st = nullptr;
            if (sqlite3_prepare_v2(db, "PRAGMA table_info(bookmarks)", -1, &st, nullptr) == SQLITE_OK) {
                while (sqlite3_step(st) == SQLITE_ROW) {
                    const char* c = (const char*)sqlite3_column_text(st, 1);
                    if (c && std::string(c) == "plan_id") hasPlan = true;
                }
                sqlite3_finalize(st);
            }
            if (!hasPlan) sqlite3_exec(db, "ALTER TABLE bookmarks ADD COLUMN plan_id INTEGER DEFAULT 0", nullptr, nullptr, nullptr);
        }''', 'core.cpp 建表/迁移')

print('阶段1 结构改动完成')
