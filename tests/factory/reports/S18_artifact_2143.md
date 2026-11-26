# MediaEyeBrowser 出厂测试报告

- 时间：2026-11-26 21:43:46
- 用例：18    通过 17 / 失败 0 / 人工确认 1 / 无法自动化 0

## 静态/代码（S）

| 用例 | 状态 | 耗时 | 关键证据 |
|---|---|---|---|
| S1 编译零错误（build.bat） | PASS | 42.0s | {"exit": 0, "errors": 0} |
| S2 编译零警告 | PASS | 0.0s | {"warnings": 0} |
| S3 DPI 缩放一致性（包装器内不得再出现 D()，历史头号缺陷类） | PASS | 0.1s | {"double_scaled": 0, "raw_physical_suspects": 0, "top": []} |
| S4 GDI 资源创建/释放配对 | PASS | 0.1s | {"create": 100, "delete": 94, "delete_object": 91, "delta": 9, "note": "Create 多于 Delete 属正常（缓存型刷子/字体常驻），差值需人工确认"} |
| S5 源码编码与行尾一致性（UTF-8 + LF） | PASS | 0.0s | {"main.cpp": {"bom": false, "utf8": true, "crlf": 0, "lines": 9242}, "core.cpp": {"bom": false, "utf8": true, "crlf": 0, "lines": 1971}, "core.h": {"bom": false, "utf8": true, "crlf": 0, "lines": 239}, "panel/panel.html": {"bom": false, "utf8": true, "crlf": 0, "lines": 2716}} |
| S6 panel.html 内联 JS 语法校验 | PASS | 0.1s | {"scripts": 2, "js_bytes": 88058} |
| S7 危险 API 扫描（缓冲区/格式化/未判空） | PASS | 0.1s | {"memcpy": 2, "atoi": 15} |
| S8 panel.html 资源引用与缓存键 | PASS | 0.0s | {"refs": ["logo.png"], "cache_key_main": ["20261112k"], "cache_keys_html": []} |
| S9 运行时资产完整性 | PASS | 0.0s | {"MediaEyeBrowser.exe": 2158592, "WebView2Loader.dll": 163680, "app.ico": 106408, "app.manifest": 1553, "mediaeye.ini": 1084, "mediaeye.db": 5197824, "panel/panel.html": 167225, "panel/logo.png": 23410} |
| S10 源码无调试残留（TODO/FIXME/printf 调试） | PASS | 0.0s | {"todo": [], "debug_calls": 0} |
| S11 信息流按钮图标为圆角三角形（非圆形）+ 标签 ⓘ 保持圆形 | WARN | 16.9s | {"reason": "切换右栏状态后图标剖面完全相同，疑为点击未生效或窗口非前台，无法判定形状"} |
| S12 预警气泡不画系统大图标（dwInfoFlags = NIIF_NONE） | PASS | 0.0s | {"dwInfoFlags": "NIIF_NONE", "title_keeps_warn_char": true, "manual_probe": "tests/factory/_probe_balloon.py（NIIF_WARNING vs NIIF_NONE 对照截图）"} |
| S13 移动 UA 追加手机视口模拟（480 宽 / mobile=true / 触摸），非移动 UA 清除 | PASS | 0.0s | {"hook": "NavigationCompleted", "viewport": "480 x window-h", "touch": true} |
| S14 更多收藏面板双缓冲绘制（消除重绘闪烁） | PASS | 0.0s | {"double_buffered": true, "erase_on_invalidate": false} |
| S15 收藏栏 hover 不闪：收藏项自绘铺底 + 抑制擦背景 + 提示窗去白闪 | PASS | 0.0s | {"chip_fill": true, "erase_suppressed": true, "tip_no_erase": true} |
| S16 自动浏览 / 浏览方案 / 录制回放 已彻底下线（源码守卫 + 任务引擎仍在） | PASS | 0.0s | {"dead_symbols": 27, "navs": 11, "task_engine": true} |
| S17 平台识别：知名站点专名 + 未知回落通用 + 最长后缀优先 | PASS | 0.0s | {} |
| S18 自动刷屏：引擎/定时器/滚动脚本语法/按钮与脚本管理守卫 | PASS | 0.2s | {} |

## 失败明细

无失败用例。