# 01 项目总览与架构

## 1. 项目定位

MediaEyeBrowser 是「MediaEye 全网媒体智能监测平台」的**桌面原生版**。与浏览器插件/网页服务不同，它本身就是一个完整的多标签浏览器（内核 WebView2 = Chromium Edge），并在此之上叠加媒体监测工作台能力：

- 情报流：把各平台（抖音/B站/小红书/微博/知乎…）网页中的**文字信息一条不漏**提取入库，去重、过滤广告、识别敏感信息
- 任务采集：任务中心到点自动打开平台（或按关键词搜索），逐屏下滑采集并实时入库
- 监测管理：账号矩阵、定时任务、预警信息、AI 研判（单条/批量/入库门卫/每日摘要/报告导出，研判全留痕）、词库治理（敏感词分平台/等级/启停）、预警托盘推送、网站收藏，全部在自带工作台面板完成

**设计红线（用户定稿）**：不依赖任何外部服务（不调用 3310 等 http 接口）；账号 Cookie 等凭据仅存本机、列表永不展示明文；所有代码中文 UI / 中文文档。

## 2. 技术架构

```
┌──────────────────────────────────────────────────────────┐
│  MediaEyeBrowser.exe（单进程主程序）                        │
│                                                            │
│  ┌───────────── 自绘 Chrome 化 UI（Win32 无边框窗口）─────┐ │
│  │  标签栏 y0-36   │  工具栏 y36-78（◀▶⟳⏹ 地址栏 💾📷）  │ │
│  │  收藏栏 y78-106（收藏项 ☆管理 │ ⚡情报流开关）          │ │
│  │  内容区 y106+  ┌──────────┬────────────────┐          │ │
│  │                │ 浏览标签  │ 右侧情报流栏     │          │ │
│  │                │ WebView2 │ (流+预警列表)    │          │ │
│  │                │          │  ┌────────────┐ │          │ │
│  │  工作台模式     │  面板    │  │⚡情报流     │ │          │ │
│  │  (全屏)        │ WebView2 │  │⚠预警信息    │ │          │ │
│  │                │ panel.html│  └────────────┘ │          │ │
│  └────────────────┴──────────┴──────────────────┘          │
│        ▲                                        ▲          │
│   PostWebMessageAsJson(消息桥)         CDP(截图/保存/调试)   │
│        │                                        │          │
│  AppCore（core.h/core.cpp）            WebView2 Runtime    │
│  SQLite 数据层 / 词库 / 去重 / 分析                      │
│        │                                                  │
│  mediaeye.db（单文件数据库）                              │
└──────────────────────────────────────────────────────────┘
```

### 2.1 关键设计

| 机制 | 方案 |
|---|---|
| 窗口体系 | WS_POPUP 无系统标题栏；父窗口 WM_PAINT 自绘窗口按钮（— □ ✕），鼠标命中右上角；WM_NCHITTEST 拖动/缩放/双击最大化 |
| 双模式 | `g_consoleMode`：工作台模式（面板 WebView2 全屏）/ 浏览模式（标签 WebView2 区 + 右侧情报流栏），二者共存切换 |
| AI 研判 | OpenAI 兼容 chat/completions（WinHTTP 异步线程 + PostMessage 回主线程）：AI 过滤 / 单条研判 / 批量研判（≤10 批）/ 入库门卫队列 / 每日摘要 / 智能分析，LLM kind 1-7 统一分发 |
| 任务执行器 | `TaskScrollTick`：每秒下滑一屏（到底自动回顶循环）+ 每 3 拍提取，单次上限 300 拍；执行期强制入库。原拟人化浏览/浏览方案/录制回放已下线 |
| 浏览器伪装 | UA 预设 0–6（还原/Chrome/Yandex/IE11/安卓/鸿蒙/iPhone）；移动预设额外下发 480×窗口高、dpr2、mobile=true 的设备模拟，使抖音等返回移动端布局 |
| 预警推送 | 新预警入库 → 托盘气泡（NOTIFYICONDATA NIF_INFO，dwInfoFlags=NIIF_NONE 不画系统大黄三角，标题自带 ⚠）+ 系统提示音，1s 聚合防轰炸，等级阈值可配 |
| 研判留痕 | judge_log 表记录每次单条/批量/门卫研判与每日摘要（含模型名），智能分析页历史卡可查可删 |
| UI 与面板通信 | WebView2 `PostWebMessageAsJson` 消息桥：`type` 分发（init/refresh/posts/kw/toast/ai_gate_state/judge_log/ai_batch/daily_done…），40+ 个面板命令 |
| 浏览控制 | 每个标签持有独立 WebView2 + controller，平台 Cookie 隔离（独立 UserDataFolder：chrome_profile/平台） |
| 采集通道 | 页面内注入 JS 提取（ExecuteScript）→ JSON 回调 → OnExtractResult 清洗入库 → PostMessage 刷 UI |
| 保存/截图 | 走 CDP（ICoreWebView2::CallDevToolsProtocolMethod）：captureScreenshot(base64→PNG)、captureSnapshot(文本→MHTML)；先弹系统另存为 |
| 存储 | SQLite 3450300 源码编译（amalgamation），单库 mediaeye.db；实时流内存 2000 条滚动窗口 + DB 全量 |

## 3. 代码与目录结构

```
MediaEyeBrowser/
├─ main.cpp                 主程序：窗口/标签/收藏栏/主题/hover/提取引擎/任务执行器/消息桥/AI 大模型链（≈7500 行）
├─ core.h / core.cpp        AppCore：SQLite 数据层 + JSON + 平台 URL + 分析 + 词库规则（≈1150 行）
├─ panel/panel.html         工作台面板（原生 HTML/CSS/JS，无框架，20 套主题，≈1400 行）
├─ build.bat / build.log    编译脚本 / 编译日志（UTF-16）
├─ app.ico / app.rc / app.res   程序图标（雷达眼）与资源
├─ MediaEyeBrowser.exe.manifest   高 DPI 感知
├─ sqlite/ sqlite3.obj      SQLite 源码与编译产物
├─ mediaeye.db              SQLite 数据库（自动创建）
├─ mediaeye.ini             用户设置：theme=N、stream_*、ai_judge、ua_profile、sens_*、browse_store（入库开关）
├─ chrome_profile/          WebView2 用户数据（各平台独立目录，登录态隔离）
├─ icons/                   收藏网站 favicon 缓存（bm_<id>.ico）
├─ captures/                💾保存的 .mhtml / 📷截图的 .png
├─ WebView2Loader.dll       WebView2 SDK 加载器（D:\AIbrower\webview2\sdk）
└─ docs/                    本文档集
```

> 源码按区域分节（每节有 `// ---------------- xxx ----------------` 注释）：
> 采集引擎 → 任务执行器 → 标签管理 → 主题系统 → 持久化 → 自绘（标签/按钮/窗口钮）→ 布局 → 收藏栏 → 右栏 → CDP 保存截图 → 面板桥 → 登录检测 → WndProc → 主函数。

## 4. 支持平台（内置地址）

| 标识 | 平台 | 首页地址 |
|---|---|---|
| douyin | 抖音 | https://www.douyin.com |
| xiaohongshu | 小红书 | https://www.xiaohongshu.com |
| bilibili | B站 | https://www.bilibili.com |
| weibo | 微博 | https://weibo.com |
| kuaishou | 快手 | https://www.kuaishou.com |
| zhihu | 知乎 | https://www.zhihu.com |
| toutiao | 头条 | https://www.toutiao.com |
| baidu | 百度热搜 | https://top.baidu.com/board?tab=realtime |
| tieba | 贴吧 | https://tieba.baidu.com |
| netease | 网易 | https://www.163.com |
| generic | 通用/自定义 | 收藏夹自定义网站 |

列表内平台名称在情报流/预警中显示**中文别名**（抖音/B站/小红书/网易/通用）。

## 5. 运行模式与生命周期

```
启动 → 单实例检查 → 建库/读 ini → 创建无边框主窗 → 创建 面板 + 空浏览标签
     → 工作台模式（面板全屏）→ PANEL_READY 恢复主题/入库开关/UA/LLM 配置
用户点收藏栏网站 → 开浏览标签（浏览模式）→ 自动提取情报流
关闭最后一个标签 → 回工作台（不退出）
窗口按钮 ✕ / 托盘退出 → 优雅退出（杀浏览定时器、存设置）
```

## 6. 核心名词对照

| 术语 | 含义 |
|---|---|
| 情报流 | 右侧实时滚动采集列表（平台/标题/情感），与 DB posts 同源，新内容实时插入 |
| 预警信息 | 敏感词命中的条目（alerts 表，含原文链接）；与情报流同步触发 |
| 过滤词或广告链接 | keywords 表 type=filter：命中内容不入情报流（含广告 URL/文案特征） |
| 敏感词 | keywords 表 type=sensitive：命中内容入情报流 **且** 自动生成预警（v20260910c 起为规则：分平台/等级/启停） |
| 任务执行 | 任务中心「立即执行」/ 到点调度 → 打开平台标签 → 下滑采集 → 入库 |
