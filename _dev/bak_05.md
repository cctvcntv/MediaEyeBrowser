# 05 构建部署与测试

## 1. 工具链

| 组件 | 位置 / 版本 | 说明 |
|---|---|---|
| MSVC（cl.exe/link.exe） | `D:\VS2022BT`（Build Tools 2022） | 编译 C++17 |
| WebView2 SDK | `D:\AIbrower\webview2\sdk` | ICoreWebView2 头文件；运行时 `WebView2Loader.dll` 随 exe |
| SQLite | 项目内 `sqlite/`（amalgamation 3450300） | 源码编译进 core.obj，零 DLL |
| Windows SDK | 随 VS Build Tools | commdlg（另存为对话框）、GDI+（图标） |
| 图标生成 | Python + Pillow（可选） | 改程序图标用 generate_ico.py |

## 2. 编译

```bat
:: 在项目目录
build.bat
:: 产物：MediaEyeBrowser.exe（约 1.4MB）+ WebView2Loader.dll + app.res
:: 日志：build.log（UTF-16 LE 编码）
```

build.bat 关键步骤：rc 编译资源（app.rc→app.res）→ cl 编译 main.cpp + core.cpp + sqlite3.c → link（含 WebView2Loader.lib / comdlg32 / gdiplus）。

- 日志读取（Python）：
  ```python
  data = open('build.log','rb').read(); print(data.decode('utf-16-le'))
  ```
- 判据：日志出现 `BUILD OK`；LNK1104 = exe 仍被运行中的进程占用 → 先杀进程

### 排错速查
| 现象 | 原因 / 解法 |
|---|---|
| LNK1104 无法打开 exe | 旧实例未退：`taskkill //F //IM MediaEyeBrowser.exe` 或 PowerShell Stop-Process -Force 后重编 |
| C2039 GetCookiesAsync | SDK 方法真名 **GetCookies**（无 Async）；CookieManager_2 本 SDK 不存在勿 QI |
| 编译 OK 但面板旧 | panel.html 改动后 bump 面板 URL `?v=20260910x`（当前 v20260910c） |
| JS 报错但 C++ 编译过 | kExtractJs 是 L"" 拼接：先还原转义再 `node --check`；**禁止 `//` 注释**（会吞后半段 JS） |
| 行为怪但代码看着对 | 检查是否多实例：tasklist 数个 MediaEyeBrowser.exe → 全杀重启 |

## 3. 运行与部署（分发）

1. 拷贝整个目录或至少：`MediaEyeBrowser.exe`、`WebView2Loader.dll`、`panel\`、`icons\`（空即可）、`chrome_profile\`（可空）
2. 目标机需 Windows 10+ 且装 WebView2 Runtime（Win11/Edge 自带）
3. 首次运行自动建 `mediaeye.db` / `mediaeye.ini` / `captures\`
4. 可创建桌面快捷方式指向 exe（名称：MediaEye 全网媒体监测）
5. 单实例互斥：`MediaEyeBrowser_SingleInstance_Mutex`，重复启动激活已有窗口

> 分发建议：`exe + WebView2Loader.dll + panel 文件夹` 三件套即可，SQLite 已内嵌、无需安装任何运行库（VC 运行库用 /MT 静态链接时亦免装——以实际 build 参数为准）。

## 4. 验证清单（发布前冒烟测试）

### 界面与窗口
- [ ] 启动进工作台；点 ✕ 驻留托盘、托盘退出正常
- [ ] 双击顶栏最大化 ↔ 还原无残影；最大化不盖任务栏
- [ ] 拖动窗口边缘：地址栏弹性伸缩、保存/截图贴右、标签/收藏栏缩放停止后自动重排
- [ ] 20 套主题点切即时生效；重启保持（ini theme=0-19）

### 浏览与采集
- [ ] 地址栏输入网址回车 → 当前标签跳转；纯文字 → 百度搜索
- [ ] 打开 B站/微博：滚动 → 情报流持续增长（全文字，含正文段落）
- [ ] 刷新页面 → 延迟 2.2s 自动提取首屏
- [ ] 抖音：短视频短标题（可无中文）能入流
- [ ] 停止滚动后每 6s 周期仍能抓新载内容（SPA 场景）

### 任务中心下滑采集（v2.1 起替代拟人化自动浏览）
- [ ] 任务中心「立即执行」→ 打开平台标签，`mobile_debug.log` 出现 `task: start id=` 与 `task: scroll started`
- [ ] 执行期每秒下滑一屏，滚动到底自动回到页顶继续（不卡在页脚）
- [ ] 每 3 拍提取一次当前页；任务执行期间内容入库（`storePosts=1`）
- [ ] 关闭任务标签或满 300 拍 → 采集器自动停止（`task: tab gone, stop` / `task: max ticks reached, stop`）
- [ ] 已下线命令（`start_browse` / `plan_*` / `action_*` / `rec_*`）送达后被静默忽略，应用不崩

### 词库与预警
- [ ] 加过滤词 → 含该词内容不再入流（新采集）
- [ ] 加敏感词（含分平台规则）→ 新命中条目进情报流 + ⚠ 预警自动出现（alerts.url 非空；等级=规则 Lv）
- [ ] 停用词/非本平台规则不命中；同词多平台规则互不干扰
- [ ] 情报流/预警列表**单击带链接条目 → 新标签打开原文**

### AI 研判与推送
- [ ] 预警行「AI研判」→ 完成后情感/等级/备注更新且 judge_log +1（含 model）
- [ ] 勾选多行 → 批量研判逐条回写 + 留痕；LLM 失败不落库可重试
- [ ] 智能分析 →「生成今日摘要」→ aiOut 出文本且 judge_log 落 alert_id=0 摘要
- [ ] 「导出报告」→ 系统另存为 .md（等级/平台/情感分布 + 明细，UTF-8 BOM）
- [ ] 手动添加预警（≥最低推送等级）→ 托盘气泡 + 提示音（1s 聚合多条）
- [ ] 系统设置 → 大模型「测试连接」通过后各 AI 功能可用

### 保存与截图
- [ ] 💾 弹系统另存为 → MHTML 用 Edge 打开完好（中文无乱码）
- [ ] 📷 弹系统另存为 → PNG 可正常打开；取消对话框不产生文件

### 账号与任务
- [ ] 平台登录后回首页 → 账号中心自动出现（同平台不重复）
- [ ] 建 1 分钟定时任务 → 到点自动跑一轮浏览并计数

## 5. 自动化测试辅助（经验）

- 跨进程 UI 自动化：python ctypes（EnumChildWindows/FindWindowW/SendMessage/BM_CLICK=0x00F5/GetWindowRect + PIL ImageGrab 或 PrintWindow）
- 控件定位首选 **GetDlgCtrlID**（勿用中文窗口标题：PowerShell 脚本 UTF-8 中文会被 GBK 读乱导致 FindWindow 失败，用 python 的 FindWindowW 最稳）
- 首击只激活窗口 → 用 SendMessage BM_CLICK 或双点击技巧；模态对话框自动化用 SendKeys
- ListView 行点击：LVM_HITTEST 由 NM_CLICK 触发，自动化可用真实 SetCursorPos + mouse_event
- 断言偏好：DB 行数（sqlite3 CLI/python 查 mediaeye.db）比截图像素可靠

## 5.5 QA 报告
- 历次功能轮 QA 报告见 `tests/reports/`（如 2026-09-09_qa_AB.md：A/B 功能 E2E 实测 + 数据灾难复盘）

## 6. 备份与版本

- 全量备份 = 拷贝整个项目目录（含 mediaeye.db 即数据全量）
- captures/ 与 chrome_profile/ 体积随使用增长，备份可剔除后按需恢复
- 每次面板大改 bump `?v=`；代码关键改动记录于会话/README 更新要点

## 出厂测试套件（tests/factory/）

可重复运行的工业级出厂测试，五维覆盖，一键执行：

```bash
cd tests/factory
python run.py              # 全部维度
python run.py F            # 仅功能维度（S 静态 / F 功能 / E 异常边界 / C 完整性 / P 性能幂等）
python run.py F F10,F11    # 指定用例
```

| 维度 | 文件 | 覆盖 |
|---|---|---|
| S 静态/代码 | `t1_static.py` | 编译零错误零警告、DPI 二次缩放扫描、GDI 配对、编码一致性、面板 JS 语法、危险 API、资产与缓存键 |
| F 功能 E2E | `t2_func.py` | 启动/单实例/控件清单/布局几何/收藏打开站点与落库/地址栏导航回归/★与 Ctrl+D 弹窗/删除/右栏开关与落点/三勾选框/小节标签与列宽/账户/任务不自动跑/下载/托盘关闭与退出 |
| E 异常边界 | `t3_robust.py` | 空/超长/非法 scheme/SQL 注入字符/空 URL 校验/连点/无标签操作/最大还原最小化/杀渲染进程/ini 删键与脏值/面板 JS 报错探针 |
| C 完整性 | `t4_integrity.py` | DB schema、面板 10 页无报错且非空、主题生效（含索引迁移）、文档与缓存键一致、tooltip 覆盖、图标资产、收藏栏与库一致 |
| P 性能幂等 | `t5_perf.py` | 冷启动与资源基线、30 次开关右栏句柄/内存不泄漏、重复导航幂等、500 行预警启动承载、重复收藏去重、60s 空转漂移 |

产物：`tests/factory/reports/factory_<时间戳>.md|json`（含每例证据与失败堆栈）、`tests/factory/failures/*.json`（失败上下文 + 截图）。

**最近一次全量回归（2026-11-06，v2.1 清理后）**：S 16/16 · C 13/13 · F 27/27 · P 6/6 = **62/62 全绿**，0 失败 / 0 人工确认 / 0 无法自动化。
本轮随功能下线改写的用例：S16（死代码源码守卫）、F3（断言 6001/6003 控件已消失）、F26（任务立即执行 → `task: scroll started`）、
F27（已下线命令静默无效）、C11（遗留表/命令/字段已清理）、P2（新增启动沉降等待，消除与启动期后台工作抢 UI 线程的偶发失败）。

### 判定通道（重要，避免假失败）
- 首选 **SQLite 状态断言**（`history` 表是导航唯一可信证据）。
- 跨进程 **读不到 Edit 控件内容**（`GetWindowTextW` 只能取“标题”），且跨进程 `WM_SETTEXT` 无效 → 地址栏文本不可作判据，改用 `history` 与像素。
- 自绘按钮（窗口按钮、收藏栏项）**没有控件 id**，须按坐标点击，且每次点击前重取窗口矩形；合成点击偶发落空，用例内以「状态谓词 + 重试」处理并在证据里记录重试次数。
- 面板收起时右栏控件是 `SW_HIDE`（不是移出屏幕）→ 断言可见性，不断言坐标。

