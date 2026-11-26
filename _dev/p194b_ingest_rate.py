"""p194b_ingest_rate.py —— 采集成功率埋点（行插入版，锚点用唯一子串）"""
import io, os, sys
ROOT = r'D:\AIbrower\MediaEyeBrowser'
def rd(p): return io.open(os.path.join(ROOT,p), encoding='utf-8', newline='').read().split('\n')
def wr(p, L): io.open(os.path.join(ROOT,p), 'w', encoding='utf-8', newline='').write('\n'.join(L))

def find(L, sub, tag, cnt=1):
    idx = [i for i,l in enumerate(L) if sub in l]
    if len(idx) != cnt:
        sys.exit('[FAIL] %s: 命中 %d（期望 %d）' % (tag, len(idx), cnt))
    return idx[0]

# ================= core.cpp =================
K = rd('core.cpp')
i = find(K, 'CREATE TABLE IF NOT EXISTS metrics(', 'core: metrics 建表行')
K.insert(i+1, '            "CREATE TABLE IF NOT EXISTS ingest_stats(day TEXT, platform TEXT, source TEXT,"'
              ' " seen INTEGER DEFAULT 0, stored INTEGER DEFAULT 0, rejected INTEGER DEFAULT 0,"'
              ' " PRIMARY KEY(day, platform, source));"')
print('[ok] core: ingest_stats 建表')

i = find(K, 'bool AppCore::addAccount(', 'core: addAccount 定义')
IMPL = r'''// ==================== 采集成功率（可度量口径）====================
// 成功率的真实分母 = 平台接口/页面给出的条数（seen），不是抽样。
void AppCore::bumpIngest(const std::string& platform, const std::string& source, const char* kind) {
    if (!m || !kind) return;
    std::string k = kind;
    std::string col = (k == "seen") ? "seen" : (k == "stored") ? "stored" : "rejected";
    std::string plat = platform.empty() ? "generic" : platform;
    std::string src  = source.empty() ? "unknown" : source;
    time_t t = time(nullptr);
    tm lt{};
    localtime_s(&lt, &t);
    char day[16] = {};
    strftime(day, sizeof(day), "%Y-%m-%d", &lt);
    sqlite3_stmt* st = nullptr;
    const char* ins = "INSERT OR IGNORE INTO ingest_stats(day,platform,source,seen,stored,rejected)"
                      " VALUES(?1,?2,?3,0,0,0)";
    if (sqlite3_prepare_v2(m->db, ins, -1, &st, nullptr) != SQLITE_OK) return;
    sqlite3_bind_text(st, 1, day, -1, nullptr);
    sqlite3_bind_text(st, 2, plat.c_str(), -1, nullptr);
    sqlite3_bind_text(st, 3, src.c_str(), -1, nullptr);
    sqlite3_step(st);
    sqlite3_finalize(st);
    std::string upd = "UPDATE ingest_stats SET " + col + "=" + col + "+1"
                      " WHERE day=?1 AND platform=?2 AND source=?3";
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
    time_t t = time(nullptr);
    tm lt{};
    localtime_s(&lt, &t);
    char day[16] = {};
    strftime(day, sizeof(day), "%Y-%m-%d", &lt);
    const char* sql = todayOnly
        ? "SELECT platform,source,SUM(seen),SUM(stored),SUM(rejected) FROM ingest_stats"
          " WHERE day=?1 GROUP BY platform,source ORDER BY 3 DESC"
        : "SELECT platform,source,SUM(seen),SUM(stored),SUM(rejected) FROM ingest_stats"
          " GROUP BY platform,source ORDER BY 3 DESC";
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, sql, -1, &st, nullptr) != SQLITE_OK) return out;
    if (todayOnly) sqlite3_bind_text(st, 1, day, -1, nullptr);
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
'''.split('\n')
K[i:i] = IMPL
print('[ok] core: 埋点/查询实现')

for anchor, tag in [('MobileDebug(("ingest-reject: bad-url', 'url'),
                     ('MobileDebug(("ingest-reject: bad-title', 'title')]:
    j = find(K, anchor, 'core: 拒收日志 %s' % tag)
    indent = K[j][:len(K[j]) - len(K[j].lstrip())]
    K.insert(j+1, indent + 'bumpIngest(platform, "store", "rejected");')
    print('[ok] core: 拒收计数(%s)' % tag)
wr('core.cpp', K)

# ================= core.h =================
H = rd('core.h')
j = find(H, 'struct Alert {', 'core.h: struct Alert')
H[j:j] = ['// 采集成功率（平台 × 通道 × 当日；seen=平台给出条数，stored=实际入库，rejected=质量闸门拒收）',
          'struct IngestRate {', '    std::string platform, source;', '    int seen = 0, stored = 0, rejected = 0;',
          '};', '']
j = find(H, 'bool addAccount(', 'core.h: addAccount 声明')
H[j:j] = ['    // 采集成功率埋点：kind = seen | stored | rejected',
          '    void bumpIngest(const std::string& platform, const std::string& source, const char* kind);',
          '    std::vector<IngestRate> listIngestRates(bool todayOnly = true);', '']
wr('core.h', H)
print('[ok] core.h: IngestRate + 接口')

# ================= main.cpp =================
M = rd('main.cpp')
j = find(M, 'static void NotifyStreamUpdate();   // 定义见', 'main: NotifyStreamUpdate 前置声明')
PUSH = r'''// 采集成功率 → 面板（采集有新增时延迟 600ms 推一次，3s 防抖，避免每条都查库）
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
    static DWORD s_lastPush = 0;
    DWORD now = GetTickCount();
    if (now - s_lastPush < 3000) return;
    s_lastPush = now;
    if (g_hwnd) SetTimer(g_hwnd, ID_INGEST_PUSH_TIMER, 600, nullptr);
}
'''.split('\n')
M[j:j] = PUSH
print('[ok] main: 推送函数')

j = find(M, '#define ID_ALERT_BACKUP_TIMER 8108', 'main: 备份定时器 id')
M.insert(j+1, '#define ID_INGEST_PUSH_TIMER  8109   // 采集成功率推送（防抖 600ms）')
j = find(M, 'if (wp == ID_ALERT_BACKUP_TIMER) { AlertBackupTick(false); return 0; }', 'main: WM_TIMER 备份分支')
indent = M[j][:len(M[j]) - len(M[j].lstrip())]
M.insert(j+1, indent + 'if (wp == ID_INGEST_PUSH_TIMER) { PushIngestRates(); KillTimer(g_hwnd, ID_INGEST_PUSH_TIMER); return 0; }')
print('[ok] main: 定时器接线')

# 埋点：sniff
j = find(M, 'if (C.appendContent("douyin", title, url, block)) stored++;', 'main: sniff 入库行', cnt=1)
M[j] = ('        C.bumpIngest("douyin", "sniff", "seen");\n'
        '        if (C.appendContent("douyin", title, url, block)) { stored++; C.bumpIngest("douyin", "sniff", "stored"); }')
print('[ok] main: sniff 埋点')

# 埋点：响应层
j = find(M, 'if (C.appendContent(platHint.empty() ? "generic" : platHint, it.title, url, block)) stored++;', 'main: net 入库行')
M[j] = ('        { std::string p4s = platHint.empty() ? "generic" : platHint;\n'
        '          C.bumpIngest(p4s, "net", "seen");\n'
        '          if (C.appendContent(p4s, it.title, url, block)) { stored++; C.bumpIngest(p4s, "net", "stored"); } }')
print('[ok] main: 响应层埋点')

# 埋点：DOM
j = find(M, 'for (auto& b : blocks) C.appendContent(plat, pageTitle, url, b, nullptr);', 'main: dom 入库行')
M[j] = ('        for (auto& b : blocks) {\n'
        '            C.bumpIngest(plat, "dom", "seen");\n'
        '            if (C.appendContent(plat, pageTitle, url, b, nullptr)) C.bumpIngest(plat, "dom", "stored");\n'
        '        }')
print('[ok] main: DOM 埋点')

# 采集成功后调度推送（两处 NotifyStreamUpdate 后）
for sub in ['NotifyStreamUpdate();          // 关键：刷新右栏实时信息（否则右栏不更新）',
            'NotifyStreamUpdate();          // 关键：刷新右栏实时信息']:
    idx = [i for i,l in enumerate(M) if l.strip() == 'NotifyStreamUpdate();' and False]
for i,l in enumerate(M):
    if l.strip() == 'NotifyStreamUpdate();' and '关键：刷新右栏实时信息' in l:
        indent = l[:len(l)-len(l.lstrip())]
        M.insert(i+1, indent + 'ScheduleIngestPush();')
        print('[ok] main: 推送调度 @%d' % (i+1))

# 命令
j = find(M, '} else if (cmd == "backup_get") {', 'main: backup_get 命令')
indent = M[j][:len(M[j]) - len(M[j].lstrip())]
M.insert(j, indent + '} else if (cmd == "ingest_rates") {\n'
                    + indent + '    PushIngestRates();')
print('[ok] main: ingest_rates 命令')
wr('main.cpp', M)

# ================= panel.html =================
P = rd('panel/panel.html')
j = find(P, '<span class="dot"></span>采集概览</h3>', 'panel: 采集概览卡片')
CARD = '''    <div class="card"><h3><span class="dot"></span>各平台采集成功率（今日）
      <span class="dim" style="font-weight:400;font-size:12px">— 入库 ÷ 平台给出条数（真实分母，非抽样）</span></h3>
      <table class="tbl"><thead><tr><th style="width:110px">平台</th><th>通道成功率</th>
        <th style="width:76px">收到</th><th style="width:76px">入库</th><th style="width:70px">拒收</th><th style="width:92px">成功率</th></tr></thead>
        <tbody id="ingestBody"><tr><td colspan="6" class="dim">打开本页时统计（滚一下视频或点「🔄 立即刷新」）</td></tr></tbody></table>
    </div>'''.split('\n')
start = j - 0
while start > 0 and '<div class="card"' not in P[start]:
    start -= 1
P[start:start] = CARD
print('[ok] panel: 成功率卡片')

j = find(P, "if (d.type === 'backup_state') { renderBackup(d.data || {}); }", 'panel: backup 分发')
P.insert(j+1, "  if (d.type === 'ingest_rates') { renderIngest(d.data || []); }")
j = find(P, '/* ---------- 预警自动备份（只备份预警，不含实时信息） ---------- */', 'panel: 备份 JS 段')
JS = r'''/* ---------- 各平台采集成功率（入库 ÷ 平台给出条数） ---------- */
const ING_PLAT = { douyin:'抖音', kuaishou:'快手', bilibili:'B站', xiaohongshu:'小红书', weibo:'微博',
                   zhihu:'知乎', toutiao:'头条', tieba:'百度贴吧', baidu:'百度', generic:'通用' };
const ING_SRC = { sniff:'接口嗅探', net:'响应层', dom:'页面卡片', store:'入库闸门' };
function renderIngest(rows) {
  const tb = $('#ingestBody');
  if (!tb) return;
  if (!rows || !rows.length) {
    tb.innerHTML = '<tr><td colspan="6" class="dim">今日暂无数据（浏览/刷一下页面后自动统计）</td></tr>';
    return;
  }
  const agg = {};
  rows.forEach(r => {
    const k = r.platform || 'generic';
    const a = agg[k] = agg[k] || { seen: 0, stored: 0, rejected: 0, src: [] };
    a.seen += r.seen || 0; a.stored += r.stored || 0; a.rejected += r.rejected || 0;
    a.src.push((ING_SRC[r.source] || r.source) + ' ' + (r.rate || 0).toFixed(0) + '%');
  });
  tb.innerHTML = Object.keys(agg).sort((x, y) => agg[y].seen - agg[x].seen).map(p => {
    const a = agg[p];
    const rate = a.seen ? (a.stored * 100 / a.seen) : 0;
    const color = rate >= 95 ? 'var(--ok)' : rate >= 80 ? '#eab308' : 'var(--err)';
    return '<tr><td>' + esc(ING_PLAT[p] || p) + '</td><td class="dim" style="font-size:12px">' + esc(a.src.join(' / ')) + '</td>'
      + '<td>' + a.seen + '</td><td>' + a.stored + '</td><td>' + (a.rejected || '') + '</td>'
      + '<td style="color:' + color + ';font-weight:600">' + rate.toFixed(1) + '%</td></tr>';
  }).join('');
}

/* ---------- 预警自动备份（只备份预警，不含实时信息） ---------- */'''.split('\n')
P[j:j] = JS
print('[ok] panel: 渲染 JS')

j = find(P, "b.onclick = () => ovTick(true);", 'panel: 刷新按钮')
P[j] = P[j].replace('b.onclick = () => ovTick(true);', "b.onclick = () => { ovTick(true); call('ingest_rates', {}); };")
j = find(P, "  call('refresh_state', {});", 'panel: ovTick 拉取')
P.insert(j+1, "  call('ingest_rates', {});")
wr('panel/panel.html', P)
print('[ok] panel: 刷新联动')
print('\n完成')
