# 第三方组件与许可（THIRD-PARTY NOTICES）

MediaEyeBrowser 自身为专有软件（见 [LICENSE](LICENSE)）。下列第三方组件由各自权利人
依其原始许可证授权，其条款优先适用于对应组件。

## 一、随程序分发的组件

| 组件 | 版本/来源 | 许可证 | 使用方式 |
|---|---|---|---|
| SQLite (amalgamation) | 3.45.3 (`sqlite/sqlite-amalgamation-3450300`) | Public Domain | 静态编译进主程序，本地数据存储 |
| Microsoft Edge WebView2 | 系统运行时 + `WebView2Loader.dll` | Microsoft 软件许可条款（可再分发运行时） | 浏览器内核 / 工作台面板渲染 |
| Microsoft Edge WebView2 Bootstrapper | `_dist/MicrosoftEdgeWebview2Setup.exe` | Microsoft 软件许可条款 | 安装包内，缺失运行库时静默安装 |
| Inno Setup | 6.7.3 | Inno Setup License（允许免费分发由其生成的安装包） | 仅构建期使用，生成安装包 |
| PyInstaller | 6.22.3 | GPL 2.0 + Bootloader Exception | 仅构建期使用，冻结 MouseDash |
| Noto Sans / 系统字体 | Windows 系统 | 随系统提供 | 界面字体（不单独分发字体文件） |

## 二、MouseDash（`tools/MouseDash`，以冻结版 exe 随安装包分发）

| 组件 | 许可证 | 说明 |
|---|---|---|
| **PyQt5 ≥ 5.15.11** | **GPL v3 或商业许可（双许可）** | ⚠️ 见下方风险提示 |
| PyQt-Fluent-Widgets ≥ 1.11.2 | GPL v3 | 依赖 PyQt5 的界面组件库 |
| pynput ≥ 1.8.2 | LGPL v3 | 全局键鼠监听 |
| psutil ≥ 7.2.2 | BSD 3-Clause | 进程/系统信息 |
| winotify ≥ 1.1.0 | MIT | Windows 通知 |
| pywin32 ≥ 312 | PSF License | Win32 API 绑定 |

### ⚠️ 许可证风险提示（PyQt5）

PyQt5 采用 **GPL v3 / 商业许可** 双许可。若以 GPL v3 方式分发 MouseDash 的二进制，
则需要同时提供**完整对应源代码**并允许接收者依 GPL v3 再分发；这与本项目"专有软件"
的定位存在冲突。

三种合规路径：

1. **仅内部自用，不对外分发** —— 不构成 GPL 意义上的"分发"，风险最低（当前状态）；
2. **购买 Riverbank 的 PyQt 商业许可** —— 可闭源分发；
3. **迁移到 PySide6（LGPL v3）** —— 可闭源分发（动态链接 + 声明 + 允许替换库），但需改造
   `PyQt5`→`PySide6` 的导入与少量 API（`pyqtSignal`→`Signal` 等）。

对外分发安装包前必须先选定其中一条。若走路径 1，则 `LICENSE` 中"对外分发"相关条款
在实际执行层面不应发生。

## 三、仅开发期使用（不随产品分发）

| 工具 | 许可证 | 用途 |
|---|---|---|
| Inno Setup / PyInstaller | 见上 | 出安装包 |
| Python 3.11、uv、pip | PSF / MIT / Apache-2.0 | 构建与测试环境 |
| pytest | MIT | 自动化测试 |
| Playwright（headless shell） | Apache-2.0 | 面板 UI 截图核版 |

## 四、合规检查清单（对外分发前）

- [ ] 明确 PyQt5 许可路径（内部自用 / 商业许可 / 迁移 PySide6）
- [ ] 安装包内附本文件与 `LICENSE`
- [ ] 若采用 GPL 组件分发，附对应源码或书面源码提供方式
- [ ] 不得使用 Chrome 商标、官方图标或任何专有视觉资产（界面为自主设计，主色 RGB(13,148,180)）
- [ ] 采集功能使用范围须符合各平台服务条款与当地法律法规
