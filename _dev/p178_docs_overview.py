# -*- coding: utf-8 -*-
"""p178: ① 收尾（缓存键 20261110a 入档 + §7.2.2 文档）② 平台首页「采集概览」修正 + 自动刷新 + 使用说明更新"""
import io
import sys

ROOT = r'D:\AIbrower\MediaEyeBrowser'

# ---------------- ① 文档 ----------------
p = ROOT + r'\README.md'
s = io.open(p, 'r', encoding='utf-8', newline='').read()
s = s.replace('同步至代码基线 `panel ?v=20261106i`', '同步至代码基线 `panel ?v=20261110a`')
s = s.replace('面板缓存键：`panel.html?v=20260911h`',
              '面板缓存键：`panel.html?v=20261110a`')
io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('[ok] README 缓存键 → 20261110a')

p = ROOT + r'\docs\06-研发交接-20261106.md'
s = io.open(p, 'r', encoding='utf-8', newline='').read()
s = s.replace('（当前 `?v=20261106i`）', '（当前 `?v=20261110a`）')
s = s.replace('适用代码基线 `panel ?v=20261106i`', '适用代码基线 `panel ?v=20261110a`')

sec = """
### 7.2.2 鼠标大师「动作编辑器」与试运行（2026-11-10 修订）

工作台 → 自动键鼠 → 鼠标大师脚本 → 「编辑」，进入步骤表编辑器（不再是裸 JSON 弹框）。

**动作类型（9 种）**：移动鼠标 / 左键单击 / 左键双击 / 右键单击 / 滚轮滚动 / 按键 / 输入文本 / 等待 / 打开网址。

**每步字段**：X（DX）、Y（DY）、参数（按键名 / 文本 / 网址）、延时(ms)＝动作开始前等待、时长(ms)＝移动鼠标的滑动时长。
行内操作：↑↓ 排序、⧉ 复制、✕ 删除；顶部可按类型「＋ 添加步骤」。

**脚本 JSON（与鼠标大师共用同一份文件）**：
```
{"type":"move","x":..,"y":..,"dur":ms,"time":sec}
{"type":"click|dblclick|rclick","x":..,"y":..,"time":sec}
{"type":"scroll","dx":..,"dy":..,"time":sec}
{"type":"key","key":"enter","time":sec}
{"type":"text","text":"...","time":sec}
{"type":"wait","time":sec}
{"type":"goto","text":"https://...","time":sec}
```
录制格式（`click` + `pressed`、`key_press/key_release`）打开时自动转成可读步骤；保存写回同一份 JSON。

**试运行（真回放）**：`md_play` 用 CDP 真实输入事件在当前标签执行（mouseWheel / mousePressed+Released / rawKeyDown+keyUp / Input.insertText / Navigate），带 `idx/total` 进度推送与随时 `md_play_stop`；不改动磁盘脚本。

**面板→主程序消息桥（重要）**：必须用 `Json::parse` 正规反转义。旧实现手写「去外层引号 + 只反转义 `\\"`」，会把 content 里的转义序列吃掉，导致**任何从面板保存的脚本被截成 `[{` 三个字节**。S18 用例已加守卫。

**MouseDash 播放器同步增强**：`move` 带 `dur` 走平滑轨迹、`click/dblclick/rclick` 先移再按次数点击、`key` 单键、`text` 走剪贴板 Ctrl+V（中文/emoji 可输入，输完还原剪贴板）、`wait` 纯延时；旧录制事件 100% 兼容。
"""
i = s.find('## 7.3')
if i > 0:
    s = s[:i] + sec + '\n' + s[i:]
else:
    s = s.rstrip() + '\n' + sec
io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('[ok] 交接文档：缓存键 + §7.2.2')

# ---------------- ② 面板：采集概览 + 自动刷新 + 使用说明 ----------------
p = ROOT + r'\panel\panel.html'
s = io.open(p, 'r', encoding='utf-8', newline='').read()


def rep(old, new, tag, cnt=1):
    global s
    if s.count(old) != cnt:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new, cnt)
    print('[ok] %s' % tag)


# 2.1 概览取数：兼容「扁平字段」与 P.stats 两种形状（原来只读 P.stats → 永远 0）
rep("""function refreshAll() {
  const st = P.stats || {};
  $('#stTotal').textContent = st.total || 0;
  $('#stToday').textContent = st.today || 0;
  $('#stNeg').textContent = st.neg || 0;
  $('#stPlats').textContent = (st.platforms || []).length;""",
    """function refreshAll() {
  // 主程序推的是扁平字段（total/today/neg/plats…），老代码只读 P.stats → 概览永远 0；
  // 这里两种形状都兼容，并给概览数字加千分位。
  const st = Object.assign({}, P, P.stats || {});
  const nf = v => (v === 0 || v) ? Number(v).toLocaleString('zh-CN') : '0';
  const setTxt = (sel, v) => { const e = $(sel); if (e) e.textContent = nf(v); };
  setTxt('#stTotal', st.total);
  setTxt('#stToday', st.today);
  setTxt('#stNeg', st.neg);
  const plats = st.platforms || st.plats || [];
  if ($('#stPlats')) $('#stPlats').textContent = Array.isArray(plats) ? plats.length : (plats || 0);
  if ($('#stPos')) setTxt('#stPos', st.pos);
  if ($('#stNeu')) setTxt('#stNeu', st.neu);""", '概览取数修正')

rep("""        <div class="stat n"><b id="stNeg">0</b><span>负面内容</span></div>
        <div class="stat"><b id="stPlats">0</b><span>覆盖平台</span></div>
      </div>
    </div>""",
    """        <div class="stat n"><b id="stNeg">0</b><span>负面内容</span></div>
        <div class="stat"><b id="stPlats">0</b><span>覆盖平台</span></div>
      </div>
      <div class="dim" style="font-size:12.5px;margin-top:8px;display:flex;align-items:center;gap:10px;flex-wrap:wrap">
        <span id="ovSync">— 每 5 秒自动同步一次；也可点右侧按钮立即刷新</span>
        <button type="button" class="ghost sm" id="btnOvRefresh">🔄 立即刷新</button>
      </div>
      <div style="display:flex;gap:18px;flex-wrap:wrap;margin-top:10px" class="dim">
        <span>正面 <b id="stPos" style="color:var(--ok)">0</b></span>
        <span>中性 <b id="stNeu">0</b></span>
        <span>负面 <b id="stNeg2" style="color:var(--err)">0</b></span>
      </div>
    </div>""", '概览：同步提示 + 立即刷新')

# 2.2 自动刷新：进首页/每 5 秒拉一次状态（页面可见时才拉，省开销）
rep("""/* ---------- 刷新 ---------- */""",
    """/* ---------- 采集概览自动刷新 ---------- */
let ovTimer = null, ovLast = 0;
function ovTick(force) {
  const page = document.querySelector('.body.on');
  const onWork = !page || page.id === 'p-work';
  if (!onWork && !force) return;
  const now = Date.now();
  if (!force && now - ovLast < 4800) return;
  ovLast = now;
  call('refresh_state', {});
}
function bindOverview() {
  const b = $('#btnOvRefresh');
  if (b && !b.dataset.b) { b.dataset.b = '1'; b.onclick = () => ovTick(true); }
  if (ovTimer) clearInterval(ovTimer);
  ovTimer = setInterval(() => ovTick(false), 5000);
}

/* ---------- 刷新 ---------- */""", '概览自动刷新逻辑')

# 导航到首页时立刻刷新一次
rep("""function goPage(p) {""", """function goPage(p) {
  setTimeout(() => { if (p === 'work') ovTick(true); }, 60);""", '进首页立即刷新')

# 启动时绑定
rep("""bindMdEditor();
call('init', {});""", """bindMdEditor();
bindOverview();
call('init', {});""", '启动绑定概览刷新')

# 2.3 使用说明更新（把自动刷屏/动作编辑器/试运行/概览写进去）
rep("""        <p><b>账号中心 / 任务中心</b>：平台账号与 Chrome 登录态管理；任务到点自动打开平台首页（或按关键词搜索），逐屏下滑采集并实时入库。</p>
        <p><b>主题皮肤</b>：深色 6 套 + 浅色 14 套，在「系统设置」一键切换，重启记忆。</p>""",
    """        <p><b>账号中心 / 任务中心</b>：平台账号与 Chrome 登录态管理；任务到点自动打开平台首页（或按关键词搜索），逐屏下滑采集并实时入库。</p>
        <p><b>快捷刷短视频（自动刷屏）</b>：先打开抖音/快手/B站/小红书等目标页，点右栏「开始刷屏」（或本栏目「▶ 开始刷屏」）即按「间隔±抖动」自动向下滚屏并持续采集；再点一次停止。间隔/抖动/单次滚动/时长可在「自动键鼠」里设，0 分钟=不限时，可长时间跑。</p>
        <p><b>自动键鼠 · 鼠标大师脚本</b>：脚本列表支持新建/重命名/删除；点「编辑」进入<b>动作编辑器</b>，逐步设置动作（移动/单击/双击/右键/滚轮/按键/输入文本/等待/打开网址）与坐标、延时、时长，可上下移、复制、删除；「▶ 在当前标签试运行」会用真实输入事件在当前页面回放，随时可停止。脚本与 tools/MouseDash 共用同一份文件，鼠标大师里也能直接播。</p>
        <p><b>采集概览</b>：累计/今日采集、负面内容、覆盖平台数由数据库实时统计，本页每 5 秒自动同步，也可点「🔄 立即刷新」。</p>
        <p><b>主题皮肤</b>：深色 6 套 + 浅色 14 套，在「系统设置」一键切换，重启记忆。</p>""",
    '使用说明更新')

io.open(p, 'w', encoding='utf-8', newline='').write(s)

# ---------------- ③ 主程序：refresh_state 命令 ----------------
p = ROOT + r'\main.cpp'
s = io.open(p, 'r', encoding='utf-8', newline='').read()
rep('''    } else if (cmd == "md_play") {''',
    '''    } else if (cmd == "refresh_state") {
        PushState();                      // 概览/统计随时可拉（面板每 5s 自动同步）
    } else if (cmd == "md_play") {''', 'refresh_state 命令')
io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('done')
