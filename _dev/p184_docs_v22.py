# -*- coding: utf-8 -*-
"""p184: 更新项目开发文档到 v2.2（2026-11-10 基线）

- §7.2.x 系列归位（此前 7.2/7.2.1/7.2.2 掉在文末、7.2.3 夹在 §7 里）
- 新增 §7.2.4 搜索结果页采集修复
- §6 功能现状、§8 测试、§12 待办、文末版本号同步
- README 版本/代码行数/基线摘要同步
"""
import io
import re
import sys

ROOT = r'D:\AIbrower\MediaEyeBrowser'
DOC = ROOT + r'\docs\06-研发交接-20261106.md'
README = ROOT + r'\README.md'

txt = io.open(DOC, 'r', encoding='utf-8', newline='').read()

# ---------- 1) 按标题切块 ----------
lines = txt.split('\n')
blocks = []          # (heading, [lines])
cur_h, cur = '', []
for ln in lines:
    if re.match(r'^#{2,3} ', ln):
        blocks.append((cur_h, cur))
        cur_h, cur = ln.strip(), [ln]
    else:
        cur.append(ln)
blocks.append((cur_h, cur))
blocks = [(h, b) for h, b in blocks if h or any(x.strip() for x in b)]

WANT = ['## 7.2 自动刷屏', '### 7.2.1 ', '### 7.2.2 ', '### 7.2.3 ']
pulled = {}
for h, b in blocks:
    for w in WANT:
        if h.startswith(w):
            pulled[w] = b
missing = [w for w in WANT if w not in pulled]
if missing:
    print('[warn] 未找到章节:', missing)
blocks = [(h, b) for h, b in blocks if not any(h.startswith(w) for w in WANT)]

# ---------- 2) 新增 §7.2.4 ----------
SEC724 = """### 7.2.4 搜索结果页 / 瀑布流采集（2026-11-10 追加）

**现象**：停在抖音搜索页（如搜索「国防 观察」），页面明明列着十几条视频，实时信息一条都不进。

**根因（三层叠加）**：
1. 搜索结果卡是**哈希 class 的瀑布流方块**：没有 `data-aweme-id`、没有 `<a href>`、没有 `data-e2e`，封面走背景图 →
   抓取脚本拿不到视频 id，只能退回「页面 URL + 文本指纹」当链接；
2. 这个回退 URL 含 `/search`，被内容页闸门 `IsContentPageUrl` 整条丢弃（日志 `skip non-content page … /jingxuan/search/…`）；
3. `grab()` 里 `post('content_inc', title, url || location.href, items)` 的 `|| location.href` 又把空链接回填成搜索页 URL，
   所以即使卡片识别对了也照样被拦；另外去重签名只用 `data-aweme-id`，搜索卡全无 → 签名恒为 `DIV`，第二批视频全被"已发过"挡住。

**修法**：
- `searchCards()`：`a[href*="/video/"]` 够 3 个就按链接锚点找卡片；否则（搜索页）按「卡片尺寸 120~800 × 100~700 +
  视口内 + 有标题样文字 + 含 `\\d{1,2}:\\d{2}` 或 `\\d+万` 特征」识别，按标题去重取前 20；
- **链接为空原样传空**（删除 `|| location.href`）：入库后点标题走「按标题搜索该平台」，与标题一致；
- 去重签名改为**标题指纹**（无 aweme id 时取 `innerText` 前 28 字）；
- 入库前新增两道过滤：`LooksLikeChromeTitle`（导航/页脚文字：充钻石、读屏标签、多列/单列、京ICP备…）与
  `LooksLikeDateTitle`（纯日期/角标：`2025年2月2日`、`· 2026-11-10`）；
- 诊断计数（页面内可查）：`window.__mebGrab`（抓取次数）、`__mebCards`（识别到的卡片数）、`__mebErr`（最近异常）。

**实测**：抖音搜索「国防 观察」往下滚 3 屏 → `grab=18 / cards=17`，实时信息**新增 27 条**（标题正确、无直达链接）；
历史脏记录（导航文字 8 条 + 日期角标 12 条）已清理。

**注意**：搜索结果页确实拿不到视频直链，这类记录 `url` 为空是预期行为；要直达链接必须点进视频详情页（`/video/<id>`）。
"""
if '### 7.2.4' not in txt:
    pulled['### 7.2.4 '] = SEC724.split('\n')

# ---------- 3) 按正确顺序插回 §8 之前 ----------
order = ['## 7.2 自动刷屏', '### 7.2.1 ', '### 7.2.2 ', '### 7.2.3 ', '### 7.2.4 ']
insert_at = None
for i, (h, b) in enumerate(blocks):
    if h.startswith('## 8.'):
        insert_at = i
        break
if insert_at is None:
    insert_at = len(blocks)

new_blocks = []
for i, (h, b) in enumerate(blocks):
    if i == insert_at:
        for w in order:
            if w in pulled:
                body = pulled[w]
                # 去掉块首尾多余空行
                while body and not body[0].strip():
                    body = body[1:]
                while body and not body[-1].strip():
                    body = body[:-1]
                new_blocks.append((body[0], body + ['']))
    new_blocks.append((h, b))
txt = '\n'.join(x for h, b in new_blocks for x in b)

# ---------- 4) 章节内容更新 ----------
def sub(old, new, tag, cnt=1):
    global txt
    if txt.count(old) != cnt:
        print('[FAIL] %s count=%d' % (tag, txt.count(old)))
        sys.exit(1)
    txt = txt.replace(old, new, cnt)
    print('[ok] %s' % tag)

# 4.1 §6.1 已完成：补三条新能力
anchor = "### 6.2 面板栏目（可见）"
add = """### 6.1.1 2026-11-10 新增能力（已完成并验收）

| 能力 | 入口 | 验收 |
|---|---|---|
| 快捷刷短视频（自动刷屏） | 右栏「开始刷屏/停止刷屏」、工作台·自动键鼠 | CDP 真滚轮；从工作台启动会自动回浏览模式；跟随当前标签；30s 滚 10 次、新增 96 条记录 |
| 鼠标大师动作编辑器（9 种动作 + 延时/时长/增删排序/复制） | 工作台·自动键鼠·脚本「编辑」 | 面板内改步骤→保存落盘 JSON 正确；与 MouseDash 共用同一份脚本 |
| 脚本试运行（真回放） | 编辑器「▶ 在当前标签试运行」 | `md_play` 用 CDP 真实输入事件：scroll 生效（scrollY 0→700）、text 输入「舆情监测QA」成功 |
| 进阶动作：循环 N 次 / 条件判断(JS) / 区域截图比对 | 同编辑器「次数/跳过」列 | 循环 3×250px → 750；条件假→跳过、真→执行；截图比对 同画面 ratio 0.0000、变画面 0.9998 并跳过 |
| 采集概览自动更新 | 工作台·平台首页 | 累计/今日/负面/平台数与 DB 一致（1,151），每 5s 自动同步，「🔄 立即刷新」 |
| 工作台打不开自愈 | 顶部「工作台」 | 面板缺失/失联时自动重建或重载（看门狗 6s ping、20s 无 pong 重载） |
| 搜索结果页/瀑布流采集 | 打开抖音搜索页直接下滑 | 搜索「国防 观察」滚 3 屏新增 27 条 |

"""
sub(anchor, add + anchor, '§6 新增能力表')

# 4.2 §8 测试：补守卫说明
anchor8 = "## 9. 开发工作法（必须遵守）"
add8 = """**2026-11-10 基线**：S 17 通过 / 1 人工确认（S11 图标像素判据在整跑时点击不生效，单跑 PASS）/ C 13/13。
S18 已扩展为守卫集合（原自动刷屏守卫 + 以下三组静态断言）：

- **S19**：面板存在动作编辑器（`mdStepsBody`/`mdToSteps`/`mdFromSteps`）、主程序有 `ID_MDPLAY_TIMER`/`MdDispatchStep`/`md_play`，
  且面板→主程序消息桥必须写成 `Json jmsg = Json::parse(rawU8)`（防回退到手写反转义把脚本截断）；
- **S20**：采集概览取数兼容扁平字段（`Object.assign({}, P, P.stats`）、`ovTick` 自动刷新链路、`btnOvRefresh`/`ovSync` 元素，
  以及循环/条件/区域截图比对三种进阶动作在 `main.cpp` 与面板选项中同时存在；
- **S21**：面板自愈（`PanelHeal`/`PanelUrl()`/`ID_PANEL_WD_TIMER`/`PanelWatchdogTick`/`ping→pong`）。

采集侧另有两条隐性契约（改动务必同步）：`post('content_inc', title, url, items)` **不得**把空 url 回填成 `location.href`；
卡片去重签名在无 `data-aweme-id` 时必须回落到标题指纹。

"""
sub(anchor8, add8 + anchor8, '§8 测试基线')

# 4.3 §12 待办：勾掉已完成，补遗留
old_todo = "## 13. 新对话开工清单"
add_todo = """### 12.1 2026-11-10 遗留（下次接手优先）

1. **抖音批量关注未跑完**：目标是 20 组涉军关键词搜索 + 关注粉丝>1000 的用户，目前只完成「涉军」1 组（已关注 4 个：
   老班长有话说 11.0万、重交摆王 44.1万、优抚君 4.2万、孙强 8.5k）。驱动脚本 `_dev/dy_follow.py`（可断点续跑，
   日志 `_dev/dy_follow_log.json`）卡在两处：搜索提交不稳定（回车偶尔不触发 SPA 路由）、面板→主程序 `eval` 桥高频调用丢命令。
   建议：先给 `eval_active` 加「回执序号」再续跑，或改用独立 CDP 驱动（需该浏览器有抖音登录态）；批量关注注意风控，5~8 个/批。
2. **S11 用例易受环境影响**：整跑时两次点击前后图标剖面完全相同，判为「点击未生效/非前台」并上报人工确认；单跑 PASS。
3. **搜索结果页无直达链接**属平台限制（卡片无 href/aweme id），如需直链要走详情页。

"""
sub(old_todo, add_todo + old_todo, '§12 遗留')

# 4.4 版本尾注
txt = re.sub(r'_文档版本：2026-11-06 v2\.1 · 维护：项目组（吴）· 适用代码基线 `panel \?v=[0-9a-z]+`_',
             '_文档版本：2026-11-10 v2.2 · 维护：项目组（吴）· 适用代码基线 `panel ?v=20261110e`_', txt)
io.open(DOC, 'w', encoding='utf-8', newline='').write(txt)
print('[ok] 文档已重排并写入')

# ---------- 5) README ----------
r = io.open(README, 'r', encoding='utf-8', newline='').read()
old_head = "> 文档版本：v2.1（2026-11-06，同步至代码基线 `panel ?v=20261110e`）· 代码行数：main.cpp 7507 / core.cpp 1548 / core.h 212 / panel.html 1786"
new_head = "> 文档版本：v2.2（2026-11-10，同步至代码基线 `panel ?v=20261110e`）· 代码行数：main.cpp 8883 / core.cpp 1772 / core.h 218 / panel.html 2442"
if r.count(old_head) != 1:
    print('[FAIL] README 头部未匹配')
else:
    r = r.replace(old_head, new_head)
    old_p = "v2.1 起「自动浏览 / 浏览方案 / 录制回放」整体下线"
    new_p = ("v2.2（2026-11-10）新增：快捷刷短视频（CDP 真滚轮自动刷屏）、鼠标大师**动作编辑器**"
             "（9 种动作 + 循环/条件判断/区域截图比对 + 延时/时长 + 试运行真回放）、采集概览自动更新"
             "（5s 同步、修正长期显示 0 的取数 bug）、工作台面板自愈、抖音**搜索结果页/瀑布流**逐条采集。"
             "v2.1 起「自动浏览 / 浏览方案 / 录制回放」整体下线")
    if r.count(old_p) == 1:
        r = r.replace(old_p, new_p)
    io.open(README, 'w', encoding='utf-8', newline='').write(r)
    print('[ok] README 已更新')

# ---------- 6) 校验章节顺序 ----------
headings = [l for l in io.open(DOC, 'r', encoding='utf-8', newline='').read().split('\n') if re.match(r'^#{2,3} ', l)]
print('--- 章节顺序（7.x 附近）---')
for h in headings:
    if h.startswith('## 7') or h.startswith('## 8') or h.startswith('## 9') or h.startswith('### 6.1.1') or h.startswith('### 12.1'):
        print('   ', h)
