# -*- coding: utf-8 -*-
"""多方案浏览：阶段2 — core.cpp 实现（cfg 序列化、CRUD、默认方案、按站点解析、4 套内置预设）"""
C = r'D:\AIbrower\MediaEyeBrowser\core.cpp'

IMPL = r'''

// ================= 浏览方案（多方案 + 站点专属） =================
// 域名归一：去协议/路径/端口/前导 www.，小写
static std::string UrlHostOf(const std::string& u) {
    std::string s = u;
    size_t p = s.find("://");
    if (p != std::string::npos) s = s.substr(p + 3);
    size_t q = s.find_first_of("/?#");
    if (q != std::string::npos) s = s.substr(0, q);
    size_t at = s.find('@');
    if (at != std::string::npos) s = s.substr(at + 1);
    size_t c = s.find(':');
    if (c != std::string::npos) s = s.substr(0, c);
    for (size_t i = 0; i < s.size(); ++i) s[i] = (char)tolower((unsigned char)s[i]);
    if (s.rfind("www.", 0) == 0) s = s.substr(4);
    return s;
}

// 参数 ⇄ 紧凑字符串（k=v|k=v…）：避免在 core 里引入 JSON 依赖，且便于落库调试
static std::string PlanCfgOf(const AppCore::BrowseParams& p) {
    char b[640];
    _snprintf_s(b, sizeof(b), _TRUNCATE,
        "anthropo=%d|speed=%d|clickLinks=%d|maxMin=%d|readSec=%d|mouseMove=%d|dwellMax=%d|"
        "scrollMin=%d|scrollMax=%d|scrollSmooth=%d|backMin=%d|backMax=%d|backPct=%d|clickPct=%d|"
        "topPct=%d|deepMin=%d|deepMax=%d|mouseSpeed=%d|keyPct=%d|extractSec=%d|store=%d",
        p.anthropo ? 1 : 0, p.speed, p.clickLinks ? 1 : 0, p.maxMin, p.readSec, p.mouseMove ? 1 : 0,
        p.dwellMax, p.scrollMin, p.scrollMax, p.scrollSmooth ? 1 : 0, p.backMin, p.backMax, p.backPct,
        p.clickPct, p.topPct, p.deepMin, p.deepMax, p.mouseSpeed, p.keyPct, p.extractSec, p.store ? 1 : 0);
    return std::string(b);
}

// 解析 + 防御式夹取（库里的脏值不允许把引擎带飞）
static void PlanFromCfg(const std::string& cfg, AppCore::BrowseParams& p) {
    size_t i = 0;
    while (i < cfg.size()) {
        size_t j = cfg.find('|', i);
        if (j == std::string::npos) j = cfg.size();
        std::string kv = cfg.substr(i, j - i);
        size_t eq = kv.find('=');
        if (eq != std::string::npos) {
            std::string k = kv.substr(0, eq), v = kv.substr(eq + 1);
            int n = 0;
            if (sscanf(v.c_str(), "%d", &n) != 1) n = 0;
            bool b = n != 0;
            if (k == "anthropo") p.anthropo = b;
            else if (k == "speed") p.speed = n < 0 ? 0 : (n > 2 ? 2 : n);
            else if (k == "clickLinks") p.clickLinks = b;
            else if (k == "mouseMove") p.mouseMove = b;
            else if (k == "scrollSmooth") p.scrollSmooth = b;
            else if (k == "store") p.store = b;
            else if (k == "maxMin") p.maxMin = n < 1 ? 1 : (n > 120 ? 120 : n);
            else if (k == "readSec") p.readSec = n < 1 ? 1 : (n > 30 ? 30 : n);
            else if (k == "dwellMax") p.dwellMax = n < 0 ? 0 : (n > 15 ? 15 : n);
            else if (k == "scrollMin") p.scrollMin = n < 10 ? 10 : (n > 100 ? 100 : n);
            else if (k == "scrollMax") p.scrollMax = n < 10 ? 10 : (n > 100 ? 100 : n);
            else if (k == "backMin") p.backMin = n < 1 ? 1 : (n > 45 ? 45 : n);
            else if (k == "backMax") p.backMax = n < 1 ? 1 : (n > 45 ? 45 : n);
            else if (k == "backPct") p.backPct = n < 0 ? 0 : (n > 45 ? 45 : n);
            else if (k == "clickPct") p.clickPct = n < 0 ? 0 : (n > 60 ? 60 : n);
            else if (k == "topPct") p.topPct = n < 0 ? 0 : (n > 30 ? 30 : n);
            else if (k == "deepMin") p.deepMin = n < 3 ? 3 : (n > 120 ? 120 : n);
            else if (k == "deepMax") p.deepMax = n < 3 ? 3 : (n > 120 ? 120 : n);
            else if (k == "mouseSpeed") p.mouseSpeed = n < 1 ? 1 : (n > 10 ? 10 : n);
            else if (k == "keyPct") p.keyPct = n < 0 ? 0 : (n > 100 ? 100 : n);
            else if (k == "extractSec") p.extractSec = n < 2 ? 2 : (n > 60 ? 60 : n);
        }
        i = j + 1;
    }
    if (p.scrollMax < p.scrollMin) p.scrollMax = p.scrollMin;
    if (p.backMax < p.backMin) p.backMax = p.backMin;
    if (p.deepMax < p.deepMin) p.deepMax = p.deepMin;
}

std::string AppCore::planCfgString(const BrowsePlan& pl) { return PlanCfgOf(pl.p); }

const AppCore::BrowsePlan* AppCore::defaultPlan() {
    for (auto& p : plans) if (p.isDefault) return &p;
    return plans.empty() ? nullptr : &plans[0];
}

void AppCore::loadPlans() {
    plans.clear();
    if (!m) return;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "SELECT id,name,site,cfg,builtin,is_default FROM browse_plans ORDER BY id",
                           -1, &st, nullptr) == SQLITE_OK) {
        while (sqlite3_step(st) == SQLITE_ROW) {
            BrowsePlan pl;
            pl.id = sqlite3_column_int(st, 0);
            pl.name = ColStr(st, 1);
            pl.site = ColStr(st, 2);
            PlanFromCfg(ColStr(st, 3), pl.p);
            pl.builtin = sqlite3_column_int(st, 4) != 0;
            pl.isDefault = sqlite3_column_int(st, 5) != 0;
            plans.push_back(pl);
        }
        sqlite3_finalize(st);
    }
    if (plans.empty()) {
        struct Seed { const char* name; int def; BrowseParams p; };
        std::vector<Seed> seeds;
        {   // ① 稳健慢读：像老编辑逐字过目，慢翻、多停、少跑偏
            Seed s; s.name = "稳健慢读"; s.def = 0;
            s.p.speed = 0; s.p.readSec = 6; s.p.dwellMax = 4; s.p.scrollMin = 35; s.p.scrollMax = 70;
            s.p.backMin = 3; s.p.backMax = 10; s.p.backPct = 24; s.p.clickPct = 10; s.p.topPct = 6;
            s.p.deepMin = 14; s.p.deepMax = 24; s.p.mouseSpeed = 3; s.p.keyPct = 0;
            s.p.extractSec = 5; s.p.maxMin = 10; s.p.store = true;
            seeds.push_back(s);
        }
        {   // ② 标准监测（默认）：均衡节奏
            Seed s; s.name = "标准监测"; s.def = 1;
            s.p.speed = 1; s.p.readSec = 4; s.p.dwellMax = 3; s.p.scrollMin = 45; s.p.scrollMax = 95;
            s.p.backMin = 4; s.p.backMax = 16; s.p.backPct = 19; s.p.clickPct = 18; s.p.topPct = 8;
            s.p.deepMin = 9; s.p.deepMax = 16; s.p.mouseSpeed = 6; s.p.keyPct = 0;
            s.p.extractSec = 4; s.p.maxMin = 5; s.p.store = true;
            seeds.push_back(s);
        }
        {   // ③ 快速扫读：广覆盖优先，键盘翻页多一点
            Seed s; s.name = "快速扫读"; s.def = 0;
            s.p.speed = 2; s.p.readSec = 2; s.p.dwellMax = 1; s.p.scrollMin = 60; s.p.scrollMax = 100;
            s.p.backMin = 2; s.p.backMax = 8; s.p.backPct = 12; s.p.clickPct = 6; s.p.topPct = 10;
            s.p.deepMin = 5; s.p.deepMax = 9; s.p.mouseSpeed = 9; s.p.keyPct = 35;
            s.p.extractSec = 3; s.p.maxMin = 3; s.p.store = true;
            seeds.push_back(s);
        }
        {   // ④ 深度精读：长文/详情页场景，点开得多、读得久
            Seed s; s.name = "深度精读"; s.def = 0;
            s.p.speed = 0; s.p.readSec = 8; s.p.dwellMax = 6; s.p.scrollMin = 30; s.p.scrollMax = 60;
            s.p.backMin = 5; s.p.backMax = 14; s.p.backPct = 18; s.p.clickPct = 35; s.p.topPct = 8;
            s.p.deepMin = 25; s.p.deepMax = 45; s.p.mouseSpeed = 4; s.p.keyPct = 15;
            s.p.extractSec = 4; s.p.maxMin = 15; s.p.store = true;
            seeds.push_back(s);
        }
        for (auto& sd : seeds) {
            BrowsePlan pl;
            pl.name = sd.name;
            pl.builtin = true;
            pl.isDefault = sd.def != 0;
            pl.p = sd.p;
            savePlan(pl);
        }
        loadPlans();      // 回读，拿到真实 id
        return;
    }
    bool hasDef = false;
    for (auto& p : plans) if (p.isDefault) hasDef = true;
    if (!hasDef) setDefaultPlan(plans[0].id);   // 兜底：至少有一个默认方案
}

int AppCore::savePlan(BrowsePlan& pl) {
    if (!m) return 0;
    if (pl.name.empty()) return 0;
    std::string cfg = PlanCfgOf(pl.p);
    sqlite3_stmt* st = nullptr;
    if (pl.id > 0) {
        if (sqlite3_prepare_v2(m->db, "UPDATE browse_plans SET name=?, site=?, cfg=? WHERE id=?",
                               -1, &st, nullptr) != SQLITE_OK) return 0;
        sqlite3_bind_text(st, 1, pl.name.c_str(), -1, SQLITE_TRANSIENT);
        sqlite3_bind_text(st, 2, pl.site.c_str(), -1, SQLITE_TRANSIENT);
        sqlite3_bind_text(st, 3, cfg.c_str(), -1, SQLITE_TRANSIENT);
        sqlite3_bind_int(st, 4, pl.id);
        int rc = sqlite3_step(st);
        sqlite3_finalize(st);
        return rc == SQLITE_DONE ? pl.id : 0;
    }
    if (sqlite3_prepare_v2(m->db,
            "INSERT INTO browse_plans(name,site,cfg,builtin,is_default,ctime) VALUES(?,?,?,?,?,datetime('now'))",
            -1, &st, nullptr) != SQLITE_OK) return 0;
    sqlite3_bind_text(st, 1, pl.name.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 2, pl.site.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 3, cfg.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_int(st, 4, pl.builtin ? 1 : 0);
    sqlite3_bind_int(st, 5, pl.isDefault ? 1 : 0);
    int rc = sqlite3_step(st);
    sqlite3_finalize(st);
    if (rc != SQLITE_DONE) return 0;
    pl.id = (int)sqlite3_last_insert_rowid(m->db);
    return pl.id;
}

bool AppCore::delPlan(int id) {
    if (!m || id <= 0) return false;
    if (plans.size() <= 1) return false;
    for (auto& p : plans) {
        if (p.id != id) continue;
        if (p.builtin) return false;    // 内置预设不可删
        if (p.isDefault) return false;  // 默认方案不可删（先改默认）
    }
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "DELETE FROM browse_plans WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_int(st, 1, id);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    if (ok) {   // 绑定到该方案的收藏回落到默认方案
        std::string sql = "UPDATE bookmarks SET plan_id=0 WHERE plan_id=" + std::to_string(id);
        sqlite3_exec(m->db, sql.c_str(), nullptr, nullptr, nullptr);
        loadPlans();
    }
    return ok;
}

bool AppCore::setDefaultPlan(int id) {
    if (!m || id <= 0) return false;
    std::string sql = "UPDATE browse_plans SET is_default = CASE WHEN id=" + std::to_string(id) + " THEN 1 ELSE 0 END";
    if (sqlite3_exec(m->db, sql.c_str(), nullptr, nullptr, nullptr) != SQLITE_OK) return false;
    for (auto& p : plans) p.isDefault = (p.id == id);
    return true;
}

bool AppCore::assignPlan(int bookmarkId, int planId) {
    if (!m || bookmarkId <= 0) return false;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "UPDATE bookmarks SET plan_id=? WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_int(st, 1, planId < 0 ? 0 : planId);
    sqlite3_bind_int(st, 2, bookmarkId);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}

// 站点专属解析：方案自带域名 → 收藏项绑定 → 默认方案
const AppCore::BrowsePlan* AppCore::planForUrl(const std::string& url) {
    std::string host = UrlHostOf(url);
    if (!host.empty()) {
        for (auto& p : plans)
            if (!p.site.empty() && UrlHostOf(p.site) == host) return &p;
        std::vector<Bookmark> bms = listBookmarks();
        for (auto& b : bms) {
            if (b.isFolder || b.planId <= 0) continue;
            if (UrlHostOf(b.url) == host) {
                for (auto& p : plans)
                    if (p.id == b.planId) return &p;
            }
        }
    }
    return defaultPlan();
}
'''

s = open(C, encoding='utf-8', errors='replace').read()
assert 'AppCore::planForUrl' not in s, '已实现过'
s = s.rstrip() + IMPL
open(C, 'w', encoding='utf-8', newline='').write(s)
print('ok: core.cpp 方案实现已追加（%d 行）' % IMPL.count('\n'))
