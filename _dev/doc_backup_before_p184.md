# MediaEyeBrowser 研发交接文档（2026-11-06 版）

> 本文档是**给下一次对话直接接手用**的研发基线：项目现状、代码地图、最近改动、踩坑与待办。
> 阅读顺序建议：1 概览 → 2 构建 → 3 代码地图 → 6 功能现状 → 10 坑 → 12 待办 → 13 开工清单。

---

## 1. 项目概览

| 项 | 值 |
|---|---|
| 项目 | MediaEyeBrowser（品牌名「舆情AI · 安全浏览器」） |
| 目录 | `D:\AIbrower\MediaEyeBrowser`（非 git 仓库，靠 `_dev/` 补丁脚本演进） |
| 技术栈 | C++ / Win32 自绘 Chrome 风格外壳 + WebView2（页面与工作台）+ SQLite |
| 规模 | `main.cpp` 8535 行、`core.cpp` 1848 行、`core.h` 276 行、`panel/panel.html` 2217 行 |
| 运行态 | 单进程 `MediaEyeBrowser.exe` + 子进程 WebView2（msedgewebview2）+ 第三方插件子进程（Python） |
| 数据 | `mediaeye.db`（SQLite WAL）、`mediaeye.ini`（配置）、`icons/`（favicon）、`mobile_debug.log`（诊断日志） |
| 显示环境 | 物理 3840×2400，DPI 240（250%）；`g_dpi=240`，`D(v)=MulDiv(v,g_dpi,96)` |

**产品定位**：面向舆情监测的"浏览器 + 工作台"，一侧浏览目标站点，一侧做采集、预警、研判、账号与信息流管理。

---

## 2. 构建与运行

```bash
# 1) 先杀掉占用 exe 的进程（否则 LNK1104 无法打开 exe）
powershell -NoProfile -Command "Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force"

# 2) 编译（git-bash 下必须带 MSYS2_ARG_CONV_EXCL，避免路径被转换）
cd /d/AIbrower/MediaEyeBrowser
MSYS2_ARG_CONV_EXCL='*' cmd /c build.bat > _dev/build_out.txt 2>&1

# 3) 看结果（错误按 GBK 解码）
python -c "import re;t=open('_dev/build_out.txt','rb').read().decode('gbk','replace');print([l for l in t.splitlines() if re.search(r'error [A-Z]+\d+|LNK\d+',l)] or 'OK')"

# 4) 启动
./MediaEyeBrowser.exe &
```

**改面板必做**：`panel/panel.html` 改动后必须 bump `main.cpp` 里的缓存键
`panel/panel.html?v=YYYYMMDDx`（当前 `?v=20261110e`），否则 WebView2 走缓存看不到新界面。

---

## 3. 代码地图

### 3.1 关键文件

| 文件 | 职责 |
|---|---|
| `main.cpp` | 窗口与自绘（标签栏/工具栏/收藏栏/右栏）、WebView2 管理、面板消息总线、采集管线、插件启动、全文累积入口 |
| `core.h / core.cpp` | SQLite 封装、表结构、业务实体（Post/Alert/Bookmark/Plan/Account…）、`addPost/appendContent`、方案与账号 API |
| `panel/panel.html` | 工作台单页应用（原生 JS，无框架）：12 个栏目页 + 弹层 + 主题 |
| `app.rc / app.manifest / app.ico` | 资源、PerMonitorV2 清单、图标（图标由 `_dev/make_icon.py` 生成，勿手改） |
| `_dev/` | 锚点断言式补丁脚本（`pN_xxx.py`）与探针脚本（`_probe_*.py`） |
| `tests/factory/` | 出厂用例 S/F/C 三维（静态/功能/完整性）+ `reports/`、`shots/` |
| `tools/MouseDash/` | 第三方插件「AI键鼠小助手」（Python 3.11 venv + PyQt5 + qfluentwidgets） |

### 3.2 主窗口与坐标（设计像素）

- 窗口类 `MediaEyeBrowserClass`，标题「安全浏览器」
- 布局：标签栏 0–30、工具栏 30–60、收藏栏 61–89、内容区顶 90
- 地址胶囊：`x=152, y=32, w=rc.right-132-152, h=26`，输入框 `Edit` 内缩 8px、宽度 `pillW-16`、按高度圆角裁剪（两端半圆）
- 右侧按钮（贴右定位，`SetLayout` 里 `MW()` 统一设置）：

| 控件 | ID | x（相对 rc.right） | 说明 |
|---|---|---|---|
| ★ 收藏 | `ID_BTN_ADDBM` 5111 附近 | -200（宽 34） | 收藏当前页 |
| 🖱 自动鼠标 | `ID_BTN_REC` **5114** | -160（宽 30） | 点击：写敏感词到剪贴板 → 启动 AI键鼠小助手 |
| 💾 保存网页 | `ID_BTN_SAVEPAGE` 5111 | -124 | MHTML |
| 📷 截图 | `ID_BTN_CAPTURE` 5110 | -84 | |
| 📥 下载 | `ID_BTN_DOWNLOAD` 5112 | -44 | |
| 标签 | 3000+i / 关闭 4000+i / 新建 `ID_TAB_NEW` 4100 | | |
| 地址栏 Edit | `ID_ADDR_EDIT` 2010 | | |

> 自绘按钮靠 `WM_DRAWITEM` + `ChromeDrawItem`。鼠标图标单独在 `WndProc` 的 `WM_DRAWITEM` 分支里画（`RbDrawIcon`），**背景色每次绘制时从工具栏空白处实时取样**，避免出现灰色方块。

### 3.3 面板（工作台）结构

- 单页多栏目（10 个）：`data-p` = `work / alerts / stream / accounts / tasks / analysis / monitor / bookmarks / history / settings`
- 侧栏导航 `.nav[data-p=...]`；`switchPage(name)` 切换；`TITLES` 维护页面标题
- 与 C++ 通信：面板 `chrome.webview.postMessage(JSON.stringify({cmd, params}))`；C++ `SendPanel("目标页", JsonObj)` 推送；`PushState()` 全量状态
- **`browse`（自动浏览）与 `plans`（浏览方案）两个栏目已于 v2.1 物理删除**（DOM、JS、CSS、命令分支一并移除）

---

## 4. 数据层

### 4.1 表

| 表 | 说明 |
|---|---|
| `posts` | 采集正文：`id, platform, title, author, url, content, sentiment, category, time, hash UNIQUE`；**`content` 即全文字段** |
| `alerts` | 预警：`id, platform, title, author, sentiment, note, time, url, severity, content`（`content` 为 2026-11 新增，启动自动 `ALTER`） |
| `accounts` | 账号池：`cookie`、`status`、`cookie_exp`、`cookie_days`（Fernet 加密 Cookie） |
| `tasks` | 定时采集任务 |
| `bookmarks` | 收藏（`plan_id` 列留在旧库中但代码不再读写，`AppCore` 已不映射该字段） |
| ~~`browse_plans`~~ | 已删除（v2.1 启动时 `DROP TABLE IF EXISTS`） |
| ~~`action_plans`~~ | 已删除（v2.1 启动时 `DROP TABLE IF EXISTS`） |
| `keywords` | 过滤词/敏感词（`type=filter/sensitive`） |
| `history` / `judge_log` | 浏览历史 / AI 研判留痕 |

### 4.2 ini 键（`mediaeye.ini`）

```
theme=            主题序号（20 套）
default_tab=      新建标签默认页
stream_enabled=   信息流开关（1/0）★影响全文聚合
stream_aifilter=  AI 过滤（1/0）
ai_judge=         AI 研判（1/0）
llm_base/llm_model/llm_key/llm_prompt/llm_filter_prompt  大模型配置（llm_key 禁止外泄）
ua_profile=       浏览器伪装预设（0 还原 / 1 Chrome / 2 Yandex / 3 IE11 / 4 安卓 / 5 鸿蒙 / 6 iPhone）
sens_words=       敏感词，`a|b|c` 分隔 ★
sens_idx=         敏感词轮换游标 ★
browse_store=     采集内容是否入库（1/0；旧键沿用；任务执行时强制置 1）
```

---

## 5. 核心链路

### 5.1 页面加载 → 采集

```
导航完成 (NavigateCompleted)
 ├─ w->ExecuteScript(kScrollWatchJs)        滚动埋点（page_scroll）
 ├─ RbInjectContentWatch(w)                 内容采集器（content_snap / content_inc）★
 └─ （伪装为移动端时）Emulation.setDeviceMetricsOverride(480,高,dpr2,mobile,touch)

页面 JS  → chrome.webview.postMessage({cmd:'content_snap'|'content_inc', title, url, links, items[]})
        → WndProc WebMessageReceived 分支
        → RbOnEvents / RbOnContent(Json)
```

### 5.2 全文累积（2026-11 语义）

- 页面 JS：`MutationObserver(childList+subtree+characterData)` + `scroll` + `click` 节流 700–900ms 抓可见文本块，`hash` 去重
- C++ `RbOnContent`：
  1. `RbUnesc()` 还原 WebView2 转义（**必须**，否则字段带 `\"`）
  2. 取消息里的 `title`（页面标题）与 `url`
  3. 逐块 `C.appendContent(plat, pageTitle, url, block)`
- `AppCore::appendContent`：
  - 首次：`addPost(..., content = "标题：<t>\n链接：<u>\n\n" + block)`
  - 后续：同 `title+url` 记录内追加，块级去重（`content.find(block)`），上限 400k（超出保留末 300k）
- **信息流开关为开时，页面内链接抽取不再逐条 `addPost`**（只用于敏感词命中与 AI 研判），保证"一页一条记录"

### 5.3 敏感词 → 剪贴板

```
点击工具栏鼠标图标 (ID_BTN_REC)
 → RbCopySensWord()   轮换取 sens_words[sens_idx]，写 CF_UNICODETEXT，游标写回 ini
 → RbLaunchHelper()   若无窗口则 CreateProcessW 启动插件；有则置顶定位
```

面板侧：系统设置 → 敏感词管理 `#sensWords`（一行一词）+ `#btnSensSave` → `sens_save` 命令 → `IniSetLine("sens_words", "a|b|c")` → `RbLoadSensWords()`。

### 5.4 全文查看

- 面板「实时信息」行按钮 `📄 全文` → `showFull('post', id)`；「预警信息」操作列 `全文` → `showFull('alert', id)`
- `call('post_full', {id, aid})` → C++：`postContentById(id)`，旧预警则按 `alert.url` 回溯 `postContentByUrl`
- 面板弹层 `#fullModal`（白底圆角、可复制、点遮罩关闭）

---

## 6. 功能现状（截至 2026-11-06）

### 6.1 已完成

| 模块 | 状态 |
|---|---|
| Chrome 风格外壳 | 标签（宽度固化、多标签从最早开始压缩）、收藏栏、右栏折叠、20 套主题 |
| 地址栏 | 胶囊半圆（父窗绘制 + Edit 圆角裁剪） |
| 浏览器伪装 | UA + 设备模拟（移动端 480 宽/dpr2/触摸） |
| 采集与信息流 | 抽取、入库去重、AI 过滤/研判、预警、托盘气泡 |
| **全文累积** | 一页一条记录，标题+链接入正文，评论滚动增量追加 |
| 敏感词 | 系统设置维护，点击鼠标图标自动入剪贴板并轮换 |
| 账号中心 | 隐形标签巡检、登录态、Cookie 有效期着色 |
| **AI键鼠小助手** | 第三方插件，工具栏入口，亮色大字号，品牌化 |
| 任务执行器 | `TaskScrollTick` 下滑采集（1s/拍 + 每 3 拍提取；300 拍上限）；原自动浏览引擎 v2.1 已整体删除 |

### 6.2 面板栏目（可见）

平台首页 / 预警信息 / 实时信息 / 账号中心 / 任务中心 / 智能分析 / 监控设置 / 我的收藏 / 浏览历史 / 系统设置（共 10 个）。
（`浏览方案`、`自动浏览` 已于 v2.1 物理删除）

---

## 7. AI键鼠小助手（MouseDash）集成

| 项 | 值 |
|---|---|
| 来源 | `git clone https://github.com/dwgx/MouseDash`（MIT） |
| 路径 | `D:\AIbrower\MediaEyeBrowser\tools\MouseDash` |
| 运行时 | `.venv`（uv 安装的 Python 3.11）+ PyQt5 / PyQt-Fluent-Widgets / pynput / psutil / winotify / pywin32 |
| 启动 | `CreateProcessW(pythonw.exe, main.py, cwd=tools/MouseDash, CREATE_NO_WINDOW)` |
| 窗口 | 标题 **AI键鼠小助手**，类 `Qt5152QWindowIcon`；`HWND_TOPMOST` 浮在浏览器上 |
| 教程 | `tools/MouseDash/docs/tutorial.html`（**本地文件**，`QTextBrowser.setHtml` 读取） |
| 宏目录 | `tools/MouseDash/macros/*.json`（界面里已统一称"脚本"） |

### 7.1 对上游的改造（重要，重装源码会丢）

1. **热键后端替换**：`keyboard.GlobalHotKeys` 在 Qt 线程内必崩（`access violation`）→ 改 Win32 `RegisterHotKey` + `QTimer(80ms)` 轮询 `WM_HOTKEY`（`update_hotkeys / _poll_hotkey`）
2. **主题强制亮色**：`setTheme(Theme.LIGHT)`（含把配置里的 `AUTO/DARK` 全替换），`config/config.json` 的 `theme=light`
3. **字号翻倍**：全局 22px，`SubtitleLabel` 26px、`TitleLabel` 30px、按钮 `min-height:48px`、表格/表头 20px
4. **窗口尺寸**：`_force_size()` → `setMinimumSize(900,660)` + `resize(980,720)`（250% DPI 下 Qt 会缩水，靠最小尺寸兜底）
5. **品牌**：标题改 AI键鼠小助手；关于页写「版权所有：舆情信息部 / 开发：项目组（吴）/ 2026 年 11 月」；移除作者行、GitHub 链接、QQ 头像请求
6. **术语**：宏→脚本、播放→运行（播放宏→运行脚本、播放控制→运行控制、播放次数→运行次数…）
7. **教程本地化**：不再用内嵌 HTML/外链，读 `docs/tutorial.html`
8. **字号 ×3**：`main.py` 顶部集中定义 `UI_FONT_PX=34 / UI_FONT_SUB_PX=40 / UI_FONT_TITLE_PX=46 / UI_BTN_MIN_H=74 / UI_INPUT_MIN_H=68`，`_apply_brand_style()` 全套 QSS 由这些常量生成（此前该函数被 `pass` 停用，字号实际是 Qt 默认值 → 用户反馈「字太小」的根因）。改字号只改常量，不要改 QSS 里的字面量。
9. **运行期浮窗**：点「运行脚本」后主窗 `hide()`，只留一个无边框 + `WindowStaysOnTopHint` 的红色「■ 停止运行」按钮（可拖动；拖动不误触点击；Alt+F4 = 停止），点击 → `stop_playback()` → 收起浮窗 + `showNormal()` 恢复主窗；`on_playback_finished/interrupted/error` 三条出口同样会恢复主窗。浮窗尺寸按 `QFontMetrics` 实测文字宽度定，别用 `adjustSize()`（QSS 字号未 polish 时会按默认小字号算，34px 下会裁字）。
10. **开窗居中**：`_force_size()` 用 `screen().availableGeometry()` 计算居中坐标（原代码锁定 `(200,120)` 且日志行引用了未定义变量 `w/h/ratio`，异常被吞）。
11. **主页信息架构**：运行控制 → 录制控制 → 管理脚本 → 状态；主页放进 `QScrollArea`（作为小屏兜底），默认尺寸下**不出现滚动条**（布局收紧到一屏内）；录制四个按钮拆两行，避免顶出卡片。
12. **尺寸体系（一处改全局）**：`UI_FONT_PX=34 / UI_FONT_SMALL_PX=29 / UI_FONT_SUB_PX=38 / UI_BTN_MIN_H=68 / UI_INPUT_MIN_H=62 / UI_ROW_H=54 / UI_GAP=10 / UI_WIN=1360×1100`；`_force_size()` 取「基准尺寸」与「屏幕可用区-80」的较小值再居中，换机不用改代码。
13. **表格自适应**：`style_table()` 统一（无网格/斑马纹/整行选中/隐藏行号/行高 54/表头高 0.94×行高）；页面布局去掉 `Qt.AlignTop` 与尾部 `addStretch()`，改用 `layout.addWidget(card, 1)` + `card_layout.addWidget(table, 1)` 让表格吃掉剩余高度；列宽 `Stretch / ResizeToContents / Fixed` 分配，不再写死 300/100/100（原来表格只有几百像素高、右侧大片空白）。
14. **可用性细节**：脚本管理行内「操作」按钮 132×44（`#RowBtn`），双击整行 → 载入编辑器；编辑器顶部实时显示事件数、空表给引导文案；设置页改 `QGridLayout`（标签列 300px、控件列 ≤460px、分隔线分组），不再出现「标签宽窄不一、控件左右乱跳」。

---

### 7.2.3 工作台（面板）打不开的自愈（2026-11-10 追加）

**现象**：点顶部「工作台」没反应，或切过去只有一片空白。

**根因**：面板是独立的 WebView2 控制器（`g_panelWebview`）。控制器创建失败、或渲染进程崩溃后，
`SetConsoleMode` 只改标志位 + 重排布局，于是"点了没反应"；面板死了也没有人会去重建它。

**修法（三层）**：
1. `InitPanel()` 幂等（`g_panelInited` / `g_panelWebview` 双判），可反复调用；面板 URL 统一走 `PanelUrl()`。
2. 进控制台模式时：`!g_panelWebview` → `PanelHeal("no panel webview on console mode")` 立即重建；
   已存在但 20s 没 pong → `PanelHeal` 重载面板页。
3. 看门狗 `ID_PANEL_WD_TIMER`（6s）：控制台模式下向面板发 `ping`，面板回 `pong` 刷新 `g_panelPongAt`；
   `ExecuteScript` 连续 2 次失败或 20s 无 pong → Navigate 面板页（必要时重建）。日志前缀 `panel-heal:`。
4. 面板侧 `panel_heal` 命令可手动触发一次自愈（排查用）。

## 8. 测试

```bash
cd tests/factory
python run.py S          # 静态用例（源码断言）
python run.py C          # 完整性（跨文件一致性）
python run.py F F27      # 功能（需要起应用的用例）
```

- 维度：S（静态）≈13 条、C（完整性）≈11 条、F（功能）≈27 条，报告落 `tests/reports/`，截图落 `tests/shots/`
- 面板 JS 校验（必做）：

```bash
python - <<'EOF'
import re,subprocess,glob,os
s=open('panel/panel.html',encoding='utf-8').read()
for i,b in enumerate(re.findall(r'<script>(.*?)</script>', s, re.S)):
    open('_dev/chk/%d.js'%i,'w',encoding='utf-8').write(b)
for f in glob.glob('_dev/chk/*.js'):
    print(f, subprocess.run(['node','--check',f],capture_output=True,text=True).returncode)
EOF
```

---

## 9. 开发工作法（必须遵守）

1. **不手改大文件**：在 `_dev/` 写锚点补丁脚本 `pN_xxx.py`，每条替换 `assert s.count(old)==1` 后替换
2. **每步落盘**：多次替换的脚本，每处替换后立即 `write`，否则中途 assert 失败会丢全部改动
3. **汉字/反引号/反斜杠**：不要放进 `python -c "..."` 或 shell heredoc（会被 bash/MSYS 吃掉）→ 写成 `.py` 文件再执行
4. `panel.html` 改动 → bump `?v=` 缓存键
5. 编译前必杀旧进程（LNK1104）
6. 自检清单：空指针、重复入库、日志完整性、DPI 混用、SQL 索引命中

---

## 10. 踩坑清单（血泪，务必先看）

| 坑 | 现象 | 解法 |
|---|---|---|
| WebView2 消息转义 | 收到的是 `"{\"cmd\":\"x\"}"`，字段带 `\"`，JSON 匹配全失败 | `RbUnesc()` 先还原（处理 `\" \\ \/ \n \uXXXX`） |
| 静态变量跨函数使用 | `g_rbSteps` 定义在文件后部，前面用不了 | 早期声明（全局变量/函数原型放在 `#define` 区） |
| `continue` 出现在 lambda | `error C2044` | 用 `return;` |
| exe 被占用 | `LNK1104 无法打开文件` | `Get-Process MediaEyeBrowser \| Stop-Process -Force`，等 2–3s |
| 中文 `'\n'` 写坏 | `error C2001 常量中有换行符` | 用 `chr(92)`/`chr(34)` 或 `(wchar_t)92` 构造，避免反斜杠 |
| 面板缓存 | 改了 HTML 界面不变 | bump `?v=` |
| 截图坐标 | 截到空白/错位 | Python 进程不 DPI-aware → `user32.SetProcessDPIAware()`；否则 rect 是逻辑值而 Grab 是物理像素 |
| 窗口被遮挡 | 截到别的窗口 | `SetWindowPos(HWND_TOPMOST)` + `SetForegroundWindow` 后再抓 |
| `taskkill /FI` 过滤串 | 把自己的 shell 也杀了（退出码 -1） | 用 `taskkill /FI "WINDOWTITLE eq <标题>"`，避免按 CommandLine 过滤 |
| pynput GlobalHotKeys | 插件启动即 access violation（窗口都不出） | 换 Win32 `RegisterHotKey` + `PeekMessage` 轮询 |
| Qt 在 250% DPI | 窗口只有 1/2.5 大小，或大到控件被拉散 | `setMinimumSize` + `resize` 实测校准，不要盲目乘 DPI |
| 控制台/浏览模式 | 工作台模式下 CDP 输入不生效、地址栏不可见 | 播放/注入前先 `SetConsoleMode(false)` |
| 面板探针污染布局 | headless 注入 div 挤坏 flex | 用 `document.title` 回传结果，别往 body 插节点 |
| 工具栏自绘图标「灰块」 | 鼠标图标按钮底下一块与相邻按钮不同的灰底 | **不要用 `GetPixel` 屏幕取样做透明底**：取样点会落在相邻按钮/地址胶囊上。改为走 `ChromeDrawItem` 兜底分支（与 ★💾📷📥 完全同一条代码路径、同一底色） |
| 地址胶囊灰底从按钮缝隙漏出 | ★ 与鼠标按钮之间 6px 缝隙里露出胶囊灰边 | 胶囊右端必须停在工具栏图标按钮左侧：`pillW` 由 `right-132` 改为 `right-204`（绘制与 Edit 宽度两处同步改），否则按钮白色铺底盖不住胶囊尾 |
| 插件窗口「先右上角再居中」 | 点图标后窗口先出现在别处，再跳到屏幕中间 | 宿主 `RbLaunchHelper` 不要 `SWP_SHOWWINDOW` 抢显示、也不按图标坐标摆位（只 `HWND_TOPMOST|SWP_NOMOVE|SWP_NOSIZE`）；插件自己在 `show()` **之前** `setGeometry(居中)`，首帧即终态 |

---

## 11. 日志与排障

- 统一日志文件：`mobile_debug.log`（`MobileDebug()` / `XTrace()` 输出）
- 关键可观测点：
  - `rb-rec: start on <url>` 录制器注入目标
  - `content-snap: <url>` 全文快照
  - `sens: copied <word>` 剪贴板写入
  - `helper: launched|shown` 插件启动
  - `extract-store: storePosts=… plan=…` 入库闸门
  - `spoof: mobile view 480x…` 伪装生效

---

## 12. 待办与已知问题（下次接手优先看）

**P0**（1、2 已于 2026-11-06 v2.1 完成 ✅）
1. ~~自动浏览死代码清理~~ ✅ 已删 `StartBrowse/StopBrowse/BrowseTick/Brw*/浏览方案引擎/Rb 录制回放/RbShowBox` 等约 1000 行；采集任务改由 `TaskScrollTick` 驱动。
2. ~~面板 `browse` / `plans` 页面 + JS 绑定~~ ✅ 页面、CSS、`bindBr`、`plan_*` 命令、录制方案 UI 与 `action_*/rec_*` 命令分支全部删除。
3. **评论区全文抓取需真机验证**：抖音/快手/头条滚动加载的评论是否持续进入 `content`。若漏抓，按平台补 DOM 选择器（`kContentWatchJs` 里 `grab()` 的 `nodes` 选择器可按 host 分支）。

**P1**
4. 预警的「全文」目前靠 `alert.url` 回溯 `posts`；若该页没被采集过则空白 → 可在预警入库时把当时正文写入 `alerts.content`。
5. 插件窗口在 250% DPI 下的尺寸/导航折叠仍不完美（导航只剩图标）；`GWL_HWNDPARENT` 会被 Qt 复位，靠 TOPMOST 生效。
6. ~~`action_plans` 表与 `action_play/action_save` 等命令~~ ✅ 已删除：表随启动迁移 `DROP`，命令分支一并摘除（F27 用例守护"命令静默无效"）。

**P2**
7. ~~出厂用例未跑全量~~ ✅ 2026-11-06 已跑全量（S/C/F/P），S16/F26/F27/C11 已按下线后的语义改写；报告见 `tests/factory/reports/`。
8. 敏感词首次写入的是占位词（示例敏感词1/2/3），交付前应清空或替换。
9. ~~`docs/01–05` 描述旧自动浏览方案~~ ✅ 已对齐（各文件相关段落改为任务采集语义）。

---

## 13. 新对话开工清单

```text
1) 读本文件（docs/06-研发交接-20261106.md）
2) cd /d/AIbrower/MediaEyeBrowser && git status   （非 git 仓库，可跳过）
3) 杀进程 → 编译 → 起应用，确认基线可运行
4) 看 mobile_debug.log 尾部，确认采集/插件链路正常
5) 明确本次需求 → 写 _dev/pNN_xxx.py 补丁 → 编译 → 截图/日志验证
6) 改面板记得 bump ?v=；改完跑 node --check + tests/factory
```

**必须记住的三条铁律**

1. 大文件只走锚点补丁脚本，不手动改。
2. 任何 UI 改动都要**截图验证**（DPI-aware + TOPMOST），不能只看编译通过。
3. 涉及采集语义的改动（全文/去重/过滤），必须给出一条可复现的**端到端验证路径**再宣布完成。

---

_文档版本：2026-11-06 v2.1 · 维护：项目组（吴）· 适用代码基线 `panel ?v=20261110e`_

## 7.2 自动刷屏（自动键鼠）· 2026-11-10

- **入口**：工作台 · 自动键鼠 栏目；右栏「开始刷屏 / 停止刷屏」按钮（原「清空列表」移到右栏右键菜单）。
- **参数**（面板可改，写 mediaeye.ini `as_interval/as_jitter/as_step/as_dur`）：
  间隔 0.5~120s（基准）、抖动 0~90%（每次 ±，防机械节奏）、单次滚动 100~4000px、时长 0~1440min（0=不限）。
- **引擎**：`AutoScrollStart/Stop/Tick/ScheduleNext`，单一 `ID_AUTOSCROLL_TIMER`（500ms tick，按到期时间调度）；
  每次滚动距离与间隔都随机，并按概率插入"阅读停顿"（1.6~2.6 倍间隔）。
- **滚动实现**（`AutoScrollJs`）：先 `window.scrollBy`，未滚动则扫描最外层可滚动容器（SPA 信息流），
  再兜底合成 `wheel` 事件；返回实际滚动像素（>0 成功 / -1 到底 / -2 异常），日志 `autoscroll: scroll #N ret=`。
- **健壮性**：时长到点自动停；目标标签关闭/隐藏自动停；停止必 `KillTimer`；状态 1s 节流推面板；
  异常写入 `mobile_debug.log`；实测 72 分钟级别连续运行内存平稳（56MB→56MB）。
- **鼠标大师脚本管理**（`Md*`）：列目录 `tools/MouseDash/macros/*.json`，支持新建/编辑/重命名/删除；
  入参严格校验（禁 `..`/路径分隔符/非法字符，≤64 字符，≤4MB，自动补 `.json`）。
- **测试守卫**：S18（引擎/定时器唯一性/滚动脚本 node 语法校验/脚本管理安全），C2 覆盖 11 个栏目无 JS 报错。

### 7.2.1 滚动实现与采集联动（2026-11-10 修订）

- **滚动改用 CDP 真滚轮**：`Input.dispatchMouseEvent{type:mouseWheel, deltaY:step}`。JS 版 `window.scrollBy` 在抖音「精选/推荐」这类虚拟列表里滚的是内部容器，页面看不出变化（现象：日志报 `ret=700+` 但画面不动）。CDP 由浏览器自己决定滚哪个容器，等价人手滚轮，后台也生效；日志 `autoscroll: wheel #N hr=0`。
- **自愈兜底**：每拍探测「最大 scrollTop」，连续两拍未变 → 用 JS 找可滚容器补滚一次（`autoscroll: js-fallback scroll`）。
- **采集触发双保险（关键）**：CDP 滚的是内部容器，`window` 上的 `scroll` 监听收不到，虚拟列表又不改 DOM → 页面在滚却一条不采。采集脚本现在同时挂 `document.addEventListener('scroll', …, {capture:true})`（捕获阶段能收到任意元素滚动）+ 1.5s 轮询比较最大 scrollTop，变化即触发抓取。
- **从工作台点开始刷屏会自动切回浏览模式**（面板全屏时网页层隐藏，否则用户会以为"开了没反应"）。
- **跟随当前标签**：切换标签后自动改刷新标签（`autoscroll: retarget -> tab N`），面板状态行显示「正在刷：<标签页标题>」。
- **右栏标题行控件宽度自适应**：`启用 / AI过滤 / 开始刷屏` 按绘制字体实测（`MeasPhys` + `UnD`），复选框 = 29 + 文字 + 6、按钮 = 文字 + 18（设计像素），文案在「开始/停止刷屏」间切换后自动重排。
- 实测（240% DPI）：从工作台点开始刷屏 → 自动回浏览模式，12s 内容区像素变化 60.5%（真滚）；30s 新增 96 条记录，96/96 带 `/video/<id>` 直达链接与正文/评论。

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

**面板→主程序消息桥（重要）**：必须用 `Json::parse` 正规反转义。旧实现手写「去外层引号 + 只反转义 `\"`」，会把 content 里的转义序列吃掉，导致**任何从面板保存的脚本被截成 `[{` 三个字节**。S18 用例已加守卫。

**MouseDash 播放器同步增强**：`move` 带 `dur` 走平滑轨迹、`click/dblclick/rclick` 先移再按次数点击、`key` 单键、`text` 走剪贴板 Ctrl+V（中文/emoji 可输入，输完还原剪贴板）、`wait` 纯延时；旧录制事件 100% 兼容。

**进阶动作（2026-11-10 追加）**：
```
{"type":"repeat_begin","count":3,"time":0}   // 循环 N 次开始（与 repeat_end 配对，可嵌套）
{"type":"repeat_end","time":0}
{"type":"cond","js":"document.querySelector('.x')!==null","skip":2,"time":0}  // JS 为假 → 跳过后续 2 步
{"type":"pixcmp","x":..,"y":..,"w":..,"h":..,"tol":2,"skip":1,"time":0}      // 区域截图比对
```
- `pixcmp` 用 GDI 抓屏（屏幕坐标，含窗口外区域亦可），基准图存 `tools/MouseDash/macros/_ref/<key>.raw`；
  首次运行自动建基准按「匹配」处理，之后逐像素比对（三通道合计差 >72 记不同像素），差异比例 > tol% 判不匹配 → 跳过后续 `skip` 步。
- `cond` 走页面 `ExecuteScript` 取表达式结果，`false/0/null/undefined/""` 视为不成立。
- 面板「次数/跳过」列：`循环开始` 填次数，`条件判断`/`截图比对` 填不满足时要跳过的步数。

**平台首页采集概览**：`BuildState` 推的是扁平字段（total/today/neg/platforms…），面板 `refreshAll` 只读 `P.stats` 导致长期显示 0；
现改为两种形状都兼容，并新增 `refresh_state` 命令 + 面板每 5 秒自动同步（`ovTick`）、「🔄 立即刷新」按钮与情感分布（正面/中性/负面）。
