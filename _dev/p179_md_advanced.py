# -*- coding: utf-8 -*-
"""p179: 鼠标大师更细能力：循环 N 次 / 条件判断(JS) / 区域截图比对（含跳过步数）"""
import io
import sys

ROOT = r'D:\AIbrower\MediaEyeBrowser'

# ==================== 主程序 ====================
p = ROOT + r'\main.cpp'
s = io.open(p, 'r', encoding='utf-8', newline='').read()


def rep(old, new, tag, cnt=1):
    global s
    if s.count(old) != cnt:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new, cnt)
    io.open(p, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


# 0) refresh_state 命令（p178 因锚点中断未落地）
rep('''    } else if (cmd == "md_play") {''',
    '''    } else if (cmd == "refresh_state") {
        PushState();                      // 概览/统计随时可拉（面板每 5s 自动同步）
    } else if (cmd == "md_play") {''', 'refresh_state 命令')

# 1) 引擎状态
rep("""static bool  g_mdPlaying = false;""",
    """static bool  g_mdPlaying = false;
static std::vector<std::pair<int, int>> g_mdLoop;   // 循环栈：{回到的步索引, 剩余次数}
static int   g_mdSkip = 0;                          // 条件不满足时要跳过的后续步数""",
    '循环/跳过状态')

# 2) 循环栈重置
rep("""    g_mdIdx = -1;
    g_mdSteps.clear();""",
    """    g_mdIdx = -1;
    g_mdSkip = 0;
    g_mdLoop.clear();
    g_mdSteps.clear();""", '停止时清栈')

rep("""    g_mdIdx = 0;
    g_mdPlaying = true;""",
    """    g_mdIdx = 0;
    g_mdSkip = 0;
    g_mdLoop.clear();
    g_mdPlaying = true;""", '启动时清栈')

# 3) 区域截图比对（GDI 抓屏 + 基准图）
rep("""static void MdDispatchStep(const Json& st) {""",
    """// 区域截图比对：首次运行把当前画面存成基准图（macros/_ref/），之后逐像素比对，
// 差异比例 > tol 视为「不匹配」。key 由调用方给（含脚本名 + 步序号 + 区域）。
static std::wstring MdMacroDir();
static bool MdPixCmp(const std::string& key, int x, int y, int w, int h, double tol, bool& firstRun) {
    firstRun = false;
    if (w <= 0 || h <= 0 || w > 4000 || h > 4000) return false;
    HDC sdc = GetDC(nullptr);
    if (!sdc) return false;
    HDC mdc = CreateCompatibleDC(sdc);
    HBITMAP bmp = CreateCompatibleBitmap(sdc, w, h);
    if (!bmp) { DeleteDC(mdc); ReleaseDC(nullptr, sdc); return false; }
    HGDIOBJ old = SelectObject(mdc, bmp);
    BitBlt(mdc, 0, 0, w, h, sdc, x, y, SRCCOPY | CAPTUREBLT);
    std::vector<unsigned char> px((size_t)w * h * 4);
    BITMAPINFO bi = {};
    bi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bi.bmiHeader.biWidth = w;
    bi.bmiHeader.biHeight = -h;                 // 自上而下
    bi.bmiHeader.biPlanes = 1;
    bi.bmiHeader.biBitCount = 32;
    bi.bmiHeader.biCompression = BI_RGB;
    GetDIBits(mdc, bmp, 0, h, px.data(), &bi, DIB_RGB_COLORS);
    SelectObject(mdc, old);
    DeleteObject(bmp);
    DeleteDC(mdc);
    ReleaseDC(nullptr, sdc);

    std::wstring dir = MdMacroDir() + L"_ref\\\\";
    CreateDirectoryW(MdMacroDir().c_str(), nullptr);
    CreateDirectoryW(dir.c_str(), nullptr);
    std::wstring file = dir + u8to16(key) + L".raw";
    FILE* f = _wfopen(file.c_str(), L"rb");
    if (!f) {                                   // 没有基准 → 存一张，按匹配处理
        firstRun = true;
        if (FILE* o = _wfopen(file.c_str(), L"wb")) {
            int hdr[2] = { w, h };
            fwrite(hdr, sizeof(int), 2, o);
            fwrite(px.data(), 1, px.size(), o);
            fclose(o);
        }
        MobileDebug(("pixcmp: 已保存基准图 " + key).c_str());
        return true;
    }
    int hdr[2] = { 0, 0 };
    if (fread(hdr, sizeof(int), 2, f) != 2 || hdr[0] != w || hdr[1] != h) {
        fclose(f);
        return false;                           // 尺寸变了 → 视为不匹配
    }
    std::vector<unsigned char> ref(px.size());
    size_t got = fread(ref.data(), 1, ref.size(), f);
    fclose(f);
    if (got != ref.size()) return false;
    size_t diff = 0, total = (size_t)w * h;
    for (size_t i = 0; i < total; i++) {
        const unsigned char* a = &px[i * 4];
        const unsigned char* b = &ref[i * 4];
        int d = abs((int)a[0] - (int)b[0]) + abs((int)a[1] - (int)b[1]) + abs((int)a[2] - (int)b[2]);
        if (d > 72) diff++;                     // 三通道合计差 >72 记一个不同像素（抗渲染噪声）
    }
    double ratio = total ? (double)diff / (double)total : 1.0;
    bool same = ratio <= (tol <= 0 ? 0.02 : tol);
    MobileDebug(("pixcmp: ratio=" + std::to_string(ratio).substr(0, 6) + " tol=" +
                 std::to_string(tol).substr(0, 5) + (same ? " 匹配" : " 不匹配")).c_str());
    return same;
}

static void MdDispatchStep(const Json& st) {""", '区域截图比对函数')

# 4) 新动作类型
rep("""    if (type == "goto") {""",
    """    if (type == "repeat_begin") {                       // 循环 N 次开始
        int cnt = num("count");
        if (cnt > 1000) cnt = 1000;
        if (cnt <= 0) {                                 // 0 次 → 跳到配对的 repeat_end
            int depth = 0;
            for (int i = g_mdIdx + 1; i < (int)g_mdSteps.size(); i++) {
                const Json* t2 = g_mdSteps[i].get("type");
                std::string tt = t2 ? t2->str : "";
                if (tt == "repeat_begin") depth++;
                else if (tt == "repeat_end") { if (depth == 0) { g_mdIdx = i - 1; break; } depth--; }
            }
        } else if (cnt > 1) {
            g_mdLoop.push_back({ g_mdIdx + 1, cnt - 1 });
            MobileDebug(("mdplay: loop begin count=" + std::to_string(cnt)).c_str());
        }
        return;
    }
    if (type == "repeat_end") {                         // 循环 N 次结束
        if (!g_mdLoop.empty()) {
            auto& lp = g_mdLoop.back();
            if (lp.second > 0) { lp.second--; g_mdIdx = lp.first - 1; }
            else g_mdLoop.pop_back();
        }
        return;
    }
    if (type == "cond") {                               // 条件判断：JS 为假 → 跳过后续 N 步
        std::string js = str("js");
        int skip = num("skip");
        if (skip < 0) skip = 0;
        if (skip > 200) skip = 200;
        if (js.empty()) return;
        if (!t || !t->webview) return;
        t->webview->ExecuteScript(u8to16(js).c_str(),
            Make<ScriptHandler>([skip](HRESULT, const std::wstring& res) {
                std::string v = u16to8(res);
                while (!v.empty() && (v.back() == '\\r' || v.back() == '\\n')) v.pop_back();
                bool truthy = !(v == "false" || v == "0" || v == "null" || v == "undefined" ||
                                v == "\\"\\"" || v.empty());
                MobileDebug(("mdplay: cond => " + (truthy ? std::string("成立") : std::string("不成立，跳过 " + std::to_string(skip) + " 步"))).c_str());
                if (!truthy) g_mdSkip = skip;
            }).Get());
        return;
    }
    if (type == "pixcmp") {                             // 区域截图比对：不一致 → 跳过后续 N 步
        int w = num("w"), h = num("h"), skip = num("skip");
        double tol = 0.02;
        if (const Json* tv = st.get("tol")) tol = (tv->type == Json::NUM) ? tv->num / 100.0 : atof(tv->str.c_str()) / 100.0;
        std::string key = std::string("r") + std::to_string(num("x")) + "_" + std::to_string(num("y")) +
                          "_" + std::to_string(w) + "x" + std::to_string(h);
        bool first = false;
        bool same = MdPixCmp(key, num("x"), num("y"), w, h, tol, first);
        if (!same) {
            if (skip < 0) skip = 0;
            if (skip > 200) skip = 200;
            g_mdSkip = skip;
        }
        return;
    }
    if (type == "goto") {""", '新增 循环/条件/截图比对 动作')

# 5) 跳过消费
rep("""    if ((long)(now - g_mdNextAt) < 0) return;
    if (g_mdIdx >= (int)g_mdSteps.size()) { MdPlayStop("done"); return; }""",
    """    if ((long)(now - g_mdNextAt) < 0) return;
    while (g_mdSkip > 0 && g_mdIdx < (int)g_mdSteps.size()) {   // 条件/比对不满足 → 行内跳过
        g_mdSkip--;
        MobileDebug(("mdplay: skip #" + std::to_string(g_mdIdx + 1)).c_str());
        g_mdIdx++;
    }
    if (g_mdIdx >= (int)g_mdSteps.size()) { MdPlayStop("done"); return; }""",
    '跳过消费')

print('main.cpp done')

# ==================== 面板编辑器 ====================
p = ROOT + r'\panel\panel.html'
s = io.open(p, 'r', encoding='utf-8', newline='').read()

rep("""const MD_TYPES = { move: '移动鼠标', click: '左键单击', dblclick: '左键双击', rclick: '右键单击',
                   scroll: '滚轮滚动', key: '按键', text: '输入文本', wait: '等待', goto: '打开网址' };""",
    """const MD_TYPES = { move: '移动鼠标', click: '左键单击', dblclick: '左键双击', rclick: '右键单击',
                   scroll: '滚轮滚动', key: '按键', text: '输入文本', wait: '等待', goto: '打开网址',
                   repeat_begin: '循环开始(次数)', repeat_end: '循环结束', cond: '条件判断(JS)',
                   pixcmp: '区域截图比对' };""", '动作类型扩展')

rep("""function mdShape(t) {
  if (t === 'move') return { xy: true, dur: true, param: '' };
  if (t === 'click' || t === 'dblclick' || t === 'rclick') return { xy: true, dur: false, param: '' };
  if (t === 'scroll') return { xy: true, dur: false, param: '', dxdy: true };
  if (t === 'key') return { xy: false, dur: false, param: 'key' };
  if (t === 'text') return { xy: false, dur: false, param: 'text' };
  if (t === 'goto') return { xy: false, dur: false, param: 'url' };
  return { xy: false, dur: false, param: '' };            // wait
}""",
    """function mdShape(t) {
  if (t === 'move') return { xy: true, dur: true, param: '' };
  if (t === 'click' || t === 'dblclick' || t === 'rclick') return { xy: true, dur: false, param: '' };
  if (t === 'scroll') return { xy: true, dur: false, param: '', dxdy: true };
  if (t === 'key') return { xy: false, dur: false, param: 'key' };
  if (t === 'text') return { xy: false, dur: false, param: 'text' };
  if (t === 'goto') return { xy: false, dur: false, param: 'url' };
  if (t === 'repeat_begin') return { xy: false, dur: false, param: '', extra: 'count' };
  if (t === 'cond') return { xy: false, dur: false, param: 'js', extra: 'skip' };
  if (t === 'pixcmp') return { xy: true, dur: false, param: 'wh', extra: 'skip' };
  return { xy: false, dur: false, param: '' };            // wait / repeat_end
}""", 'mdShape 扩展')

rep("""          <th>参数（按键 / 文本 / 网址）</th>
          <th style="width:100px">延时(ms)</th><th style="width:100px">时长(ms)</th>""",
    """          <th>参数（按键 / 文本 / 网址 / JS / 宽,高,容差%）</th>
          <th style="width:104px">次数/跳过</th>
          <th style="width:100px">延时(ms)</th><th style="width:100px">时长(ms)</th>""",
    '表头加「次数/跳过」列')

rep("""  let pCell = '<span class="dim">—</span>';
  if (sh.param) {
    const ph = sh.param === 'key' ? MD_KEY_HINT : (sh.param === 'url' ? 'https://…' : '要输入的文本');
    pCell = `<input data-i="${i}" data-k="${sh.param === 'url' ? 'text' : sh.param}" style="width:100%" placeholder="${ph}" value="${esc(String(s[sh.param] || ''))}">`;
  }""",
    """  let pCell = '<span class="dim">—</span>';
  if (sh.param === 'wh') {
    const wh = `${s.w || 0},${s.h || 0},${s.tol != null ? s.tol : 2}`;
    pCell = `<input data-i="${i}" data-k="wh" style="width:100%" placeholder="宽,高,容差%  例：300,120,2" value="${esc(wh)}">`;
  } else if (sh.param) {
    const ph = sh.param === 'key' ? MD_KEY_HINT
      : (sh.param === 'url' ? 'https://…'
      : (sh.param === 'js' ? 'document.querySelector(".x")!==null' : '要输入的文本'));
    pCell = `<input data-i="${i}" data-k="${sh.param}" style="width:100%" placeholder="${ph}" value="${esc(String(s[sh.param] || ''))}">`;
  }
  const eCell = sh.extra
    ? `<input data-i="${i}" data-k="${sh.extra}" type="number" style="width:100%" value="${s[sh.extra] != null ? s[sh.extra] : (sh.extra === 'count' ? 2 : 0)}" title="${sh.extra === 'count' ? '循环次数' : '不满足时跳过的后续步数'}">`
    : '<span class="dim">—</span>';""", '参数/附加列渲染')

rep("""    <td>${xCell}</td><td>${yCell}</td><td>${pCell}</td><td>${tCell}</td><td>${durCell}</td>""",
    """    <td>${xCell}</td><td>${yCell}</td><td>${pCell}</td><td>${eCell}</td><td>${tCell}</td><td>${durCell}</td>""",
    '行渲染加附加列')

rep("""  if (k === 'key' || k === 'text') { mdSteps[i][k] = el.value; return; }
  mdSteps[i][k] = Math.round(+el.value || 0);""",
    """  if (k === 'key' || k === 'text' || k === 'js') { mdSteps[i][k] = el.value; return; }
  if (k === 'wh') {                                        // "宽,高,容差%" → w/h/tol
    const p = String(el.value || '').split(',');
    mdSteps[i].w = Math.max(1, Math.round(+p[0] || 0));
    mdSteps[i].h = Math.max(1, Math.round(+p[1] || 0));
    mdSteps[i].tol = Math.max(0, +p[2] || 0);
    return;
  }
  mdSteps[i][k] = Math.round(+el.value || 0);""", 'wh 解析')

rep("""    if (sh.param === 'key') o.key = String(s.key || '').trim();
    if (sh.param === 'text') o.text = String(s.text || '');
    if (sh.param === 'url') o.text = String(s.text || '').trim();
    return o;""",
    """    if (sh.param === 'key') o.key = String(s.key || '').trim();
    if (sh.param === 'text') o.text = String(s.text || '');
    if (sh.param === 'url') o.text = String(s.text || '').trim();
    if (sh.param === 'js') o.js = String(s.js || '').trim();
    if (sh.param === 'wh') { o.w = Math.max(1, Math.round(+s.w || 1)); o.h = Math.max(1, Math.round(+s.h || 1)); o.tol = Math.max(0, +s.tol || 0); }
    if (sh.extra === 'count') o.count = Math.max(0, Math.round(+s.count || 0));
    if (sh.extra === 'skip') o.skip = Math.max(0, Math.round(+s.skip || 0));
    return o;""", 'mdFromSteps 扩展')

rep("""    if (t === 'text') st.text = '';
    if (t === 'goto') st.text = 'https://';""",
    """    if (t === 'text') st.text = '';
    if (t === 'goto') st.text = 'https://';
    if (t === 'cond') st.js = '';
    if (t === 'repeat_begin') st.count = 3;
    if (t === 'pixcmp') { st.x = 100; st.y = 120; st.w = 300; st.h = 120; st.tol = 2; }""", '新增步骤默认值')

rep("""        保存后鼠标大师（tools/MouseDash）打开同一份脚本即可直接播放。""",
    """        <b>进阶</b>：循环开始→循环结束之间的步骤会重复「次数」；条件判断填 JS 表达式，为假时跳过后续「次数/跳过」步数；
        区域截图比对填坐标+「宽,高,容差%」，首次运行自动存基准图（macros/_ref/），之后不一致就跳过后续步数。
        保存后鼠标大师（tools/MouseDash）打开同一份脚本即可直接播放。""", '进阶说明')

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('panel.html done')
