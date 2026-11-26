# -*- coding: utf-8 -*-
"""多方案浏览：阶段5a — 面板 HTML/CSS（新栏目、方案卡、编辑器、站点绑定表、自动浏览页改造、移除系统设置浏览行为）"""
P = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'


def rep(old, new, tag):
    s = open(P, encoding='utf-8', errors='replace').read()
    n = s.count(old)
    assert n == 1, '%s: 锚点命中 %d 次' % (tag, n)
    open(P, 'w', encoding='utf-8', newline='').write(s.replace(old, new, 1))
    print('ok:', tag)


# 1) 侧栏导航：自动浏览 之后加「浏览方案」
rep('''  <div class="nav" data-p="browse"><span class="ico">🤖</span>自动浏览</div>''',
    '''  <div class="nav" data-p="browse"><span class="ico">🤖</span>自动浏览</div>
  <div class="nav" data-p="plans"><span class="ico">🎛</span>浏览方案</div>''', '导航加浏览方案')

# 2) 自动浏览页：单一表单 → 方案选择 + 开始/停止
rep('''      <div id="browseState" class="browse-state">待机 — 在下方保存设置，然后点「▶ 开始」或右栏「▶ 自动浏览」</div>
      <form id="brForm" style="display:flex;gap:7px;row-gap:9px;flex-wrap:wrap;align-items:center;margin-top:9px">
        <label class="brchk"><input type="checkbox" id="brAnthropo"> 拟人模式</label>
        <label class="brsel">节奏 <select id="brSpeed">
          <option value="0">从容（慢读）</option>
          <option value="1" selected>标准</option>
          <option value="2">敏捷</option></select></label>
        <label class="brchk"><input type="checkbox" id="brClick" checked> 点读详情</label>
        <label class="brchk"><input type="checkbox" id="brMouse" checked> 鼠标游移</label>
        <label class="brsel">时长上限 <select id="brMaxMin">
          <option value="1">1 分钟</option>
          <option value="3">3 分钟</option>
          <option value="5" selected>5 分钟</option>
          <option value="10">10 分钟</option>
          <option value="30">30 分钟</option></select></label>
        <label class="brsel">停读 <select id="brRead">
          <option value="2">2 秒</option>
          <option value="3">3 秒</option>
          <option value="4" selected>4 秒</option>
          <option value="6">6 秒</option>
          <option value="8">8 秒</option></select></label>
        <button type="submit" class="ghost sm" style="font-size:13px">💾 保存</button>
        <button type="button" id="brGo" style="font-size:13px">▶ 开始拟人浏览</button>
        <button type="button" id="brStop" class="ghost sm" style="font-size:13px">■ 停止</button>
      </form>''',
'''      <div id="browseState" class="browse-state">待机 — 选择方案后点「▶ 开始拟人浏览」</div>
      <div style="display:flex;gap:9px;flex-wrap:wrap;align-items:center;margin-top:10px">
        <label class="brsel">浏览方案 <select id="brPlanSel" style="max-width:260px"></select></label>
        <button type="button" id="brGo" style="font-size:13px">▶ 开始拟人浏览</button>
        <button type="button" id="brStop" class="ghost sm" style="font-size:13px">■ 停止</button>
        <button type="button" id="brToPlans" class="ghost sm" style="font-size:13px">🎛 编辑方案</button>
        <span class="dim" style="font-size:12px" id="brPlanHint">打开已绑定专属方案的网站后点开始，会自动套用该网站的方案</span>
      </div>''', '自动浏览页改方案选择')

# 3) 新增「浏览方案」页面（插在自动浏览页结束后）
rep('''  <!-- 平台首页 -->
  <div class="body on" id="p-work">''',
'''  <!-- 浏览方案（多方案 + 站点专属） -->
  <div class="body" id="p-plans">
    <div class="card">
      <h3><span class="dot" style="background:#22d3ee"></span>浏览方案
        <span class="dim" style="font-size:12px">多套拟人节奏 · 支持为不同收藏网站绑定专属方案</span></h3>
      <div class="dim" style="font-size:12.5px;line-height:1.7">
        每套方案包含：<b>滚动</b>（翻屏幅度 / 平滑或瞬时 / 每屏停留）、<b>点击</b>（点读正文概率 / 详情页深读时长）、
        <b>回看与回顶</b>（幅度与概率）、<b>鼠标</b>（是否游移 / 移动速度）、<b>键盘</b>（PageDown/空格/Home 翻页占比）、
        <b>采集</b>（提取间隔 / 是否入库）与<b>时长上限</b>。
        浏览开始时按当前网址匹配：方案自带域名 → 收藏项绑定 → 默认方案。
      </div>
      <div class="plans" id="planList"></div>
      <div style="margin-top:11px;display:flex;gap:8px;align-items:center;flex-wrap:wrap">
        <button type="button" id="btnPlanNew" class="ghost sm">＋ 新建方案</button>
        <span class="dim" style="font-size:12px">内置预设不可删除；默认方案用于未绑定网站</span>
      </div>
    </div>

    <div class="card" id="planEditor" style="display:none">
      <h3><span class="dot" style="background:#fbbf24"></span><span id="peTitle">编辑方案</span>
        <span class="dim" style="font-size:12px">所有参数都会真实影响浏览节奏</span></h3>
      <div class="pe-head">
        <label>方案名<input id="peName" maxlength="24" placeholder="如：抖音-慢读"></label>
        <label>专属域名（可空）<input id="peSite" placeholder="如 douyin.com"></label>
        <label>节奏基调<select id="peSpeed" data-k="speed">
          <option value="0">从容（慢读）</option><option value="1">标准</option><option value="2">敏捷</option></select></label>
        <label>单次时长上限<select id="peMaxMin" data-k="maxMin">
          <option value="1">1 分钟</option><option value="3">3 分钟</option><option value="5">5 分钟</option>
          <option value="10">10 分钟</option><option value="15">15 分钟</option><option value="30">30 分钟</option>
          <option value="60">60 分钟</option></select></label>
      </div>

      <div class="pe-grp">
        <div class="pe-gt">滚动</div>
        <label>翻屏幅度 <span class="pe-out" id="peScrollOut">45 – 95 %</span>
          <span class="pe-two">
            <input type="range" id="peScrollMin" data-k="scrollMin" min="10" max="100" step="5">
            <input type="range" id="peScrollMax" data-k="scrollMax" min="10" max="100" step="5">
          </span></label>
        <label>每屏停读基准 <span class="pe-out" id="peReadOut">4 秒</span>
          <input type="range" id="peRead" data-k="readSec" min="1" max="20"></label>
        <label>停留随机附加 <span class="pe-out" id="peDwellOut">0 – 3 秒</span>
          <input type="range" id="peDwell" data-k="dwellMax" min="0" max="15"></label>
        <label class="chk"><input type="checkbox" id="peSmooth" data-k="scrollSmooth"> 平滑滚动（关=瞬时跳转）</label>
      </div>

      <div class="pe-grp">
        <div class="pe-gt">点击 · 回看 · 回顶</div>
        <label>点读详情概率 <span class="pe-out" id="peClickOut">18 %</span>
          <input type="range" id="peClickPct" data-k="clickPct" min="0" max="60"></label>
        <label>回看概率 <span class="pe-out" id="peBackOut">19 %</span>
          <input type="range" id="peBackPct" data-k="backPct" min="0" max="45"></label>
        <label>回页顶概率 <span class="pe-out" id="peTopOut">8 %</span>
          <input type="range" id="peTopPct" data-k="topPct" min="0" max="30"></label>
        <label>回看幅度 <input type="number" id="peBackMin" data-k="backMin" min="1" max="45">
          <input type="number" id="peBackMax" data-k="backMax" min="1" max="45"> %</label>
        <label>详情页深读 <input type="number" id="peDeepMin" data-k="deepMin" min="3" max="120">
          <input type="number" id="peDeepMax" data-k="deepMax" min="3" max="120"> 秒</label>
        <label class="chk"><input type="checkbox" id="peClickLinks" data-k="clickLinks"> 允许点开正文详情</label>
        <div class="pe-hint">翻屏概率自动补足剩余：<b id="peScrollPct">55 %</b>（保底 10%）</div>
      </div>

      <div class="pe-grp">
        <div class="pe-gt">鼠标 · 键盘 · 采集</div>
        <label>鼠标移动速度 <span class="pe-out" id="peMsOut">6 / 10</span>
          <input type="range" id="peMouseSpeed" data-k="mouseSpeed" min="1" max="10"></label>
        <label>键盘翻页占比 <span class="pe-out" id="peKeyOut">0 %</span>
          <input type="range" id="peKeyPct" data-k="keyPct" min="0" max="100"></label>
        <label>采集间隔 <span class="pe-out" id="peExtractOut">4 秒</span>
          <input type="range" id="peExtract" data-k="extractSec" min="2" max="60" step="1"></label>
        <label class="chk"><input type="checkbox" id="peMouse" data-k="mouseMove"> 鼠标游移（模拟视线跟随）</label>
        <label class="chk"><input type="checkbox" id="peStore" data-k="store"> 采集内容入库保存</label>
        <label class="chk"><input type="checkbox" id="peAnthropo" data-k="anthropo"> 拟人节律（关=老式等速滚动）</label>
      </div>

      <div class="pe-foot">
        <button type="button" id="peSave">💾 保存方案</button>
        <button type="button" id="peCancel" class="ghost">取消</button>
        <span class="dim" style="font-size:12px" id="peNote"></span>
      </div>
    </div>

    <div class="card">
      <h3><span class="dot" style="background:#6aa84f"></span>收藏网站 → 专属方案
        <span class="dim" style="font-size:12px">不改就是「跟随默认方案」</span></h3>
      <div style="display:flex;gap:8px;align-items:center;margin:4px 0 9px">
        <input id="assignFilter" placeholder="搜索网站名 / 域名" style="max-width:240px">
        <span class="dim" style="font-size:12px" id="assignCount"></span>
      </div>
      <div class="scroll-y" style="max-height:430px">
        <table>
          <thead><tr><th style="width:40%">网站</th><th style="width:34%">域名</th><th style="width:26%">浏览方案</th></tr></thead>
          <tbody id="assignBody"></tbody>
        </table>
      </div>
    </div>
  </div>

  <!-- 平台首页 -->
  <div class="body on" id="p-work">''', '新增浏览方案页')

# 4) 系统设置：移除「浏览行为」设置（改为迁移提示，保留存储卡）
rep('''      <div class="card"><h3><span class="dot"></span>浏览行为</h3>
        <form>
          <label style="display:flex;align-items:center;gap:7px">滚动间隔<select id="setInterval"><option value="1">1 秒</option><option value="2" selected>2 秒</option><option value="4">4 秒</option></select></label>
          <label style="display:flex;align-items:center;gap:7px">提取频率<select id="setExtract"><option value="3">每 3 屏</option><option value="5" selected>每 5 屏</option><option value="10">每 10 屏</option></select></label>
          <label style="display:flex;align-items:center;gap:7px"><input type="checkbox" id="setStore" style="accent-color:#6aa84f"> 实时情报入库保存 <span class="dim" style="font-size:12px">（关=仅实时流，不入数据库）</span></label>
          <button id="btnSaveBehavior" class="ghost">保存</button>
        </form>
      </div>''',
'''      <div class="card"><h3><span class="dot"></span>浏览行为</h3>
        <div class="dim" style="font-size:13px;line-height:1.8;margin-bottom:9px">
          滚动幅度、停读与停留、点击/回看/回顶概率、鼠标移动速度、键盘翻页、采集间隔与入库——
          这些参数已全部迁移到 <b>「浏览方案」</b>，并支持保存多套、按网站绑定专属方案。
        </div>
        <button class="ghost sm" type="button" onclick="switchPage('plans')">前往「浏览方案」</button>
      </div>''', '移除系统设置浏览行为')

# 5) CSS
rep('''</style>''',
'''/* ---------- 浏览方案（多方案） ---------- */
.plans{display:grid;grid-template-columns:repeat(auto-fill,minmax(252px,1fr));gap:10px;margin-top:11px}
.plan{position:relative;border:1px solid var(--line);border-radius:11px;padding:11px 12px;background:var(--bg2);transition:transform .16s,border-color .16s,box-shadow .16s}
.plan:hover{transform:translateY(-1px);border-color:var(--acc)}
.plan.on{border-color:var(--acc);box-shadow:0 0 0 1px var(--acc) inset}
.plan h4{margin:0 0 7px;font-size:14px;display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.plan .pbadge{font-size:11px;padding:1px 7px;border-radius:999px;border:1px solid var(--line);color:var(--dim);font-weight:400}
.plan .pbadge.def{color:#fff;background:var(--acc);border-color:transparent}
.plan .pbadge.bi{color:var(--acc);border-color:var(--acc)}
.plan .psum{font-size:12px;color:var(--dim);line-height:1.75}
.plan .psum b{color:var(--txt);font-weight:600}
.plan .pact{display:flex;gap:6px;margin-top:10px;flex-wrap:wrap}
.plan .pact button{padding:3px 9px;font-size:12px}
.pe-head{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px 14px;align-items:start}
.pe-head label,.pe-grp label{font-size:12.5px;color:var(--dim);display:flex;flex-direction:column;gap:4px}
.pe-head input,.pe-head select,.pe-grp input[type=number],.pe-grp select{
  background:var(--bg2);border:1px solid var(--line);border-radius:7px;color:var(--txt);padding:5px 8px;font-size:13px;font-family:inherit}
.pe-grp{border-top:1px dashed var(--line);margin-top:12px;padding-top:11px;
  display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px 14px;align-items:start}
.pe-gt{grid-column:1/-1;font-size:12px;color:var(--acc);font-weight:600;letter-spacing:.6px;margin-bottom:-2px}
.pe-out{color:var(--txt);font-weight:600}
.pe-two{display:flex;flex-direction:column;gap:3px}
.pe-grp label.chk,.pe-head label.chk{flex-direction:row;align-items:center;gap:6px;font-size:12.5px;color:var(--txt)}
.pe-hint{grid-column:1/-1;font-size:12px;color:var(--dim)}
.pe-hint b{color:var(--acc)}
input[type=range]{-webkit-appearance:none;appearance:none;height:4px;border-radius:3px;background:var(--line);outline:none}
input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;width:13px;height:13px;border-radius:50%;background:var(--acc);border:2px solid var(--bg1);cursor:pointer}
.pe-foot{display:flex;gap:9px;align-items:center;margin-top:14px;padding-top:11px;border-top:1px solid var(--line);flex-wrap:wrap}
#assignBody select{background:var(--bg2);border:1px solid var(--line);border-radius:6px;color:var(--txt);padding:3px 6px;font-size:12.5px;max-width:180px}
#assignBody tr:hover td{background:rgba(127,127,127,.06)}
.assign-def{color:var(--dim);font-size:12px}
</style>''', 'CSS 追加')

print('阶段5a 面板 HTML/CSS 完成')
