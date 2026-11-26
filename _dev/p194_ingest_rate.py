"""p194_ingest_rate.py —— 采集成功率可度量（阶段二第一步）

口径：成功率 = 入库条数 / 接口或页面给出的条数（真实分母，不是抽样）
埋点三处：
  sniff  抖音 feed/搜索接口嗅探（panel/feed_sniff.js → RbOnSniffItems）
  net    WebView2 响应层通用 JSON 嗅探（NetOnJsonBody，跨平台）
  dom    DOM 卡片抓取（RbOnContent）
rejected 由 core 的入库质量闸门统计。
展示：工作台「平台首页 → 各平台采集成功率（今日）」+ `ingest_rates` 消息。
"""
import io, os, sys
ROOT = r'D:\AIbrower\MediaEyeBrowser'
def rd(p): return io.open(os.path.join(ROOT, p), encoding='utf-8', newline='').read()
def wr(p, s): io.open(os.path.join(ROOT, p), 'w', encoding='utf-8', newline='').write(s)
def rep(s, a, b, tag, cnt=1):
    if s.count(a) != cnt:
        sys.exit('[FAIL] %s: 命中 %d（期望 %d）' % (tag, s.count(a), cnt))
    print('[ok] ' + tag); return s.replace(a, b, cnt)

# ---------------- core.h ----------------
ch = rd('core.h')
if 'struct IngestRate' not in ch:
    ch = rep(ch, 'struct Alert {',
'''// 采集成功率（按 平台 × 通道 × 日期 聚合；seen=平台给出条数，stored=实际入库，rejected=质量闸门拒收）
struct IngestRate {
    std::string platform, source;
    int seen = 0, stored = 0, rejected = 0;
};

struct Alert {''', 'core.h: IngestRate 结构')
if 'bumpIngest' not in ch:
    ch = rep(ch, '    bool addAccount(',
'''    // 采集成功率埋点：kind = seen | stored | rejected
    void bumpIngest(const std::string& platform, const std::string& source, const char* kind);
    std::vector<IngestRate> listIngestRates(bool todayOnly = true);

    bool addAccount(''', 'core.h: 埋点接口')
wr('core.h', ch)

# ---------------- core.cpp ----------------
k = rd('core.cpp')
if 'ingest_stats' not in k:
    k = rep(k, '"CREATE TABLE IF NOT EXISTS accounts("',
'''"CREATE TABLE IF NOT EXISTS ingest_stats("
            "day TEXT, platform TEXT, source TEXT, seen INTEGER DEFAULT 0,"
            "stored INTEGER DEFAULT 0, rejected INTEGER DEFAULT 0,"
            "PRIMARY KEY(day, platform, source));",
            "CREATE TABLE IF NOT EXISTS accounts("''', 'core: ingest_stats 建表')

    # 埋点 + 查询实现（放在 addAccount 之前）
    k = rep(k, 'bool AppCore::addAccount(',
'''// ==================== 采集成功率（可度量口径）====================
void AppCore::bumpIngest(const std::string& platform, const std::string& source, const char* kind) {
    if (!m || !kind) return;
    std::string col = (std::string(kind) == "seen") ? "seen"
                    : (std::string(kind) == "stored") ? "stored" : "rejected";
    std::string plat = platform.empty() ? "generic" : platform;
    std::string src = source.empty() ? "unknown" : source;
    time_t t = time(nullptr);
    tm lt{};
    localtime_s(&lt, &t);
    char day[16] = {};
    strftime(day, sizeof(day), "%Y-%m-%d", &lt);
    sqlite3_stmt* st = nullptr;
    const char* sql = "INSERT INTO ingest_stats(day,platform,source,seen,stored,rejected) VALUES(?1,?2,?3,0,0,0)"
                      " ON CONFLICT(day,platform,source) DO NOTHING";
    if (sqlite3_prepare_v2(m->db, sql, -1, &st, nullptr) != SQLITE_OK) return;
    sqlite3_bind_text(st, 1, day, -1, nullptr);
    sqlite3_bind_text(st, 2, plat.c_str(), -1, nullptr);
    sqlite3_bind_text(st, 3, src.c_str(), -1, nullptr);
    sqlite3_step(st);
    sqlite3_finalize(st);
    std::string upd = "UPDATE ingest_stats SET " + col + "=" + col + "+1 WHERE day=?1 AND platform=?2 AND source=?3";
    if (sqlite3_prepare_v2(m->db, upd.c_str(), -1, &st, nullptr) != SQLITE_OK) return;
    sqlite3_bind_text(st, 1, day, -1, nullptr);
    sqlite3_bind_text(st, 2, plat.c_str(), -1, nullptr);
    sqlite3_bind_text(st, 3, src.c_str(), -1, nullptr);
    sqlite3_step(st);
    sqlite3_finalize(st);
}

std::vector<IngestRate> AppCore::listIngestRates(bool todayOnly) {
    std::vector<IngestRate> out;
    if (!m) return out;
    std::string day;
    time_t t = time(nullptr);
    tm lt{};
    localtime_s(&lt, &t);
    char b[16] = {};
    strftime(b, sizeof(b), "%Y-%m-%d", &lt);
    day = b;
    const char* sql = todayOnly
        ? "SELECT platform,source,SUM(seen),SUM(stored),SUM(rejected) FROM ingest_stats WHERE day=?1"
          " GROUP BY platform,source ORDER BY 3 DESC"
        : "SELECT platform,source,SUM(seen),SUM(stored),SUM(rejected) FROM ingest_stats"
          " GROUP BY platform,source ORDER BY 3 DESC";
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, sql, -1, &st, nullptr) != SQLITE_OK) return out;
    if (todayOnly) sqlite3_bind_text(st, 1, day.c_str(), -1, nullptr);
    while (sqlite3_step(st) == SQLITE_ROW) {
        IngestRate r;
        r.platform = ColStr(st, 0);
        r.source   = ColStr(st, 1);
        r.seen     = sqlite3_column_int(st, 2);
        r.stored   = sqlite3_column_int(st, 3);
        r.rejected = sqlite3_column_int(st, 4);
        out.push_back(r);
    }
    sqlite3_finalize(st);
    return out;
}

bool AppCore::addAccount(''', 'core: 埋点/查询实现')

    # 质量闸门拒收也计数
    k = rep(k, '            MobileDebug(("ingest-reject: bad-url " + url.substr(0, 80)).c_str());',
            '            MobileDebug(("ingest-reject: bad-url " + url.substr(0, 80)).c_str());\n            bumpIngest(platform, "store", "rejected");', 'core: 拒收计数(url)')
    k = rep(k, '                    MobileDebug(("ingest-reject: bad-title " + title.substr(0, 60)).c_str());',
            '                    MobileDebug(("ingest-reject: bad-title " + title.substr(0, 60)).c_str());\n                    bumpIngest(platform, "store", "rejected");', 'core: 拒收计数(title)')
wr('core.cpp', k)

# ---------------- main.cpp 埋点 ----------------
m = rd('main.cpp')
if 'bumpIngest' not in m:
    # ① sniff（抖音接口嗅探）
    m = rep(m, '''        if (C.appendContent("douyin", title, url, block)) stored++;
    }
    if (stored) {''',
'''        C.bumpIngest("douyin", "sniff", "seen");
        if (C.appendContent("douyin", title, url, block)) { stored++; C.bumpIngest("douyin", "sniff", "stored"); }
    }
    if (stored) {''', 'main: sniff 埋点')

    # ② 响应层通用嗅探
    m = rep(m, '        if (C.appendContent(platHint.empty() ? "generic" : platHint, it.title, url, block)) stored++;',
'''        std::string plat4stat = platHint.empty() ? "generic" : platHint;
        C.bumpIngest(plat4stat, "net", "seen");
        if (C.appendContent(plat4stat, it.title, url, block)) { stored++; C.bumpIngest(plat4stat, "net", "stored"); }''', 'main: 响应层埋点')

    # ③ DOM 抓取
    m = rep(m, '        for (auto& b : blocks) C.appendContent(plat, pageTitle, url, b, nullptr);',
'''        for (auto& b : blocks) {
            C.bumpIngest(plat, "dom", "seen");
            if (C.appendContent(plat, pageTitle, url, b, nullptr)) C.bumpIngest(plat, "dom", "stored");
        }''', 'main: DOM 埋点')

    # ④ 面板推送：采集概览里带上成功率
    m = rep(m, '        if (wp == ID_ALERT_BACKUP_TIMER) { AlertBackupTick(false); return 0; }',
'''        if (wp == ID_ALERT_BACKUP_TIMER) { AlertBackupTick(false); return 0; }
        if (wp == ID_INGEST_PUSH_TIMER) { PushIngestRates(); KillTimer(g_hwnd, ID_INGEST_PUSH_TIMER); return 0; }''', 'main: 成功率推送定时器')

    # ⑤ 推送函数 + 定时器 id
    m = rep(m, 'static void NotifyStreamUpdate();   // 定义见 RefreshStreamList 上方',
'''// 采集成功率 → 面板（打开首页/手动刷新时拉取；采集有新增时延迟 3s 推一次，避免每条约一次查询）
static void PushIngestRates() {
    Json arr = Json::makeArr();
    for (auto& r : AppCore::inst().listIngestRates(true)) {
        Json o = Json::makeObj();
        o.set("platform", Json::makeStr(r.platform));
        o.set("source", Json::makeStr(r.source));
        o.set("seen", Json::makeNum(r.seen));
        o.set("stored", Json::makeNum(r.stored));
        o.set("rejected", Json::makeNum(r.rejected));
        o.set("rate", Json::makeNum(r.seen > 0 ? (r.stored * 100.0 / r.seen) : 0.0));
        arr.push(o);
    }
    SendPanel("ingest_rates", arr);
}
static void ScheduleIngestPush() {
    static DWORD s_last = 0;
    DWORD now = GetTickCount();
    if (now - s_last < 3000) return;
    s_last = now;
    SetTimer(g_hwnd, ID_INGEST_PUSH_TIMER, 600, nullptr);
}

static void NotifyStreamUpdate();   // 定义见 RefreshStreamList 上方''', 'main: 成功率推送函数')
    m = rep(m, '#define ID_ALERT_BACKUP_TIMER 8108',
            '#define ID_ALERT_BACKUP_TIMER 8108   // 预警自动备份检查（30 分钟一次，内部按 backup_hours 判断到期）\n#define ID_INGEST_PUSH_TIMER  8109   // 采集成功率推送（防抖，采集有新增时用）', 'main: 定时器 id')
    # 采集成功后安排推送
    m = m.replace('        PushState();\n        NotifyStreamUpdate();          // 关键：刷新右栏实时信息（否则右栏不更新）',
                  '        PushState();\n        NotifyStreamUpdate();          // 关键：刷新右栏实时信息（否则右栏不更新）\n        ScheduleIngestPush();', 1)
    m = m.replace('        PushState();\n        NotifyStreamUpdate();          // 关键：刷新右栏实时信息',
                  '        PushState();\n        NotifyStreamUpdate();          // 关键：刷新右栏实时信息\n        ScheduleIngestPush();', 1)
    # 命令：手动拉取
    m = rep(m, '    } else if (cmd == "backup_get") {',
            '    } else if (cmd == "ingest_rates") {\n        PushIngestRates();\n    } else if (cmd == "backup_get") {', 'main: ingest_rates 命令')
wr('main.cpp', m)
print('\ncore/main 埋点完成')
