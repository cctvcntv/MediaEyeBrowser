# 03 开发者指南

面向维护与扩展本项目的开发者。先读 [01-项目总览与架构](01-项目总览与架构.md)。

> 代码地图行号为初版参考，后续多轮功能（AI/词库规则/推送）插入后已漂移 —— 定位以 `// ---- xxx ----` 分节注释与符号搜索为准。

## 1. 代码地图（main.cpp 节区）

| 行区（约） | 节区 | 关键符号 |
|---|---|---|
| 40–230 | 全局：句柄/标志/字体 | g_hwnd、g_consoleMode、g_rightShown、GetFontAddr/Tool/Bar |
| 240–335 | 消息桥状态 | SendPanel / BuildState / PushState |
| 338–465 | **采集引擎** | kExtractJs、kScrollJs、ExtractFromPage、OnExtractResult、IsAdLink |
| ~~469–671~~ | ~~拟人化浏览引擎~~（v2.1 已删除） | 采集任务改由任务执行器承担（见 §2.2） |
| 680–915 | 标签管理 | CreateTab、CloseTab、RefreshTabBar、SetConsoleMode |
| 917–1010 | 主题系统 | ThemePal、kThemes[6]、ApplyTheme、theme 持久化 |
| 900–1000 | ini 读写 | ReadIniInt / LoadBrowseFromIni（仅入库开关）/ IniGetLine / IniSetLine |
| 1090–1340 | 自绘 | DrawChromeTab、DrawX、ChromeDrawItem、DrawBookmark、DrawIconBtns |
| 1340–1500 | 布局/收藏栏 | SetLayout（弹性布局核心）、RefreshBookmarkBar |
| 1500–1700 | 右栏 | RightHostProc、RefreshStreamList、RefreshAlertList、PlatZh |
| 1700–1900 | 面板消息处理 | HandlePanelMessage（28 个命令分支） |
| 1900–2100 | CDP 工具 | RunCdp、CapturePage、SavePage、Base64Decode、GetSaveFileName |
| 2100–2300 | 窗口/右键菜单 | AddrEditProc、HoverBtnProc、EnableHover |
| 2300–2600 | 登录检测 | DetectLogin（CookieManager.GetCookies） |
| 2600–2910 | WndProc | 全部消息：WM_PAINT/SIZE/NOTIFY/TIMER/自定义 WM_APP_* |

## 2. 核心机制详解

### 2.1 情报流采集链路（核心功能）

```
NavigationCompleted（每个标签）
   └→ PostMessage(WM_APP_DELAY_EXTRACT) → SetTimer(ID_DELAY_TIMER, 2200ms)
         └→ ExtractFromPage(wv)：先注入 window.__ME_PLAT='<platform>'，再 ExecuteScript(kExtractJs)
              └→ 回调 OnExtractResult(JSON 数组)
                   └→ 逐条：
                       1) kwHitMem(文本,'filter') 或 IsAdLink(url/文本) → 丢弃（不入流）
                       2) 敏感词命中标记（kwHitMem sensitive）
                       3) C.addPost(...) 返回 true=真新增（title+url 去重 hash）
                       4) 真新增 & 敏感 → addAlert(…, url) 入预警库
                       5) PostMessage 刷右栏 + SendPanel 刷面板
```

**周期兜底**：`SetTimer(ID_EXTRACT_TIMER, 6000)` 每 6 秒对激活标签重提取一次 —— 覆盖"滚动加载出内容但监听丢失"的场景（SPA 软重载会杀滚动监听，故**不依赖页面事件**，用轮询）。提取幂等：addPost 去重 hash，重复提取不重复入库。

**kExtractJs 提取四类候选**：
1. `a[href]` 链接标题（回退取链内最长 div/span/p 文本 ≤60 字）
2. `img[alt]` 图片说明（链接指向 closest('a') 或当前页）
3. `[title]` 属性文本
4. **全平台深文本**：`div/span/p/h1-3` 文本节点 —— 自身 ≥4 字、复合节点自身文本 ≥15 字、≤300 字的正文段落全部收录（≥15 字复合节点不会漏长文）—— 这是"全部文字逐条不漏"的来源

**噪声过滤链（JS 内）**：BAD 词表 40+（登录/注册/下载/APP/广告/推广…）、`isTime` 时间正则、`isTop`（视口顶部 130px 导航区跳过）、`isFooter`（页面底 94% 以下）、长度 <3 跳过、seen 去重。C++ 侧再滤广告链接/过滤词。

> ⚠️ **JS 内禁止写 `//` 行注释**：kExtractJs 是 L"…" 行拼接，`//` 会把拼接后的整段 JS 后半部分注释掉（历史事故）。需要说明时用独立字符串行或干脆不加注释。

### 2.2 任务执行器（TaskScrollTick）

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

> 已删除的旧符号：`StartBrowse/StopBrowse/BrowseTick/BrwKeyScroll/BrwMidDragScroll/BrwScrollPct/BrwScrollTo/BrwNav/BrwReport/BrwMouseWander/kLinkPickJs/FindChildRec`。

### 2.3 主题系统（双持久化）

- C++ 侧 ThemePal 6 套色板为**唯一色源**：g_chromeBar/g_chromeActive/… 全部读取 g_theme
- 所有按钮 BS_OWNERDRAW → ChromeDrawItem 统一自绘（主题底 + ME_HOT 混染 9%、按下 16%）
- 持久化双写：mediaeye.ini `theme=N`（启动 PANEL_READY 恢复）+ 面板 localStorage（同 key）
- 面板换肤消息 theme_set → ApplyTheme → SaveThemeToIni；C++ 顶部栏/右栏与面板 CSS 变量同时切换

### 2.4 hover 机制

`EnableHover(hwnd)` 子类化目标按钮：TrackMouseEvent 进/出 → SetProp(ME_HOT) → InvalidateRect；自绘函数读 `GetPropW(h, ME_HOT)` 分级混染；WM_SETCURSOR 置手型。新按钮必须：创建后调 EnableHover，且**自绘兜底须自己读 ME_HOT**。

### 2.5 右栏宿主（RightHostProc）

右栏按钮的父窗口是宿主 STATIC（g_rightHost），OwnerDraw 后 **WM_DRAWITEM/WM_NOTIFY/WM_COMMAND 必须由 RightHostProc 转发**给主窗 —— 缺 WM_DRAWITEM 转发=按钮空白无字（历史 bug，勿删）。

### 2.6 登录自动检测（DetectLogin）

NavigationCompleted 触发：QI `ICoreWebView2_12` → `get_CookieManager` → `GetCookies(url)`（注意 **SDK 此接口方法名是 GetCookies，无 Async 后缀**，CookieManager_2 在本 SDK 不存在勿 QI）→ 有 cookie 即登录 → accounts 表写入，**同平台存在即跳过**（去重）。cookie 文件落在各平台独立 chrome_profile 目录，界面只显示手机号/昵称/状态。

### 2.7 CDP 保存/截图

统一通道 `RunCdp(wv, method, params, callback)` → `CallDevToolsProtocolMethod`。注意：
- `Page.captureScreenshot` 返回 **data:base64** → Base64Decode（strchr 查表法）→ PNG
- `Page.captureSnapshot(format=mhtml)` 返回**纯文本**（不是 base64）→ 直接写文件，需先做 JSON 反转义（\n \" \\ \uXXXX）否则中文乱码
- 两者均先 `GetSaveFileName` 弹系统另存为（用户选路径）再执行 CDP；取消=不执行不落盘

## 3. 控件 ID 速查表

| ID | 控件 | ID | 控件 |
|---|---|---|---|
| 2001–2006 | ◀ ▶ ⟳ ⏹（GO 已删，保留 case 供回车） | 5000+ | 收藏项（每项 idx） |
| 2010 | 地址栏 EDIT | 5090 | ⚡ 情报流开关（图标双态） |
| 3000+ | 标签按钮 / 4100 ＋新标签 | 5100 | 🖥 工作台 |
| 5110 | 📷 截图（工具栏右） | 5111 | 💾 保存（工具栏右） |
| ~~6001–6003~~ | 自动浏览按钮（v2.1 已下线） | 6091 | 右栏收缩开关 |
| 6092 | 预警区标题行（cap） |
| 6093 | 信息流标题行「AI过滤」勾选（g_aiFilter） |
| 6094 | 预警区「AI研判」勾选（g_aiJudge，**创建即存全局 g_alertJudge**） |
| 6101 / 6102 | 情报流 / 预警 ListView | 7001–7003 | 窗口按钮（无子窗口，父窗自绘命中） |

窗口按钮无子窗口：WM_PAINT 画在父窗口，WM_LBUTTONDOWN 按右上 138px 三段命中；**WM_SIZE 仅在 IsZoomed 翻转时全窗 InvalidateRect(TRUE)** 防残影。

## 4. 自定义消息与定时器

| 消息 | 用途 | 定时器 | 用途 |
|---|---|---|---|
| WM_APP+10 PANEL_READY | 面板加载完成→初始化 | 3003 | 标签加载动画 |
| WM_APP+11 SERVICE_READY | 浏览 WebView 就绪 | 3004 | 变焦后延迟重绘窗口钮 |
| WM_APP+12 STREAM_UPDATE | 刷新情报流列表 | 3005 ID_DELAY_TIMER | 导航完成 2.2s 延迟提取 |
| WM_APP+13 UAB | 延迟刷新地址栏 | 3006 ID_EXTRACT_TIMER | 每 6s 周期提取 |
| WM_APP+16 ALERT_UPDATE | 刷新预警列表 | 3007 ID_LAYOUT_TIMER | 缩放防抖 220ms→重建标签/收藏 |
| WM_APP+17 ICON_READY | favicon 下载完成 | 5013 | 任务下滑采集（1s/拍） |
| WM_APP+18 DELAY_EXTRACT | 延迟提取入口 | 5002 | 定时任务检查 |

## 5. 面板消息桥（panel.html ⇄ C++）

**C++ → 面板**：SendPanel(type, data) → 面板 `d.type` 分支：`init`/`refresh`/`posts`/`browse`/`kw`/`toast`/`ai_gate_state`（门卫状态条）/`ai_analysis`/`judge_log`（研判历史）/`ai_batch`（批量研判进度）/`daily_done`（每日摘要结果）/`bm_icons`/`bm_prefill`/`bm_edit`。
> ⚠ 载荷统一为 `{type, data:{...}}`：面板 handler 一律读 `d.data.xxx`（toast/browse/ai_gate_state 曾按扁平读 `d.msg/d.txt` 导致 toast 空白，已修）。

**面板 → C++**（call('cmd', params)，40 条）：
`panel_nav`(切页上报) / `open_platform` / `add_account` / `del_account` / `sync_chrome` / `create_task` / `del_task` / `toggle_task` / `run_task` / `search`(检索→可加预警) / `clear_data` / `close_work` / `bm_add|update|del|copy|open` / `alert_add|update|del` / `kw_list|add|del|update` / `theme_set` / `notify_set`（预警推送开关+最低等级）
`ai_judge`(单条) / `ai_judge_batch`(勾选批量) / `ai_analyze`(全量智能分析) / `daily_summary`(今日摘要) / `judge_log_list|del|clear`(研判历史) / `report_export`(Markdown 报告) / `llm_set` / `llm_test`

## 6. 扩展指南

**加一个平台**：① core.cpp `platformHomeUrl` 加 URL；② 提取特化：kExtractJs 用 `window.__ME_PLAT` 分支放宽规则（参考 douyin 短标题规则）；③ PlatZh() 中文名；④（可选）DetectLogin 登录判定键 cookie 名。
**加一个面板栏目**：panel.html 侧栏 `<div class="nav" data-p="xx">` + `<div class="body" id="p-xx">` + TITLES 条目；C++ 侧如需联动在 HandlePanelMessage 加 cmd。
**新功能按钮**：CreateWindow + EnableHover + WM_COMMAND case + 兜底自绘读 ME_HOT；若父是右栏宿主需确保 RightHostProc 转发 WM_DRAWITEM。
**改 kExtractJs 后必做**：用 node 校验 JS 合法性（先从 L"" 还原转义再 `node --check`）；改词库/过滤规则后跑回归（过滤词误伤 vs 广告漏放跷跷板）。
**消息桥新命令**：C++ HandlePanelMessage 加 `else if (cmd=="xx")`；面板 call('xx', params)。保持参数名风格（P("…") 字符串 / PN("…") 数字）。

## 6.5 AI/词库/推送扩展速查
- LLM kind：1 过滤 / 2 单条研判 / 3 智能分析 / 4 测试 / 5 入库门卫(ALERTGATE) / 6 批量研判 / 7 每日摘要；完成一律 `PostMessage(WM_APP_LLM_DONE)` 主线程分发（LlmTakeResult 一次取走）。
- 批量研判队列：g_batchQ ≤10 条/批 + 60s 看门狗；**失败不写回不落痕**（原值保留可重试）；落库走 updateAlertJudge + JudgeLogWrite。
- 研判留痕统一入口 `JudgeLogWrite(alertId, pl, ti, senti, sev, note)`（model=g_llmModel）；alertId=0 = 每日摘要。
- 敏感词规则字段在 Kw 结构：platform（''=全部）、sev(1-5)、enabled；采集命中把规则等级带入门卫（AiGateItem.kwSev），LLM 无返回时回退该等级。
- 预警推送：NotifyAlert(pl,ti,sev) 登记 → ID_TIP_TIMER 400ms 拍里 FlushAlertNotify 聚合发 NIF_INFO 气泡 + MessageBeep；阈值 g_notifyOn/g_notifyMin（ini alert_notify/alert_notify_min）。
- keywords 表已去 word UNIQUE（同词多平台）：加词判重键 = (word,type,platform)。

## 7. 已知限制与注意事项

- 提取是轮询制（6s）+事件辅助，页面有防爬/懒加载极端场景可能延迟 1 轮
- 抖音等短视频：标题依赖平台 DOM 结构，规则变动时需重新校准 BAD 词/位置过滤
- 深文本全站抓取会带来少量 UI 噪音，靠 isTop/isFooter/BAD 词压制；宁多勿漏是当前取向
- 面板 HTML 改后必须 bump 面板 URL `?v=20260903x` 版本号强制刷新（WebView 缓存）
- ExecuteScript 的 JS 字符串拼接禁止 `//` 注释（见 2.1 ⚠️）
