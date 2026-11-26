# -*- coding: utf-8 -*-
"""p185: 同步更新 02 用户手册 / 03 开发者指南 / 05 构建测试（v2.2 内容）"""
import io
import re

ROOT = r'D:\AIbrower\MediaEyeBrowser'


def load(p):
    return io.open(p, 'r', encoding='utf-8', newline='').read().replace('\r\n', '\n')


def save(p, s):
    io.open(p, 'w', encoding='utf-8', newline='').write(s.replace('\n', '\r\n'))


def insert_before(s, anchor, block, tag):
    if s.count(anchor) != 1:
        print('[FAIL] %s count=%d' % (tag, s.count(anchor)))
        return s
    print('[ok] %s' % tag)
    return s.replace(anchor, block + anchor, 1)


# ================= 02 用户手册 =================
p = ROOT + r'\docs\02-用户手册.md'
s = load(p)
block = """## 5.5 自动刷屏（快捷刷短视频）

1. 先在浏览器里打开目标页（抖音精选/推荐、快手、B站、小红书等）；
2. 点**信息面板右上「开始刷屏」**，或到「工作台 → 自动键鼠」点「▶ 开始刷屏」；
3. 页面会按「间隔 ± 抖动」自动向下滚动，同时实时信息持续入库；再点一次「停止刷屏」结束。

参数（工作台 → 自动键鼠 → 自动刷屏）：

| 参数 | 含义 | 建议 |
|---|---|---|
| 滚动间隔 | 平均几秒滚一屏 | 4~8 秒（太快容易被风控） |
| 间隔抖动 | 每次间隔随机浮动百分比 | 30%~50% |
| 单次滚动 | 一次滚多少像素 | 700~900（约一屏） |
| 刷屏时长 | 到点自动停；0 = 不限时 | 30 分钟起 |

说明：滚动用的是**真实滚轮事件**（和手滚鼠标一样），当前标签切到哪个页面就刷哪个；
从工作台启动时会自动切回浏览模式，边刷边看得见。

## 5.6 鼠标大师脚本：动作编辑器与试运行

「工作台 → 自动键鼠 → 鼠标大师脚本」：

- **新建 / 重命名 / 删除**脚本；点「编辑」进入**动作编辑器**；
- 支持 9 种动作：移动鼠标、左键单击、左键双击、右键单击、滚轮滚动、按键、输入文本、等待、打开网址；
- 每一步可设：X/Y（坐标或滚动量）、参数（按键名 / 文本 / 网址）、**延时(ms)**（动作前等多久）、**时长(ms)**（移动鼠标的滑动时长）；
- 行内可 ↑↓ 排序、⧉ 复制、✕ 删除；顶部按类型「＋ 添加步骤」；
- **进阶动作**：「循环开始(次数) / 循环结束」成对使用；「条件判断(JS)」填表达式，为假时跳过后续 N 步；
  「区域截图比对」填坐标 + 「宽,高,容差%」，首次运行自动存基准图，之后画面不一致就跳过后续 N 步。
  （最后两列的「次数/跳过」就是给它们用的。）
- **▶ 在当前标签试运行**：用真实鼠标键盘事件在当前页面回放，随时「■ 停止」，不会改动磁盘脚本；
- 脚本与 `tools/MouseDash` 共用同一份文件，鼠标大师里也能直接播放。

## 5.7 采集概览

工作台首页的「采集概览」显示累计采集、今日采集、负面内容、覆盖平台数，以及正面/中性/负面分布；
数据由数据库实时统计，**每 5 秒自动同步**，也可点「🔄 立即刷新」。

## 5.8 搜索结果页也能采集

抖音/快手等搜索结果页直接下滑即可采集：每张结果卡按标题去重逐条入库。
这类卡片往往没有直达视频链接，记录会以「无链接」形态出现，点标题时自动**按标题搜索该平台**；
需要直链时点进视频详情页（`/video/<id>`）再采集。

"""
s = insert_before(s, '## 6. 任务中心：定时采集', block, '02 用户手册新增 5.5~5.8')
save(p, s)

# ================= 03 开发者指南 =================
p = ROOT + r'\docs\03-开发者指南.md'
s = load(p)
block = """### 2.8 自动刷屏引擎（AutoScroll*）

- 单一 500ms 定时器 `ID_AUTOSCROLL_TIMER` + 到期调度（`ScheduleNext`，带抖动与 12% 概率的"阅读停顿"）；
- 滚动走 **CDP `Input.dispatchMouseEvent{mouseWheel}`**：JS 版 `scrollBy` 在虚拟列表里滚的是内部容器，
  页面看不出来（日志 `ret=700+` 但画面不动）；CDP 由浏览器自己决定滚哪个容器，等价人手滚轮；
- 自愈：每拍探测最大 `scrollTop`，连续两拍不变 → 用 JS 找可滚容器补滚一次（`autoscroll: js-fallback scroll`）；
- 采集联动：`document.addEventListener('scroll', …, {capture:true})` + 1.5s 轮询（虚拟列表两者都不触发时兜底）；
- 从控制台模式启动自动刷屏会先 `SetConsoleMode(false)`，并跟随当前可见标签（`autoscroll: retarget -> tab N`）。

### 2.9 脚本试运行（md_play）

`md_play` 把面板传来的步骤数组用 CDP 真实输入事件回放：`mouseMoved`/`mousePressed|Released`/`mouseWheel`/
`rawKeyDown|keyUp`/`Input.insertText`/`Navigate`。引擎是 `ID_MDPLAY_TIMER`(60ms) + 步骤延时，支持
`repeat_begin/repeat_end`（循环栈 `g_mdLoop`）、`cond`（JS 求值 + `g_mdSkip` 行内跳过）、
`pixcmp`（GDI 抓屏与 `macros/_ref/<key>.raw` 逐像素比对，差异比例 > tol 则跳过）。

**面板→主程序消息桥**必须用 `Json::parse` 正规反转义：手写「去外层引号 + 只反转义 `\\"`」会导致
从面板保存的脚本被截成 `[{`（历史事故，S18 已加守卫）。

### 2.10 面板（工作台）生命周期与自愈

- 面板是独立 WebView2（`g_panelWebview`），`InitPanel()` 幂等（`g_panelInited`/`g_panelWebview` 双判）；
- `SetConsoleMode(true)` 时若无 webview → `PanelHeal()` 重建；20s 无心跳 → 重载面板页；
- 看门狗 `ID_PANEL_WD_TIMER`(6s)：发 `ping`，面板回 `pong` 刷新 `g_panelPongAt`；`ExecuteScript` 连续 2 次失败
  或 20s 无 pong → 重新 `Navigate(PanelUrl())`；日志前缀 `panel-heal:`；命令 `panel_heal` 可手动触发。

### 2.11 采集侧的卡片识别与闸门

- `cards()` 顺序：搜索结果页分支（`searchCards()`）→ `[data-aweme-id]` → `data-e2e` 语义选择器 → 结构识别 →
  最大块退路。搜索页卡片是哈希 class 瀑布流（无 id/链接），走「卡尺寸 + 视口内 + 标题样文字 + 时长/播放量特征」识别；
- `post('content_inc', title, url, items)` **不得**把空 url 回填 `location.href`（回填后含 `/search` 会被
  `IsContentPageUrl` 整条丢弃）；去重签名在无 `data-aweme-id` 时回落到**标题指纹**；
- 入库前拦：`LooksLikeChromeTitle`（导航/页脚文字）、`LooksLikeDateTitle`（`2025年2月2日` 这类角标）、
  `LooksLikeProgressTitle`（`00:01 / 02:00`）；
- 现场诊断：页面内 `window.__mebGrab`（抓取次数）/`__mebCards`（识别卡片数）/`__mebErr`（最近异常）。

"""
s = insert_before(s, '## 3. 控件 ID 速查表', block, '03 开发者指南新增 2.8~2.11')
save(p, s)

# ================= 05 构建部署与测试 =================
p = ROOT + r'\docs\05-构建部署与测试.md'
s = load(p)
block = """### 自动刷屏 / 自动键鼠 / 概览（v2.2）

| 检查项 | 期望 |
|---|---|
| 右栏「开始刷屏」 | 按钮变「停止刷屏」，页面每 4 秒左右滚一屏，日志 `autoscroll: wheel #N hr=0` |
| 从工作台启动 | 自动切回浏览模式，页面可见在滚 |
| 切换标签 | 日志 `autoscroll: retarget -> tab N`，面板状态行显示「正在刷：<标题>」 |
| 自动键鼠 → 编辑脚本 | 步骤表可增删改、↑↓ 排序；保存后 `tools/MouseDash/macros/*.json` 内容为步骤数组 |
| 「▶ 在当前标签试运行」 | 滚轮/点击/输入真实生效，可「■ 停止」；不影响磁盘脚本 |
| 采集概览 | 累计/今日/负面/平台数与数据库一致，每 5s 自动变化 |
| 工作台打不开 | 面板缺失/失联时自动重建或重载（日志 `panel-heal:`），不用重启应用 |
| 抖音搜索结果页采集 | 搜索关键词后下滑，实时信息逐条新增（标题正确，链接可能为空） |

**回归基线（2026-11-10）**：`python run.py S` → 17 通过 / 1 人工确认（S11 像素判据整跑易失真，单跑 PASS）；
`python run.py C` → 13/13 全绿。S18 内含 S19~S21 静态守卫（动作编辑器/概览自动刷新/面板自愈/消息桥反转义）。

"""
s = insert_before(s, '### 词库与预警', block, '05 测试清单新增')
save(p, s)
print('done')
