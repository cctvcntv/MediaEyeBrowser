# -*- coding: utf-8 -*-
"""p83: 文档残留清理（README / docs 01/02/03/04 的拟人浏览与 browse_* 描述）"""
import io
import sys

ROOT = r'D:\AIbrower\MediaEyeBrowser'


def edit(rel, pairs):
    p = ROOT + '\\' + rel.replace('/', '\\')
    s = io.open(p, 'r', encoding='utf-8', newline='').read()
    for old, new in pairs:
        if s.count(old) != 1:
            print('[FAIL] %s count=%d :: %s' % (rel, s.count(old), old[:70].replace('\n', ' ')))
            sys.exit(1)
        s = s.replace(old, new)
    io.open(p, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s (%d)' % (rel, len(pairs)))


edit('README.md', [
    ("| [docs/03-开发者指南.md](docs/03-开发者指南.md) | 代码地图、情报流采集链路、拟人化引擎、主题/hover 体系、消息桥命令表、控件 ID 表、扩展指南 | 开发/维护 |",
     "| [docs/03-开发者指南.md](docs/03-开发者指南.md) | 代码地图、情报流采集链路、任务执行器、主题/hover 体系、消息桥命令表、控件 ID 表、扩展指南 | 开发/维护 |"),
    ("定时任务到点自动拟人浏览一轮",
     "定时任务到点自动打开平台下滑采集一轮"),
    ("对拟人浏览与采集链路同样生效",
     "对采集链路同样生效"),
])

edit('docs/01-项目总览与架构.md', [
    ("├─ main.cpp                 主程序：窗口/标签/收藏栏/主题/hover/提取引擎/拟人浏览/消息桥/AI 大模型链（≈5900 行）",
     "├─ main.cpp                 主程序：窗口/标签/收藏栏/主题/hover/提取引擎/任务执行器/消息桥/AI 大模型链（≈7500 行）"),
    ("├─ mediaeye.ini             用户设置：theme=N、browse_* 拟人参数",
     "├─ mediaeye.ini             用户设置：theme=N、stream_*、ai_judge、ua_profile、sens_*、browse_store（入库开关）"),
    ("> 采集引擎 → 拟人化浏览引擎 → 标签管理 → 主题系统 → 持久化 → 自绘（标签/按钮/窗口钮）→ 布局 → 收藏栏 → 右栏 → CDP 保存截图 → 面板桥 → 登录检测 → WndProc → 主函数。",
     "> 采集引擎 → 任务执行器 → 标签管理 → 主题系统 → 持久化 → 自绘（标签/按钮/窗口钮）→ 布局 → 收藏栏 → 右栏 → CDP 保存截图 → 面板桥 → 登录检测 → WndProc → 主函数。"),
    ("     → 工作台模式（面板全屏）→ PANEL_READY 恢复主题/拟人参数",
     "     → 工作台模式（面板全屏）→ PANEL_READY 恢复主题/入库开关/UA/LLM 配置"),
])

edit('docs/02-用户手册.md', [
    ("①确认页面已滚动出新内容（拟人浏览会自动滚）",
     "①确认页面已滚动出新内容（执行采集任务会自动下滑）"),
])

edit('docs/03-开发者指南.md', [
    ("| 469–671 | **拟人化浏览引擎** | kLinkPickJs、BrwScrollPct/ScrollTo/Nav、BrowseTick、StartBrowse、StopBrowse、BrwMouseWander |",
     "| ~~469–671~~ | ~~拟人化浏览引擎~~（v2.1 已删除） | 采集任务改由任务执行器承担（见 §2.2） |"),
    ("| 1015–1090 | 拟人参数 ini | ReadIniInt / SaveBrowseToIni / LoadBrowseFromIni |",
     "| 900–1000 | ini 读写 | ReadIniInt / LoadBrowseFromIni（仅入库开关）/ IniGetLine / IniSetLine |"),
    ("""### 2.2 拟人化浏览引擎（BrowseTick 状态机）

定时器 ID_BROWSE_TIMER 每秒一拍，`AppCore.browseAct/browseRem` 驱动状态机；动作到期后按**加权随机**选择下一动作：

| 概率 | 动作 | 实现 |
|---|---|---|
| 55% | 翻屏浏览 | BrwScrollPct(45–95%) smooth + 停读 4±s |
| 19% | 回看上一段 | BrwScrollPct(-(4–16%)) |
| 18% | 点读详情 | kLinkPickJs 收集可视同源正文链接（过滤广告词/导航/超尺寸）→ 随机 1 条 → BrwNav(location.assign) → 深读 6–12s → GoBack 返回列表 |
| 8% | 回到页顶 | BrwScrollTo(0) |

附加：每 4s 提取一次；browseSec ≥ maxMin×60 自动停（StopBrowse 上报面板）；鼠标游移 BrwMouseWander 每 2s 平滑小步移动（可关）。参数全部走 `AppCore::bp`（BrowseParams），ini 持久化，面板 browse_set 命令下发。

> 点读只点**同源**（location.origin 前缀）链接，防跳出监测对象；导航后动作状态经 NavigationCompleted 自然衔接（延迟提取照常触发）。""",
     """### 2.2 任务执行器（TaskScrollTick）

原「拟人化浏览引擎」（BrowseTick 加权随机状态机、点读详情、鼠标游移）已于 v2.1 整体下线。
现在只有一处"让页面自己动起来"的入口：任务中心。

```
run_task / taskTick 到点
  → StartTask：打开平台首页（搜索方式先注入关键词）
  → SetTimer(ID_TASK_INJECT_TIMER, 6s) → TaskInjectStep → StartTaskBrowse
  → SetTimer(ID_TASK_SCROLL_TIMER, 1s) → TaskScrollTick
```

`TaskScrollTick` 规则（防御式，逐条都有守卫）：

| 项 | 实现 |
|---|---|
| 滚动 | `kTaskScrollJs`：`innerHeight + scrollY >= scrollHeight - 80` → `scrollTo(0)` 回顶；否则 `scrollBy(innerHeight*0.75, smooth)` |
| 提取 | 每 3 拍 `ExtractFromPage` 一次（滚动加载后的新内容） |
| 上限 | `kTaskMaxTicks = 300`（5 分钟）→ `TaskScrollStop("task: max ticks reached, stop")` |
| 失效保护 | 标签被关 / webview 失效 → `task: tab gone, stop` |
| 入库 | `StartTaskBrowse` 强制 `C.storePosts = true`（任务必须入库） |
| 忙判定 | 全局 `g_taskBusy`：任务执行中再次 run_task 被拒；调度器到点也先查该标志 |

> 已删除的旧符号：`StartBrowse/StopBrowse/BrowseTick/BrwKeyScroll/BrwMidDragScroll/BrwScrollPct/BrwScrollTo/BrwNav/BrwReport/BrwMouseWander/kLinkPickJs/FindChildRec`。"""),
    ("`panel_nav`(切页上报) / `open_platform` / `add_account` / `del_account` / `sync_chrome` / `create_task` / `del_task` / `toggle_task` / `run_task` / `search`(检索→可加预警) / `start_browse` / `stop_browse` / `browse_set`(拟人参数) / `clear_data` / `close_work`",
     "`panel_nav`(切页上报) / `open_platform` / `add_account` / `del_account` / `sync_chrome` / `create_task` / `del_task` / `toggle_task` / `run_task` / `search`(检索→可加预警) / `clear_data` / `close_work`"),
])

edit('docs/04-数据与存储.md', [
    ("""| browse_anthropo | 拟人模式 0/1 | 1 |
| browse_speed | 节奏 0从容/1标准/2敏捷 | 1 |
| browse_click | 点读详情 0/1 | 1 |
| browse_mouse | 鼠标游移 0/1 | 1 |
| browse_maxmin | 单次时长上限（分钟） | 5 |
| browse_readsec | 停读基准秒 | 4 |
""",
     """| browse_store | 采集内容是否入库 0/1（旧键名沿用；任务执行时强制 1） | 1 |
"""),
    ("面板改拟人设置 → `SaveBrowseToIni`；启动 PANEL_READY → `LoadBrowseFromIni` 恢复。ini 与面板 localStorage 各持一份（面板刷新时以 C++ 下发 state.bp 为准回显）。",
     "入库开关在启动 PANEL_READY 时由 `LoadBrowseFromIni` 恢复（旧版本遗留的 `browse_anthropo/speed/click/mouse/maxmin/readsec` 键会被忽略）；任务执行期间由 `StartTaskBrowse` 强制置真。"),
    ("- 拟人浏览点读**仅站内同源链接**，不外跳",
     "- 采集任务只在**自己打开的标签**内下滑，不点击页面元素、不跳转站外"),
])

print('done')
