"""p196_loginwall_dupe.py —— 快手/小红书类「静默失败」治理

① 登录墙检测：导航完成后注入探针，识别 扫码登录/请先登录 等提示 + 大面积登录浮层
   → 记 login-wall 日志 + ingest_stats 记 login 通道（seen=1,rejected=1，成功率 0%）
   → 面板弹「该平台需登录」提示 + 一键打开登录页（login_open 命令）
② 去重口径：appendContent 增加 wasNew 出参，distinct 统计 stored（真新增）/dupe（已存在跳过）
   避免把"去重命中"算成采集失败，成功率才可解释
"""
import io, os, sys
ROOT = r'D:\AIbrower\MediaEyeBrowser'
def rd(p): return io.open(os.path.join(ROOT,p), encoding='utf-8', newline='').read()
def wr(p, s): io.open(os.path.join(ROOT,p), 'w', encoding='utf-8', newline='').write(s)
def rep(s,a,b,tag,cnt=1):
    if s.count(a)!=cnt: sys.exit('[FAIL] %s: 命中 %d（期望 %d）' % (tag, s.count(a), cnt))
    print('[ok] '+tag); return s.replace(a,b,cnt)

# ---------------- core.h ----------------
H = rd('core.h')
if 'bool* wasNew' not in H:
    H = rep(H, 'int* outId = nullptr);',
            'int* outId = nullptr, bool* wasNew = nullptr);   // wasNew: true=真新增，false=命中已有记录（去重）', 'core.h: wasNew 出参', cnt=1) if 'int* outId = nullptr);' in H \
        else rep(H, 'int* outId = nullptr);'.join([]) or 'int* outId);', 'int* outId, bool* wasNew = nullptr);', 'core.h: wasNew 出参')
wr('core.h', H)

# ---------------- core.cpp ----------------
K = rd('core.cpp')
if 'bool* wasNew' not in K:
    K = rep(K, '''                            const std::string& url, const std::string& block, int* outId) {
    if (outId) *outId = 0;''',
'''                            const std::string& url, const std::string& block, int* outId, bool* wasNew) {
    if (outId) *outId = 0;
    if (wasNew) *wasNew = false;''', 'core.cpp: 函数签名 + 默认 false')
    # 新增成功（addPost 路径）置 true
    K = rep(K, '''        if (!addPost(platform, title, "", url, head + block, "")) return false;''',
'''        if (!addPost(platform, title, "", url, head + block, "")) return false;
        if (wasNew) *wasNew = true;      // 真新增（未命中已有记录）''', 'core.cpp: 新增标记')
wr('core.cpp', K)

# ---------------- main.cpp ----------------
M = rd('main.cpp')

LOGIN_JS = r'''static const wchar_t* kLoginWallJs =
    L"(()=>{try{"
    L"const b=document.body?document.body.innerText:'';const t=b.slice(0,4000);"
    L"const hint=(/扫码登录|请先登录|登录后查看|立即登录|登录\\/注册|登录后即可/.test(t))?1:0;"
    L"let overlay=0;"
    L"const els=document.querySelectorAll('[class*=login],[id*=login],[class*=Login]');"
    L"for(const e of els){const r=e.getBoundingClientRect();"
    L"if(r.width>innerWidth*0.3&&r.height>innerHeight*0.25&&r.width>200){overlay=1;break;}}"
    L"const shortPage=t.replace(/\\s/g,'').length<600?1:0;"
    L"const wall=(hint&&(overlay||shortPage))?1:0;"
    L"return JSON.stringify({wall:wall,hint:hint,overlay:overlay,short:shortPage});"
    L"}catch(e){return JSON.stringify({wall:0,hint:0,overlay:0,short:0});}})()";

// 登录墙检测：识别「扫码登录/请先登录 + 大面积浮层」→ 记日志 + 统计 login 通道 + 通知面板
static void ProbeLoginWall(ICoreWebView2* wv, const std::string& platform) {
    if (!wv || platform.empty()) return;
    wv->ExecuteScript(kLoginWallJs, Make<ScriptHandler>([platform](HRESULT hr, const std::wstring& res) {
        if (FAILED(hr) || res.empty()) return;
        std::string raw = u16to8(res);
        if (raw.size() > 1 && raw.front() == '"' && raw.back() == '"') {   // ExecuteScript 返回带引号的 JSON 字符串
            std::string unq;
            for (size_t i = 1; i + 1 < raw.size(); i++) {
                if (raw[i] == '\\' && i + 2 < raw.size()) { i++; unq += raw[i]; } else unq += raw[i];
            }
            raw = unq;
        }
        Json j = Json::parse(raw);
        const Json* wall = j.get("wall");
        if (!wall || wall->num == 0) return;
        const Json* ov = j.get("overlay");
        MobileDebug(("login-wall: plat=" + platform + " overlay=" + std::to_string((int)(ov ? ov->num : 0))).c_str());
        AppCore::inst().bumpIngest(platform, "login", "seen");
        AppCore::inst().bumpIngest(platform, "login", "rejected");
        Json m = Json::makeObj();
        m.set("platform", Json::makeStr(platform));
        m.set("name", Json::makeStr(u16to8(PlatZh(platform))));
        SendPanel("login_wall", m);
    }).Get());
}

'''

if 'ProbeLoginWall' not in M:
    anchor = 'static void PushIngestRates() {'
    M = rep(M, anchor, LOGIN_JS + anchor, 'main: 登录墙探针')

    # 导航完成后探测（放在 DetectLogin 之后）
    M = rep(M, '                            DetectLogin(w, g_extractPlatform, u16to8(curUrl));',
               '                            DetectLogin(w, g_extractPlatform, u16to8(curUrl));\n'
               '                            ProbeLoginWall(w, g_extractPlatform);   // 登录墙检测（快手/小红书类静默失败）',
               'main: 导航后探测')

    # 去重口径：三处埋点改用 wasNew
    M = rep(M, '        if (C.appendContent("douyin", title, url, block)) { stored++; C.bumpIngest("douyin", "sniff", "stored"); }',
               '        bool nw = false;\n'
               '        if (C.appendContent("douyin", title, url, block, nullptr, &nw)) {\n'
               '            if (nw) { stored++; C.bumpIngest("douyin", "sniff", "stored"); }\n'
               '            else C.bumpIngest("douyin", "sniff", "dupe");\n'
               '        }', 'main: sniff 去重口径')
    M = rep(M, '''          if (C.appendContent(p4s, it.title, url, block)) { stored++; C.bumpIngest(p4s, "net", "stored"); } }''',
'''          bool nw = false;
          if (C.appendContent(p4s, it.title, url, block, nullptr, &nw)) {
              if (nw) { stored++; C.bumpIngest(p4s, "net", "stored"); }
              else C.bumpIngest(p4s, "net", "dupe");
          } }''', 'main: net 去重口径')
    M = rep(M, '''        for (auto& b : blocks)
            if (C.appendContent(plat, pageTitle, url, b, nullptr)) domStored = true;''',
'''        for (auto& b : blocks) {
            bool nw = false;
            if (C.appendContent(plat, pageTitle, url, b, nullptr, &nw)) {
                if (nw) domStored = true; else C.bumpIngest(plat, "dom", "dupe");
            }
        }''', 'main: dom 去重口径')

    # 一键去登录
    M = rep(M, '    } else if (cmd == "ingest_rates") {',
'''    } else if (cmd == "login_open") {
        std::string p = P("platform");
        if (!p.empty()) {
            CreateTab(u8to16(platformHomeUrl(p)), p);
            C.activePlatform = p;
            SetConsoleMode(false);       // 切回浏览模式让用户看到登录页
        }
    } else if (cmd == "ingest_rates") {''', 'main: login_open 命令')
wr('main.cpp', M)

# ---------------- panel.html ----------------
Pt = rd('panel/panel.html')
if 'login_wall' not in Pt:
    Pt = rep(Pt, "  if (d.type === 'ingest_rates') { renderIngest(d.data || []); }",
                  "  if (d.type === 'ingest_rates') { renderIngest(d.data || []); }\n"
                  "  if (d.type === 'login_wall') { renderLoginWall(d.data || {}); }", 'panel: login_wall 分发')
    Pt = rep(Pt, '/* ---------- 各平台采集成功率（入库 ÷ 平台给出条数） ---------- */',
'''/* ---------- 登录墙提示（采集不到内容时给出可执行引导，而不是静默失败） ---------- */
function renderLoginWall(d) {
  if (!d.platform) return;
  let bar = document.getElementById('loginWallBar');
  if (!bar) {
    bar = document.createElement('div');
    bar.id = 'loginWallBar';
    bar.style.cssText = 'margin:10px 0;padding:10px 12px;border-radius:10px;font-size:13px;'
      + 'border:1px solid rgba(239,68,68,.45);background:rgba(239,68,68,.10);color:var(--foreground)';
    const host = document.querySelector('#p-work .body.on') || document.querySelector('#p-work');
    if (host) host.insertBefore(bar, host.firstChild);
  }
  bar.innerHTML = '<b>⚠ ' + esc(d.name || d.platform) + ' 需要登录</b> — 检测到登录提示/登录浮层，'
    + '该平台当前采集不到内容。<button type="button" class="ghost sm" style="margin-left:8px" '
    + 'onclick="call(\\'login_open\\',{platform:\\'' + esc(d.platform) + '\\'})">打开登录页</button>'
    + '<span class="dim" style="margin-left:8px">登录后回到本页，成功率会自动恢复</span>';
  showToast('⚠ ' + (d.name || d.platform) + ' 需要登录，已提示「打开登录页」');
}

/* ---------- 各平台采集成功率（入库 ÷ 平台给出条数） ---------- */''', 'panel: 登录墙提示')
    Pt = rep(Pt, "const ING_SRC = { sniff:'接口嗅探', net:'响应层', dom:'页面卡片', store:'入库闸门' };",
                  "const ING_SRC = { sniff:'接口嗅探', net:'响应层', dom:'页面卡片', store:'入库闸门',\n"
                  "                 login:'登录墙', dupe:'重复跳过' };", 'panel: 通道中文名')
wr('panel/panel.html', Pt)
print('\n完成')
