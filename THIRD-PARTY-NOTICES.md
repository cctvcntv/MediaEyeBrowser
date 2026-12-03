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

| CTranslate2 | 4.9.1 (OpenNMT) | MIT | 本地翻译推理引擎（tools/MiniMT） |
| SentencePiece | 0.2.3 (Google) | Apache-2.0 | 子词分词 |
| OPUS-MT / Argos 翻译模型 | Helsinki-NLP / Argos Open Tech | 模型许可见其发布页（OPUS-MT 多为 CC-BY-4.0） | 离线翻译模型包，随用随取，不入仓库 |
| Python 运行时依赖 (numpy/pyyaml) | — | BSD-3 / MIT | MiniMT 运行依赖 |

## 二、MouseDash（`tools/MouseDash`，以冻结版 exe 随安装包分发）

| 组件 | 许可证 | 说明 |
|---|---|---|
| **PyQt5 ≥ 5.15.11** | **GPL v3 或商业许可（双许可）** | ⚠️ 见下方风险提示 |
| PyQt-Fluent-Widgets ≥ 1.11.2 | GPL v3 | 依赖 PyQt5 的界面组件库 |
| pynput ≥ 1.8.2 | LGPL v3 | 全局键鼠监听 |
| psutil ≥ 7.2.2 | BSD 3-Clause | 进程/系统信息 |
| winotify ≥ 1.1.0 | MIT | Windows 通知 |
| pywin32 ≥ 312 | PSF License | Win32 API 绑定 |

### PyQt5 许可说明（已合规）

PyQt5 采用 **GPL v3 / 商业许可** 双许可。本项目**整体以 GPL-3.0 发布**（见 [LICENSE](LICENSE)），
与 PyQt5 的 GPL v3 条款兼容，因此可以合法地分发包含 MouseDash（PyQt5 构建）的安装包，
条件是：分发时一并提供**完整对应源代码**并保留 GPL v3 权利声明（本仓库即为此来源）。

补充说明：

- 若日后希望对 MouseDash 部分**闭源分发**，需购买 Riverbank 的 PyQt 商业许可，
  或迁移到 PySide6（LGPL v3，可闭源动态链接）。
- 本项目的 GPL-3.0 授权不改变各第三方组件自身的许可证。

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
