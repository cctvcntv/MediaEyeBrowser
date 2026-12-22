// MediaEyeBrowser —— 独立 C++ 原生浏览器应用
// 纯 C++ Win32 + WebView2 多标签浏览器 + 侧边栏控制台面板（本地 HTML，virtual host 加载）
// 全部业务逻辑（采集/存储/分析/账号/任务）由 C++ 实现，不依赖任何外部服务。
#define WIN32_LEAN_AND_MEAN
#include <winsock2.h>
#pragma comment(lib, "comdlg32.lib")
#include <windows.h>
#include <commdlg.h>
#include <commctrl.h>
#include <shellapi.h>
#include <shlobj.h>
#include <oleidl.h>   // IDropTarget（网页链接拖入预警列表）
#include <winhttp.h>  // LLM OpenAI 兼容 API
#pragma comment(lib, "ole32.lib")
#pragma comment(lib, "winhttp.lib")
#include <ws2tcpip.h>
#include <windowsx.h>   // GET_X_LPARAM/GET_Y_LPARAM（标签条滚轮/双击定位）
#include <cstdarg>   // XTrace 可变参数诊断
#include <string>
#include <vector>
#include <map>
#include <set>
#include <functional>
#include <thread>
#include <mutex>
#include <atomic>
#include <cmath>
#include <algorithm>
#include <fstream>
#include <iterator>


#include <unknwn.h>
#include "WebView2.h"
#include <wrl/client.h>
#include <wrl/implements.h>
#include <gdiplus.h>
#include <urlmon.h>
using namespace Microsoft::WRL;
#pragma comment(lib, "gdiplus.lib")
#pragma comment(lib, "urlmon.lib")

#include "core.h"
#include "web/capture_js.h"    // 采集注入脚本（p192 搬出）
#include "web/spoof_js.h"      // 浏览器伪装脚本（p192 搬出）
#include "net/alert_api.h"     // 预警只读 HTTP 服务（p192 搬出）

#pragma comment(lib, "ws2_32.lib")
#pragma comment(lib, "shell32.lib")
#pragma comment(lib, "user32.lib")
#pragma comment(lib, "gdi32.lib")
#pragma comment(lib, "comctl32.lib")
// 启用 ComCtl32 v6 视觉样式：按钮/控件自动平面化（现代扁平外观）
#pragma comment(linker,"\"/manifestdependency:type='win32' name='Microsoft.Windows.Common-Controls' version='6.0.0.0' processorArchitecture='*' publicKeyToken='6595b64144ccf1df' language='*'\"")

// ---------------- 配置 ----------------
static const wchar_t* kAppTitle = L"安全浏览器";   // 程序名（图标内含"舆情AI"）   // 程序名（窗口标题/单实例窗口匹配/属性一致）

// ---- 高 DPI 清晰度：进程保持 DPI 不感知（既有布局尺寸不变），
//      原生控件靠 manifest 的 gdiScaling 按物理 DPI 绘制，WebView2 靠 RasterizationScale 高清渲染 ----
// ---- DPI：进程声明 PerMonitorV2（app.manifest）；布局代码写"设计像素"(96dpi 基准)，
//      落地时用 D() 换算物理像素，客户区尺寸用 UnD() 换算回设计像素 ----
static int g_dpi = 96;
static inline int D(int v) { return MulDiv(v, g_dpi, 96); }
static inline int UnD(int v) { return MulDiv(v, 96, g_dpi); }
static double HostRasterScale() { return g_dpi / 96.0; }
// 客户区 → 设计像素矩形（布局计算统一用设计像素）
static RECT DesignClientRect(HWND h) {
    RECT r = {};
    GetClientRect(h, &r);
    r.right = UnD(r.right);
    r.bottom = UnD(r.bottom);
    return r;
}
static inline void MW(HWND h, int x, int y, int w, int hh, BOOL rep = TRUE) {
    ::MoveWindow(h, D(x), D(y), D(w), D(hh), rep);
}
static inline BOOL SWPD(HWND h, HWND after, int x, int y, int cx, int cy, UINT flags) {
    return ::SetWindowPos(h, after, D(x), D(y), D(cx), D(cy), flags);
}
static inline HWND CW(LPCWSTR cls, LPCWSTR txt, DWORD st, int x, int y, int w, int hh,
                      HWND parent, HMENU menu, HINSTANCE inst, LPVOID param) {
    return ::CreateWindowW(cls, txt, st, D(x), D(y), D(w), D(hh), parent, menu, inst, param);
}
// 设计像素下测算文本宽度（字体为物理尺寸 → 折算回设计像素），用于标签/收藏项宽度
static int TextWDesign(const std::wstring& t, HFONT f) {
    if (t.empty()) return 0;
    HDC dc = GetDC(nullptr);   // 屏幕 DC 即可（感知进程下即为物理像素）
    if (!dc) return (int)t.size() * 8;
    HFONT of = (HFONT)SelectObject(dc, f);
    SIZE sz = {};
    GetTextExtentPoint32W(dc, t.c_str(), (int)t.size(), &sz);
    if (of) SelectObject(dc, of);
    ReleaseDC(nullptr, dc);
    return UnD(sz.cx);
}

// 原生控件统一字体：Microsoft YaHei UI 9pt @ 当前 DPI（ClearType）
static HFONT g_uiFont = nullptr;
static HFONT UiFont() {
    if (!g_uiFont) {
        LOGFONTW lf = {};
        lf.lfHeight = -MulDiv(9, g_dpi, 72);
        lf.lfWeight = FW_NORMAL;
        lf.lfCharSet = DEFAULT_CHARSET;
        lf.lfQuality = CLEARTYPE_QUALITY;
        wcscpy_s(lf.lfFaceName, L"Microsoft YaHei UI");
        g_uiFont = CreateFontIndirectW(&lf);
        if (!g_uiFont) {
            wcscpy_s(lf.lfFaceName, L"Microsoft YaHei");
            g_uiFont = CreateFontIndirectW(&lf);
        }
    }
    return g_uiFont;
}
// WebView2 高清渲染：RasterizationScale 位于 ICoreWebView2Controller3
static void ToastMsg(const std::string& msg);   // 定义于本文件后部（非阻塞提示条）
static bool MtEnsure(bool quiet);   // 本地翻译服务守护（定义于文件后部）
static bool TpStart();                 // 整页翻译网关（定义于文件后部）
static bool TpIsRunning();
static long TpCounter(int which);      // 0=req 1=segs 2=fail 3=fallback
static std::string TpLastError();
static bool TpLocalUp();
struct TpLlmMetrics { long calls; long msTotal; long c429; int parallel; int qps; };
static TpLlmMetrics TpLlmGetMetrics();
static void TpLlmLoadCfg();

// ---- 一键网页翻译（本地离线 MiniMT）：状态 ----
static bool  g_trOn = false;        // 翻译开关（图标亮=开）
static bool  g_ignorePanelThemeOnce = false;  // 恢复备份后忽略面板首次主题同步（以 ini 为准）
static HFONT g_trIconFont = nullptr;   // 「译」图标字体（按图标高度定制，保证与邻位图标等大）
static bool  g_trAuto = false;      // 旧版自动翻译开关（已下线，仅保留读取兼容）
static std::string g_trEngine = "local";   // 翻译引擎：local=本地 MiniMT / llm=大模型
static DWORD g_mtPid = 0;           // 由本进程拉起的本地翻译服务 PID（0=不是本进程起的）
static bool  g_mtStarting = false;  // 启动中（防并发重复拉起）
static std::wstring g_trLastUrl;    // 上次已触发翻译的页面 URL（轮询比对）
static int   g_trRetryLeft = 0;     // 同页面补翻次数（首屏晚渲染）
static void ApplyRasterScale(ICoreWebView2Controller* c) {
    if (!c) return;
    if (getenv("MEB_NO_RASTER")) { MobileDebug("raster: skipped by env"); return; }
    ComPtr<ICoreWebView2Controller3> c3;
    HRESULT hr = c->QueryInterface(IID_PPV_ARGS(&c3));
    if (FAILED(hr) || !c3) { MobileDebug(("raster: QI3 failed hr=" + std::to_string((long)hr)).c_str()); return; }
    HRESULT hr2 = c3->put_RasterizationScale(HostRasterScale());
    double got = 0;
    c3->get_RasterizationScale(&got);
    MobileDebug(("raster: set -> " + std::to_string(got) + " (dpi=" + std::to_string(g_dpi) +
                 ", put=0x" + std::to_string((long)hr2) + ")").c_str());
}
static const wchar_t* kMutexName = L"MediaEyeBrowser_SingleInstance_Mutex";
static HWND g_hwnd = nullptr;
static HWND g_panelHost = nullptr;   // 控制台面板（WebView2）
static HWND g_contentHost = nullptr; // 浏览器标签区
static HWND g_addrEdit = nullptr;
static int  g_winBtnHover = -1;
// 真正的地址栏编辑框：焦点里的 EDIT（ID_ADDR_EDIT）优先，其次 g_addrEdit。
// 实测存在"g_addrEdit 与用户正在输入的 EDIT 不是同一个"的情况（GEtWindowText 读到旧页面地址），
// 因此键盘/取文本一律走这里，避免读错控件。
static HWND AddrTarget() {
    HWND f = GetFocus();
    if (f && GetDlgCtrlID(f) == 2010) return f;   // ID_ADDR_EDIT（此处早于宏定义，用字面量）
    if (g_addrEdit && IsWindow(g_addrEdit)) return g_addrEdit;
    return nullptr;
}   // 窗口控制按钮 hover（0=最小化 1=最大化 2=关闭，-1=无）
static HWND g_rightHost = nullptr;   // 右侧实时流栏
static HWND g_streamList = nullptr;  // 实时流 ListView
static HWND g_alertList = nullptr;   // 预警信息 ListView
static HWND g_alertCap = nullptr;    // 预警标题按钮
static WNDPROC g_origRightProc = nullptr;  // 右栏宿主原窗口过程
static bool g_consoleMode = true;    // true=控制台全屏 / false=浏览模式
static bool g_workbenchTab = true;   // 工作台标签是否存在（可关闭，点收藏栏"工作台"图标重新打开）
static bool g_rightShown = false;    // 右侧实时流栏展开（默认关闭，启动不展开信息流面板）
static bool g_streamEnabled = true;   // 信息流信息获取总开关（默认启用；mediaeye.ini stream_enabled 持久化）
static WCHAR g_userData[1024] = {};
// ---- 收藏网站图标（favicon）----
static ULONG_PTR g_gdiplusToken = 0;
static std::wstring g_iconDir;       // 应用目录 icons/
static std::map<int, Gdiplus::Image*> g_iconCache;  // bookmark id → 图标（主线程）
static std::set<int> g_iconFetching;  // 正在后台下载图标的 bookmark id（防重复下载）
static std::string g_defaultTabUrl;     // default new-tab url (empty=blank)
// ---- 浏览器伪装（UA 预设：0=还原 / 1 Chrome谷歌 / 2 Yandex / 3 IE11 / 4 安卓 / 5 鸿蒙 / 6 苹果 iPhone） ----
static int g_uaProfile = 0;            // ini ua_profile（旧 mobile_emu=1 自动迁移为 6）
static std::wstring g_uaDesktop;       // 启动后首次捕获的桌面 UA（还原时使用）
struct UaPreset { const wchar_t* ua; const char* name; };
static const UaPreset kUaPresets[] = {
    { L"", "还原（真实浏览器）" },
    { L"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36", "谷歌浏览器 Chrome" },
    { L"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 YaBrowser/24.6.1.954 Yowser/2.5 Safari/537.36", "Yandex 浏览器" },
    { L"Mozilla/5.0 (Windows NT 10.0; WOW64; Trident/7.0; rv:11.0) like Gecko", "IE 浏览器（IE11）" },
    { L"Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36", "安卓手机（Android Chrome）" },
    { L"Mozilla/5.0 (Linux; Android 12; HUAWEI Mate 60 Pro) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/103.0.0.0 Mobile Safari/537.36 HuaweiBrowser/14.0.0.303", "鸿蒙手机（华为浏览器）" },
    { L"Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Mobile/15E148 Safari/604.1", "苹果手机（iPhone Safari）" },
};
static const wchar_t* UaOfProfile(int p) { return (p >= 1 && p <= 6) ? kUaPresets[p].ua : nullptr; }
static const char* NameOfProfile(int p) { return (p >= 0 && p <= 6) ? kUaPresets[p].name : "还原（真实浏览器）"; }
// ---- 大模型（OpenAI 兼容 API）配置（mediaeye.ini llm_* 行）----
static std::string g_llmBase = "https://api.deepseek.com/v1";
static std::string g_llmModel = "deepseek-chat";
static std::string g_llmKey;
static std::string g_llmPrompt;   // 智能分析研判提示词（设置页可自定义）
static bool g_aiFilter = false;   // AI 过滤（勾选后采集内容经 LLM 剔除广告等无效信息再入流）

// ---------------- 自动刷屏（自动键鼠）状态 ----------------
static bool   g_asRun = false;          // 是否正在刷屏
static double g_asInterval = 4.0;       // 基准间隔（秒）
static double g_asJitter   = 0.35;      // 间隔抖动比例（0~0.9）
static int    g_asStep     = 780;       // 单次滚动像素（基准）
static int    g_asDurMin   = 30;        // 计划时长（分钟；0=不限）
static double g_asPausePct = 0.12;      // 插入“阅读停顿”的概率
static int    g_asTabId    = 0;         // 目标标签 id
static DWORD  g_asStartTick = 0;
static DWORD  g_asNextDue  = 0;
static int    g_asScrolls  = 0;
static DWORD  g_asLastPush = 0;
static std::wstring g_asLastErr;
static int    g_asPosProbe = -1;        // 上一次探测到的滚动位置
static int    g_asStuck    = 0;         // 连续未位移次数（触发 JS 兜底）
static bool g_aiJudge = false;    // AI 研判（勾选后敏感命中/手工拖入预警先经 LLM 研判再入库）
static HWND g_alertJudge = nullptr;  // 预警区「AI研判」勾选框句柄（parent=rightHost，GetDlgItem 主窗不可达）
static std::string g_llmFilterPrompt;  // AI 过滤提示词（可在大模型设置中自定义）
enum { LLM_FILTER = 1, LLM_JUDGE = 2, LLM_ANALYZE = 3, LLM_TEST = 4, LLM_ALERTGATE = 5, LLM_BATCH = 6, LLM_SUMMARY = 7,
       LLM_CONTENT = 8 };   // 内容采集器的记录级 AI 过滤
// AI 过滤待审候选（一次提取一批，交 LLM 判定哪些有效）
struct AiCand { int seq = 0; std::vector<std::string> pl, ti, au, ur; std::vector<bool> hit; std::vector<int> sev; };
static AiCand g_aiCand;
// ---- AI 预警门卫队列：勾选 AI 过滤后，敏感命中/手工拖入先经 LLM 研判再入库 ----
struct AiGateItem { std::string pl, ti, au, ur; bool fromDrop = false; int kwSev = 0; };
static std::vector<AiGateItem> g_aiGateQ;
static bool g_aiGateBusy = false;
static int g_aiGateSeq = 0;
// ---- AI 批量研判队列（预警管理页勾选多条 → 批交 LLM 研判回写 + 记历史） ----
struct AiBatchItem { int aid = 0; std::string pl, ti, ur, note, sent; int sev = 3; };
static std::vector<AiBatchItem> g_batchQ;
static bool g_batchBusy = false;
static int g_batchSeq = 0;
static DWORD g_batchStamp = 0;
static DWORD g_aiGateStamp = 0;  // 当前批次发起时刻（看门狗 45s 强制落库用）
// ---- 预警推送（托盘气泡 + 系统提示音；1s 聚合防轰炸） ----
static bool g_notifyOn = true;   // ini alert_notify（总开关）
static int g_notifyMin = 3;      // ini alert_notify_min（>=此等级才推送）
static int g_notifyPending = 0;  // 待推送聚合计数
static std::string g_notifyPl, g_notifyTi;
static int g_notifySev = 0;
static std::string g_gateStatus;         // 预警区标题行第二行：AI 研判过程状态（空=隐藏）
static COLORREF g_gateStatusColor = 0;   // 状态颜色（0=默认灰）
static DWORD g_gateStatusStamp = 0;      // 状态设置时刻（10s 后自动清空）
static bool g_aiInFlight = false;   // 有一批正在交 LLM 判定中（期间新提取合并进当前批）
static int g_aiSeq = 0;
// 完成回调结果：key = kind*100000+id → (ok, text)
static std::map<int, std::pair<bool, std::string>> g_llmRes;
static std::mutex g_llmMu;

static const int kHotkeyAddBm = 0xC0D0;      // Ctrl+D 收藏当前页
static const int kHotkeyFocusAddr = 0xC0D1;   // Ctrl+L 聚焦地址栏

// 右实时流控制
#define ID_STREAM_AIFILTER 6093   // 信息流标题行「AI过滤」勾选（g_aiFilter：剔除广告等无效信息）
#define ID_ALERT_JUDGE 6094     // 预警区标题行右侧「AI研判」勾选（g_aiJudge：入库预警先研判）
#define ID_STREAM_LABEL 6091   // 右栏小节标签「实时信息」（靠右，纯文本）
#define ID_ALERT_LABEL 6095    // 右栏小节标签「预警信息」（靠右，纯文本；可点击 → 工作台预警信息栏目）
#define ID_BTN_STREAM_CLEAR 6096 // 实时信息标题行「清空列表」按钮（清空实时信息列表）
#define ID_STREAM_LIST 6101   // 实时信息流 ListView
#define ID_AUTOSCROLL_TIMER 8102
#define ID_PANEL_WD_TIMER 8105
#define ID_ALERT_BACKUP_TIMER 8108
#define ID_TAB_SLEEP_TIMER    8110   // 标签休眠巡检（60s）   // 预警自动备份检查（30 分钟一次，内部按 backup_hours 判断到期）      // 面板看门狗（6s ping，20s 无响应则自愈）  // 自动刷屏定时器（500ms tick，按到期时间调度）
#define ID_INGEST_PUSH_TIMER  8109   // 采集成功率推送（防抖 600ms）
#define ID_ALERT_LIST 6102    // 预警信息 ListView
#define ID_ALERT_CAP 6092     // 预警区标题
#define WM_APP_ALERT_UPDATE (WM_APP + 16)  // 预警数据变更 → 刷新右栏预警列表
#define WM_APP_LLM_DONE (WM_APP + 33)      // 大模型异步请求完成（wParam=kind, lParam=id）
#define WM_APP_RESTORE_CURSOR (WM_APP + 34)  // OLE 拖放结束后恢复鼠标光标（延迟收尾）
#define WM_APP_TRANS_MENU (WM_APP + 41)   // 翻译图标右键菜单
#define WM_APP_TRANS_AUTO (WM_APP + 42)   // 导航完成 → 自动翻译（wParam=标签 id）
#define WM_APP_PANEL_SEND (WM_APP + 43)   // 后台线程 → 主线程转发面板消息（lParam=PanelPending*）
#define WM_APP_ICON_READY (WM_APP + 17)    // favicon 下载完成 → 刷新收藏栏
#define WM_APP_DELAY_EXTRACT (WM_APP + 18) // 导航完成 → 延迟提取（等 SPA 首屏渲染）

#define WM_TRAYICON (WM_APP + 1)
#define WM_APP_PANEL_READY (WM_APP + 10)
#define WM_APP_SERVICE_READY (WM_APP + 11)
#define WM_APP_STREAM_UPDATE (WM_APP + 12)
#define WM_APP_TEST_CMD (WM_APP + 21)   // 出厂测试：投递面板命令（需环境变量 MEB_TEST_PANEL_CMD=1）
#define WM_APP_UAB (WM_APP + 13)  // 延迟强制刷新地址栏
#define ID_TRANS_WATCH_TIMER 3014   // 翻译总开关轮询：URL 变化即自动整页翻译（不依赖导航事件）
#define ID_ACCT_VERIFY_TIMER 3013   // 隐形巡检：每个平台停留后再跑下一个
static std::vector<std::string> g_acctVerifyQ;   // 待巡检平台队列
static int g_acctVerifyTabId = 0;                // 当前巡检标签 id
#define ID_ACCT_RECHECK_TIMER 3011   // 导航后延迟复检登录态（等登录弹层渲染）
static int g_acctRecheckTab = 0;      // 待复检登录态的标签 id
#define ID_TASK_TIMER 5002
#define ID_DLCHK_TIMER 5004   // 下载界面打开状态复核（打开为异步，需延时复读）
#define ID_TASK_INJECT_TIMER 5011   // 任务：页面加载后注入搜索关键词
#define ID_TASK_START_TIMER 5012    // 任务：搜索结果就绪后开始下滑采集
#define ID_TASK_SCROLL_TIMER 5013   // 任务：执行期每秒下滑一屏（滚动到底自动回顶循环）
#define ID_TRAY_OPEN 1001
#define ID_TRAY_HOME 1002
#define ID_TRAY_REFRESH 1003
#define ID_TRAY_DEVTOOLS 1004
#define ID_TRAY_EXIT 1006
#define ID_TRAY_NEWTAB 1007
// 工具栏（标签栏下方）
#define ID_BTN_BACK 2001
#define ID_BTN_FWD 2002
#define ID_BTN_REFRESH 2003
#define ID_BTN_STOP 2004
#define ID_BTN_GO 2006
#define ID_BTN_ADDBM 2007   // 地址栏右侧 ⭐ 添加收藏图标
#define ID_ADDR_EDIT 2010
// 标签栏（最上方）：3000+i 标签 / 4000+i 关闭 / 4100 ＋
#define ID_TAB_WORKBENCH 2990  // 固定"工作台"标签（最左，不可关闭，仿 Chrome 设置标签）
#define ID_TAB_WB_CLOSE 3999   // 工作台标签的 ✕ 关闭按钮
#define ID_STREAM_DEFER_TIMER 8101   // 实时流刷新节流后的补刷定时器（一次性）
#define ID_TAB_NEW 4100
// 收藏栏：5000+i 收藏项 / 5090 管理 / 5100 工作台图标
#define ID_BM_BASE 5000
#define ID_BM_MANAGE 5090
#define ID_BM_MORE 5091    // 收藏栏溢出"更多"按钮（>>）
#define ID_BM_STREAM_EN 5092  // 收藏栏"启用"信息流获取开关（自绘复选框）
#define ID_BTN_WORKBENCH 5100
#define ID_BTN_CAPTURE 5110   // 网页截图
#define ID_BTN_SAVEPAGE 5111  // 保存网页(MHTML)
#define ID_BTN_REC 5114
#define ID_BTN_TRANS 5115   // 一键网页翻译（本地离线；点击开关，右键菜单）
static std::vector<std::string> g_sensWords;   // 敏感词（系统设置里维护，ini: sens_words=a|b|c）
static int g_sensIdx = 0;                       // 轮换游标（ini: sens_idx）
static void RbOnContent(const std::string& json, bool snap);
static void RbDrawIcon(HDC dc, RECT rc);
static void RbInjectContentWatch(ICoreWebView2* wv, int tabId = 0);
static void RbLoadSensWords();
static bool RbCopySensWord();
#define ID_BTN_DOWNLOAD 5112  // 下载（打开 WebView2 默认下载界面）
// 无边框窗口按钮（右上角，Chrome 样式）
#define ID_WIN_MIN 7001
#define ID_WIN_MAX 7002
#define ID_WIN_CLOSE 7003

// ---------------- 标签管理 ----------------
struct BrowserTab {
    bool suspended = false;   // 是否已被 TrySuspend 休眠（后台超时）
    int tabW = 0;
    bool hidden = false;   // 隐形巡检标签：不进标签栏、不进入布局、不抢焦点      // 标签宽度（首次创建时固化）
    int id = 0;
    std::string platform;             // 平台标记（空=普通网页）
    std::wstring title;
    std::wstring url;
    bool loading = false;             // 页面加载中（标签环绕动画）
    int bmId = 0;                     // 来源收藏 id（0=非收藏打开）；favicon 就绪后回写收藏图标
    Gdiplus::Image* fav = nullptr;    // 网站 favicon（导航完成异步获取）
    ComPtr<ICoreWebView2Controller> controller;
    ComPtr<ICoreWebView2> webview;
    WCHAR mobileScriptId[64] = L"";   // 仿移动端 doc-start 注入脚本 id（空=未注册）
    bool mobileApplied = false;       // 已应用过一次移动仿真（防每跳重复）
};
static std::vector<BrowserTab> g_tabs;
static int g_activeTab = -1;
static int g_nextTabId = 1;
static int g_loadAngle = 0;      // 标签加载动画旋转角
static int g_delayTabId = -1;    // 待延迟提取的标签 id

// 专用字体（惰性创建）：地址栏大号 / 导航工具大图标
static HFONT g_fontAddr = nullptr;
static HFONT g_fontTool = nullptr;
static HFONT GetFontAddr() {
    if (!g_fontAddr) g_fontAddr = CreateFontW(-D(16), 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET,
                                              0, 0, CLEARTYPE_QUALITY, 0, L"Microsoft YaHei UI");
    return g_fontAddr;
}
static HFONT GetFontTool() {
    if (!g_fontTool) g_fontTool = CreateFontW(-D(19), 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET,
                                              0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI");
    return g_fontTool;
}
static HFONT g_fontBar = nullptr;
static HFONT GetFontBar() {
    if (!g_fontBar) g_fontBar = CreateFontW(-D(15), 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET,
                                            0, 0, CLEARTYPE_QUALITY, 0, L"Microsoft YaHei UI");
    return g_fontBar;
}
// 收藏栏专用小号字体（仿 Chrome 书签紧凑 12px）
static HFONT g_fontBm = nullptr;
static HFONT GetFontBm() {
    if (!g_fontBm) g_fontBm = CreateFontW(-D(12), 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET,
                                          0, 0, CLEARTYPE_QUALITY, 0, L"Microsoft YaHei UI");
    return g_fontBm;
}
#define ID_LOAD_TIMER 3003       // 加载动画定时器
#define ID_REPAINT_TIMER 3004    // 最大化/还原后延迟重绘窗口按钮
#define ID_DELAY_TIMER 3005      // 导航完成延迟提取
#define ID_EXTRACT_TIMER 3006    // 周期自动提取（6s/次，兜底 SPA 滚动监听失效）
#define ID_LAYOUT_TIMER 3007     // 窗口缩放防抖 → 重建标签/收藏栏
#define ID_HOVER_ANIM_TIMER 3009 // hover 过渡动画（~16ms/帧，驱动 BlendCol 进度）

// ---------------- 面板 WebView2 ----------------
static ComPtr<ICoreWebView2Controller> g_panelController;
static ComPtr<ICoreWebView2> g_panelWebview;
// 全局共享 WebView2 环境：全应用唯一，所有标签/面板复用同一进程集（内存↓、启动↑）
static ComPtr<ICoreWebView2Environment> g_env;
static bool g_envCreating = false;
static std::vector<std::function<void(ICoreWebView2Environment*)>> g_envWaiters;
// hover 过渡动画状态（HWND → 当前混合进度 0-100，定时器逐帧趋近目标）
static std::map<HWND, int> g_hoverAnim;

// ---------------- 回调类（手写，新 SDK 无 wrl/callback.h） ----------------
class EnvHandler : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
                                       ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler> {
    std::function<HRESULT(HRESULT, ICoreWebView2Environment*)> f;
public:
    explicit EnvHandler(std::function<HRESULT(HRESULT, ICoreWebView2Environment*)> fn) : f(std::move(fn)) {}
    HRESULT STDMETHODCALLTYPE Invoke(HRESULT r, ICoreWebView2Environment* e) override { return f(r, e); }
};
class CtlHandler : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
                                      ICoreWebView2CreateCoreWebView2ControllerCompletedHandler> {
    std::function<HRESULT(HRESULT, ICoreWebView2Controller*)> f;
public:
    explicit CtlHandler(std::function<HRESULT(HRESULT, ICoreWebView2Controller*)> fn) : f(std::move(fn)) {}
    HRESULT STDMETHODCALLTYPE Invoke(HRESULT r, ICoreWebView2Controller* c) override { return f(r, c); }
};
// favicon 获取完成：IStream → GDI+ Image → 存到标签并重绘（供标签标题前图标/环绕载入动画）
static void EnsureIconDir();
static void RefreshBookmarkIcon(int bmId);
class FaviconHandler : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
                                           ICoreWebView2GetFaviconCompletedHandler> {
    int tabId;
public:
    explicit FaviconHandler(int id) : tabId(id) {}
    HRESULT STDMETHODCALLTYPE Invoke(HRESULT r, IStream* s) override {
        if (FAILED(r) || !s) return S_OK;
        STATSTG st = {};
        if (FAILED(s->Stat(&st, STATFLAG_NONAME))) return S_OK;
        ULONGLONG sz = st.cbSize.QuadPart;
        if (sz <= 0 || sz > 300000) return S_OK;
        std::vector<BYTE> buf((size_t)sz);
        ULONG rd = 0;
        if (FAILED(s->Read(buf.data(), (ULONG)sz, &rd)) || rd < 16) return S_OK;
        Gdiplus::Image* img = nullptr;
        HGLOBAL hg = GlobalAlloc(GMEM_MOVEABLE, rd);
        if (hg) {
            void* p = GlobalLock(hg);
            if (p) {
                memcpy(p, buf.data(), rd);
                GlobalUnlock(hg);
                IStream* ms = nullptr;
                if (SUCCEEDED(CreateStreamOnHGlobal(hg, TRUE, &ms))) {
                    img = Gdiplus::Image::FromStream(ms);
                    ms->Release();
                }
            }
            if (!img) GlobalFree(hg);
        }
        if (!img) return S_OK;
        for (size_t i = 0; i < g_tabs.size(); i++) {
            if (g_tabs[i].id == tabId) {
                if (g_tabs[i].fav) delete g_tabs[i].fav;
                g_tabs[i].fav = img;
                // 收藏来源的标签：favicon（PNG）落盘为该收藏的图标（打开无图标收藏时自动补上）
                int bm = g_tabs[i].bmId;
                if (bm > 0) {
                    EnsureIconDir();
                    std::wstring ipath = g_iconDir + L"bm_" + std::to_wstring(bm) + L".ico";
                    if (GetFileAttributesW(ipath.c_str()) == INVALID_FILE_ATTRIBUTES) {
                        HANDLE hf = CreateFileW(ipath.c_str(), GENERIC_WRITE, 0, nullptr,
                                                CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
                        if (hf != INVALID_HANDLE_VALUE) {
                            DWORD wl = 0;
                            WriteFile(hf, buf.data(), (DWORD)rd, &wl, nullptr);
                            CloseHandle(hf);
                            RefreshBookmarkIcon(bm);  // 加载并局部重绘收藏栏按钮
                        }
                    }
                }
                HWND hb = GetDlgItem(g_hwnd, 3000 + (int)i);
                if (hb) InvalidateRect(hb, nullptr, TRUE);
                return S_OK;
            }
        }
        delete img;  // 标签已关
        return S_OK;
    }
};

// 共享 WebView2 环境：全应用只创建一次，所有标签/面板复用同一 browser/renderer/GPU 进程集
static void EnsureEnvironment(std::function<void(ICoreWebView2Environment*)> cb) {
    if (g_env) { cb(g_env.Get()); return; }
    g_envWaiters.push_back(std::move(cb));
    if (g_envCreating) return;
    g_envCreating = true;
    CreateCoreWebView2EnvironmentWithOptions(nullptr, g_userData, nullptr,
        Make<EnvHandler>([](HRESULT r, ICoreWebView2Environment* e) -> HRESULT {
            g_envCreating = false;
            if (SUCCEEDED(r) && e) g_env = e;  // ComPtr 持有全局引用
            auto ws = std::move(g_envWaiters);
            g_envWaiters.clear();
            for (auto& w : ws) w(g_env.Get());
            return S_OK;
        }).Get());
}

static void TabSleepTick();   // 定义在后：标签休眠巡检/唤醒

// 后台标签内存降级：前台标签 Normal、后台标签 Low（浏览器引擎丢弃缓存/换页，降低内存占用）
static void ApplyTabMemoryLevels() {
    for (int i = 0; i < (int)g_tabs.size(); i++) {
        auto& t = g_tabs[i];
        if (!t.webview) continue;
        ComPtr<ICoreWebView2_19> wv19;
        if (FAILED(t.webview->QueryInterface(IID_PPV_ARGS(&wv19)))) continue;
        wv19->put_MemoryUsageTargetLevel(i == g_activeTab
            ? COREWEBVIEW2_MEMORY_USAGE_TARGET_LEVEL_NORMAL
            : COREWEBVIEW2_MEMORY_USAGE_TARGET_LEVEL_LOW);
    }
    TabSleepTick();   // 切标签/新标签后立即唤醒被休眠的前台标签（不必等下一次巡检）
}
// ---------------- 标签休眠（Chrome Memory Saver 同款思路） ----------------
// 后台标签超过 tab_sleep_min 分钟未到前台 → TrySuspend 挂起渲染进程；切回前台 → Resume
class SuspendHandler : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
                                           ICoreWebView2TrySuspendCompletedHandler> {
public:
    int tabId = 0;
    IFACEMETHODIMP Invoke(HRESULT r, BOOL ok) override {
        MobileDebug(("tab-sleep: suspend tab=" + std::to_string(tabId) +
                     " hr=" + std::to_string((int)r) + " ok=" + (ok ? "1" : "0")).c_str());
        return S_OK;
    }
};

static int g_tabSleepMin = 5;        // 后台多久休眠（分钟，ini: tab_sleep_min）

static void TabSleepTick() {
    static int lastActiveId = -1;
    static std::map<int, ULONGLONG> lastSeen;      // tabId → 最后一次在前台的时刻(ms)
    const ULONGLONG now = GetTickCount64();
    int curId = (g_activeTab >= 0 && g_activeTab < (int)g_tabs.size()) ? g_tabs[g_activeTab].id : -1;
    if (curId != lastActiveId) {                   // 前台切换：唤醒新前台
        lastActiveId = curId;
        lastSeen[curId] = now;
        for (auto& t : g_tabs) {
            if (t.id != curId || !t.webview || !t.suspended) continue;
            ComPtr<ICoreWebView2_3> wv3;
            if (SUCCEEDED(t.webview->QueryInterface(IID_PPV_ARGS(&wv3))) && SUCCEEDED(wv3->Resume())) {
                t.suspended = false;
                MobileDebug(("tab-sleep: resume tab=" + std::to_string(t.id)).c_str());
            }
        }
    } else if (curId >= 0) {
        lastSeen[curId] = now;
    }
    if (g_tabs.size() < 2 || g_tabSleepMin <= 0) return;
    const ULONGLONG limit = (ULONGLONG)g_tabSleepMin * 60ULL * 1000ULL;
    for (auto& t : g_tabs) {
        if (t.id == curId || !t.webview || t.suspended) continue;
        if (g_asRun && t.id == g_asTabId) continue;   // 刷屏目标标签绝不休眠（否则渲染进程挂起，采集断流）
        auto it = lastSeen.find(t.id);
        if (it == lastSeen.end()) { lastSeen[t.id] = now; continue; }
        if (now - it->second < limit) continue;
        ComPtr<ICoreWebView2_3> wv3;
        if (FAILED(t.webview->QueryInterface(IID_PPV_ARGS(&wv3)))) continue;
        auto h = Microsoft::WRL::Make<SuspendHandler>();
        h->tabId = t.id;
        if (SUCCEEDED(wv3->TrySuspend(h.Get()))) {
            t.suspended = true;
            MobileDebug(("tab-sleep: request tab=" + std::to_string(t.id)).c_str());
        }
    }
}

class DocScriptHandler : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
                                              ICoreWebView2AddScriptToExecuteOnDocumentCreatedCompletedHandler> {
    std::function<void(HRESULT, LPCWSTR)> f;
public:
    explicit DocScriptHandler(std::function<void(HRESULT, LPCWSTR)> fn) : f(std::move(fn)) {}
    HRESULT STDMETHODCALLTYPE Invoke(HRESULT r, LPCWSTR id) override { f(r, id); return S_OK; }
};
class MsgHandler : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
                                       ICoreWebView2WebMessageReceivedEventHandler> {
    std::function<HRESULT(ICoreWebView2*, ICoreWebView2WebMessageReceivedEventArgs*)> f;
public:
    explicit MsgHandler(std::function<HRESULT(ICoreWebView2*, ICoreWebView2WebMessageReceivedEventArgs*)> fn) : f(std::move(fn)) {}
    HRESULT STDMETHODCALLTYPE Invoke(ICoreWebView2* w, ICoreWebView2WebMessageReceivedEventArgs* a) override { return f(w, a); }
};
class ScriptHandler : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
                                          ICoreWebView2ExecuteScriptCompletedHandler> {
    std::function<void(HRESULT, const std::wstring&)> f;
public:
    explicit ScriptHandler(std::function<void(HRESULT, const std::wstring&)> fn) : f(std::move(fn)) {}
    HRESULT STDMETHODCALLTYPE Invoke(HRESULT r, LPCWSTR json) override { f(r, json ? json : L""); return S_OK; }
};
class NewWinHandler : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
                                          ICoreWebView2NewWindowRequestedEventHandler> {
    std::function<void(const std::wstring&)> f;
public:
    explicit NewWinHandler(std::function<void(const std::wstring&)> fn) : f(std::move(fn)) {}
    HRESULT STDMETHODCALLTYPE Invoke(ICoreWebView2* w, ICoreWebView2NewWindowRequestedEventArgs* a) override {
        LPWSTR uri = nullptr;
        a->get_Uri(&uri);
        std::wstring u = uri ? uri : L"";
        if (uri) CoTaskMemFree(uri);
        f(u);
        a->put_Handled(TRUE);
        return S_OK;
    }
};
class NavDoneHandler : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
                                           ICoreWebView2NavigationCompletedEventHandler> {
    std::function<void(ICoreWebView2*)> f;
public:
    explicit NavDoneHandler(std::function<void(ICoreWebView2*)> fn) : f(std::move(fn)) {}
    HRESULT STDMETHODCALLTYPE Invoke(ICoreWebView2* w, ICoreWebView2NavigationCompletedEventArgs*) override { f(w); return S_OK; }
};
class NavStartHandler : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
                                           ICoreWebView2NavigationStartingEventHandler> {
    std::function<void()> f;
public:
    explicit NavStartHandler(std::function<void()> fn) : f(std::move(fn)) {}
    HRESULT STDMETHODCALLTYPE Invoke(ICoreWebView2*, ICoreWebView2NavigationStartingEventArgs*) override { f(); return S_OK; }
};
// 可取消的导航拦截（面板自身不允许被导航到外部站点）
class NavGuardHandler : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
                                           ICoreWebView2NavigationStartingEventHandler> {
    std::function<void(const std::wstring&, bool* cancelled)> f;
public:
    explicit NavGuardHandler(std::function<void(const std::wstring&, bool*)> fn) : f(std::move(fn)) {}
    HRESULT STDMETHODCALLTYPE Invoke(ICoreWebView2*, ICoreWebView2NavigationStartingEventArgs* args) override {
        if (!args) return S_OK;
        LPWSTR uri = nullptr;
        args->get_Uri(&uri);
        std::wstring u = uri ? uri : L"";
        if (uri) CoTaskMemFree(uri);
        bool cancelled = false;
        f(u, &cancelled);
        if (cancelled) args->put_Cancel(TRUE);
        return S_OK;
    }
};

class CookieHandler : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
                                          ICoreWebView2GetCookiesCompletedHandler> {
    std::function<void(ICoreWebView2CookieList*)> f;
public:
    explicit CookieHandler(std::function<void(ICoreWebView2CookieList*)> fn) : f(std::move(fn)) {}
    HRESULT STDMETHODCALLTYPE Invoke(HRESULT, ICoreWebView2CookieList* list) override { f(list); return S_OK; }
};
class CDPMethodHandler : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
                                             ICoreWebView2CallDevToolsProtocolMethodCompletedHandler> {
    std::function<void(HRESULT, const std::wstring&)> f;
public:
    explicit CDPMethodHandler(std::function<void(HRESULT, const std::wstring&)> fn) : f(std::move(fn)) {}
    HRESULT STDMETHODCALLTYPE Invoke(HRESULT err, LPCWSTR resultJson) override {
        f(err, resultJson ? resultJson : L"");
        return S_OK;
    }
};

void HandlePanelMessage(const std::string& msg);
// 出厂测试入口：从 _dev/panel_cmd.json 读取 {"cmd":..,"params":{..}} 并交给面板命令分发器
static void RunTestPanelCmd() {
    // 触发条件：环境变量 MEB_TEST_PANEL_CMD 或 exe 同级 _dev\test_cmd.on 标记文件（不依赖环境传递）
    static int hookOn = -1;
    static std::wstring cmdPath;
    if (hookOn < 0) {
        wchar_t me[MAX_PATH] = {};
        GetModuleFileNameW(nullptr, me, MAX_PATH);
        std::wstring base = me;
        size_t sl = base.find_last_of((wchar_t)92);
        if (sl != std::wstring::npos) base = base.substr(0, sl);
        cmdPath = base + L"/_dev/panel_cmd.json";
        std::wstring flag = base + L"/_dev/test_cmd.on";
        bool byEnv = getenv("MEB_TEST_PANEL_CMD") != nullptr;
        bool byFile = (GetFileAttributesW(flag.c_str()) != INVALID_FILE_ATTRIBUTES);
        hookOn = (byEnv || byFile) ? 1 : 0;
    }
    if (hookOn != 1) return;
    FILE* f = nullptr;
    if (_wfopen_s(&f, cmdPath.c_str(), L"rb") != 0 || !f) return;
    std::string js;
    char buf[4096];
    size_t n = fread(buf, 1, sizeof(buf) - 1, f);
    buf[n] = 0;
    js = buf;
    fclose(f);
    if (!js.empty()) HandlePanelMessage(js);
}

static std::wstring TrimWs(const std::wstring& s) {
    size_t a = s.find_first_not_of(L" \t\r\n"), b = s.find_last_not_of(L" \t\r\n");
    return (a == std::wstring::npos) ? L"" : s.substr(a, b - a + 1);
}

// ---------------- 面板通信 ----------------
static void SendPanel(const std::string& type, const Json& data) {
    if (!g_panelWebview) return;
    Json msg = Json::makeObj();
    msg.set("type", Json::makeStr(type));
    msg.set("data", data);
    g_panelWebview->PostWebMessageAsJson(u8to16(msg.dump()).c_str());
}

static int CurThemeIndex();   // 当前主题索引（实现见 g_themeIndex 定义处）

static Json BuildState() {
    auto& C = AppCore::inst();
    Json st = Json::makeObj();
    st.set("total", Json::makeNum(C.countAll()));
    st.set("theme", Json::makeNum(CurThemeIndex()));   // 当前主题索引（应用侧权威，面板据此同步）
    st.set("today", Json::makeNum(C.countToday()));
    st.set("pos", Json::makeNum(C.countSentiment("正面")));
    st.set("neu", Json::makeNum(C.countSentiment("中性")));
    st.set("neg", Json::makeNum(C.countSentiment("负面")));
    st.set("runs", Json::makeNum(C.runs()));
    st.set("ok", Json::makeNum(C.runOk()));
    st.set("fail", Json::makeNum(C.runFail()));
    Json plats = Json::makeArr();
    for (auto& [p, v] : C.platformDist()) {
        Json o = Json::makeObj();
        o.set("p", Json::makeStr(p));
        o.set("v", Json::makeNum(v));
        plats.push(o);
    }
    st.set("platforms", plats);
    Json accs = Json::makeArr();
    for (auto& a : C.listAccounts()) {
        Json o = Json::makeObj();
        o.set("id", Json::makeNum(a.id));
        o.set("platform", Json::makeStr(a.platform));
        o.set("phone", Json::makeStr(a.phone));
        o.set("nickname", Json::makeStr(a.nickname));
        o.set("status", Json::makeStr(a.status));
        o.set("cookieExp", Json::makeStr(a.cookieExp));
        o.set("cookieDays", Json::makeNum(a.cookieDays));
        accs.push(o);
    }
    st.set("accounts", accs);
    Json tasks = Json::makeArr();
    for (auto& t : C.listTasks()) {
        Json o = Json::makeObj();
        o.set("id", Json::makeNum(t.id));
        o.set("name", Json::makeStr(t.name));
        o.set("platform", Json::makeStr(t.platform));
        o.set("mode", Json::makeStr(t.mode));
        o.set("keyword", Json::makeStr(t.keyword));
        o.set("interval", Json::makeNum(t.interval));
        o.set("enabled", Json::makeBool(t.enabled));
        o.set("count", Json::makeNum(t.count));
        o.set("lastRun", Json::makeNum((double)t.lastRun));
        tasks.push(o);
    }
    st.set("tasks", tasks);
    Json stream = Json::makeArr();
    for (auto& p : C.streamBuf) {
        Json o = Json::makeObj();
        o.set("platform", Json::makeStr(p.platform));
        o.set("title", Json::makeStr(p.title));
        o.set("author", Json::makeStr(p.author));
        o.set("sentiment", Json::makeStr(p.sentiment));
        o.set("time", Json::makeStr(p.time));
        o.set("id", Json::makeNum(p.id));
        o.set("url", Json::makeStr(p.url));
        o.set("clen", Json::makeNum((double)p.content.size()));
        stream.push(o);
    }
    st.set("stream", stream);
    Json alsOut = Json::makeArr();
    for (auto& a : C.listAlerts()) {
        Json o = Json::makeObj();
        o.set("id", Json::makeNum(a.id));
        o.set("platform", Json::makeStr(a.platform));
        o.set("title", Json::makeStr(a.title));
        o.set("author", Json::makeStr(a.author));
        o.set("sentiment", Json::makeStr(a.sentiment));
        o.set("note", Json::makeStr(a.note));
        o.set("time", Json::makeStr(a.time));
        o.set("url", Json::makeStr(a.url));
        o.set("severity", Json::makeNum(a.severity));
        o.set("url", Json::makeStr(a.url));
        o.set("content", Json::makeStr(a.content));
        alsOut.push(o);
    }
    st.set("alerts", alsOut);
    Json bms = Json::makeArr();
    for (auto& b : C.listBookmarks()) {
        Json o = Json::makeObj();
        o.set("id", Json::makeNum(b.id));
        o.set("name", Json::makeStr(b.name));
        o.set("url", Json::makeStr(b.url));
        o.set("platform", Json::makeStr(b.platform));
        o.set("parentId", Json::makeNum(b.parentId));
        o.set("isFolder", Json::makeBool(b.isFolder));
        o.set("sort", Json::makeNum(b.sort));
        bms.push(o);
    }
    st.set("bookmarks", bms);
    st.set("defaultTab", Json::makeStr(g_defaultTabUrl));  // 默认新标签页 URL（空=空白页）
    st.set("llmBase", Json::makeStr(g_llmBase));
    st.set("llmModel", Json::makeStr(g_llmModel));
    st.set("llmKey", Json::makeStr(g_llmKey));
    st.set("llmPrompt", Json::makeStr(g_llmPrompt));
    st.set("aiFilter", Json::makeBool(g_aiFilter));
    {
        std::string packed;
        for (auto& w : g_sensWords) packed += (packed.empty() ? "" : "\n") + w;
        st.set("sensWords", Json::makeStr(packed));
    }
    st.set("aiJudge", Json::makeBool(g_aiJudge));
    st.set("llmFilterPrompt", Json::makeStr(g_llmFilterPrompt));
    st.set("trEngine", Json::makeStr(g_trEngine));
    {
        Json chs = Json::makeArr();
        for (auto& c : AppCore::inst().listLlmChannels()) {
            Json o = Json::makeObj();
            o.set("id", Json::makeNum(c.id));
            o.set("name", Json::makeStr(c.name));
            o.set("base", Json::makeStr(c.base));
            o.set("model", Json::makeStr(c.model));
            o.set("models", Json::makeStr(c.models));
            o.set("keyMasked", Json::makeStr(c.key.empty() ? "" : (c.key.substr(0, 5) + "****" + c.key.substr(c.key.size() > 9 ? c.key.size() - 4 : c.key.size()))));
            o.set("hasKey", Json::makeBool(!c.key.empty()));
            o.set("isDefault", Json::makeBool(c.isDefault));
            chs.push(o);
        }
        st.set("llmChannels", chs);
    }
    st.set("aiGate", Json::makeStr(g_gateStatus));
    st.set("notifyOn", Json::makeBool(g_notifyOn));
    st.set("notifyMin", Json::makeNum(g_notifyMin));
    st.set("spoof", Json::makeNum(g_uaProfile));
    Json hist = Json::makeArr();
    for (auto& h : C.listHistory(200)) {
        Json o = Json::makeObj();
        o.set("id", Json::makeNum(h.id));
        o.set("url", Json::makeStr(h.url));
        o.set("title", Json::makeStr(h.title));
        o.set("platform", Json::makeStr(h.platform));
        o.set("time", Json::makeStr(h.time));
        hist.push(o);
    }
    st.set("history", hist);
    return st;
}

static void PushState() { SendPanel("refresh", BuildState()); }

// ---------------- 采集引擎（JS 提取 + 自动滚动） ----------------
static const wchar_t* kScrollJs = L"window.scrollBy({top: window.innerHeight*0.75, behavior:'smooth'}); true;";
// 提取 JS：过滤导航/广告/来源/时间/话题/短文本/重复
static const wchar_t* kExtractJs =
    L"(() => { const out = []; const seen = new Set();"
    L" const BAD = ['广告','推广','登录','注册','首页','精选','关注','私信','下载','安装','APP','客户端','隐私','条款','更多','反馈','帮助','设置','客服','免责','版权','备案','快捷','导航','菜单','协议','举报','谣言','曝光','营业执照','安备','人服证','有害信息','电子执照','不良信息','监督','热线','ICP','京公网','许可','证书','公安','来自','会员','网页版','稍后','弹幕','点赞','评论','转发','收藏','分享','投币','转载','直播','进入','展开','收起','签到','任务','福利','免费','领取','打开APP','立即','播放','时长','订阅','粉丝','添加','发布','上传','编辑','删除','复制','粘贴','搜索','发现','动态','消息','通知','创作','退出','查看详情','点击查看','了解更多','恢复','设定','预设','重置','默认值','清空','全部删除','友情链接','站点地图','加入我们','联系我们','关于我们','公司简介','版权声明','法律声明','用户协议','增值电信','出版物','网络文化','人力资源','招商','加盟','开放平台','创作者平台','企业认证','数据平台','剪映','轻颜','火山引擎','小时前','分钟前','天前','读屏','AI抖音','充钻石','小游戏','放映厅','icon','avatar','logo','头像','昵称','抖音号','二维码','扫描'];"
    L" const isFooter = el => { if (el.closest('footer')) return true; const r = el.getBoundingClientRect(); const sh = document.body ? document.body.scrollHeight : 0; return sh > 2000 && r.top + r.height > sh * 0.94 && r.height < 60; };"
    L" const isTop = el => { const r = el.getBoundingClientRect(); return r.top >= 0 && r.top < 130; };"
    L" const isTime = t => /昨天|前天|\\d+小时前|\\d+分钟前|\\d{2}:\\d{2}|^\\d{2}-\\d{2}$|[·•]? *[0-9]+月[0-9]+日/.test(t);"
    L" const badUrl = u => { if (!u) return false; return /\\/user\\/|\\/search\\/|\\/login|\\/download|\\/semi\\/|javascript:/i.test(u); };"
    L" const inProfile = e => { try { return !!(e.closest && e.closest('a[href*=\"/user/\"]')); } catch (x) { return false; } };"
    L" const NAMES = new Set();"
    L" document.querySelectorAll('a[href*=\"/user/\"]').forEach(a => { const s=(a.innerText||'').replace(/\\s+/g,' ').trim(); if (s && s.length<=20) NAMES.add(s); });"
    L" document.querySelectorAll('img[alt]').forEach(e => { const s=(e.getAttribute('alt')||'').trim(); if (s && s.length<=20) NAMES.add(s); });"
    L" const likelyTitle = t => PL !== 'douyin' || t.length >= 14 || /[#\uff0c\u3002\uff01\uff1f,.!?]/.test(t);"
    L" const PL = window.__ME_PLAT || '';"
    L" const isBad = t => BAD.some(b => t.indexOf(b) >= 0) || t.length < 3 || t.length > 300 || isTime(t)"
    L" || /^#.*#$/.test(t) || /^来自/.test(t)"
    L" || (!/[\\u4e00-\\u9fa5]/.test(t) && PL !== 'douyin')"
    L" || /^[\\d\\s\\[\\]（）()\\/\\-—|:：.。·#@]+$/.test(t)"
    L" || /^\\d+(\\.\\d+)?万?\\s*$/.test(t);"
    L" document.querySelectorAll('a[href]').forEach(a => { if (isFooter(a) || isTop(a)) return; if (badUrl(a.href)) return;"
    L"   let t = (a.innerText || '').replace(/\\s+/g,' ').trim();"
    L"   if (isBad(t)) {"
    L"     let best = '';"
    L"     a.querySelectorAll('div,span,p').forEach(e => {"
    L"       if (e.children.length) return;"
    L"       const s = (e.innerText || '').replace(/\\s+/g,' ').trim();"
    L"       if (s.length >= 3 && s.length <= 60 && s.length > best.length && !isBad(s)) best = s;"
    L"     });"
    L"     if (best) t = best;"
    L"   }"
    L"   if (NAMES.has(t)) return;"
    L"   if (!isBad(t) && !seen.has(t)) { seen.add(t); out.push({t, u:a.href, a:''}); }"
    L" });"
    L" document.querySelectorAll('img[alt]').forEach(e => {"
    L"   const pa0 = e.closest ? e.closest('a') : null; if (pa0 && badUrl(pa0.href)) return; if (inProfile(e)) return;"
    L"   let t = (e.getAttribute('alt')||'').replace(/\\s+/g,' ').trim();"
    L"   if (!t) return;"
    L"   if (NAMES.has(t)) return;"
    L"   const gm = t.match(/^(.*?)[-—–_ ]*图\\d*$/);"
    L"   if (gm && gm[1].trim().length >= 6) { if (seen.has(gm[1].trim())) return; t = gm[1].trim(); }"
    L"   if (t.length >= 3 && t.length <= 60 && !isBad(t) && !seen.has(t))"
    L"     { const pa = e.closest('a'); seen.add(t); out.push({t, u: pa ? pa.href : '', a:''}); }"
    L" });"
    L" document.querySelectorAll('[title]').forEach(e => {"
    L"   const t = (e.getAttribute('title')||'').trim();"
    L"   if (!isBad(t) && !seen.has(t)) { seen.add(t); out.push({t, u:'', a:''}); }"
    L" });"
    L" const linkOf = e => { let n = e; for (let i=0; n && i<5; i++, n=n.parentElement) { const a = n.querySelector ? n.querySelector('a[href]') : null; if (a) { const h=a.href||''; if (h.indexOf('http')===0 && h.indexOf('javascript')!==0) return h; } } return ''; };"
    L" (document.querySelectorAll('div,span,p,h1,h2,h3') || []).forEach(e => {"
    L"   if (inProfile(e)) return;"
    L"   const r0 = e.getBoundingClientRect(); if (r0.top >= 0 && r0.top < 130) return;"
    L"   const own = (e.innerText || '').replace(/\\s+/g,' ').trim(); if (!own) return;"
    L"   if (e.children.length && own.length < 15) return;"
    L"   const s = own;"
    L"     if (NAMES.has(s)) return;"
    L"     if (s.length >= 4 && s.length <= 300 && !isBad(s) && likelyTitle(s) && !isFooter(e) && !seen.has(s))"
    L"       { seen.add(s); out.push({t:s, u: linkOf(e), a:''}); }"
    L" });"
    L" return JSON.stringify(out); })()";

static std::string g_browsePlatform;
static std::string g_extractPlatform;  // 当前提取来源标签的平台标记
static std::function<void(const std::string& jsonResult)> g_extractCb;

// 页面滚动监听：用户/自动滚动停止后通知 C++ 提取（手动浏览也能进实时信息流）
static const wchar_t* kScrollWatchJs =
    L"(function(){ let t=null; const fire=()=>{ try{ if(window.chrome&&chrome.webview){"
    L" chrome.webview.postMessage(JSON.stringify({cmd:'page_scroll'})); } }catch(e){} };"
    L" window.addEventListener('scroll',()=>{ if(t)clearTimeout(t); t=setTimeout(fire,1200); },{passive:true});"
    L" document.addEventListener('scroll',()=>{ if(t)clearTimeout(t); t=setTimeout(fire,1200); },{passive:true,capture:true});"
    L" let sig=-1; setInterval(()=>{ try{ let m=0; const d=document.scrollingElement||document.documentElement;"
    L" if(d&&d.scrollTop>m)m=d.scrollTop; const all=document.querySelectorAll('div,main,section,article');"
    L" for(let i=0;i<all.length;i++){const e=all[i]; if(e.scrollHeight>e.clientHeight+100&&e.scrollTop>m)m=e.scrollTop;}"
    L" m=Math.round(m); if(sig>=0&&m!==sig){ if(t)clearTimeout(t); t=setTimeout(fire,1200);} sig=m; }catch(e){} },1500); })();";

// ===== 抖音数据接口嗅探（document-start 注入，推荐流/搜索页「每条不漏」的关键）=====
// 抖音网页端的 feed/搜索接口返回 JSON，含 aweme_list[]，每项都有 aweme_id / desc / author.nickname。
// 只要客户端请求过，我们就入库一条（真视频链接），与滚动速度、DOM 复用、是否在视口内完全无关。
// 嗅探脚本放在 panel/feed_sniff.js（便于 node --check 校验，避免 MSVC 字面量转义地狱）
static std::wstring FeedSniffJs() {
    static std::wstring cache;
    if (!cache.empty()) return cache;
    wchar_t exe[MAX_PATH] = {};
    GetModuleFileNameW(nullptr, exe, MAX_PATH);
    std::wstring dir(exe);
    size_t sl = dir.find_last_of(L"\\/");
    dir = (sl != std::wstring::npos) ? dir.substr(0, sl + 1) : L"";
    std::wstring path = dir + L"panel/feed_sniff.js";   // 正斜杠：Windows API 同样接受，避开转义坑
    FILE* f = _wfopen(path.c_str(), L"rb");
    if (!f) { MobileDebug("sniff: panel\\feed_sniff.js 读取失败"); return cache; }
    std::string js;
    char buf[4096];
    size_t n;
    while ((n = fread(buf, 1, sizeof(buf), f)) > 0) js.append(buf, n);
    fclose(f);
    cache = u8to16(js);
    MobileDebug(("sniff: loaded " + std::to_string(js.size()) + " bytes").c_str());
    return cache;
}

// 采集成功率 → 面板（采集有新增时延迟 600ms 推一次，3s 防抖，避免每条都查库）
static const wchar_t* kLoginWallJs =
    L"(()=>{try{"
    L"const b=document.body?document.body.innerText:'';const t=b.slice(0,4000);"
    L"const hint=(/扫码登录|请先登录|登录后查看|立即登录|登录\\/注册|登录后即可/.test(t))?1:0;"
    L"let overlay=0;"
    L"const els=document.querySelectorAll('[class*=login],[id*=login],[class*=Login]');"
    L"for(const e of els){const r=e.getBoundingClientRect();"
    L"if(r.width>innerWidth*0.3&&r.height>innerHeight*0.25&&r.width>200){overlay=1;break;}}"
    L"const shortPage=t.replace(/\\s/g,'').length<600?1:0;"
    L"const wall=(hint&&(overlay||shortPage))?1:0;"
    L"return JSON.stringify({wall:wall,hint:hint,overlay:overlay,short:shortPage});"
    L"}catch(e){return JSON.stringify({wall:0,hint:0,overlay:0,short:0});}})()";

// 登录墙检测：识别「扫码登录/请先登录 + 大面积浮层」→ 记日志 + 统计 login 通道 + 通知面板
static void ProbeLoginWall(ICoreWebView2* wv, const std::string& platform) {
    if (!wv || platform.empty()) return;
    wv->ExecuteScript(kLoginWallJs, Make<ScriptHandler>([platform](HRESULT hr, const std::wstring& res) {
        if (FAILED(hr) || res.empty()) return;
        std::string raw = u16to8(res);
        if (raw.size() > 1 && raw.front() == '"' && raw.back() == '"') {   // ExecuteScript 返回带引号的 JSON 字符串
            std::string unq;
            for (size_t i = 1; i + 1 < raw.size(); i++) {
                if (raw[i] == '\\' && i + 2 < raw.size()) { i++; unq += raw[i]; } else unq += raw[i];
            }
            raw = unq;
        }
        Json j = Json::parse(raw);
        const Json* wall = j.get("wall");
        if (!wall || wall->num == 0) return;
        const Json* ov = j.get("overlay");
        MobileDebug(("login-wall: plat=" + platform + " overlay=" + std::to_string((int)(ov ? ov->num : 0))).c_str());
        AppCore::inst().bumpIngest(platform, "login", "seen");
        AppCore::inst().bumpIngest(platform, "login", "rejected");
        Json m = Json::makeObj();
        m.set("platform", Json::makeStr(platform));
        m.set("name", Json::makeStr(u16to8(PlatZh(platform))));
        SendPanel("login_wall", m);
    }).Get());
}

static void PushKeywordList() {
    auto& C = AppCore::inst();
    Json all = Json::makeArr();
    for (auto& k : C.listKeywords()) {
        Json o = Json::makeObj();
        o.set("id", Json::makeNum(k.id));
        o.set("word", Json::makeStr(k.word));
        o.set("type", Json::makeStr(k.type));
        o.set("platform", Json::makeStr(k.platform));
        o.set("sev", Json::makeNum(k.sev));
        o.set("enabled", Json::makeBool(k.enabled));
        all.push(o);
    }
    SendPanel("kw", all);
}

static void PushIngestRates() {
    Json arr = Json::makeArr();
    for (auto& r : AppCore::inst().listIngestRates(true)) {
        Json o = Json::makeObj();
        o.set("platform", Json::makeStr(r.platform));
        o.set("source", Json::makeStr(r.source));
        o.set("seen", Json::makeNum(r.seen));
        o.set("stored", Json::makeNum(r.stored));
        o.set("rejected", Json::makeNum(r.rejected));
        o.set("dupe", Json::makeNum(r.dupe));
        o.set("rate", Json::makeNum(r.seen > 0 ? (r.stored * 100.0 / r.seen) : 0.0));
        arr.push(o);
    }
    SendPanel("ingest_rates", arr);
}
static void ScheduleIngestPush() {
    static DWORD s_lastPush = 0;
    DWORD now = GetTickCount();
    if (now - s_lastPush < 3000) return;
    s_lastPush = now;
    if (g_hwnd) SetTimer(g_hwnd, ID_INGEST_PUSH_TIMER, 600, nullptr);
}

static void NotifyStreamUpdate();   // 定义见 RefreshStreamList 上方
static std::string Utf8TruncBytes(const std::string& s, size_t cap);   // UTF-8 安全截断（定义在后）

// 接口条目 → 逐条入库
static void RbOnSniffItems(const std::string& msg) {
    if (!g_streamEnabled) return;
    Json j = Json::parse(msg);
    if (j.type == Json::STR) j = Json::parse(j.str);              // 消息是字符串化的 JSON
    const Json* arr = nullptr;
    if (j.type == Json::OBJ) arr = j.get("items");
    if (!arr || arr->type != Json::ARR) return;
    auto& C = AppCore::inst();
    // 平台：默认抖音（老消息无 platform 字段）；小红书/快手走同一通道，item 自带 u=页面地址
    std::string plat = "douyin";
    if (const Json* pf = (j.type == Json::OBJ ? j.get("platform") : nullptr)) if (!pf->str.empty()) plat = pf->str;
    int stored = 0;
    for (auto& it : arr->arr) {
        const Json* id = it.get("id");
        const Json* d  = it.get("d");
        const Json* n  = it.get("n");
        const Json* pu = it.get("u");     // 小红书/快手：接口不给 id 或需要页面地址时直接带
        const Json* tk = it.get("t");     // 小红书 xsec_token（没有它笔记打不开）
        if ((!id || id->str.size() < 6) && !(pu && pu->str.size() > 12)) continue;
        std::string desc = d ? d->str : "";
        std::string nick = n ? n->str : "";
        std::string title = desc.empty()
            ? ((nick.empty() ? ("视频 " + (id ? id->str : std::string(""))) : (nick + " 的视频")))
            : Utf8TruncBytes(desc, 120);   // 按字符边界截断（原来 substr 会切半个汉字）
        std::string url = (pu && pu->str.size() > 12)
            ? pu->str
            : ("https://www.douyin.com/video/" + (id ? id->str : std::string("")));
        if (tk && !tk->str.empty() && url.find("xsec_token=") == std::string::npos)
            url += (url.find('?') == std::string::npos ? "?" : "&") + std::string("xsec_token=") + tk->str + "&xsec_source=pc_feed";
        std::string block = desc;
        if (!nick.empty()) block += std::string(block.empty() ? "" : "\n") + "[作者] " + nick;
        block += "\n[链接] " + url;
        if (const Json* dg = it.get("dg")) if (dg->num > 0) block += "\n[点赞] " + std::to_string((long long)dg->num);
        if (const Json* cm = it.get("cm")) if (cm->num > 0) block += "  [评论数] " + std::to_string((long long)cm->num);
        C.bumpIngest(plat, "sniff", "seen");
        bool nw = false;
        if (C.appendContent(plat, title, url, block, nullptr, &nw)) {
            if (nw) { stored++; C.bumpIngest(plat, "sniff", "stored"); }
            else C.bumpIngest(plat, "sniff", "dupe");
        } else {
            C.bumpIngest(plat, "sniff", "rejected");   // 入库校验/质量闸门拦下 → 归因，不留"无声缺口"
            MobileDebug(("sniff-reject: plat=" + plat + " blk=" + std::to_string((int)block.size()) +
                         " t=" + title.substr(0, 40) + " u=" + url.substr(0, 90) +
                         " why=" + C.lastIngestReason()).c_str());
        }
    }
    if (stored) {
        MobileDebug(("sniff: items=" + std::to_string((int)arr->arr.size()) +
                     " stored=" + std::to_string(stored)).c_str());
        PushState();
        NotifyStreamUpdate();          // 关键：刷新右栏实时信息（否则右栏不更新）
        ScheduleIngestPush();
    }
}

// 评论接口嗅探结果 → 追加到对应视频记录（同一 url 累积到全文）
static void RbOnSniffComments(const std::string& msg) {
    if (!g_streamEnabled) return;
    Json j = Json::parse(msg);
    if (j.type == Json::STR) j = Json::parse(j.str);
    if (j.type != Json::OBJ) return;
    const Json* id = j.get("id");
    const Json* arr = j.get("items");
    if (!id || id->str.size() < 6 || !arr || arr->type != Json::ARR) return;
    std::string url = "https://www.douyin.com/video/" + id->str;
    auto& C = AppCore::inst();
    std::string block;
    for (auto& c : arr->arr) {
        const Json* t = c.get("t");
        const Json* u = c.get("u");
        if (!t || t->str.empty()) continue;
        block += (u && !u->str.empty() ? ("[" + u->str + "] ") : std::string("[评论] ")) + t->str + "\n";
        if (block.size() > 6000) break;
    }
    if (block.empty()) return;
    if (C.appendContent("douyin", "", url, block)) {
        MobileDebug(("sniff-comments: video=" + id->str + " len=" + std::to_string((int)block.size())).c_str());
        NotifyStreamUpdate();
    }
}

// ==================== 网络响应嗅探（借鉴 MediaCrawler 的思路：不自己发请求，直接复用页面自身的接口流量）====================
// MediaCrawler 的做法：Playwright 保留登录态 → page.evaluate 借页面 JS 生成 a_bogus/msToken → 自己发 API 请求。
// 它必须自己发请求，所以要做签名/代理/限速。我们本身就是浏览器，页面已经签好名发出了请求 ——
// 只要在「响应层」把每一个 JSON 响应都读出来，就等价于拿到全量数据，且零额外请求（反爬风险最低）。
// 这一层用 WebView2 原生 add_WebResourceResponseReceived，页面 JS 无法绕过（fetch/XHR/beacon/prefetch 全覆盖）。
class WebResRecvHandler : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
                            ICoreWebView2WebResourceResponseReceivedEventHandler> {
    std::function<HRESULT(ICoreWebView2*, ICoreWebView2WebResourceResponseReceivedEventArgs*)> f;
public:
    explicit WebResRecvHandler(std::function<HRESULT(ICoreWebView2*, ICoreWebView2WebResourceResponseReceivedEventArgs*)> fn)
        : f(std::move(fn)) {}
    HRESULT STDMETHODCALLTYPE Invoke(ICoreWebView2* w, ICoreWebView2WebResourceResponseReceivedEventArgs* a) override {
        return f(w, a);
    }
};
class WebResContentHandler : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
                            ICoreWebView2WebResourceResponseViewGetContentCompletedHandler> {
    std::function<HRESULT(HRESULT, IStream*)> f;
public:
    explicit WebResContentHandler(std::function<HRESULT(HRESULT, IStream*)> fn) : f(std::move(fn)) {}
    HRESULT STDMETHODCALLTYPE Invoke(HRESULT r, IStream* s) override { return f(r, s); }
};

static std::string ReadStreamAll(IStream* s, size_t maxBytes) {
    std::string out;
    if (!s) return out;
    char buf[8192];
    while (out.size() < maxBytes) {
        ULONG n = 0;
        if (FAILED(s->Read(buf, (ULONG)sizeof(buf), &n)) || n == 0) break;
        out.append(buf, n);
    }
    return out;
}

// 只关心可能承载内容的 JSON 接口（图片/CSS/JS/埋点不读）
static bool IsApiJsonUrl(const std::wstring& u) {
    static const wchar_t* kHints[] = {
        L"/aweme/", L"/xhs/", L"xiaohongshu", L"/api/sns/web", L"/weibo", L"/statuses/",
        L"bilibili", L"/x/web-interface/", L"zhihu", L"/api/v4/", L"toutiao", L"/api/pc/",
        L"kuaishou", L"/rest/", L"/feed", L"/search", L"/comment", L"/detail", L"/recommend"
    };
    if (u.size() > 900) return false;
    // 图片/样式/脚本/字体等静态资源：即使路径里带 /aweme/（如头像 CDN）也要排除
    static const wchar_t* kSkip[] = { L".jpeg", L".jpg", L".png", L".webp", L".gif", L".css",
                                      L".js?", L".svg", L".woff", L".mp4", L".m4s", L".ts?" };
    for (auto h : kSkip) if (u.find(h) != std::wstring::npos) return false;
    for (auto h : kHints) if (u.find(h) != std::wstring::npos) return true;
    return false;
}

// 平台 → 可点击链接（拿不到就留空，面板会按标题搜索）
// 接口返回的 URL 常常是 API 地址（如 api.zhihu.com/questions/<id>），
// 这种点开是 JSON 或直接 404 —— 统一改写成浏览器能正常打开的页面地址。
static std::string NormalizeLink(const std::string& plat, std::string u) {
    if (u.empty()) return u;
    auto repl = [&](const std::string& from, const std::string& to) {
        if (u.find(from) != std::string::npos) { u = to + u.substr(u.find(from) + from.size()); return true; }
        return false;
    };
    if (u.find("api.zhihu.com/questions/") != std::string::npos) { repl("api.zhihu.com/questions/", "https://www.zhihu.com/question/"); }
    else if (u.find("api.zhihu.com/answers/") != std::string::npos) { repl("api.zhihu.com/answers/", "https://www.zhihu.com/answer/"); }
    else if (u.find("zhihu.com/api/v4/questions/") != std::string::npos) { repl("zhihu.com/api/v4/questions/", "https://www.zhihu.com/question/"); }
    else if (u.find("zhihu.com/api/v4/answers/") != std::string::npos) { repl("zhihu.com/api/v4/answers/", "https://www.zhihu.com/answer/"); }
    else if (u.find("toutiao.com/group/") != std::string::npos) { repl("toutiao.com/group/", "https://www.toutiao.com/article/"); }
    else if (u.find("api.bilibili.com/") != std::string::npos) { u.clear(); }   // B站接口地址没有页面
    // 小红书：没有 xsec_token 的 /explore/<id> 打不开 → 丢弃，让面板按标题搜索
    if (plat == "xiaohongshu" && u.find("xiaohongshu.com/explore/") != std::string::npos &&
        u.find("xsec_token=") == std::string::npos) u.clear();
    // 去掉跟踪参数碎片
    for (auto k : { "?track_id=", "&track_id=", "?trackid=", "&trackid=" }) {
        size_t p = u.find(k);
        if (p != std::string::npos) { u = u.substr(0, p); break; }
    }
    return u;
}

static std::string NetUrlFor(const std::string& plat, const std::string& id) {
    if (id.empty() || id.size() < 4 || id.size() > 64) return "";
    for (unsigned char c : id) if (!isalnum(c) && c != '_' && c != '-') return "";
    if (plat == "douyin")    return "https://www.douyin.com/video/" + id;
    if (plat == "bilibili")  return "https://www.bilibili.com/video/" + id;
    if (plat == "weibo")     return "https://m.weibo.cn/detail/" + id;
    if (plat == "xiaohongshu") return "";   // 小红书 /explore/<id> 无 xsec_token 必现"页面不存在"，留空由面板按标题搜索；带 token 的直链由 L1 视觉层从 <a href> 拿到
    if (plat == "kuaishou")  return "https://www.kuaishou.com/short-video/" + id;
    if (plat == "toutiao")   return "https://www.toutiao.com/article/" + id + "/";
    if (plat == "zhihu")     return "https://www.zhihu.com/question/" + id;
    return "";
}

struct NetItem { std::string id, title, author, url, tok; };

struct NetCtx { std::string tok, url; };   // 从父级继承：xsec_token / 直链常在外层，标题在内层

static void NetWalkItems(const Json& v, const std::string& plat, std::vector<NetItem>& out, int depth, NetCtx ctx) {
    if (depth > 6 || out.size() >= 400) return;
    if (v.type == Json::ARR) {
        for (auto& x : v.arr) NetWalkItems(x, plat, out, depth + 1, ctx);
        return;
    }
    if (v.type != Json::OBJ) return;
    auto sval = [&](const char* k) -> std::string {
        const Json* p = v.get(k);
        return (p && p->type == Json::STR) ? p->str : std::string();
    };
    // 本层若有 token/直链，传给子孙（小红书笔记：xsec_token 在 item 外层，标题在 note_card 内层）
    {
        std::string tk = sval("xsec_token");
        if (tk.empty()) tk = sval("xsecToken");
        if (!tk.empty()) ctx.tok = tk;
        for (auto k : { "share_url", "note_url", "arcurl", "web_url", "article_url", "scheme", "url" }) {
            std::string t = sval(k);
            if (t.rfind("http", 0) == 0 && t.size() <= 800) { ctx.url = t; break; }
        }
    }
    std::string id;
    for (auto k : { "aweme_id", "note_id", "bvid", "mid", "item_id", "content_id", "group_id", "doc_id", "id" }) {
        std::string t = sval(k);
        if (!t.empty()) { id = t; break; }
    }
    if (id.empty()) {
        const Json* n = v.get("id");
        if (n && n->type == Json::NUM) id = std::to_string((long long)n->num);
    }
    std::string title;
    for (auto k : { "desc", "title", "text_raw", "text", "display_title", "content", "excerpt", "abstract" }) {
        std::string t = sval(k);
        if (t.size() >= 6) { title = t; break; }
    }
    std::string author;
    for (auto k : { "nickname", "screen_name", "name", "unique_id" }) {
        std::string t = sval(k);
        if (!t.empty()) { author = t; break; }
    }
    if (author.empty()) {
        for (auto k : { "author", "user", "owner" }) {
            const Json* a = v.get(k);
            if (a && a->type == Json::OBJ) {
                for (auto kk : { "nickname", "screen_name", "name" }) {
                    const Json* p = a->get(kk);
                    if (p && p->type == Json::STR && !p->str.empty()) { author = p->str; break; }
                }
            }
            if (!author.empty()) break;
        }
    }
    // 接口里自带的可点击链接优先（小红书必须带 xsec_token 才能打开，B站 arcurl 同理）
    std::string directUrl = ctx.url;
    for (auto k : { "share_url", "note_url", "arcurl", "web_url", "article_url", "scheme", "url" }) {
        std::string t = sval(k);
        if (t.rfind("http", 0) == 0 && t.size() <= 800) { directUrl = t; break; }
    }
    std::string tok = ctx.tok;
    { std::string t2 = sval("xsec_token"); if (!t2.empty()) tok = t2; else { t2 = sval("xsecToken"); if (!t2.empty()) tok = t2; } }
    if (!title.empty() && !id.empty()) {
        for (auto& c : title) if ((unsigned char)c < 0x20) c = ' ';
        out.push_back({ id, Utf8TruncBytes(title, 160), author, directUrl, tok });   // 字符边界截断，避免半个汉字入库存
    }
    // 继续往子节点找（列表常嵌在 data/items/list 里）
    for (auto& kv : v.obj) NetWalkItems(kv.second, plat, out, depth + 1, ctx);
}

// 一个 JSON 响应体 → 逐条入库
static void NetOnJsonBody(const std::string& body, const std::string& platHint) {
    if (!g_streamEnabled) return;
    if (body.size() < 40 || body.size() > 3 * 1024 * 1024) return;
    if (body.find('{') == std::string::npos) return;
    Json j = Json::parse(body);
    if (j.type != Json::OBJ && j.type != Json::ARR) return;
    std::vector<NetItem> items;
    NetWalkItems(j, platHint, items, 0, NetCtx{});
    if (items.empty()) return;
    auto& C = AppCore::inst();
    int stored = 0;
    for (auto& it : items) {
        std::string url = NormalizeLink(platHint, it.url);          // 接口自带直链优先（并归一化）
        if (url.empty()) url = NetUrlFor(platHint, it.id);
        // 小红书：没有 xsec_token 的 /explore/<id> 打开会提示「笔记不存在」，带上 token 才能进
        if (!it.tok.empty() && url.find("xiaohongshu.com") != std::string::npos &&
            url.find("xsec_token=") == std::string::npos) {
            url += (url.find('?') == std::string::npos ? "?" : "&");
            url += "xsec_token=" + it.tok + "&xsec_source=pc_feed";
        }
        std::string block = it.title;
        if (!it.author.empty()) block += "\n[作者] " + it.author;
        if (!url.empty()) block += "\n[链接] " + url;
        { std::string p4s = platHint.empty() ? "generic" : platHint;
          C.bumpIngest(p4s, "net", "seen");
          bool nw = false;
          if (C.appendContent(p4s, it.title, url, block, nullptr, &nw)) {
              if (nw) { stored++; C.bumpIngest(p4s, "net", "stored"); }
              else C.bumpIngest(p4s, "net", "dupe");
          } else {
              C.bumpIngest(p4s, "net", "rejected");
              MobileDebug(("net-reject: plat=" + p4s + " blk=" + std::to_string((int)block.size()) +
                           " t=" + it.title.substr(0, 40) + " u=" + url.substr(0, 90)).c_str());
          } }
    }
    if (stored) {
        MobileDebug(("net-sniff: plat=" + platHint + " items=" + std::to_string((int)items.size()) +
                     " stored=" + std::to_string(stored)).c_str());
        PushState();
        NotifyStreamUpdate();          // 关键：刷新右栏实时信息
        ScheduleIngestPush();
    }
}

// 注册到每个标签的 WebView2（页面 JS 无法绕过）
static void HookNetworkSniffer(ICoreWebView2* wv, int tabId) {
    if (!wv) return;
    ComPtr<ICoreWebView2_2> wv2;
    if (FAILED(wv->QueryInterface(IID_PPV_ARGS(&wv2))) || !wv2) {
        MobileDebug("net-sniff: ICoreWebView2_2 不可用，跳过网络层嗅探");
        return;
    }
    wv2->add_WebResourceResponseReceived(
        Make<WebResRecvHandler>([](ICoreWebView2*, ICoreWebView2WebResourceResponseReceivedEventArgs* a) -> HRESULT {
            ComPtr<ICoreWebView2WebResourceRequest> req;
            if (FAILED(a->get_Request(&req)) || !req) return S_OK;
            LPWSTR uri = nullptr;
            req->get_Uri(&uri);
            std::wstring u = uri ? uri : L"";
            CoTaskMemFree(uri);
            static int seenEv = 0, seenHit = 0;
            seenEv++;
            if (seenEv <= 20) MobileDebug(("net-sniff: ev#" + std::to_string(seenEv) + " uri=" + u16to8(u).substr(0, 120)).c_str());
            if (!IsApiJsonUrl(u)) return S_OK;
            if (++seenHit <= 200) MobileDebug(("net-sniff: hit " + u16to8(u).substr(0, 120)).c_str());
            ComPtr<ICoreWebView2WebResourceResponseView> view;
            if (FAILED(a->get_Response(&view)) || !view) return S_OK;
            std::wstring urlCopy = u;
            view->GetContent(Make<WebResContentHandler>(
                [urlCopy](HRESULT hr, IStream* stream) -> HRESULT {
                    static int diag = 0;
                    if (!stream || FAILED(hr)) {
                        if (diag++ < 5) MobileDebug(("net-sniff: getcontent fail hr=" + std::to_string((int)hr) +
                                                    " stream=" + std::to_string(stream ? 1 : 0)).c_str());
                        return S_OK;
                    }
                    std::string body = ReadStreamAll(stream, 3 * 1024 * 1024);
                    if (diag++ < 5) MobileDebug(("net-sniff: body=" + std::to_string((int)body.size()) + " bytes").c_str());
                    if (body.empty()) return S_OK;
                    if (body[0] != '{' && body[0] != '[') return S_OK;   // HTML/JS 一律不要
                    std::string lower;
                    for (auto c : u16to8(urlCopy)) lower += (char)tolower((unsigned char)c);
                    std::string plat;
                    if (lower.find("douyin") != std::string::npos) plat = "douyin";
                    else if (lower.find("bilibili") != std::string::npos) plat = "bilibili";
                    else if (lower.find("weibo") != std::string::npos) plat = "weibo";
                    else if (lower.find("xiaohongshu") != std::string::npos) plat = "xiaohongshu";
                    else if (lower.find("zhihu") != std::string::npos) plat = "zhihu";
                    else if (lower.find("toutiao") != std::string::npos) plat = "toutiao";
                    else if (lower.find("kuaishou") != std::string::npos) plat = "kuaishou";
                    else plat = g_extractPlatform;
                    if (!plat.empty()) NetOnJsonBody(body, plat);
                    return S_OK;
                }).Get());
            return S_OK;
        }).Get(), nullptr);
    MobileDebug(("net-sniff: hooked tab " + std::to_string(tabId)).c_str());
}

static BrowserTab* ActiveTab() {
    if (g_activeTab >= 0 && g_activeTab < (int)g_tabs.size()) return &g_tabs[g_activeTab];
    return nullptr;
}

// 采集链路诊断：仅当环境变量 MEB_TRACE_EXTRACT=1 时输出（现场排查"刷了页却没进实时信息"）
static void XTrace(const char* fmt, ...) {
    static int on = -1;
    if (on < 0) { const char* e = getenv("MEB_TRACE_EXTRACT"); on = (e && e[0] == '1') ? 1 : 0; }
    if (!on) return;
    char buf[600];
    va_list ap;
    va_start(ap, fmt);
    _vsnprintf_s(buf, sizeof(buf), _TRUNCATE, fmt, ap);
    va_end(ap);
    MobileDebug((std::string("xtrace| ") + buf).c_str());
}

static void ExtractFromPage(ICoreWebView2* wv) {
    if (!wv || !g_extractCb) return;
    // 注入当前平台（douyin 等放宽提取规则：短视频短标题/无中文标题）
    std::wstring js = L"window.__ME_PLAT='" + u8to16(g_extractPlatform) + L"';" + kExtractJs;
    XTrace("extract start plat=%s js=%d bytes", g_extractPlatform.c_str(), (int)js.size());
    wv->ExecuteScript(js.c_str(),
        Make<ScriptHandler>([](HRESULT hr, const std::wstring& jsonResult) {
            std::string r = u16to8(jsonResult);
            XTrace("extract script done hr=0x%08X raw=%d bytes head=%.160s", (unsigned)hr, (int)r.size(), r.c_str());
            if (g_extractCb) g_extractCb(jsonResult.empty() ? "[]" : u16to8(jsonResult));
        }).Get());
}

// 广告链接/广告文本特征判定（过滤词或广告链接 → 不入信息流）
static bool IsAdLink(const std::string& s) {
    if (s.empty()) return false;
    static const char* adHints[] = {
        "/ads", "/ad/", "ad_", "-ad-", "adid=", "click?ad", "/union", "union.", "promotion",
        "banner", "track/click", "redirect?url", "/spm=", "推广", "淘宝客", "券", "返利",
        "赚佣", "广告位", "招商加盟", "免费领取", "加微信", "加V", "vx:", "加q", "抽奖送"
    };
    for (auto h : adHints)
        if (s.find(h) != std::string::npos) return true;
    return false;
}

// 从网页 URL 推断平台标记：已知平台域名 → 标准 id（douyin 等）；未知 → 域名（81.cn），代替笼统"通用"


static void LlmAskAsync(int kind, int id, const std::string& sys, const std::string& user);
static void AiFlushFiltered(int seq, bool ok, const std::string& text);
static void AiGatePush(const std::string& pl, const std::string& ti, const std::string& au,
                         const std::string& ur, bool fromDrop, int kwSev = 0);
static void JudgeAlertDone(int alertId, bool ok, const std::string& text);
static void AnalyzeDone(int id, bool ok, const std::string& text);
// 提取结果噪声判定：UI 分隔符/相对时间/导航标签/纯符号 → 丢弃（避免「· 1周前」这类被当标题）
static bool IsJunkTitle(const std::string& t) {
    std::string x;
    for (char c : t) { if (c != ' ') x.push_back(c); }
    if (x.size() < 2) return true;
    // 「·」「•」「—」「|」「-」等 UI 分隔/装饰开头（中文标点为多字节 UTF-8，不能用单字节比较）
    if ((unsigned char)x[0] == 0xC2 && x.size() >= 2 && (unsigned char)x[1] == 0xB7) return true;   // 中点 ·
    if ((unsigned char)x[0] == 0xE2 && x.size() >= 3 && (unsigned char)x[1] == 0x80 &&
        ((unsigned char)x[2] == 0xA2 || (unsigned char)x[2] == 0x94)) return true;                 // 圆点 • / 破折 —
    if (x[0] == '|' || x[0] == '-' || x[0] == '+') return true;
    static const char* labels[] = { "搜索", "登录", "注册", "关注", "推荐", "首页", "热门", "直播", "同城",
                                    "朋友", "我的", "更多", "展开", "收起", "置顶", "广告", "下载", "客户端",
                                    "反馈", "设置", "分享", "收藏", "评论", "全选", "综合", "视频", "用户" };
    for (auto l : labels) if (x == l) return true;
    bool alldig = true;
    for (unsigned char c : x) {
        if (!(c >= '0' && c <= '9') && c != '.' && c != '%' && c != '-') { alldig = false; break; }
    }
    if (alldig) return true;
    // 相对时间：刚刚 / 3分钟前 / 1周前 / 昨天 / 前天 / 09-10
    if (x.find("前") != std::string::npos && x.size() <= 8) {
        bool hasDigit = false;
        for (char c : x) if (c >= '0' && c <= '9') hasDigit = true;
        if (hasDigit || x == "刚刚" || x == "昨天" || x == "前天") return true;
    }
    if (x == "刚刚" || x == "昨天" || x == "前天") return true;
    // 页脚/备案/版权类文本不是标题（"京ICP备16016397号-3"、"©2024 xxx"）
    if (x.size() <= 32) {
        static const char* foot[] = { "ICP备", "ICP证", "备案", "版权", "©", "Copyright", "客服",
                                      "举报", "营业执照", "违法和不良信息", "网安备", "公网安备" };
        for (auto f : foot) if (x.find(f) != std::string::npos) return true;
    }
    return false;
}

// 「纯时间/进度」型文本：00:01 / 02:00、03:13、1:02:03、00:00/00:30 等 —— 不能当标题
static bool LooksLikeProgressTitle(const std::string& t) {
    std::string x;
    for (char c : t) { if (c != ' ' && c != '	') x.push_back(c); }
    if (x.empty() || x.size() > 24) return false;
    int digits = 0, colons = 0;
    for (char c : x) {
        if (c >= '0' && c <= '9') digits++;
        else if (c == ':') colons++;
        else if (c != '/' && c != '-' && c != '.' && c != '%') return false;
    }
    return digits >= 2 && colons >= 1;
}

// 短视频平台「内容页」判定：只有内容页才配当一条采集记录。
// 搜索页/个人主页/首页信息流被当成记录采集过（现象：列表里点开是搜索页，和标题对不上）。
static bool IsShortVideoPlatform(const std::string& plat) {
    return plat == "douyin" || plat == "kuaishou" || plat == "xiaohongshu" ||
           plat == "bilibili" || plat == "tiktok" || plat == "xigua";
}
// 页面导航/工具栏文字被当成标题（搜索结果页整页被抓时的典型产物）→ 不入库
// 纯日期/纯计数这类「非标题」也不要入库（搜索结果卡的角标行会被选成标题）
static bool LooksLikeDateTitle(const std::string& t) {
    if (t.size() < 6 || t.size() > 40) return false;
    std::string u = t;
    for (auto& c : u) if (c == '·' || c == '•' || c == ' ') c = ' ';   // 占位，下面按字节判断 ASCII
    int digits = 0, others = 0;
    for (unsigned char c : t) {
        if (c >= '0' && c <= '9') digits++;
        else if (c == '-' || c == '/' || c == ':' || c == ' ' || c == '.' || c == 'Â' || c == '·') others++;
    }
    // 允许「2025年2月2日」这种：ASCII 数字/分隔符占多数，且不含字母与汉字以外的实义字
    if (digits >= 4 && digits + others >= (int)t.size() - 6) return true;
    return false;
}

static bool LooksLikeChromeTitle(const std::string& t) {
    if (t.empty()) return false;
    static const char* kChrome[] = { "充钻石", "客户端", "壁纸", "读屏标签", "多列", "单列",
                                     "大家都在搜", "京ICP备", "信息网络传播视听节目许可证" };
    for (auto w : kChrome) if (t.find(w) != std::string::npos) return true;
    // 「搜索 通知 消息 投稿 综合 视频 用户 直播 筛选」这类：<=40 字且命中 4 个以上导航词
    if (t.size() <= 120) {
        static const char* kNav[] = { "搜索", "通知", "消息", "投稿", "综合", "视频", "用户",
                                      "直播", "筛选", "关注", "推荐", "朋友", "我的" };
        int hit = 0;
        for (auto w : kNav) if (t.find(w) != std::string::npos) hit++;
        if (hit >= 4) return true;
    }
    return false;
}

static bool IsContentPageUrl(const std::string& plat, const std::string& url) {
    if (url.empty()) return true;                      // 无链接（纯正文记录）保持原样
    if (!IsShortVideoPlatform(plat)) return true;      // 其它平台不限制（新闻首页也可能就是正文页）
    std::string u = url;
    for (auto& c : u) c = (char)tolower((unsigned char)c);
    // 只拦「明确的非内容页」：搜索页 / 作者页 / undefined。
    // 首页与推荐流页必须放行 —— 推荐流本身就是用户要边刷边采的内容流，
    // 卡片拿不到 video id 时消息里带的就是页面 URL，拦掉就等于「刷了不记录」。
    if (u.find("/search") != std::string::npos) return false;
    if (u.find("/user/") != std::string::npos) return false;
    if (u.find("/undefined") != std::string::npos) return false;
    return true;
}


static void OnExtractResult(const std::string& jsonResult) {
    if (!g_streamEnabled) { XTrace("drop: stream disabled"); return; }  // 信息流获取关闭：提取结果整体丢弃（不入流、不触发预警）
    auto& C = AppCore::inst();
    // ExecuteScript 返回 JSON 字符串（二次解析）
    Json outer = Json::parse(jsonResult);
    if (outer.type != Json::STR) { XTrace("drop: outer not STR (%d bytes)", (int)jsonResult.size()); return; }
    Json arr = Json::parse(outer.str);
    if (arr.type != Json::ARR) { XTrace("drop: inner not ARR (%d bytes) head=%.120s", (int)outer.str.size(), outer.str.c_str()); return; }
    XTrace("items=%d aiFilter=%d plat=%s", (int)arr.arr.size(), (int)g_aiFilter, g_extractPlatform.c_str());
    int added = 0, warned = 0;
    // 词库一次性载入（避免每帖两次 DB 查询）
    auto kws = C.listKeywords();
    // 词库命中（平台/启用/等级规则）：type=filter 只看命中；sensitive 命中时 outSev=规则等级
    auto kwHitMem = [&kws](const std::string& text, const std::string& type,
                           const std::string& pl, int& outSev) {
        outSev = 0;
        for (auto& k : kws) {
            if (k.type != type || !k.enabled || k.word.empty()) continue;
            if (!k.platform.empty() && pl != k.platform) continue;  // 敏感词分平台策略
            if (!KwRuleMatch(k.word, text)) continue;   // 支持 ; 与 | 或 ! 非 组合规则
            if (type == "sensitive" && k.sev >= 1 && k.sev <= 5) outSev = k.sev;
            return true;
        }
        return false;
    };
    auto addOne = [&](const std::string& pl, const std::string& t, const std::string& a,
                      const std::string& u, bool hit, int kwSev, int& addedN, int& warnedN) {
        // addPost 返回 true = 真正新增（去重忽略 false → 不再重复触发预警）
        char dbg[220];
        _snprintf_s(dbg, sizeof(dbg), _TRUNCATE,
                    "extract-store: storePosts=%d core=%p title=%.24s",
                    C.storePosts ? 1 : 0, (void*)&C, t.c_str());
        MobileDebug(dbg);
        // 信息流开启时：页面内链接不再逐条建档（整页一条记录由内容采集器维护，标题+链接写进全文）
        if (g_streamEnabled) {
            if (hit) AiGatePush(pl, t, a, u, false, kwSev);
            return;   // 整页一条记录：链接不再逐条入库
        }
        if (C.addPost(pl, t, a, u, "", "")) {
            addedN++;
            if (hit) {  // 敏感词命中 → 预警入库（AI 过滤勾选时先经 LLM 研判；kwSev=命中规则等级）
                AiGatePush(pl, t, a, u, false, kwSev);
            }
        }
    };
    if (g_aiFilter) {
        // AI 过滤模式：先收集本批候选（已过本地过滤词/广告特征初筛），交 LLM 判定有效后再入库
        for (auto& item : arr.arr) {
            std::string t = item.get("t") ? item.get("t")->str : "";
            if (t.empty() || IsJunkTitle(t)) continue;
            std::string u = item.get("u") ? item.get("u")->str : "";
            std::string a = item.get("a") ? item.get("a")->str : "";
            std::string pl = g_extractPlatform.empty() ? C.activePlatform : g_extractPlatform;
            if (pl.empty() || pl == "generic") pl = PlatformFromUrl(u);
            int dsev = 0;
            if (kwHitMem(t, "filter", pl, dsev) || IsAdLink(u) || IsAdLink(t)) {
                XTrace("filtered: t=%.60s u=%.60s", t.c_str(), u.c_str());
                continue;  // 本地初筛照常（分平台过滤词）
            }
            int ksev = 0;
            bool hit = kwHitMem(t, "sensitive", pl, ksev);
            // 无链接的文本块不作为独立记录：整页/整视频一条记录由内容采集器维护，
            // 这里再建一条就是「有标题、无链接、无正文」的空壳（现象：点开网页和标题对不上）。
            if (u.empty()) { XTrace("skip no-url: %.40s", t.c_str()); continue; }
            if (g_streamEnabled) {   // 信息流已开启：抽取链路只负责预警，不再另建记录（与 addOne 口径一致）
                if (hit) AiGatePush(pl, t, a, u, false, ksev);
                continue;
            }
            g_aiCand.pl.push_back(pl);
            g_aiCand.ti.push_back(t);
            g_aiCand.au.push_back(a);
            g_aiCand.ur.push_back(u);
            g_aiCand.hit.push_back(hit);
            g_aiCand.sev.push_back(ksev);
        }
        if (!g_aiCand.ti.empty() && !g_aiInFlight) {
            // 触发一批 LLM 判定
            int n = (int)g_aiCand.ti.size();
            XTrace("ai-gate batch=%d (llmBase=%d llmKey=%d)", n, (int)!g_llmBase.empty(), (int)!g_llmKey.empty());
            std::string user;
            for (int i = 0; i < n; i++) {
                user += "[" + std::to_string(i) + "] ";
                user += g_aiCand.ti[i];
                user += " | 平台:" + (g_aiCand.pl[i].empty() ? "未知" : g_aiCand.pl[i]);
                if (!g_aiCand.ur[i].empty()) user += " | " + g_aiCand.ur[i];
                user += "\n";
            }
            g_aiInFlight = true;
            g_aiSeq++;
            std::string sys = g_llmFilterPrompt;
            if (sys.empty())
                sys = "你是信息流内容质量审核员。用户会提供一批从网页抓取的信息条目（[序号] 标题 | 平台 | 链接），"
                      "请剔除其中属于广告、营销推广、抽奖、无关推荐、纯导航等无效信息。"
                      "只输出应保留的有效信息序号，格式为 JSON 数组，例如 [0,2,4]。不要输出其它内容。";
            LlmAskAsync(LLM_FILTER, g_aiSeq, sys, user);
        }
        return;  // AI 过滤模式：入库由回调统一完成
    }
    for (auto& item : arr.arr) {
        std::string t = item.get("t") ? item.get("t")->str : "";
        if (t.empty() || IsJunkTitle(t)) continue;
        std::string u = item.get("u") ? item.get("u")->str : "";
        std::string a = item.get("a") ? item.get("a")->str : "";
        // 过滤：命中过滤词 OR 判定为广告链接 → 不入信息流
        std::string pl = g_extractPlatform.empty() ? C.activePlatform : g_extractPlatform;
        if (pl.empty() || pl == "generic") pl = PlatformFromUrl(u);  // 从网页 URL 推断真实平台/域名
        int dsev = 0;
        if (kwHitMem(t, "filter", pl, dsev) || IsAdLink(u) || IsAdLink(t)) continue;
        if (u.empty()) continue;   // 无链接文本块不单独建档（同上）
        int ksev = 0;
        bool hit = kwHitMem(t, "sensitive", pl, ksev);
        addOne(pl, t, a, u, hit, ksev, added, warned);
    }
    if (added) {
        C.noteRun(true, added);
        PostMessage(g_hwnd, WM_APP_STREAM_UPDATE, 0, 0);  // 刷新右侧实时流
        if (warned) PostMessage(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);  // 刷新预警列表
        Json st = Json::makeObj();
        st.set("msg", Json::makeStr("信息+" + std::to_string(added) + " 预警+" + std::to_string(warned)));
        SendPanel("browse", st);
        SendPanel("posts", BuildState().get("stream") ? *BuildState().get("stream") : Json::makeArr());
    }
}

// ---------- 拟人化浏览引擎 ----------
static void RunCdp(ICoreWebView2* wv, const std::wstring& method, const std::wstring& params,
                   std::function<void(HRESULT, const std::wstring&)> cb);   // 定义见本文件后部
static void CapturePage();
static void CapturePageTo(const std::wstring& path);

// 手机视图模拟：选了移动 UA 时再把视口设成手机尺寸并开启触摸，
// 否则站点（抖音/小红书等）仍按桌面宽度返回桌面版布局。
static void ApplyMobileView(ICoreWebView2* wv) {
    if (!wv) return;
    auto noop = [](HRESULT, const std::wstring&) {};
    const bool mobile = (g_uaProfile >= 4 && g_uaProfile <= 6);
    if (mobile) {
        // 手机列：宽度固定 480（<768 才判为移动端），高度跟随窗口，避免大片留白
        HWND self = GetDlgItem(g_hwnd, ID_TAB_WORKBENCH);   // 仅用于避免未用变量告警
        (void)self;
        RECT rc = { 0, 0, 0, 0 };
        GetClientRect(g_hwnd, &rc);
        int cssH = (g_dpi > 0) ? MulDiv(rc.bottom - rc.top, 96, g_dpi) : (rc.bottom - rc.top);
        if (cssH < 640) cssH = 640;
        if (cssH > 1200) cssH = 1200;
        wchar_t cfg[256];
        swprintf(cfg, 256,
                 L"{\"width\":480,\"height\":%d,\"deviceScaleFactor\":2,\"mobile\":true}", cssH);
        RunCdp(wv, L"Emulation.setDeviceMetricsOverride", cfg, noop);
        RunCdp(wv, L"Emulation.setTouchEmulationEnabled", L"{\"enabled\":true,\"maxTouchPoints\":5}", noop);
        MobileDebug(("spoof: mobile view 480x" + std::to_string(cssH) + " dpr2 touch=on").c_str());
    } else {
        RunCdp(wv, L"Emulation.clearDeviceMetricsOverride", L"{}", noop);
        RunCdp(wv, L"Emulation.setTouchEmulationEnabled", L"{\"enabled\":false}", noop);
        MobileDebug("spoof: mobile view cleared");
    }
}
// ---------------- 标签管理 ----------------
static void SetLayout();
static void RefreshTabBar();
static void UpdateAddressBar();
static void DetectLogin(ICoreWebView2* wv, const std::string& platform, const std::string& url);
static int MeMenuRunFrom(HMENU m, POINT pt);   // 自绘右键菜单（定义于文件后部）
static void StyleMenu(HMENU m);                                    // ownerdraw 菜单主题（定义于文件后部）
static bool OwnedMenuDraw(LPDRAWITEMSTRUCT dis);                   // ownerdraw 菜单项绘制

static void EnableHover(HWND h);  // 按钮 hover 微动效（定义于文件后部）

// Chrome 交互所需的前置声明与消息（定义见文件后部）
#ifndef WM_APP_CLOSE_TAB
#define WM_APP_CLOSE_TAB (WM_APP + 15)
#endif
static void FocusAddressBar(bool selectAll);
static void AttachTabMouse(HWND btn);
static BrowserTab* ActiveTab();
static void CreateTab(const std::wstring& url, const std::string& platform, int bmId, bool hidden);
// platformHomeUrl 已在 core.h 声明（外部链接），此处不再重复声明

// ---- Chrome 风格网页内快捷键：Ctrl+L/T/W/R（WebView2 AcceleratorKeyPressed）----
struct AccelKeyHandler : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
                                             ICoreWebView2AcceleratorKeyPressedEventHandler> {
    IFACEMETHODIMP Invoke(ICoreWebView2Controller* sender, ICoreWebView2AcceleratorKeyPressedEventArgs* args) override {
        if (!args) return S_OK;
        COREWEBVIEW2_KEY_EVENT_KIND kind;
        if (FAILED(args->get_KeyEventKind(&kind)) || kind != COREWEBVIEW2_KEY_EVENT_KIND_KEY_DOWN) return S_OK;
        UINT vk = 0;
        if (FAILED(args->get_VirtualKey(&vk))) return S_OK;
        const bool ctrl = (GetKeyState(VK_CONTROL) & 0x8000) != 0;
        if (!ctrl) return S_OK;
        if (vk == 'L') {                                  // 聚焦地址栏（全选）
            bool handled = g_addrEdit != nullptr;
            if (handled) { FocusAddressBar(true); args->put_Handled(TRUE); }
            return S_OK;
        }
        if (vk == 'T') {                                  // 新建标签页
            CreateTab(u8to16(platformHomeUrl(AppCore::inst().activePlatform)), "", 0, false);
            args->put_Handled(TRUE);
            return S_OK;
        }
        if (vk == 'W') {                                  // 关闭当前标签页
            if (g_activeTab >= 0 && g_activeTab < (int)g_tabs.size()) {
                PostMessageW(g_hwnd, WM_APP_CLOSE_TAB, (WPARAM)g_tabs[g_activeTab].id, 0);
                args->put_Handled(TRUE);
            }
            return S_OK;
        }
        if (vk == 'R') {                                  // 重新加载
            if (BrowserTab* t = ActiveTab()) if (t->webview) { t->webview->Reload(); args->put_Handled(TRUE); }
            return S_OK;
        }
        return S_OK;
    }
};

// 按标签 id 找索引
static int TabIndexById(int id) {
    for (size_t i = 0; i < g_tabs.size(); i++)
        if (g_tabs[i].id == id) return (int)i;
    return -1;
}

// 切换控制台/浏览模式
// ---- 面板自愈（工作台打不开的兜底）----
static bool  g_panelInited = false;      // 是否已发起过创建（防重复）
static DWORD g_panelPongAt = 0;          // 最近一次面板 pong 时间
static int   g_panelFail = 0;            // 面板脚本调用连续失败次数
static void InitPanel();

static std::wstring PanelUrl() {
    return L"https://panel/panel.html?v=20261205b";   // ?v= 破 WebView2 面板缓存（改 panel.html 必须同步 bump）
}

static void PanelProbeOrHeal(const char* why);   // 定义见看门狗处

static void PanelHeal(const char* why) {
    MobileDebug((std::string("panel-heal: ") + why).c_str());
    if (!g_panelWebview) { g_panelInited = false; InitPanel(); return; }
    g_panelFail = 0;
    g_panelPongAt = GetTickCount();
    g_panelWebview->Navigate(PanelUrl().c_str());
}

static void SetConsoleMode(bool on) {
    // 状态相同也要重排一次：历史上出现过「模式=控制台、网页层却被显示」的错位，
    // 点「工作台」标签时直接 return 会导致点了没反应（工作台打不开）。
    bool changed = (g_consoleMode != on);
    g_consoleMode = on;
    SetLayout();
    if (changed) RefreshTabBar();
    // 面板掉了就是「工作台打不开」：缺 webview 重建，长时间没 pong 重载
    if (on) {
        if (!g_panelWebview) {
            PanelHeal("no panel webview on console mode");
        } else if (g_panelPongAt && (GetTickCount() - g_panelPongAt) > 60000) {
            PanelProbeOrHeal("panel silent > 60s");   // 活着只补心跳，不重载
        }
    }
}

// 左栏图标 → 面板页（ExecuteScript 调用面板 switchPage）
static void NavToPanelPage(const std::string& page) {
    SetConsoleMode(true);
    if (g_panelWebview) {
        std::wstring js = L"switchPage('" + u8to16(page) + L"')";
        g_panelWebview->ExecuteScript(js.c_str(), nullptr);
    }
}

static void ApplySpoof(ICoreWebView2* wv, bool on);
static void SetSpoofProfile(int p);
static void SaveSpoofToIni();
static void LoadSpoofFromIni();
static void CreateTab(const std::wstring& url, const std::string& platform = "", int bmId = 0,
                      bool hidden = false) {
    BrowserTab tab;
    tab.id = g_nextTabId++;
    tab.url = url;
    tab.platform = platform;
    tab.bmId = bmId;
    tab.hidden = hidden;
    tab.title = platform.empty() ? url : u8to16(platform) + L" - 浏览";
    g_tabs.push_back(tab);
    if (!hidden) {
        g_activeTab = (int)g_tabs.size() - 1;
        for (int i = 0; i < (int)g_tabs.size() - 1; i++)
            if (g_tabs[i].controller) g_tabs[i].controller->put_IsVisible(FALSE);
    }

    auto ctl = Make<CtlHandler>([tabId = tab.id, tabUrl = tab.url](HRESULT r, ICoreWebView2Controller* c) -> HRESULT {
        if (FAILED(r) || !c) return r;
        for (auto& t : g_tabs) {
            if (t.id == tabId) {
                t.controller = c;
                c->get_CoreWebView2(&t.webview);
                if (!t.webview) return E_FAIL;
                if (t.hidden) {                       // 隐形巡检：放屏幕外保持渲染（不抢焦点）
                    c->put_Bounds(RECT{ -20000, -20000, 2, 2 });
                    c->put_IsVisible(TRUE);
                }
                // 1) 拦截新窗口请求 → 改为新标签页
                t.webview->add_NewWindowRequested(
                    Make<NewWinHandler>([](const std::wstring& url) {
                        if (!url.empty()) CreateTab(url, "");
                        SetConsoleMode(false);
                    }).Get(), nullptr);
                // 2) 导航开始 → 标签加载动画
                t.webview->add_NavigationStarting(
                    Make<NavStartHandler>([tabId]() {
                        for (auto& tt : g_tabs) {
                            if (tt.id == tabId) { tt.loading = true; break; }
                        }
                        for (auto& tt : g_tabs) {
                            if (tt.id == tabId && tt.webview && g_uaProfile != 0 && !tt.mobileApplied) {
                                tt.mobileApplied = true;
                                ApplySpoof(tt.webview.Get(), true);  // 首次导航前应用浏览器伪装
                            }
                        }
                        SetTimer(g_hwnd, ID_LOAD_TIMER, 90, nullptr);
                        HWND hb = GetDlgItem(g_hwnd, 3000 + TabIndexById(tabId));
                        if (hb) InvalidateRect(hb, nullptr, TRUE);
                    }).Get(), nullptr);
                // 2.4) 数据接口嗅探（推荐流/搜索页「每条不漏」）：document-start 注入
                t.controller->add_AcceleratorKeyPressed(Make<AccelKeyHandler>().Get(), nullptr);   // Ctrl+L/T/W/R
                t.webview->AddScriptToExecuteOnDocumentCreated(FeedSniffJs().c_str(),
                    Make<DocScriptHandler>([](HRESULT, LPCWSTR) {}).Get());
                HookNetworkSniffer(t.webview.Get(), tabId);      // 响应层嗅探：页面 JS 绕不过去
                // 2.5) 页面滚动消息（用户/自动滚动停止 → 提取当前页入信息流）
                t.webview->add_WebMessageReceived(
                    Make<MsgHandler>([](ICoreWebView2* w, ICoreWebView2WebMessageReceivedEventArgs* a) -> HRESULT {
                        LPWSTR json = nullptr;
                        a->get_WebMessageAsJson(&json);
                        std::wstring s = json ? json : L"";
                        CoTaskMemFree(json);
                        if (s.find(L"content_err") != std::wstring::npos) {
                            MobileDebug(("js-err: " + u16to8(s)).c_str());
                            return S_OK;
                        }
                        if (s.find(L"sniff_items") != std::wstring::npos) { RbOnSniffItems(u16to8(s)); return S_OK; }
                        if (s.find(L"sniff_comments") != std::wstring::npos) { RbOnSniffComments(u16to8(s)); return S_OK; }
                        if (s.find(L"content_inc") != std::wstring::npos) { RbOnContent(u16to8(s), false); return S_OK; }
                        if (s.find(L"content_snap") != std::wstring::npos) { RbOnContent(u16to8(s), true); return S_OK; }
                        if (s.find(L"page_scroll") != std::wstring::npos) {
                            for (auto& tt : g_tabs) {
                                if (tt.webview.Get() == w) { g_extractPlatform = tt.platform; break; }
                            }
                            g_extractCb = OnExtractResult;
                            ExtractFromPage(w);
                        }
                        return S_OK;
                    }).Get(), nullptr);
                // 3) 导航完成 → 自动提取页面信息 + 更新标签标题（网页真实 title）
                {
                    t.webview->add_NavigationCompleted(
                        Make<NavDoneHandler>([tabId, tabUrl](ICoreWebView2* w) {
                            // 记录来源标签的平台标记
                            for (auto& tt : g_tabs) {
                                if (tt.id == tabId) { g_extractPlatform = tt.platform; break; }
                            }
                            // 当前 URL：不能用创建标签时捕获的 tabUrl（站内跳转/地址栏导航后是旧值，
                            // 会导致 history 记录 url 与 title 错配、DetectLogin 按旧平台识别）
                            std::wstring curUrl = tabUrl;
                            {
                                LPWSTR src = nullptr;
                                if (SUCCEEDED(w->get_Source(&src)) && src) {
                                    curUrl = src;
                                    CoTaskMemFree(src);
                                }
                            }
                            // 移动伪装：导航完成后端整手机视口（仅移动 UA 生效）
                            ApplyMobileView(w);
                            // 登录态自动检测：平台登录后 → 加入账号中心
                            DetectLogin(w, g_extractPlatform, u16to8(curUrl));
                            ProbeLoginWall(w, g_extractPlatform);   // 登录墙检测（快手/小红书类静默失败）
                            // 翻译开关为开时：新页面导航完成 → 自动整页翻译（同标签跳转也生效；SPA 二次补翻）
                            if (g_trOn) {
                                int tid2 = tabId;
                                std::thread([tid2]() {
                                    // 多次补发：重站点常在首屏后整体换文档，翻译结果会被冲掉；
                                    // 页面侧对已翻节点幂等（orig 表去重），重复触发无副作用
                                    const int delayMs[] = { 1500, 3000, 4500, 7000, 12000, 20000 };
                                    ULONGLONG prev = 0;
                                    for (int i = 0; i < 6; i++) {
                                        ULONGLONG want = (ULONGLONG)delayMs[i];
                                        Sleep((DWORD)(want - prev));
                                        prev = want;
                                        if (!g_trOn) break;
                                        if (g_hwnd) PostMessageW(g_hwnd, WM_APP_TRANS_AUTO, (WPARAM)tid2, 0);
                                    }
                                }).detach();
                            }
                            g_acctRecheckTab = tabId;                                  // 2.6s 后再判一次：登录弹层常晚于 load
                            SetTimer(g_hwnd, ID_ACCT_RECHECK_TIMER, 2600, nullptr);
                            // 加载动画结束
                            bool anyLoading = false;
                            for (auto& tt : g_tabs) {
                                if (tt.id == tabId) tt.loading = false;
                                if (tt.loading) anyLoading = true;
                            }
                            if (!anyLoading) KillTimer(g_hwnd, ID_LOAD_TIMER);
                            int ti = TabIndexById(tabId);
                            HWND hb = (ti >= 0) ? GetDlgItem(g_hwnd, 3000 + ti) : nullptr;
                            // 读取网页标题显示在标签上（Chrome 风格）
                            w->ExecuteScript(L"document.title", Make<ScriptHandler>([tabId, curUrl, hb](HRESULT, const std::wstring& json) {
                                std::wstring t2;
                                if (!json.empty() && json.size() > 2) {
                                    t2 = json.substr(1, json.size() - 2);  // 去引号
                                    // 反转义常见字符
                                    size_t p = 0;
                                    while ((p = t2.find(L"\\\"", p)) != std::wstring::npos) { t2.replace(p, 2, L"\""); p += 1; }
                                }
                                std::string plat = "";
                                for (auto& tt : g_tabs) {
                                    if (tt.id == tabId) {
                                        plat = tt.platform;  // platform 已是 UTF-8 string
                                        if (!t2.empty()) {
                                            tt.title = t2;
                                            if (tt.title.size() > 40) tt.title = tt.title.substr(0, 40) + L"…";
                                        }
                                        break;
                                    }
                                }
                                if (hb) InvalidateRect(hb, nullptr, TRUE);
                                // 记录浏览历史（排除内部页面 file:// / about:）
                                std::string u8 = u16to8(curUrl);
                                if (!u8.empty() && u8.find("file://") == std::string::npos && u8.find("about:") == std::string::npos) {
                                    AppCore::inst().addHistory(u8, t2.empty() ? u8 : u16to8(t2), plat);
                                }
                            }).Get());
                            g_extractCb = OnExtractResult;
                            // 导航完成延迟 2.2s 再提取：SPA 首屏渲染完 DOM 才完整（立即提取会抓到导航栏噪音）
                            PostMessageW(g_hwnd, WM_APP_DELAY_EXTRACT, (WPARAM)tabId, 0);
                            // 注入滚动监听（滚动停止 → postMessage 通知提取；手动浏览也能采集）
                            w->ExecuteScript(kScrollWatchJs, nullptr);
                            RbInjectContentWatch(w, tabId);   // 增量内容采集（标题/链接/正文/评论；带标签归属）
                            // 获取网站 favicon（供标签标题前图标 / 载入动画环绕）
                            {
                                ComPtr<ICoreWebView2_15> w15;
                                if (SUCCEEDED(w->QueryInterface(IID_PPV_ARGS(&w15)))) {
                                    w15->GetFavicon(COREWEBVIEW2_FAVICON_IMAGE_FORMAT_PNG,
                                                    Make<FaviconHandler>(tabId).Get());
                                }
                            }
                            if (hb) InvalidateRect(hb, nullptr, TRUE);
                            UpdateAddressBar();  // 后退/前进/主页后刷新地址栏
                        }).Get(), nullptr);
                }
                t.webview->Navigate(t.url.c_str());
                ApplyRasterScale(c);   // 网页内容按物理像素高清渲染（消除位图拉伸模糊）
                // 只有「前台可见标签」才铺满内容区并显示：
                // 隐形巡检标签已在上面摆到屏幕外；控制台（工作台）模式下网页层必须保持隐藏，
                // 否则新建的隐形标签会把工作台面板整个盖住（现象：点工作台没反应）。
                if (!t.hidden) {
                    RECT rc;
                    GetClientRect(g_contentHost, &rc);
                    c->put_Bounds(rc);
                    c->put_IsVisible(g_consoleMode ? FALSE : TRUE);
                }
                UpdateAddressBar();
                RefreshTabBar();
                ApplyTabMemoryLevels();  // 新标签前台 Normal，旧后台标签降级 Low
                break;
            }
        }
        return S_OK;
    });
    EnsureEnvironment([ctl](ICoreWebView2Environment* e) {
        if (!e) return;
        e->CreateCoreWebView2Controller(g_contentHost, ctl.Get());
    });
}

static void CloseTab(int index) {
    if (index < 0 || index >= (int)g_tabs.size()) return;
    // 先隐藏该标签的按钮与 ×（视觉立即消失，避免销毁/重绘时序残留）
    HWND tb = GetDlgItem(g_hwnd, 3000 + index);
    HWND tx = GetDlgItem(g_hwnd, 4000 + index);
    if (tb) ShowWindow(tb, SW_HIDE);
    if (tx) ShowWindow(tx, SW_HIDE);
    if (g_tabs[index].fav) { delete g_tabs[index].fav; g_tabs[index].fav = nullptr; }
    if (g_tabs[index].controller) g_tabs[index].controller->Close();
    g_tabs.erase(g_tabs.begin() + index);
    if (g_tabs.empty()) {
        // 无标签：回到工作台（不退出应用），面板全屏显示，工作台标签重新出现
        g_activeTab = -1;
        g_workbenchTab = true;
        RefreshTabBar();
        UpdateAddressBar();
        SetConsoleMode(true);
        return;
    }
    if (g_activeTab >= (int)g_tabs.size()) g_activeTab = (int)g_tabs.size() - 1;
    if (g_tabs[g_activeTab].controller) { g_tabs[g_activeTab].controller->put_IsVisible(TRUE); SetLayout(); }
    UpdateAddressBar();
    RefreshTabBar();
    ApplyTabMemoryLevels();  // 关闭后重算前台 Normal / 后台 Low
}

// ---------------- 标签栏（最上方，Chrome 样式自绘） ----------------
static void RefreshTabBar() {
    // 只销毁标签按钮/关闭按钮/＋（2990-4999，含固定"工作台"标签）；先收集再销毁
    std::vector<HWND> toKill;
    for (HWND h = GetWindow(g_hwnd, GW_CHILD); h; h = GetWindow(h, GW_HWNDNEXT)) {
        int id = GetDlgCtrlID(h);
        if (id >= 2990 && id < 5000) toKill.push_back(h);
    }
    for (HWND h : toKill) DestroyWindow(h);
    InvalidateRect(g_hwnd, nullptr, TRUE);  // 强制重绘，确保销毁的按钮视觉立即清除
    RECT rc = DesignClientRect(g_hwnd);
    const int x0 = 6, TABSPACE = 1, PLUSW = 36, MINW = 60, MAXW = 250;
    const int WBW = 100;  // 固定"工作台"标签宽（最左）
    const int maxRight = rc.right - 146;  // 标签可用右界（窗口按钮 138 + 边距 8）
    const int n = (int)g_tabs.size();
    // 0) "工作台"标签（可关闭，同浏览器标签样式：标签 + ✕）
    int tabX = x0;
    if (g_workbenchTab) {
        HWND wb = CW(L"BUTTON", L"  工作台",
                                WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                x0, 0, WBW - 30, 30, g_hwnd, (HMENU)(INT_PTR)ID_TAB_WORKBENCH, nullptr, nullptr);
        SendMessageW(wb, WM_SETFONT, (WPARAM)UiFont(), TRUE);
        EnableHover(wb);
        HWND wx = CW(L"BUTTON", L"",
                                WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                x0 + WBW - 30, 0, 30, 30, g_hwnd, (HMENU)(INT_PTR)ID_TAB_WB_CLOSE, nullptr, nullptr);
        SendMessageW(wx, WM_SETFONT, (WPARAM)UiFont(), TRUE);
        EnableHover(wx);
        tabX = x0 + WBW + TABSPACE;
    }
    const int tabX0 = tabX;  // 浏览器标签起始 x（工作台标签存在时在其之后）
    // 1) 宽度：首次创建时按标题计算并固化到 g_tabs[i].tabW；之后不再重算
    //    （重算会让已有标签在新增/增删标签时整体变宽变窄 → 用户看到"标签跳动"）
    std::vector<int> ws(n);
    for (int i = 0; i < n; i++) {
        if (g_tabs[i].hidden) { ws[i] = 0; continue; }
        if (g_tabs[i].tabW <= 0) {
            int w = TextWDesign(g_tabs[i].title, UiFont()) + 56;   // 实测文字宽（中文不再被低估）
            if (w < 130) w = 130;
            if (w > MAXW) w = MAXW;
            g_tabs[i].tabW = w;
        }
        ws[i] = g_tabs[i].tabW;
    }
    long long nat = 0;
    for (int i = 0; i < n; i++) nat += ws[i];
    // 1b) 超预算时从"最前（最早打开）"的标签开始压缩：新标签保持完整宽度，老标签先让位
    {
        long long fixedW = (long long)TABSPACE * n + PLUSW + x0 + (g_workbenchTab ? WBW + TABSPACE : 0);
        long long over = nat + fixedW - maxRight;
        for (int i = 0; i < n && over > 0; i++) {               // 从最左往右压
            int cut = (int)(over > (ws[i] - MINW) ? (ws[i] - MINW) : over);
            if (cut > 0) { ws[i] -= cut; over -= cut; }
        }
    }
    // 2) 旧逻辑（对所有标签等比均匀收缩）已移除：那会让新增标签时已有标签整体变窄/位移。
    //    现在只在 1b) 从最左（最早）标签开始压缩：前面短、后面长，最新标签始终完整。
    //    注：工作台标签（最左固定位）不参与压缩，保持自身宽度。
    // 3) 逐个绘制（全部标签都可见，不截断丢弃）
    int x = tabX0;
    for (int i = 0; i < n; i++) {
        if (g_tabs[i].hidden) continue;
        int w = ws[i];
        std::wstring label = g_tabs[i].title;
        // 标签按钮（Chrome 圆角自绘：激活白/非激活浅灰）
        HWND btn = CW(L"BUTTON", label.c_str(),
                                 WS_CHILD | WS_VISIBLE | BS_OWNERDRAW | WS_CLIPSIBLINGS,
                                 x, 0, w - 28, 30, g_hwnd, (HMENU)(INT_PTR)(3000 + i), nullptr, nullptr);
        SendMessageW(btn, WM_SETFONT, (WPARAM)UiFont(), TRUE);
        EnableHover(btn);
        AttachTabMouse(btn);                    // Chrome 风格：中键关闭 / 右键菜单
        // 标签右侧关闭按钮（与标签同底色一体，自绘画 ✕）
        HWND cx = CW(L"BUTTON", L"",
                                WS_CHILD | WS_VISIBLE | BS_OWNERDRAW | WS_CLIPSIBLINGS,
                                x + w - 30, 0, 30, 30, g_hwnd, (HMENU)(INT_PTR)(4000 + i), nullptr, nullptr);
        SendMessageW(cx, WM_SETFONT, (WPARAM)UiFont(), TRUE);
        EnableHover(cx);
        x += w + TABSPACE;
    }
    // ＋号：紧跟最后一个标签（Chrome 风格自绘）
    HWND nb = CW(L"BUTTON", L"",
                            WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                            x + 3, 0, 32, 30, g_hwnd, (HMENU)(INT_PTR)ID_TAB_NEW, nullptr, nullptr);
    SendMessageW(nb, WM_SETFONT, (WPARAM)UiFont(), TRUE);
    EnableHover(nb);
}

// ---------------- Chrome 自绘颜色（主题化） ----------------
struct ThemePal {
    COLORREF bar, active, inactive, textOn, textOff, icon;   // 标签条/激活/非激活/文字亮/文字暗/图标
    COLORREF sep;      // 分隔线（收藏栏与浏览区）
    COLORREF editBg, editTxt;  // 地址栏
    COLORREF acc;      // 主色（hover 混染质感）
};
// 20 套主题（索引 0-5 暗色 / 6-19 亮色）
static const ThemePal kThemes[] = {
    // 0 曜石墨（暗 · 蓝黑）
    { RGB(34,38,50), RGB(44,49,64), RGB(38,43,56), RGB(238,241,248), RGB(158,166,184), RGB(168,176,194),
      RGB(58,66,86), RGB(24,27,36), RGB(225,230,240), RGB(34,114,229) },
    // 1 深空蓝（暗 · 靛蓝）
    { RGB(22,38,64), RGB(32,52,86), RGB(26,44,72), RGB(228,238,255), RGB(142,168,208), RGB(152,178,218),
      RGB(52,78,120), RGB(13,24,42), RGB(220,232,252), RGB(56,189,248) },
    // 2 暮紫幻（暗 · 紫调）
    { RGB(52,42,74), RGB(66,54,96), RGB(58,47,82), RGB(244,239,254), RGB(178,164,212), RGB(188,174,222),
      RGB(96,80,132), RGB(34,27,50), RGB(236,230,250), RGB(167,139,250) },
    // 3 石墨青（暗 · 青墨）
    { RGB(16,32,33), RGB(25,45,46), RGB(19,37,38), RGB(226,245,240), RGB(138,170,166), RGB(148,180,176),
      RGB(36,64,66), RGB(10,22,23), RGB(220,240,236), RGB(45,212,191) },
    // 4 酒红夜（暗 · 酒红黑）
    { RGB(36,20,28), RGB(48,28,38), RGB(40,23,31), RGB(246,228,236), RGB(176,136,156), RGB(166,126,146),
      RGB(70,44,58), RGB(24,13,19), RGB(240,222,230), RGB(240,93,143) },
    // 5 咖啡夜（暗 · 深棕暖）
    { RGB(32,27,22), RGB(43,36,29), RGB(36,31,25), RGB(244,235,222), RGB(172,154,134), RGB(162,144,124),
      RGB(66,57,46), RGB(20,17,13), RGB(240,232,220), RGB(236,163,86) },
    // 6 晴空浅蓝（亮 · Chrome 蓝）
    { RGB(214,220,234), RGB(255,255,255), RGB(226,228,233), RGB(32,33,36), RGB(95,99,104), RGB(90,94,100),
      RGB(214,217,223), RGB(255,255,255), RGB(44,46,52), RGB(13,148,180) },
    // 7 暖阳米（亮 · 暖白）
    { RGB(243,235,220), RGB(255,252,246), RGB(238,228,212), RGB(66,56,42), RGB(138,124,100), RGB(128,114,90),
      RGB(224,214,196), RGB(255,253,248), RGB(70,60,46), RGB(207,122,36) },
    // 8 薄荷晨（亮 · 浅绿）
    { RGB(216,236,226), RGB(252,255,252), RGB(230,244,236), RGB(32,72,56), RGB(106,138,120), RGB(96,128,110),
      RGB(203,224,212), RGB(250,255,251), RGB(38,80,62), RGB(18,150,110) },
    // 9 樱粉雾（亮 · 粉藕）
    { RGB(244,231,236), RGB(255,253,254), RGB(248,240,244), RGB(84,52,70), RGB(158,126,142), RGB(148,116,132),
      RGB(232,212,222), RGB(255,253,254), RGB(84,52,70), RGB(226,92,152) },
    // 10 丁香紫（亮 · 薰衣草）
    { RGB(233,230,248), RGB(255,255,255), RGB(240,238,252), RGB(50,44,96), RGB(130,120,178), RGB(120,110,168),
      RGB(217,212,240), RGB(255,255,255), RGB(50,44,96), RGB(122,96,232) },
    // 11 海盐蓝（亮 · 天青）
    { RGB(224,236,243), RGB(253,255,255), RGB(232,241,246), RGB(34,66,86), RGB(102,130,150), RGB(92,120,140),
      RGB(206,224,234), RGB(253,255,255), RGB(34,66,86), RGB(28,148,168) },
    // 12 蜜橘（亮 · 杏暖橙）
    { RGB(247,236,225), RGB(255,254,252), RGB(250,243,235), RGB(98,62,34), RGB(168,132,100), RGB(158,122,90),
      RGB(238,220,204), RGB(255,254,252), RGB(98,62,34), RGB(232,124,42) },
    // 13 曜石白（亮 · 中性极简）
    { RGB(231,233,238), RGB(255,255,255), RGB(238,239,243), RGB(40,42,48), RGB(110,113,122), RGB(100,103,112),
      RGB(214,217,224), RGB(255,255,255), RGB(40,42,48), RGB(66,133,244) },
    // 14 暮山茶（亮 · 灰玫瑰茶）
    { RGB(241,230,230), RGB(255,253,252), RGB(245,237,236), RGB(88,56,56), RGB(158,122,122), RGB(148,112,112),
      RGB(232,214,213), RGB(255,253,252), RGB(88,56,56), RGB(222,102,92) },
    // 15 春芽绿（亮 · 黄绿）
    { RGB(238,244,227), RGB(255,255,252), RGB(243,248,234), RGB(56,74,40), RGB(126,150,98), RGB(116,140,88),
      RGB(222,232,205), RGB(253,255,250), RGB(56,74,40), RGB(148,186,44) },
    // 16 青瓷（亮 · teal 青）
    { RGB(226,240,238), RGB(252,255,254), RGB(233,244,242), RGB(30,72,66), RGB(100,142,136), RGB(90,132,126),
      RGB(205,228,225), RGB(252,255,254), RGB(30,72,66), RGB(14,152,136) },
    // 17 金盏（亮 · 金黄）
    { RGB(250,243,227), RGB(255,254,250), RGB(253,248,236), RGB(92,66,18), RGB(166,134,78), RGB(156,124,68),
      RGB(238,226,202), RGB(255,254,250), RGB(92,66,18), RGB(198,148,16) },
    // 18 红梅（亮 · 浅梅红）
    { RGB(248,236,239), RGB(255,253,254), RGB(251,243,245), RGB(96,38,52), RGB(166,116,128), RGB(156,106,118),
      RGB(236,218,224), RGB(255,253,254), RGB(96,38,52), RGB(222,60,100) },
    // 19 靛光（亮 · 靛蓝）
    { RGB(231,235,246), RGB(253,254,255), RGB(238,240,249), RGB(36,46,88), RGB(110,120,162), RGB(100,110,152),
      RGB(212,219,238), RGB(253,254,255), RGB(36,46,88), RGB(76,98,224) },
    // 20 Chrome 浅色（高仿 Chrome 桌面端：标签条 #DEE1E6 / 激活标签白 / 地址栏 #F1F3F4 / 文本 #202124·#5F6368）
    { RGB(222,225,230), RGB(255,255,255), RGB(234,236,239), RGB(32,33,36), RGB(95,99,104), RGB(95,99,104),
      RGB(218,220,224), RGB(241,243,244), RGB(32,33,36), RGB(13,148,180) },
};
static int g_themeIndex = 0;
static int CurThemeIndex() { return g_themeIndex; }
static COLORREF g_themeSep = kThemes[0].sep;
static HBRUSH g_brushPanel = nullptr;  // 右栏面板内按钮背景刷（= 面板底色 g_chromeBar）
static COLORREF g_editBrushCol = 0;   // g_editBrush 当前颜色（主题/胶囊底切换时重建）
static COLORREF g_themeEditBg = kThemes[0].editBg, g_themeEditTxt = kThemes[0].editTxt;
static HBRUSH g_editBrush = nullptr;
static HBRUSH g_brushBar = nullptr;     // OWNERDRAW 按钮背景刷：标签栏色（标签/关闭/＋/工作台标签）
static HBRUSH g_brushActive = nullptr;  // OWNERDRAW 按钮背景刷：工具栏/收藏栏色（导航/收藏/功能按钮）

static COLORREF g_chromeBar = RGB(214, 220, 234);   // 标签栏背景（淡蓝）
static COLORREF g_chromeActive = RGB(255, 255, 255); // 激活标签（白）
static COLORREF g_chromeInactive = RGB(226, 228, 233); // 非激活标签（浅灰）
static COLORREF g_chromeTextOn = RGB(32, 33, 36);
static COLORREF g_chromeTextOff = RGB(95, 99, 104);
static COLORREF g_chromeIcon = RGB(90, 94, 100);
static COLORREF g_chromeAcc = RGB(13, 148, 180);  // 主色（hover 质感）

// 切换主题：更新全部顶部用色 + 地址栏画刷 + 全量重绘
static void ApplyTheme(int idx) {
    if (idx < 0 || idx >= (int)(sizeof(kThemes) / sizeof(kThemes[0]))) idx = 0;
    g_themeIndex = idx;
    const ThemePal& t = kThemes[idx];
    g_chromeBar = t.bar; g_chromeActive = t.active; g_chromeInactive = t.inactive;
    g_chromeTextOn = t.textOn; g_chromeTextOff = t.textOff; g_chromeIcon = t.icon;
    g_themeSep = t.sep; g_themeEditBg = t.editBg; g_themeEditTxt = t.editTxt;
    g_chromeAcc = t.acc;
    if (g_editBrush) DeleteObject(g_editBrush);
    g_editBrush = CreateSolidBrush(g_themeEditBg);
    if (g_brushBar) DeleteObject(g_brushBar);
    g_brushBar = CreateSolidBrush(g_chromeBar);
    if (g_brushActive) DeleteObject(g_brushActive);
    g_brushActive = CreateSolidBrush(g_chromeActive);
    if (g_brushPanel) DeleteObject(g_brushPanel);
    g_brushPanel = CreateSolidBrush(g_chromeBar);
    if (g_hwnd) {
        InvalidateRect(g_hwnd, nullptr, TRUE);
        RedrawWindow(g_hwnd, nullptr, nullptr, RDW_INVALIDATE | RDW_UPDATENOW | RDW_ALLCHILDREN);
    }
    if (g_streamList) {
        SendMessageW(g_streamList, LVM_SETTEXTCOLOR, 0, (LPARAM)g_chromeTextOff);
        SendMessageW(g_streamList, LVM_SETBKCOLOR, 0, (LPARAM)g_chromeBar);
        SendMessageW(g_streamList, LVM_SETTEXTBKCOLOR, 0, (LPARAM)CLR_NONE);
    }
    if (g_alertList) {
        SendMessageW(g_alertList, LVM_SETTEXTCOLOR, 0, (LPARAM)g_chromeTextOff);
        SendMessageW(g_alertList, LVM_SETBKCOLOR, 0, (LPARAM)g_chromeBar);
        SendMessageW(g_alertList, LVM_SETTEXTBKCOLOR, 0, (LPARAM)CLR_NONE);
    }
}

// 主题持久化（mediaeye.ini 行 theme=N）
static std::wstring AppDir();  // 定义于文件后部（exe 目录）
static std::wstring IniPath() { return AppDir() + L"mediaeye.ini"; }
static void SaveBrowseToIni();
static int LoadBrowseFromIni();

// theme=N 保存/读取（mediaeye.ini 与面板 localStorage 双持久化）
static void SaveThemeToIni(int idx) {
    std::string ini8 = u16to8(IniPath());
    FILE* f = nullptr;
    fopen_s(&f, ini8.c_str(), "rb");
    std::string all;
    if (f) {
        char buf[4096];
        size_t n;
        while ((n = fread(buf, 1, sizeof(buf), f)) > 0) all.append(buf, n);
        fclose(f);
    }
    // 行级替换 theme=N；无则追加
    std::string mark = "theme=";
    size_t p = all.find(mark);
    std::string line = mark + std::to_string(idx) + "\n";
    if (p != std::string::npos) {
        size_t e = all.find('\n', p);
        if (e == std::string::npos) e = all.size();
        all.replace(p, e - p, line.substr(0, line.size() - 1));
    } else {
        if (!all.empty() && all.back() != '\n') all += "\n";
        all += line;
    }
    FILE* fo = nullptr;
    fopen_s(&fo, ini8.c_str(), "wb");
    if (fo) { fwrite(all.data(), 1, all.size(), fo); fclose(fo); }
}
static int LoadThemeFromIni() {
    std::string ini8 = u16to8(IniPath());
    FILE* f = nullptr;
    fopen_s(&f, ini8.c_str(), "rb");
    if (!f) return 0;
    std::string all;
    char buf[4096];
    size_t n;
    while ((n = fread(buf, 1, sizeof(buf), f)) > 0) all.append(buf, n);
    fclose(f);
    size_t p = all.find("theme=");
    if (p == std::string::npos) return 0;
    p += 6;
    int v = 0;
    while (p < all.size() && all[p] >= '0' && all[p] <= '9') { v = v * 10 + (all[p] - '0'); p++; }
    // 旧版 12 套顺序（暗3+亮9，索引 3-11）→ 新 20 套顺序（暗6+亮14，旧亮区 +3）
    // ★ 只迁移一次：靠 theme_ver 标记。此前每次启动都 +3，导致主题每次重启漂移（3→6→9…）
    {
        int ver = 0;
        size_t vp = all.find("theme_ver=");
        if (vp != std::string::npos) {
            vp += 10;
            while (vp < all.size() && all[vp] >= '0' && all[vp] <= '9') { ver = ver * 10 + (all[vp] - '0'); vp++; }
        }
        if (ver < 2) {
            if (v >= 3 && v <= 11) { v += 3; SaveThemeToIni(v); }
            IniSetLine("theme_ver", "2");
        }
    }
    return (v >= 0 && v < 20) ? v : 0;
}

// 拟人浏览参数持久化（mediaeye.ini browse_* 行）
static int ReadIniInt(const std::string& all, const char* key, int dflt) {
    std::string k = std::string(key) + "=";
    size_t p = all.find(k);
    if (p == std::string::npos) return dflt;
    p += k.size();
    int v = 0;
    bool any = false;
    while (p < all.size() && all[p] >= '0' && all[p] <= '9') { v = v * 10 + (all[p] - '0'); p++; any = true; }
    return any ? v : dflt;
}
static int LoadBrowseFromIni() {
    std::string ini8 = u16to8(IniPath());
    FILE* f = nullptr;
    fopen_s(&f, ini8.c_str(), "rb");
    if (!f) return 0;
    std::string all;
    char buf[4096];
    size_t n;
    while ((n = fread(buf, 1, sizeof(buf), f)) > 0) all.append(buf, n);
    fclose(f);
    // 自动浏览已下线：只保留"采集内容入库"开关（旧键 browse_store 兼容读取）
    AppCore::inst().storePosts = ReadIniInt(all, "browse_store", 0) != 0;
    MobileDebug(("bp-source: ini store=" + std::to_string(AppCore::inst().storePosts ? 1 : 0)).c_str());
    return 1;
}

// ---- 通用 ini 行级读写（key=value，UTF-8 文本行）----
std::string IniGetLine(const char* key) {
    std::string ini8 = u16to8(IniPath());
    FILE* f = nullptr;
    fopen_s(&f, ini8.c_str(), "rb");
    std::string all;
    if (f) {
        char buf[4096];
        size_t n;
        while ((n = fread(buf, 1, sizeof(buf), f)) > 0) all.append(buf, n);
        fclose(f);
    }
    std::string k = std::string(key) + "=";
    size_t p = all.find(k);
    if (p == std::string::npos) return "";
    p += k.size();
    size_t e = all.find('\n', p);
    if (e == std::string::npos) e = all.size();
    std::string v = all.substr(p, e - p);
    while (!v.empty() && (v.back() == '\r' || v.back() == '\n')) v.pop_back();
    return v;
}
void IniSetLine(const char* key, const std::string& val) {
    std::string ini8 = u16to8(IniPath());
    FILE* f = nullptr;
    fopen_s(&f, ini8.c_str(), "rb");
    std::string all;
    if (f) {
        char buf[4096];
        size_t n;
        while ((n = fread(buf, 1, sizeof(buf), f)) > 0) all.append(buf, n);
        fclose(f);
    }
    std::string k = std::string(key) + "=";
    std::string line = k + val;
    size_t p = all.find(k);
    if (p != std::string::npos) {
        size_t e = all.find('\n', p);
        if (e == std::string::npos) e = all.size();
        all.replace(p, e - p, line);
    } else {
        if (!all.empty() && all.back() != '\n') all += "\n";
        all += line + "\n";
    }
    FILE* fo = nullptr;
    fopen_s(&fo, ini8.c_str(), "wb");
    if (fo) { fwrite(all.data(), 1, all.size(), fo); fclose(fo); }
}

// 信息流获取开关持久化（mediaeye.ini 行 stream_enabled=1/0）
static void LoadStreamEnabledFromIni() {
    g_streamEnabled = IniGetLine("stream_enabled") != "0";
}

// 网页翻译开关持久化（mediaeye.ini：translate_on=1/0、translate_auto=1/0）
static void LoadTranslateFromIni() {
    g_trOn   = IniGetLine("translate_on") == "1";
    g_trAuto = IniGetLine("translate_auto") == "1";
}

// ---- 默认新标签页（mediaeye.ini 行 default_tab=<url>；空 = about:blank 空白页）----

static void LoadDefaultTabFromIni() {
    g_defaultTabUrl = IniGetLine("default_tab");
}
static void SaveDefaultTabToIni(const std::string& url) {
    g_defaultTabUrl = url;
    IniSetLine("default_tab", url);
}

// 自绘 Chrome 风格标签：上圆角 8px、下直角；激活白底，非激活透明（hover 才显浅灰圆角底）
static COLORREF BlendCol(COLORREF a, COLORREF b, int pct);  // 前向声明（定义于下方）

// 前景色兜底：与背景对比度不足 3:1 时改用深/浅中性色（WCAG 非文本 ≥3:1）
static COLORREF ContrastFg(COLORREF bg, COLORREF prefer) {
    auto lum = [](COLORREF c) {
        auto f = [](double x) { x /= 255.0; return x <= 0.03928 ? x / 12.92 : pow((x + 0.055) / 1.055, 2.4); };
        double r = f((double)(c & 0xFF)), g = f((double)((c >> 8) & 0xFF)), bl = f((double)((c >> 16) & 0xFF));
        return 0.2126 * r + 0.7152 * g + 0.0722 * bl;
    };
    double lb = lum(bg), lf = lum(prefer);
    double hi = lb > lf ? lb : lf, lo = lb > lf ? lf : lb;
    if ((hi + 0.05) / (lo + 0.05) >= 3.0) return prefer;
    return lb > 0.45 ? RGB(60, 64, 67) : RGB(232, 234, 237);
}
static void DrawChromeTab(HDC dc, const RECT& r, bool active, const std::wstring& text, bool loading = false, HWND hoverSrc = nullptr, Gdiplus::Image* fav = nullptr) {
    int hoverProg = 0;
    if (hoverSrc) {
        auto it = g_hoverAnim.find(hoverSrc);
        if (it != g_hoverAnim.end()) hoverProg = it->second;
    }
    // 总是完整填充背景（透明态 = 标签栏色，视觉透明；hover 渐变；激活白底），配合 InvalidateRect(FALSE) 无闪烁
    COLORREF bg = active ? g_chromeActive
                 : (hoverProg > 0 ? BlendCol(g_chromeBar, g_chromeTextOn, 7 * hoverProg / 100) : g_chromeBar);
    {
        // Chrome 标签形状：上半圆角（半径≈10）+ 底部方角，高度严格等于标签高度
        const int rad = D(10);
        HRGN rg = CreateRoundRectRgn(r.left, r.top, r.right + 1, r.bottom + 1, rad, rad);
        {   // 右半改方角：与右侧 ✕ 区块拼成"一个形状"
            HRGN rq = CreateRectRgn((r.left + r.right) / 2, r.top, r.right + 1, r.bottom + 1);
            CombineRgn(rg, rg, rq, RGN_OR);
            DeleteObject(rq);
        }
        {   // 底部改方角：避免圆角下弧在标签栏留下缺口/色块
            HRGN rq2 = CreateRectRgn(r.left, r.bottom - rad, r.right + 1, r.bottom + 1);
            CombineRgn(rg, rg, rq2, RGN_OR);
            DeleteObject(rq2);
        }
        HBRUSH br = CreateSolidBrush(bg);
        FillRgn(dc, rg, br);
        DeleteObject(rg);
        DeleteObject(br);
    }
    int textL = r.left + D(10);
    bool hasIconArea = false;  // 图标/加载动画占据 → 文字右移
    int icCx = r.left + D(18), icCy = (r.top + r.bottom) / 2;  // 图标中心
    if (loading) {
        // 载入中：旋转弧（有 favicon 时围图标外圈转；无则原位小圈占位）
        hasIconArea = true;
        double a0 = g_loadAngle * 3.14159265 / 180.0;
        double a1 = a0 + 4.4;  // ~252° 弧（缺口约 108°）
        HPEN p = CreatePen(PS_SOLID, max(1, D(2)), g_chromeIcon);
        HPEN op = (HPEN)SelectObject(dc, p);
        int rad = fav ? D(8) : D(5);
        int x0 = icCx + (int)(rad * cos(a0)), y0 = icCy + (int)(rad * sin(a0));
        int x1 = icCx + (int)(rad * cos(a1)), y1 = icCy + (int)(rad * sin(a1));
        Arc(dc, icCx - rad, icCy - rad, icCx + rad, icCy + rad, x0, y0, x1, y1);
        SelectObject(dc, op);
        DeleteObject(p);
        if (fav) {  // 弧围绕 favicon：图标缩至弧心
            Gdiplus::Graphics g(dc);
            g.SetInterpolationMode(Gdiplus::InterpolationModeHighQuality);
            g.DrawImage(fav, (INT)icCx - D(6), (INT)icCy - D(6), D(12), D(12));
        }
    } else if (fav) {
        // 加载完成：显示网站图标（标题前）
        hasIconArea = true;
        Gdiplus::Graphics g(dc);
        g.SetInterpolationMode(Gdiplus::InterpolationModeHighQuality);
        g.DrawImage(fav, (INT)r.left + D(10), (INT)icCy - D(8), D(16), D(16));
    }
    if (hasIconArea) textL = r.left + D(30);  // 图标(10~26)与标题间留 4px 空隙
    // 文字
    SetBkMode(dc, TRANSPARENT);
    SetTextColor(dc, active ? g_chromeTextOn : g_chromeTextOff);
    HFONT f = (HFONT)SendMessageW(g_hwnd, WM_GETFONT, 0, 0);
    if (!f) f = (HFONT)UiFont();
    HFONT of = (HFONT)SelectObject(dc, f);
    RECT tr = { textL, r.top, r.right - D(8), r.bottom };
    DrawTextW(dc, text.c_str(), -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
    SelectObject(dc, of);
}

// 画 ✕（细线十字，比字形稳定）
static void DrawX(HDC dc, int cx, int cy, int s, COLORREF col) {
    s = D(s);
    HPEN p = CreatePen(PS_SOLID, max(1, D(1)), col);
    HPEN op = (HPEN)SelectObject(dc, p);
    MoveToEx(dc, cx - s, cy - s, nullptr); LineTo(dc, cx + s, cy + s);
    MoveToEx(dc, cx + s, cy - s, nullptr); LineTo(dc, cx - s, cy + s);
    SelectObject(dc, op);
    DeleteObject(p);
}
static void DrawPlus(HDC dc, int cx, int cy, int s, COLORREF col) {
    s = D(s);
    HPEN p = CreatePen(PS_SOLID, max(1, D(1)), col);
    HPEN op = (HPEN)SelectObject(dc, p);
    MoveToEx(dc, cx - s, cy, nullptr); LineTo(dc, cx + s, cy);
    MoveToEx(dc, cx, cy - s, nullptr); LineTo(dc, cx, cy + s);
    SelectObject(dc, op);
    DeleteObject(p);
}
// 矢量文件夹图标（仿 Chrome：黄棕主体 + 顶部标签）
static void DrawFolderIcon(HDC dc, int x, int y, int s, COLORREF fill, COLORREF line) {
    s = D(s);
    HRGN lab = CreateRoundRectRgn(x + (int)(s * 0.22f), y, x + (int)(s * 0.66f), y + (int)(s * 0.34f), s / 5, s / 5);
    HRGN body = CreateRoundRectRgn(x + (int)(s * 0.08f), y + (int)(s * 0.2f), x + (int)(s * 0.94f), y + s, s / 4, s / 4);
    HBRUSH fb = CreateSolidBrush(fill);
    FillRgn(dc, lab, fb);
    FillRgn(dc, body, fb);
    DeleteObject(fb);
    HPEN lp = CreatePen(PS_SOLID, max(1, D(1)), line);
    HPEN olp = (HPEN)SelectObject(dc, lp);
    HBRUSH ob = (HBRUSH)SelectObject(dc, (HBRUSH)GetStockObject(NULL_BRUSH));
    RoundRect(dc, x + (int)(s * 0.08f), y + (int)(s * 0.2f), x + (int)(s * 0.94f), y + s, s / 4, s / 4);
    SelectObject(dc, ob);
    SelectObject(dc, olp);
    DeleteObject(lp);
    DeleteObject(lab);
    DeleteObject(body);
}
// 矢量右双箭头 ">>"（更多按钮）
static void DrawChevR2(HDC dc, int cx, int cy, int s, COLORREF col) {
    s = D(s);
    HPEN p = CreatePen(PS_SOLID, max(1, D(2)), col);
    HPEN op = (HPEN)SelectObject(dc, p);
    int h = s, x0 = cx - s;
    MoveToEx(dc, x0 - s / 2, cy - h, nullptr);
    LineTo(dc, x0 + s / 2, cy);
    LineTo(dc, x0 - s / 2, cy + h);
    MoveToEx(dc, x0 + s / 2, cy - h, nullptr);
    LineTo(dc, x0 + 3 * s / 2, cy);
    LineTo(dc, x0 + s / 2, cy + h);
    SelectObject(dc, op);
    DeleteObject(p);
}
// 信息图案 (i)（圆圈 + i）：rPx 为物理半径；filled=true 时以 fillCol 实心填充、以 col 画 i
// 小尺寸信息图标：圆形（标签「实时信息/预警信息」前缀用，5 设计像素下圆最清晰）
static void DrawInfoIcon(HDC dc, int cx, int cy, int rPx, COLORREF col, bool filled = false, COLORREF fillCol = 0) {
    int r = rPx;
    if (r < 6) r = 6;
    if (filled) {
        HBRUSH fb = CreateSolidBrush(fillCol);
        HPEN fp = CreatePen(PS_SOLID, 1, fillCol);
        HGDIOBJ ob = SelectObject(dc, fb);
        HGDIOBJ op = SelectObject(dc, fp);
        Ellipse(dc, cx - r, cy - r, cx + r, cy + r);
        SelectObject(dc, ob);
        SelectObject(dc, op);
        DeleteObject(fb);
        DeleteObject(fp);
    } else {
        HPEN p = CreatePen(PS_SOLID, max(1, D(2)), col);
        HPEN op = (HPEN)SelectObject(dc, p);
        HBRUSH ob = (HBRUSH)SelectObject(dc, (HBRUSH)GetStockObject(NULL_BRUSH));
        Ellipse(dc, cx - r, cy - r, cx + r, cy + r);
        SelectObject(dc, ob);
        SelectObject(dc, op);
        DeleteObject(p);
    }
    HBRUSH ib = CreateSolidBrush(col);
    HGDIOBJ ob2 = SelectObject(dc, ib);
    int dot = (std::max)(2, D(2));
    int dotY = cy - r + D(3);
    Ellipse(dc, cx - dot / 2, dotY, cx - dot / 2 + dot + 1, dotY + dot + 1);
    RECT st = { cx - (std::max)(1, D(1)), cy, cx + (std::max)(1, D(1)) + 1, cy + r - D(3) };
    FillRect(dc, &st, ib);
    SelectObject(dc, ob2);
    DeleteObject(ib);
}

// 圆角凸多边形路径（屏幕坐标，顶点按顺时针）：每角沿两邻边内缩 rad，用 AngleArc 连弧
static void PathRoundPoly(HDC dc, const POINT* pts, int n, int rad) {
    if (rad < 1) rad = 1;
    double ax[8], ay[8], bx[8], by[8];
    for (int i = 0; i < n; ++i) {
        const POINT v = pts[i], p = pts[(i + n - 1) % n], q = pts[(i + 1) % n];
        double d1 = sqrt((double)(v.x - p.x) * (v.x - p.x) + (double)(v.y - p.y) * (v.y - p.y));
        double d2 = sqrt((double)(q.x - v.x) * (q.x - v.x) + (double)(q.y - v.y) * (q.y - v.y));
        if (d1 < 1.0) d1 = 1.0;
        if (d2 < 1.0) d2 = 1.0;
        ax[i] = v.x + (p.x - v.x) * rad / d1;   ay[i] = v.y + (p.y - v.y) * rad / d1;
        bx[i] = v.x + (q.x - v.x) * rad / d2;   by[i] = v.y + (q.y - v.y) * rad / d2;
    }
    MoveToEx(dc, (int)ax[0], (int)ay[0], nullptr);
    const double K = 0.5522847498;               // 三次贝塞尔逼近圆弧的控制点系数
    for (int i = 0; i < n; ++i) {
        if (i > 0) LineTo(dc, (int)ax[i], (int)ay[i]);      // 上一条边的剩余段
        POINT bc[3];
        bc[0].x = (LONG)(ax[i] + (pts[i].x - ax[i]) * K);   // 控制点 1
        bc[0].y = (LONG)(ay[i] + (pts[i].y - ay[i]) * K);
        bc[1].x = (LONG)(bx[i] + (pts[i].x - bx[i]) * K);   // 控制点 2
        bc[1].y = (LONG)(by[i] + (pts[i].y - by[i]) * K);
        bc[2].x = (LONG)bx[i];                              // 弧终点（本角另一侧切点）
        bc[2].y = (LONG)by[i];
        if (bc[0].x == (LONG)ax[i] && bc[0].y == (LONG)ay[i]) bc[0].x += 1;   // 防退化
        PolyBezierTo(dc, bc, 3);
    }
    CloseFigure(dc);
}

// 信息流按钮图标：圆角三角形（三个角圆润）+ 内部小写 i
static void DrawInfoTri(HDC dc, int cx, int cy, int rPx, COLORREF col, bool filled = false, COLORREF fillCol = 0) {
    int r = rPx;
    if (r < 6) r = 6;
    POINT tri[3];
    tri[0].x = cx;                     tri[0].y = cy - r;                 // 顶角
    tri[1].x = cx + (int)(r * 0.95);   tri[1].y = cy + (int)(r * 0.70);   // 右下
    tri[2].x = cx - (int)(r * 0.95);   tri[2].y = cy + (int)(r * 0.70);   // 左下
    const int rad = (std::max)(D(2), r / 5);                               // 三处一致的圆角半径（圆润但不过头）
    if (filled) {
        HBRUSH fb = CreateSolidBrush(fillCol);
        HPEN fp = CreatePen(PS_SOLID, 1, fillCol);
        HGDIOBJ ob = SelectObject(dc, fb);
        HGDIOBJ op = SelectObject(dc, fp);
        BeginPath(dc);
        PathRoundPoly(dc, tri, 3, rad);
        EndPath(dc);
        FillPath(dc);
        SelectObject(dc, ob);
        SelectObject(dc, op);
        DeleteObject(fb);
        DeleteObject(fp);
    } else {
        HPEN p = CreatePen(PS_SOLID, (std::max)(1, D(2)), col);
        HPEN op = (HPEN)SelectObject(dc, p);
        HBRUSH ob = (HBRUSH)SelectObject(dc, (HBRUSH)GetStockObject(NULL_BRUSH));
        BeginPath(dc);
        PathRoundPoly(dc, tri, 3, rad);
        EndPath(dc);
        StrokePath(dc);
        SelectObject(dc, ob);
        SelectObject(dc, op);
        DeleteObject(p);
    }
    // 小写 i：三角形可视重心偏下，故整体下移、按 0.72 缩小（避免贴着斜边）
    int dot = (std::max)(2, (int)(D(2) * 0.72));
    int iTop = cy - (int)(r * 0.30);
    HBRUSH ib = CreateSolidBrush(col);
    HGDIOBJ ob2 = SelectObject(dc, ib);
    Ellipse(dc, cx - dot / 2, iTop, cx - dot / 2 + dot + 1, iTop + dot + 1);
    RECT st = { cx - (std::max)(1, (int)(D(1) * 0.72)), iTop + dot + (std::max)(1, D(1)),
                cx + (std::max)(1, (int)(D(1) * 0.72)) + 1, iTop + dot + (int)(r * 0.62) };
    FillRect(dc, &st, ib);
    SelectObject(dc, ob2);
    DeleteObject(ib);
}

// 精美工作台图标：主色圆角方块 + 2×2 镂空格子（现代 dashboard 观感，任意 DPI 清晰）
static void DrawWorkbenchIcon(HDC dc, int cx, int cy, int s, COLORREF accent, COLORREF inner) {
    s = D(s);
    if (s < 6) s = 6;
    const int pad = (std::max)(2, D(2));
    const int gap = (std::max)(2, D(2));
    int cell = (2 * s - 2 * pad - gap) / 2;
    if (cell < 2) cell = 2;
    HRGN outer = CreateRoundRectRgn(cx - s, cy - s, cx + s + 1, cy + s + 1, D(6), D(6));
    HBRUSH ab = CreateSolidBrush(accent);
    FillRgn(dc, outer, ab);
    DeleteObject(ab);
    DeleteObject(outer);
    HBRUSH ib = CreateSolidBrush(inner);
    for (int i = 0; i < 2; i++) {
        for (int j = 0; j < 2; j++) {
            int x0 = cx - s + pad + j * (cell + gap);
            int y0 = cy - s + pad + i * (cell + gap);
            HRGN c = CreateRoundRectRgn(x0, y0, x0 + cell + 1, y0 + cell + 1, D(2), D(2));
            FillRgn(dc, c, ib);
            DeleteObject(c);
        }
    }
    DeleteObject(ib);
}

// 矢量小房子（工作台/主页）
static void DrawHomeIcon(HDC dc, int cx, int cy, int s, COLORREF col) {
    // 精致办公桌（线性）：显示器空心屏 + 底座 + 桌面 + 桌腿 + 键盘
    s = D(s);
    HPEN p = CreatePen(PS_SOLID, max(1, D(1)), col);
    HPEN op = (HPEN)SelectObject(dc, p);
    HBRUSH sb = CreateSolidBrush(col);
    // 显示器屏幕（空心矩形）
    HBRUSH ob = (HBRUSH)SelectObject(dc, (HBRUSH)GetStockObject(NULL_BRUSH));
    Rectangle(dc, cx - 6, cy - s - 1, cx, cy - 1);
    // 屏底座（小实心块）
    SelectObject(dc, sb);
    Rectangle(dc, cx - 7, cy - 1, cx + 1, cy);
    // 桌面横板 + 键盘 + 桌腿
    Rectangle(dc, cx - s - 1, cy, cx + s + 1, cy + 2);   // 桌面
    Rectangle(dc, cx + 2, cy - 2, cx + s - 1, cy);       // 键盘（桌面右上）
    Rectangle(dc, cx - s - 1, cy + 2, cx - s + 1, cy + 4);  // 左腿
    Rectangle(dc, cx + s - 1, cy + 2, cx + s + 1, cy + 4);  // 右腿
    SelectObject(dc, ob);
    SelectObject(dc, op);
    DeleteObject(p);
    DeleteObject(sb);
}

// 颜色按比例混合（a*(100-p)/100 + b*p/100）—— hover 主色混染质感
static COLORREF BlendCol(COLORREF a, COLORREF b, int pct) {
    if (pct <= 0) return a;
    if (pct >= 100) return b;
    return RGB((GetRValue(a) * (100 - pct) + GetRValue(b) * pct) / 100,
               (GetGValue(a) * (100 - pct) + GetGValue(b) * pct) / 100,
               (GetBValue(a) * (100 - pct) + GetBValue(b) * pct) / 100);
}


// hover 动画帧：进度向目标（ME_HOT?100:0）趋近，~110ms 完成（cubic 近似）
static void HoverAnimTick() {
    bool animating = false;
    for (auto it = g_hoverAnim.begin(); it != g_hoverAnim.end();) {
        HWND h = it->first;
        if (!IsWindow(h)) { it = g_hoverAnim.erase(it); continue; }
        int cur = it->second;
        int tgt = GetPropW(h, L"ME_HOT") ? 100 : 0;
        if (cur != tgt) {
            int nxt = cur + (tgt > cur ? 14 : -14);  // ~7 帧 ≈ 112ms
            if ((tgt > cur && nxt > tgt) || (tgt < cur && nxt < tgt)) nxt = tgt;
            it->second = nxt;
            InvalidateRect(h, nullptr, FALSE);  // 不擦除背景（WM_DRAWITEM 总是完整 FillRect），避免闪烁
            {   // 标签 hover 变化时同步重绘它的 ✕ 按钮（否则 ✕ 只在被单独重绘时才出现 = 用户看到"关闭图标隐形"）
                int id = GetDlgCtrlID(h);
                if (id >= 3000 && id < 4000) {
                    if (HWND cl = GetDlgItem(g_hwnd, 4000 + (id - 3000))) InvalidateRect(cl, nullptr, FALSE);
                } else if (id == ID_TAB_WORKBENCH) {
                    if (HWND cl = GetDlgItem(g_hwnd, ID_TAB_WB_CLOSE)) InvalidateRect(cl, nullptr, FALSE);
                }
            }
            animating = true;
            ++it;
        } else if (cur == 0) {
            it = g_hoverAnim.erase(it);  // 淡出完成 → 移除
        } else {
            ++it;  // 稳定在 100（hover 中）
        }
    }
    {   // 诊断：动画是否长期不收敛（每帧重绘标签的根因之一）
        static int ticks = 0;
        static int dOn2 = -1;
        if (dOn2 < 0) dOn2 = (::GetFileAttributesW((AppDir() + L"_dev/draw_on").c_str()) != INVALID_FILE_ATTRIBUTES) ? 1 : 0;
        if (dOn2) {
            if (animating) ticks++; else ticks = 0;
            if (ticks > 0 && (ticks % 30) == 0) {
                FILE* af = nullptr;
                if (_wfopen_s(&af, (AppDir() + L"_dev/draw.log").c_str(), L"a") == 0 && af) {
                    for (auto& kv : g_hoverAnim)
                        fprintf(af, "anim hwnd=%d cur=%d hot=%d t=%lu\n", (int)(INT_PTR)kv.first, kv.second,
                                GetPropW(kv.first, L"ME_HOT") ? 1 : 0, (unsigned long)GetTickCount());
                    fclose(af);
                }
            }
        }
    }
    if (!animating) KillTimer(g_hwnd, ID_HOVER_ANIM_TIMER);
}

// 触发某按钮 hover 过渡动画（入 map + 启动帧定时器）
static void HoverKick(HWND h) {
    if (!h || !g_hwnd) return;
    // 首次进入：ME_HOT 已置 1 → 初始进度 0（从透明开始淡入）；离开时不重置（保持 100 淡出）
    if (!g_hoverAnim.count(h)) g_hoverAnim[h] = GetPropW(h, L"ME_HOT") ? 0 : 100;
    SetTimer(g_hwnd, ID_HOVER_ANIM_TIMER, 16, nullptr);
}

// WM_DRAWITEM：标签 / × / ＋ / 窗口按钮（最小化/最大化/关闭）
static COLORREF AddrPillColor();   // 地址栏胶囊底色（定义在后）

// 自绘块的双缓冲：全部画进内存 DC，最后一次性 BitBlt（避免逐元素绘制被采到中间态 → 闪）
struct ChromeBuf {
    HDC target = nullptr, mem = nullptr;
    HBITMAP bmp = nullptr;
    HGDIOBJ oldBmp = nullptr;
    RECT r = {};
    void begin(HDC t, const RECT& rc) {
        target = t; r = rc;
        mem = CreateCompatibleDC(t);
        bmp = CreateCompatibleBitmap(t, rc.right - rc.left, rc.bottom - rc.top);
        oldBmp = SelectObject(mem, bmp);
        // 视口原点平移：让内部代码继续用「控件坐标」绘制
        SetViewportOrgEx(mem, -rc.left, -rc.top, nullptr);
    }
    void end() {
        if (!mem) return;
        SetViewportOrgEx(mem, 0, 0, nullptr);
        BitBlt(target, r.left, r.top, r.right - r.left, r.bottom - r.top, mem, 0, 0, SRCCOPY);
        SelectObject(mem, oldBmp);
        DeleteObject(bmp);
        DeleteDC(mem);
        mem = nullptr;
    }
};

static bool ChromeDrawItem(int id, DRAWITEMSTRUCT* ds) {
    HDC dc = ds->hDC;
    RECT r = ds->rcItem;
    if (id == ID_TAB_WORKBENCH) {
        // "工作台"标签（激活态 = 工作台/面板模式；hover 非激活时背景过渡）
        DrawChromeTab(dc, r, g_consoleMode, L"工作台", false, g_consoleMode ? nullptr : ds->hwndItem);
        return true;
    }
    if (id == ID_TAB_WB_CLOSE) {
        // 工作台标签的 ✕：底色必须与"所属标签"完全一致，否则标签上会显出 ✕ 的圆角轮廓
        bool active = g_consoleMode;
        int hoverProg = 0;
        if (HWND owner = GetDlgItem(g_hwnd, ID_TAB_WORKBENCH)) {
            auto it = g_hoverAnim.find(owner);
            if (it != g_hoverAnim.end()) hoverProg = it->second;
        }
        const bool selfHotWb = GetPropW(ds->hwndItem, L"ME_HOT") != nullptr;
        const int wbTabProg = hoverProg;
        const int wbVisProg = (wbTabProg > 0 || selfHotWb) ? 100 : 0;
        {
            COLORREF bg = active ? g_chromeActive : BlendCol(g_chromeBar, g_chromeTextOn, 7 * wbTabProg / 100);
            HBRUSH br = CreateSolidBrush(bg);
            RECT fr = { r.left - D(1), r.top, r.right + D(1), r.bottom };
            HRGN frg = CreateRoundRectRgn(fr.left, fr.top, fr.right, fr.bottom + D(12), D(9), D(9));
            {   // 左侧方角：与所属标签的底色无缝衔接（不留缺口）
                HRGN fq = CreateRectRgn(fr.left, fr.top, (fr.left + fr.right) / 2, fr.bottom + D(12));
                CombineRgn(frg, frg, fq, RGN_OR);
                DeleteObject(fq);
            }
            FillRgn(dc, frg, br);
            DeleteObject(frg);
            DeleteObject(br);
            HBRUSH br2 = CreateSolidBrush(bg);
            RECT bt = { r.left, r.bottom - D(4), r.right, r.bottom };
            FillRect(dc, &bt, br2);
            DeleteObject(br2);
        }
        // Chrome：✕ 只在「激活标签」或「鼠标真在该标签上」时显现；hover 带圆形底
        bool tabHot = (wbVisProg > 0);
        if (active || tabHot) {
            int ccx = (r.left + r.right) / 2, ccy = (r.top + r.bottom) / 2;
            if (tabHot) {
                int rr2 = D(9);
                COLORREF hbg = BlendCol(active ? g_chromeActive : g_chromeBar, g_chromeTextOn, 12);
                HBRUSH hb = CreateSolidBrush(hbg);
                HPEN hpn = CreatePen(PS_SOLID, 1, hbg);
                HGDIOBJ o1 = SelectObject(dc, hb), o2 = (HGDIOBJ)SelectObject(dc, hpn);
                Ellipse(dc, ccx - rr2, ccy - rr2, ccx + rr2 + 1, ccy + rr2 + 1);
                SelectObject(dc, o1); SelectObject(dc, o2);
                DeleteObject(hb); DeleteObject(hpn);
            }
            DrawX(dc, ccx, ccy, 4, ContrastFg(active ? g_chromeActive : g_chromeBar, g_chromeIcon));
        }
        return true;
    }
    if (id >= 3000 && id < 4000) {
        // 标签按钮
        int idx = id - 3000;
        std::wstring text;
        bool loading = false;
        Gdiplus::Image* fav = nullptr;
        if (idx >= 0 && idx < (int)g_tabs.size()) { text = g_tabs[idx].title; loading = g_tabs[idx].loading; fav = g_tabs[idx].fav; }
        if (idx >= 0 && idx < (int)g_tabs.size() && text.find(L"http") == 0) text.clear();   // 标题=URL 时按空处理
        if (text.empty() && idx >= 0 && idx < (int)g_tabs.size() && !g_tabs[idx].url.empty()) {
            std::wstring u = g_tabs[idx].url;                       // 标题未就绪时退化为主机名
            size_t sp = u.find(L"://");
            if (sp != std::wstring::npos) u = u.substr(sp + 3);
            size_t sl = u.find(L'/');
            if (sl != std::wstring::npos) u = u.substr(0, sl);
            text = u;
        }
        bool active = (idx == g_activeTab);
        {   // 诊断（仅当 _dev/draw_on 存在）：记录每次标签重绘的文本长度与裁剪区
            static int diagOn = -1;
            if (diagOn < 0) diagOn = (::GetFileAttributesW((AppDir() + L"_dev/draw_on").c_str()) != INVALID_FILE_ATTRIBUTES) ? 1 : 0;
            if (diagOn) {
                RECT cb = {}; int cw = 0, ch = 0;
                if (GetClipBox(dc, &cb) != ERROR) { cw = cb.right - cb.left; ch = cb.bottom - cb.top; }
                FILE* f = nullptr;
                if (_wfopen_s(&f, (AppDir() + L"_dev/draw.log").c_str(), L"a") == 0 && f) {
                    fprintf(f, "tab id=%d idx=%d text=%d loading=%d active=%d clip=%dx%d t=%lu\n",
                            id, idx, (int)text.size(), (int)loading, (int)active, cw, ch,
                            (unsigned long)GetTickCount());
                    fclose(f);
                }
            }
        }
        {   // 双缓冲：hover/加载动画 60fps 重绘时，整块一次 BitBlt，避免文字逐帧重画产生抖动
            ChromeBuf tb;
            tb.begin(dc, r);
            DrawChromeTab(tb.mem, r, active, text, loading, active ? nullptr : ds->hwndItem, fav);
            tb.end();
        }
        return true;
    }
    if (id >= 4000 && id < 4100) {
        // × 关闭：与所属标签同底色（非激活透明，hover 显浅灰）
        int idx = id - 4000;
        bool active = (idx == g_activeTab);
        int hoverProg = 0;
        if (HWND owner = (idx >= 0) ? GetDlgItem(g_hwnd, 3000 + idx) : nullptr) {   // 跟随所属标签的 hover
            auto it = g_hoverAnim.find(owner);
            if (it != g_hoverAnim.end()) hoverProg = it->second;
        }
        // ✕ 自身 hover 只影响「✕ 是否显现」，不参与底色计算（否则 ✕ 区块会比标签深一档，出现竖向接缝）
        const bool selfHot = GetPropW(ds->hwndItem, L"ME_HOT") != nullptr;
        const int tabProg = hoverProg;
        const int visProg = (tabProg > 0 || selfHot) ? 100 : 0;
        {
            // 与左侧标签同底色、同高度；左半方角、右上圆角、底部方角 —— 两块拼成一个 Chrome 标签
            COLORREF bg = active ? g_chromeActive : BlendCol(g_chromeBar, g_chromeTextOn, 7 * tabProg / 100);
            const int rad = D(10);
            HRGN frg = CreateRoundRectRgn(r.left, r.top, r.right + 1, r.bottom + 1, rad, rad);
            {   // 左半方角
                HRGN fq = CreateRectRgn(r.left, r.top, (r.left + r.right) / 2, r.bottom + 1);
                CombineRgn(frg, frg, fq, RGN_OR);
                DeleteObject(fq);
            }
            {   // 底部方角
                HRGN fq2 = CreateRectRgn(r.left, r.bottom - rad, r.right + 1, r.bottom + 1);
                CombineRgn(frg, frg, fq2, RGN_OR);
                DeleteObject(fq2);
            }
            HBRUSH br = CreateSolidBrush(bg);
            FillRgn(dc, frg, br);
            DeleteObject(br);
            DeleteObject(frg);
        }
        {   // Chrome：✕ 只在激活标签或鼠标在标签/✕ 上时显现；hover 时带圆形底
            bool tabHot2 = (visProg > 0);
            if (active || tabHot2) {
                int ccx = (r.left + r.right) / 2, ccy = (r.top + r.bottom) / 2;
                if (tabHot2) {
                    int rr2 = D(9);
                    COLORREF hbg = BlendCol(active ? g_chromeActive : g_chromeBar, g_chromeTextOn, 16);
                    HBRUSH hb = CreateSolidBrush(hbg);
                    HPEN hpn = CreatePen(PS_SOLID, 1, hbg);
                    HGDIOBJ o1 = SelectObject(dc, hb), o2 = (HGDIOBJ)SelectObject(dc, hpn);
                    Ellipse(dc, ccx - rr2, ccy - rr2, ccx + rr2 + 1, ccy + rr2 + 1);
                    SelectObject(dc, o1); SelectObject(dc, o2);
                    DeleteObject(hb); DeleteObject(hpn);
                }
                DrawX(dc, ccx, ccy, 4, ContrastFg(active ? g_chromeActive : g_chromeBar, g_chromeIcon));   // 保证与底色有 3:1
            }
        }
        return true;
    }
    if (id >= ID_BM_BASE && id < ID_BM_MANAGE) {
        // 收藏项（Chrome 书签样式）：favicon/文件夹矢量图标 + 名称（紧凑 12px）
        // 整块双缓冲：hover 渐变逐帧重绘时不会闪（内存 DC 画完再一次性 BitBlt）
        ChromeBuf cbuf;
        cbuf.begin(dc, r);
        HDC dcReal = dc;
        dc = cbuf.mem;
        struct BufFlush {   // 作用域退出时天然刷屏（含提前 return 的分支）
            ChromeBuf* b; HDC t; RECT r;
            ~BufFlush() { if (b->mem) { b->target = t; b->r = r; b->end(); } }
        } flush{ &cbuf, dcReal, r };
        int idx = id - ID_BM_BASE;
        auto all = AppCore::inst().listBookmarks();
        std::vector<Bookmark> bms;  // 根级过滤（与 RefreshBookmarkBar 一致）
        for (auto& b : all) if (b.parentId == 0) bms.push_back(b);
        if (idx >= 0 && idx < (int)bms.size()) {
            const Bookmark& bm = bms[idx];
            // 先铺满整块收藏条底色：配合 WM_ERASEBKGND 抑制，消除 hover 动画逐帧擦背景导致的灰闪
            HBRUSH bgChip = CreateSolidBrush(g_chromeActive);
            FillRect(dc, &r, bgChip);
            DeleteObject(bgChip);
            // hover：透明 → 圆角浅灰渐变（仿 Chrome 书签 hover）
            int hoverProg = 0;
            auto ha = g_hoverAnim.find(ds->hwndItem);
            if (ha != g_hoverAnim.end()) hoverProg = ha->second;
            if (hoverProg > 0) {
                bool pressed = (ds->itemState & ODS_SELECTED) != 0;
                COLORREF bgb = pressed ? BlendCol(g_chromeActive, g_chromeTextOn, 14)
                                       : BlendCol(g_chromeActive, g_chromeTextOn, 9 * hoverProg / 100);
                HRGN hr = CreateRoundRectRgn(r.left + D(3), r.top + D(4), r.right - D(3), r.bottom - D(4), D(8), D(8));
                HBRUSH bmb = CreateSolidBrush(bgb);
                FillRgn(dc, hr, bmb);
                DeleteObject(bmb);
                DeleteObject(hr);
            }
            int icX = r.left + D(6);
            int icY = r.top + (r.bottom - r.top - D(16)) / 2;
            if (bm.isFolder) {
                // 矢量文件夹图标（Chrome 黄棕）
                DrawFolderIcon(dc, icX, icY, 16, RGB(236, 190, 84), RGB(198, 145, 40));
            } else {
                // 网站 favicon（如有）
                Gdiplus::Image* ic = nullptr;
                auto it = g_iconCache.find(bm.id);
                if (it != g_iconCache.end()) ic = it->second;
                if (ic) {
                    Gdiplus::Graphics g(dc);
                    g.SetInterpolationMode(Gdiplus::InterpolationModeHighQuality);
                    g.DrawImage(ic, (INT)icX, (INT)icY, D(16), D(16));
                }
            }
            SetBkMode(dc, TRANSPARENT);
            SetTextColor(dc, g_chromeTextOn);
            HFONT of = (HFONT)SelectObject(dc, GetFontBm());
            RECT tr = { r.left + D(26), r.top + D(1), r.right - D(3), r.bottom - D(1) };
            DrawTextW(dc, u8to16(bm.name).c_str(), -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
            SelectObject(dc, of);
        }
        return true;
    }
    if (id == ID_TAB_NEW) {
        // ＋：紧跟在最后一个标签后（Chrome：条底色 + hover 圆底）
        int hp = 0;
        auto ha = g_hoverAnim.find(ds->hwndItem);
        if (ha != g_hoverAnim.end()) hp = ha->second;
        HBRUSH bb = CreateSolidBrush(g_chromeBar);
        FillRect(dc, &r, bb);
        DeleteObject(bb);
        int cx = (r.left + r.right) / 2, cy = (r.top + r.bottom) / 2;
        if (hp > 3) {
            int rad = D(13);
            COLORREF hc = BlendCol(g_chromeBar, g_chromeTextOn, 10 * hp / 100);
            HBRUSH hb = CreateSolidBrush(hc);
            HPEN hpn = CreatePen(PS_SOLID, 1, hc);
            HGDIOBJ o1 = SelectObject(dc, hb), o2 = (HGDIOBJ)SelectObject(dc, hpn);
            Ellipse(dc, cx - rad, cy - rad, cx + rad + 1, cy + rad + 1);
            SelectObject(dc, o1); SelectObject(dc, o2);
            DeleteObject(hb); DeleteObject(hpn);
        }
        DrawPlus(dc, cx, cy, 6, ContrastFg(g_chromeBar, g_chromeIcon));
        return true;
    }
    if (id == ID_BM_STREAM_EN) {
        // 「启用」复选框：信息流信息获取总开关（勾选框 + 文字）
        bool on = g_streamEnabled;
        bool pressed = (ds->itemState & ODS_SELECTED) != 0;
        int hoverProg = 0;
        auto ha = g_hoverAnim.find(ds->hwndItem);
        if (ha != g_hoverAnim.end()) hoverProg = ha->second;
        {  // hover 圆角底（同收藏栏按钮）
            COLORREF bg = pressed ? BlendCol(g_chromeBar, g_chromeAcc, 16)
                                  : BlendCol(g_chromeBar, g_chromeTextOn, 7 * hoverProg / 100);
            HRGN hr = CreateRoundRectRgn(r.left + D(2), r.top + D(3), r.right - D(2), r.bottom - D(3), D(6), D(6));
            HBRUSH bb = CreateSolidBrush(bg);
            FillRgn(dc, hr, bb);
            DeleteObject(bb);
            DeleteObject(hr);
        }
        // 勾选框：14x14 圆角方块（启用=白底绿勾，停用=灰白底空心）
        int cb = D(14), cy = (r.top + r.bottom) / 2 - cb / 2, cx = r.left + D(9);
        HBRUSH fb = CreateSolidBrush(on ? RGB(255, 255, 255) : g_chromeBar);
        HPEN fp = CreatePen(PS_SOLID, 1, on ? RGB(80, 170, 100) : g_chromeIcon);
        HGDIOBJ oo = SelectObject(dc, fp);
        HGDIOBJ ob = SelectObject(dc, fb);
        RoundRect(dc, cx, cy, cx + cb, cy + cb, D(4), D(4));
        if (on) {
            HPEN gp = CreatePen(PS_SOLID, max(1, D(2)), RGB(80, 170, 100));
            SelectObject(dc, gp);
            POINT pts[3] = { { cx + D(3), cy + D(7) }, { cx + D(6), cy + D(10) }, { cx + D(11), cy + D(3) } };
            Polyline(dc, pts, 3);
            DeleteObject(gp);
        }
        SelectObject(dc, oo);
        SelectObject(dc, ob);
        DeleteObject(fp);
        DeleteObject(fb);
        SetBkMode(dc, TRANSPARENT);
        SetTextColor(dc, on ? g_chromeTextOn : g_chromeIcon);
        HFONT of = (HFONT)SelectObject(dc, GetFontBm());
        RECT tr = { r.left + D(29), r.top + D(1), r.right - D(4), r.bottom - D(1) };
        DrawTextW(dc, L"启用", -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
        SelectObject(dc, of);
        return true;
    }
    if (id == ID_STREAM_AIFILTER || id == ID_ALERT_JUDGE) {
        // 「AI过滤」（g_aiFilter：采集去广告）与「AI研判」（g_aiJudge：入库预警先研判）为独立开关
        bool isJudge = (id == ID_ALERT_JUDGE);
        bool on = isJudge ? g_aiJudge : g_aiFilter;
        bool pressed = (ds->itemState & ODS_SELECTED) != 0;
        int hoverProg = 0;
        auto ha = g_hoverAnim.find(ds->hwndItem);
        if (ha != g_hoverAnim.end()) hoverProg = ha->second;
        {  // 底色 = 所在面板底色（右栏为 g_themeEditBg）→ 平时完全融入，不再出现一圈亮框
            COLORREF base = g_chromeBar;
            COLORREF bg = pressed ? BlendCol(base, g_chromeAcc, 16)
                                  : BlendCol(base, g_chromeTextOn, 7 * hoverProg / 100);
            HRGN hr = CreateRoundRectRgn(r.left + D(2), r.top + D(3), r.right - D(2), r.bottom - D(3), D(6), D(6));
            HBRUSH bb = CreateSolidBrush(bg);
            FillRgn(dc, hr, bb);
            DeleteObject(bb);
            DeleteObject(hr);
        }
        // 勾选框：14x14 圆角方块（启用=白底绿勾，停用=灰白底空心）
        int cb = D(14), cy = (r.top + r.bottom) / 2 - cb / 2, cx = r.left + D(9);
        HBRUSH fb = CreateSolidBrush(on ? RGB(255, 255, 255) : g_chromeBar);
        HPEN fp = CreatePen(PS_SOLID, 1, on ? RGB(80, 170, 100) : g_chromeIcon);
        HGDIOBJ oo = SelectObject(dc, fp);
        HGDIOBJ ob = SelectObject(dc, fb);
        RoundRect(dc, cx, cy, cx + cb, cy + cb, D(4), D(4));
        if (on) {
            HPEN gp = CreatePen(PS_SOLID, max(1, D(2)), RGB(80, 170, 100));
            SelectObject(dc, gp);
            POINT pts[3] = { { cx + D(3), cy + D(7) }, { cx + D(6), cy + D(10) }, { cx + D(11), cy + D(3) } };
            Polyline(dc, pts, 3);
            DeleteObject(gp);
        }
        SelectObject(dc, oo);
        SelectObject(dc, ob);
        DeleteObject(fp);
        DeleteObject(fb);
        SetBkMode(dc, TRANSPARENT);
        SetTextColor(dc, on ? g_chromeTextOn : g_chromeIcon);
        HFONT of = (HFONT)SelectObject(dc, GetFontBm());
        RECT tr = { r.left + D(29), r.top + D(1), r.right - D(4), r.bottom - D(1) };
        DrawTextW(dc, isJudge ? L"AI研判" : L"AI过滤", -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
        SelectObject(dc, of);
        return true;
    }
    if (id == ID_ALERT_CAP) {
        // 预警区状态行（单行）：只显示 AI 研判过程（无状态时不画文字，仅淡底）
        COLORREF bg = BlendCol(g_chromeActive, g_chromeTextOn, 5);
        int hoverProg = 0;
        auto ha = g_hoverAnim.find(ds->hwndItem);
        if (ha != g_hoverAnim.end()) hoverProg = ha->second;
        if (hoverProg > 0) bg = BlendCol(bg, g_chromeAcc, 14 * hoverProg / 100);
        HBRUSH bb = CreateSolidBrush(bg);
        FillRect(dc, &r, bb);
        DeleteObject(bb);
        if (!g_gateStatus.empty()) {
            SetBkMode(dc, TRANSPARENT);
            SetTextColor(dc, g_gateStatusColor ? g_gateStatusColor : g_chromeIcon);
            HFONT of = (HFONT)SelectObject(dc, GetFontBm());
            RECT t1 = { r.left + 10, r.top + 1, r.right - 4, r.bottom - 1 };
            DrawTextW(dc, u8to16(g_gateStatus).c_str(), -1, &t1, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
            SelectObject(dc, of);
        }
        return true;
    }
    if (id == ID_STREAM_LABEL || id == ID_ALERT_LABEL) {
        // 右栏小节标签：靠右「(i) 文字」（信息图标 + 标题）；底色 = 面板底色
        int hov = 0;
        {
            auto ha = g_hoverAnim.find(ds->hwndItem);
            if (ha != g_hoverAnim.end()) hov = ha->second;
        }
        HBRUSH b = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 6 * hov / 100));
        FillRect(dc, &r, b);
        DeleteObject(b);
        std::wstring lt = (id == ID_STREAM_LABEL) ? L"实时信息" : L"预警信息";
        SetBkMode(dc, TRANSPARENT);
        SetTextColor(dc, g_chromeTextOff);
        HFONT lf = (HFONT)SendMessageW(ds->hwndItem, WM_GETFONT, 0, 0);
        if (!lf) lf = GetFontBm();
        HFONT of = (HFONT)SelectObject(dc, lf);
        SIZE ts = {};
        GetTextExtentPoint32W(dc, lt.c_str(), (int)lt.size(), &ts);
        int textRight = r.right - D(6), textLeft = textRight - ts.cx;
        int iconR = D(5), iconCx = textLeft - D(4) - iconR;
        int cy = (r.top + r.bottom) / 2;
        DrawInfoIcon(dc, iconCx, cy, iconR, g_chromeTextOff);
        RECT tr = { textLeft, r.top, textRight, r.bottom };
        DrawTextW(dc, lt.c_str(), -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE);
        SelectObject(dc, of);
        return true;
    }
    if (id == ID_BM_MANAGE) {
        // 信息流开关（图标+文字）：右栏展开 → » 收缩；右栏收起 → « 展开
        bool open = g_rightShown;
        bool pressed = (ds->itemState & ODS_SELECTED) != 0;
        int hoverProg = 0;
        auto ha = g_hoverAnim.find(ds->hwndItem);
        if (ha != g_hoverAnim.end()) hoverProg = ha->second;
        {
            HBRUSH bg = CreateSolidBrush(g_chromeActive);   // 底色融入收藏栏，不出现方框
            FillRect(dc, &r, bg);
            DeleteObject(bg);
        }
        int ccx = (r.left + r.right) / 2, ccy = (r.top + r.bottom) / 2;
        int rad = (r.bottom - r.top) / 2 - D(1);
        COLORREF ring = open ? g_chromeAcc
                             : BlendCol(g_chromeIcon, g_chromeAcc, pressed ? 45 : 40 * hoverProg / 100);
        DrawInfoTri(dc, ccx, ccy, rad, open ? g_chromeActive : ring, open, g_chromeAcc);
        return true;
    }
    if (id == ID_BM_MORE) {
        // 收藏栏溢出 ">>"（矢量双箭头）
        bool pressed = (ds->itemState & ODS_SELECTED) != 0;
        int hoverProg = 0;
        auto ha = g_hoverAnim.find(ds->hwndItem);
        if (ha != g_hoverAnim.end()) hoverProg = ha->second;
        {
            COLORREF bg = pressed ? BlendCol(g_chromeActive, g_chromeAcc, 16)
                                   : BlendCol(g_chromeActive, g_chromeTextOn, 7 * hoverProg / 100);
            HRGN hr = CreateRoundRectRgn(r.left + D(2), r.top + D(3), r.right - D(2), r.bottom - D(3), D(6), D(6));
            HBRUSH bb = CreateSolidBrush(bg);
            FillRgn(dc, hr, bb);
            DeleteObject(bb);
            DeleteObject(hr);
        }
        DrawChevR2(dc, (r.left + r.right) / 2, (r.top + r.bottom) / 2, 4, g_chromeTextOn);
        return true;
    }
    if (id == ID_BTN_WORKBENCH) {
        // 工作台：矢量小房子 + 小字（仿 Chrome）
        bool pressed = (ds->itemState & ODS_SELECTED) != 0;
        int hoverProg = 0;
        auto ha = g_hoverAnim.find(ds->hwndItem);
        if (ha != g_hoverAnim.end()) hoverProg = ha->second;
        {
            COLORREF bg = pressed ? BlendCol(g_chromeActive, g_chromeAcc, 16)
                                   : BlendCol(g_chromeActive, g_chromeTextOn, 7 * hoverProg / 100);
            HRGN hr = CreateRoundRectRgn(r.left + D(2), r.top + D(3), r.right - D(2), r.bottom - D(3), D(6), D(6));
            HBRUSH bb = CreateSolidBrush(bg);
            FillRgn(dc, hr, bb);
            DeleteObject(bb);
            DeleteObject(hr);
        }
        int cy = (r.top + r.bottom) / 2;
        DrawWorkbenchIcon(dc, r.left + D(14), cy, 8, g_chromeAcc, g_chromeActive);  // 彩色品牌青（用户要求：一眼可辨）
        SetBkMode(dc, TRANSPARENT);
        SetTextColor(dc, g_chromeTextOn);
        HFONT of = (HFONT)SelectObject(dc, GetFontBm());
        RECT tr = { r.left + D(28), r.top + D(1), r.right - D(2), r.bottom - D(1) };
        DrawTextW(dc, L"工作台", -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
        SelectObject(dc, of);
        return true;
    }
    if (id >= ID_WIN_MIN && id <= ID_WIN_CLOSE) {
        // 窗口按钮：最小化 — / 最大化 □ / 关闭 ✕（Chrome：hover 灰底，关闭键红底白叉）
        bool close = (id == ID_WIN_CLOSE);
        int hovIdx = close ? 2 : (id == ID_WIN_MIN ? 0 : 1);
        bool hov = (g_winBtnHover == hovIdx);
        COLORREF glyph = (hov && close) ? RGB(255, 255, 255) : RGB(32, 33, 36);   // Chrome #3C4043
        COLORREF winBg = hov ? (close ? RGB(232, 17, 35) : BlendCol(g_chromeBar, g_chromeIcon, 14)) : g_chromeBar;
        int cx = (r.left + r.right) / 2, cy = (r.top + r.bottom) / 2;
        HBRUSH brb = CreateSolidBrush(winBg);
        FillRect(dc, &r, brb);
        DeleteObject(brb);
        HPEN p = CreatePen(PS_SOLID, max(2, D(2)), glyph);      // Chrome 笔画约 2px
        HPEN op = (HPEN)SelectObject(dc, p);
        HBRUSH ob = (HBRUSH)SelectObject(dc, (HBRUSH)GetStockObject(NULL_BRUSH));
        if (close) {
DrawX(dc, cx, cy, 5, glyph);   // 窗口关闭 ✕（DrawX 内部已缩放）
        } else if (id == ID_WIN_MIN) {
            MoveToEx(dc, cx - D(4), cy, nullptr); LineTo(dc, cx + D(4) + 1, cy);   // Chrome：最小化横线约 10px
        } else {
            // 最大化/还原（最大化时画双框，Chrome 同款错位）
            RECT mr = { cx - D(4), cy - D(4), cx + D(4), cy + D(4) };
            if (IsZoomed(g_hwnd)) { RECT mr2 = { cx + D(1), cy - D(1), cx + D(6), cy + D(4) }; Rectangle(dc, mr2.left, mr2.top, mr2.right, mr2.bottom); }
            Rectangle(dc, mr.left, mr.top, mr.right, mr.bottom);
        }
        SelectObject(dc, ob);
        SelectObject(dc, op);
        DeleteObject(p);
        return true;
    }
    if (id == ID_BTN_BACK || id == ID_BTN_FWD || id == ID_BTN_REFRESH) {
        // Chrome 桌面端：导航按钮 = 细线图标 + 圆形 hover 高亮（不是实心字形）
        bool pressed = (ds->itemState & ODS_SELECTED) != 0;
        int hoverProg = 0;
        auto ha = g_hoverAnim.find(ds->hwndItem);
        if (ha != g_hoverAnim.end()) hoverProg = ha->second;
        HBRUSH bb = CreateSolidBrush(g_chromeActive);
        FillRect(dc, &r, bb);
        DeleteObject(bb);
        int cx = (r.left + r.right) / 2, cy = (r.top + r.bottom) / 2;
        if (pressed || hoverProg > 3) {
            int rad = D(14);
            COLORREF hb = BlendCol(g_chromeActive, g_chromeTextOn, pressed ? 16 : (9 * hoverProg / 100));
            HBRUSH hbr = CreateSolidBrush(hb);
            HPEN hp = CreatePen(PS_SOLID, 1, hb);
            HGDIOBJ o1 = SelectObject(dc, hbr), o2 = SelectObject(dc, hp);
            Ellipse(dc, cx - rad, cy - rad, cx + rad + 1, cy + rad + 1);
            SelectObject(dc, o1); SelectObject(dc, o2);
            DeleteObject(hbr); DeleteObject(hp);
        }
        COLORREF fg = pressed ? g_chromeAcc : g_chromeTextOff;
        HPEN p = CreatePen(PS_SOLID, max(2, D(2)), fg);
        HPEN op = (HPEN)SelectObject(dc, p);
        HBRUSH ob = (HBRUSH)SelectObject(dc, (HBRUSH)GetStockObject(NULL_BRUSH));
        const int AR = D(6);
        const int AH = D(5);
        if (id == ID_BTN_BACK) {
            MoveToEx(dc, cx + AR, cy, nullptr); LineTo(dc, cx - AR, cy);
            MoveToEx(dc, cx - AR, cy, nullptr); LineTo(dc, cx - AR + AH, cy - AH);
            MoveToEx(dc, cx - AR, cy, nullptr); LineTo(dc, cx - AR + AH, cy + AH);
        } else if (id == ID_BTN_FWD) {
            MoveToEx(dc, cx - AR, cy, nullptr); LineTo(dc, cx + AR, cy);
            MoveToEx(dc, cx + AR, cy, nullptr); LineTo(dc, cx + AR - AH, cy - AH);
            MoveToEx(dc, cx + AR, cy, nullptr); LineTo(dc, cx + AR - AH, cy + AH);
        } else {
            // 刷新：Chrome = 顺时针约 300° 细圆弧，缺口在右上，箭头位于缺口上端、沿顺时针切向
            const double PI2 = 3.14159265358979;
            const int rr = D(5);
            const int aStart = 15, aEnd = 315;                   // 顺时针扫过（缺口 315°~375°）
            POINT pts[48]; int np = 0;
            for (int deg = aStart; deg <= aEnd; deg += 8) {
                double a = deg * PI2 / 180.0;
                pts[np].x = cx + (int)(rr * cos(a));
                pts[np].y = cy + (int)(rr * sin(a));
                ++np;
            }
            Polyline(dc, pts, np);
            {   // 实心小三角箭头：尖端沿切向前进，底部垂直弧线
                double ae = aEnd * PI2 / 180.0;
                double at = ae + PI2 / 2;                         // 切向（顺时针运动方向）
                int tx = cx + (int)(rr * cos(ae)), ty = cy + (int)(rr * sin(ae));
                int ux = (int)(cos(at) * D(4)), uy = (int)(sin(at) * D(4));
                int nx = (int)(cos(ae) * D(2)), ny = (int)(sin(ae) * D(2));
                POINT tri[3];
                tri[0].x = tx + ux;         tri[0].y = ty + uy;                        // 尖端
                tri[1].x = tx - nx - ux / 2; tri[1].y = ty - ny - uy / 2;
                tri[2].x = tx + nx - ux / 2; tri[2].y = ty + ny - uy / 2;
                HBRUSH ab = CreateSolidBrush(fg);
                HGDIOBJ oa = SelectObject(dc, ab);
                Polygon(dc, tri, 3);
                SelectObject(dc, oa);
                DeleteObject(ab);
            }
        }
        SelectObject(dc, ob);
        SelectObject(dc, op);
        DeleteObject(p);
        return true;
    }
    if (id == ID_BTN_STOP) {
        // 停止加载：自绘实心圆角方块。原先用 "⏹" 字符，字体把它渲染成「空心外框 + 小方块」
        // （实测外框 21.6 设计像素、墨迹填充率仅 0.35）→ 用户看到按钮外面有个框。
        // 现在改为矢量绘制：无外框，方块略放大到 14 设计像素。
        bool pressed = (ds->itemState & ODS_SELECTED) != 0;
        bool hot = GetPropW(ds->hwndItem, L"ME_HOT") != nullptr;
        int hoverProg = 0;
        auto ha = g_hoverAnim.find(ds->hwndItem);
        if (ha != g_hoverAnim.end()) hoverProg = ha->second;
        {   // 底座与两侧导航按钮完全一致（透明态=条区底色，hover 渐变，按下主色）
            COLORREF bg = pressed ? BlendCol(g_chromeActive, g_chromeAcc, 16)
                                  : BlendCol(g_chromeActive, g_chromeTextOn, 7 * hoverProg / 100);
            HBRUSH bb = CreateSolidBrush(bg);
            FillRect(dc, &r, bb);
            DeleteObject(bb);
        }
        COLORREF fg = pressed ? g_chromeAcc : ((hot || hoverProg > 40) ? g_chromeTextOn : g_chromeTextOff);
        int cx = (r.left + r.right) / 2, cy = (r.top + r.bottom) / 2;
        // Chrome：加载中显示细 ✕（2px 描边），不是实心方块
        HPEN fp = CreatePen(PS_SOLID, max(2, D(2)), fg);
        HGDIOBJ op = SelectObject(dc, fp);
        HGDIOBJ ob = SelectObject(dc, (HBRUSH)GetStockObject(NULL_BRUSH));
        DrawX(dc, cx, cy, 4, g_chromeTextOff);   // 停止 ✕
        SelectObject(dc, ob);
        SelectObject(dc, op);
        DeleteObject(fp);
        DeleteObject(fp);
        return true;
    }
    // 兜底：普通功能按钮（工具栏 2001-2006 / 收藏功能 5090-5111 / 右栏控制 6001-6092）
    //       → 主题扁平按钮（底色融入所在条区、文字/图标随主题亮暗）
    {
        std::wstring txt;
        wchar_t tmp[80] = {};
        GetWindowTextW(ds->hwndItem, tmp, 80);
        txt = tmp;
        bool rightSide = (id >= 6000 && id < 7000);
        bool pressed = (ds->itemState & ODS_SELECTED) != 0;
        bool hot = GetPropW(ds->hwndItem, L"ME_HOT") != nullptr;
        COLORREF fg = (pressed || hot) ? g_chromeTextOn : g_chromeTextOff;
        int hoverProg = 0;
        auto ha = g_hoverAnim.find(ds->hwndItem);
        if (ha != g_hoverAnim.end()) hoverProg = ha->second;
        {  // 总是填充：透明态=父背景色，hover 渐变，按下主色
            COLORREF base = rightSide ? g_chromeBar : g_chromeActive;
            COLORREF bg = pressed ? BlendCol(base, g_chromeAcc, 16)
                                  : BlendCol(base, g_chromeTextOn, 7 * hoverProg / 100);
            if (rightSide) {
                // 右栏按钮（开始浏览/模式/清空列表等）用与勾选框一致的圆角底，
                // 不再是一整块方角浅色（用户要求统一视觉）
                HRGN hr = CreateRoundRectRgn(r.left + D(2), r.top + D(3), r.right - D(2), r.bottom - D(3), D(6), D(6));
                HBRUSH bb2 = CreateSolidBrush(bg);
                FillRgn(dc, hr, bb2);
                DeleteObject(bb2);
                DeleteObject(hr);
            } else {
                HBRUSH bb = CreateSolidBrush(bg);
                FillRect(dc, &r, bb);
                DeleteObject(bb);
            }
            if (pressed) fg = g_chromeAcc;
        }
        SetBkMode(dc, TRANSPARENT);
        SetTextColor(dc, fg);
        HFONT f = (HFONT)SendMessageW(ds->hwndItem, WM_GETFONT, 0, 0);  // 按钮自身字体（工具按钮为大图标字体）
        if (!f) f = (HFONT)UiFont();
        HFONT of = (HFONT)SelectObject(dc, f);
        if (id == ID_BTN_TRANS) {
            // 单字「译」：尺寸与 🖱/💾/📷/📥 同位图标一致；颜色全部跟随当前主题
            //   关闭 = 主题图标色（与邻位图标同色）；开启 = 主题主色 + 淡主色药丸底
            bool hotT = GetPropW(ds->hwndItem, L"ME_HOT") != nullptr;
            COLORREF ink = g_trOn ? g_chromeAcc : (hotT || pressed ? g_chromeTextOn : g_chromeIcon);
            // 与其余四个图标一致：无底色方形块；仅 hover 时极淡的圆形反馈
            int hoverT = 0;
            {
                auto ht = g_hoverAnim.find(ds->hwndItem);
                if (ht != g_hoverAnim.end()) hoverT = ht->second;
            }
            int cxT = (r.left + r.right) / 2, cyT = (r.top + r.bottom) / 2;
            int sideT = (std::min)((int)D(17), (std::min)((int)(r.right - r.left), (int)(r.bottom - r.top)));  // 方框边长≈图标高度
            int halfT = sideT / 2;
            int radCorner = (std::max)(2, sideT / 3);                                       // 圆角半径
            // 与其余四个图标一致：不画任何底色/悬停块，仅靠颜色表达悬停与开关状态
            if (hoverT > 0 && !g_trOn) ink = g_chromeTextOn;
            {   // 圆框：关闭=主题图标色，开启=主题主色（与本图标文字同色）
                HPEN pen = CreatePen(PS_SOLID, (std::max)(1, D(1)), ink);   // 与邻位图标同线宽
                HGDIOBJ op = SelectObject(dc, pen);
                HGDIOBJ ob = SelectObject(dc, GetStockObject(NULL_BRUSH));
                RoundRect(dc, cxT - halfT, cyT - halfT, cxT + halfT, cyT + halfT, radCorner, radCorner);
                SelectObject(dc, ob); SelectObject(dc, op);
                DeleteObject(pen);
            }
            SetBkMode(dc, TRANSPARENT);
            SetTextColor(dc, ink);
            if (!g_trIconFont) {   // 以基础 UI 字体为模板，把字高收到图标高度（CJK 字面比 emoji 大，需缩小才等大）
                HFONT base = GetFontBar();
                LOGFONTW lf = {};
                if (base && GetObjectW(base, sizeof(lf), &lf)) {
                    lf.lfHeight = -(int)D(12);
                    lf.lfWeight = FW_NORMAL;
                    g_trIconFont = CreateFontIndirectW(&lf);
                }
            }
            HFONT fT = g_trIconFont ? g_trIconFont : GetFontBar();
            HFONT ofT = (HFONT)SelectObject(dc, fT);
            RECT rt2 = r;
            DrawTextW(dc, L"译", -1, &rt2, DT_CENTER | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX);
            SelectObject(dc, ofT);
            return true;
        }
        if (id == ID_BTN_ADDBM) {
            // Chrome：收藏 ★ 位于地址栏胶囊右端内部，底色与胶囊一致（高度也必须是胶囊高度）
            COLORREF pillC = AddrPillColor();
            HBRUSH wb2 = CreateSolidBrush(g_chromeActive);      // 上下留白与工具栏同色
            FillRect(dc, &r, wb2);
            DeleteObject(wb2);
            // 注意：这里是「按钮自身坐标系」（原点=按钮左上），不是窗口坐标系
            const int off = D(2);                                    // 按钮 y=30，胶囊 y=32 → 局部偏移 2
            // 左方右圆：与父窗胶囊右端圆角拼合，避免右端变成直角
            {
                const int ph2 = D(26), rad2 = ph2 / 2;
                HRGN g1 = CreateRoundRectRgn(r.left + 1, r.top + off, r.right + 1, r.top + off + ph2, ph2, ph2);
                HRGN g2 = CreateRectRgn(r.left, r.top + off, r.right - rad2, r.top + off + ph2);
                CombineRgn(g1, g1, g2, RGN_OR);
                HBRUSH pb2 = CreateSolidBrush(pillC);
                FillRgn(dc, g1, pb2);
                DeleteObject(pb2); DeleteObject(g1); DeleteObject(g2);
            }
            int hor2 = 0;
            auto ha2 = g_hoverAnim.find(ds->hwndItem);
            if (ha2 != g_hoverAnim.end()) hor2 = ha2->second;
            int cx2 = (r.left + r.right) / 2, cy2 = (r.top + r.bottom) / 2;
            if (hor2 > 0) {
                COLORREF hc = BlendCol(pillC, g_chromeTextOn, 9 * hor2 / 100);
                HBRUSH hb2 = CreateSolidBrush(hc);
                HPEN hp2 = CreatePen(PS_SOLID, 1, hc);
                HGDIOBJ o1 = SelectObject(dc, hb2), o2 = SelectObject(dc, hp2);
                int rad = D(12);
                Ellipse(dc, cx2 - rad, cy2 - rad, cx2 + rad + 1, cy2 + rad + 1);
                SelectObject(dc, o1); SelectObject(dc, o2);
                DeleteObject(hb2); DeleteObject(hp2);
            }
            SetBkMode(dc, TRANSPARENT);
            SetTextColor(dc, hor2 > 0 ? g_chromeTextOn : g_chromeTextOff);
            HFONT of3 = (HFONT)SelectObject(dc, GetFontBar());
            bool starred = false;
            {
                const std::wstring cur = (g_activeTab >= 0 && g_activeTab < (int)g_tabs.size()) ? g_tabs[g_activeTab].url : L"";
                if (!cur.empty()) {
                    for (auto& bk : AppCore::inst().listBookmarks())
                        if (!bk.isFolder && u8to16(bk.url) == cur) { starred = true; break; }   // UTF-8 → wstring 比较，避免截断误判
                }
            }
            DrawTextW(dc, starred ? L"★" : L"☆", -1, &r, DT_CENTER | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX | DT_END_ELLIPSIS);
            SelectObject(dc, of3);
            return true;
        }
        RECT tr = { r.left + D(3), r.top, r.right - D(3), r.bottom };
        DrawTextW(dc, txt.c_str(), -1, &tr, DT_CENTER | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
        SelectObject(dc, of);
        return true;
    }
    return false;
}

// ---------------- 收藏对话框（添加/修改，纯 Win32 无资源模态框，仿浏览器 Ctrl+D） ----------------
struct BmDlgCtx {
    HWND edName = nullptr;
    HWND edUrl = nullptr;
    HWND edFolder = nullptr;
    bool ok = false;
    std::wstring name, url;
    bool folderMode = false;   // true=文件夹模式（不显示网址行）
    int folderId = 0;  // 选择的父文件夹（0=根"收藏夹"）
};
static BmDlgCtx g_bmDlg;
static std::vector<std::pair<int, std::wstring>> g_bmFolders;  // 对话框文件夹下拉数据 (id, 显示名)

// ==================== 收藏对话框（自绘，Chrome 风格） ====================
// 对外 API 与旧实现一致：ShowBmDlg(parent,title,name,url,curFolderId) → BmDlgCtx
// 自绘内容：圆角卡片 / 自绘标题 / 关闭按钮 / 输入框底与焦点环 / 文件夹下拉 / 圆角按钮
static HWND g_bmDlgWnd = nullptr;
static int  g_bmDlgHot = 0;              // 1=关闭 2=确定 3=取消 4=文件夹字段
static bool g_bmDlgDone = false;
static HWND g_foldPop = nullptr;
static int  g_foldHot = -1, g_foldTop = 0;

static const int BMDLW = 460;
static int BmDlgH()          { return g_bmDlg.folderMode ? 266 : 330; }
static int BmDlgRows()       { return g_bmDlg.folderMode ? 2 : 3; }
static RECT BmDlgRow(int i)  { int x = D(24), w = D(BMDLW - 48), y = D(76) + i * D(64);
                               RECT r = { x, y, x + w, y + D(34) }; return r; }
static RECT BmDlgOkRect()    { int y = D(BmDlgH() - 56);
                               RECT r = { D(BMDLW - 24 - 96), y, D(BMDLW - 24), y + D(34) }; return r; }
static RECT BmDlgCancelRect(){ RECT o = BmDlgOkRect(); RECT r = { o.left - D(100), o.top, o.left - D(10), o.bottom }; return r; }
static RECT BmDlgCloseRect() { RECT r = { D(BMDLW - 24 - 22), D(16), D(BMDLW - 24), D(38) }; return r; }
static RECT BmDlgFieldRect(int i) {
    RECT r = BmDlgRow(i);
    r.left += D(10); r.right -= D(10); r.top += D(6); r.bottom -= D(6);
    return r;
}
static bool PtIn_(RECT r, POINT p) { return p.x >= r.left && p.x < r.right && p.y >= r.top && p.y < r.bottom; }
static std::wstring BmDlgFolderName() {
    for (auto& f : g_bmFolders) if (f.first == g_bmDlg.folderId) return f.second;
    return L"收藏夹（根）";
}

// ---- 输入框子类：焦点变化通知父窗口重绘焦点环；Tab 切换；Enter 提交 ----
static LRESULT CALLBACK BmDlgEditProc(HWND h, UINT m, WPARAM w, LPARAM l, UINT_PTR, DWORD_PTR) {
    if (m == WM_SETFOCUS || m == WM_KILLFOCUS) {
        if (g_bmDlgWnd) InvalidateRect(g_bmDlgWnd, nullptr, FALSE);
    } else if (m == WM_KEYDOWN) {
        if (w == VK_TAB) {
            HWND nx = (h == g_bmDlg.edName && g_bmDlg.edUrl) ? g_bmDlg.edUrl : g_bmDlg.edName;
            if (nx) { SetFocus(nx); SendMessageW(nx, EM_SETSEL, 0, -1); }
            return 0;
        }
        if (w == VK_RETURN) { PostMessageW(g_bmDlgWnd, WM_COMMAND, IDOK, 0); return 0; }
        if (w == VK_ESCAPE) { PostMessageW(g_bmDlgWnd, WM_COMMAND, IDCANCEL, 0); return 0; }
    }
    return DefSubclassProc(h, m, w, l);
}

// ---- 文件夹下拉（自绘浮动列表） ----
static int FoldRowH() { return D(28); }
static int FoldPad()  { return D(6); }
static int FoldVisibleRows() { return min(9, (int)g_bmFolders.size()); }
static void FoldPopClose() {
    if (g_foldPop) { HWND p = g_foldPop; g_foldPop = nullptr; DestroyWindow(p); }
}
static LRESULT CALLBACK FoldPopProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_ERASEBKGND: return 1;
    case WM_PAINT: {
        PAINTSTRUCT ps; HDC dc0 = BeginPaint(h, &ps);
        RECT rc; GetClientRect(h, &rc);
        ChromeBuf cb; cb.begin(dc0, rc);
        HDC dc = cb.mem;
        { HRGN rr = CreateRoundRectRgn(0, 0, rc.right + 1, rc.bottom + 1, D(16), D(16));
          HBRUSH bb = CreateSolidBrush(g_chromeActive); FillRgn(dc, rr, bb);
          DeleteObject(bb); DeleteObject(rr);
          HPEN pen = CreatePen(PS_SOLID, max(1, D(1)), g_themeSep);
          HPEN op = (HPEN)SelectObject(dc, pen);
          HBRUSH ob = (HBRUSH)SelectObject(dc, GetStockObject(NULL_BRUSH));
          RoundRect(dc, 0, 0, rc.right - 1, rc.bottom - 1, D(16), D(16));
          SelectObject(dc, op); SelectObject(dc, ob); DeleteObject(pen); }
        SetBkMode(dc, TRANSPARENT);
        HFONT of = (HFONT)SelectObject(dc, GetFontBm());
        int y = FoldPad();
        for (int i = g_foldTop; i < (int)g_bmFolders.size() && y < rc.bottom - FoldRowH(); i++) {
            RECT r = { FoldPad(), y, rc.right - FoldPad(), y + FoldRowH() };
            if (i == g_foldHot) {
                HRGN hr = CreateRoundRectRgn(r.left, r.top + D(1), r.right, r.bottom - D(1), D(10), D(10));
                HBRUSH hb = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 8));
                FillRgn(dc, hr, hb); DeleteObject(hb); DeleteObject(hr);
            }
            SetTextColor(dc, g_bmFolders[i].first == g_bmDlg.folderId ? RGB(13, 148, 180) : g_chromeTextOn);
            RECT tr = r; tr.left += D(12);
            DrawTextW(dc, g_bmFolders[i].second.c_str(), -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
            y += FoldRowH();
        }
        SelectObject(dc, of);
        cb.end();
        EndPaint(h, &ps);
        return 0;
    }
    case WM_MOUSEMOVE: {
        int y = GET_Y_LPARAM(l) - FoldPad();
        int idx = (y < 0) ? -1 : g_foldTop + y / FoldRowH();
        if (idx >= (int)g_bmFolders.size()) idx = -1;
        if (idx != g_foldHot) { g_foldHot = idx; InvalidateRect(h, nullptr, FALSE); }
        return 0;
    }
    case WM_MOUSEWHEEL: {
        int d = GET_WHEEL_DELTA_WPARAM(w) > 0 ? -1 : 1;
        g_foldTop = max(0, min((int)g_bmFolders.size() - FoldVisibleRows(), g_foldTop + d));
        InvalidateRect(h, nullptr, FALSE);
        return 0;
    }
    case WM_LBUTTONUP: {
        int y = GET_Y_LPARAM(l) - FoldPad();
        int idx = (y < 0) ? -1 : g_foldTop + y / FoldRowH();
        if (idx >= 0 && idx < (int)g_bmFolders.size()) {
            g_bmDlg.folderId = g_bmFolders[idx].first;
        }
        FoldPopClose();
        if (g_bmDlgWnd) InvalidateRect(g_bmDlgWnd, nullptr, FALSE);
        return 0;
    }
    case WM_ACTIVATE:
        if (LOWORD(w) == WA_INACTIVE) FoldPopClose();
        return 0;
    case WM_DESTROY:
        if (g_bmDlgWnd) SetForegroundWindow(g_bmDlgWnd);
        return 0;
    }
    return DefWindowProcW(h, m, w, l);
}

static void FoldPopOpen() {
    static bool reg = false;
    if (!reg) {
        WNDCLASSW wc = {};
        wc.lpfnWndProc = FoldPopProc;
        wc.hInstance = GetModuleHandleW(nullptr);
        wc.lpszClassName = L"MEBFoldPop";
        wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
        RegisterClassW(&wc);
        reg = true;
    }
    RECT fr = BmDlgRow(BmDlgRows() - 1);
    POINT tl = { fr.left, fr.bottom + D(4) };
    ClientToScreen(g_bmDlgWnd, &tl);
    int w = fr.right - fr.left;
    int h = FoldPad() * 2 + FoldVisibleRows() * FoldRowH() + D(2);
    g_foldHot = -1;
    g_foldTop = 0;
    for (int i = 0; i < (int)g_bmFolders.size(); i++)
        if (g_bmFolders[i].first == g_bmDlg.folderId) { g_foldTop = max(0, i - 3); break; }
    g_foldPop = CreateWindowExW(WS_EX_TOOLWINDOW | WS_EX_TOPMOST, L"MEBFoldPop", L"", WS_POPUP,
                                tl.x, tl.y, w, h, g_bmDlgWnd, nullptr, GetModuleHandleW(nullptr), nullptr);
    if (!g_foldPop) return;
    HRGN rg = CreateRoundRectRgn(0, 0, w + 1, h + 1, D(16), D(16));
    SetWindowRgn(g_foldPop, rg, TRUE);
    ShowWindow(g_foldPop, SW_SHOWNA);
    InvalidateRect(g_foldPop, nullptr, FALSE);
    UpdateWindow(g_foldPop);
    SetCapture(g_foldPop);
}

// ---- 主对话框窗口 ----
static LRESULT CALLBACK BmDlgProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_ERASEBKGND: return 1;
    case WM_CREATE: {
        HFONT f = GetFontBm();
        g_bmDlgWnd = h;
        g_bmDlg.edName = CW(L"EDIT", L"", WS_CHILD | WS_VISIBLE | ES_AUTOHSCROLL | ES_LEFT,
                            0, 0, 10, 10, h, (HMENU)201, nullptr, nullptr);
        SendMessageW(g_bmDlg.edName, WM_SETFONT, (WPARAM)f, TRUE);
        SendMessageW(g_bmDlg.edName, EM_SETCUEBANNER, TRUE, (LPARAM)L"给这个收藏起个名字");
        SetWindowSubclass(g_bmDlg.edName, BmDlgEditProc, 1, 0);
        if (!g_bmDlg.folderMode) {
            g_bmDlg.edUrl = CW(L"EDIT", L"", WS_CHILD | WS_VISIBLE | ES_AUTOHSCROLL | ES_LEFT,
                               0, 0, 10, 10, h, (HMENU)203, nullptr, nullptr);
            SendMessageW(g_bmDlg.edUrl, WM_SETFONT, (WPARAM)f, TRUE);
            SendMessageW(g_bmDlg.edUrl, EM_SETCUEBANNER, TRUE, (LPARAM)L"https://");
            SetWindowSubclass(g_bmDlg.edUrl, BmDlgEditProc, 2, 0);
        }
        SetWindowTextW(g_bmDlg.edName, g_bmDlg.name.c_str());
        if (g_bmDlg.edUrl) SetWindowTextW(g_bmDlg.edUrl, g_bmDlg.url.c_str());
        // 输入框定位到自绘框内
        RECT r0 = BmDlgFieldRect(0);
        MoveWindow(g_bmDlg.edName, r0.left, r0.top, r0.right - r0.left, r0.bottom - r0.top, TRUE);
        if (g_bmDlg.edUrl) {
            RECT r1 = BmDlgFieldRect(1);
            MoveWindow(g_bmDlg.edUrl, r1.left, r1.top, r1.right - r1.left, r1.bottom - r1.top, TRUE);
        }
        SendMessageW(g_bmDlg.edName, EM_SETSEL, 0, -1);
        SetFocus(g_bmDlg.edName);
        return 0;
    }
    case WM_PAINT: {
        PAINTSTRUCT ps; HDC dc0 = BeginPaint(h, &ps);
        RECT rc; GetClientRect(h, &rc);
        ChromeBuf cb; cb.begin(dc0, rc);
        HDC dc = cb.mem;
        { HRGN rr = CreateRoundRectRgn(0, 0, rc.right + 1, rc.bottom + 1, D(18), D(18));
          HBRUSH bb = CreateSolidBrush(g_chromeActive); FillRgn(dc, rr, bb);
          DeleteObject(bb); DeleteObject(rr);
          HPEN pen = CreatePen(PS_SOLID, max(1, D(1)), g_themeSep);
          HPEN op = (HPEN)SelectObject(dc, pen);
          HBRUSH ob = (HBRUSH)SelectObject(dc, GetStockObject(NULL_BRUSH));
          RoundRect(dc, 0, 0, rc.right - 1, rc.bottom - 1, D(18), D(18));
          SelectObject(dc, op); SelectObject(dc, ob); DeleteObject(pen); }
        SetBkMode(dc, TRANSPARENT);
        // 标题
        wchar_t ttl[128] = {}; GetWindowTextW(h, ttl, 128);
        HFONT fTitle = CreateFontW(-D(17), 0, 0, 0, FW_SEMIBOLD, 0, 0, 0, DEFAULT_CHARSET,
                                   OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY,
                                   DEFAULT_PITCH, L"Microsoft YaHei");
        HFONT of = (HFONT)SelectObject(dc, fTitle);
        SetTextColor(dc, g_chromeTextOn);
        RECT tr = { D(24), D(14), rc.right - D(56), D(46) };
        DrawTextW(dc, ttl, -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE);
        SelectObject(dc, of); DeleteObject(fTitle);
        // 关闭 ×
        { RECT cr = BmDlgCloseRect();
          if (g_bmDlgHot == 1) {
              HRGN hr = CreateRoundRectRgn(cr.left, cr.top, cr.right, cr.bottom, D(8), D(8));
              HBRUSH hb = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 12));
              FillRgn(dc, hr, hb); DeleteObject(hb); DeleteObject(hr);
          }
          HPEN pen = CreatePen(PS_SOLID, max(1, D(2)), BlendCol(g_chromeTextOn, g_chromeActive, 30));
          HPEN op = (HPEN)SelectObject(dc, pen);
          int p = D(6);
          MoveToEx(dc, cr.left + p, cr.top + p, nullptr); LineTo(dc, cr.right - p, cr.bottom - p);
          MoveToEx(dc, cr.right - p, cr.top + p, nullptr); LineTo(dc, cr.left + p, cr.bottom - p);
          SelectObject(dc, op); DeleteObject(pen);
        }
        // 行：标签 + 输入框底
        HFONT fBm = (HFONT)SelectObject(dc, GetFontBm());
        const wchar_t* labels[3] = { L"名称", g_bmDlg.folderMode ? L"文件夹" : L"网址", L"文件夹" };
        for (int i = 0; i < BmDlgRows(); i++) {
            RECT fr0 = BmDlgRow(i);
            RECT lr = { fr0.left, fr0.top - D(22), fr0.right, fr0.top - D(2) };
            SetTextColor(dc, g_chromeTextOff);
            DrawTextW(dc, labels[i], -1, &lr, DT_LEFT | DT_BOTTOM | DT_SINGLELINE);
            bool isSel = (i == BmDlgRows() - 1);
            bool focused = false;
            if (!g_bmDlg.folderMode) {
                focused = (i == 0 && g_bmDlg.edName && GetFocus() == g_bmDlg.edName) ||
                          (i == 1 && g_bmDlg.edUrl && GetFocus() == g_bmDlg.edUrl);
            } else {
                focused = (i == 0 && g_bmDlg.edName && GetFocus() == g_bmDlg.edName);
            }
            HBRUSH fb = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 5));
            HRGN rgn = CreateRoundRectRgn(fr0.left, fr0.top, fr0.right, fr0.bottom, D(10), D(10));
            FillRgn(dc, rgn, fb);
            DeleteObject(fb); DeleteObject(rgn);
            HPEN bp = CreatePen(PS_SOLID, max(1, D(focused ? 2 : 1)),
                                focused ? RGB(13, 148, 180) : g_themeSep);
            HPEN op2 = (HPEN)SelectObject(dc, bp);
            HBRUSH ob2 = (HBRUSH)SelectObject(dc, GetStockObject(NULL_BRUSH));
            RoundRect(dc, fr0.left, fr0.top, fr0.right, fr0.bottom, D(10), D(10));
            SelectObject(dc, op2); SelectObject(dc, ob2); DeleteObject(bp);
            if (isSel) {          // 文件夹字段：显示当前文件夹 + ▾
                RECT vr = fr0; vr.left += D(10); vr.right -= D(26);
                SetTextColor(dc, g_chromeTextOn);
                DrawTextW(dc, BmDlgFolderName().c_str(), -1, &vr,
                          DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
                SetTextColor(dc, g_chromeTextOff);
                RECT ar2 = { fr0.right - D(26), fr0.top, fr0.right - D(10), fr0.bottom };
                DrawTextW(dc, L"\x25BE", -1, &ar2, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
            }
        }
        // 按钮
        { RECT o = BmDlgOkRect();
          HRGN hr = CreateRoundRectRgn(o.left, o.top, o.right, o.bottom, D(10), D(10));
          COLORREF base = RGB(13, 148, 180);
          if (g_bmDlgHot == 2) base = BlendCol(base, RGB(255, 255, 255), 18);
          HBRUSH hb = CreateSolidBrush(base);
          FillRgn(dc, hr, hb); DeleteObject(hb); DeleteObject(hr);
          SetTextColor(dc, RGB(255, 255, 255));
          DrawTextW(dc, L"确定", -1, &o, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
          RECT c = BmDlgCancelRect();
          HRGN hr2 = CreateRoundRectRgn(c.left, c.top, c.right, c.bottom, D(10), D(10));
          HBRUSH hb2 = CreateSolidBrush(g_bmDlgHot == 3 ? BlendCol(g_chromeActive, g_chromeTextOn, 12)
                                                        : BlendCol(g_chromeActive, g_chromeTextOn, 5));
          FillRgn(dc, hr2, hb2); DeleteObject(hb2); DeleteObject(hr2);
          HPEN pen = CreatePen(PS_SOLID, max(1, D(1)), g_themeSep);
          HPEN op = (HPEN)SelectObject(dc, pen);
          HBRUSH ob = (HBRUSH)SelectObject(dc, GetStockObject(NULL_BRUSH));
          RoundRect(dc, c.left, c.top, c.right, c.bottom, D(10), D(10));
          SelectObject(dc, op); SelectObject(dc, ob); DeleteObject(pen);
          SetTextColor(dc, g_chromeTextOn);
          DrawTextW(dc, L"取消", -1, &c, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        }
        SelectObject(dc, fBm);
        cb.end();
        EndPaint(h, &ps);
        return 0;
    }
    case WM_CTLCOLOREDIT: {
        HDC dc = (HDC)w;
        COLORREF fc = BlendCol(g_chromeActive, g_chromeTextOn, 5);
        SetBkColor(dc, fc);
        SetTextColor(dc, g_chromeTextOn);
        static HBRUSH br = nullptr;
        static COLORREF brc = 0xFFFFFFFF;
        if (!br || brc != fc) { if (br) DeleteObject(br); br = CreateSolidBrush(fc); brc = fc; }
        return (LRESULT)br;
    }
    case WM_MOUSEMOVE: {
        POINT p = { GET_X_LPARAM(l), GET_Y_LPARAM(l) };
        int hot = 0;
        if (PtIn_(BmDlgCloseRect(), p)) hot = 1;
        else if (PtIn_(BmDlgOkRect(), p)) hot = 2;
        else if (PtIn_(BmDlgCancelRect(), p)) hot = 3;
        if (hot != g_bmDlgHot) { g_bmDlgHot = hot; InvalidateRect(h, nullptr, FALSE); }
        return 0;
    }
    case WM_LBUTTONUP: {
        POINT p = { GET_X_LPARAM(l), GET_Y_LPARAM(l) };
        if (PtIn_(BmDlgCloseRect(), p) || PtIn_(BmDlgCancelRect(), p)) {
            PostMessageW(h, WM_COMMAND, IDCANCEL, 0);
        } else if (PtIn_(BmDlgOkRect(), p)) {
            PostMessageW(h, WM_COMMAND, IDOK, 0);
        } else if (PtIn_(BmDlgRow(BmDlgRows() - 1), p)) {
            if (g_foldPop) FoldPopClose(); else FoldPopOpen();
        }
        return 0;
    }
    case WM_COMMAND: {
        if (LOWORD(w) == IDOK) {
            wchar_t nb[2048] = {}, ub[2048] = {};
            GetWindowTextW(g_bmDlg.edName, nb, 2048);
            if (g_bmDlg.edUrl) GetWindowTextW(g_bmDlg.edUrl, ub, 2048);
            std::wstring nm = TrimWs(nb), ur = TrimWs(ub);
            if (nm.empty()) {
                ToastMsg(g_bmDlg.folderMode ? "请输入文件夹名称" : "请输入名称");
                SetFocus(g_bmDlg.edName);
                return 0;
            }
            if (!g_bmDlg.folderMode && ur.empty()) {
                ToastMsg("请输入要收藏的网址");
                if (g_bmDlg.edUrl) SetFocus(g_bmDlg.edUrl);
                return 0;
            }
            g_bmDlg.name = nm;
            g_bmDlg.url = ur;
            g_bmDlg.ok = true;
            g_bmDlgDone = true;
            FoldPopClose();
            return 0;
        }
        if (LOWORD(w) == IDCANCEL) {
            g_bmDlg.ok = false;
            g_bmDlgDone = true;
            FoldPopClose();
            return 0;
        }
        break;
    }
    case WM_KEYDOWN:
        if (w == VK_ESCAPE) { PostMessageW(h, WM_COMMAND, IDCANCEL, 0); return 0; }
        if (w == VK_RETURN) { PostMessageW(h, WM_COMMAND, IDOK, 0); return 0; }
        break;
    case WM_CLOSE:
        g_bmDlg.ok = false;
        g_bmDlgDone = true;
        FoldPopClose();
        return 0;
    case WM_DESTROY:
        g_bmDlgWnd = nullptr;
        g_bmDlgDone = true;
        return 0;
    }
    return DefWindowProcW(h, m, w, l);
}

// 显示收藏添加/修改对话框（自绘）；返回 ok=true 时 name/url/folderId 为编辑后的值
static BmDlgCtx ShowBmDlg(HWND parent, const std::wstring& title, const std::wstring& name,
                          const std::wstring& url, int curFolderId = 0) {
    g_bmDlg = BmDlgCtx();
    g_bmDlg.name = name;
    g_bmDlg.url = url;
    g_bmDlg.folderId = curFolderId;
    g_bmDlg.folderMode = (title.find(L"文件夹") != std::wstring::npos);
    g_bmFolders.clear();
    g_bmFolders.push_back({ 0, L"收藏夹（根）" });
    {
        auto all = AppCore::inst().listBookmarks();
        std::function<void(int, int)> walk = [&](int pid, int dep) {
            for (auto& b : all)
                if (b.isFolder && b.parentId == pid) {
                    g_bmFolders.push_back({ b.id, std::wstring((size_t)dep * 2, L' ') + u8to16(b.name) });
                    walk(b.id, dep + 1);
                }
        };
        walk(0, 1);
    }
    static bool registered = false;
    if (!registered) {
        WNDCLASSW wc = {};
        wc.lpfnWndProc = BmDlgProc;
        wc.hInstance = GetModuleHandleW(nullptr);
        wc.lpszClassName = L"MEBmDlgClass";
        wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
        wc.hbrBackground = nullptr;
        RegisterClassW(&wc);
        registered = true;
    }
    int dw = D(BMDLW), dh = D(BmDlgH());
    RECT pr; GetWindowRect(parent ? parent : g_hwnd, &pr);
    int x = pr.left + ((pr.right - pr.left) - dw) / 2;
    int y = pr.top + ((pr.bottom - pr.top) - dh) / 3;
    g_bmDlgDone = false;
    g_bmDlgHot = 0;
    HWND d = CreateWindowExW(WS_EX_TOOLWINDOW, L"MEBmDlgClass", title.c_str(), WS_POPUP,
                             x, y, dw, dh, parent, nullptr, GetModuleHandleW(nullptr), nullptr);
    if (!d) { g_bmDlg.ok = false; return g_bmDlg; }
    HRGN rg = CreateRoundRectRgn(0, 0, dw + 1, dh + 1, D(18), D(18));
    SetWindowRgn(d, rg, TRUE);
    ShowWindow(d, SW_SHOW);
    SetForegroundWindow(d);
    InvalidateRect(d, nullptr, FALSE);
    MSG msg;
    while (!g_bmDlgDone && GetMessageW(&msg, nullptr, 0, 0)) {
        if (!IsWindow(d)) break;
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
    FoldPopClose();
    if (IsWindow(d)) DestroyWindow(d);
    g_bmDlgWnd = nullptr;
    return g_bmDlg;
}




// 显示收藏添加/修改对话框；返回 ok=true 时 name/url/folderId 为编辑后的值


// ---------------- 收藏按钮右键（修改/删除/复制菜单） ----------------
#define WM_APP_BM_MENU (WM_APP + 14)
#define WM_APP_CLOSE_TAB (WM_APP + 15)  // 延迟关闭标签（避免点击中的按钮被销毁）
#define WM_APP_TAB_MENU  (WM_APP + 35)  // 右键标签 → Chrome 风格标签菜单（wp=标签索引）
#define WM_APP_BM_OPEN_NEW (WM_APP + 37) // 收藏中键 → 新标签页打开（wp=控件 id）
#define WM_APP_BM_FOLDER_DROP (WM_APP + 38) // 文件夹单击 → Chrome 风格下拉（wp=收藏 id）
#define WM_APP_BM_EMPTY_MENU (WM_APP + 39) // 收藏栏空白处右键（添加书签/文件夹/管理器/显示书签栏）
// 收藏栏拖拽排序状态
static int  g_dragBmId = 0;        // 被拖 bookmark id（0=无）
static bool g_bmBarShown = true;   // 书签栏是否显示（Chrome：显示书签栏）
static int  g_bmClipId = 0;        // 收藏剪贴板（Chrome 剪切/复制/粘贴）
static bool g_bmClipCut = false;   // 是否为剪切（粘贴后清空）
static int  g_dragStartX = 0;      // 按下时按钮内 x
static bool g_dragActive = false;  // 是否进入拖拽模式
static int  g_dragScreenX = 0;     // 拖拽中鼠标屏幕 x（计算目标位）
static int  g_dragScreenY = 0;     // 拖拽中鼠标屏幕 y（判断落入文件夹）
static void RefreshBookmarkBar();   // 前向声明（定义在后）
static std::vector<int> g_bmOverflow;  // 收藏栏放不下的溢出项（bookmark id）

static void FinishBookmarkDrag() {
    auto all = AppCore::inst().listBookmarks();
    std::vector<Bookmark> bms;
    for (auto& b : all) if (b.parentId == 0) bms.push_back(b);
    int fromIdx = -1;
    for (int i = 0; i < (int)bms.size(); i++) if (bms[i].id == g_dragBmId) { fromIdx = i; break; }
    if (fromIdx < 0) return;
    const Bookmark& dragged = bms[fromIdx];
    if (dragged.isFolder) return;  // 文件夹自身不拖入其他文件夹（仅参与排序）
    // 释放点落在某文件夹按钮上 → 网站拖入该文件夹（末尾）
    for (int i = 0; i < (int)bms.size(); i++) {
        if (!bms[i].isFolder) continue;
        HWND fb = GetDlgItem(g_hwnd, ID_BM_BASE + i);
        RECT fr;
        if (fb && GetWindowRect(fb, &fr)) {
            if (g_dragScreenX >= fr.left - 8 && g_dragScreenX <= fr.right + 8 &&
                g_dragScreenY >= fr.top - 8 && g_dragScreenY <= fr.bottom + 8) {
                int maxSort = -1;
                for (auto& x : all) if (x.parentId == bms[i].id && x.sort > maxSort) maxSort = x.sort;
                AppCore::inst().moveBookmark(dragged.id, maxSort + 1, bms[i].id);
                RefreshBookmarkBar();
                PushState();
                return;
            }
        }
    }
    // 目标索引：g_dragScreenX 落在哪个按钮中心之前
    int targetIdx = (int)bms.size() - 1;
    for (int i = 0; i < (int)bms.size(); i++) {
        HWND b = GetDlgItem(g_hwnd, ID_BM_BASE + i);
        RECT r;
        if (b && GetWindowRect(b, &r)) {
            if (g_dragScreenX < (r.left + r.right) / 2) { targetIdx = i; break; }
        }
    }
    if (targetIdx == fromIdx || targetIdx == fromIdx + 1) return;  // 位置未变
    std::vector<Bookmark> re = bms;
    Bookmark mv = re[fromIdx];
    re.erase(re.begin() + fromIdx);
    int t = targetIdx;
    if (t > fromIdx) t--;
    if (t < 0) t = 0;
    if (t > (int)re.size()) t = (int)re.size();
    re.insert(re.begin() + t, mv);
    for (int i = 0; i < (int)re.size(); i++)
        AppCore::inst().moveBookmark(re[i].id, i);
    RefreshBookmarkBar();
    PushState();
}

// ---- Chrome 风格标签交互：中键关闭、右键菜单（标签按钮子类化）----
static WNDPROC g_tabBtnOrigProc = nullptr;
static void FocusAddressBar(bool selectAll);
// ---- 标签拖拽换位（Chrome 行为）----
static HWND  g_tabCue = nullptr;      // 标签拖拽落点指示条（独立 TOPMOST 细窗，避免被标签按钮盖住）
static int   g_tabDragFrom = -1;      // 拖拽源索引
static POINT g_tabDragStart{};        // 按下点
static bool  g_tabDragging = false;   // 是否越过阈值

static void RefreshTabBar();          // 前向声明（定义在后）

// 按屏幕坐标命中标签索引（用于拖拽落点）
static int TabIndexAtScreen(POINT pt) {
    for (int i = 0; i < (int)g_tabs.size(); ++i) {
        HWND b = GetDlgItem(g_hwnd, 3000 + i);
        if (!b) continue;
        RECT br; GetWindowRect(b, &br);
        if (pt.x >= br.left && pt.x < br.right && pt.y >= br.top && pt.y <= br.bottom) return i;
    }
    // 落在最后一个标签右侧 → 追加到末尾
    int n = (int)g_tabs.size();
    if (n > 0) {
        HWND lb = GetDlgItem(g_hwnd, 3000 + n - 1);
        if (lb) { RECT br; GetWindowRect(lb, &br); if (pt.x >= br.right) return n - 1; }
    }
    return -1;
}

// 重排 g_tabs 并保持当前激活标签不变（按 id 重新定位）
// 落点指示条自绘窗口（主色圆角细条）
static LRESULT CALLBACK TabCueProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    if (m == WM_ERASEBKGND) return 1;
    if (m == WM_PAINT) {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps);
        RECT rc; GetClientRect(h, &rc);
        HBRUSH bg = CreateSolidBrush(g_chromeAcc);
        HRGN rg = CreateRoundRectRgn(0, 0, rc.right + 1, rc.bottom + 1, rc.right, rc.right);
        FillRgn(dc, rg, bg);
        DeleteObject(rg);
        DeleteObject(bg);
        EndPaint(h, &ps);
        return 0;
    }
    return DefWindowProcW(h, m, w, l);
}

// 显示/隐藏标签落点指示条（屏幕坐标 x）
static void TabCueShow(int screenX, int topY, int height) {
    if (!g_tabCue) {
        static bool reg = false;
        if (!reg) {
            WNDCLASSEXW wc = { sizeof(wc) };
            wc.lpfnWndProc = TabCueProc;
            wc.hInstance = GetModuleHandleW(nullptr);
            wc.lpszClassName = L"MEBTabCue";
            RegisterClassExW(&wc);
            reg = true;
        }
        g_tabCue = CreateWindowExW(WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | WS_EX_TRANSPARENT,
                                   L"MEBTabCue", L"", WS_POPUP, 0, 0, D(3), D(22), g_hwnd, nullptr, nullptr, nullptr);
    }
    if (!g_tabCue) return;
    SetWindowPos(g_tabCue, HWND_TOPMOST, screenX - D(1), topY, max(2, D(3)), height, SWP_NOACTIVATE | SWP_SHOWWINDOW);
    RedrawWindow(g_tabCue, nullptr, nullptr, RDW_INVALIDATE | RDW_UPDATENOW);
}
static void TabCueHide() {
    if (g_tabCue) ShowWindow(g_tabCue, SW_HIDE);
}

static void MoveTabOrder(int from, int to) {
    int n = (int)g_tabs.size();
    if (from < 0 || to < 0 || from >= n || to >= n || from == to) return;
    int activeId = (g_activeTab >= 0 && g_activeTab < n) ? g_tabs[g_activeTab].id : -1;
    BrowserTab moved = g_tabs[from];
    g_tabs.erase(g_tabs.begin() + from);
    g_tabs.insert(g_tabs.begin() + to, moved);
    g_activeTab = 0;
    for (int i = 0; i < (int)g_tabs.size(); ++i) if (g_tabs[i].id == activeId) { g_activeTab = i; break; }
    RefreshTabBar();
}

static LRESULT CALLBACK TabBtnProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    int idx = GetDlgCtrlID(h) - 3000;            // 标签按钮 id = 3000 + index
    if (m == WM_MBUTTONUP && idx >= 0 && idx < (int)g_tabs.size()) {
        PostMessageW(g_hwnd, WM_APP_CLOSE_TAB, (WPARAM)g_tabs[idx].id, 0);   // 中键关闭
        return 0;
    }
    if (m == WM_RBUTTONUP && idx >= 0 && idx < (int)g_tabs.size()) {
        PostMessageW(g_hwnd, WM_APP_TAB_MENU, (WPARAM)idx, 0);               // 右键标签菜单
        return 0;
    }
    // ---- 左键拖拽换位（只有真正拖起来才捕获鼠标，普通点击不干扰按钮激活）----
    if (m == WM_LBUTTONDOWN && idx >= 0 && idx < (int)g_tabs.size()) {
        g_tabDragFrom = idx;
        g_tabDragging = false;
        GetCursorPos(&g_tabDragStart);
        LRESULT r = g_tabBtnOrigProc ? CallWindowProcW(g_tabBtnOrigProc, h, m, w, l) : DefWindowProcW(h, m, w, l);
        return r;
    }
    if (m == WM_MOUSEMOVE && g_tabDragFrom >= 0) {
        POINT pt; GetCursorPos(&pt);
        if (!g_tabDragging && (abs(pt.x - g_tabDragStart.x) > D(6) || abs(pt.y - g_tabDragStart.y) > D(6))) {
            g_tabDragging = true;
            SetCapture(h);                                    // 进入拖拽才捕获，避免抢走按钮的点击
            SetCursor(LoadCursorW(nullptr, IDC_SIZEWE));
        }
        if (g_tabDragging) {                                  // 拖拽中：更新落点指示条
            int lineX = -1, topY = 0, hgt = D(22);
            for (int i = 0; i < (int)g_tabs.size(); ++i) {
                HWND tb = GetDlgItem(g_hwnd, 3000 + i);
                if (!tb) continue;
                RECT br; GetWindowRect(tb, &br);
                if (i == 0) { topY = br.top + D(4); hgt = (br.bottom - br.top) - D(8); }
                if (pt.x < (br.left + br.right) / 2) { lineX = br.left; break; }
                lineX = br.right;
            }
            if (lineX > 0) TabCueShow(lineX, topY, hgt);
            return 0;
        }
    }
    if (m == WM_LBUTTONUP && g_tabDragFrom >= 0) {
        int from = g_tabDragFrom;
        bool dragged = g_tabDragging;
        g_tabDragFrom = -1;
        g_tabDragging = false;
        TabCueHide();
        if (dragged) {
            if (GetCapture() == h) ReleaseCapture();
            POINT pt; GetCursorPos(&pt);
            int to = TabIndexAtScreen(pt);
            if (to >= 0 && to != from) MoveTabOrder(from, to);
            return 0;                                          // 吞掉点击，避免换位后又激活
        }
        // 普通点击：先交给按钮自身处理（激活标签），之后才释放捕获
        LRESULT r = g_tabBtnOrigProc ? CallWindowProcW(g_tabBtnOrigProc, h, m, w, l) : DefWindowProcW(h, m, w, l);
        if (GetCapture() == h) ReleaseCapture();
        return r;
    }
    return g_tabBtnOrigProc ? CallWindowProcW(g_tabBtnOrigProc, h, m, w, l) : DefWindowProcW(h, m, w, l);
}
static void AttachTabMouse(HWND btn) {
    if (!btn) return;
    WNDPROC cur = (WNDPROC)GetWindowLongPtrW(btn, GWLP_WNDPROC);
    if (cur == TabBtnProc) return;
    if (!g_tabBtnOrigProc) g_tabBtnOrigProc = cur;
    SetWindowLongPtrW(btn, GWLP_WNDPROC, (LONG_PTR)TabBtnProc);
}

static LRESULT CALLBACK BmBtnProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    if (m == WM_RBUTTONUP) {
        PostMessageW(g_hwnd, WM_APP_BM_MENU, GetDlgCtrlID(h), 0);
        return 0;
    }
    if (m == WM_MBUTTONUP) {                 // Chrome：中键 → 后台新标签打开
        PostMessageW(g_hwnd, WM_APP_BM_OPEN_NEW, GetDlgCtrlID(h), 0);
        return 0;
    }
    if (m == WM_LBUTTONUP) {                 // Chrome：单击文件夹 → 直接下拉列出子项
        int idx = GetDlgCtrlID(h) - ID_BM_BASE;
        auto all = AppCore::inst().listBookmarks();
        std::vector<Bookmark> bms;
        for (auto& b : all) if (b.parentId == 0) bms.push_back(b);
        if (!g_dragActive && idx >= 0 && idx < (int)bms.size() && bms[idx].isFolder) {
            g_dragBmId = 0; g_dragActive = false;
            PostMessageW(g_hwnd, WM_APP_BM_FOLDER_DROP, (WPARAM)bms[idx].id, 0);
            return 0;                        // 吞掉，避免再触发默认"打开"
        }
    }
    if (m == WM_LBUTTONDOWN) {
        int idx = GetDlgCtrlID(h) - ID_BM_BASE;
        auto all = AppCore::inst().listBookmarks();
        std::vector<Bookmark> bms;
        for (auto& b : all) if (b.parentId == 0) bms.push_back(b);
        if (idx >= 0 && idx < (int)bms.size() && !bms[idx].isFolder) {
            g_dragBmId = bms[idx].id;
            g_dragStartX = (int)(short)LOWORD(l);
            g_dragActive = false;
        }
    } else if (m == WM_MOUSEMOVE) {
        // 只有左键按住才可能进入拖拽（w & MK_LBUTTON）；防止点击后残留 g_dragBmId 导致悬停误触发
        if (g_dragBmId != 0 && (w & MK_LBUTTON)) {
            int cx = (int)(short)LOWORD(l);
            if (!g_dragActive && abs(cx - g_dragStartX) > 6) {
                g_dragActive = true;
                SetCapture(h);
                SetCursor(LoadCursorW(nullptr, IDC_SIZEALL));
            }
            if (g_dragActive) {
                POINT p = { cx, (int)(short)HIWORD(l) };
                ClientToScreen(h, &p);
                g_dragScreenX = p.x;
                g_dragScreenY = p.y;
                InvalidateRect(g_hwnd, nullptr, FALSE);  // 重绘插入指示线
            }
        }
    } else if (m == WM_LBUTTONUP) {
        if (g_dragActive) {
            ReleaseCapture();
            FinishBookmarkDrag();
            InvalidateRect(g_hwnd, nullptr, TRUE);
        }
        // 无论是否拖拽都清除状态：防止普通点击（打开网站）后残留导致后续悬停误触发拖拽
        g_dragBmId = 0;
        g_dragActive = false;
    }
    return CallWindowProcW((WNDPROC)GetWindowLongPtrW(h, GWLP_USERDATA), h, m, w, l);
}

// ---- favicon：从网站域名取 Google s2 图标，缓存到 icons/bm_<id>.png ----
static std::string HostOf(const std::string& url) {
    std::string u = url;
    size_t p = u.find("://");
    if (p != std::string::npos) u = u.substr(p + 3);
    p = u.find('/');
    if (p != std::string::npos) u = u.substr(0, p);
    return u;
}
static void EnsureIconDir() {
    if (!g_iconDir.empty()) return;
    wchar_t exe[MAX_PATH] = {};
    GetModuleFileNameW(nullptr, exe, MAX_PATH);
    std::wstring d(exe);
    size_t sl = d.find_last_of(L"\\/");
    d = (sl != std::wstring::npos) ? d.substr(0, sl + 1) : L"";
    g_iconDir = d + L"icons\\";
    CreateDirectoryW(g_iconDir.c_str(), nullptr);
}
static void FetchIconAsync(int bmId, const std::string& url) {
    // 后台线程下载 favicon（站点 /favicon.ico，不阻塞 UI）；完成后主线程收到 WM_APP_ICON_READY
    std::thread([bmId, url]() {
        EnsureIconDir();
        std::wstring path = g_iconDir + L"bm_" + std::to_wstring(bmId) + L".ico";
        std::string host = HostOf(url);
        if (host.empty()) return;
        // 高 DPI 需要更大图标：按分辨率优先探测多个候选，保留最大的一个
        // （仅抓 /favicon.ico 通常只有 16px，被放大到 40px 物理像素会明显模糊）
        std::wstring hostw = u8to16(host);
        const wchar_t* cands[] = {
            L"/apple-touch-icon.png", L"/apple-touch-icon-precomposed.png",
            L"/favicon-192x192.png", L"/favicon-96x96.png", L"/favicon-64x64.png",
            L"/favicon-48x48.png", L"/favicon-32x32.png", L"/favicon.ico"
        };
        std::wstring tmp = path + L".tmp";
        DWORD bestSize = 0;
        for (auto c : cands) {
            bool got = false;
            for (const wchar_t* scheme : { L"https://", L"http://" }) {
                DeleteFileW(tmp.c_str());
                std::wstring u = std::wstring(scheme) + hostw + c;
                if (URLDownloadToFileW(nullptr, u.c_str(), tmp.c_str(), 0, nullptr) != S_OK) continue;
                WIN32_FILE_ATTRIBUTE_DATA fd = {};
                if (!GetFileAttributesExW(tmp.c_str(), GetFileExInfoStandard, &fd)) continue;
                DWORD sz = fd.nFileSizeLow;
                if (sz < 300 || sz > 2000000) continue;      // 空文件/错误页/异常大
                got = true;
                if (sz > bestSize) {                         // 文件大小≈图标维度，取最大
                    bestSize = sz;
                    MoveFileExW(tmp.c_str(), path.c_str(), MOVEFILE_REPLACE_EXISTING);
                }
                break;
            }
            (void)got;
            if (bestSize >= 2500) break;                     // 已拿到高清图标，不再降级探测
        }
        DeleteFileW(tmp.c_str());

        if (bestSize < 2500) {
            // 仍偏小：解析首页 HTML 声明的 rel=icon / apple-touch-icon（通常为大尺寸图标）
            std::wstring page = path + L".html";
            std::string html;
            for (const wchar_t* scheme : { L"https://", L"http://" }) {
                DeleteFileW(page.c_str());
                std::wstring u = std::wstring(scheme) + hostw + L"/";
                if (URLDownloadToFileW(nullptr, u.c_str(), page.c_str(), 0, nullptr) != S_OK) continue;
                WIN32_FILE_ATTRIBUTE_DATA hf = {};
                if (!GetFileAttributesExW(page.c_str(), GetFileExInfoStandard, &hf) || hf.nFileSizeLow < 100) continue;
                if (hf.nFileSizeLow > 600000) continue;
                std::ifstream in(page, std::ios::binary);
                html.assign((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
                break;
            }
            DeleteFileW(page.c_str());
            if (!html.empty()) {
                std::string bestHref;
                size_t pos = 0;
                while ((pos = html.find("<link", pos)) != std::string::npos) {
                    size_t end = html.find('>', pos);
                    if (end == std::string::npos) break;
                    std::string tag = html.substr(pos, end - pos);
                    pos = end + 1;
                    std::string lower = tag;
                    for (auto& ch : lower) ch = (char)tolower((unsigned char)ch);
                    if (lower.find("icon") == std::string::npos) continue;
                    size_t hp = lower.find("href=");
                    if (hp == std::string::npos) continue;
                    char q = (hp + 5 < tag.size()) ? tag[hp + 5] : '"';
                    if (q != '"' && q != (char)39) continue;   // 单引号避免转义地狱
                    size_t hs = hp + 6, he = tag.find(q, hs);
                    if (he == std::string::npos) continue;
                    std::string href = tag.substr(hs, he - hs);
                    if (href.empty()) continue;
                    if (lower.find("apple-touch-icon") != std::string::npos) { bestHref = href; break; }
                    if (bestHref.empty()) bestHref = href;
                }
                if (!bestHref.empty()) {
                    std::wstring target;
                    if (bestHref.rfind("http", 0) == 0) target = u8to16(bestHref);
                    else if (bestHref[0] == '/') target = L"https://" + hostw + u8to16(bestHref);
                    else target = L"https://" + hostw + L"/" + u8to16(bestHref);
                    DeleteFileW(tmp.c_str());
                    if (URLDownloadToFileW(nullptr, target.c_str(), tmp.c_str(), 0, nullptr) == S_OK) {
                        WIN32_FILE_ATTRIBUTE_DATA tf = {};
                        if (GetFileAttributesExW(tmp.c_str(), GetFileExInfoStandard, &tf) &&
                            tf.nFileSizeLow > bestSize && tf.nFileSizeLow < 2000000) {
                            MoveFileExW(tmp.c_str(), path.c_str(), MOVEFILE_REPLACE_EXISTING);
                        }
                    }
                    DeleteFileW(tmp.c_str());
                }
            }
        }
        if (g_hwnd) PostMessageW(g_hwnd, WM_APP_ICON_READY, bmId, 0);
    }).detach();
}
static void EnsureIcon(int bmId) {
    // 仅加载已缓存图标文件（不触发下载；下载只在收藏网站时进行）
    EnsureIconDir();
    if (g_iconCache.count(bmId)) return;
    std::wstring path = g_iconDir + L"bm_" + std::to_wstring(bmId) + L".ico";
    if (GetFileAttributesW(path.c_str()) == INVALID_FILE_ATTRIBUTES) return;
    Gdiplus::Image* img = Gdiplus::Image::FromFile(path.c_str());
    if (img && img->GetLastStatus() == Gdiplus::Ok) g_iconCache[bmId] = img;
    else delete img;
}
// 打开收藏网站时：该收藏无 favicon → 后台下载补上（完成后刷新收藏栏图标）
static void EnsureIconForOpen(int bmId, const std::string& url) {
    EnsureIcon(bmId);
    if (g_iconCache.count(bmId)) return;
    if (g_iconFetching.count(bmId)) return;
    g_iconFetching.insert(bmId);
    FetchIconAsync(bmId, url);
}
// 图标下载完成：仅加载该图标并局部重绘对应按钮（不重建整栏，避免闪烁）
static void RefreshBookmarkIcon(int bmId) {
    EnsureIcon(bmId);
    auto bms = AppCore::inst().listBookmarks();
    for (int i = 0; i < (int)bms.size(); i++) {
        if (bms[i].id == bmId) {
            HWND b = GetDlgItem(g_hwnd, ID_BM_BASE + i);
            if (b) InvalidateRect(b, nullptr, TRUE);
            break;
        }
    }
}

// ---- 收藏图标 → PNG data URL（面板快捷入口 <img> 显示真实网站图标）----
static std::string Base64Encode(const unsigned char* data, size_t len) {
    static const char* T = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    std::string out;
    int val = 0, bits = 0;
    for (size_t i = 0; i < len; i++) {
        val = (val << 8) | data[i];
        bits += 8;
        while (bits >= 6) { bits -= 6; out.push_back(T[(val >> bits) & 63]); }
    }
    if (bits > 0) out.push_back(T[(val << (6 - bits)) & 63]);
    while (out.size() % 4) out.push_back('=');
    return out;
}
static std::string BmIconDataUrl(int bmId) {
    static std::map<int, std::string> cache;  // 转换一次即缓存
    auto it = cache.find(bmId);
    if (it != cache.end()) return it->second;
    cache[bmId] = "";  // 占位防重入
    EnsureIcon(bmId);
    auto jt = g_iconCache.find(bmId);
    if (jt == g_iconCache.end() || !jt->second) return "";
    CLSID png = {};
    {
        UINT n = 0, sz = 0;
        Gdiplus::GetImageEncodersSize(&n, &sz);
        std::vector<BYTE> eb(sz);
        if (sz && n) {
            Gdiplus::GetImageEncoders(n, sz, (Gdiplus::ImageCodecInfo*)eb.data());
            auto encs = (Gdiplus::ImageCodecInfo*)eb.data();
            for (UINT i = 0; i < n; i++)
                if (wcscmp(encs[i].MimeType, L"image/png") == 0) { png = encs[i].Clsid; break; }
        }
    }
    if (!png.Data1 && !png.Data2 && !png.Data3) return "";
    IStream* ms = nullptr;
    if (FAILED(CreateStreamOnHGlobal(nullptr, TRUE, &ms))) return "";
    std::string out;
    if (jt->second->Save(ms, &png) == Gdiplus::Ok) {
        STATSTG st2 = {};
        if (SUCCEEDED(ms->Stat(&st2, STATFLAG_NONAME))) {
            ULONGLONG sz2 = st2.cbSize.QuadPart;
            if (sz2 > 0 && sz2 < 2000000) {
                std::vector<BYTE> bytes((size_t)sz2);
                ULONG rd = 0;
                LARGE_INTEGER li = {};
                ms->Seek(li, STREAM_SEEK_SET, nullptr);
                if (SUCCEEDED(ms->Read(bytes.data(), (ULONG)sz2, &rd)) && rd > 0)
                    out = "data:image/png;base64," + Base64Encode(bytes.data(), (size_t)rd);
            }
        }
    }
    ms->Release();
    cache[bmId] = out;  // 回填缓存（首次成功；空结果也缓存避免重复转码）
    return out;
}

// ---------------- OLE 拖放目标：网页链接拖入预警信息列表入库 ----------------
static std::string AlertDropUrl(IDataObject* pdo) {
    // Chromium 拖出链接提供 text/uri-list（UTF-16 或 UTF-8）；兼容标准剪贴板格式
    FORMATETC fe = {};
    fe.dwAspect = DVASPECT_CONTENT;
    fe.lindex = -1;
    fe.tymed = TYMED_HGLOBAL;
    const UINT fmtUri = RegisterClipboardFormatW(L"text/uri-list");
    const UINT fmts[3] = { fmtUri, CF_UNICODETEXT, CF_TEXT };
    for (UINT fmt : fmts) {
        fe.cfFormat = fmt;
        STGMEDIUM sm = {};
        if (FAILED(pdo->GetData(&fe, &sm)) || !sm.hGlobal) { if (sm.hGlobal) ReleaseStgMedium(&sm); continue; }
        const char* p = (const char*)GlobalLock(sm.hGlobal);
        std::string out;
        if (p) {
            if (fmt == CF_UNICODETEXT) {
                std::wstring w((const wchar_t*)p);
                size_t e = w.find_first_of(L"\r\n");
                if (e != std::wstring::npos) w = w.substr(0, e);
                out = u16to8(w);
            } else {
                SIZE_T sz = GlobalSize(sm.hGlobal);
                std::string s2(p, sz ? sz : strlen(p));
                if (s2.size() >= 2 && s2[1] == 0) {  // UTF-16LE 内容（Chromium 常以 UTF-16 提供 uri-list）
                    std::wstring w((const wchar_t*)s2.data(), s2.size() / 2);
                    size_t e = w.find_first_of(L"\r\n");
                    if (e != std::wstring::npos) w = w.substr(0, e);
                    out = u16to8(w);
                } else {
                    size_t z = s2.find("\0");
                    if (z != std::string::npos) s2 = s2.substr(0, z);
                    size_t e = s2.find_first_of("\r\n");
                    if (e != std::string::npos) s2 = s2.substr(0, e);
                    out = s2;
                }
            }
            GlobalUnlock(sm.hGlobal);
        }
        ReleaseStgMedium(&sm);
        if (!out.empty()) {
            size_t a = out.find_first_not_of("\t");
            if (a != std::string::npos) out = out.substr(a);
            if (out.compare(0, 7, "http://") == 0 || out.compare(0, 8, "https://") == 0) return out;
            return "";  // 非 http(s) 内容不当作网页链接
        }
    }
    return "";
}

static std::string TrimStr(const std::string& in) {
    size_t a = in.find_first_not_of("\t\r\n");
    if (a == std::string::npos) return "";
    size_t b = in.find_last_not_of("\t\r\n");
    return in.substr(a, b - a + 1);
}
static bool IsPlainUrl(const std::string& in) {
    std::string t = TrimStr(in);
    if (t.compare(0, 7, "http://") != 0 && t.compare(0, 8, "https://") != 0) return false;
    return t.find_first_of("\t\r\n\"'<>") == std::string::npos;
}
static std::string ExtractUrlInText(const std::string& t) {
    for (size_t i = 0; i + 7 <= t.size(); i++) {
        bool h = (t.compare(i, 7, "http://") == 0) || (i + 8 <= t.size() && t.compare(i, 8, "https://") == 0);
        if (!h) continue;
        size_t j = i;
        while (j < t.size() && t[j] != 32 && t[j] != 9 && t[j] != 13 && t[j] != 10
               && t[j] != 34 && t[j] != 39 && t[j] != 60 && t[j] != 62 && t[j] != 40 && t[j] != 41)
            j++;
        std::string u = t.substr(i, j - i);
        while (u.size() > 1 && (u.back() == 46 || u.back() == 44 || u.back() == 59 || u.back() == 33))
            u.pop_back();
        return u;
    }
    return "";
}
// UTF-8 安全截断：不切断多字节字符（否则库里会出现非法 UTF-8，前端/分析全乱）
static std::string Utf8TruncBytes(const std::string& s, size_t cap) {
    if (s.size() <= cap) return s;
    size_t n = cap;
    while (n > 0 && ((unsigned char)s[n] & 0xC0) == 0x80) --n;   // 回退到字符首字节
    return s.substr(0, n);
}
static std::string CollapseText(const std::string& in, size_t cap) {
    std::string o;
    bool sp = false;
    for (char c : in) {
        if (c == 32 || c == 9 || c == 13 || c == 10) { sp = true; continue; }
        if (sp && !o.empty()) o += 32;
        sp = false;
        o += c;
        if (o.size() >= cap) break;
    }
    return Utf8TruncBytes(o, cap);   // 截断点可能落在汉字中间，回退到字符边界
}
static std::string ActivePageTitle() {
    if (g_activeTab >= 0 && g_activeTab < (int)g_tabs.size()) return u16to8(g_tabs[g_activeTab].title);
    return "";
}
static std::string ActivePagePlatform() {
    if (g_activeTab >= 0 && g_activeTab < (int)g_tabs.size()) return g_tabs[g_activeTab].platform;
    return "";
}
static std::string AlertDropPlain(IDataObject* pdo) {
    FORMATETC fe = {};
    fe.dwAspect = DVASPECT_CONTENT;
    fe.lindex = -1;
    fe.tymed = TYMED_HGLOBAL;
    const UINT fmts[2] = { CF_UNICODETEXT, CF_TEXT };
    for (UINT fmt : fmts) {
        fe.cfFormat = fmt;
        STGMEDIUM sm = {};
        if (FAILED(pdo->GetData(&fe, &sm)) || !sm.hGlobal) { if (sm.hGlobal) ReleaseStgMedium(&sm); continue; }
        const char* p8 = (const char*)GlobalLock(sm.hGlobal);
        std::string out;
        if (p8) {
            if (fmt == CF_UNICODETEXT) {
                std::wstring w((const wchar_t*)p8);
                out = u16to8(w);
            } else {
                SIZE_T sz = GlobalSize(sm.hGlobal);
                std::string s2(p8, sz ? sz : strlen(p8));
                if (s2.size() >= 2 && s2[1] == 0) {
                    std::wstring w((const wchar_t*)s2.data(), s2.size() / 2);
                    out = u16to8(w);
                } else {
                    size_t z = s2.find("\0");
                    if (z != std::string::npos) s2 = s2.substr(0, z);
                    out = s2;
                }
            }
            GlobalUnlock(sm.hGlobal);
        }
        ReleaseStgMedium(&sm);
        out = TrimStr(out);
        if (!out.empty()) return out;
    }
    return "";
}

static std::string HtmlDecode(const std::string& in) {
    std::string o;
    o.reserve(in.size());
    for (size_t i = 0; i < in.size();) {
        if (in[i] == 38) {  // '&'
            size_t sc = in.find(59, i);  // ';'
            if (sc != std::string::npos && sc - i <= 14) {
                std::string ent = in.substr(i + 1, sc - i - 1);
                std::string rep;
                if (ent == "amp") rep = "&";
                else if (ent == "lt") rep = "<";
                else if (ent == "gt") rep = ">";
                else if (ent == "quot") rep = std::string(1, (char)34);
                else if (ent == "apos" || ent == "#39") rep = std::string(1, (char)39);
                else if (ent == "nbsp") rep = " ";
                else { o += in[i]; i++; continue; }
                o += rep;
                i = sc + 1;
                continue;
            }
        }
        o += in[i];
        i++;
    }
    return o;
}
// 读取拖拽数据的 HTML Format（Chromium 拖出链接时携带 <a href>锚文本</a> 片段）
// 返回锚文本；href 经 outHref 带出（标题=锚文本，链接=href）
static std::string AlertDropAnchor(IDataObject* pdo, std::string& outHref) {
    outHref.clear();
    FORMATETC fe = {};
    fe.dwAspect = DVASPECT_CONTENT;
    fe.lindex = -1;
    fe.tymed = TYMED_HGLOBAL;
    fe.cfFormat = RegisterClipboardFormatW(L"HTML Format");
    STGMEDIUM sm = {};
    if (FAILED(pdo->GetData(&fe, &sm)) || !sm.hGlobal) { if (sm.hGlobal) ReleaseStgMedium(&sm); return ""; }
    const char* p = (const char*)GlobalLock(sm.hGlobal);
    std::string html;
    if (p) {
        SIZE_T sz = GlobalSize(sm.hGlobal);
        std::string s2(p, sz ? sz : strlen(p));
        if (s2.size() >= 2 && s2[1] == 0) {
            std::wstring w((const wchar_t*)s2.data(), s2.size() / 2);
            html = u16to8(w);
        } else {
            html = s2;
        }
        GlobalUnlock(sm.hGlobal);
    }
    ReleaseStgMedium(&sm);
    if (html.empty()) return "";
    // CF_HTML 片段区间（StartFragment:/EndFragment: 数字定位）
    size_t a0 = 0, a1 = html.size();
    auto fragRange = [&](const char* key, size_t& dst) {
        std::string k(key);
        size_t q = html.find(k);
        if (q == std::string::npos) return;
        q += k.size();
        size_t v = 0;
        while (q < html.size() && html[q] >= 48 && html[q] <= 57) { v = v * 10 + (html[q] - 48); q++; }
        if (v > 0 && v < html.size()) dst = v;
    };
    fragRange("StartFragment:", a0);
    fragRange("EndFragment:", a1);
    if (a1 < a0 || a1 > html.size()) a1 = html.size();
    std::string frag = html.substr(a0, a1 - a0);
    // 首个 <a
    size_t pa = frag.find("<a");
    if (pa == std::string::npos) pa = frag.find("<A");
    if (pa == std::string::npos) return "";
    // href 属性（可带单/双引号或无引号）
    size_t hq = frag.find("href", pa);
    size_t gt0 = frag.find(62, pa);  // '>'
    if (hq != std::string::npos && hq < gt0) {
        size_t c = hq + 5;
        while (c < gt0 && (frag[c] == 32 || frag[c] == 9 || frag[c] == 61)) c++;  // ' ' '	' '='
        if (c < gt0 && (frag[c] == 34 || frag[c] == 39)) {  // 引号包裹
            char qc = frag[c];
            size_t c2 = frag.find(qc, c + 1);
            if (c2 != std::string::npos && c2 < gt0) outHref = HtmlDecode(frag.substr(c + 1, c2 - c - 1));
        } else {
            size_t c2 = c;
            while (c2 < gt0 && frag[c2] != 32 && frag[c2] != 9 && frag[c2] != 62) c2++;
            outHref = HtmlDecode(frag.substr(c, c2 - c));
        }
    }
    // 锚文本（<a ...> 与 </a 之间，去内嵌标签）
    if (gt0 == std::string::npos) return "";
    size_t cl = frag.find("</a", gt0);
    if (cl == std::string::npos) cl = frag.find("</A", gt0);
    if (cl == std::string::npos) return "";
    std::string txt = frag.substr(gt0 + 1, cl - gt0 - 1);
    std::string plain;
    bool inTag = false;
    for (char cc : txt) {
        if (cc == 60) { inTag = true; continue; }   // '<'
        if (cc == 62) { inTag = false; continue; }  // '>'
        if (!inTag) plain += cc;
    }
    return CollapseText(TrimStr(HtmlDecode(plain)), 120);
}

static bool AlertDropAcceptable(IDataObject* pdo) {
    return !AlertDropPlain(pdo).empty() || !AlertDropUrl(pdo).empty();
}
class AlertDropTarget : public IDropTarget {
    LONG ref = 1;
public:
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID riid, void** ppv) override {
        if (riid == IID_IUnknown || riid == IID_IDropTarget) { *ppv = this; AddRef(); return S_OK; }
        *ppv = nullptr;
        return E_NOINTERFACE;
    }
    ULONG STDMETHODCALLTYPE AddRef() override { return InterlockedIncrement(&ref); }
    ULONG STDMETHODCALLTYPE Release() override {
        LONG r = InterlockedDecrement(&ref);
        if (r == 0) delete this;
        return (ULONG)r;
    }
    HRESULT STDMETHODCALLTYPE DragEnter(IDataObject* p, DWORD, POINTL, DWORD* pe) override {
        std::string hh;
        bool hasAnchor = !AlertDropAnchor(p, hh).empty() || !hh.empty();
        *pe = (hasAnchor || AlertDropAcceptable(p)) ? DROPEFFECT_COPY : DROPEFFECT_NONE;
        return S_OK;
    }
    HRESULT STDMETHODCALLTYPE DragOver(DWORD, POINTL, DWORD* pe) override { *pe = DROPEFFECT_COPY; return S_OK; }
    HRESULT STDMETHODCALLTYPE DragLeave() override { return S_OK; }
    HRESULT STDMETHODCALLTYPE Drop(IDataObject* p, DWORD, POINTL, DWORD* pe) override {
        *pe = DROPEFFECT_NONE;
        auto& C = AppCore::inst();
        std::string url, title;
        // 1) 优先：拖的是网页链接 → HTML Format 携带 <a href>锚文本</a>（标题=该条链接文字）
        std::string href;
        std::string anchorText = AlertDropAnchor(p, href);
        if (!href.empty() && (href.compare(0, 7, "http://") == 0 || href.compare(0, 8, "https://") == 0)) {
            url = href;
            title = anchorText;
            if (title.empty()) title = ActivePageTitle();  // 无锚文本兜底页面标题
        } else {
            // 2) 文本分流：整串 URL=拖链接（标题用页面标题）；普通文本=拖文本（标题即文本，内含链接写入）
            std::string plain = AlertDropPlain(p);
            if (!plain.empty()) {
                if (IsPlainUrl(plain)) {
                    url = plain;
                    title = ActivePageTitle();
                } else {
                    title = CollapseText(plain, 120);
                    if (title.empty()) return S_OK;
                    url = ExtractUrlInText(plain);
                }
            }
            // 3) 回退：text/uri-list
            if (url.empty() && title.empty()) url = AlertDropUrl(p);
            if (url.empty() && title.empty()) return S_OK;
            if (title.empty()) {
                title = ActivePageTitle();
                if (title.empty()) { std::string h = HostOf(url); title = h.empty() ? url : h; }
            }
        }
        std::string pl = !url.empty() ? PlatformFromUrl(url) : ActivePagePlatform();
        if (pl.empty() || pl == "generic") {
            std::string ap = ActivePagePlatform();
            pl = !ap.empty() ? ap : (url.empty() ? "generic" : PlatformFromUrl(url));
        }
        AiGatePush(pl.empty() ? "generic" : pl, title, "", url, true);
        PostMessageW(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);
        PushState();
        // OLE 拖放结束后恢复鼠标光标（Chromium 拖放源偶发不还原 → 手势光标残留）
        ReleaseCapture();
        SetCursor(LoadCursorW(nullptr, IDC_ARROW));
        PostMessageW(g_hwnd, WM_APP_RESTORE_CURSOR, 0, 0);
        *pe = DROPEFFECT_COPY;
        return S_OK;
    }
};

// ---------------- 收藏栏（地址栏下方，仿 Chrome） ----------------
static void RefreshBookmarkBar() {
    // 销毁收藏项/工作台图标（5000-5100）—— 5110/5111 截图保存已移至工具栏行，不属于收藏栏
    std::vector<HWND> toKill;
    if (!g_bmBarShown) {                 // 隐藏态：清空收藏栏控件，不再布局
        for (HWND h = GetWindow(g_hwnd, GW_CHILD); h; h = GetWindow(h, GW_HWNDNEXT)) {
            int id = GetDlgCtrlID(h);
            if ((id >= ID_BM_BASE && id <= ID_BTN_WORKBENCH && id != ID_BM_STREAM_EN) || id == ID_BM_MORE)
                toKill.push_back(h);
        }
        for (HWND h : toKill) DestroyWindow(h);
        return;
    }
    for (HWND h = GetWindow(g_hwnd, GW_CHILD); h; h = GetWindow(h, GW_HWNDNEXT)) {
        int id = GetDlgCtrlID(h);
        // 5092 启用复选框位于右栏面板（非收藏栏）——刷新收藏栏时保留
        if (id >= ID_BM_BASE && id <= ID_BTN_WORKBENCH && id != ID_BM_STREAM_EN) toKill.push_back(h);
    }
    for (HWND h : toKill) DestroyWindow(h);
    // 最左：工作台功能图标（固定）
    HWND wb = CW(L"BUTTON", L"工作台", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,

                            2, 63, 80, 24, g_hwnd, (HMENU)(INT_PTR)ID_BTN_WORKBENCH, nullptr, nullptr);
    SendMessageW(wb, WM_SETFONT, (WPARAM)GetFontBm(), TRUE);
    EnableHover(wb);
    RECT rc = DesignClientRect(g_hwnd);
    auto all = AppCore::inst().listBookmarks();
    std::vector<Bookmark> bms;  // 只渲染根级（parentId==0）
    for (auto& b : all) if (b.parentId == 0) bms.push_back(b);
    g_bmOverflow.clear();
    // 按钮宽度（仿 Chrome 紧凑：图标 16 + 间距 + 12px 文字）
    auto bmW = [](const Bookmark& b) {
        int w = TextWDesign(u8to16(b.name), GetFontBm()) + 34;   // 图标 + 内边距
        if (w < 62) w = 62;
        if (w > 210) w = 210;
        return w;
    };
    // 迭代求稳定解：先按「不预留 »」试排，放不下才预留 34px 再排，直到结论不再变化
    // （旧实现固定按 12 项封顶 → 最大化时最后一项与 » 之间留出大片空白）
    const int limitFull = rc.right - 32 - 4;
    const int limitMore = limitFull - 34;
    bool needMore = false;
    for (int iter = 0; iter < 4; iter++) {
        int lim = needMore ? limitMore : limitFull;
        int x2 = 86, cnt = 0;
        for (auto& b : bms) {
            int w = bmW(b);
            if (x2 + w > lim) break;
            x2 += w + 6; cnt++;
        }
        bool overflow = (cnt < (int)bms.size());
        if (overflow == needMore) break;
        needMore = overflow;
    }
    int rightLimit = needMore ? limitMore : limitFull;
    int x = 86;
    int shown = 0;
    for (auto& b : bms) {
        int w = bmW(b);
        if (x + w > rightLimit || shown >= 80) { g_bmOverflow.push_back(b.id); continue; }  // 放不下 → 收入 » 菜单
        // Chrome 书签按钮：自绘（图标 + 名称），右键菜单
        HWND bm = CW(L"BUTTON", u8to16(b.name).c_str(), WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                x, 62, w, 26, g_hwnd, (HMENU)(INT_PTR)(ID_BM_BASE + shown), nullptr, nullptr);
        SendMessageW(bm, WM_SETFONT, (WPARAM)GetFontBm(), TRUE);
        EnableHover(bm);
        // 子类化：捕获右键弹菜单（打开/修改/复制/删除/新建文件夹/重命名）
        SetWindowLongPtrW(bm, GWLP_USERDATA, (LONG_PTR)GetWindowLongPtrW(bm, GWLP_WNDPROC));
        SetWindowLongPtrW(bm, GWLP_WNDPROC, (LONG_PTR)BmBtnProc);
        if (!b.isFolder) EnsureIcon(b.id);  // 只加载已有缓存图标（不下载、不刷新）
        x += w + 6;
        shown++;
    }
    // 溢出"更多"按钮（>>）：仅当有收藏放不下时才出现
    if (!g_bmOverflow.empty()) {
        HWND mo = CW(L"BUTTON", L"", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                rc.right - 32 - 4 - 34, 63, 34, 24, g_hwnd, (HMENU)(INT_PTR)ID_BM_MORE, nullptr, nullptr);
        SendMessageW(mo, WM_SETFONT, (WPARAM)GetFontBm(), TRUE);
        EnableHover(mo);
    }
    // 最右：信息流开关（» « 信息流，两态文字按钮），贴右缘（默认关闭 → « 展开态）
    HWND mg = CW(L"BUTTON", L"« 信息流", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                            rc.right - 32, 63, 24, 24, g_hwnd, (HMENU)(INT_PTR)ID_BM_MANAGE, nullptr, nullptr);
    SendMessageW(mg, WM_SETFONT, (WPARAM)GetFontBm(), TRUE);
    EnableHover(mg);
}

// 收藏文件夹子菜单：递归构建（文件夹→子菜单，网站→菜单项，id=BM_MENU_ID+bookmarkId）
#define BM_MENU_ID 60000
static void BuildBmMenu(HMENU parent, int folderId) {
    auto all = AppCore::inst().listBookmarks();
    std::vector<Bookmark> kids;
    for (auto& b : all) if (b.parentId == folderId) kids.push_back(b);
    for (auto& b : kids) {
        if (b.isFolder) {
            HMENU sub = CreatePopupMenu();
            AppendMenuW(parent, MF_POPUP, (UINT_PTR)sub, u8to16(b.name).c_str());
            BuildBmMenu(sub, b.id);
        } else {
            AppendMenuW(parent, MF_STRING, BM_MENU_ID + b.id, u8to16(b.name).c_str());
        }
    }
}
// 打开工作台并切到「我的收藏」栏目
static void OpenPanelCollect() {
    SetConsoleMode(true);
    if (!g_panelWebview) return;
    g_panelWebview->ExecuteScript(L"switchPage('bookmarks')", nullptr);   // 我的收藏栏目
    MobileDebug("panel: goto bookmarks");
}
static void OpenBmById(int bid) {
    auto all = AppCore::inst().listBookmarks();
    for (auto& b : all) if (b.id == bid) {
        if (!b.isFolder) EnsureIconForOpen(bid, b.url);  // 无 favicon → 后台补下载
        CreateTab(u8to16(b.url), b.platform, b.id);
        AppCore::inst().activePlatform = b.platform;
        SetConsoleMode(false);
        break;
    }
}
static void OpenFolderMenu(int folderId) {
    HMENU m = CreatePopupMenu();
    BuildBmMenu(m, folderId);
    if (GetMenuItemCount(m) == 0) { DestroyMenu(m); return; }
    POINT pt; GetCursorPos(&pt);
    SetForegroundWindow(g_hwnd);    StyleMenu(m);

    int r = (int)TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, g_hwnd, nullptr);   // 原生菜单（保证可点）
    DestroyMenu(m);
    if (r >= BM_MENU_ID) OpenBmById(r - BM_MENU_ID);
}
// 收藏栏溢出">>"菜单：列出放不下的根级收藏（文件夹可展开子菜单）
static void OpenOverflowMenu() {
    HMENU m = CreatePopupMenu();
    auto all = AppCore::inst().listBookmarks();
    for (int bid : g_bmOverflow) {
        for (auto& b : all) {
            if (b.id != bid) continue;
            if (b.isFolder) {
                HMENU sub = CreatePopupMenu();
                AppendMenuW(m, MF_POPUP, (UINT_PTR)sub, (L"📁 " + u8to16(b.name)).c_str());
                BuildBmMenu(sub, b.id);
            } else {
                AppendMenuW(m, MF_STRING, BM_MENU_ID + b.id, u8to16(b.name).c_str());
            }
            break;
        }
    }
    if (GetMenuItemCount(m) == 0) { DestroyMenu(m); return; }
    POINT pt; GetCursorPos(&pt);
    SetForegroundWindow(g_hwnd);    StyleMenu(m);

    int r = (int)TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, g_hwnd, nullptr);   // 原生菜单（保证可点）
    DestroyMenu(m);
    if (r >= BM_MENU_ID) OpenBmById(r - BM_MENU_ID);
}

// ============ 收藏弹出面板（仿 Chrome 圆角下拉：白底圆角 + 图标文字列表 + 子文件夹进入） ============
static const int kPnlW = 340, kPnlRowH = 36, kPnlBackH = 30, kPnlPad = 6;
static HWND g_bmPanelHwnd = nullptr;
static std::vector<std::vector<Bookmark>> g_bmPanelStack;  // 栈底 = 初始列表，进入子文件夹 push
static int g_bmPanelHover = -2;   // -2=返回行 -1=无 0+=项索引
static int g_bmPanelScroll = 0;
static int g_panelDragBmId = 0;   // 面板内按住待拖出项（0=无）
static RECT g_bmPanelAnchor = { 0, 0, 0, 0 };  // 锚（屏幕坐标）

static void BmPanelClose() {
    if (g_bmPanelHwnd && IsWindow(g_bmPanelHwnd)) DestroyWindow(g_bmPanelHwnd);
    g_bmPanelHwnd = nullptr;
    g_bmPanelStack.clear();
    g_bmPanelHover = -2;
    g_bmPanelScroll = 0;
}

// 计算并应用面板尺寸/位置（锚按钮下方；放不下向上弹；右缘贴屏）
static void BmPanelLayout() {
    if (!g_bmPanelHwnd) return;
    const auto& items = g_bmPanelStack.empty() ? std::vector<Bookmark>() : g_bmPanelStack.back();
    bool hasBack = g_bmPanelStack.size() > 1;
    const int rowH = D(kPnlRowH), backH = D(kPnlBackH), pad = D(kPnlPad);
    int availH = GetSystemMetrics(SM_CYSCREEN) - D(40);
    int rows = (int)items.size();
    if (rows * rowH + (hasBack ? backH : 0) + pad * 2 > availH)
        rows = (availH - (hasBack ? backH : 0) - pad * 2) / rowH;
    if (rows < 1) rows = 1;
    int w = D(kPnlW), h = (hasBack ? backH : 0) + rows * rowH + pad * 2;
    int sw = GetSystemMetrics(SM_CXSCREEN), sh = GetSystemMetrics(SM_CYSCREEN);
    int left = g_bmPanelAnchor.left;
    if (left + w > sw - 8) left = sw - w - 8;
    if (left < 8) left = 8;
    int top = g_bmPanelAnchor.bottom + 2;
    if (top + h > sh - 12) top = g_bmPanelAnchor.top - h - 2;
    if (top < 4) top = 4;
    ::SetWindowPos(g_bmPanelHwnd, HWND_TOPMOST, left, top, w, h, SWP_NOACTIVATE);   // left/top 物理，w/h 已按 DPI 换算
    InvalidateRect(g_bmPanelHwnd, nullptr, FALSE);
}
static int BmPanelHit(int y) {
    const int bH = D(kPnlBackH), pH = D(kPnlPad), rH = D(kPnlRowH);
    const auto& items = g_bmPanelStack.back();
    bool hasBack = g_bmPanelStack.size() > 1;
    int top0 = (hasBack ? bH : pH);
    if (hasBack && y < bH) return -2;
    int idx = (y - top0) / rH + g_bmPanelScroll;
    return (idx >= 0 && idx < (int)items.size()) ? idx : -1;
}
static LRESULT CALLBACK BmPanelProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    if (m == WM_ERASEBKGND) return 1;  // 防闪烁：全部自绘
    if (m == WM_PAINT) {
        PAINTSTRUCT ps; HDC hdcReal = BeginPaint(h, &ps);
        RECT rc; GetClientRect(h, &rc);
        // 双缓冲：先画到内存位图再一次性 BitBlt，避免图标异步到达时整屏重绘导致闪烁
        HDC dc = CreateCompatibleDC(hdcReal);
        HBITMAP bmpMem = CreateCompatibleBitmap(hdcReal, rc.right > 0 ? rc.right : 1,
                                                rc.bottom > 0 ? rc.bottom : 1);
        HGDIOBJ bmpOld = SelectObject(dc, bmpMem);
        COLORREF bg = g_chromeActive, line = RGB(150, 152, 158), txt = g_chromeTextOn, dim = RGB(130, 134, 140);
        HRGN panelRgn = CreateRoundRectRgn(0, 0, rc.right, rc.bottom, 12, 12);
        HBRUSH bgBr = CreateSolidBrush(bg);
        FillRgn(dc, panelRgn, bgBr);
        DeleteObject(bgBr);
        HPEN lPen = CreatePen(PS_SOLID, 1, line);
        HPEN oPen = (HPEN)SelectObject(dc, lPen);
        HBRUSH oBr = (HBRUSH)SelectObject(dc, (HBRUSH)GetStockObject(NULL_BRUSH));
        RoundRect(dc, 0, 0, rc.right - 1, rc.bottom - 1, 12, 12);
        SelectObject(dc, oBr);
        SelectObject(dc, oPen);
        DeleteObject(lPen);
        const auto& items = g_bmPanelStack.back();
        bool hasBack = g_bmPanelStack.size() > 1;
        HFONT of = (HFONT)SelectObject(dc, GetFontBm());
        SetBkMode(dc, TRANSPARENT);
        const int bH = D(kPnlBackH), pH = D(kPnlPad), rH = D(kPnlRowH);
        int top0 = (hasBack ? bH : pH);
        if (hasBack) {
            RECT br = { 0, 0, rc.right, bH };
            if (g_bmPanelHover == -2) {
                HBRUSH hb = CreateSolidBrush(BlendCol(bg, txt, 7));
                FillRect(dc, &br, hb);
                DeleteObject(hb);
            }
            SetTextColor(dc, dim);
            RECT ar = { D(12), 0, rc.right, bH };
            DrawTextW(dc, L"‹  返回上级", -1, &ar, DT_LEFT | DT_VCENTER | DT_SINGLELINE);
            HPEN sep = CreatePen(PS_SOLID, 1, BlendCol(bg, txt, 10));
            HPEN osp = (HPEN)SelectObject(dc, sep);
            MoveToEx(dc, D(4), bH, nullptr); LineTo(dc, rc.right - D(4), bH);
            SelectObject(dc, osp);
            DeleteObject(sep);
        }
        int availRows = (rc.bottom - top0) / rH;
        for (int k = g_bmPanelScroll; k < (int)items.size(); k++) {
            int i = k - g_bmPanelScroll;
            if (i >= availRows) break;
            const Bookmark& b = items[k];
            RECT ir = { pH, top0 + i * rH, rc.right - pH, top0 + (i + 1) * rH };
            if (g_bmPanelHover == k) {
                HRGN rr = CreateRoundRectRgn(ir.left + 2, ir.top + 2, ir.right - 2, ir.bottom - 2, 8, 8);
                HBRUSH hb = CreateSolidBrush(BlendCol(bg, txt, 8));
                FillRgn(dc, rr, hb);
                DeleteObject(hb);
                DeleteObject(rr);
            }
            int cy = (ir.top + ir.bottom) / 2;
            if (b.isFolder) {
                DrawFolderIcon(dc, ir.left + D(8), cy - D(11), 22, RGB(236, 190, 84), RGB(198, 145, 40));
            } else {
                Gdiplus::Image* ic = nullptr;
                auto it = g_iconCache.find(b.id);
                if (it != g_iconCache.end()) ic = it->second;
                if (ic) {
                    Gdiplus::Graphics g(dc);
                    g.SetInterpolationMode(Gdiplus::InterpolationModeHighQuality);
                    g.DrawImage(ic, (INT)ir.left + D(8), (INT)cy - D(10), D(20), D(20));
                } else {
                    COLORREF cc = RGB(120, 140, 180);
                    std::string src = b.platform.empty() ? b.name : b.platform;
                    unsigned hv = 0;
                    for (char c : src) hv = hv * 131 + (unsigned char)c;
                    cc = RGB(60 + hv % 130, 80 + (hv / 7) % 110, 110 + (hv / 13) % 110);
                    HBRUSH cb = CreateSolidBrush(cc);
                    HRGN cr = CreateRoundRectRgn(ir.left + D(8), cy - D(10), ir.left + D(28), cy + D(10), D(5), D(5));
                    FillRgn(dc, cr, cb);
                    DeleteObject(cb);
                    DeleteObject(cr);
                    SetTextColor(dc, RGB(255, 255, 255));
                    RECT lr = { ir.left + D(8), ir.top, ir.left + D(28), ir.bottom };
                    std::string ch = b.name.empty() ? "?" : std::string(1, (char)(unsigned char)b.name[0]);
                    DrawTextW(dc, u8to16(ch).c_str(), -1, &lr, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
                }
            }
            SetTextColor(dc, txt);
            RECT tr = { ir.left + D(40), ir.top, ir.right - 24, ir.bottom };
            DrawTextW(dc, u8to16(b.name).c_str(), -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
            if (b.isFolder) {
                SetTextColor(dc, dim);
                RECT er = { ir.right - 24, ir.top, ir.right - 4, ir.bottom };
                DrawTextW(dc, L"›", -1, &er, DT_RIGHT | DT_VCENTER | DT_SINGLELINE);
            }
        }
        SelectObject(dc, of);
        BitBlt(hdcReal, 0, 0, rc.right, rc.bottom, dc, 0, 0, SRCCOPY);
        SelectObject(dc, bmpOld);
        DeleteObject(bmpMem);
        DeleteDC(dc);
        EndPaint(h, &ps);
        return 0;
    }
    if (m == WM_LBUTTONDOWN) {
        const auto& items = g_bmPanelStack.back();
        int hit = BmPanelHit((short)HIWORD(l));
        if (hit >= 0 && hit < (int)items.size()) {
            g_panelDragBmId = items[hit].id;  // 按住项，支持拖出到收藏栏
            SetCapture(h);
        }
        return 0;
    }
    if (m == WM_MOUSEMOVE) {
        if (g_panelDragBmId != 0 && (w & MK_LBUTTON)) {
            POINT pt = { (short)LOWORD(l), (short)HIWORD(l) };
            ClientToScreen(h, &pt);
            // 拖到面板上方（收藏栏区域）→ 从文件夹移出到根级开头（收藏栏立即可见）
            if (pt.y <= g_bmPanelAnchor.bottom + 2 && pt.y >= g_bmPanelAnchor.top - 30) {
                auto all = AppCore::inst().listBookmarks();
                int minSort = 0;
                for (auto& x : all)
                    if (x.parentId == 0 && x.id != g_panelDragBmId && (minSort == 0 || x.sort < minSort)) minSort = x.sort;
                AppCore::inst().moveBookmark(g_panelDragBmId, minSort - 1, 0);
                g_panelDragBmId = 0;
                ReleaseCapture();
                BmPanelClose();
                RefreshBookmarkBar();
                PushState();
                return 0;
            }
        }
        int hit = BmPanelHit((short)HIWORD(l));
        if (hit != g_bmPanelHover) { g_bmPanelHover = hit; InvalidateRect(h, nullptr, FALSE); }
        return 0;
    }
    if (m == WM_CAPTURECHANGED) { g_panelDragBmId = 0; return 0; }
    if (m == WM_MOUSEWHEEL) {
        int z = (short)HIWORD(w);
        g_bmPanelScroll -= (z > 0 ? 1 : -1);
        const auto& items = g_bmPanelStack.back();
        int availRows = 6;
        if (g_bmPanelHwnd) {
            RECT rc; GetClientRect(g_bmPanelHwnd, &rc);
            availRows = (rc.bottom - (g_bmPanelStack.size() > 1 ? D(kPnlBackH) : D(kPnlPad))) / D(kPnlRowH);
        }
        int maxSc = (int)items.size() - availRows;
        if (g_bmPanelScroll > maxSc) g_bmPanelScroll = maxSc;
        if (g_bmPanelScroll < 0) g_bmPanelScroll = 0;
        InvalidateRect(h, nullptr, FALSE);
        return 0;
    }
    if (m == WM_LBUTTONUP) {
        if (g_panelDragBmId != 0) { g_panelDragBmId = 0; ReleaseCapture(); }
        int hit = BmPanelHit((short)HIWORD(l));
        const auto& items = g_bmPanelStack.back();
        if (hit == -2) {
            g_bmPanelStack.pop_back();
            g_bmPanelScroll = 0;
            g_bmPanelHover = -2;
            BmPanelLayout();
            return 0;
        }
        if (hit >= 0 && hit < (int)items.size()) {
            const Bookmark& b = items[hit];
            if (b.isFolder) {
                std::vector<Bookmark> kids;
                auto all = AppCore::inst().listBookmarks();
                for (auto& x : all) if (x.parentId == b.id) kids.push_back(x);
                g_bmPanelStack.push_back(kids);
                g_bmPanelScroll = 0;
                g_bmPanelHover = -1;
                BmPanelLayout();
            } else {
                OpenBmById(b.id);
                BmPanelClose();
            }
        }
        return 0;
    }
    if (m == WM_KEYDOWN) {
        if (w == VK_ESCAPE) BmPanelClose();
        return 0;
    }
    if (m == WM_ACTIVATE) {
        if (LOWORD(w) == WA_INACTIVE) BmPanelClose();
        return 0;
    }
    if (m == WM_DESTROY) {
        if (g_bmPanelHwnd == h) { g_bmPanelHwnd = nullptr; g_bmPanelStack.clear(); }
        return 0;
    }
    return DefWindowProcW(h, m, w, l);
}
// 打开面板：items 为初始列表，anchor 为触发按钮屏幕 rect
static void FetchIconAsync(int bmId, const std::string& url);
static void BmPanelOpen(std::vector<Bookmark> items, RECT anchor) {
    // 面板里常有缺 favicon 的条目（显示首字母占位方块）→ 打开面板时补抓一次，到达即重绘
    for (auto& b : items)
        if (!b.isFolder && !b.url.empty() && !g_iconCache.count(b.id)) FetchIconAsync(b.id, b.url);
    BmPanelClose();
    static bool clsReady = false;
    if (!clsReady) {
        WNDCLASSW wc = {};
        wc.lpfnWndProc = BmPanelProc;
        wc.hInstance = GetModuleHandleW(nullptr);
        wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
        wc.lpszClassName = L"MEBmPanel";
        wc.style = CS_DROPSHADOW;
        RegisterClassW(&wc);
        clsReady = true;
    }
    g_bmPanelStack.push_back(items);
    g_bmPanelAnchor = anchor;
    g_bmPanelHover = -1;
    g_bmPanelScroll = 0;
    HWND ph = CreateWindowExW(WS_EX_TOPMOST | WS_EX_TOOLWINDOW, L"MEBmPanel", L"", WS_POPUP,
                              anchor.left, anchor.bottom, D(kPnlW), D(100), g_hwnd, nullptr, GetModuleHandleW(nullptr), nullptr);
    g_bmPanelHwnd = ph;
    BmPanelLayout();
    ShowWindow(ph, SW_SHOWNOACTIVATE);
    SetFocus(ph);
}
// 收藏栏按钮点击：文件夹 → 面板显示其子项
static void ShowBmManager();   // 书签管理器（定义在文件后部）
static bool BmExportHtml(const std::wstring& path);
static int  BmImportHtml(const std::wstring& path, std::string* err);

static void BmPanelShowFolder(RECT anchor, int folderId) {
    std::vector<Bookmark> kids;
    auto all = AppCore::inst().listBookmarks();
    for (auto& x : all) if (x.parentId == folderId) kids.push_back(x);
    BmPanelOpen(kids, anchor);
}
// ">>"更多：面板显示溢出的根级收藏
static void BmPopShowList(const std::vector<int>& ids, POINT anchor);   // 定义见收藏夹弹窗区块
static void BmPanelShowOverflow(RECT anchor) {
    // » 溢出：与收藏夹文件夹共用同一套自绘弹窗（图标 + hover + 右键）
    POINT pt = { anchor.left, anchor.bottom + D(2) };
    BmPopShowList(g_bmOverflow, pt);
}

static LRESULT CALLBACK AddrEditProc(HWND h, UINT m, WPARAM w, LPARAM l);   // 定义见文件后部
extern WNDPROC g_origEditProc;                                             // 原始 EDIT 窗口过程（定义见后部）

// 地址栏键盘处理（SetWindowSubclass 版：比 SetWindowLongPtr 稳，可重复挂、可被他人覆盖后仍在链上）
#define ADDR_SUBCLASS_ID 0xADD1
static LRESULT CALLBACK AddrSubclassProc(HWND h, UINT m, WPARAM w, LPARAM l, UINT_PTR id, DWORD_PTR) {
    if (m == WM_KEYDOWN && w == VK_RETURN) {
        if (GetKeyState(VK_MENU) & 0x8000) {              // Alt+Enter：新标签页打开
            wchar_t buf[2048] = {};
            GetWindowTextW(h, buf, 2048);
            std::wstring u = buf;
            if (!u.empty() && u.find(L"://") == std::wstring::npos && u.find(L'.') != std::wstring::npos)
                u = L"https://" + u;
            if (!u.empty()) { CreateTab(u, "", 0, false); SetConsoleMode(false); }
            return 0;
        }
        SendMessageW(g_hwnd, WM_COMMAND, ID_BTN_GO, 0);    // Enter：当前标签打开
        return 0;
    }
    if (m == WM_KEYDOWN && w == VK_ESCAPE) {              // Esc：放弃编辑，还原当前地址
        std::wstring cur;
        if (BrowserTab* t = ActiveTab()) {
            cur = t->url;
            if (cur.empty() && t->webview) {
                LPWSTR src = nullptr;
                if (SUCCEEDED(t->webview->get_Source(&src)) && src) { cur = src; CoTaskMemFree(src); }
            }
        }
        SetWindowTextW(h, cur.c_str());
        SendMessageW(h, EM_SETSEL, 0, 0);
        if (BrowserTab* t2 = ActiveTab()) if (t2->controller)
            t2->controller->MoveFocus(COREWEBVIEW2_MOVE_FOCUS_REASON_PROGRAMMATIC);
        return 0;
    }
    return DefSubclassProc(h, m, w, l);
}

// ---------------- 地址栏下拉补全（Chrome 风格：历史/收藏匹配 + ↑↓ + Enter + 点击） ----------------
// 说明：WS_EX_NOACTIVATE 弹出窗，不抢焦点（地址栏保持输入态），鼠标点击用坐标判定。
#define SUG_MAX 8
static HWND g_sugWnd = nullptr;
struct SugItem { std::wstring url, title; };
static std::vector<SugItem> g_sugItems;
static int g_sugSel = -1;

static int SugRowH() { return D(30); }
static std::wstring SugLower(const std::wstring& s) {
    std::wstring o = s;
    for (auto& c : o) c = (wchar_t)towlower(c);
    return o;
}
static bool SugVisible() { return g_sugWnd && IsWindowVisible(g_sugWnd) && !g_sugItems.empty(); }

static void SugHide() {
    if (g_sugWnd) ShowWindow(g_sugWnd, SW_HIDE);
    g_sugSel = -1;
}

static void SugBuild(const std::wstring& q) {
    g_sugItems.clear();
    g_sugSel = -1;
    std::wstring ql = SugLower(TrimWs(q.c_str()));
    if (ql.empty()) return;
    std::vector<std::wstring> seen;
    auto push = [&](const std::wstring& u, const std::wstring& t) {
        if ((int)g_sugItems.size() >= SUG_MAX || u.empty()) return;
        for (auto& s : seen) if (s == u) return;
        seen.push_back(u);
        SugItem it; it.url = u; it.title = t;
        g_sugItems.push_back(it);
    };
    // ① 浏览历史（最近优先）
    for (auto& h : AppCore::inst().listHistory(600)) {
        if ((int)g_sugItems.size() >= SUG_MAX) break;
        std::wstring u = u8to16(h.url), t = u8to16(h.title);
        if (SugLower(u).find(ql) == std::wstring::npos && SugLower(t).find(ql) == std::wstring::npos) continue;
        push(u, t);
    }
    // ② 收藏补充
    for (auto& b : AppCore::inst().listBookmarks()) {
        if ((int)g_sugItems.size() >= SUG_MAX) break;
        if (b.isFolder) continue;
        std::wstring u = u8to16(b.url), t = u8to16(b.name);
        if (SugLower(u).find(ql) == std::wstring::npos && SugLower(t).find(ql) == std::wstring::npos) continue;
        push(u, t);
    }
}

static void SugNavigate(const std::wstring& u);

static LRESULT CALLBACK SugProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_PAINT: {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps);
        RECT rc;
        GetClientRect(h, &rc);
        HBRUSH bg = CreateSolidBrush(g_chromeBar);
        FillRect(dc, &rc, bg);
        DeleteObject(bg);
        HPEN pen = CreatePen(PS_SOLID, 1, BlendCol(g_chromeBar, g_chromeIcon, 26));
        HPEN op = (HPEN)SelectObject(dc, pen);
        HBRUSH ob = (HBRUSH)SelectObject(dc, GetStockObject(NULL_BRUSH));
        Rectangle(dc, rc.left, rc.top, rc.right, rc.bottom);
        SelectObject(dc, op);
        SelectObject(dc, ob);
        DeleteObject(pen);
        SetBkMode(dc, TRANSPARENT);
        HFONT of = (HFONT)SelectObject(dc, GetFontAddr());
        int rh = SugRowH();
        for (int i = 0; i < (int)g_sugItems.size(); ++i) {
            RECT row = { rc.left, rc.top + i * rh + 1, rc.right - 1, rc.top + (i + 1) * rh };
            if (i == g_sugSel) {
                HBRUSH sb = CreateSolidBrush(BlendCol(g_chromeBar, g_chromeIcon, 22));
                FillRect(dc, &row, sb);
                DeleteObject(sb);
            }
            // 主行：URL（主题前景色）；次行右侧：标题（弱化色），单行省略
            RECT r1 = row;
            r1.left += D(12);
            r1.right -= D(12);
            SetTextColor(dc, g_chromeIcon);
            std::wstring line = g_sugItems[i].url;
            if (!g_sugItems[i].title.empty()) {
                std::wstring t = g_sugItems[i].title;
                line += L"   ";
                line += t;
            }
            DrawTextW(dc, line.c_str(), -1, &r1, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS | DT_NOPREFIX);
        }
        SelectObject(dc, of);
        EndPaint(h, &ps);
        return 0;
    }
    case WM_MOUSEMOVE: {
        int rh = SugRowH();
        int idx = GET_Y_LPARAM(l) / (rh ? rh : 1);
        if (idx != g_sugSel && idx >= 0 && idx < (int)g_sugItems.size()) {
            g_sugSel = idx;
            InvalidateRect(h, nullptr, FALSE);
        }
        break;
    }
    case WM_MOUSELEAVE:
        if (g_sugSel != -1) { g_sugSel = -1; InvalidateRect(h, nullptr, FALSE); }
        break;
    case WM_LBUTTONDOWN: {
        int rh = SugRowH();
        int idx = GET_Y_LPARAM(l) / (rh ? rh : 1);
        if (idx >= 0 && idx < (int)g_sugItems.size()) {
            std::wstring u = g_sugItems[idx].url;
            SugHide();
            SugNavigate(u);
        }
        return 0;
    }
    }
    return DefWindowProcW(h, m, w, l);
}

// 打开 URL（当前标签或新标签），并回填地址栏
static void SugNavigate(const std::wstring& u) {
    if (u.empty()) return;
    BrowserTab* at = ActiveTab();
    if (at && at->webview) {
        at->url = u;
        at->platform = "";
        at->webview->Navigate(u.c_str());
        if (g_consoleMode) SetConsoleMode(false);
    } else {
        CreateTab(u, "", 0, false);
        SetConsoleMode(false);
    }
    HWND t = AddrTarget();
    if (t) { SetWindowTextW(t, u.c_str()); SendMessageW(t, EM_SETSEL, 0, 0); }
}

static void SugShow(const std::wstring& q) {
    SugBuild(q);
    { std::string qa; for (wchar_t c : q) qa.push_back((char)(c & 0x7F));
      MobileDebug(("sug: q=[" + qa + "] items=" + std::to_string(g_sugItems.size())).c_str()); }
    if (g_sugItems.empty()) { SugHide(); return; }
    if (!g_sugWnd) {
        WNDCLASSEXW wc = { sizeof(wc) };
        wc.lpfnWndProc = SugProc;
        wc.hInstance = GetModuleHandleW(nullptr);
        wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
        wc.lpszClassName = L"MEBSugWnd";
        RegisterClassExW(&wc);
        g_sugWnd = CreateWindowExW(WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST, L"MEBSugWnd", L"",
                                   WS_POPUP, 0, 0, 10, 10, g_hwnd, nullptr, GetModuleHandleW(nullptr), nullptr);
    }
    HWND ed = AddrTarget();
    if (!ed || !g_sugWnd) return;
    RECT er;
    GetWindowRect(ed, &er);
    int rh = SugRowH();
    int hgt = (int)g_sugItems.size() * rh + 2;
    SetWindowPos(g_sugWnd, HWND_TOPMOST, er.left, er.bottom + D(2), er.right - er.left, hgt, SWP_NOACTIVATE | SWP_SHOWWINDOW);
    InvalidateRect(g_sugWnd, nullptr, TRUE);
}

// 键盘操作（在地址栏子类/消息循环里调用）：±1 移动
static void SugMove(int delta) {
    if (g_sugItems.empty()) return;
    int n = (int)g_sugItems.size();
    if (g_sugSel < 0) g_sugSel = (delta > 0 ? 0 : n - 1);
    else g_sugSel = (g_sugSel + delta + n) % n;
    if (g_sugWnd) InvalidateRect(g_sugWnd, nullptr, FALSE);
}

static std::wstring SugSelected() {
    if (g_sugSel >= 0 && g_sugSel < (int)g_sugItems.size()) return g_sugItems[g_sugSel].url;
    return L"";
}

// 保证地址栏键盘处理始终生效（控件重建/换主题后子类仍在链上）
static void EnsureAddrSubclass() {
    if (!g_addrEdit) return;
    BOOL ok = SetWindowSubclass(g_addrEdit, AddrSubclassProc, ADDR_SUBCLASS_ID, 0);
    static long long lastLog = 0;
    long long h = (long long)(intptr_t)g_addrEdit;
    if (h != lastLog) {           // 只在句柄变化时打一次，避免刷屏
        lastLog = h;
        MobileDebug(("addr-diag: subclass hwnd=" + std::to_string(h) + " ok=" + (ok ? "1" : "0")).c_str());
    }
}

// Chrome 行为：地址栏默认省略协议（https:// / http://），输入时可照常带协议
static std::wstring AddrDisplay(const std::wstring& u) {
    if (u.find(L"https://") == 0) return u.substr(8);
    if (u.find(L"http://") == 0) return u.substr(7);
    return u;
}

// Chrome 行为：空闲 → 显示 ⟳（刷新）；加载中 → 同位置显示 ✕（停止），两者互斥
static void SyncNavButtons() {
    bool loading = false;
    if (g_activeTab >= 0 && g_activeTab < (int)g_tabs.size()) loading = g_tabs[g_activeTab].loading;
    HWND rf = GetDlgItem(g_hwnd, ID_BTN_REFRESH), st = GetDlgItem(g_hwnd, ID_BTN_STOP);
    if (rf && st) {
        ShowWindow(rf, loading ? SW_HIDE : SW_SHOW);
        ShowWindow(st, loading ? SW_SHOW : SW_HIDE);
    }
}

static void UpdateAddressBar() {
    if (!g_addrEdit) return;
    EnsureAddrSubclass();
    SyncNavButtons();
    if (BrowserTab* t = ActiveTab(); t && t->webview) {
        LPWSTR uri = nullptr;
        if (SUCCEEDED(t->webview->get_Source(&uri)) && uri) {
            t->url = uri;  // 总是同步标签 URL
            // 用户正在输入（有焦点且已有内容）时不覆盖；输入框为空时必须刷新，
            // 否则点收藏项/新建标签后地址栏会一直空白（用户看不到当前网址）
            bool typing = (GetFocus() == g_addrEdit) && (GetWindowTextLengthW(g_addrEdit) > 0);
            if (!typing) SetWindowTextW(g_addrEdit, AddrDisplay(uri).c_str());
            CoTaskMemFree(uri);
        }
    }
}
static void UpdateAddressBarForce() {
    EnsureAddrSubclass();  // 导航命令后强制刷新（无视焦点）
    if (!g_addrEdit) return;
    if (BrowserTab* t = ActiveTab(); t && t->webview) {
        LPWSTR uri = nullptr;
        if (SUCCEEDED(t->webview->get_Source(&uri)) && uri) {
            t->url = uri;
            SetWindowTextW(g_addrEdit, AddrDisplay(uri).c_str());
            CoTaskMemFree(uri);
        }
    }
}

static WNDPROC g_origEditProc = nullptr;
static LRESULT CALLBACK AddrEditProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    if (m == WM_KEYDOWN && w == VK_RETURN) {
        // Chrome 行为：Alt+Enter = 在新标签页打开；Enter = 当前标签打开
        if (GetKeyState(VK_MENU) & 0x8000) {
            wchar_t buf[2048] = {};
            GetWindowTextW(h, buf, 2048);
            std::wstring u = buf;
            if (!u.empty() && u.find(L"://") == std::wstring::npos && u.find(L'.') != std::wstring::npos)
                u = L"https://" + u;
            if (!u.empty()) { CreateTab(u, ""); SetConsoleMode(false); }
            return 0;
        }
        SendMessageW(g_hwnd, WM_COMMAND, ID_BTN_GO, 0);
        return 0;
    }
    if (m == WM_KEYDOWN && w == VK_ESCAPE) {
        // Chrome 行为：Esc 放弃编辑，还原为当前页面地址并回到网页
        // 注意：UpdateAddressBar() 在"地址栏正在编辑"时会主动跳过，所以这里必须直接回填
        std::wstring cur;
        if (BrowserTab* t = ActiveTab()) {
            cur = t->url;
            if (cur.empty() && t->webview) {           // tab.url 未回填时读页面真实 Source
                LPWSTR src = nullptr;
                if (SUCCEEDED(t->webview->get_Source(&src)) && src) { cur = src; CoTaskMemFree(src); }
            }
        }
        SetWindowTextW(h, cur.c_str());
        SendMessageW(h, EM_SETSEL, 0, 0);
        if (BrowserTab* t2 = ActiveTab()) if (t2->controller) t2->controller->MoveFocus(COREWEBVIEW2_MOVE_FOCUS_REASON_PROGRAMMATIC);
        return 0;
    }
    if (m == WM_CHAR) {
        LRESULT r = CallWindowProcW(g_origEditProc, h, m, w, l);   // 先让字符进控件
        wchar_t buf[1024] = {};
        GetWindowTextW(h, buf, 1024);
        SugShow(buf);
        return r;
    }
    if (m == WM_KEYDOWN && w == VK_BACK) {
        LRESULT r = CallWindowProcW(g_origEditProc, h, m, w, l);
        wchar_t buf[1024] = {};
        GetWindowTextW(h, buf, 1024);
        if (buf[0]) SugShow(buf); else SugHide();
        return r;
    }
    if (m == WM_KEYDOWN && (w == VK_DOWN || w == VK_UP)) {   // ↑↓ 在建议列表里选
        if (!SugVisible()) { wchar_t buf[1024] = {}; GetWindowTextW(h, buf, 1024); SugShow(buf); }
        SugMove(w == VK_DOWN ? 1 : -1);
        return 0;
    }
    if (m == WM_KILLFOCUS) { SugHide(); UpdateAddressBar(); }  // 离开地址栏：收起建议 + 刷新为实际 URL
    LRESULT r = CallWindowProcW(g_origEditProc, h, m, w, l);
    // 不再使用窗口区域做圆角：区域只裁剪本窗口，父窗绘制被"子的矩形"裁剪 → 切换主题/重绘后
    // 角上会残留上一次的颜色（用户现象：启动是胶囊、随后变四边形）。改为父窗自绘胶囊底 + 本控件
    // 内缩绘制在同色胶囊之上（见 WM_PAINT 与 SetLayout）。
    return r;
}

// Chrome 行为：Ctrl+L / F6 → 聚焦地址栏并全选
static void FocusAddressBar(bool selectAll) {
    if (!g_addrEdit) return;
    SetConsoleMode(false);
    UpdateAddressBar();
    SetFocus(g_addrEdit);
    if (selectAll) SendMessageW(g_addrEdit, EM_SETSEL, 0, -1);
}

// ---------------- 布局（控制台/浏览互斥 + 右栏实时流） ----------------
// 用「绘制时实际使用的字体」实测文字物理宽度（右栏标题行控件按文字自适应宽度）
static int MeasPhys(HFONT f, const wchar_t* s) {
    if (!s || !*s) return 0;
    HDC dc = GetDC(g_hwnd);
    if (!dc) return 0;
    HGDIOBJ old = f ? SelectObject(dc, (HGDIOBJ)f) : nullptr;
    SIZE sz = {};
    GetTextExtentPoint32W(dc, s, (int)wcslen(s), &sz);
    if (old) SelectObject(dc, old);
    ReleaseDC(g_hwnd, dc);
    return sz.cx;
}
// 自绘复选框的宽度 = 复选框占位(29) + 文字 + 右侧留白(8)，全部按设计像素
static int ChkPillWidth(const wchar_t* label) {
    int tw = UnD(MeasPhys(GetFontBm(), label));
    int w = 29 + tw + 4;
    return w < 44 ? 44 : w;
}

static void SetLayout() {
    RECT rc = DesignClientRect(g_hwnd);
    // 右上角窗口按钮：贴右、与标签栏同高
    EnsureAddrSubclass();          // 地址栏键盘处理（Enter/Esc/Alt+Enter）常驻挂接
    SyncNavButtons();              // ⟳/✕ 按加载状态互斥显示
    HWND wmin = GetDlgItem(g_hwnd, ID_WIN_MIN);
    if (wmin) {
        MW(wmin, rc.right - 138, 0, 46, 30, TRUE);
        MW(GetDlgItem(g_hwnd, ID_WIN_MAX), rc.right - 92, 0, 46, 30, TRUE);
        MW(GetDlgItem(g_hwnd, ID_WIN_CLOSE), rc.right - 46, 0, 46, 30, TRUE);
        // 同步强制重绘（最大化/还原后按钮区域仅靠 InvalidateRect 不刷新，需立即重绘）
        RedrawWindow(wmin, nullptr, nullptr, RDW_INVALIDATE | RDW_UPDATENOW);
        RedrawWindow(GetDlgItem(g_hwnd, ID_WIN_MAX), nullptr, nullptr, RDW_INVALIDATE | RDW_UPDATENOW);
        RedrawWindow(GetDlgItem(g_hwnd, ID_WIN_CLOSE), nullptr, nullptr, RDW_INVALIDATE | RDW_UPDATENOW);
    }
    // 工具栏行：⭐收藏/保存/截图（纯图标）贴右、地址栏弹性宽度（缩放窗口实时跟随）
    // 右侧四个工具按钮（自右向左）：📥下载 / 📷截图 / 💾保存 / ★收藏
    HWND dl = GetDlgItem(g_hwnd, ID_BTN_DOWNLOAD);
    if (dl) MW(dl, rc.right - 44, 30, 38, 30, TRUE);
    HWND cap = GetDlgItem(g_hwnd, ID_BTN_CAPTURE);
    if (cap) MW(cap, rc.right - 84, 30, 38, 30, TRUE);
    HWND save = GetDlgItem(g_hwnd, ID_BTN_SAVEPAGE);
    if (save) MW(save, rc.right - 124, 30, 38, 30, TRUE);
    HWND star = GetDlgItem(g_hwnd, ID_BTN_ADDBM);
    if (star) MW(star, rc.right - 240, 30, 34, 30, TRUE);
    HWND trb = GetDlgItem(g_hwnd, ID_BTN_TRANS);
    if (trb) MW(trb, rc.right - 200, 30, 34, 30, TRUE);   // 翻译图标：键鼠图标左侧
    if (HWND rb = GetDlgItem(g_hwnd, ID_BTN_REC)) MW(rb, rc.right - 160, 30, 34, 30, TRUE);
    if (g_addrEdit) {
        int addrW = rc.right - 212 - 152;  // 右端让出 ★/译/🖱/💾/📷/📥 五个按钮位
        if (addrW < 200) addrW = 200;  // 极小窗口保底宽度
        // 内缩进胶囊内（父窗自绘的胶囊边缘得以露出 → 圆角稳定）
        // 胶囊内宽：与父窗绘制的胶囊(152 .. rc.right-132)内缩 8px，避免遮住两端圆弧
        int pillW = rc.right - D(206) - D(112);   // 右端包住收藏 ★（Chrome：★ 在胶囊内）   // 右端让到工具栏图标按钮（★ 起始 right-200）左侧，避免胶囊灰底从按钮缝隙里漏出来
        int ew = pillW - D(16) - D(34);           // 让出胶囊内 ★ 的位置
        if (ew < D(60)) ew = D(60);
        MW(g_addrEdit, 112 + 8, 35, ew, 20, TRUE);
        {
            HRGN rgn = CreateRoundRectRgn(0, 0, D(ew) + 1, D(20) + 1, D(20), D(20));
            SetWindowRgn(g_addrEdit, rgn, TRUE);   // 两端半圆，系统接管 rgn 生命周期
        }
    }
    // 收藏栏最右：信息流开关（»/« 信息流）始终贴窗口右缘
    HWND mg = GetDlgItem(g_hwnd, ID_BM_MANAGE);
    if (mg) MW(mg, rc.right - 32, 63, 24, 24, TRUE);   // 圆形信息图标（24x24）
    const int top = g_bmBarShown ? 90 : 60;   // 标签栏 30 + 工具栏 30 (+ 收藏栏 30)
    int w = rc.right - rc.left, h = rc.bottom - top;

    const bool isPanel = g_consoleMode != 0;
    const int rightW = g_rightShown ? 300 : 0;   // 右栏（实时信息流+预警）宽；工作台/浏览模式均可展开
    const int midW = w - rightW;
    if (isPanel) {
        // 控制台（工作台面板）模式：面板占主区；点「信息流」开关后面板收窄、右栏展开
        MW(g_panelHost, 0, top, midW, h, TRUE);
        MW(g_contentHost, 0, top, 0, h, TRUE);
        MW(g_rightHost, midW, top, rightW, h, TRUE);
        if (g_panelController) g_panelController->put_Bounds(RECT{0, 0, D(midW), D(h)});
        // 控制台模式：所有前台网页标签一律隐藏（不只当前标签），隐形巡检标签摆到屏幕外继续渲染
        for (auto& tt : g_tabs) {
            if (!tt.controller) continue;
            if (tt.hidden) {
                tt.controller->put_Bounds(RECT{ -20000, -20000, 2, 2 });
                tt.controller->put_IsVisible(TRUE);
            } else {
                tt.controller->put_IsVisible(FALSE);
            }
        }
    } else {
        // 浏览模式：浏览器 + 右实时流（无左栏）
        MW(g_contentHost, 0, top, midW, h, TRUE);
        MW(g_rightHost, midW, top, rightW, h, TRUE);
        MW(g_panelHost, 0, top, 0, h, TRUE);
        if (g_panelController) g_panelController->put_Bounds(RECT{0, 0, 0, D(h)});
        if (BrowserTab* t = ActiveTab(); t && t->controller) {
            t->controller->put_IsVisible(TRUE);
            if (!t->hidden) t->controller->put_Bounds(RECT{0, 0, D(midW), D(h)});
        }
        // 隐形巡检标签不许占内容区：统一摆到屏幕外
        for (auto& tt : g_tabs) {
            if (tt.hidden && tt.controller) tt.controller->put_Bounds(RECT{ -20000, -20000, 2, 2 });
        }
    }
    // ListView 列宽随右栏宽度
    if (g_streamList) {
        LVCOLUMNW col;
        col.mask = LVCF_WIDTH;
        // 与预警信息列表保持同一套列宽比例（平台/标题/链接），两栏视觉一致
        col.cx = rightW > 200 ? D(56) : 0;
        SendMessageW(g_streamList, LVM_SETCOLUMNW, 0, (LPARAM)&col);
        col.cx = rightW > 200 ? D(rightW - 128) : 0;
        SendMessageW(g_streamList, LVM_SETCOLUMNW, 1, (LPARAM)&col);
        col.cx = rightW > 200 ? D(64) : 0;
        SendMessageW(g_streamList, LVM_SETCOLUMNW, 2, (LPARAM)&col);
    }
    // 预警列表列宽（按 DPI + 右栏宽度；平台/标题/链接）
    if (g_alertList) {
        LVCOLUMNW acol;
        acol.mask = LVCF_WIDTH;
        acol.cx = D(56);
        SendMessageW(g_alertList, LVM_SETCOLUMNW, 0, (LPARAM)&acol);
        acol.cx = rightW > 200 ? D(rightW - 128) : 0;
        SendMessageW(g_alertList, LVM_SETCOLUMNW, 1, (LPARAM)&acol);
        acol.cx = rightW > 200 ? D(64) : 0;
        SendMessageW(g_alertList, LVM_SETCOLUMNW, 2, (LPARAM)&acol);
    }
    // 右栏内部：实时信息流（上）与预警信息（下）按高度均分（两种模式共用）
    if (rightW > 0) {
        int y2 = 34;                       // 流 ListView 顶（标题行下方）
        int lvH = (h - 34 - 40) / 2 - 16;  // 每个列表高度
        if (lvH < 60) lvH = 60;
        int alertCapY = y2 + lvH + 4;
        int alertY = alertCapY + 28;
        int alertH = h - alertY - 6;
        if (alertH < 40) alertH = 40;
        MW(g_streamList, 4, y2, rightW - 8, lvH - 6, TRUE);
        // 预警区标题行（单行 24）：「AI研判」勾选框靠左；原左侧空白状态条已隐藏
        // 小节标签靠右：「实时信息」与标题行同行；「预警信息」与 AI研判 同行
        HWND clrB = GetDlgItem(g_hwnd, ID_BTN_STREAM_CLEAR);
        if (clrB) { ShowWindow(clrB, SW_SHOW); MW(clrB, midW + 150, top + 4, 96, 26, TRUE); }
        HWND lb1 = GetDlgItem(g_rightHost, ID_STREAM_LABEL);
        if (lb1) { ShowWindow(lb1, SW_SHOW); MW(lb1, 236, 4, rightW - 240, 26, TRUE); }
        HWND lb2 = GetDlgItem(g_rightHost, ID_ALERT_LABEL);
        if (lb2) { ShowWindow(lb2, SW_SHOW); MW(lb2, rightW - 96, alertCapY, 92, 24, TRUE); }
        if (g_alertCap) ShowWindow(g_alertCap, SW_HIDE);
        if (g_alertJudge) {
            ShowWindow(g_alertJudge, SW_SHOW);
            MW(g_alertJudge, 4, alertCapY, 104, 24, TRUE);
        }
        MW(g_alertList, 4, alertY, rightW - 8, alertH, TRUE);
        // 右栏标题行：「启用」+「AI过滤」（原右侧「» 实时信息流」装饰标签已移除）
        HWND enB = GetDlgItem(g_hwnd, ID_BM_STREAM_EN);
        // 宽度按文字实测自适应（原来写死 62/86/96，文字短了显空、长了被截）
        int hx = midW + D(6);
        const int hh = 26, gapH = D(1);   // 间隔已收到最小（1px），按钮文字间不再留白
        if (enB) {
            ShowWindow(enB, SW_SHOW);
            int w = ChkPillWidth(L"启用");
            MW(enB, hx, top + 4, w, hh, TRUE);
            hx += w + gapH;
        }
        HWND aifB = GetDlgItem(g_hwnd, ID_STREAM_AIFILTER);
        if (aifB) {
            ShowWindow(aifB, SW_SHOW);
            int w = ChkPillWidth(L"AI过滤");
            MW(aifB, hx, top + 4, w, hh, TRUE);
            hx += w + gapH;
        }
        if (HWND clrB = GetDlgItem(g_hwnd, ID_BTN_STREAM_CLEAR)) {
            wchar_t txt[32] = {};
            GetWindowTextW(clrB, txt, 32);
            HFONT bf = (HFONT)SendMessageW(clrB, WM_GETFONT, 0, 0);
            int w = UnD(MeasPhys(bf ? bf : GetFontBm(), txt)) + 14;   // 左右各 7 设计像素内边距
            if (w < 44) w = 44;
            MW(clrB, hx, top + 4, w, hh, TRUE);
            hx += w + gapH;
        }

    } else {
        HWND enB = GetDlgItem(g_hwnd, ID_BM_STREAM_EN);
        if (enB) ShowWindow(enB, SW_HIDE);
        HWND aifB = GetDlgItem(g_hwnd, ID_STREAM_AIFILTER);
        if (aifB) ShowWindow(aifB, SW_HIDE);
        if (HWND clrB2 = GetDlgItem(g_hwnd, ID_BTN_STREAM_CLEAR)) ShowWindow(clrB2, SW_HIDE);
        if (g_alertJudge) ShowWindow(g_alertJudge, SW_HIDE);
        if (HWND lb1 = GetDlgItem(g_rightHost, ID_STREAM_LABEL)) ShowWindow(lb1, SW_HIDE);
        if (HWND lb2 = GetDlgItem(g_rightHost, ID_ALERT_LABEL)) ShowWindow(lb2, SW_HIDE);
    }
}



// 平台登录态 Cookie 键
static bool IsLoginCookie(const std::string& platform, const std::wstring& name) {
    if (platform == "douyin") return name == L"sessionid" || name == L"sessionid_ss";
    if (platform == "bilibili") return name == L"SESSDATA";
    if (platform == "weibo") return name == L"SUB" || name == L"SUBP";
    if (platform == "xiaohongshu") return name == L"web_session";
    if (platform == "zhihu") return name == L"z_c0";
    if (platform == "kuaishou") return name == L"kuaishou_session" || name == L"passToken" || name == L"userId";
    if (platform == "baidu" || platform == "tieba") return name == L"BDUSS";
    if (platform == "toutiao") return name == L"sessionid" || name == L"sessionid_ss";
    if (platform == "netease") return name == L"NTES_SESS" || name == L"P_OINFO";
    return false;
}


// 页面级登录探针：返回 "1"=看起来已登录，"0"=存在登录入口/登录弹层，"−1"=无法判断。
// 仅凭 Cookie 会误报（服务端过期后 Cookie 仍在），故与页面现象交叉判定。
static const wchar_t* kLoginProbeJs =
    L"(function(){try{"
    L" var t=(document.body?document.body.innerText:'')||'';"
    L" var bad=/(\u626b\u7801\u767b\u5f55|\u767b\u5f55\u540e\u63a8\u8350|\u8bf7\u8f93\u5165\u624b\u673a\u53f7|\u65b0\u7528\u6237\u53ef\u76f4\u63a5\u767b\u5f55|\u767b\u5f55\u540e\u67e5\u770b|\u8bf7\u5148\u767b\u5f55)/.test(t);"
    L" var ok=/(\u9000\u51fa\u767b\u5f55|\u6211\u7684\u4e3b\u9875|\u6211\u7684\u6536\u85cf|\u6d88\u606f\u4e2d\u5fc3)/.test(t);"
    L" if(ok&&!bad)return '1';"
    L" if(bad)return '0';"
    L" return '-1';"
    L"}catch(e){return '-1';}})();";

// 检测当前标签平台的登录态（Cookie 命中后再用页面现象复核，区分"已登录/登录失效"）

// ===================== 账号中心：导出各平台 Cookie =====================
// 数据来源：WebView2 CookieManager（按平台首页 URL 取匹配 Cookie，含 HttpOnly），
// 输出：<dir>\<platform>.txt（Netscape cookies.txt）+ <platform>.json + _index.json
static std::wstring CkDesktopDir() {
    wchar_t buf[MAX_PATH] = {};
    if (SUCCEEDED(SHGetFolderPathW(nullptr, CSIDL_DESKTOPDIRECTORY, nullptr, 0, buf))) return buf;
    return AppDir();
}
static std::string CkCleanField(const std::string& v) {
    std::string o;
    o.reserve(v.size());
    for (char c : v) { if (c == '\r' || c == '\n' || c == '\t') o += ' '; else o += c; }
    return o;
}
static bool CkWriteAll(const std::wstring& path, const std::string& data) {
    FILE* f = nullptr;
    if (_wfopen_s(&f, path.c_str(), L"wb") != 0 || !f) return false;
    fwrite(data.data(), 1, data.size(), f);
    fclose(f);
    return true;
}

struct CkExpCookie { std::string name, value, domain, path; bool secure, httpOnly; long long expires; };
static std::vector<CkExpCookie> g_ckCookies;
static std::vector<std::pair<std::string, std::string>> g_ckQueue;   // (platform, home)
static size_t g_ckPos = 0;
static std::wstring g_ckOutDir;
static ComPtr<ICoreWebView2> g_ckWvKeep;
static ComPtr<ICoreWebView2_12> g_ckWv12;
static ComPtr<ICoreWebView2CookieManager> g_ckCm;
static std::string g_ckIndexJson;
static int g_ckOkPlats = 0, g_ckTotalCookies = 0;

static void CkExpReport(bool ok, const std::string& msg) {
    Json d = Json::makeObj();
    d.set("ok", Json::makeBool(ok));
    d.set("msg", Json::makeStr(msg));
    d.set("dir", Json::makeStr(u16to8(g_ckOutDir)));
    SendPanel("acc_export", d);
    ToastMsg(msg);
}

static void CkExpNext();

static void CkExpCollect(std::vector<CkExpCookie>& out) {
    // 排序：同一域下按 name 稳定输出
    std::sort(out.begin(), out.end(), [](const CkExpCookie& a, const CkExpCookie& b) {
        if (a.domain != b.domain) return a.domain < b.domain;
        return a.name < b.name;
    });
}

static void CkExpWritePlatform(const std::string& plat, const std::string& home, std::vector<CkExpCookie>& cks) {
    CkExpCollect(cks);
    // Netscape cookies.txt
    std::string ns = "# Netscape HTTP Cookie File\n# 由 MediaEyeBrowser 账号中心导出（含 HttpOnly）\n";
    std::string hdr;   // Cookie 请求头形式
    Json arr = Json::makeArr();
    for (auto& c : cks) {
        bool sub = !c.domain.empty() && c.domain[0] == '.';
        ns += c.domain + "\t" + (sub ? "TRUE" : "FALSE") + "\t" + (c.path.empty() ? "/" : c.path) + "\t" +
              (c.secure ? "TRUE" : "FALSE") + "\t" + std::to_string(c.expires) + "\t" + CkCleanField(c.name) +
              "\t" + CkCleanField(c.value) + "\n";
        if (!hdr.empty()) hdr += "; ";
        hdr += c.name + "=" + c.value;
        Json o = Json::makeObj();
        o.set("name", Json::makeStr(c.name));
        o.set("value", Json::makeStr(c.value));
        o.set("domain", Json::makeStr(c.domain));
        o.set("path", Json::makeStr(c.path));
        o.set("secure", Json::makeBool(c.secure));
        o.set("httpOnly", Json::makeBool(c.httpOnly));
        o.set("expires", Json::makeNum((double)c.expires));
        arr.push(o);
    }
    std::wstring base = g_ckOutDir + L"\\" + u8to16(plat);
    CkWriteAll(base + L".txt", ns);
    Json j = Json::makeObj();
    j.set("platform", Json::makeStr(plat));
    j.set("url", Json::makeStr(home));
    SYSTEMTIME st; GetLocalTime(&st);
    char ts[32];
    sprintf_s(ts, "%04d-%02d-%02d %02d:%02d:%02d", st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond);
    j.set("exported", Json::makeStr(ts));
    j.set("count", Json::makeNum((double)cks.size()));
    j.set("cookie", Json::makeStr(hdr));
    j.set("cookies", arr);
    CkWriteAll(base + L".json", j.dump());
    if (!g_ckIndexJson.empty()) g_ckIndexJson += ",\n";
    g_ckIndexJson += "  {\"platform\":\"" + plat + "\",\"count\":" + std::to_string(cks.size()) +
                     ",\"file\":\"" + plat + ".txt\"}";
    if (!cks.empty()) g_ckOkPlats++;
    g_ckTotalCookies += (int)cks.size();
}

static void CkExpNext() {
    if (g_ckPos >= g_ckQueue.size()) {
        // 收尾：写索引
        std::string idx = "{\n \"exported\": true,\n \"platforms\": [\n" + g_ckIndexJson + "\n ]\n}\n";
        CkWriteAll(g_ckOutDir + L"\\_index.json", idx);
        std::string msg = "已导出 " + std::to_string(g_ckOkPlats) + " 个平台的 Cookie（共 " +
                          std::to_string(g_ckTotalCookies) + " 条）→ " + u16to8(g_ckOutDir);
        CkExpReport(g_ckOkPlats > 0, msg);
        g_ckWv12.Reset(); g_ckCm.Reset(); g_ckWvKeep.Reset();
        return;
    }
    auto item = g_ckQueue[g_ckPos++];
    std::string plat = item.first, home = item.second;
    ComPtr<ICoreWebView2CookieManager> cm = g_ckCm;
    ComPtr<CookieHandler> hnd = Make<CookieHandler>([plat, home, cm](ICoreWebView2CookieList* list) {
            std::vector<CkExpCookie> cks;
            if (list) {
                UINT n = 0;
                list->get_Count(&n);
                for (UINT i = 0; i < n; i++) {
                    ComPtr<ICoreWebView2Cookie> ck;
                    if (FAILED(list->GetValueAtIndex(i, &ck)) || !ck) continue;
                    CkExpCookie c{};
                    LPWSTR nm = nullptr, val = nullptr, dom = nullptr, pth = nullptr;
                    ck->get_Name(&nm); ck->get_Value(&val); ck->get_Domain(&dom); ck->get_Path(&pth);
                    c.name = nm ? u16to8(nm) : "";
                    c.value = val ? u16to8(val) : "";
                    c.domain = dom ? u16to8(dom) : "";
                    c.path = pth ? u16to8(pth) : "/";
                    if (nm) CoTaskMemFree(nm);
                    if (val) CoTaskMemFree(val);
                    if (dom) CoTaskMemFree(dom);
                    if (pth) CoTaskMemFree(pth);
                    BOOL sec = FALSE, ho = FALSE, ses = FALSE;
                    ck->get_IsSecure(&sec); ck->get_IsHttpOnly(&ho); ck->get_IsSession(&ses);
                    c.secure = sec != FALSE;
                    c.httpOnly = ho != FALSE;
                    double exp = 0;
                    ck->get_Expires(&exp);
                    long long e = 0;
                    if (!ses && exp > 0) {
                        // WebView2 返回 1601 纪元（与 Chromium 一致）；转成 Unix 秒
                        e = (long long)(exp > 11644473600.0 * 2 ? (exp - 11644473600.0) : exp);
                    }
                    c.expires = e;
                    cks.push_back(c);
                }
            }
            if (!cks.empty()) CkExpWritePlatform(plat, home, cks);
            CkExpNext();
        });
    cm->GetCookies(u8to16(home).c_str(), hnd.Get());
}

static void AccExportCookies(const std::string& dirArg) {
    auto& C = AppCore::inst();
    ICoreWebView2* wv = nullptr;
    for (auto& t : g_tabs) if (t.webview) { wv = t.webview.Get(); break; }
    if (!wv && g_panelWebview) wv = g_panelWebview.Get();
    if (!wv) { CkExpReport(false, "导出失败：当前没有可用的 WebView2 实例（请先打开任意标签或工作台）"); return; }
    ComPtr<ICoreWebView2_12> wv12;
    if (FAILED(wv->QueryInterface(__uuidof(ICoreWebView2_12), (void**)&wv12)) || !wv12) {
        CkExpReport(false, "导出失败：WebView2 版本不支持 CookieManager");
        return;
    }
    ComPtr<ICoreWebView2CookieManager> cm;
    if (FAILED(wv12->get_CookieManager(&cm)) || !cm) { CkExpReport(false, "导出失败：取不到 CookieManager"); return; }

    g_ckOutDir = dirArg.empty() ? (CkDesktopDir() + L"\\cookie") : u8to16(dirArg);
    CreateDirectoryW(CkDesktopDir().c_str(), nullptr);
    CreateDirectoryW(g_ckOutDir.c_str(), nullptr);
    if (::GetFileAttributesW(g_ckOutDir.c_str()) == INVALID_FILE_ATTRIBUTES) {
        CkExpReport(false, "导出失败：无法创建目录 " + u16to8(g_ckOutDir));
        return;
    }
    g_ckQueue.clear(); g_ckPos = 0; g_ckIndexJson.clear(); g_ckOkPlats = 0; g_ckTotalCookies = 0;
    for (auto& a : C.listAccounts()) {
        if (a.platform.empty()) continue;
        std::string home = platformHomeUrl(a.platform);
        if (home.empty()) continue;
        bool dup = false;
        for (auto& q : g_ckQueue) if (q.first == a.platform) { dup = true; break; }
        if (!dup) g_ckQueue.push_back(std::make_pair(a.platform, home));
    }
    if (g_ckQueue.empty()) { CkExpReport(false, "导出失败：账号中心没有可导出的平台"); return; }
    g_ckWvKeep = wv; g_ckWv12 = wv12; g_ckCm = cm;
    CkExpNext();
}

static void DetectLogin(ICoreWebView2* wv, const std::string& platform, const std::string& url) {
    // 导航完成：检测平台登录态 → 有账号则实时更新状态，无账号且已登录则自动加入
    MobileDebug(("account-detect: platform=" + platform + " url=" + url).c_str());
    if (platform.empty() || platform == "generic" || !wv) return;
    std::string home = platformHomeUrl(platform);
    if (home.empty()) home = url;
    ComPtr<ICoreWebView2_12> wv12;
    if (FAILED(wv->QueryInterface(__uuidof(ICoreWebView2_12), (void**)&wv12))) return;
    ComPtr<ICoreWebView2CookieManager> cm;
    if (FAILED(wv12->get_CookieManager(&cm))) return;
    ComPtr<ICoreWebView2> wvKeep = wv;              // 探针回调期间保活
    cm->GetCookies(u8to16(home).c_str(),
        Make<CookieHandler>([platform, wvKeep](ICoreWebView2CookieList* list) {
            bool logged = false;
            double loginExp = 0;   // 登录 Cookie 到期（秒，1970 起）
            if (list) {
                UINT n = 0;
                list->get_Count(&n);
                for (UINT i = 0; i < n && !logged; i++) {
                    ComPtr<ICoreWebView2Cookie> ck;
                    list->GetValueAtIndex(i, &ck);
                    if (!ck) continue;
                    LPWSTR nm = nullptr;
                    ck->get_Name(&nm);
                    std::wstring name = nm ? nm : L"";
                    CoTaskMemFree(nm);
                    if (IsLoginCookie(platform, name)) {
                        logged = true;
                        double e = 0;
                        if (SUCCEEDED(ck->get_Expires(&e))) loginExp = e;
                    }
                }
            }
            auto& C2 = AppCore::inst();
            bool exists = false;
            for (auto& a : C2.listAccounts()) if (a.platform == platform) { exists = true; break; }
            if (!logged) {                       // 没有登录 Cookie：直接判未登录
                if (exists) {
                    for (auto& a : C2.listAccounts())
                        if (a.platform == platform && a.status != "未登录") { C2.setAccountStatusByPlatform(platform, "未登录"); PushState(); }
                }
                return;
            }
            // 有 Cookie：用页面现象复核（Cookie 可能是服务端已失效的残留）
            wvKeep->ExecuteScript(kLoginProbeJs,
                Make<ScriptHandler>([platform, exists, loginExp](HRESULT hr, const std::wstring& j) {
                    double expSec = loginExp;
                    std::string probe = SUCCEEDED(hr) ? u16to8(j) : "-1";
                    MobileDebug(("account-probe: " + platform + " probe=" + probe).c_str());
                    if (probe.find('0') != std::string::npos && probe.find('1') == std::string::npos) probe = "0";
                    std::string want = (probe == "0") ? "登录失效" : "已登录";
                    auto& C2 = AppCore::inst();
                    bool have = false;
                    for (auto& a : C2.listAccounts()) if (a.platform == platform) { have = true; break; }
                    if (!have) {
                        C2.addAccount(platform, "", u16to8(PlatZh(platform)), "");
                        C2.setAccountStatusByPlatform(platform, want);
                        Json st = Json::makeObj();
                        st.set("msg", Json::makeStr("已检测到 " + u16to8(PlatZh(platform)) + " 登录态，已加入账号中心"));
                        SendPanel("browse", st);
                        PushState();
                        return;
                    }
                    if (expSec > 0) {   // 记录 Cookie 到期日与剩余天数（便于 UI 展示）
                        time_t t = (time_t)expSec;
                        struct tm tmv {};
                        localtime_s(&tmv, &t);
                        char buf[32] = {};
                        strftime(buf, sizeof(buf), "%Y-%m-%d", &tmv);
                        int days = (int)((expSec - (double)time(nullptr)) / 86400.0);
                        if (days < 0) days = 0;
                        C2.setAccountCookieInfo(platform, buf, days);
                        PushState();
                    } else {   // 会话级 Cookie（关闭浏览器即失效）
                        C2.setAccountCookieInfo(platform, "会话级", -1);
                    }
                    for (auto& a : C2.listAccounts()) {
                        if (a.platform == platform && a.status != want) {
                            C2.setAccountStatusByPlatform(platform, want);
                            PushState();
                            MobileDebug(("account: " + platform + " -> " + want).c_str());
                            break;
                        }
                    }
                }).Get());
            return;
        }).Get());
}

// 逐个平台用隐形标签打开首页做 Cookie+页面双判据（进入账号中心触发）
static void AccountVerifyNext();
static void AccountVerifyStart() {
    if (!g_acctVerifyQ.empty()) return;                 // 已在巡检中
    for (auto& a : AppCore::inst().listAccounts())
        if (!a.platform.empty() && a.platform != "generic") g_acctVerifyQ.push_back(a.platform);
    if (g_acctVerifyQ.empty()) return;
    Json st = Json::makeObj();
    st.set("msg", Json::makeStr("正在后台巡检 " + std::to_string(g_acctVerifyQ.size()) + " 个平台登录态…"));
    SendPanel("toast", st);
    AccountVerifyNext();
}
static void AccountVerifyNext() {
    if (g_acctVerifyQ.empty()) {
        KillTimer(g_hwnd, ID_ACCT_VERIFY_TIMER);
        Json st = Json::makeObj();
        st.set("msg", Json::makeStr("账号巡检完成：登录状态与 Cookie 有效期已更新"));
        SendPanel("toast", st);
        PushState();
        return;
    }
    std::string plat = g_acctVerifyQ.front();
    g_acctVerifyQ.erase(g_acctVerifyQ.begin());
    std::string home = platformHomeUrl(plat);
    if (home.empty()) { AccountVerifyNext(); return; }
    CreateTab(u8to16(home), plat, 0, true);              // 隐形标签
    g_acctVerifyTabId = g_tabs.empty() ? 0 : g_tabs.back().id;
    SetTimer(g_hwnd, ID_PANEL_WD_TIMER, 6000, nullptr);   // 面板看门狗
    SetTimer(g_hwnd, ID_TRANS_WATCH_TIMER, 1500, nullptr);   // 翻译总开关轮询（URL 变化即翻译）
    SetTimer(g_hwnd, ID_ACCT_VERIFY_TIMER, 5200, nullptr);   // 停留 5.2s：等登录弹层渲染 + 复检
}

// 全量刷新账号登录态（进入账号中心 / 伪装切换后调用）：逐个平台按登录 Cookie 更新 已登录/未登录
static void SyncAccountStates() {
    if (g_tabs.empty()) { MobileDebug("sync: no tabs (fallback panel)"); }
    ICoreWebView2* wv = nullptr;
    for (auto& t : g_tabs) if (t.webview) { wv = t.webview.Get(); break; }
    if (!wv && g_panelWebview) wv = g_panelWebview.Get();   // 控制台模式：面板 webview 同样共享 Cookie 环境
    if (!wv) { MobileDebug("sync: no webview"); return; }
    auto& C = AppCore::inst();
    int nq = 0;
    for (auto& a : C.listAccounts()) {
        if (a.platform.empty()) continue;
        std::string home = platformHomeUrl(a.platform);
        if (home.empty()) continue;
        // 若该平台有打开的标签 → 交给 DetectLogin 做 Cookie+页面双判据（会写 checked_at）
        bool delegated = false;
        for (auto& t : g_tabs) {
            if (t.platform == a.platform && t.webview) {
                DetectLogin(t.webview.Get(), t.platform, u16to8(t.url));
                delegated = true;
                break;
            }
        }
        if (delegated) { nq++; continue; }
        nq++;
        ComPtr<ICoreWebView2_12> w12;
        if (FAILED(wv->QueryInterface(__uuidof(ICoreWebView2_12), (void**)&w12))) return;
        ComPtr<ICoreWebView2CookieManager> cm;
        if (FAILED(w12->get_CookieManager(&cm))) return;
        std::string plat = a.platform;
        cm->GetCookies(u8to16(home).c_str(),
            Make<CookieHandler>([plat, home](ICoreWebView2CookieList* list) {
                bool logged = false;
                UINT total = 0;
                if (list) {
                    list->get_Count(&total);
                    for (UINT i = 0; i < total && !logged; i++) {
                        ComPtr<ICoreWebView2Cookie> ck;
                        list->GetValueAtIndex(i, &ck);
                        if (!ck) continue;
                        LPWSTR nm = nullptr;
                        ck->get_Name(&nm);
                        std::wstring name = nm ? nm : L"";
                        CoTaskMemFree(nm);
                        if (IsLoginCookie(plat, name)) logged = true;
                    }
                }
                MobileDebug(("sync: " + plat + " cookies=" + std::to_string(total) + " logged=" +
                             std::to_string(logged ? 1 : 0) + " home=" + home).c_str());
                auto& C2 = AppCore::inst();
                std::string want = logged ? "已登录" : "未登录";
                for (auto& x : C2.listAccounts()) {
                    if (x.platform == plat) {
                        // 页面已判定"登录失效"时，仅凭 Cookie 仍在不能翻案（服务端会话通常已废）
                        if (logged && x.status == "登录失效") break;
                        if (x.status != want) {
                            C2.setAccountStatusByPlatform(plat, want);
                            MobileDebug(("sync: set " + plat + " -> " + want).c_str());
                            PushState();
                        }
                        break;   // 命中该平台即停（break 必须在 if 内，否则只处理首行）
                    }
                }
            }).Get());
    }
    MobileDebug(("sync: fired n=" + std::to_string(nq)).c_str());
}

// 广告链接/广告文本特征判定（过滤词或广告链接 → 不入信息流）
static bool IsAdLink(const std::string& s);
static void RbOnContent(const std::string& json, bool snap);

// ---------------- 悬停提示窗（自绘，不依赖 Comctl32 tooltip：本机 Comctl32 6.10 INFOTIP 路径崩溃） ----------------
#define ID_TIP_TIMER 3008
#define ID_ACC_TIMER 3012   // 伪装切换后延迟刷新账号登录态
static HWND g_tipWin = nullptr;
static int g_tipRow = -1, g_tipList = 0;       // 当前提示行与列表(6101/6102)
static DWORD g_tipSince = 0;                   // 进入该行的时刻
static HWND g_tipBtn = nullptr;                // 当前悬停的顶部按钮（标签/导航/收藏/开关）
static std::wstring g_tipText;
static LRESULT CALLBACK TipWinProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    if (m == WM_ERASEBKGND) return 1;   // 自绘已整块填充，避免先擦白再画深底的闪白
    if (m == WM_PAINT) {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps);
        RECT rc; GetClientRect(h, &rc);
        // Chrome 风格提示气泡：浅底 + 1px 细边框 + 圆角；暗色主题自动反色
        auto lum = [](COLORREF c) {
            auto f = [](double x) { x /= 255.0; return x <= 0.03928 ? x / 12.92 : pow((x + 0.055) / 1.055, 2.4); };
            return 0.2126 * f((double)(c & 0xFF)) + 0.7152 * f((double)((c >> 8) & 0xFF)) + 0.0722 * f((double)((c >> 16) & 0xFF));
        };
        const bool darkTheme = lum(g_chromeActive) < 0.45;
        COLORREF tipBg = darkTheme ? RGB(60, 64, 67) : RGB(255, 255, 255);
        COLORREF tipFg = darkTheme ? RGB(232, 234, 237) : RGB(32, 33, 36);
        COLORREF tipBd = darkTheme ? RGB(95, 99, 104) : RGB(218, 220, 224);
        HRGN body = CreateRoundRectRgn(0, 0, rc.right + 1, rc.bottom + 1, D(6), D(6));
        HBRUSH bg = CreateSolidBrush(tipBg);
        FillRgn(dc, body, bg);
        DeleteObject(bg);
        DeleteObject(body);
        HPEN pen = CreatePen(PS_SOLID, 1, tipBd);
        HPEN op = (HPEN)SelectObject(dc, pen);
        HBRUSH ob = (HBRUSH)SelectObject(dc, (HBRUSH)GetStockObject(NULL_BRUSH));
        RoundRect(dc, 0, 0, rc.right, rc.bottom, D(6), D(6));
        SelectObject(dc, ob);
        SelectObject(dc, op);
        DeleteObject(pen);
        SetBkMode(dc, TRANSPARENT);
        SetTextColor(dc, tipFg);
        HFONT f = (HFONT)UiFont();
        HFONT of = (HFONT)SelectObject(dc, f);
        RECT tr = { D(8), 0, rc.right - D(8), rc.bottom };
        DrawTextW(dc, g_tipText.c_str(), -1, &tr, DT_LEFT | DT_VCENTER | DT_END_ELLIPSIS | DT_NOPREFIX);
        SelectObject(dc, of);
        EndPaint(h, &ps);
        return 0;
    }
    return DefWindowProcW(h, m, w, l);
}
static void TipEnsureWin() {
    if (g_tipWin) return;
    g_tipWin = CreateWindowExW(WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE, L"STATIC", L"",
                               WS_POPUP, 0, 0, D(10), D(10), g_hwnd, nullptr, nullptr, nullptr);
    // 子类化实现自绘
    SetWindowLongPtrW(g_tipWin, GWLP_WNDPROC, (LONG_PTR)TipWinProc);
}
static void TipShow(const std::wstring& text, POINT pt, int anchorBottom = 0) {
    TipEnsureWin();
    if (!g_tipWin) return;
    static POINT lastPt = { -9999, -9999 };
    static std::wstring lastText;
    if (IsWindowVisible(g_tipWin) && text == lastText && pt.x == lastPt.x && pt.y == lastPt.y) return;
    lastText = text;
    lastPt = pt;
    if (text != g_tipText) {
        g_tipText = text;
        SetWindowTextW(g_tipWin, text.c_str());
    }
    // 尺寸按最长行宽 + 行数高度（支持 \n 两行：标题 + 网址）
    int maxW = 0, lines = 1;
    {
        size_t start = 0;
        while (true) {
            size_t nl = text.find(L'\n', start);
            size_t len = (nl == std::wstring::npos) ? text.size() - start : nl - start;
            int lw = (int)len * 12;
            if (lw > maxW) maxW = lw;
            if (nl == std::wstring::npos) break;
            lines++;
            start = nl + 1;
        }
    }
    int w = 16 + maxW;
    if (w > 560) w = 560;
    int h = lines > 1 ? 42 : 26;
    // 锚定在控件下方（anchorBottom>0 = 宿主控件底边）：
    // 提示框若压在标签本体上，会与标签的 hover 动画互相 Invalidate → 视觉上的「标签闪动」。
    int x = pt.x + 14, y = (anchorBottom > 0) ? (anchorBottom + 4) : (pt.y + 20);
    RECT wr; GetWindowRect(g_hwnd, &wr);
    if (x + w > wr.right - 8) x = wr.right - 8 - w;
    if (x < wr.left + 8) x = wr.left + 8;
    ::MoveWindow(g_tipWin, x, y, D(w), D(h), TRUE);   // x/y 为屏幕物理坐标，w/h 为设计像素
    ShowWindow(g_tipWin, SW_SHOWNOACTIVATE);
    SWPD(g_tipWin, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE);
    InvalidateRect(g_tipWin, nullptr, FALSE);
}
static void TipHide() {
    if (g_tipWin) ShowWindow(g_tipWin, SW_HIDE);
    g_tipRow = -1;
    g_tipList = 0;
    g_tipBtn = nullptr;
    g_tipSince = 0;
}
// 顶部自绘按钮的文字提示内容（标签/导航/收藏/信息流开关）
static std::wstring BtnTipText(int id) {
    if (id >= 3000 && id < 4000) {  // 标签：完整标题 + 网址
        int idx = id - 3000;
        if (idx >= 0 && idx < (int)g_tabs.size()) {
            std::wstring t = g_tabs[idx].title, u = g_tabs[idx].url;
            return u.empty() ? t : (t + L"\n" + u);
        }
    } else if (id >= 4000 && id < 4100) return L"关闭标签";
    else if (id == ID_TAB_WORKBENCH) return L"工作台";
    else if (id == ID_TAB_WB_CLOSE) return L"关闭工作台";
    else if (id == ID_BM_STREAM_EN) return L"启用信息流获取（取消勾选后不再采集信息流信息）";
    else if (id == ID_BTN_STREAM_CLEAR) return L"开始/停止自动刷屏（参数在工作台 · 自动键鼠）";
    else if (id == ID_ALERT_LABEL) return L"打开工作台的「预警信息」栏目";
    else if (id == ID_TAB_NEW) return L"新建标签页";
    else if (id >= ID_BM_BASE && id < ID_BM_MANAGE) {  // 收藏项：名称 + 网址（文件夹仅名称）
        int idx = id - ID_BM_BASE;
        auto all = AppCore::inst().listBookmarks();
        std::vector<Bookmark> bms;
        for (auto& b : all) if (b.parentId == 0) bms.push_back(b);
        if (idx >= 0 && idx < (int)bms.size())
            return bms[idx].isFolder ? (L"📁 " + u8to16(bms[idx].name))
                                     : (u8to16(bms[idx].name) + L"\n" + u8to16(bms[idx].url));
    } else if (id == ID_BM_MORE) return L"更多收藏";
    else if (id == ID_BM_MANAGE) return g_rightShown ? L"收起信息流面板" : L"展开信息流面板";
    else if (id == ID_BTN_WORKBENCH) return L"打开工作台";
    else if (id == ID_BTN_BACK) return L"后退";
    else if (id == ID_BTN_FWD) return L"前进";
    else if (id == ID_BTN_REFRESH) return L"刷新";
    else if (id == ID_BTN_STOP) return L"停止加载";
    else if (id == ID_BTN_ADDBM) return L"添加收藏（Ctrl+D）";
    else if (id == ID_BTN_SAVEPAGE) return L"保存网页";
    else if (id == ID_BTN_REC) return L"自动鼠标 · AI键鼠小助手";
    else if (id == ID_BTN_TRANS) return g_trOn ? L"翻译：已开启 · 点击关闭（右键进入翻译设置）"
                                               : L"一键翻译为中文（本地离线）· 点击开启";
    else if (id == ID_BTN_CAPTURE) return L"网页截图（整页，含屏幕外内容）";
    else if (id == ID_BTN_DOWNLOAD) return L"下载（打开下载界面）";
    return L"";
}

// 悬停轮询（ID_TIP_TIMER 400ms）：命中信息流/预警行或顶部按钮 → 600ms 静止后弹提示
static void TipPoll() {
    POINT pt;
    GetCursorPos(&pt);
    HWND h = WindowFromPoint(pt);
    int listId = 0;
    HWND lv = nullptr;
    if (h == g_streamList) { listId = ID_STREAM_LIST; lv = g_streamList; }
    else if (h == g_alertList) { listId = ID_ALERT_LIST; lv = g_alertList; }
    if (!lv) {
        // 顶部自绘按钮提示（标签/导航/收藏/信息流开关）
        if (h && h != g_hwnd) {
            if (g_tipWin && h == g_tipWin) return;        // 鼠标已落在提示框上：保持显示，别隐藏
            std::wstring txt = BtnTipText(GetDlgCtrlID(h));
            if (!txt.empty()) {
                RECT br = {};
                GetWindowRect(h, &br);                    // 提示框锚到按钮下沿
                if (h == g_tipBtn) {
                    if (g_tipSince && GetTickCount() - g_tipSince >= 600 && !IsWindowVisible(g_tipWin))
                        TipShow(txt, pt, br.bottom);
                } else {
                    TipHide();
                    g_tipBtn = h;
                    g_tipSince = GetTickCount();
                }
                return;
            }
        }
        TipHide();
        return;
    }
    POINT lp = pt;
    ScreenToClient(lv, &lp);
    LVHITTESTINFO ht = {};
    ht.pt = lp;
    int row = (int)SendMessageW(lv, LVM_HITTEST, 0, (LPARAM)&ht);
    if (row < 0 || !(ht.flags & LVHT_ONITEM)) { TipHide(); return; }
    if (row == g_tipRow && listId == g_tipList) {
        if (g_tipSince && GetTickCount() - g_tipSince >= 600 && !IsWindowVisible(g_tipWin)) {
            std::wstring txt = L"该条无链接（正文段落）";
            if (listId == ID_STREAM_LIST) {
                auto& C = AppCore::inst();
                if (row < (int)C.streamBuf.size() && !C.streamBuf[row].url.empty())
                    txt = L"网址：" + u8to16(C.streamBuf[row].url);
            } else {
                auto alerts = AppCore::inst().listAlerts();
                if (row < (int)alerts.size() && !alerts[row].url.empty())
                    txt = L"网址：" + u8to16(alerts[row].url);
            }
            TipShow(txt, pt);
        }
    } else {
        TipHide();  // 先隐藏旧提示（TipHide 重置行状态）
        g_tipRow = row;
        g_tipList = listId;
        g_tipSince = GetTickCount();
    }
}

// 清空列表后：让所有网页标签重置页内去重状态并重抓当前内容
// （否则 JS 的 seen 集合会挡住「已经发过」的视频，用户看到的就是「清空后再也采集不到」）
static void ResetContentWatchAllTabs() {
    for (auto& t : g_tabs) {
        if (!t.webview) continue;
        t.webview->ExecuteScript(L"try{window.__mebReset&&window.__mebReset()}catch(e){}", nullptr);
    }
    MobileDebug("content-watch reset (all tabs)");
}

// 采集后刷新右侧实时流 ListView
// 采集到新内容 → 通知右栏「实时信息」刷新（1s 节流；节流窗口内挂一次性定时器补刷）
static void NotifyStreamUpdate() {
    if (!g_hwnd) return;
    static DWORD s_last = 0;
    DWORD now = GetTickCount();
    if (now - s_last >= 1000) { s_last = now; PostMessageW(g_hwnd, WM_APP_STREAM_UPDATE, 0, 0); }
    else SetTimer(g_hwnd, ID_STREAM_DEFER_TIMER, 400, nullptr);
}

static void RefreshStreamList() {
    if (!g_streamList) return;
    SendMessageW(g_streamList, LVM_DELETEALLITEMS, 0, 0);
    auto& C = AppCore::inst();
    // 单一事实来源：每次刷新都从库里取最新 80 条同步到 streamBuf。
    // （以前只显示内存 streamBuf，一旦被「清空列表」清掉、或记录是「追加正文」而非新建，
    //   右栏就一直空着 —— 现象：工作台有记录、右栏实时信息却没有。）
    {
        int total = 0;
        auto rows = C.listPostsPaged(1, 80, total, "");
        if ((int)rows.size() > 0 || C.streamBuf.empty()) C.streamBuf = rows;
    }
    int n = 0;
    for (auto& p : C.streamBuf) {
        if (n >= 80) break;
        LVITEMW it = {};
        it.mask = LVIF_TEXT;
        it.iItem = n;
        std::wstring pl = PlatZh(p.platform);
        std::wstring ti = u8to16(p.title), ur = u8to16(p.url);
        it.pszText = (LPWSTR)pl.c_str();
        it.iSubItem = 0;
        SendMessageW(g_streamList, LVM_INSERTITEMW, 0, (LPARAM)&it);
        it.pszText = (LPWSTR)ti.c_str();
        it.iSubItem = 1;
        SendMessageW(g_streamList, LVM_SETITEMTEXTW, n, (LPARAM)&it);
        it.pszText = (LPWSTR)ur.c_str();
        it.iSubItem = 2;
        SendMessageW(g_streamList, LVM_SETITEMTEXTW, n, (LPARAM)&it);
        n++;
    }
}

// 右键“加入过滤词库”（网址或标题 → keywords type=filter）// ==================== 脚本试运行（在当前标签用 CDP 回放动作） ====================
#define ID_MDPLAY_TIMER 8113
static std::vector<Json> g_mdSteps;
static int   g_mdIdx = -1;
static DWORD g_mdNextAt = 0;
static bool  g_mdPlaying = false;
static std::vector<std::pair<int, int>> g_mdLoop;   // 循环栈：{回到的步索引, 剩余次数}
static int   g_mdSkip = 0;                          // 条件不满足时要跳过的后续步数

static void MdPlayStop(const char* why) {
    if (g_mdPlaying) KillTimer(g_hwnd, ID_MDPLAY_TIMER);
    g_mdPlaying = false;
    g_mdIdx = -1;
    g_mdSkip = 0;
    g_mdLoop.clear();
    g_mdSteps.clear();
    MobileDebug((std::string("mdplay: stop (") + why + ")").c_str());
    Json o = Json::makeObj();
    o.set("on", Json::makeBool(false));
    o.set("why", Json::makeStr(why));
    SendPanel("md_play", o);
}

// 常用按键 → CDP 的 key/code/vk
static void MdKeyParams(const std::string& k0, std::wstring& key, std::wstring& code, int& vk) {
    std::string k = k0;
    for (auto& c : k) c = (char)tolower((unsigned char)c);
    if (k == "enter" || k == "return") { key = L"Enter"; code = L"Enter"; vk = 13; return; }
    if (k == "tab") { key = L"Tab"; code = L"Tab"; vk = 9; return; }
    if (k == "esc" || k == "escape") { key = L"Escape"; code = L"Escape"; vk = 27; return; }
    if (k == "space" || k == " ") { key = L" "; code = L"Space"; vk = 32; return; }
    if (k == "backspace") { key = L"Backspace"; code = L"Backspace"; vk = 8; return; }
    if (k == "delete" || k == "del") { key = L"Delete"; code = L"Delete"; vk = 46; return; }
    if (k == "up") { key = L"ArrowUp"; code = L"ArrowUp"; vk = 38; return; }
    if (k == "down") { key = L"ArrowDown"; code = L"ArrowDown"; vk = 40; return; }
    if (k == "left") { key = L"ArrowLeft"; code = L"ArrowLeft"; vk = 37; return; }
    if (k == "right") { key = L"ArrowRight"; code = L"ArrowRight"; vk = 39; return; }
    if (k == "home") { key = L"Home"; code = L"Home"; vk = 36; return; }
    if (k == "end") { key = L"End"; code = L"End"; vk = 35; return; }
    if (k == "pageup") { key = L"PageUp"; code = L"PageUp"; vk = 33; return; }
    if (k == "pagedown") { key = L"PageDown"; code = L"PageDown"; vk = 34; return; }
    if (k.size() == 1) {
        wchar_t ch = (wchar_t)k[0];
        key = std::wstring(1, ch);
        if (ch >= 'a' && ch <= 'z') { code = L"Key"; code += (wchar_t)toupper(ch); vk = toupper(ch); return; }
        if (ch >= '0' && ch <= '9') { code = L"Digit"; code += ch; vk = ch; return; }
        code = L"";
        vk = (int)ch;
        return;
    }
    key = u8to16(k0); code = L""; vk = 0;
}

// 区域截图比对：首次运行把当前画面存成基准图（macros/_ref/），之后逐像素比对，
// 差异比例 > tol 视为「不匹配」。key 由调用方给（含脚本名 + 步序号 + 区域）。
static std::wstring MdMacroDir();
static bool MdPixCmp(const std::string& key, int x, int y, int w, int h, double tol, bool& firstRun) {
    firstRun = false;
    if (w <= 0 || h <= 0 || w > 4000 || h > 4000) return false;
    HDC sdc = GetDC(nullptr);
    if (!sdc) return false;
    HDC mdc = CreateCompatibleDC(sdc);
    HBITMAP bmp = CreateCompatibleBitmap(sdc, w, h);
    if (!bmp) { DeleteDC(mdc); ReleaseDC(nullptr, sdc); return false; }
    HGDIOBJ old = SelectObject(mdc, bmp);
    BitBlt(mdc, 0, 0, w, h, sdc, x, y, SRCCOPY | CAPTUREBLT);
    std::vector<unsigned char> px((size_t)w * h * 4);
    BITMAPINFO bi = {};
    bi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bi.bmiHeader.biWidth = w;
    bi.bmiHeader.biHeight = -h;                 // 自上而下
    bi.bmiHeader.biPlanes = 1;
    bi.bmiHeader.biBitCount = 32;
    bi.bmiHeader.biCompression = BI_RGB;
    GetDIBits(mdc, bmp, 0, h, px.data(), &bi, DIB_RGB_COLORS);
    SelectObject(mdc, old);
    DeleteObject(bmp);
    DeleteDC(mdc);
    ReleaseDC(nullptr, sdc);

    std::wstring dir = MdMacroDir() + L"_ref\\";
    CreateDirectoryW(MdMacroDir().c_str(), nullptr);
    CreateDirectoryW(dir.c_str(), nullptr);
    std::wstring file = dir + u8to16(key) + L".raw";
    FILE* f = _wfopen(file.c_str(), L"rb");
    if (!f) {                                   // 没有基准 → 存一张，按匹配处理
        firstRun = true;
        if (FILE* o = _wfopen(file.c_str(), L"wb")) {
            int hdr[2] = { w, h };
            fwrite(hdr, sizeof(int), 2, o);
            fwrite(px.data(), 1, px.size(), o);
            fclose(o);
        }
        MobileDebug(("pixcmp: 已保存基准图 " + key).c_str());
        return true;
    }
    int hdr[2] = { 0, 0 };
    if (fread(hdr, sizeof(int), 2, f) != 2 || hdr[0] != w || hdr[1] != h) {
        fclose(f);
        return false;                           // 尺寸变了 → 视为不匹配
    }
    std::vector<unsigned char> ref(px.size());
    size_t got = fread(ref.data(), 1, ref.size(), f);
    fclose(f);
    if (got != ref.size()) return false;
    size_t diff = 0, total = (size_t)w * h;
    for (size_t i = 0; i < total; i++) {
        const unsigned char* a = &px[i * 4];
        const unsigned char* b = &ref[i * 4];
        int d = abs((int)a[0] - (int)b[0]) + abs((int)a[1] - (int)b[1]) + abs((int)a[2] - (int)b[2]);
        if (d > 72) diff++;                     // 三通道合计差 >72 记一个不同像素（抗渲染噪声）
    }
    double ratio = total ? (double)diff / (double)total : 1.0;
    bool same = ratio <= (tol <= 0 ? 0.02 : tol);
    MobileDebug(("pixcmp: ratio=" + std::to_string(ratio).substr(0, 6) + " tol=" +
                 std::to_string(tol).substr(0, 5) + (same ? " 匹配" : " 不匹配")).c_str());
    return same;
}

static void MdDispatchStep(const Json& st) {
    BrowserTab* t = ActiveTab();
    if (!t || !t->webview) return;
    std::string type = st.get("type") ? st.get("type")->str : "";
    auto num = [&](const char* k) -> int {
        const Json* v = st.get(k);
        if (!v) return 0;
        return v->type == Json::NUM ? (int)v->num : atoi(v->str.c_str());
    };
    auto str = [&](const char* k) -> std::string {
        const Json* v = st.get(k);
        return v ? v->str : "";
    };
    if (type == "repeat_begin") {                       // 循环 N 次开始
        int cnt = num("count");
        if (cnt > 1000) cnt = 1000;
        if (cnt <= 0) {                                 // 0 次 → 跳到配对的 repeat_end
            int depth = 0;
            for (int i = g_mdIdx + 1; i < (int)g_mdSteps.size(); i++) {
                const Json* t2 = g_mdSteps[i].get("type");
                std::string tt = t2 ? t2->str : "";
                if (tt == "repeat_begin") depth++;
                else if (tt == "repeat_end") { if (depth == 0) { g_mdIdx = i - 1; break; } depth--; }
            }
        } else if (cnt > 1) {
            g_mdLoop.push_back({ g_mdIdx + 1, cnt - 1 });
            MobileDebug(("mdplay: loop begin count=" + std::to_string(cnt)).c_str());
        }
        return;
    }
    if (type == "repeat_end") {                         // 循环 N 次结束
        if (!g_mdLoop.empty()) {
            auto& lp = g_mdLoop.back();
            if (lp.second > 0) { lp.second--; g_mdIdx = lp.first - 1; }
            else g_mdLoop.pop_back();
        }
        return;
    }
    if (type == "cond") {                               // 条件判断：JS 为假 → 跳过后续 N 步
        std::string js = str("js");
        int skip = num("skip");
        if (skip < 0) skip = 0;
        if (skip > 200) skip = 200;
        if (js.empty()) return;
        if (!t || !t->webview) return;
        t->webview->ExecuteScript(u8to16(js).c_str(),
            Make<ScriptHandler>([skip](HRESULT, const std::wstring& res) {
                std::string v = u16to8(res);
                while (!v.empty() && (v.back() == '\r' || v.back() == '\n')) v.pop_back();
                bool truthy = !(v == "false" || v == "0" || v == "null" || v == "undefined" ||
                                v == "\"\"" || v.empty());
                MobileDebug(("mdplay: cond => " + (truthy ? std::string("成立") : std::string("不成立，跳过 " + std::to_string(skip) + " 步"))).c_str());
                if (!truthy) g_mdSkip = skip;
            }).Get());
        return;
    }
    if (type == "pixcmp") {                             // 区域截图比对：不一致 → 跳过后续 N 步
        int w = num("w"), h = num("h"), skip = num("skip");
        double tol = 0.02;
        if (const Json* tv = st.get("tol")) tol = (tv->type == Json::NUM) ? tv->num / 100.0 : atof(tv->str.c_str()) / 100.0;
        std::string key = std::string("r") + std::to_string(num("x")) + "_" + std::to_string(num("y")) +
                          "_" + std::to_string(w) + "x" + std::to_string(h);
        bool first = false;
        bool same = MdPixCmp(key, num("x"), num("y"), w, h, tol, first);
        if (!same) {
            if (skip < 0) skip = 0;
            if (skip > 200) skip = 200;
            g_mdSkip = skip;
        }
        return;
    }
    if (type == "goto") {
        std::string u = str("text");
        if (u.rfind("http", 0) != 0) return;                 // 只允许 http(s)，防注入
        t->webview->Navigate(u8to16(u).c_str());
        return;
    }
    if (type == "move") {
        std::string p = "{\"type\":\"mouseMoved\",\"x\":" + std::to_string(num("x")) +
                        ",\"y\":" + std::to_string(num("y")) + "}";
        RunCdp(t->webview.Get(), L"Input.dispatchMouseEvent", u8to16(p), [](HRESULT, const std::wstring&) {});
        return;
    }
    if (type == "click" || type == "dblclick" || type == "rclick") {
        const wchar_t* btn = (type == "rclick") ? L"right" : L"left";
        int clicks = (type == "dblclick") ? 2 : 1;
        int x = num("x"), y = num("y");
        for (int i = 1; i <= clicks; i++) {
            wchar_t down[256], up[256];
            _snwprintf_s(down, _TRUNCATE,
                         L"{\"type\":\"mousePressed\",\"x\":%d,\"y\":%d,\"button\":\"%s\",\"clickCount\":%d}",
                         x, y, btn, i);
            _snwprintf_s(up, _TRUNCATE,
                         L"{\"type\":\"mouseReleased\",\"x\":%d,\"y\":%d,\"button\":\"%s\",\"clickCount\":%d}",
                         x, y, btn, i);
            RunCdp(t->webview.Get(), L"Input.dispatchMouseEvent", down, [](HRESULT, const std::wstring&) {});
            RunCdp(t->webview.Get(), L"Input.dispatchMouseEvent", up, [](HRESULT, const std::wstring&) {});
        }
        return;
    }
    if (type == "scroll") {
        wchar_t p[256];
        _snwprintf_s(p, _TRUNCATE,
                     L"{\"type\":\"mouseWheel\",\"x\":400,\"y\":300,\"deltaX\":%d,\"deltaY\":%d}",
                     num("dx"), num("dy"));
        RunCdp(t->webview.Get(), L"Input.dispatchMouseEvent", p,
               [](HRESULT hr, const std::wstring& r) {
                   if (FAILED(hr))                                     // 只在失败时记日志，避免刷屏
                       MobileDebug(("mdplay: wheel FAIL hr=" + std::to_string((int)hr) + " " +
                                    u16to8(r).substr(0, 120)).c_str());
               });
        return;
    }
    if (type == "key") {
        std::wstring k, code; int vk = 0;
        MdKeyParams(str("key"), k, code, vk);
        if (k.empty()) return;
        std::wstring p = L"{\"type\":\"rawKeyDown\",\"key\":\"" + k + L"\",\"windowsVirtualKeyCode\":" +
                         std::to_wstring(vk) + L"}";
        RunCdp(t->webview.Get(), L"Input.dispatchKeyEvent", p, [](HRESULT, const std::wstring&) {});
        std::wstring p2 = L"{\"type\":\"keyUp\",\"key\":\"" + k + L"\",\"windowsVirtualKeyCode\":" +
                          std::to_wstring(vk) + L"}";
        RunCdp(t->webview.Get(), L"Input.dispatchKeyEvent", p2, [](HRESULT, const std::wstring&) {});
        return;
    }
    if (type == "text") {
        std::string txt = str("text");
        if (txt.empty()) return;
        std::string p = "{\"text\":" + Json::makeStr(txt).dump() + "}";
        RunCdp(t->webview.Get(), L"Input.insertText", u8to16(p), [](HRESULT, const std::wstring&) {});
        return;
    }
    // wait / 未知类型：只吃延时，不做动作
}

// 面板看门狗：控制台模式下 ping 面板，超时/失败则重载或重建
// 面板存活探测：能跑 JS 就只补心跳（绝不重载 —— 重载会把用户正在看的栏目顶回首页），
// 真跑不动才 PanelHeal 重建/重载。
static void PanelProbeOrHeal(const char* why) {
    if (!g_panelWebview) { PanelHeal(why); return; }
    g_panelWebview->ExecuteScript(L"1+1", Make<ScriptHandler>([](HRESULT hr, const std::wstring&) {
        if (SUCCEEDED(hr)) {
            g_panelPongAt = GetTickCount();      // 面板活着 → 补心跳，不重载
            g_panelFail = 0;
        } else if (++g_panelFail >= 2) {
            g_panelFail = 0;
            PanelHeal("watchdog: js probe failed twice");
        }
    }).Get());
}

static void PanelWatchdogTick() {
    if (!g_consoleMode) return;
    // C3 空闲零成本：窗口最小化/不可见时不发心跳、不探活（可见时下一拍自然恢复）
    if (IsIconic(g_hwnd) || !IsWindowVisible(g_hwnd)) return;
    if (!g_panelWebview) {
        if (g_panelInited) g_panelInited = false;
        PanelHeal("watchdog: no webview");
        return;
    }
    // 60s 无 pong 才探测（原来 20s 直接重载 → 面板每 20s 被顶回平台首页）
    if (g_panelPongAt && (GetTickCount() - g_panelPongAt) > 60000) {
        PanelProbeOrHeal("watchdog: no pong 60s");
        return;
    }
    SendPanel("ping", Json::makeObj());          // 面板收到回 pong（能回就刷新心跳）
}

static void MdPlayTick() {
    if (!g_mdPlaying) { KillTimer(g_hwnd, ID_MDPLAY_TIMER); return; }
    DWORD now = GetTickCount();
    if ((long)(now - g_mdNextAt) < 0) return;
    while (g_mdSkip > 0 && g_mdIdx < (int)g_mdSteps.size()) {   // 条件/比对不满足 → 行内跳过
        g_mdSkip--;
        MobileDebug(("mdplay: skip #" + std::to_string(g_mdIdx + 1)).c_str());
        g_mdIdx++;
    }
    if (g_mdIdx >= (int)g_mdSteps.size()) { MdPlayStop("done"); return; }
    const Json& st = g_mdSteps[g_mdIdx];
    MdDispatchStep(st);
    MobileDebug(("mdplay: step #" + std::to_string(g_mdIdx + 1) + "/" +
                 std::to_string((int)g_mdSteps.size()) + " " +
                 (st.get("type") ? st.get("type")->str : "?")).c_str());
    Json o = Json::makeObj();
    o.set("on", Json::makeBool(true));
    o.set("idx", Json::makeNum(g_mdIdx + 1));
    o.set("total", Json::makeNum((long long)g_mdSteps.size()));
    SendPanel("md_play", o);
    g_mdIdx++;
    if (g_mdIdx >= (int)g_mdSteps.size()) { g_mdNextAt = now + 60; return; }
    const Json& nx = g_mdSteps[g_mdIdx];
    double tsec = 0;
    if (const Json* v = nx.get("time")) tsec = (v->type == Json::NUM) ? v->num : atof(v->str.c_str());
    if (tsec < 0) tsec = 0;
    if (tsec > 600) tsec = 600;                     // 单步延时上限 10 分钟，防呆
    g_mdNextAt = now + (DWORD)(tsec * 1000.0);
}

static void MdPlayStart(const std::string& content) {
    MdPlayStop("restart");
    Json arr = Json::parse(content);
    if (arr.type != Json::ARR) { SendPanel("md_result", Json::makeStr("失败：脚本不是步骤数组")); return; }
    g_mdSteps = arr.arr;
    if (g_mdSteps.size() > 500) g_mdSteps.resize(500);
    if (g_mdSteps.empty()) { SendPanel("md_result", Json::makeStr("失败：脚本没有步骤")); return; }
    g_mdIdx = 0;
    g_mdSkip = 0;
    g_mdLoop.clear();
    g_mdPlaying = true;
    double t0 = 0;
    if (const Json* v = g_mdSteps[0].get("time")) t0 = (v->type == Json::NUM) ? v->num : atof(v->str.c_str());
    if (t0 < 0) t0 = 0; if (t0 > 600) t0 = 600;
    g_mdNextAt = GetTickCount() + (DWORD)(t0 * 1000.0);
    SetTimer(g_hwnd, ID_MDPLAY_TIMER, 60, nullptr);
    MobileDebug(("mdplay: start steps=" + std::to_string((int)g_mdSteps.size())).c_str());
}

// ==================== 自动刷屏（自动键鼠）引擎 ====================
static void AutoScrollPushState(bool force = false);
static void RunCdp(ICoreWebView2* wv, const std::wstring& method, const std::wstring& params,
                   std::function<void(HRESULT, const std::wstring&)> cb);   // 定义在后部
static void AutoScrollScheduleNext();

// “像人”的一次滚动：距离抖动 → 先滚窗口，没动就找最外层可滚动容器，再兜底合成 wheel 事件
static std::wstring AutoScrollJs() {
    static const wchar_t* kAsJs = LR"AS((function(){try{
  var step = %d * (0.85 + Math.random()*0.30);
  var moved = false;
  try {
    var d = document.scrollingElement || document.documentElement;
    var before = d.scrollTop;
    window.scrollBy(0, step);
    if (d.scrollTop > before + 2) moved = true;
  } catch(e) {}
  if (!moved) {
    try {
      var all = document.querySelectorAll('div,main,section,article,ul');
      var best = null, bestH = 0;
      for (var i = 0; i < all.length; i++) {
        var e = all[i], r = e.getBoundingClientRect();
        if (r.width < 200 || r.height < 200) continue;
        var oy = getComputedStyle(e).overflowY;
        if (oy !== 'auto' && oy !== 'scroll' && oy !== 'overlay') continue;
        if (e.scrollHeight <= e.clientHeight + 150) continue;
        if (e.scrollHeight - e.clientHeight - e.scrollTop <= 80) continue;
        if (e.clientHeight > bestH) { best = e; bestH = e.clientHeight; }
      }
      if (best) {
        var b0 = best.scrollTop;
        best.scrollTop = b0 + step;
        if (best.scrollTop > b0 + 2) moved = true;
      }
    } catch(e) {}
  }
  if (!moved) {
    try { document.dispatchEvent(new WheelEvent('wheel', {deltaY: step, bubbles: true, cancelable: true})); moved = true; } catch(e) {}
  }
  try {
    var dd = document.scrollingElement || document.documentElement;
    window.__asLast = {step: Math.round(step), moved: moved, y: Math.round(dd.scrollTop || 0)};
  } catch(e) {}
  return moved ? Math.round(step) : -1;
} catch(e) { return -2; }})())AS";
    wchar_t buf[2600];
    _snwprintf_s(buf, _TRUNCATE, kAsJs, g_asStep);
    return buf;
}

// 排下次到期：基准间隔 ± 抖动，并按概率插入“阅读停顿”（1.6~2.6 倍）
static void AutoScrollScheduleNext() {
    double j = g_asJitter;
    if (j < 0) j = 0;
    if (j > 0.9) j = 0.9;
    double r = (double)rand() / (double)RAND_MAX;
    double factor = 1.0 + (r * 2.0 - 1.0) * j;
    if (factor < 0.2) factor = 0.2;
    if (((double)rand() / RAND_MAX) < g_asPausePct) factor *= (1.6 + ((double)rand() / RAND_MAX));
    double iv = g_asInterval * factor;
    if (iv < 0.8) iv = 0.8;
    if (iv > 600) iv = 600;
    g_asNextDue = GetTickCount() + (DWORD)(iv * 1000.0);
}

static void AutoScrollStop(const char* reason) {
    if (!g_asRun) return;
    g_asRun = false;
    KillTimer(g_hwnd, ID_AUTOSCROLL_TIMER);
    MobileDebug((std::string("autoscroll: stop (") + (reason ? reason : "") + ") scrolls=" +
                 std::to_string(g_asScrolls) + " elapsed=" +
                 std::to_string((GetTickCount() - g_asStartTick) / 1000) + "s").c_str());
    AutoScrollPushState(true);
    ToastMsg("已停止刷屏");
    if (HWND b = GetDlgItem(g_hwnd, ID_BTN_STREAM_CLEAR)) { SetWindowTextW(b, L"开始刷屏"); SetLayout(); }
}

static void AutoScrollStart() {
    if (g_asRun) return;
    // 工作台（面板全屏）模式下网页层是隐藏的：先切回浏览模式，否则用户看不见滚动，
    // 会误判「开了但没在刷」。
    if (g_consoleMode) { SetConsoleMode(false); RefreshTabBar(); Sleep(120); }
    BrowserTab* t = ActiveTab();
    if (!t || t->hidden || !t->webview) {
        t = nullptr;
        for (auto& tt : g_tabs) if (!tt.hidden && tt.webview) { t = &tt; break; }
    }
    if (!t || !t->webview) { ToastMsg("请先在标签页打开要刷的网站（抖音/快手/B站/小红书等）"); return; }
    g_asTabId = t->id;
    g_asScrolls = 0;
    g_asStartTick = GetTickCount();
    g_asLastErr.clear();
    g_asPosProbe = -1;
    g_asStuck = 0;
    g_asRun = true;
    AutoScrollScheduleNext();
    SetTimer(g_hwnd, ID_AUTOSCROLL_TIMER, 500, nullptr);
    MobileDebug((std::string("autoscroll: start interval=") + std::to_string(g_asInterval) +
                 " jitter=" + std::to_string(g_asJitter) + " step=" + std::to_string(g_asStep) +
                 " durmin=" + std::to_string(g_asDurMin)).c_str());
    AutoScrollPushState(true);
    ToastMsg("开始刷屏（可在工作台 · 自动键鼠 里调整参数）");
    if (HWND b = GetDlgItem(g_hwnd, ID_BTN_STREAM_CLEAR)) { SetWindowTextW(b, L"停止刷屏"); SetLayout(); }
}

static void AutoScrollTick() {
    if (!g_asRun) { KillTimer(g_hwnd, ID_AUTOSCROLL_TIMER); return; }
    // 目标标签若被休眠（历史版本或其它路径触发），先唤醒再滚动，否则 CDP 输入全部失败
    for (auto& tt : g_tabs) {
        if (tt.id != g_asTabId || !tt.webview || !tt.suspended) continue;
        ComPtr<ICoreWebView2_3> wv3;
        if (SUCCEEDED(tt.webview->QueryInterface(IID_PPV_ARGS(&wv3))) && SUCCEEDED(wv3->Resume())) {
            tt.suspended = false;
            g_asPosProbe = -1;
            g_asStuck = 0;
            MobileDebug(("autoscroll: resume-suspended tab=" + std::to_string(tt.id)).c_str());
        }
        break;
    }
    DWORD now = GetTickCount();
    if (g_asDurMin > 0 && (now - g_asStartTick) >= (DWORD)g_asDurMin * 60000u) {
        AutoScrollStop("duration");
        return;
    }
    // 始终跟随「当前可见标签」：用户切到别的页面（另一个平台/另一个视频流）就刷那个
    if (BrowserTab* a = ActiveTab(); a && !a->hidden && a->webview && a->id != g_asTabId) {
        g_asTabId = a->id;
        MobileDebug(("autoscroll: retarget -> tab " + std::to_string(a->id)).c_str());
    }
    BrowserTab* t = nullptr;
    for (auto& tt : g_tabs) if (tt.id == g_asTabId) { t = &tt; break; }
    if (!t || !t->webview || t->hidden) {
        // 绑定的标签没了 → 退回到任一可见标签继续，没有才停
        t = nullptr;
        for (auto& tt : g_tabs) if (!tt.hidden && tt.webview) { t = &tt; break; }
        if (!t) { AutoScrollStop("tab gone"); return; }
        g_asTabId = t->id;
    }
    if ((long)(now - g_asNextDue) < 0) return;
    g_asScrolls++;
    const int seq = g_asScrolls;
    // ① 真滚轮：CDP 合成 mouseWheel（浏览器自己决定滚哪个容器，等价人手滚轮，后台也生效）
    {
        wchar_t p[256];
        _snwprintf_s(p, _TRUNCATE,
                     L"{\"type\":\"mouseWheel\",\"x\":320,\"y\":300,\"deltaX\":0,\"deltaY\":%d}",
                     g_asStep);
        RunCdp(t->webview.Get(), L"Input.dispatchMouseEvent", p,
               [seq](HRESULT hr, const std::wstring&) {
                   if (FAILED(hr)) {                      // CDP 输入失败：按卡住处理，交给 JS 兜底
                       g_asStuck += 2;
                       if (seq % 20 == 1 || g_asStuck <= 2)
                           MobileDebug(("autoscroll: wheel-fail #" + std::to_string(seq) +
                                        " hr=" + std::to_string((int)hr)).c_str());
                   } else if (seq == 1 || seq % 20 == 0) {
                       MobileDebug(("autoscroll: wheel #" + std::to_string(seq) + " ok").c_str());
                   }
               });
    }
    // ② 自愈探测：连续两拍没位移 → 用 JS 找可滚容器兜底（部分站点不吃合成滚轮）
    t->webview->ExecuteScript(
        L"(function(){try{var m=0;var d=document.scrollingElement||document.documentElement;"
        L"if(d&&d.scrollTop>m)m=d.scrollTop;"
        L"var all=document.querySelectorAll('div,main,section,article');"
        L"for(var i=0;i<all.length;i++){var e=all[i],r=e.getBoundingClientRect();"
        L"if(r.width<200||r.height<200)continue;var oy=getComputedStyle(e).overflowY;"
        L"if((oy==='auto'||oy==='scroll'||oy==='overlay')&&e.scrollHeight>e.clientHeight+150&&e.scrollTop>m)m=e.scrollTop;}"
        L"return Math.round(m);}catch(e){return -1;}})()",
        Make<ScriptHandler>([seq](HRESULT hr, const std::wstring& jr) {
            int pos = atoi(u16to8(jr).c_str());
            if (pos < 0) return;
            if (g_asPosProbe == pos) {
                g_asStuck++;
                if (g_asStuck >= 2) {
                    for (auto& tt : g_tabs) if (tt.id == g_asTabId && tt.webview) {
                        tt.webview->ExecuteScript(AutoScrollJs().c_str(), nullptr);
                        MobileDebug("autoscroll: js-fallback scroll");
                        break;
                    }
                    g_asStuck = 0;
                }
            } else {
                g_asStuck = 0;
            }
            g_asPosProbe = pos;
            if (seq == 1 || seq % 20 == 0)
                MobileDebug(("autoscroll: pos=" + std::to_string(pos) +
                             " stuck=" + std::to_string(g_asStuck)).c_str());
        }).Get());
    AutoScrollScheduleNext();
    AutoScrollPushState();
}

static void AutoScrollPushState(bool force) {
    DWORD now = GetTickCount();
    if (!force && now - g_asLastPush < 900) return;
    g_asLastPush = now;
    Json o = Json::makeObj();
    o.set("on", Json::makeBool(g_asRun));
    o.set("interval", Json::makeNum(g_asInterval));
    o.set("jitter", Json::makeNum(g_asJitter));
    o.set("step", Json::makeNum(g_asStep));
    o.set("dur", Json::makeNum(g_asDurMin));
    o.set("scrolls", Json::makeNum(g_asScrolls));
    o.set("elapsed", Json::makeNum(g_asRun ? (int)((now - g_asStartTick) / 1000) : 0));
    o.set("err", Json::makeStr(u16to8(g_asLastErr)));
    std::wstring tt = L"";
    for (auto& t : g_tabs) if (t.id == g_asTabId) { tt = t.title.empty() ? t.url : t.title; break; }
    o.set("tab", Json::makeStr(u16to8(tt)));
    SendPanel("autoscroll", o);
}

static void LoadAutoScrollFromIni() {
    std::string v;
    if (!(v = IniGetLine("as_interval")).empty()) { double d = atof(v.c_str()); if (d >= 0.5) g_asInterval = d; }
    if (!(v = IniGetLine("as_jitter")).empty())   { double d = atof(v.c_str()); if (d >= 0 && d <= 0.9) g_asJitter = d; }
    if (!(v = IniGetLine("as_step")).empty())     { int n = atoi(v.c_str()); if (n >= 100 && n <= 4000) g_asStep = n; }
    if (!(v = IniGetLine("as_dur")).empty())      { int n = atoi(v.c_str()); if (n >= 0 && n <= 1440) g_asDurMin = n; }
}
static void SaveAutoScrollToIni() {
    IniSetLine("as_interval", std::to_string(g_asInterval));
    IniSetLine("as_jitter", std::to_string(g_asJitter));
    IniSetLine("as_step", std::to_string(g_asStep));
    IniSetLine("as_dur", std::to_string(g_asDurMin));
}

// ==================== MouseDash 脚本（macros/*.json）管理 ====================
static std::wstring MdMacroDir() {
    wchar_t exe[MAX_PATH] = {};
    GetModuleFileNameW(nullptr, exe, MAX_PATH);
    std::wstring dir(exe);
    size_t sl = dir.find_last_of(L"\\/");
    dir = (sl != std::wstring::npos) ? dir.substr(0, sl + 1) : L"";
    return dir + L"tools\\MouseDash\\macros\\";
}
static bool MdSafeName(const std::string& in, std::wstring& out, std::string& err) {
    std::string n = in;
    while (!n.empty() && (n.back() == ' ' || n.back() == '\t')) n.pop_back();
    while (!n.empty() && (n.front() == ' ' || n.front() == '\t')) n.erase(n.begin());
    if (n.empty()) { err = "脚本名不能为空"; return false; }
    if (n.size() > 64) { err = "脚本名过长（≤64 字符）"; return false; }
    if (n.find("..") != std::string::npos || n.find('/') != std::string::npos ||
        n.find('\\') != std::string::npos || n.find(':') != std::string::npos) {
        err = "脚本名不允许包含路径字符"; return false;
    }
    static const char* bad = "<>|\"?*";
    for (const char* pc = bad; *pc; ++pc)
        if (n.find(*pc) != std::string::npos) { err = "脚本名含非法字符"; return false; }
    if (n.size() < 5 || n.compare(n.size() - 5, 5, ".json") != 0) n += ".json";
    out = u8to16(n);
    return true;
}
static void MdListScripts() {
    Json arr = Json::makeArr();
    std::wstring dir = MdMacroDir();
    WIN32_FIND_DATAW fd;
    HANDLE h = FindFirstFileW((dir + L"*.json").c_str(), &fd);
    if (h != INVALID_HANDLE_VALUE) {
        do {
            if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) continue;
            std::wstring full = dir + fd.cFileName;
            int events = 0;
            if (FILE* f = _wfopen(full.c_str(), L"rb")) {
                char buf[8192]; size_t rd;
                while ((rd = fread(buf, 1, sizeof(buf), f)) > 0)
                    for (size_t i = 0; i < rd; i++) if (buf[i] == '{') events++;
                fclose(f);
            }
            ULARGE_INTEGER sz; sz.LowPart = fd.nFileSizeLow; sz.HighPart = fd.nFileSizeHigh;
            FILETIME ft = fd.ftLastWriteTime;
            ULARGE_INTEGER u; u.LowPart = ft.dwLowDateTime; u.HighPart = ft.dwHighDateTime;
            Json o = Json::makeObj();
            o.set("name", Json::makeStr(u16to8(fd.cFileName)));
            o.set("events", Json::makeNum(events));
            o.set("size", Json::makeNum((long long)sz.QuadPart));
            o.set("mtime", Json::makeNum((long long)((u.QuadPart / 10000000ULL) - 11644473600ULL)));
            arr.push(o);
        } while (FindNextFileW(h, &fd));
        FindClose(h);
    }
    SendPanel("md_scripts", arr);
}
static void MdWriteScript(const std::string& name, const std::string& content, bool overwrite) {
    std::wstring fn; std::string err;
    if (!MdSafeName(name, fn, err)) { SendPanel("md_result", Json::makeStr("失败：" + err)); return; }
    std::wstring full = MdMacroDir() + fn;
    if (!overwrite && GetFileAttributesW(full.c_str()) != INVALID_FILE_ATTRIBUTES) {
        SendPanel("md_result", Json::makeStr("失败：同名脚本已存在")); return;
    }
    if (content.size() > 4 * 1024 * 1024) { SendPanel("md_result", Json::makeStr("失败：脚本过大（>4MB）")); return; }
    CreateDirectoryW(MdMacroDir().c_str(), nullptr);
    FILE* f = _wfopen(full.c_str(), L"wb");
    if (!f) { SendPanel("md_result", Json::makeStr("失败：无法写入（可能被鼠标大师占用）")); return; }
    fwrite(content.data(), 1, content.size(), f);
    fclose(f);
    SendPanel("md_result", Json::makeStr("已保存：" + u16to8(fn)));
    MdListScripts();
}
static void MdDeleteScript(const std::string& name) {
    std::wstring fn; std::string err;
    if (!MdSafeName(name, fn, err)) { SendPanel("md_result", Json::makeStr("失败：" + err)); return; }
    if (!DeleteFileW((MdMacroDir() + fn).c_str())) {
        SendPanel("md_result", Json::makeStr("失败：删除不了（不存在或被占用）")); return;
    }
    SendPanel("md_result", Json::makeStr("已删除：" + u16to8(fn)));
    MdListScripts();
}
static void MdRenameScript(const std::string& name, const std::string& newName) {
    std::wstring a, b; std::string err;
    if (!MdSafeName(name, a, err) || !MdSafeName(newName, b, err)) {
        SendPanel("md_result", Json::makeStr("失败：" + err)); return;
    }
    std::wstring fa = MdMacroDir() + a, fb = MdMacroDir() + b;
    if (GetFileAttributesW(fb.c_str()) != INVALID_FILE_ATTRIBUTES) {
        SendPanel("md_result", Json::makeStr("失败：目标名已存在")); return;
    }
    if (!MoveFileW(fa.c_str(), fb.c_str())) { SendPanel("md_result", Json::makeStr("失败：重命名失败")); return; }
    SendPanel("md_result", Json::makeStr("已重命名：" + u16to8(a) + " → " + u16to8(b)));
    MdListScripts();
}
static void MdReadScript(const std::string& name) {
    std::wstring fn; std::string err;
    if (!MdSafeName(name, fn, err)) { SendPanel("md_result", Json::makeStr("失败：" + err)); return; }
    std::string txt;
    if (FILE* f = _wfopen((MdMacroDir() + fn).c_str(), L"rb")) {
        char buf[8192]; size_t rd;
        while ((rd = fread(buf, 1, sizeof(buf), f)) > 0) txt.append(buf, rd);
        fclose(f);
    } else { SendPanel("md_result", Json::makeStr("失败：读不到脚本")); return; }
    if (txt.size() > 300000) txt = txt.substr(0, 300000);
    Json o = Json::makeObj();
    o.set("name", Json::makeStr(u16to8(fn)));
    o.set("content", Json::makeStr(txt));
    SendPanel("md_script", o);
}


static void ToastMsg(const std::string& msg);  // 定义于本文件后部
// 预警自动备份状态（定义在文件后部，此处先声明给命令分发用）
static bool        g_bkEnabled = true;
static int         g_bkHours   = 6;      // 0 = 只在启动时备份
static int         g_bkKeep    = 24;     // 保留份数
static std::string g_bkLast;             // 最近一次备份时间（"YYYY-MM-DD HH:MM"）
static int         g_bkLastN = 0;
static std::wstring BkDir() { return AppDir() + L"backup\\"; }
// 预警自动备份（定义在文件后部）
static void AlertBackupTick(bool startup);
static int  AlertBackupNow(const char* reason);
static void CfgBackup(const std::string& wantPath);
static void CfgRestore(const std::string& wantPath, bool force = false);
static void LoadBackupFromIni();
static void SaveBackupToIni();
static Json BuildBackupState();

static void AlertExportToCsv();
static void AlertImportFromCsv();
static void AlertClearAll();
static void AddToFilterLib(const std::string& word) {
    auto& C = AppCore::inst();
    std::string w = word;
    size_t b = w.find_first_not_of(" \t\r\n"), e = w.find_last_not_of(" \t\r\n");
    if (b == std::string::npos) return;
    w = w.substr(b, e - b + 1);
    if (w.empty() || w.size() > 300) return;
    bool ok = C.addKeyword(w, "filter");
    // 推送词库全量 → 面板（监控设置实时显示）
    Json all = Json::makeArr();
    for (auto& k : C.listKeywords()) {
        Json o = Json::makeObj();
        o.set("id", Json::makeNum(k.id));
        o.set("word", Json::makeStr(k.word));
        o.set("type", Json::makeStr(k.type));
        o.set("platform", Json::makeStr(k.platform));
        o.set("sev", Json::makeNum(k.sev));
        o.set("enabled", Json::makeBool(k.enabled));
        all.push(o);
    }
    SendPanel("kw", all);
    PushState();
    ToastMsg(ok ? ("已加入过滤词库：" + w.substr(0, 40)) : "该词已在过滤词库中");
}


// 刷新右侧预警信息 ListView（DB 持久）
static void RefreshAlertList() {
    if (!g_alertList) return;
    SendMessageW(g_alertList, LVM_DELETEALLITEMS, 0, 0);
    auto& C = AppCore::inst();
    int n = 0;
    for (auto& a : C.listAlerts()) {
        if (n >= 100) break;
        LVITEMW it = {};
        it.mask = LVIF_TEXT;
        it.iItem = n;
        std::wstring pl = PlatZh(a.platform);
        std::wstring ti = u8to16(a.title), ur = u8to16(a.url);
        it.pszText = (LPWSTR)pl.c_str();
        it.iSubItem = 0;
        SendMessageW(g_alertList, LVM_INSERTITEMW, 0, (LPARAM)&it);
        it.pszText = (LPWSTR)ti.c_str();
        it.iSubItem = 1;
        SendMessageW(g_alertList, LVM_SETITEMTEXTW, n, (LPARAM)&it);
        it.pszText = (LPWSTR)ur.c_str();
        it.iSubItem = 2;
        SendMessageW(g_alertList, LVM_SETITEMTEXTW, n, (LPARAM)&it);
        n++;
    }
}

// 从实时信息流（行号）添加预警
static void StreamRowToAlert(int row) {
    auto& C = AppCore::inst();
    if (row >= 0 && row < (int)C.streamBuf.size()) {
        Post p = C.streamBuf[row];  // 拷贝（防异步修改）
        C.addAlert(p.platform, p.title, p.author, p.sentiment, "", p.url);
        PostMessageW(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);
        PushState();
    }
}

// ---------------- 面板初始化 ----------------
static void InitPanel() {
    if (g_panelInited || g_panelWebview) return;      // 幂等：只建一次
    g_panelInited = true;
    auto ctl = Make<CtlHandler>([](HRESULT r, ICoreWebView2Controller* c) -> HRESULT {
        if (FAILED(r) || !c) return r;
        g_panelController = c;
        ApplyRasterScale(c);   // 控制台面板按物理像素高清渲染
        c->get_CoreWebView2(&g_panelWebview);
        if (!g_panelWebview) return E_FAIL;
        // 兜底：面板只允许停留在自身页面。任何外部跳转（含遗漏的 <a href>、表单提交）一律取消，
        // 改为应用新标签打开 —— 避免「点列表链接后工作台被网页顶掉、点标签也回不来」。
        g_panelWebview->add_NavigationStarting(
            Make<NavGuardHandler>([](const std::wstring& url, bool* cancelled) {
                if (url.rfind(L"https://panel/", 0) == 0) return;      // 面板自身页面放行
                if (url.rfind(L"about:", 0) == 0 || url.rfind(L"data:", 0) == 0) return;
                if (url.rfind(L"http://", 0) != 0 && url.rfind(L"https://", 0) != 0) return;
                *cancelled = true;
                CreateTab(url, "", 0);       // 外部链接 → 浏览器新标签
                SetConsoleMode(false);
                MobileDebug("panel-nav-blocked -> new tab");
            }).Get(), nullptr);
        // 虚拟主机：本地 panel/ 目录 → app://panel/（需要 ICoreWebView2_3）
        ComPtr<ICoreWebView2_3> wv3;
        g_panelWebview->QueryInterface(IID_PPV_ARGS(&wv3));
        wchar_t exe[MAX_PATH] = {};
        GetModuleFileNameW(nullptr, exe, MAX_PATH);
        std::wstring dir(exe);
        size_t sl = dir.find_last_of(L"\\/");
        dir = (sl != std::wstring::npos) ? dir.substr(0, sl + 1) : L"";
        if (wv3) {
            wv3->SetVirtualHostNameToFolderMapping(L"panel", (dir + L"panel").c_str(), COREWEBVIEW2_HOST_RESOURCE_ACCESS_KIND_ALLOW);
            wv3->Navigate(PanelUrl().c_str());
        } else {
            std::wstring fileUrl = L"file:///" + dir + L"panel\\panel.html";
            g_panelWebview->Navigate(fileUrl.c_str());
        }
        RECT rc;
        GetClientRect(g_panelHost, &rc);
        c->put_Bounds(rc);
        // 消息桥：面板 → C++
        g_panelWebview->add_WebMessageReceived(
            Make<MsgHandler>([](ICoreWebView2* w, ICoreWebView2WebMessageReceivedEventArgs* a) -> HRESULT {
                // 旧版 SDK 只有 get_WebMessageAsJson：返回带引号的 JSON 字符串字面量
                // （如 "{\"cmd\":\"init\"}"），需去外层引号 + 反转义 \\\" → "
                LPWSTR json = nullptr;
                a->get_WebMessageAsJson(&json);
                if (json) {
                    std::wstring raw = json;
                    CoTaskMemFree(json);
                    std::string rawU8 = u16to8(raw);
                    // 面板 postMessage 的是「字符串」，get_WebMessageAsJson 会再包一层引号并转义。
                    // 旧写法「去外层引号 + 只反转义反斜杠引号」会连 content 里的转义序列一起吃坏，
                    // 导致保存的脚本被截成 '[{' 这类残片；改交 Json::parse 正规反转义。
                    Json jmsg = Json::parse(rawU8);
                    std::string msg = (jmsg.type == Json::STR) ? jmsg.str : rawU8;
                    HandlePanelMessage(msg);
                }
                return S_OK;
            }).Get(), nullptr);
        // 通知主窗口：面板就绪
        g_panelPongAt = GetTickCount();
        PostMessage(g_hwnd, WM_APP_PANEL_READY, 0, 0);
        return S_OK;
    });
    EnsureEnvironment([ctl](ICoreWebView2Environment* e) {
        if (!e) return;
        e->CreateCoreWebView2Controller(g_panelHost, ctl.Get());
    });
}

// ================= 大模型接入（OpenAI 兼容 chat/completions，WinHTTP 同步 POST） =================
// ---- 面板消息下发助手（type + data JSON）----
static void PanelSendJson(const std::string& type, const std::string& dataJson) {
    std::string s = "{\"type\":\"" + type + "\",\"data\":" + (dataJson.empty() ? "null" : dataJson) + "}";
    // 自动化测试：MEB_PANEL_DUMP=1 时把每条下发消息落到 _dev/panel_dump.jsonl
    // （放在面板存在性判断之前，保证无面板时也能被测试观测）
    {   // 自动化测试出口：exe 同级 _dev\panel_dump.on 存在时才落盘（避免依赖环境变量）
        static int dumpOn = -1;
        static std::wstring dumpPath;
        if (dumpOn < 0) {
            wchar_t me[MAX_PATH] = {};
            GetModuleFileNameW(nullptr, me, MAX_PATH);
            std::wstring base = me;
            size_t sl = base.find_last_of((wchar_t)92);
            if (sl != std::wstring::npos) base = base.substr(0, sl);
            dumpPath = base + L"/_dev/panel_dump.jsonl";
            std::wstring flag = base + L"/_dev/panel_dump.on";
            dumpOn = (GetFileAttributesW(flag.c_str()) != INVALID_FILE_ATTRIBUTES) ? 1 : 0;
        }
        if (dumpOn == 1) {
            FILE* f = nullptr;
            if (_wfopen_s(&f, dumpPath.c_str(), L"ab") == 0 && f) {
                fwrite(s.data(), 1, s.size(), f);
                fputc(10, f);
                fclose(f);
            }
        }
    }
    if (!g_panelWebview) return;
    g_panelWebview->PostWebMessageAsJson(u8to16(s).c_str());
}

// ---- 默认大模型渠道 → 全局 g_llm*（所有 AI 功能沿用原有代码路径）----
static void ApplyDefaultLlmChannel() {
    auto ch = AppCore::inst().defaultLlmChannel();
    if (ch.id > 0) {
        if (!ch.base.empty()) g_llmBase = ch.base;
        if (!ch.model.empty()) g_llmModel = ch.model;
        if (!ch.key.empty()) g_llmKey = ch.key;
    }
}

// ---- 旧 ini 单渠道配置 → 首个渠道（幂等迁移，仅当渠道表为空时执行）----
static void MigrateLlmChannelFromIni() {
    auto& C = AppCore::inst();
    if (!C.listLlmChannels().empty()) return;
    std::string b = IniGetLine("llm_base"), m = IniGetLine("llm_model"), k = IniGetLine("llm_key");
    if (b.empty() || k.empty()) return;
    int id = C.saveLlmChannel(0, "默认渠道（由旧配置迁移）", b, k, m, m);
    if (id > 0) { C.setDefaultLlmChannel(id); ToastMsg("已把原有大模型配置迁移到「模型设置」"); }
}

// 后台线程专用：WebView2 COM 只能在 UI 线程调用，这里把消息打包投递回主线程再发
struct PanelPending { std::string type, json; };
static void PanelSendThreadSafe(const std::string& type, const std::string& json) {
    if (!g_hwnd) return;
    auto* pk = new PanelPending{ type, json };
    if (!PostMessageW(g_hwnd, WM_APP_PANEL_SEND, 0, (LPARAM)pk)) delete pk;
}

// ---- GET 请求（用于获取模型列表 /v1/models）----
static bool HttpGetJsonAuth(const std::string& url, const std::string& bearer, int sec, std::string& resp) {
    std::string scheme = "https", hostn, path = "/";
    size_t p = url.find("://");
    if (p != std::string::npos) { scheme = url.substr(0, p); p += 3; } else p = 0;
    size_t q = url.find('/', p);
    if (q == std::string::npos) { hostn = url.substr(p); } else { hostn = url.substr(p, q - p); path = url.substr(q); }
    INTERNET_PORT port = (scheme == "http") ? 80 : 443;
    bool tls = (scheme != "http");
    HINTERNET hs = WinHttpOpen(L"MediaEyeBrowser/1.0", WINHTTP_ACCESS_TYPE_DEFAULT_PROXY,
                               WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
    if (!hs) return false;
    HINTERNET hc = WinHttpConnect(hs, u8to16(hostn).c_str(), port, 0);
    if (!hc) { WinHttpCloseHandle(hs); return false; }
    HINTERNET hr = WinHttpOpenRequest(hc, L"GET", u8to16(path).c_str(), nullptr,
                                      WINHTTP_NO_REFERER, WINHTTP_DEFAULT_ACCEPT_TYPES,
                                      tls ? WINHTTP_FLAG_SECURE : 0);
    if (!hr) { WinHttpCloseHandle(hc); WinHttpCloseHandle(hs); return false; }
    DWORD fl = SECURITY_FLAG_IGNORE_UNKNOWN_CA | SECURITY_FLAG_IGNORE_CERT_DATE_INVALID |
               SECURITY_FLAG_IGNORE_CERT_CN_INVALID | SECURITY_FLAG_IGNORE_CERT_WRONG_USAGE;
    WinHttpSetOption(hr, WINHTTP_OPTION_SECURITY_FLAGS, &fl, sizeof(fl));
    WinHttpSetTimeouts(hr, sec * 1000, sec * 1000, sec * 1000, sec * 1000);
    std::wstring hdr = L"Accept: application/json\r\n";
    if (!bearer.empty()) hdr += L"Authorization: Bearer " + u8to16(bearer) + L"\r\n";
    bool ok = false;
    if (WinHttpSendRequest(hr, hdr.c_str(), (DWORD)-1L, nullptr, 0, 0, 0) &&
        WinHttpReceiveResponse(hr, nullptr)) {
        DWORD avail = 0, total = 0;
        char buf[8192];
        while (WinHttpQueryDataAvailable(hr, &avail) && avail > 0) {
            DWORD rd = 0;
            if (WinHttpReadData(hr, buf, avail < sizeof(buf) ? avail : (DWORD)sizeof(buf), &rd) && rd > 0) {
                resp.append(buf, rd); total += rd;
            }
            if (total > 4000000) break;
        }
        ok = !resp.empty();
    }
    WinHttpCloseHandle(hr); WinHttpCloseHandle(hc); WinHttpCloseHandle(hs);
    return ok;
}

// ---- 从 /v1/models 响应里抽取模型 id 列表（不依赖 JSON 库，兼容各家字段）----
static std::vector<std::string> ExtractModelIds(const std::string& body) {
    std::vector<std::string> out;
    size_t p = 0;
    while ((p = body.find("\"id\"", p)) != std::string::npos) {
        size_t c = body.find(':', p);
        if (c == std::string::npos) break;
        size_t q1 = body.find('"', c), q2 = (q1 == std::string::npos) ? std::string::npos : body.find('"', q1 + 1);
        if (q1 == std::string::npos || q2 == std::string::npos) break;
        std::string id = body.substr(q1 + 1, q2 - q1 - 1);
        if (!id.empty() && id.size() < 200) out.push_back(id);
        p = q2 + 1;
        if (out.size() > 500) break;
    }
    return out;
}

static bool HttpPostJson(const std::string& url, const std::string& body, int sec, std::string& resp) {
    std::string u = url;
    bool tls = (u.compare(0, 8, "https://") == 0);
    size_t hp = u.find("://");
    std::string rest = (hp != std::string::npos) ? u.substr(hp + 3) : u;
    size_t sp = rest.find('/');
    std::string host = (sp != std::string::npos) ? rest.substr(0, sp) : rest;
    std::string path = (sp != std::string::npos) ? rest.substr(sp) : "/";
    if (path.empty()) path = "/";
    int port = tls ? 443 : 80;
    std::string hostn = host;
    size_t colon = host.find(':');
    if (colon != std::string::npos) { port = atoi(host.c_str() + colon + 1); hostn = host.substr(0, colon); }
    HINTERNET hs = WinHttpOpen(L"MediaEyeBrowser/1.0", WINHTTP_ACCESS_TYPE_DEFAULT_PROXY,
                               WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
    if (!hs) return false;
    HINTERNET hc = WinHttpConnect(hs, u8to16(hostn).c_str(), (INTERNET_PORT)port, 0);
    if (!hc) { WinHttpCloseHandle(hs); return false; }
    HINTERNET hr = WinHttpOpenRequest(hc, L"POST", u8to16(path).c_str(), nullptr,
                                      WINHTTP_NO_REFERER, WINHTTP_DEFAULT_ACCEPT_TYPES,
                                      tls ? WINHTTP_FLAG_SECURE : 0);
    if (!hr) { WinHttpCloseHandle(hc); WinHttpCloseHandle(hs); return false; }
    // 兼容自签/证书不匹配的本地与中转端点
    DWORD fl = SECURITY_FLAG_IGNORE_UNKNOWN_CA | SECURITY_FLAG_IGNORE_CERT_DATE_INVALID |
               SECURITY_FLAG_IGNORE_CERT_CN_INVALID | SECURITY_FLAG_IGNORE_CERT_WRONG_USAGE;
    WinHttpSetOption(hr, WINHTTP_OPTION_SECURITY_FLAGS, &fl, sizeof(fl));
    WinHttpSetTimeouts(hr, sec * 1000, sec * 1000, sec * 1000, sec * 1000);
    std::wstring hdr = L"Content-Type: application/json\r\n";
    if (!g_llmKey.empty()) hdr += L"Authorization: Bearer " + u8to16(g_llmKey) + L"\r\n";
    bool ok = false;
    if (WinHttpSendRequest(hr, hdr.c_str(), (DWORD)-1L, (LPVOID)body.data(),
                           (DWORD)body.size(), (DWORD)body.size(), 0))
        if (WinHttpReceiveResponse(hr, nullptr)) {
            DWORD avail = 0, total = 0;
            char buf[16384];
            while (WinHttpQueryDataAvailable(hr, &avail) && avail > 0) {
                DWORD rd = 0;
                if (WinHttpReadData(hr, buf, avail < sizeof(buf) ? avail : (DWORD)sizeof(buf), &rd) && rd > 0) {
                    resp.append(buf, rd);
                    total += rd;
                }
                if (total > 8000000) break;
            }
            ok = !resp.empty();
        }
    WinHttpCloseHandle(hr);
    WinHttpCloseHandle(hc);
    WinHttpCloseHandle(hs);
    return ok;
}
// 单次对话：返回 choices[0].message.content
// 与 HttpPostJson 相同，但额外返回 HTTP 状态码（0 = 连接/发送失败），便于把错误原因透给用户
static bool HttpPostJsonSt(const std::string& url, const std::string& body, int sec,
                           std::string& resp, int* outStatus) {
    if (outStatus) *outStatus = 0;
    std::string scheme = "https", hostn, path = "/";
    size_t p = url.find("://");
    if (p != std::string::npos) { scheme = url.substr(0, p); p += 3; } else p = 0;
    size_t q = url.find('/', p);
    if (q == std::string::npos) { hostn = url.substr(p); } else { hostn = url.substr(p, q - p); path = url.substr(q); }
    INTERNET_PORT port = (scheme == "http") ? 80 : 443;
    size_t colon = hostn.find(':');          // ★ host:port 必须解析端口（否则连 80 失败）
    if (colon != std::string::npos) {
        port = (INTERNET_PORT)atoi(hostn.c_str() + colon + 1);
        hostn = hostn.substr(0, colon);
    }
    bool tls = (scheme != "http");
    HINTERNET hs = WinHttpOpen(L"MediaEyeBrowser/1.0", WINHTTP_ACCESS_TYPE_DEFAULT_PROXY,
                               WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
    if (!hs) return false;
    HINTERNET hc = WinHttpConnect(hs, u8to16(hostn).c_str(), port, 0);
    if (!hc) { WinHttpCloseHandle(hs); return false; }
    HINTERNET hr = WinHttpOpenRequest(hc, L"POST", u8to16(path).c_str(), nullptr,
                                      WINHTTP_NO_REFERER, WINHTTP_DEFAULT_ACCEPT_TYPES,
                                      tls ? WINHTTP_FLAG_SECURE : 0);
    if (!hr) { WinHttpCloseHandle(hc); WinHttpCloseHandle(hs); return false; }
    DWORD fl = SECURITY_FLAG_IGNORE_UNKNOWN_CA | SECURITY_FLAG_IGNORE_CERT_DATE_INVALID |
               SECURITY_FLAG_IGNORE_CERT_CN_INVALID | SECURITY_FLAG_IGNORE_CERT_WRONG_USAGE;
    WinHttpSetOption(hr, WINHTTP_OPTION_SECURITY_FLAGS, &fl, sizeof(fl));
    WinHttpSetTimeouts(hr, sec * 1000, sec * 1000, sec * 1000, sec * 1000);
    std::wstring hdr = L"Content-Type: application/json\r\n";
    if (!g_llmKey.empty()) hdr += L"Authorization: Bearer " + u8to16(g_llmKey) + L"\r\n";
    bool sent = false;
    if (WinHttpSendRequest(hr, hdr.c_str(), (DWORD)-1L, (LPVOID)body.data(), (DWORD)body.size(), (DWORD)body.size(), 0) &&
        WinHttpReceiveResponse(hr, nullptr)) {
        DWORD code = 0, sz = sizeof(code);
        WinHttpQueryHeaders(hr, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER,
                            WINHTTP_HEADER_NAME_BY_INDEX, &code, &sz, WINHTTP_NO_HEADER_INDEX);
        if (outStatus) *outStatus = (int)code;
        DWORD avail = 0, total = 0;
        char buf[16384];
        while (WinHttpQueryDataAvailable(hr, &avail) && avail > 0) {
            DWORD rd = 0;
            if (WinHttpReadData(hr, buf, avail < sizeof(buf) ? avail : (DWORD)sizeof(buf), &rd) && rd > 0) {
                resp.append(buf, rd); total += rd;
            }
            if (total > 4000000) break;
        }
        sent = !resp.empty();
    }
    WinHttpCloseHandle(hr); WinHttpCloseHandle(hc); WinHttpCloseHandle(hs);
    return sent;
}

// 清洗大模型译文：去掉 ``` 代码块围栏、"译文："前缀、首尾成对引号
static std::string LlmCleanOutput(const std::string& in) {
    std::string s = in;
    while (!s.empty() && (s.back() == '\n' || s.back() == '\r' || s.back() == ' ')) s.pop_back();
    while (!s.empty() && (s.front() == '\n' || s.front() == '\r' || s.front() == ' ')) s.erase(s.begin());
    if (s.rfind("```", 0) == 0) {                       // ```lang\n ... \n```
        size_t nl = s.find('\n');
        if (nl != std::string::npos) s = s.substr(nl + 1);
        size_t f = s.rfind("```");
        if (f != std::string::npos) s = s.substr(0, f);
    }
    auto stripPrefix = [&](const std::string& pfx) {
        if (s.rfind(pfx, 0) == 0) s = s.substr(pfx.size());
    };
    for (const char* pfx : { "\xe8\xaf\x91\xe6\x96\x87\xef\xbc\x9a", "\xe8\xaf\x91\xe6\x96\x87:", "Translation:", "\xe4\xb8\xad\xe6\x96\x87\xef\xbc\x9a" })
        stripPrefix(pfx);                                // 译文： / 译文: / Translation: / 中文：
    while (!s.empty() && (s.front() == ' ' || s.front() == '\n')) s.erase(s.begin());
    if (s.size() >= 2) {                                 // 首尾成对引号
        char a = s.front(), b = s.back();
        if ((a == '"' && b == '"') || (a == '\'' && b == '\'')) s = s.substr(1, s.size() - 2);
    }
    return s;
}

static bool LlmChatOnce(const std::string& sys, const std::string& user, std::string& out) {
    if (g_llmBase.empty() || g_llmModel.empty()) return false;
    std::string url = g_llmBase;
    if (url.find("/chat/completions") == std::string::npos) {
        if (url.back() != '/') url += '/';
        url += "chat/completions";
    }
    Json msgs = Json::makeArr();
    Json s1 = Json::makeObj();
    s1.set("role", Json::makeStr("system"));
    s1.set("content", Json::makeStr(sys));
    msgs.push(s1);
    Json s2 = Json::makeObj();
    s2.set("role", Json::makeStr("user"));
    s2.set("content", Json::makeStr(user));
    msgs.push(s2);
    Json body = Json::makeObj();
    body.set("model", Json::makeStr(g_llmModel));
    body.set("messages", msgs);
    std::string resp;
    if (!HttpPostJson(url, body.dump(), 30, resp)) return false;
    Json j = Json::parse(resp);
    if (j.type != Json::OBJ) return false;
    const Json* ch = j.get("choices");
    if (!ch || ch->type != Json::ARR || ch->arr.empty()) return false;
    const Json* msg = ch->arr[0].get("message");
    if (!msg) return false;
    const Json* c = msg->get("content");
    if (!c || c->type != Json::STR) return false;
    out = c->str;
    return !out.empty();
}
// 带错误详情的一次调用：status=HTTP 状态（0=网络/发送失败），err=可读原因
static bool LlmChatOnceEx(const std::string& sys, const std::string& user, std::string& out,
                          std::string& err, int timeoutSec) {
    if (g_llmBase.empty()) { err = "未配置接口地址（模型渠道）"; return false; }
    if (g_llmModel.empty()) { err = "当前渠道未选择默认模型"; return false; }
    if (g_llmKey.empty()) { err = "当前渠道未填写 API Key"; return false; }
    std::string url = g_llmBase;
    if (url.find("/chat/completions") == std::string::npos) {
        if (url.back() != '/') url += '/';
        url += "chat/completions";
    }
    Json msgs = Json::makeArr();
    Json s1 = Json::makeObj(); s1.set("role", Json::makeStr("system")); s1.set("content", Json::makeStr(sys)); msgs.push(s1);
    Json s2 = Json::makeObj(); s2.set("role", Json::makeStr("user"));   s2.set("content", Json::makeStr(user)); msgs.push(s2);
    Json body = Json::makeObj();
    body.set("model", Json::makeStr(g_llmModel));
    body.set("messages", msgs);
    std::string resp;
    int status = 0;
    bool sent = HttpPostJsonSt(url, body.dump(), timeoutSec, resp, &status);
    if (!sent) {
        err = (status == 0) ? "网络不可达或超时（检查接口地址 / 代理 / 防火墙）"
                            : ("HTTP " + std::to_string(status));
        if (!resp.empty() && resp.size() < 300) err += "：" + resp;
        return false;
    }
    Json j = Json::parse(resp);
    if (j.type == Json::OBJ) {
        const Json* e = j.get("error");
        if (e) {                                   // OpenAI 兼容错误体
            const Json* m = (e->type == Json::OBJ) ? e->get("message") : nullptr;
            err = "接口返回错误：" + std::string(m && m->type == Json::STR ? m->str : resp.substr(0, 200));
            return false;
        }
        const Json* ch = j.get("choices");
        if (ch && ch->type == Json::ARR && !ch->arr.empty()) {
            const Json* msg = ch->arr[0].get("message");
            const Json* c = msg ? msg->get("content") : nullptr;
            if (c && c->type == Json::STR) { out = LlmCleanOutput(c->str); return !out.empty(); }
        }
    }
    err = "响应格式异常：" + resp.substr(0, 200);
    return false;
}

// 异步大模型请求：后台线程调用，完成回主线程 WM_APP_LLM_DONE(kind, id)
static void LlmAskAsync(int kind, int id, const std::string& sys, const std::string& user) {
    std::thread([kind, id, sys, user]() {
        std::string out;
        bool ok = LlmChatOnce(sys, user, out);
        {
            std::lock_guard<std::mutex> lk(g_llmMu);
            g_llmRes[kind * 100000 + id] = { ok, out };
        }
        PostMessageW(g_hwnd, WM_APP_LLM_DONE, (WPARAM)kind, (LPARAM)id);
    }).detach();
}
// 取回异步结果（主线程，完成后调用一次）
static bool LlmTakeResult(int kind, int id, std::string& out) {
    std::lock_guard<std::mutex> lk(g_llmMu);
    auto it = g_llmRes.find(kind * 100000 + id);
    if (it == g_llmRes.end()) return false;
    bool ok = it->second.first;
    out = it->second.second;
    g_llmRes.erase(it);
    return ok;
}
// ---- LLM 配置持久化（mediaeye.ini llm_* 行）----
static void SaveLlmCfgToIni() {
    IniSetLine("llm_base", g_llmBase);
    IniSetLine("llm_model", g_llmModel);
    IniSetLine("llm_key", g_llmKey);
    IniSetLine("llm_prompt", g_llmPrompt);
    IniSetLine("stream_aifilter", g_aiFilter ? "1" : "0");
    IniSetLine("ai_judge", g_aiJudge ? "1" : "0");
    IniSetLine("llm_filter_prompt", g_llmFilterPrompt);
}
static void LoadLlmCfgFromIni() {
    std::string b = IniGetLine("llm_base");
    if (!b.empty()) g_llmBase = b;
    std::string m = IniGetLine("llm_model");
    if (!m.empty()) g_llmModel = m;
    g_llmKey = IniGetLine("llm_key");
    g_llmPrompt = IniGetLine("llm_prompt");
    if (g_llmPrompt.empty())
        g_llmPrompt = "你是资深舆情分析师。请基于以下预警信息，从事件敏感性、传播态势、涉及主体、潜在风险四个维度进行专业研判：\n"
                      "1) 输出总体研判（3-5 句）；2) 指出最值得关注的信息；3) 给出处置建议。";
    g_aiFilter = IniGetLine("stream_aifilter") == "1";
    RbLoadSensWords();
    g_aiJudge = IniGetLine("ai_judge") == "1";
    g_llmFilterPrompt = IniGetLine("llm_filter_prompt");
}
static void SaveAlertCfgToIni() {
    IniSetLine("alert_notify", g_notifyOn ? "1" : "0");
    IniSetLine("alert_notify_min", std::to_string(g_notifyMin));
}
static void LoadAlertCfgFromIni() {
    std::string on = IniGetLine("alert_notify");
    if (!on.empty()) g_notifyOn = on == "1";
    std::string mn = IniGetLine("alert_notify_min");
    if (!mn.empty()) {
        int v = atoi(mn.c_str());
        if (v >= 1 && v <= 5) g_notifyMin = v;
    }
}

// ---- LLM 完成回调处理（主线程，WM_APP_LLM_DONE 派发）----
// 取 JSON 数组/逗号数字串中的序号集合（LLM 输出"哪些信息有效"）
static void CollectIndices(const std::string& text, std::set<int>& out) {
    for (size_t i = 0; i < text.size(); i++) {
        if (text[i] >= '0' && text[i] <= '9') {
            int v = 0;
            while (i < text.size() && text[i] >= '0' && text[i] <= '9') { v = v * 10 + (text[i] - '0'); i++; }
            out.insert(v);
        }
    }
}
static void AiFlushFiltered(int seq, bool ok, const std::string& text) {
    g_aiInFlight = false;
    auto& C = AppCore::inst();
    int n = (int)g_aiCand.ti.size();
    std::vector<bool> keep(n, true);
    if (ok) {
        std::set<int> kept;
        CollectIndices(text, kept);
        if (!kept.empty()) {
            std::fill(keep.begin(), keep.end(), false);
            for (int i : kept) if (i >= 0 && i < n) keep[i] = true;
        }
    }
    // 去重保护：与库中/流中已有相同（标题+链接）的条目不重复（addPost 内部去重）
    int added = 0, warned = 0;
    for (int i = 0; i < n; i++) {
        if (!keep[i]) continue;  // AI 判定为广告等无效 → 丢弃
        if (C.addPost(g_aiCand.pl[i], g_aiCand.ti[i], g_aiCand.au[i], g_aiCand.ur[i], "", "")) {
            added++;
            if (g_aiCand.hit[i]) {
                AiGatePush(g_aiCand.pl[i], g_aiCand.ti[i], g_aiCand.au[i], g_aiCand.ur[i], false,
                           i < (int)g_aiCand.sev.size() ? g_aiCand.sev[i] : 0);
            }
        }
    }
    g_aiCand = AiCand{};
    if (added) {
        C.noteRun(true, added);
        PostMessage(g_hwnd, WM_APP_STREAM_UPDATE, 0, 0);
        if (warned) PostMessage(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);
        Json st = Json::makeObj();
        st.set("msg", Json::makeStr("AI过滤:有效+" + std::to_string(added) + " 预警+" + std::to_string(warned) +
                                   " 剔除" + std::to_string(n - added)));
        SendPanel("browse", st);
        SendPanel("posts", BuildState().get("stream") ? *BuildState().get("stream") : Json::makeArr());
    }
}

// ---------------- 内容采集器的 AI 过滤（记录级：一条记录 = 一个页面/视频） ----------------
struct AiContCand { std::vector<std::string> pl, ti, ur, tx; };
static AiContCand g_aiCont;
static bool g_aiContInFlight = false;
static int g_aiContSeq = 0;
static void AiContentFilterRun();

// 本地初筛：垃圾标题 / 广告链接 / 过滤词库（按平台生效）—— 本地就能判废的不占用 LLM
static bool ContentLocalReject(const std::string& plat, const std::string& title,
                               const std::string& url, std::string* why = nullptr) {
    if (title.size() < 4 || IsJunkTitle(title)) { if (why) *why = "junk-title"; return true; }
    if (!url.empty() && IsAdLink(url)) { if (why) *why = "ad-url"; return true; }
    if (IsAdLink(title)) { if (why) *why = "ad-title"; return true; }
    for (auto& k : AppCore::inst().listKeywords()) {
        if (k.type != "filter" || !k.enabled || k.word.empty()) continue;
        if (!k.platform.empty() && k.platform != plat) continue;
        if (title.find(k.word) != std::string::npos ||
            (!url.empty() && url.find(k.word) != std::string::npos)) {
            if (why) *why = "kw:" + k.word;
            return true;
        }
    }
    return false;
}

static void AiContentFilterRun() {
    if (g_aiContInFlight || g_aiCont.ti.empty()) return;
    int n = (int)g_aiCont.ti.size();
    std::string user;
    for (int i = 0; i < n; i++) {
        user += "[" + std::to_string(i) + "] ";
        user += g_aiCont.ti[i];
        user += " | 平台:" + (g_aiCont.pl[i].empty() ? std::string("未知") : g_aiCont.pl[i]);
        if (!g_aiCont.ur[i].empty()) user += " | " + g_aiCont.ur[i];
        user += "\n";
    }
    std::string sys = g_llmFilterPrompt;
    if (sys.empty())
        sys = "你是信息流内容质量审核员。用户会提供一批从网页采集的内容条目（[序号] 标题 | 平台 | 链接），"
              "请剔除其中属于广告、营销推广、抽奖、无关推荐、纯导航等无效信息。"
              "只输出应保留的有效信息序号，格式为 JSON 数组，例如 [0,2,4]。不要输出其它内容。";
    g_aiContInFlight = true;
    g_aiContSeq++;
    XTrace("ai-content-filter batch=%d", n);
    LlmAskAsync(LLM_CONTENT, g_aiContSeq, sys, user);
}

static void AiContentFilterDone(int seq, bool ok, const std::string& text) {
    (void)seq;
    g_aiContInFlight = false;
    auto& C = AppCore::inst();
    int n = (int)g_aiCont.ti.size();
    std::vector<bool> keep(n, true);
    if (ok) {
        std::set<int> kept;
        CollectIndices(text, kept);
        if (!kept.empty()) {
            std::fill(keep.begin(), keep.end(), false);
            for (int i : kept) if (i >= 0 && i < n) keep[i] = true;
        }
    }
    int keptN = 0;
    for (int i = 0; i < n; i++) {
        if (!keep[i]) {
            XTrace("ai-content-drop: %.50s", g_aiCont.ti[i].c_str());
            continue;
        }
        C.appendContent(g_aiCont.pl[i], g_aiCont.ti[i], g_aiCont.ur[i], g_aiCont.tx[i], nullptr);
        keptN++;
    }
    g_aiCont = AiContCand{};
    if (keptN) PostMessageW(g_hwnd, WM_APP_STREAM_UPDATE, 0, 0);
    XTrace("ai-content-filter done: keep=%d drop=%d", keptN, n - keptN);
}

static void AiGateRun();  // 前向（AiGatePush 先定义）
// 门卫调试日志（UTF-8 追加；gate_debug.log 于 exe 工作目录）
static void AiGateDone(int seq, bool ok, const std::string& text, bool force = false);  // 前向
static void UpdateGateStatus(const std::string& txt, COLORREF color);  // 前向（AiGateRun 早于定义调用）
static void JudgeLogWrite(int alertId, const std::string& pl, const std::string& ti,
                          const std::string& senti, int sev, const std::string& note);  // 前向
static void NotifyAlert(const std::string& pl, const std::string& ti, int sev);   // 前向
static void FlushAlertNotify();                                                    // 前向
static void SendJudgeLogList();
static void BatchJudgePush(int aid, const std::string& pl, const std::string& ti, const std::string& ur,
                           const std::string& note, const std::string& sent, int sev);
static void BatchJudgeDone(int seq, bool ok, const std::string& text, bool force = false);
static void DailySummaryRun();
static void AlertReportExport(const std::string& range);
// 有界调试日志：单文件超过 2MB 时轮转为 <name>.1（只保留最近一份），避免安装目录无限增长
#define MEB_LOG_MAX_BYTES (2ULL * 1024ULL * 1024ULL)
static void LogRotateIfBig(const wchar_t* path) {
    WIN32_FILE_ATTRIBUTE_DATA fad = {};
    if (!GetFileAttributesExW(path, GetFileExInfoStandard, &fad)) return;   // 不存在则无需轮转
    ULARGE_INTEGER sz;
    sz.LowPart = fad.nFileSizeLow;
    sz.HighPart = fad.nFileSizeHigh;
    if (sz.QuadPart < MEB_LOG_MAX_BYTES) return;
    std::wstring bak = std::wstring(path) + L".1";
    MoveFileExW(path, bak.c_str(), MOVEFILE_REPLACE_EXISTING);
}

static void GateLog(const std::string& msg) {
    LogRotateIfBig(L"gate_debug.log");
    FILE* f = nullptr;
    if (_wfopen_s(&f, L"gate_debug.log", L"ab") == 0 && f) {
        char ts[32];
        sprintf_s(ts, "[%u] ", (unsigned)GetTickCount());
        fwrite(ts, 1, strlen(ts), f);
        fwrite(msg.data(), 1, msg.size(), f);
        fwrite("\n", 1, 1, f);
        fclose(f);
    }
}
// ---- AI 预警门卫：入队（AI 过滤勾选且大模型可用 → 研判后入库；否则原样直接入库） ----
static void AiGatePush(const std::string& pl, const std::string& ti, const std::string& au,
                       const std::string& ur, bool fromDrop, int kwSev) {
    if (g_aiJudge && !g_llmBase.empty() && !g_llmKey.empty()) {
        GateLog(std::string("PUSH queue=") + std::to_string(g_aiGateQ.size()) +
                " busy=" + (g_aiGateBusy ? "1" : "0") + " drop=" + (fromDrop ? "1" : "0") +
                " kwSev=" + std::to_string(kwSev) + " title=" + ti.substr(0, 60));
        g_aiGateQ.push_back(AiGateItem{pl, ti, au, ur, fromDrop, kwSev});
        if (!g_aiGateBusy) AiGateRun();
    } else {
        GateLog(std::string("PUSH direct(no-ai) drop=") + (fromDrop ? "1" : "0") + " title=" + ti.substr(0, 60));
        auto& C = AppCore::inst();
        int lv0 = (kwSev >= 1 && kwSev <= 5) ? kwSev : 3;
        if (C.addAlert(pl, ti, au, fromDrop ? "负面" : "", fromDrop ? "拖入" : "敏感词命中", ur, lv0) > 0) {
            NotifyAlert(pl, ti, lv0);
            PostMessage(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);
        }
    }
}
static void AiGateRun() {
    if (g_aiGateBusy || g_aiGateQ.empty()) return;
    g_aiGateBusy = true;  // 占用批次（否则完成回调 AiGateDone 会因 busy=false 早退，队列永不处理）
    int n = (int)g_aiGateQ.size();
    if (n > 10) n = 10;  // 每批最多 10 条
    std::string user;
    for (int i = 0; i < n; i++) {
        user += "[" + std::to_string(i) + "] ";
        user += g_aiGateQ[i].fromDrop ? "(手工拖入预警)" : "(敏感词命中)";
        user += " 标题:" + g_aiGateQ[i].ti;
        user += " 平台:" + (g_aiGateQ[i].pl.empty() ? "未知" : g_aiGateQ[i].pl);
        if (!g_aiGateQ[i].ur.empty()) user += " 链接:" + g_aiGateQ[i].ur;
        user += "\n";
    }
    std::string sys = "你是舆情预警质量研判专家。每条候选预警请判断是否为值得留存的真实舆情（广告/推广/纯营销/无关内容应剔除），"
                      "并对保留项给出情感与五级严重度研判。严格只输出 JSON 数组（长度与条目数一致，不要其它文字、不要代码围栏），元素格式："
                      "{\"keep\":true或false,\"sentiment\":\"负面/中性/正面\",\"severity\":1到5的整数,\"note\":\"35字内研判要点\"}";
    g_aiGateSeq++;
    g_aiGateStamp = GetTickCount();
    GateLog(std::string("RUN seq=") + std::to_string(g_aiGateSeq) + " n=" + std::to_string(n));
    UpdateGateStatus("⏳ AI 研判中（" + std::to_string(n) + " 条）…", RGB(230, 180, 60));
    ToastMsg("AI 研判中（" + std::to_string(n) + " 条，约 5~30 秒），完成后自动入库…");
    LlmAskAsync(LLM_ALERTGATE, g_aiGateSeq, sys, user);
}
// 更新预警区标题行状态 + panel 研判状态条
static void UpdateGateStatus(const std::string& txt, COLORREF color) {
    g_gateStatus = txt;
    g_gateStatusColor = color;
    g_gateStatusStamp = GetTickCount();
    if (g_alertCap) InvalidateRect(g_alertCap, nullptr, TRUE);
    // panel：工作台/预警管理页顶部状态条同步
    Json st = Json::makeObj();
    st.set("txt", Json::makeStr(txt));
    SendPanel("ai_gate_state", st);
}
// 看门狗：批次发起 45s 仍无完成回调 → 强制按全部有效落库（防 LLM 线程异常卡死永久阻塞队列）
static void AiGateWatchdog() {
    if (!g_aiGateBusy) return;
    if (GetTickCount() - g_aiGateStamp < 45000) return;
    GateLog("WATCHDOG force-flush after 45s");
    AiGateDone(0, false, "", true);
}
static void AiGateDone(int seq, bool ok, const std::string& text, bool force) {
    if (!force && !g_aiGateBusy) return;
    g_aiGateBusy = false;
    if (g_aiGateQ.empty()) return;
    GateLog(std::string("DONE force=") + (force ? "1" : "0") + " ok=" + (ok ? "1" : "0") +
            " textlen=" + std::to_string(text.size()) + " head=" + text.substr(0, 80));
    auto& C = AppCore::inst();
    int n = (int)g_aiGateQ.size();
    if (n > 10) n = 10;
    std::vector<bool> keep(n, true);
    std::vector<std::string> sent(n), note(n);
    std::vector<int> sev(n, 0);
    if (ok) {
        // 解析 JSON 数组（剥 ``` 围栏）
        std::string s2 = text;
        size_t a = s2.find('[');
        size_t b = s2.rfind(']');
        if (a != std::string::npos && b > a) {
            Json j = Json::parse(s2.substr(a, b - a + 1));
            if (j.type == Json::ARR) {
                int m = (int)j.arr.size();
                for (int i = 0; i < n && i < m; i++) {
                    const Json* o = &j.arr[i];
                    if (o->type != Json::OBJ) continue;
                    const Json* kp = o->get("keep");
                    if (kp && (kp->type == Json::BOOL ? !kp->b : kp->num == 0)) keep[i] = false;
                    const Json* sm = o->get("sentiment");
                    if (sm && sm->type == Json::STR) sent[i] = sm->str;
                    const Json* sv = o->get("severity");
                    if (sv && (sv->type == Json::NUM)) sev[i] = (int)sv->num;
                    const Json* no = o->get("note");
                    if (no && no->type == Json::STR) note[i] = no->str;
                }
            }
        }
    }
    int kept = 0, dropped = 0;
    for (int i = 0; i < n; i++) {
        if (!keep[i] && !g_aiGateQ[i].fromDrop) { dropped++; continue; }  // 手工拖入不剔除（用户显式要存的）
        std::string note2 = note[i].empty() ? (g_aiGateQ[i].fromDrop ? "拖入" : "敏感词命中") : note[i];
        std::string senti = sent[i].empty() ? (g_aiGateQ[i].fromDrop ? "负面" : "") : sent[i];
        int lv = (sev[i] >= 1 && sev[i] <= 5) ? sev[i]
                 : ((g_aiGateQ[i].kwSev >= 1 && g_aiGateQ[i].kwSev <= 5) ? g_aiGateQ[i].kwSev : 3);
        int nid = C.addAlert(g_aiGateQ[i].pl, g_aiGateQ[i].ti, g_aiGateQ[i].au, senti, note2, g_aiGateQ[i].ur, lv);
        if (nid > 0) {
            kept++;
            JudgeLogWrite(nid, g_aiGateQ[i].pl, g_aiGateQ[i].ti, senti, lv, note2);  // 门卫研判留痕
            NotifyAlert(g_aiGateQ[i].pl, g_aiGateQ[i].ti, lv);                        // 入库即推送
        }
    }
    g_aiGateQ.erase(g_aiGateQ.begin(), g_aiGateQ.begin() + n);
    GateLog("RESULT kept=" + std::to_string(kept) + " dropped=" + std::to_string(dropped) +
            " remain=" + std::to_string(g_aiGateQ.size()));
    std::string stxt = kept ? ("✅ 有效 " + std::to_string(kept) + " 条已入库") : "已全部剔除（无有效预警）";
    if (dropped) stxt += " · 剔除 " + std::to_string(dropped) + " 条";
    UpdateGateStatus(stxt, RGB(90, 190, 120));
    if (kept) PostMessage(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);
    ToastMsg("AI 研判入库：有效 " + std::to_string(kept) + " 条" + (dropped ? "，剔除 " + std::to_string(dropped) + " 条" : ""));
    if (!g_aiGateQ.empty()) AiGateRun();
}

// ================ AI 研判历史 / 批量研判 / 每日摘要 ================
static void JudgeLogWrite(int alertId, const std::string& pl, const std::string& ti,
                          const std::string& senti, int sev, const std::string& note) {
    AppCore::inst().addJudgeLog(alertId, pl, ti, senti, sev, note, g_llmModel);
}
static void SendJudgeLogList() {
    auto& C = AppCore::inst();
    Json arr = Json::makeArr();
    for (auto& j : C.listJudgeLogs(100)) {
        Json o = Json::makeObj();
        o.set("id", Json::makeNum(j.id));
        o.set("alertId", Json::makeNum(j.alertId));
        o.set("platform", Json::makeStr(j.platform));
        o.set("title", Json::makeStr(j.title));
        o.set("sentiment", Json::makeStr(j.sentiment));
        o.set("severity", Json::makeNum(j.severity));
        o.set("note", Json::makeStr(j.note));
        o.set("model", Json::makeStr(j.model));
        o.set("time", Json::makeStr(j.time));
        arr.push(o);
    }
    Json st = Json::makeObj();
    st.set("items", arr);
    SendPanel("judge_log", st);
}

// ---- 预警推送：新预警入库时登记，WM_TIMER 每秒聚合发出（防批量轰炸） ----
static void NotifyAlert(const std::string& pl, const std::string& ti, int sev) {
    if (!g_notifyOn || !g_hwnd || sev < g_notifyMin) return;
    if (g_notifyPending == 0) { g_notifyTi = ti; g_notifyPl = pl; g_notifySev = sev; }
    g_notifyPending++;
}
static void FlushAlertNotify() {
    if (g_notifyPending <= 0 || !g_hwnd) return;
    NOTIFYICONDATAW nid = {};
    nid.cbSize = sizeof(nid);
    nid.hWnd = g_hwnd;
    nid.uID = 1;
    nid.uFlags = NIF_INFO;
    nid.dwInfoFlags = NIIF_NONE;   // 不画系统大图标（黄三角），只留标题里的 ⚠
    std::wstring title = L"⚠ 新预警（Lv" + std::to_wstring(g_notifySev) + L"）" +
                         (g_notifyPl.empty() ? L"" : L" · " + u8to16(g_notifyPl));
    if (title.size() > 63) title = title.substr(0, 63);
    wcscpy_s(nid.szInfoTitle, title.c_str());
    std::wstring body = u8to16(g_notifyTi);
    if (g_notifyPending > 1) body += L"（等 " + std::to_wstring(g_notifyPending) + L" 条）";
    if (body.size() > 255) body = body.substr(0, 255);
    wcscpy_s(nid.szInfo, body.c_str());
    Shell_NotifyIconW(NIM_MODIFY, &nid);
    MessageBeep(0x30);  // 系统提示音
    g_notifyPending = 0;
}

// ---- AI 批量研判队列 ----
static void BatchJudgeRun();
static void BatchJudgePush(int aid, const std::string& pl, const std::string& ti, const std::string& ur,
                           const std::string& note, const std::string& sent, int sev) {
    g_batchQ.push_back(AiBatchItem{aid, pl, ti, ur, note, sent, sev});
    if (!g_batchBusy) BatchJudgeRun();
}
static void BatchJudgeRun() {
    if (g_batchBusy || g_batchQ.empty()) return;
    g_batchBusy = true;
    int n = (int)g_batchQ.size();
    if (n > 10) n = 10;
    std::string user;
    for (int i = 0; i < n; i++) {
        auto& it = g_batchQ[i];
        user += "[" + std::to_string(i) + "] ";
        user += "平台:" + (it.pl.empty() ? "未知" : it.pl);
        user += " 标题:" + it.ti;
        if (!it.ur.empty()) user += " 链接:" + it.ur;
        if (!it.note.empty()) user += " 现备注:" + it.note;
        user += " 现等级:" + std::to_string((it.sev >= 1 && it.sev <= 5) ? it.sev : 3);
        user += "\n";
    }
    std::string sys = "你是舆情研判专家。对每条预警信息分别给出情感倾向与五级严重度研判（1最低5最高）及研判要点与处置建议。"
                      "严格只输出 JSON 数组（长度与条目数一致，不要其它文字、不要代码围栏），元素格式："
                      "{\"sentiment\":\"负面/中性/正面\",\"severity\":1到5的整数,\"note\":\"80字内研判要点与处置建议\"}";
    g_batchSeq++;
    g_batchStamp = GetTickCount();
    GateLog(std::string("BATCH RUN seq=") + std::to_string(g_batchSeq) + " n=" + std::to_string(n) +
            " remain=" + std::to_string(g_batchQ.size()));
    Json st = Json::makeObj();
    st.set("busy", Json::makeNum(1));
    st.set("n", Json::makeNum((int)g_batchQ.size()));
    st.set("msg", Json::makeStr("AI 批量研判中（共 " + std::to_string(g_batchQ.size()) + " 条，按批 10 条处理）…"));
    SendPanel("ai_batch", st);
    ToastMsg("AI 批量研判中（本批 " + std::to_string(n) + " 条，约 5~30 秒）…");
    LlmAskAsync(LLM_BATCH, g_batchSeq, sys, user);
}
static void BatchJudgeDone(int seq, bool ok, const std::string& text, bool force) {
    if (!force && !g_batchBusy) return;
    g_batchBusy = false;
    if (g_batchQ.empty()) return;
    auto& C = AppCore::inst();
    int n = (int)g_batchQ.size();
    if (n > 10) n = 10;
    std::vector<std::string> sent(n), note(n);
    std::vector<int> sev(n, 0);
    if (ok) {
        std::string s2 = text;
        size_t a = s2.find('[');
        size_t b = s2.rfind(']');
        if (a != std::string::npos && b > a) {
            Json j = Json::parse(s2.substr(a, b - a + 1));
            if (j.type == Json::ARR) {
                int mm = (int)j.arr.size();
                for (int i = 0; i < n && i < mm; i++) {
                    const Json* o = &j.arr[i];
                    if (o->type != Json::OBJ) continue;
                    const Json* sm = o->get("sentiment");
                    if (sm && sm->type == Json::STR) sent[i] = sm->str;
                    const Json* sv = o->get("severity");
                    if (sv && sv->type == Json::NUM) sev[i] = (int)sv->num;
                    const Json* no = o->get("note");
                    if (no && no->type == Json::STR) note[i] = no->str;
                }
            }
        }
    }
    int done = 0, failed = 0;
    for (int i = 0; i < n; i++) {
        if (!ok) { failed++; continue; }  // LLM 未返回 → 不做任何回写/留痕（原值保留，用户可重试）
        auto& it = g_batchQ[i];
        std::string s2 = sent[i].empty() ? (it.sent.empty() ? "中性" : it.sent) : sent[i];
        int v2 = (sev[i] >= 1 && sev[i] <= 5) ? sev[i] : ((it.sev >= 1 && it.sev <= 5) ? it.sev : 3);
        std::string n2 = note[i].empty() ? it.note : note[i];
        if (C.updateAlertJudge(it.aid, s2, n2, v2)) {
            done++;
            JudgeLogWrite(it.aid, it.pl, it.ti, s2, v2, n2.empty() ? "批量研判（未给出要点）" : n2);
        } else failed++;
    }
    g_batchQ.erase(g_batchQ.begin(), g_batchQ.begin() + n);
    GateLog("BATCH RESULT done=" + std::to_string(done) + " failed=" + std::to_string(failed) +
            " remain=" + std::to_string(g_batchQ.size()) + (ok ? "" : " llm-fail"));
    std::string msg;
    if (!ok) msg = "AI 批量研判失败（" + std::to_string(n) + " 条未处理，原值保留）";
    else msg = "批量研判完成 " + std::to_string(done) + " 条" + (failed ? "（" + std::to_string(failed) + " 条不存在）" : "");
    Json bj = Json::makeObj();
    bj.set("busy", Json::makeNum(0));
    bj.set("n", Json::makeNum(0));
    bj.set("msg", Json::makeStr(msg));
    SendPanel("ai_batch", bj);
    if (!ok) ToastMsg(msg + "：" + (text.empty() ? "接口无返回" : text.substr(0, 120)));
    else ToastMsg(msg);
    PostMessage(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);
    PushState();
    if (!g_batchQ.empty()) BatchJudgeRun();
}
// 批量研判看门狗：60s 无完成回调 → 强制收尾（防 LLM 线程异常卡死队列）
static void BatchJudgeWatchdog() {
    if (!g_batchBusy) return;
    if (GetTickCount() - g_batchStamp < 60000) return;
    GateLog("BATCH WATCHDOG force-finish after 60s");
    BatchJudgeDone(0, false, "", true);
}

// ---- 每日预警摘要（LLM 总览今日预警 → 结果展示 + 入研判历史） ----
static void SummaryDone(bool ok, const std::string& text) {
    Json o = Json::makeObj();
    if (!ok || text.empty()) {
        o.set("err", Json::makeStr("每日摘要生成失败（请检查大模型配置/网络）：" + text.substr(0, 120)));
    } else {
        o.set("text", Json::makeStr(text));
        JudgeLogWrite(0, "", "每日预警摘要", "", 0, text);
    }
    SendPanel("daily_done", o);
}
static void DailySummaryRun() {
    auto& C = AppCore::inst();
    SYSTEMTIME stt;
    GetLocalTime(&stt);
    char tbuf[16];
    sprintf_s(tbuf, "%04d-%02d-%02d", stt.wYear, stt.wMonth, stt.wDay);
    std::string today(tbuf);
    std::vector<Alert> td;
    for (auto& a : C.listAlerts())
        if (a.time.compare(0, 10, today) == 0) td.push_back(a);
    if (td.empty()) { ToastMsg("今日暂无预警信息，无需生成摘要"); return; }
    std::string user = "请对今日（" + today + "）的 " + std::to_string(td.size()) + " 条预警生成每日预警摘要：\n";
    int cnt = 0;
    for (auto& al : td) {
        if (cnt >= 40) { user += "...(其余略)\n"; break; }
        cnt++;
        user += "- [" + std::to_string(al.severity) + "级] " + (al.platform.empty() ? "未知平台" : al.platform) + " " + al.title;
        if (!al.note.empty()) user += "（" + al.note + "）";
        user += "\n";
    }
    std::string sys = "你是资深舆情分析师。请基于上述今日预警信息输出每日预警摘要，要求：1) 用一句话概括今日总体舆情态势；"
                      "2) 列出现最值得关注的预警（每条：平台+标题+一句研判+建议动作）；3) 末尾给出总体处置建议。"
                      "全文 600 字以内，纯文字输出，不要 Markdown 标题、列表符号或代码围栏。";
    LlmAskAsync(LLM_SUMMARY, 0, sys, user);
    ToastMsg("每日预警摘要生成中…（今日 " + std::to_string(td.size()) + " 条预警）");
}

// 剥除 ```json 围栏等非 JSON 前缀
static std::string StripFence(const std::string& in) {
    std::string s2 = in;
    size_t a = s2.find('{');
    size_t b = s2.rfind('}');
    if (a != std::string::npos && b != std::string::npos && b > a) return s2.substr(a, b - a + 1);
    return s2;
}
static void JudgeAlertDone(int alertId, bool ok, const std::string& text) {
    auto& C = AppCore::inst();
    if (!ok || text.empty()) { ToastMsg("AI 研判失败：" + text.substr(0, 120)); return; }
    std::string apl, ati;
    for (auto& al : C.listAlerts())
        if (al.id == alertId) { apl = al.platform; ati = al.title; break; }
    std::string clean = StripFence(text);
    Json j = Json::parse(clean);
    if (j.type != Json::OBJ) { ToastMsg("AI 研判输出无法解析"); return; }
    std::string senti, note;
    int sev = 3;
    if (const Json* g = j.get("sentiment")) senti = g->str;
    if (const Json* g = j.get("severity")) sev = (int)g->num;
    if (const Json* g = j.get("note")) note = g->str;
    if (senti.empty()) senti = "中性";
    if (note.empty()) note = text.substr(0, 200);
    if (sev < 1 || sev > 5) sev = 3;
    if (C.updateAlertJudge(alertId, senti, note, sev)) {
        JudgeLogWrite(alertId, apl, ati, senti, sev, note);  // 单条研判留痕
        ToastMsg("AI 研判完成：情感=" + senti + " 等级=" + std::to_string(sev));
        RefreshAlertList();
        PushState();
    }
}
static void AnalyzeDone(int id, bool ok, const std::string& text) {
    if (!ok || text.empty()) {
        SendPanel("ai_analysis", Json::makeObj());  // panel 显示错误态由空 text 区分？用空对象带 msg
        Json e = Json::makeObj();
        e.set("err", Json::makeStr("AI 分析失败（请检查大模型配置）：" + text.substr(0, 120)));
        SendPanel("ai_analysis", e);
        return;
    }
    Json o = Json::makeObj();
    o.set("text", Json::makeStr(text));
    SendPanel("ai_analysis", o);
}

// URL → 平台猜测（导入收藏夹用；未识别留空走通用）

// ---------------- 任务执行（打开平台 → [搜索关键词] → 拟人下滑采集入库） ----------------
static std::string g_taskKw, g_taskPlat, g_taskMode;
static int g_taskId = 0, g_taskTabId = 0;
static bool g_taskFallbackUsed = false;

static std::string UrlEncodeU8(const std::string& s) {
    static const char* hex = "0123456789ABCDEF";
    std::string out;
    for (unsigned char c : s) {
        if ((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') ||
            c == '-' || c == '_' || c == '.' || c == '~') out.push_back((char)c);
        else { out.push_back('%'); out.push_back(hex[c >> 4]); out.push_back(hex[c & 15]); }
    }
    return out;
}

// 平台搜索结果页 URL（搜索框注入失败时的兜底）
static std::string SearchUrlFor(const std::string& plat, const std::string& kw) {
    if (kw.empty()) return "";
    std::string q = UrlEncodeU8(kw);
    if (plat == "douyin")      return "https://www.douyin.com/search/" + q;
    if (plat == "bilibili")    return "https://search.bilibili.com/all?keyword=" + q;
    if (plat == "weibo")       return "https://s.weibo.com/weibo?q=" + q;
    if (plat == "xiaohongshu") return "https://www.xiaohongshu.com/search_result?keyword=" + q;
    if (plat == "toutiao")     return "https://so.toutiao.com/search?keyword=" + q;
    if (plat == "zhihu")       return "https://www.zhihu.com/search?type=content&q=" + q;
    if (plat == "kuaishou")    return "https://www.kuaishou.com/search/video?searchKey=" + q;
    if (plat == "baidu")       return "https://www.baidu.com/s?wd=" + q;
    if (plat == "tieba")       return "https://tieba.baidu.com/f/search/res?qw=" + q;
    return "";
}

// JS 单引号字符串转义
static std::string JsQuote(const std::string& s) {
    std::string o = "'";
    for (char c : s) {
        if (c == '\\') o += "\\\\";
        else if (c == '\'') o += "\\'";
        else if (c == '\n' || c == '\r' || c == '\t') o += ' ';
        else o += c;
    }
    return o + "'";
}

// 首页搜索框注入脚本（多选择器 + 原生 setter + Enter + 搜索按钮兜底），返回 'OK'/'NOSEARCH'
static std::wstring BuildSearchJs(const std::string& kw) {
    std::string js =
        "(()=>{try{const kw=" + JsQuote(kw) + ";"
        "const sels=['input[data-e2e=\"searchbar-input\"]','input[type=search]','input[placeholder*=\"搜索\"]','input[placeholder*=\"搜\"]',"
        "'input[name=q]','input[name=keyword]','input[aria-label*=\"搜索\"]','#searchbox input','.search-input input','input#kw',"
        "'input[placeholder*=\"Search\"]','input[aria-label*=\"Search\"]'];"
        "let el=null;for(const s of sels){const n=document.querySelector(s);if(n&&n.offsetParent!==null){el=n;break;}}"
        "if(!el){const all=[...document.querySelectorAll('input')];el=all.find(x=>x.offsetParent!==null&&/search|搜索|搜/i.test((x.placeholder||'')+(x.name||'')+(x.id||'')))||null;}"
        "if(!el)return 'NOSEARCH';"
        "el.focus();"
        "const setter=Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype,'value').set;"
        "setter.call(el,kw);"
        "el.dispatchEvent(new Event('input',{bubbles:true}));"
        "el.dispatchEvent(new Event('change',{bubbles:true}));"
        "[['keydown'],['keypress'],['keyup']].forEach(a=>el.dispatchEvent(new KeyboardEvent(a[0],{key:'Enter',code:'Enter',keyCode:13,which:13,bubbles:true,cancelable:true})));"
        "const btns=['[data-e2e=\"searchbar-button\"]','button[type=submit]','.search-btn','.nav-search-btn','[class*=search] button'];"
        "for(const b of btns){const n=document.querySelector(b);if(n&&n.offsetParent!==null){n.click();break;}}"
        "return 'OK';}catch(e){return 'ERR:'+e.message;}})();";
    return u8to16(js);
}

// 任务执行器（原「自动浏览引擎」唯一仍需要的部分）：
// 每秒下滑一屏，滚动到底自动回到页顶形成循环；每 3 拍提取一次当前页。
// 信息流开启时正文由内容采集器（content_snap/content_inc）持续追加，这里只负责"翻动"。
static bool g_taskBusy = false;      // 任务执行中（同一时刻只允许一个任务标签在跑）
static int g_taskTicks = 0;
static const int kTaskMaxTicks = 300;   // 单次任务上限 300 拍（5 分钟）

static const wchar_t* kTaskScrollJs =
    L"(() => { const d=document.documentElement;"
    L" if (innerHeight + scrollY >= d.scrollHeight - 80) window.scrollTo({top:0,behavior:'auto'});"
    L" else window.scrollBy({top: innerHeight*0.75, behavior:'smooth'}); return true; })()";

static void TaskScrollStop(const char* why) {
    g_taskBusy = false;
    KillTimer(g_hwnd, ID_TASK_SCROLL_TIMER);
    MobileDebug(why ? why : "task: stop");
}

// 按标签 id 找任务标签（不依赖 ActiveTab：用户切去看别的页面时任务不应被打断）
static BrowserTab* TaskTabById(int id) {
    if (id <= 0) return nullptr;
    for (auto& t : g_tabs) if (t.id == id && t.webview) return &t;
    return nullptr;
}

static void TaskScrollTick() {
    if (!g_taskBusy) { KillTimer(g_hwnd, ID_TASK_SCROLL_TIMER); return; }
    BrowserTab* t = TaskTabById(g_taskTabId);
    if (!t) { TaskScrollStop("task: tab gone, stop"); return; }
    if (++g_taskTicks > kTaskMaxTicks) { TaskScrollStop("task: max ticks reached, stop"); return; }
    t->webview->ExecuteScript(kTaskScrollJs, nullptr);
    if (g_taskTicks % 3 == 0) {                 // 每 3 拍提取一次（滚动加载后的新内容）
        g_extractPlatform = g_taskPlat;
        g_extractCb = OnExtractResult;
        ExtractFromPage(t->webview.Get());
    }
}

static void StartTaskBrowse() {
    KillTimer(g_hwnd, ID_TASK_START_TIMER);
    auto& C = AppCore::inst();
    if (g_taskBusy) return;
    C.storePosts = true;   // 采集任务必须入库（避免"刷不到信息"）
    g_taskBusy = true;
    g_taskTicks = 0;
    SetTimer(g_hwnd, ID_TASK_SCROLL_TIMER, 1000, nullptr);
    ToastMsg("任务执行中：" + g_taskPlat + (g_taskMode == "search" ? (" · 搜索「" + g_taskKw + "」") : " · 信息流") +
             " → 自动下滑采集（实时入库）");
    MobileDebug("task: scroll started");
}

// 页面加载后：搜索模式注入关键词；随后开始拟人下滑采集
static void TaskInjectStep() {
    KillTimer(g_hwnd, ID_TASK_INJECT_TIMER);
    BrowserTab* t = ActiveTab();
    if (!t || !t->webview) { MobileDebug("task: no active tab"); return; }
    if (g_taskMode == "search" && !g_taskKw.empty()) {
        t->webview->ExecuteScript(BuildSearchJs(g_taskKw).c_str(),
            Make<ScriptHandler>([](HRESULT hr, const std::wstring& res) {
                std::string r = u16to8(res);
                MobileDebug(("task: search inject -> " + r).c_str());
                if (r.find("OK") == std::string::npos && !g_taskFallbackUsed) {
                    g_taskFallbackUsed = true;
                    std::string u = SearchUrlFor(g_taskPlat, g_taskKw);
                    if (!u.empty() && ActiveTab() && ActiveTab()->webview) {
                        ActiveTab()->webview->Navigate(u8to16(u).c_str());
                        MobileDebug(("task: search fallback -> " + u).c_str());
                    }
                }
            }).Get());
        SetTimer(g_hwnd, ID_TASK_START_TIMER, 7000, nullptr);  // 等结果页渲染
        MobileDebug("task: injected, waiting results");
    } else {
        StartTaskBrowse();
    }
}

// 启动一个任务：打开平台首页（+搜索）→ 下滑采集
static void StartTask(int id) {
    auto& C = AppCore::inst();
    Task found; bool ok = false;
    for (auto& t : C.listTasks()) if (t.id == id) { found = t; ok = true; break; }
    if (!ok) return;
    if (g_taskBusy) { ToastMsg("已有任务在执行，本次任务将稍后执行"); return; }
    g_taskId = found.id; g_taskPlat = found.platform; g_taskMode = found.mode; g_taskKw = found.keyword;
    g_taskFallbackUsed = false;
    std::string home = platformHomeUrl(found.platform);
    if (home.empty()) home = SearchUrlFor(found.platform, found.keyword);
    if (home.empty()) { ToastMsg("任务执行失败：该平台暂不支持"); return; }
    // 关闭上一轮任务标签，避免标签堆积
    for (size_t i = 0; i < g_tabs.size(); i++) {
        if (g_tabs[i].id == g_taskTabId) { CloseTab((int)i); break; }
    }
    C.activePlatform = found.platform;
    CreateTab(u8to16(home), found.platform);
    if (!g_tabs.empty()) g_taskTabId = g_tabs.back().id;
    SetConsoleMode(false);   // 切浏览模式，确保页面真实渲染与采集
    C.runTask(found.id);     // 计数 + last_run
    PushState();
    ToastMsg("任务启动：" + found.name + "（" + found.platform + "）→ 打开首页" +
             (found.mode == "search" && !found.keyword.empty() ? "，稍后输入关键词「" + found.keyword + "」" : ""));
    MobileDebug(("task: start id=" + std::to_string(found.id) + " plat=" + found.platform +
                 " mode=" + found.mode + " kw=" + found.keyword).c_str());
    SetTimer(g_hwnd, ID_TASK_INJECT_TIMER, 6000, nullptr);
}

// ---------------- 面板命令处理 ----------------
// 预置「涉军搜索词」：点击工具栏 🖱 时轮流放进剪贴板，便于 Ctrl+V 填网页搜索框
// 注意：这里只放「纯词」（不含 ; | ! 运算符），组合规则请到 监控设置·敏感词库 维护
static const char* kSensPresets[] = {
    "军队","解放军","退役军人","军演","军事演习","国防","军费","征兵","军属","武警",
    "火箭军","航母","核潜艇","歼-20","运-20","东风-41","导弹","军工厂","军事基地","台海",
    "南海","边境冲突","军售","美军","北约","瓦格纳","军事情报","泄密","间谍","军人维权",
    "军转干部","优抚","军民融合","军工企业","特战","空降兵","海军陆战队","战区","集团军",
    "实弹射击","战备巡航","绕台","军机坠毁","演习事故","军车事故","部队腐败","军官落马",
};
static const int kSensPresetN = (int)(sizeof(kSensPresets) / sizeof(kSensPresets[0]));

// 统一分隔符解析：; ； | \n 都视为分隔（用户要求分号分隔，旧数据仍兼容）
static void SplitSensWords(const std::string& raw, std::vector<std::string>& out) {
    out.clear();
    std::string cur;
    for (size_t i = 0; i < raw.size();) {
        unsigned char c = (unsigned char)raw[i];
        bool sep = (c == '|' || c == '\n' || c == '\r' || c == ';');
        int skip = 1;
        if (!sep && c == 0xEF && i + 2 < raw.size()) {          // 全角；＝ E2 80 90 附近，实际 EF BC 9B
            if ((unsigned char)raw[i + 1] == 0xBC && (unsigned char)raw[i + 2] == 0x9B) { sep = true; skip = 3; }
            else if ((unsigned char)raw[i + 1] == 0xBD && (unsigned char)raw[i + 2] == 0x9C) { sep = true; skip = 3; }  // ｜
        }
        if (sep) {
            while (!cur.empty() && (cur.back() == ' ' || cur.back() == '\t')) cur.pop_back();
            size_t b = cur.find_first_not_of(" \t");
            if (b == std::string::npos) cur.clear(); else cur = cur.substr(b);
            if (!cur.empty()) out.push_back(cur);
            cur.clear();
            i += skip;
        } else { cur += raw[i]; i++; }
    }
    while (!cur.empty() && (cur.back() == ' ' || cur.back() == '\t')) cur.pop_back();
    if (!cur.empty()) out.push_back(cur);
}

static std::string JoinSensWords();   // 定义见 RbLoadSensWords 之后
// 面板展示用：每行一个（只读展示；保存时按分号/换行都能解析）
static std::string JoinSensWords() {
    std::string s;
    for (auto& w : g_sensWords) s += (s.empty() ? "" : "\n") + w;
    return s;
}

static void BmmEditDialog(const Bookmark* existing, int parentId);   // 书签编辑对话框（定义在后）

// ==================== 自绘右键菜单（MEBMenu） ====================
// 复用原有 CreatePopupMenu 组好的项（业务逻辑零改动），只把「显示」换成自绘：
// 圆角卡片 + hover 药丸 + 分隔线 + 灰化项，与工作台/收藏夹弹窗同一套视觉。
struct MeMenuItem { std::wstring text; int id; bool enabled; bool sep; };
static std::vector<MeMenuItem> g_meItems;
static int  g_meHot = -1, g_meResult = 0;
static bool g_meDone = false;
static HWND g_meWnd = nullptr;
static RECT g_meRc = { 0, 0, 0, 0 };
static const int MEMENU_ROWH = 28, MEMENU_PAD = 6;

static void MeMenuFromHMENU(HMENU m, std::vector<MeMenuItem>& out) {
    out.clear();
    int cnt = GetMenuItemCount(m);
    for (int i = 0; i < cnt; i++) {
        UINT st = GetMenuState(m, i, MF_BYPOSITION);
        if (st == (UINT)-1) continue;
        MeMenuItem it{};
        if (st & MF_SEPARATOR) { it.sep = true; it.id = 0; it.enabled = false; out.push_back(it); continue; }
        wchar_t buf[256] = {};
        GetMenuStringW(m, i, buf, 255, MF_BYPOSITION);
        it.text = buf;
        it.id = (int)GetMenuItemID(m, i);
        it.enabled = (st & (MF_GRAYED | MF_DISABLED)) == 0;
        out.push_back(it);
    }
}


// ==================== 自绘菜单项（MF_OWNERDRAW）：系统管输入，我们管画 ====================
static std::map<UINT, std::wstring> g_owText;      // itemID → 文案（菜单销毁后清空）
static HBRUSH g_owMenubg = nullptr;                // 弹出菜单外围底色
static COLORREF g_owMenubgCol = 0xFFFFFFFF;        // 该画刷对应的颜色（切主题后重建）
static void OwClear() { g_owText.clear(); }

static void OwEnsureBrush() {
    if (!g_owMenubg || g_owMenubgCol != g_chromeActive) {
        if (g_owMenubg) DeleteObject(g_owMenubg);
        g_owMenubg = CreateSolidBrush(g_chromeActive);
        g_owMenubgCol = g_chromeActive;
    }
}

// 追加一个自绘菜单项（enabled=false → 灰化）
static void AppendOwned(HMENU m, int id, const wchar_t* text, bool enabled = true, bool checked = false) {
    g_owText[(UINT)id] = text;
    UINT fl = MF_OWNERDRAW;
    if (!enabled) fl |= MF_GRAYED;
    if (checked)  fl |= MF_CHECKED;
    AppendMenuW(m, fl, (UINT_PTR)id, (LPCWSTR)(ULONG_PTR)id);
    StyleMenu(m);                       // 每个菜单都设主题底色（覆盖所有弹出点，幂等）
}

// 菜单外围底色跟主题一致（消除系统灰边）
static void StyleMenu(HMENU m) {
    OwEnsureBrush();
    MENUINFO mi = { sizeof(mi) };
    mi.fMask = MIM_BACKGROUND | MIM_APPLYTOSUBMENUS;
    mi.hbrBack = g_owMenubg;
    SetMenuInfo(m, &mi);
}

static bool OwnedMenuMeasure(LPMEASUREITEMSTRUCT mis) {
    if (!mis || mis->CtlType != ODT_MENU) return false;
    auto it = g_owText.find((UINT)mis->itemID);
    if (it == g_owText.end()) return false;
    HDC dc = GetDC(g_hwnd ? g_hwnd : GetActiveWindow());
    HFONT of = (HFONT)SelectObject(dc, GetFontBm());
    SIZE sz = {};
    GetTextExtentPoint32W(dc, it->second.c_str(), (int)it->second.size(), &sz);
    SelectObject(dc, of);
    ReleaseDC(g_hwnd, dc);
    mis->itemWidth = sz.cx + D(64);      // 左右内边距
    mis->itemHeight = D(30);
    return true;
}

static bool OwnedMenuDraw(LPDRAWITEMSTRUCT dis) {
    if (!dis || dis->CtlType != ODT_MENU) return false;
    auto it = g_owText.find((UINT)dis->itemID);
    if (it == g_owText.end()) return false;
    HDC dc = dis->hDC;
    RECT r = dis->rcItem;
    bool sel = (dis->itemState & ODS_SELECTED) != 0;
    bool grey = (dis->itemState & (ODS_GRAYED | ODS_DISABLED)) != 0;
    OwEnsureBrush();
    FillRect(dc, &r, g_owMenubg);
    if (sel) {
        int pad = D(2);
        HRGN hr = CreateRoundRectRgn(r.left + D(4), r.top + pad, r.right - D(4), r.bottom - pad, D(10), D(10));
        HBRUSH hb = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 8));
        FillRgn(dc, hr, hb);
        DeleteObject(hb);
        DeleteObject(hr);
    }
    SetBkMode(dc, TRANSPARENT);
    SetTextColor(dc, grey ? BlendCol(g_chromeTextOn, g_chromeActive, 55) : g_chromeTextOn);
    HFONT of = (HFONT)SelectObject(dc, GetFontBm());
    RECT tr = r;
    tr.left += D(16);
    if (dis->itemState & ODS_CHECKED) {      // 勾选项：左侧画 ✓
        RECT cr = { r.left + D(6), r.top, r.left + D(20), r.bottom };
        DrawTextW(dc, L"\x2713", -1, &cr, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        tr.left += D(14);
    }
    tr.right -= D(12);
    DrawTextW(dc, it->second.c_str(), -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
    SelectObject(dc, of);
    return true;
}

static LRESULT CALLBACK MeMenuProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_ERASEBKGND: return 1;
    case WM_PAINT: {
        PAINTSTRUCT ps2;
        HDC dc0 = BeginPaint(h, &ps2);
        RECT rc; GetClientRect(h, &rc);
        ChromeBuf cb; cb.begin(dc0, rc);
        HDC dc = cb.mem;
        {   HRGN rr = CreateRoundRectRgn(0, 0, rc.right + 1, rc.bottom + 1, D(18), D(18));
            HBRUSH bb = CreateSolidBrush(g_chromeActive);
            FillRgn(dc, rr, bb); DeleteObject(bb); DeleteObject(rr);
            HPEN pen = CreatePen(PS_SOLID, max(1, D(1)), g_themeSep);
            HPEN op = (HPEN)SelectObject(dc, pen);
            HBRUSH ob = (HBRUSH)SelectObject(dc, GetStockObject(NULL_BRUSH));
            RoundRect(dc, 0, 0, rc.right - 1, rc.bottom - 1, D(18), D(18));
            SelectObject(dc, op); SelectObject(dc, ob); DeleteObject(pen);
        }
        SetBkMode(dc, TRANSPARENT);
        int y = D(MEMENU_PAD), rowH = D(MEMENU_ROWH);
        HFONT of = (HFONT)SelectObject(dc, GetFontBm());
        for (int i = 0; i < (int)g_meItems.size(); i++) {
            const MeMenuItem& it = g_meItems[i];
            if (it.sep) {
                HPEN sp = CreatePen(PS_SOLID, max(1, D(1)), g_themeSep);
                HPEN op = (HPEN)SelectObject(dc, sp);
                MoveToEx(dc, D(MEMENU_PAD) + D(6), y + D(4), nullptr);
                LineTo(dc, rc.right - D(MEMENU_PAD) - D(6), y + D(4));
                SelectObject(dc, op); DeleteObject(sp);
                y += D(9);
                continue;
            }
            RECT r = { D(MEMENU_PAD), y, rc.right - D(MEMENU_PAD), y + rowH };
            if (i == g_meHot && it.enabled) {
                HRGN hr = CreateRoundRectRgn(r.left, r.top + D(1), r.right, r.bottom - D(1), D(10), D(10));
                HBRUSH hb = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 8));
                FillRgn(dc, hr, hb); DeleteObject(hb); DeleteObject(hr);
            }
            SetTextColor(dc, it.enabled ? g_chromeTextOn : BlendCol(g_chromeTextOn, g_chromeActive, 55));
            RECT tr = r; tr.left += D(12);
            DrawTextW(dc, it.text.c_str(), -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE);
            y += rowH;
        }
        SelectObject(dc, of);
        cb.end();
        EndPaint(h, &ps2);
        return 0;
    }
    case WM_MOUSEMOVE: {
        int y = GET_Y_LPARAM(l);
        int rowH = D(MEMENU_ROWH), pad = D(MEMENU_PAD);
        int hot = -1, cur = pad;
        for (int i = 0; i < (int)g_meItems.size(); i++) {
            int hh = g_meItems[i].sep ? D(9) : rowH;
            if (y >= cur && y < cur + hh) { hot = g_meItems[i].sep ? -1 : i; break; }
            cur += hh;
        }
        if (hot != g_meHot) { g_meHot = hot; InvalidateRect(h, nullptr, FALSE); }
        return 0;
    }
    case WM_LBUTTONUP: {
        int idx = -1, cur = D(MEMENU_PAD), y = GET_Y_LPARAM(l);
        for (int i = 0; i < (int)g_meItems.size(); i++) {
            int hh = g_meItems[i].sep ? D(9) : D(MEMENU_ROWH);
            if (y >= cur && y < cur + hh) { idx = i; break; }
            cur += hh;
        }
        if (idx >= 0 && !g_meItems[idx].sep && g_meItems[idx].enabled) {
            g_meResult = g_meItems[idx].id;
            g_meDone = true;
        } else if (idx < 0) {
            g_meResult = 0; g_meDone = true;
        }
        return 0;
    }
    case WM_RBUTTONUP: g_meResult = 0; g_meDone = true; return 0;
    case WM_KEYDOWN:
        if (w == VK_ESCAPE) { g_meResult = 0; g_meDone = true; }
        else if (w == VK_DOWN || w == VK_UP) {
            int dir = (w == VK_DOWN) ? 1 : -1;
            int i = g_meHot;
            for (int k = 0; k < (int)g_meItems.size(); k++) {
                i += dir;
                if (i < 0) i = (int)g_meItems.size() - 1;
                if (i >= (int)g_meItems.size()) i = 0;
                if (!g_meItems[i].sep && g_meItems[i].enabled) break;
            }
            g_meHot = i; InvalidateRect(h, nullptr, FALSE);
        } else if (w == VK_RETURN) {
            if (g_meHot >= 0 && g_meHot < (int)g_meItems.size() && g_meItems[g_meHot].enabled) {
                g_meResult = g_meItems[g_meHot].id; g_meDone = true;
            }
        }
        return 0;
    case WM_ACTIVATE:
        if (LOWORD(w) == WA_INACTIVE) { g_meResult = 0; g_meDone = true; }
        return 0;
    }
    return DefWindowProcW(h, m, w, l);
}

// 显示自绘菜单并返回选中 id（0=取消）。pt 为屏幕坐标锚点（菜单左上角附近）
static int MeMenuRun(std::vector<MeMenuItem> items, POINT pt) {
    if (items.empty()) return 0;
    static bool clsReg = false;
    if (!clsReg) {
        WNDCLASSEXW wc = { sizeof(wc) };
        wc.lpfnWndProc = MeMenuProc;
        wc.hInstance = GetModuleHandleW(nullptr);
        wc.lpszClassName = L"MEBMenu";
        wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
        RegisterClassExW(&wc);
        clsReg = true;
    }
    g_meItems = items; g_meHot = -1; g_meResult = 0; g_meDone = false;
    // 尺寸
    HDC sdc = GetDC(g_hwnd);
    HFONT of = (HFONT)SelectObject(sdc, GetFontBm());
    int maxW = D(120), rows = 0, seps = 0;
    for (auto& it : items) {
        if (it.sep) { seps++; continue; }
        rows++;
        SIZE sz = {};
        GetTextExtentPoint32W(sdc, it.text.c_str(), (int)it.text.size(), &sz);
        if (sz.cx + D(38) > maxW) maxW = sz.cx + D(38);
    }
    SelectObject(sdc, of);
    ReleaseDC(g_hwnd, sdc);
    int w = min(maxW, D(420));
    int h = D(MEMENU_PAD * 2) + rows * D(MEMENU_ROWH) + seps * D(9) + D(2);
    MONITORINFO mi = { sizeof(mi) };
    GetMonitorInfoW(MonitorFromPoint(pt, MONITOR_DEFAULTTONEAREST), &mi);
    int x = pt.x, y = pt.y;
    if (x + w > mi.rcWork.right) x = mi.rcWork.right - w - D(4);
    if (y + h > mi.rcWork.bottom) y = pt.y - h;
    if (y < mi.rcWork.top) y = mi.rcWork.top + D(4);
    if (x < mi.rcWork.left) x = mi.rcWork.left + D(4);
    g_meWnd = CreateWindowExW(WS_EX_TOOLWINDOW | WS_EX_TOPMOST, L"MEBMenu", L"", WS_POPUP,
                              x, y, w, h, g_hwnd, nullptr, GetModuleHandleW(nullptr), nullptr);
    if (!g_meWnd) return 0;
    HRGN rg = CreateRoundRectRgn(0, 0, w + 1, h + 1, D(18), D(18));
    SetWindowRgn(g_meWnd, rg, TRUE);
    ShowWindow(g_meWnd, SW_SHOWNA);
    InvalidateRect(g_meWnd, nullptr, FALSE);
    UpdateWindow(g_meWnd);
    SetCapture(g_meWnd);
    SetFocus(g_meWnd);
    // ---- 轮询驱动：不依赖捕获/消息路由（曾出现「菜单弹出但点不中」）----
    bool prevDown = (GetAsyncKeyState(VK_LBUTTON) & 0x8000) != 0;
    while (!g_meDone) {
        MSG msg;
        while (PeekMessageW(&msg, nullptr, 0, 0, PM_REMOVE)) {
            if (msg.message == WM_QUIT) { g_meResult = 0; g_meDone = true; break; }
            TranslateMessage(&msg);
            DispatchMessageW(&msg);
        }
        if (g_meDone) break;
        if (GetAsyncKeyState(VK_ESCAPE) & 0x8000) { g_meResult = 0; break; }
        POINT cp; GetCursorPos(&cp);
        RECT wr; GetWindowRect(g_meWnd, &wr);
        bool inside = (cp.x >= wr.left && cp.x < wr.right && cp.y >= wr.top && cp.y < wr.bottom);
        int idx = -1;
        if (inside) {
            int yy = cp.y - wr.top, cur = D(MEMENU_PAD);
            for (int i = 0; i < (int)g_meItems.size(); i++) {
                int hh = g_meItems[i].sep ? D(9) : D(MEMENU_ROWH);
                if (yy >= cur && yy < cur + hh) {
                    if (!g_meItems[i].sep && g_meItems[i].enabled) idx = i;
                    break;
                }
                cur += hh;
            }
        }
        if (idx != g_meHot) { g_meHot = idx; InvalidateRect(g_meWnd, nullptr, FALSE); }
        bool down = (GetAsyncKeyState(VK_LBUTTON) & 0x8000) != 0;
        if (down && !prevDown && !inside) { g_meResult = 0; break; }      // 按在外侧 → 取消
        if (!down && prevDown) {                                          // 抬起 → 命中判定
            g_meResult = (inside && idx >= 0) ? g_meItems[idx].id : 0;
            break;
        }
        prevDown = down;
        Sleep(8);
    }
    if (GetCapture() == g_meWnd) ReleaseCapture();
    DestroyWindow(g_meWnd);
    g_meWnd = nullptr;
    return g_meResult;
}
// 由 HMENU 直接弹出（业务代码仍用 CreatePopupMenu，视觉已自绘）
static int MeMenuRunFrom(HMENU m, POINT pt) {
    std::vector<MeMenuItem> items;
    MeMenuFromHMENU(m, items);
    return MeMenuRun(items, pt);
}

// ==================== 收藏夹子文件夹下拉（自绘 Material 弹窗） ====================
// 替代原生的 TrackPopupMenu：圆角卡片 + hover 药丸 + favicon + 子文件夹箭头，
// 支持条目右键菜单与弹窗内拖动排序（写回 bookmarks.sort）。
// 说明：Chrome 是"多层子菜单并列"，此处用「单窗 + 返回行」的等价交互，实现更稳。
static HWND g_bmPopWnd = nullptr;
static int  g_bmPopFolder = 0;                       // 当前展示的文件夹 id（0=顶级收藏栏根）
static std::vector<Bookmark> g_bmPopItems;           // 当前层子项（按 sort 排好）
static int  g_bmPopHot = -1;                         // hover / 键盘选中行（-1 无）
static int  g_bmPopDragFrom = -1, g_bmPopDropAt = -1;// 拖动源 / 插入位置
static bool g_bmPopDragging = false;
static POINT g_bmPopDownPt = { 0, 0 };
static RECT g_bmPopRc = { 0, 0, 0, 0 };
static int  g_bmPopTop = 0;                          // 内容区首个条目在客户区的 y
static std::vector<int> g_bmPopStack;                // 进入子文件夹的导航栈（空=当前即入口文件夹）
static std::vector<int> g_bmPopListIds;               // 列表模式：显式 id 列表（» 溢出菜单用）
static bool g_bmPopListMode = false;
static bool g_bmPopMenuOpen = false;   // 弹窗内正在弹自绘菜单：此时失焦/失活不得关弹窗

static const int BMPOP_ROWH = 30;      // 行高（设计像素）
static const int BMPOP_PAD  = 6;       // 内边距
static bool BmPopIsTop() { return g_bmPopStack.empty(); }   // 未进入子文件夹 = 顶层（不显示返回行）
static int  BmPopHeadRows() { return BmPopIsTop() ? 0 : 1; }   // 非顶级多一行「返回上级」

static void BmPopLoad() {
    g_bmPopItems.clear();
    auto all = AppCore::inst().listBookmarks();
    if (g_bmPopListMode) {                       // 列表模式：按给定 id 顺序
        for (int id : g_bmPopListIds)
            for (auto& b : all) if (b.id == id) { g_bmPopItems.push_back(b); break; }
        for (auto& b : g_bmPopItems) if (!b.isFolder) EnsureIcon(b.id);
        return;
    }
    for (auto& b : all) if (b.parentId == g_bmPopFolder) g_bmPopItems.push_back(b);
    std::sort(g_bmPopItems.begin(), g_bmPopItems.end(), [](const Bookmark& a, const Bookmark& b) {
        if (a.sort != b.sort) return a.sort < b.sort;
        return a.id < b.id;
    });
    for (auto& b : g_bmPopItems) if (!b.isFolder) EnsureIcon(b.id);   // 只读本地缓存
}

static void BmPopHide();

static void BmPopSize(POINT anchor) {
    HDC sdc = GetDC(g_hwnd);
    HFONT of = (HFONT)SelectObject(sdc, GetFontBm());
    int maxW = D(160);
    for (auto& b : g_bmPopItems) {
        SIZE sz = {};
        std::wstring nm = u8to16(b.name);
        GetTextExtentPoint32W(sdc, nm.c_str(), (int)nm.size(), &sz);
        if (sz.cx + D(26 + 18 + 34) > maxW) maxW = sz.cx + D(26 + 18 + 34);
    }
    SelectObject(sdc, of);
    ReleaseDC(g_hwnd, sdc);
    int w = min(maxW, D(420));
    int rows = (int)g_bmPopItems.size();
    int h = D(BMPOP_PAD * 2) + rows * D(BMPOP_ROWH) + D(2);
    if (!BmPopIsTop()) h += D(BMPOP_ROWH);            // 返回行
    if (rows == 0) h = D(BMPOP_PAD * 2 + BMPOP_ROWH);
    MONITORINFO mi = { sizeof(mi) };
    HMONITOR mon = MonitorFromPoint(anchor, MONITOR_DEFAULTTONEAREST);
    GetMonitorInfoW(mon, &mi);
    int x = anchor.x, y = anchor.y;
    if (x + w > mi.rcWork.right) x = mi.rcWork.right - w - D(4);
    if (y + h > mi.rcWork.bottom) y = anchor.y - h - D(28);   // 放不下就翻到上方
    if (y < mi.rcWork.top) y = mi.rcWork.top + D(4);
    if (x < mi.rcWork.left) x = mi.rcWork.left + D(4);
    SetWindowPos(g_bmPopWnd, HWND_TOPMOST, x, y, w, h, SWP_NOACTIVATE);
    GetWindowRect(g_bmPopWnd, &g_bmPopRc);
}

static LRESULT CALLBACK BmPopProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_ERASEBKGND: return 1;                     // 全自绘，禁擦背景
    case WM_PAINT: {
        PAINTSTRUCT ps2;
        HDC dc0 = BeginPaint(h, &ps2);
        RECT rc; GetClientRect(h, &rc);
        ChromeBuf cb; cb.begin(dc0, rc);
        HDC dc = cb.mem;
        {   // 卡片底 + 1px 边框（圆角）
            HRGN rr = CreateRoundRectRgn(0, 0, rc.right + 1, rc.bottom + 1, D(20), D(20));
            HBRUSH bb = CreateSolidBrush(g_chromeActive);
            FillRgn(dc, rr, bb);
            DeleteObject(bb);
            DeleteObject(rr);
            HPEN pen = CreatePen(PS_SOLID, max(1, D(1)), g_themeSep);
            HPEN op = (HPEN)SelectObject(dc, pen);
            HBRUSH ob = (HBRUSH)SelectObject(dc, GetStockObject(NULL_BRUSH));
            RoundRect(dc, 0, 0, rc.right - 1, rc.bottom - 1, D(20), D(20));
            SelectObject(dc, op); SelectObject(dc, ob);
            DeleteObject(pen);
        }
        SetBkMode(dc, TRANSPARENT);
        int rowH = D(BMPOP_ROWH);
        int y = D(BMPOP_PAD);
        // 返回行（非顶级）
        if (!BmPopIsTop()) {
            RECT r = { D(BMPOP_PAD), y, rc.right - D(BMPOP_PAD), y + rowH };
            bool hot = (g_bmPopHot == -2);
            if (hot) {
                HRGN hr = CreateRoundRectRgn(r.left, r.top + D(1), r.right, r.bottom - D(1), D(12), D(12));
                HBRUSH hb = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 8));
                FillRgn(dc, hr, hb); DeleteObject(hb); DeleteObject(hr);
            }
            SetTextColor(dc, g_chromeTextOff);
            HFONT of = (HFONT)SelectObject(dc, GetFontBm());
            RECT tr = r; tr.left += D(12);
            DrawTextW(dc, L"\u25C2  返回上级", -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE);
            SelectObject(dc, of);
            y += rowH;
        }
        g_bmPopTop = y;
        // 条目
        if (g_bmPopItems.empty()) {
            RECT r = { D(BMPOP_PAD), y, rc.right - D(BMPOP_PAD), y + rowH };
            SetTextColor(dc, g_chromeTextOff);
            HFONT of = (HFONT)SelectObject(dc, GetFontBm());
            RECT tr = r; tr.left += D(12);
            DrawTextW(dc, L"（空文件夹）", -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE);
            SelectObject(dc, of);
        }
        for (int i = 0; i < (int)g_bmPopItems.size(); i++) {
            const Bookmark& b = g_bmPopItems[i];
            RECT r = { D(BMPOP_PAD), y, rc.right - D(BMPOP_PAD), y + rowH };
            bool hot = (g_bmPopHot == i) && !g_bmPopDragging;
            if (hot) {
                HRGN hr = CreateRoundRectRgn(r.left, r.top + D(1), r.right, r.bottom - D(1), D(12), D(12));
                HBRUSH hb = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 8));
                FillRgn(dc, hr, hb); DeleteObject(hb); DeleteObject(hr);
            }
            if (g_bmPopDragging && g_bmPopDropAt == i) {   // 插入位置指示线
                HPEN ip = CreatePen(PS_SOLID, max(2, D(2)), g_chromeAcc);
                HPEN op = (HPEN)SelectObject(dc, ip);
                MoveToEx(dc, r.left + D(8), r.top, nullptr);
                LineTo(dc, r.right - D(8), r.top);
                SelectObject(dc, op); DeleteObject(ip);
            }
            int icX = r.left + D(10), icY = r.top + (rowH - D(16)) / 2;
            if (b.isFolder) {
                DrawFolderIcon(dc, icX, icY, 16, RGB(236, 190, 84), RGB(198, 145, 40));
            } else {
                Gdiplus::Image* ic = nullptr;
                auto it = g_iconCache.find(b.id);
                if (it != g_iconCache.end()) ic = it->second;
                if (ic) {
                    Gdiplus::Graphics g(dc);
                    g.SetInterpolationMode(Gdiplus::InterpolationModeHighQuality);
                    g.DrawImage(ic, (INT)icX, (INT)icY, D(16), D(16));
                } else {                       // 无图标 → 首字符占位块（避免整行空一条）
                    std::wstring nm0 = u8to16(b.name);
                    HRGN ir = CreateRoundRectRgn(icX, icY, icX + D(16), icY + D(16), D(8), D(8));
                    HBRUSH ib = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 18));
                    FillRgn(dc, ir, ib);
                    DeleteObject(ib); DeleteObject(ir);
                    if (!nm0.empty()) {
                        SetTextColor(dc, g_chromeTextOff);
                        HFONT of0 = (HFONT)SelectObject(dc, GetFontBm());
                        RECT cr = { icX, icY, icX + D(16), icY + D(16) };
                        std::wstring one(1, nm0[0]);
                        DrawTextW(dc, one.c_str(), -1, &cr, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
                        SelectObject(dc, of0);
                    }
                }
            }
            HFONT of = (HFONT)SelectObject(dc, GetFontBm());
            SetTextColor(dc, g_chromeTextOn);
            RECT tr = { r.left + D(32), r.top, r.right - D(20), r.bottom };
            DrawTextW(dc, u8to16(b.name).c_str(), -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
            SelectObject(dc, of);
            if (b.isFolder) {                              // 子文件夹箭头
                SetTextColor(dc, g_chromeTextOff);
                HFONT of2 = (HFONT)SelectObject(dc, GetFontBm());
                RECT ar = { r.right - D(20), r.top, r.right - D(6), r.bottom };
                DrawTextW(dc, L"\u25B8", -1, &ar, DT_RIGHT | DT_VCENTER | DT_SINGLELINE);
                SelectObject(dc, of2);
            }
            y += rowH;
        }
        cb.end();
        EndPaint(h, &ps2);
        return 0;
    }
    case WM_MOUSEMOVE: {
        int y = GET_Y_LPARAM(l), x = GET_X_LPARAM(l);
        POINT pt = { x, y };
        int rowH = D(BMPOP_ROWH);
        int idx = -1;
        if (!BmPopIsTop() && pt.y >= D(BMPOP_PAD) && pt.y < D(BMPOP_PAD) + rowH) idx = -2;
        else if (pt.y >= g_bmPopTop) {
            int i = (pt.y - g_bmPopTop) / rowH;
            if (i >= 0 && i < (int)g_bmPopItems.size()) idx = i;
        }
        if (g_bmPopHot != idx) { g_bmPopHot = idx; InvalidateRect(h, nullptr, FALSE); }
        if ((w & MK_LBUTTON) && g_bmPopDragFrom >= 0 && !g_bmPopDragging) {
            if (abs(x - g_bmPopDownPt.x) > D(6) || abs(y - g_bmPopDownPt.y) > D(6))
                g_bmPopDragging = true;
        }
        if (g_bmPopDragging) {
            int at = (int)g_bmPopItems.size();
            if (pt.y >= g_bmPopTop) {
                int i = (pt.y - g_bmPopTop) / rowH;
                at = (i < 0) ? 0 : (i > (int)g_bmPopItems.size() ? (int)g_bmPopItems.size() : i);
            } else at = 0;
            if (g_bmPopDropAt != at) { g_bmPopDropAt = at; InvalidateRect(h, nullptr, FALSE); }
            SetCursor(LoadCursorW(nullptr, IDC_SIZEALL));
        }
        return 0;
    }
    case WM_LBUTTONDOWN:
        SetCapture(h);
        g_bmPopDownPt.x = GET_X_LPARAM(l); g_bmPopDownPt.y = GET_Y_LPARAM(l);
        g_bmPopDragFrom = (g_bmPopHot >= 0) ? g_bmPopHot : -1;
        g_bmPopDragging = false; g_bmPopDropAt = -1;
        return 0;
    case WM_LBUTTONUP: {
        ReleaseCapture();
        bool wasDrag = g_bmPopDragging;
        int from = g_bmPopDragFrom, to = g_bmPopDropAt;
        g_bmPopDragging = false; g_bmPopDragFrom = -1; g_bmPopDropAt = -1;
        if (wasDrag && from >= 0 && to >= 0 && from < (int)g_bmPopItems.size() && !g_bmPopListMode) {
            // 弹窗内排序：重排 sort 并写库
            if (to > from) to--;
            if (to >= 0 && to != from) {
                Bookmark mv = g_bmPopItems[from];
                std::vector<Bookmark> re2 = g_bmPopItems;
                re2.erase(re2.begin() + from);
                if (to > (int)re2.size()) to = (int)re2.size();
                re2.insert(re2.begin() + to, mv);
                for (int i2 = 0; i2 < (int)re2.size(); i2++)
                    AppCore::inst().moveBookmark(re2[i2].id, i2, g_bmPopFolder);
                BmPopLoad();
                RefreshBookmarkBar();
                PushState();
                MobileDebug("bm-pop: reordered");
            }
            InvalidateRect(h, nullptr, FALSE);
            return 0;
        }
        int idx = g_bmPopHot;
        if (idx == -2) {                        // 返回上级
            if (!g_bmPopStack.empty()) {
                g_bmPopFolder = g_bmPopStack.back();
                g_bmPopStack.pop_back();
            }
            BmPopLoad();
            POINT anchor = { g_bmPopRc.left, g_bmPopRc.top };
            BmPopSize(anchor);
            InvalidateRect(h, nullptr, FALSE);
            return 0;
        }
        if (idx >= 0 && idx < (int)g_bmPopItems.size()) {
            Bookmark b = g_bmPopItems[idx];
            if (b.isFolder) {                   // 进入子文件夹
                g_bmPopStack.push_back(g_bmPopFolder);
                g_bmPopFolder = b.id;
                BmPopLoad();
                POINT anchor = { g_bmPopRc.left, g_bmPopRc.top };
                BmPopSize(anchor);
                InvalidateRect(h, nullptr, FALSE);
                return 0;
            }
            BmPopHide();
            OpenBmById(b.id);
            return 0;
        }
        // 点在卡片空白处 → 关闭
        BmPopHide();
        return 0;
    }
    case WM_RBUTTONUP: {                        // 条目右键：书签操作菜单（自建，按 id 执行）
        int idx = g_bmPopHot;
        if (idx < 0 || idx >= (int)g_bmPopItems.size()) { BmPopHide(); return 0; }
        Bookmark b = g_bmPopItems[idx];
        POINT pt; GetCursorPos(&pt);
        HMENU m = CreatePopupMenu();
        AppendOwned(m, 1, L"打开");
        AppendOwned(m, 2, L"在新标签页中打开");
        if (!b.isFolder && !b.url.empty()) AppendOwned(m, 3, L"复制网址");
        else AppendOwned(m, 3, L"复制网址");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        AppendOwned(m, 4, L"修改…");
        AppendOwned(m, 5, L"删除");
        if (b.isFolder) {
            AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
            AppendOwned(m, 6, L"在此文件夹新建书签…");
            AppendOwned(m, 7, L"在此文件夹新建子文件夹…");
        }
        g_bmPopMenuOpen = true;            // 菜单期间保持弹窗存活        StyleMenu(m);

        int cmd = (int)TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, g_hwnd, nullptr);   // 原生菜单（保证可点）
        g_bmPopMenuOpen = false;
        DestroyMenu(m);
        if (cmd != 0) BmPopHide();   // 取消（Esc/点空白）时保留弹窗；真选了项才关闭
        if (cmd == 1) {
            OpenBmById(b.id);
        } else if (cmd == 2) {                     // 在新标签页中打开（复用 OpenBmById 已验证路径）
            if (b.isFolder) {
                auto all2 = AppCore::inst().listBookmarks();
                for (auto& x : all2) if (x.parentId == b.id && !x.isFolder) OpenBmById(x.id);
            } else {
                OpenBmById(b.id);
            }
        } else if (cmd == 3) {
            std::wstring wu = u8to16(b.url);
            if (!wu.empty() && OpenClipboard(g_hwnd)) {
                EmptyClipboard();
                size_t by = (wu.size() + 1) * sizeof(wchar_t);
                HGLOBAL hm = GlobalAlloc(GMEM_MOVEABLE, by);
                if (hm) {
                    void* d = GlobalLock(hm);
                    if (d) { memcpy(d, wu.c_str(), by); GlobalUnlock(hm); SetClipboardData(CF_UNICODETEXT, hm); }
                    else GlobalFree(hm);
                }
                CloseClipboard();
                ToastMsg("网址已复制");
            }
        } else if (cmd == 4) {
            BmmEditDialog(&b, b.parentId);
            RefreshBookmarkBar();
        } else if (cmd == 5) {
            AppCore::inst().delBookmark(b.id);
            RefreshBookmarkBar();
            PushState();
            ToastMsg("已删除书签");
        } else if (cmd == 6) {
            BmmEditDialog(nullptr, b.id);
            RefreshBookmarkBar();
        } else if (cmd == 7) {
            Bookmark nf{}; nf.isFolder = true; nf.parentId = b.id;
            BmmEditDialog(nullptr, b.id);
            RefreshBookmarkBar();
        }
        return 0;
    }
    case WM_KEYDOWN:
        if (w == VK_ESCAPE) { BmPopHide(); return 0; }
        if (w == VK_DOWN) {
            int nRows = (int)g_bmPopItems.size() + (BmPopIsTop() ? 0 : 1);
            if (nRows > 0) {
                int cur = (g_bmPopHot == -2) ? -2 : g_bmPopHot;
                int nxt = (cur < 0) ? (BmPopIsTop() ? 0 : -2) : cur + 1;
                if (BmPopIsTop() && nxt >= (int)g_bmPopItems.size()) nxt = (int)g_bmPopItems.size() - 1;
                if (!BmPopIsTop() && nxt >= (int)g_bmPopItems.size()) nxt = (int)g_bmPopItems.size() - 1;
                if (nxt < -2) nxt = -2;
                g_bmPopHot = nxt;
                InvalidateRect(h, nullptr, FALSE);
            }
            return 0;
        }
        if (w == VK_UP) { g_bmPopHot = BmPopIsTop() ? 0 : -2; InvalidateRect(h, nullptr, FALSE); return 0; }
        if (w == VK_RETURN) {
            int idx = g_bmPopHot;
            if (idx >= 0 && idx < (int)g_bmPopItems.size()) {
                Bookmark b = g_bmPopItems[idx];
                if (b.isFolder) { g_bmPopStack.push_back(g_bmPopFolder); g_bmPopFolder = b.id; BmPopLoad(); POINT a = { g_bmPopRc.left, g_bmPopRc.top }; BmPopSize(a); InvalidateRect(h, nullptr, FALSE); }
                else { BmPopHide(); OpenBmById(b.id); }
            }
            return 0;
        }
        return 0;
    case WM_LBUTTONDBLCLK:
        return 0;
    case WM_ACTIVATE:
        // 弹窗内右键会弹出自绘菜单（它要拿走焦点/捕获）→ 此时不得把自己关掉
        if (LOWORD(w) == WA_INACTIVE && !g_bmPopMenuOpen) BmPopHide();
        return 0;
    case WM_KILLFOCUS:
        if (!g_bmPopMenuOpen) BmPopHide();
        return 0;
    case WM_DESTROY:
        if (g_bmPopWnd == h) g_bmPopWnd = nullptr;
        return 0;
    }
    return DefWindowProcW(h, m, w, l);
}

static void BmPopHide() {
    if (!g_bmPopWnd) return;
    if (GetCapture() == g_bmPopWnd) ReleaseCapture();
    DestroyWindow(g_bmPopWnd);
    g_bmPopWnd = nullptr;
    g_bmPopHot = -1; g_bmPopDragging = false;
    g_bmPopDragFrom = -1; g_bmPopDropAt = -1;
}

// 列表模式：把一组收藏（如 » 溢出的那些）用同一套自绘弹窗展示
static void BmPopShowList(const std::vector<int>& ids, POINT anchor) {
    if (ids.empty()) return;
    BmPopHide();
    WNDCLASSEXW wc = { sizeof(wc) };
    wc.lpfnWndProc = BmPopProc;
    wc.hInstance = GetModuleHandleW(nullptr);
    wc.lpszClassName = L"MEBBmPop";
    wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
    RegisterClassExW(&wc);
    g_bmPopListMode = true;
    g_bmPopListIds = ids;
    g_bmPopFolder = 0;
    g_bmPopStack.clear();
    BmPopLoad();
    g_bmPopHot = -1;
    g_bmPopWnd = CreateWindowExW(WS_EX_TOOLWINDOW | WS_EX_TOPMOST, L"MEBBmPop", L"",
                                 WS_POPUP, 0, 0, 10, 10, g_hwnd, nullptr,
                                 GetModuleHandleW(nullptr), nullptr);
    if (!g_bmPopWnd) return;
    BmPopSize(anchor);
    {   RECT wr; GetWindowRect(g_bmPopWnd, &wr);
        int rad = D(20);
        HRGN rg = CreateRoundRectRgn(0, 0, wr.right - wr.left + 1, wr.bottom - wr.top + 1, rad, rad);
        SetWindowRgn(g_bmPopWnd, rg, TRUE);
    }
    ShowWindow(g_bmPopWnd, SW_SHOWNA);
    InvalidateRect(g_bmPopWnd, nullptr, FALSE);
    UpdateWindow(g_bmPopWnd);
    SetCapture(g_bmPopWnd);
    SetFocus(g_bmPopWnd);
    MobileDebug(("bm-pop: show list items=" + std::to_string(g_bmPopItems.size())).c_str());
}

static void BmPopShow(int folderId, POINT anchor) {
    BmPopHide();
    WNDCLASSEXW wc = { sizeof(wc) };
    wc.lpfnWndProc = BmPopProc;
    wc.hInstance = GetModuleHandleW(nullptr);
    wc.lpszClassName = L"MEBBmPop";
    wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
    RegisterClassExW(&wc);                       // 重复注册返回 0，无妨
    g_bmPopFolder = folderId;
    g_bmPopListMode = false;
    g_bmPopListIds.clear();
    g_bmPopStack.clear();
    BmPopLoad();
    g_bmPopHot = -1;
    g_bmPopWnd = CreateWindowExW(WS_EX_TOOLWINDOW | WS_EX_TOPMOST, L"MEBBmPop", L"",
                                 WS_POPUP, 0, 0, 10, 10, g_hwnd, nullptr,
                                 GetModuleHandleW(nullptr), nullptr);
    if (!g_bmPopWnd) return;
    BmPopSize(anchor);
    {   // 窗口自身也做成圆角：四角不参与绘制，避免露出残留像素（黑角）
        RECT wr; GetWindowRect(g_bmPopWnd, &wr);
        int rad = D(20);
        HRGN rg = CreateRoundRectRgn(0, 0, wr.right - wr.left + 1, wr.bottom - wr.top + 1, rad, rad);
        SetWindowRgn(g_bmPopWnd, rg, TRUE);   // 系统接管 region，无需手动 Delete
    }
    ShowWindow(g_bmPopWnd, SW_SHOWNA);
    InvalidateRect(g_bmPopWnd, nullptr, FALSE);
    UpdateWindow(g_bmPopWnd);
    SetCapture(g_bmPopWnd);
    SetFocus(g_bmPopWnd);          // 键盘 ↑↓/Enter/Esc 可用
    MobileDebug(("bm-pop: show folder=" + std::to_string(folderId) +
                 " items=" + std::to_string(g_bmPopItems.size())).c_str());
}

void HandlePanelMessage(const std::string& msg) {
    auto& C = AppCore::inst();
    Json j = Json::parse(msg);
    std::string cmd = j.get("cmd") ? j.get("cmd")->str : "";
    const Json* params = j.get("params");
    auto P = [&](const std::string& k) -> std::string {
        return (params && params->get(k)) ? params->get(k)->str : "";
    };
    auto PN = [&](const std::string& k) -> int {
        return (params && params->get(k)) ? (int)params->get(k)->num : 0;
    };
    auto PD = [&](const std::string& k) -> double {       // 小数参数（间隔/抖动）必须按 double 取
        const Json* v = (params && params->get(k)) ? params->get(k) : nullptr;
        if (!v) return 0;
        if (!v->str.empty()) return atof(v->str.c_str());
        return v->num;
    };

    if (cmd == "init") {
        SendPanel("init", BuildState());
        // 启动提示：浏览器伪装开启时提醒登录态按身份隔离
        if (g_uaProfile != 0)
            ToastMsg("浏览器伪装已开启（" + std::string(NameOfProfile(g_uaProfile)) +
                     "）：平台登录态按身份隔离，若提示未登录请用当前身份重新登录一次");
        SetTimer(g_hwnd, ID_ACC_TIMER, 5000, nullptr);  // 启动后自动刷新各平台登录态
        // 启动补抓收藏图标：缺图标或缓存的仍是小图（<2KB≈16px）→ 后台错峰重抓高清版
        {
            EnsureIconDir();
            int fired = 0;
            for (auto& b : AppCore::inst().listBookmarks()) {
                if (b.isFolder || b.url.empty() || fired >= 24) continue;
                std::wstring p = g_iconDir + L"bm_" + std::to_wstring(b.id) + L".ico";
                WIN32_FILE_ATTRIBUTE_DATA fd = {};
                bool lowRes = true;   // 注意：不能用 small（Windows 头里 #define small char）
                if (GetFileAttributesExW(p.c_str(), GetFileExInfoStandard, &fd) && fd.nFileSizeLow >= 2000)
                    lowRes = false;   // 已是大图，跳过
                if (!lowRes) continue;
                int id = b.id; std::string url = b.url;
                std::thread([id, url]() {
                    Sleep(400 + (id % 12) * 350);   // 错峰，避免启动瞬间并发
                    FetchIconAsync(id, url);
                }).detach();
                fired++;
            }
            if (fired) MobileDebug(("icon: prefetch fired=" + std::to_string(fired)).c_str());
        }
    } else if (cmd == "refresh") {
        // 面板主动拉取最新状态（每次进入预警栏目/操作后）
        SendPanel("refresh", BuildState());
    } else if (cmd == "panel_nav") {
        // 面板内点功能 → 控制台全屏模式
        SetConsoleMode(true);
    } else if (cmd == "open_platform") {
        std::string p = P("platform");
        if (!p.empty()) {
            CreateTab(u8to16(platformHomeUrl(p)), p);
            C.activePlatform = p;
            SetConsoleMode(false);  // 打开平台标签 → 切浏览模式
        }
    } else if (cmd == "add_account") {
        C.addAccount(P("platform"), P("phone"), P("nickname"), P("cookie"));
        PushState();
    } else if (cmd == "del_account") {
        C.delAccount(PN("id"));
        PushState();
    } else if (cmd == "capture_page") {
        std::string cp = P("path");
        if (!cp.empty()) CapturePageTo(u8to16(cp));   // 自动化/脚本：直接指定输出路径
        else CapturePage();
    } else if (cmd == "acc_export_cookies") {
        AccExportCookies(P("dir"));
    } else if (cmd == "acc_open") {
        // 打开平台首页 → 切浏览模式，供用户登录（登录后导航完成会自动检测更新状态）
        std::string ap = P("platform");
        std::string ah = ap.empty() ? "" : platformHomeUrl(ap);
        if (!ah.empty()) { CreateTab(u8to16(ah), ap); C.activePlatform = ap; SetConsoleMode(false); }
        else ToastMsg("该平台暂无可打开的首页地址");
    } else if (cmd == "acc_state") {
        SyncAccountStates();  // 进入账号中心/手动刷新：Cookie + 已打开页面探针双判据
        {   // 回显：列出需要处理的平台，避免"点了刷新却没有任何反馈"
            std::string bad;
            int n = 0, total = 0;
            for (auto& a : C.listAccounts()) {
                total++;
                if (a.status == "已登录") continue;
                n++;
                if (!bad.empty()) bad += "、";
                bad += u16to8(PlatZh(a.platform));
                bad += (a.status == "登录失效") ? "（登录失效）" : "（未登录）";
            }
            Json st = Json::makeObj();
            st.set("msg", Json::makeStr(n == 0 ? ("登录状态已刷新：共 " + std::to_string(total) + " 个平台，全部已登录")
                                              : ("登录状态已刷新：" + std::to_string(n) + " 个平台需处理 → " + bad)));
            st.set("err", Json::makeBool(n > 0));
            SendPanel("toast", st);
        }
        AccountVerifyStart();     // 后台隐形标签逐个巡检（异步，不阻塞 UI）
    } else if (cmd == "sync_chrome") {
        // 复制 Chrome 登录态并回显明细；面板 acc_sync 消息会清掉「正在同步…」
        std::string r = C.syncChromeCookies();
        Json st = Json::makeObj();
        st.set("msg", Json::makeStr(r));
        SendPanel("acc_sync", st);
        PushState();
    } else if (cmd == "import_bm") {
        // 导入 Chrome / Yandex 浏览器收藏夹（含文件夹层级）
        std::string srcn = P("src");
        std::wstring f = (srcn == "yandex") ? L"Yandex\\YandexBrowser\\User Data\\Default\\Bookmarks"
                                            : L"Google\\Chrome\\User Data\\Default\\Bookmarks";
        wchar_t la[MAX_PATH] = {};
        std::wstring path;
        if (SHGetFolderPathW(nullptr, CSIDL_LOCAL_APPDATA, nullptr, 0, la) == S_OK)
            path = std::wstring(la) + L"\\" + f;
        std::wstring who = (srcn == "yandex") ? L"Yandex 浏览器" : L"谷歌浏览器";
        if (path.empty() || GetFileAttributesW(path.c_str()) == INVALID_FILE_ATTRIBUTES) {
            ToastMsg("未找到 " + u16to8(who) + " 收藏夹文件（Bookmarks），请先在该浏览器中登录并收藏过网站");
            return;
        }
        std::ifstream ifs(path, std::ios::binary);
        std::string txt((std::istreambuf_iterator<char>(ifs)), std::istreambuf_iterator<char>());
        if (txt.empty()) { ToastMsg("收藏夹文件为空，无法导入"); return; }
        Json root = Json::parse(txt);
        const Json* roots = root.get("roots");
        if (!roots) { ToastMsg("收藏夹文件解析失败（roots 缺失）"); return; }
        auto cur = C.listBookmarks();
        auto same = [&](int pid, bool folder, const std::string& nm, const std::string& url) -> int {
            for (auto& b : cur)
                if (b.parentId == pid && b.isFolder == folder &&
                    (folder ? (b.name == nm) : (b.url == url && !url.empty()))) return b.id;
            return 0;
        };
        int sites = 0, folders = 0, dups = 0;
        std::function<void(const Json&, int)> walk = [&](const Json& arr, int parentId) {
            if (arr.type != Json::ARR) return;
            for (auto& nd : arr.arr) {
                const Json* t = nd.get("type");
                if (!t) continue;
                std::string typ = t->str;
                std::string nm = nd.get("name") ? nd.get("name")->str : "";
                if (nm.empty()) continue;
                if (typ == "folder") {
                    int fid = same(parentId, true, nm, "");
                    if (fid) { dups++; }
                    else { fid = C.addFolder(nm, parentId); folders++; }
                    const Json* ch = nd.get("children");
                    if (ch) walk(*ch, fid);
                } else if (typ == "url") {
                    std::string url = nd.get("url") ? nd.get("url")->str : "";
                    if (url.empty()) continue;
                    int eid = same(parentId, false, "", url);
                    if (eid) { dups++; }
                    else { C.addBookmark(nm, url, PlatGuess(url), parentId); sites++; }
                }
            }
        };
        const char* rootsKeys[3] = { "bookmark_bar", "other", "synced" };
        for (auto k : rootsKeys) {
            const Json* ch = roots->get(k);
            if (ch) { const Json* kids = ch->get("children"); if (kids) walk(*kids, 0); }
        }
        PushState();
        ToastMsg("导入" + u16to8(who) + "收藏夹完成：新增 " + std::to_string(sites) + " 个网站 / " +
                 std::to_string(folders) + " 个文件夹，跳过重复 " + std::to_string(dups) + " 项");
    } else if (cmd == "create_task") {
        C.createTask(P("name"), P("platform"), P("mode"), P("keyword"), PN("interval"));
        PushState();
    } else if (cmd == "del_task") {
        C.delTask(PN("id"));
        PushState();
    } else if (cmd == "toggle_task") {
        C.toggleTask(PN("id"));
        PushState();
    } else if (cmd == "run_task") {
        StartTask(PN("id"));   // 真正执行：打开平台（+搜索）→ 拟人下滑采集
    } else if (cmd == "search") {
        Json arr = Json::makeArr();
        for (auto& r : C.search(P("kw"), P("platform"), P("sent"), 200)) {
            Json o = Json::makeObj();
            o.set("platform", Json::makeStr(r.platform));
            o.set("title", Json::makeStr(r.title));
            o.set("author", Json::makeStr(r.author));
            o.set("sentiment", Json::makeStr(r.sentiment));
            o.set("time", Json::makeStr(r.time));
            arr.push(o);
        }
        Json st = Json::makeObj();
        st.set("records", arr);
        SendPanel("refresh", st);
    } else if (cmd == "clear_data") {
        AppCore::inst().clearPosts();
        PushState();
    } else if (cmd == "panel_eval") {
        // 开发期调试：在工作台面板页面执行一段 JS（验证 UI 用，不影响业务）
        std::string js8 = P("js");
        if (g_panelWebview && !js8.empty()) {
            std::wstring js = u8to16(js8);
            g_panelWebview->ExecuteScript(js.c_str(), Make<ScriptHandler>([](HRESULT hr, const std::wstring& res) {
                std::string out = u16to8(res);
                if (out.size() > 6000) out = out.substr(0, 6000) + "...(truncated)";
                MobileDebug(("panel-eval: " + out).c_str());
            }).Get());
        } else {
            MobileDebug("panel-eval: no panel webview");
        }
    } else if (cmd == "eval_active") {
        // 开发期调试：在活动网页标签执行一段 JS，把结果写进 mobile_debug.log（"eval: ..."）
        // 用途：查页面 DOM 结构、调采集选择器。网页侧无法触达（只能由面板发）。
        std::string js8 = P("js");
        BrowserTab* at = ActiveTab();
        if (at && at->webview && !js8.empty()) {
            std::wstring js = u8to16(js8);
            at->webview->ExecuteScript(js.c_str(), Make<ScriptHandler>([](HRESULT hr, const std::wstring& res) {
                std::string out = u16to8(res);
                if (out.size() > 4000) out = out.substr(0, 4000) + "...(truncated)";
                MobileDebug(("eval: " + out).c_str());
            }).Get());
        } else {
            MobileDebug("eval: no active webview");
        }
    } else if (cmd == "close_work") {
        // 工作台关闭图标 → 切回浏览模式
        SetConsoleMode(false);
    } else if (cmd == "bm_add") {
        std::string nu = P("url");
        int nid = C.addBookmark(P("name"), nu, P("platform"), PN("parentId"));
        if (nid > 0) FetchIconAsync(nid, nu);  // 收藏网站时下载图标（一次性）
        PushState();
        RefreshBookmarkBar();
    } else if (cmd == "bm_add_folder") {
        C.addFolder(P("name"), PN("parentId"));
        PushState();
        RefreshBookmarkBar();
    } else if (cmd == "bm_rename") {
        C.renameBookmark(PN("id"), P("name"));
        PushState();
        RefreshBookmarkBar();
    } else if (cmd == "bm_update") {
        C.updateBookmark(PN("id"), P("name"), P("url"), P("platform"));
        PushState();
        RefreshBookmarkBar();
    } else if (cmd == "bm_del") {
        int did = PN("id");
        C.delBookmark(did);
        auto it = g_iconCache.find(did);  // 清理图标缓存与文件
        if (it != g_iconCache.end()) { delete it->second; g_iconCache.erase(it); }
        DeleteFileW((g_iconDir + L"bm_" + std::to_wstring(did) + L".ico").c_str());
        PushState();
        RefreshBookmarkBar();
    } else if (cmd == "bm_copy") {
        int srcId = PN("id");
        int cid = C.copyBookmark(srcId);
        if (cid > 0) {  // 复制图标文件（有则直接拷贝，不再下载）
            EnsureIconDir();
            std::wstring sp = g_iconDir + L"bm_" + std::to_wstring(srcId) + L".ico";
            std::wstring dp = g_iconDir + L"bm_" + std::to_wstring(cid) + L".ico";
            if (GetFileAttributesW(sp.c_str()) != INVALID_FILE_ATTRIBUTES)
                CopyFileW(sp.c_str(), dp.c_str(), FALSE);
            RefreshBookmarkIcon(cid);
        }
        PushState();
        RefreshBookmarkBar();
    } else if (cmd == "bm_open") {
        std::string url = P("url"), pl = P("platform");
        if (!url.empty()) {
            CreateTab(u8to16(url), pl);
            C.activePlatform = pl;
            SetConsoleMode(false);
        }
    } else if (cmd == "history_clear") {
        C.clearHistory();
        PushState();
    } else if (cmd == "history_del") {
        C.delHistory(PN("id"));
        PushState();
    } else if (cmd == "alert_add") {
        int nid = C.addAlert(P("platform"), P("title"), P("author"), P("sentiment"), P("note"), P("url"));
        if (nid > 0) NotifyAlert(P("platform"), P("title"), 3);  // 手动添加默认 3 级起推
        PostMessageW(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);
        PushState();
    } else if (cmd == "open_url") {
        // 面板链接 → 新标签打开（回到浏览模式），用预警所属平台名做标签标题
        std::string url = P("url");
        if (!url.empty() && (url.find("http://") == 0 || url.find("https://") == 0)) {
            SetConsoleMode(false);
            CreateTab(u8to16(url), P("platform"));
        }
    } else if (cmd == "alert_update") {
        C.updateAlert(PN("id"), P("title"), P("note"));
        if (!P("url").empty()) C.updateAlertUrl(PN("id"), P("url"));  // 修改/补充链接
        PostMessageW(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);
        PushState();
    } else if (cmd == "post_full") {
        int pid = PN("id");
        std::string content = C.postContentById(pid);
        if (content.empty() && PN("aid") > 0) {
            for (auto& a : C.listAlerts()) {
                if (a.id != PN("aid")) continue;
                content = a.content.empty() ? C.postContentByUrl(a.url) : a.content;
                break;
            }
        }
        Json st = Json::makeObj();
        st.set("id", Json::makeNum(pid));
        st.set("content", Json::makeStr(content));
        SendPanel("post_full", st);
    } else if (cmd == "sens_save") {
        // 输入支持分号分隔（; ；）——换行与旧竖线格式仍兼容；内部统一存 竖线 分隔
        std::string txt = P("text");
        std::vector<std::string> words;
        SplitSensWords(txt, words);
        std::string packed;
        for (auto& w : words) packed += (packed.empty() ? "" : "|") + w;
        IniSetLine("sens_words", packed);
        RbLoadSensWords();
        Json st = Json::makeObj();
        st.set("msg", Json::makeStr("关键词已保存（" + std::to_string(g_sensWords.size()) + " 个）"));
        SendPanel("settings", st);
    } else if (cmd == "sens_seed") {
        // 一键补全预置涉军搜索词（幂等：已存在的跳过，不覆盖用户自建词）
        g_sensWords = std::vector<std::string>();
        { std::vector<std::string> cur; SplitSensWords(IniGetLine("sens_words"), cur); g_sensWords = cur; }
        int added = 0;
        for (int i = 0; i < kSensPresetN; i++) {
            std::string w = kSensPresets[i];
            bool exists = false;
            for (auto& x : g_sensWords) if (x == w) { exists = true; break; }
            if (!exists) { g_sensWords.push_back(w); added++; }
        }
        std::string packed;
        for (auto& w : g_sensWords) packed += (packed.empty() ? "" : "|") + w;
        IniSetLine("sens_words", packed);
        IniSetLine("sens_preset_v1", "1");
        Json st = Json::makeObj();
        st.set("msg", Json::makeStr(added > 0 ? ("已补全涉军关键词 " + std::to_string(added) + " 个")
                                             : std::string("预置涉军关键词已齐全")));
        st.set("sensWords", Json::makeStr(JoinSensWords()));
        SendPanel("settings", st);
        ToastMsg(added > 0 ? ("已补全涉军关键词 " + std::to_string(added) + " 个") : "预置涉军关键词已齐全");
    } else if (cmd == "alert_del") {
        C.delAlert(PN("id"));
        PostMessageW(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);
        PushState();
    } else if (cmd == "alert_export") {
        AlertExportToCsv();
    } else if (cmd == "alert_import") {
        AlertImportFromCsv();
    } else if (cmd == "alert_clear") {
        AlertClearAll();
    } else if (cmd == "stream_clear") {
        // 清空实时信息流（内存列表）
        C.streamBuf.clear();
        RefreshStreamList();
        SendPanel("posts", Json::makeArr());
        PushState();
    } else if (cmd == "post_page") {
        // 工作台「实时信息」页：分页取入库信息（含 id，供单条删除/加入预警）
        int page = (int)PN("page"), size = (int)PN("size");
        if (size <= 0) size = 20;
        if (size > 200) size = 200;                 // 入参兜底：避免一次拉爆
        int total = 0;
        std::string kw = P("kw");
        auto rows = C.listPostsPaged(page, size, total, kw);
        Json arr = Json::makeArr();
        for (auto& p : rows) {
            Json o = Json::makeObj();
            o.set("id", Json::makeNum(p.id));
            o.set("platform", Json::makeStr(p.platform));
            o.set("title", Json::makeStr(p.title));
            o.set("author", Json::makeStr(p.author));
            o.set("url", Json::makeStr(p.url));
            o.set("time", Json::makeStr(p.time));
            o.set("inAlerts", Json::makeBool(C.alertExists(p.url, p.title)));
            arr.push(o);
        }
        Json rp = Json::makeObj();
        rp.set("items", arr);
        rp.set("total", Json::makeNum(total));
        rp.set("page", Json::makeNum(page));
        rp.set("size", Json::makeNum(size));
        SendPanel("post_page", rp);
    } else if (cmd == "post_del") {
        int id = (int)PN("id");
        bool ok = (id > 0) && C.delPost(id);
        {   // 同步移出内存流缓冲，避免右栏列表仍显示已删条目
            auto& sb = C.streamBuf;
            sb.erase(std::remove_if(sb.begin(), sb.end(), [id](const Post& p) { return p.id == id; }), sb.end());
        }
        RefreshStreamList();
        SendPanel("post_done", Json::makeStr(ok ? "已删除该条实时信息" : "删除失败：条目不存在"));
        PushState();
    } else if (cmd == "post_clear") {
        int before = C.countAll();
        C.clearPosts();                             // 既有实现：删库(posts) + 清内存流缓冲（面板侧已二次确认）
        ResetContentWatchAllTabs();                 // 重开页内去重：清空后仍能继续采集当前页面的视频/评论
        RefreshStreamList();
        SendPanel("posts", Json::makeArr());
        SendPanel("post_done", Json::makeStr("已清空实时信息列表（" + std::to_string(before) + " 条）"));
        PushState();
    } else if (cmd == "post_to_alert") {    } else if (cmd == "as_get") {
        AutoScrollPushState(true);
    } else if (cmd == "as_set") {
        double iv = PD("interval");
        double jt = PD("jitter");
        int stp = (int)PN("step"), dur = (int)PN("dur");
        if (iv >= 0.5 && iv <= 120) g_asInterval = iv;
        if (jt >= 0 && jt <= 0.9) g_asJitter = jt;
        if (stp >= 100 && stp <= 4000) g_asStep = stp;
        if (dur >= 0 && dur <= 1440) g_asDurMin = dur;
        SaveAutoScrollToIni();
        AutoScrollPushState(true);
        if (g_asRun) AutoScrollScheduleNext();
        SendPanel("md_result", Json::makeStr("刷屏参数已保存"));
    } else if (cmd == "as_start") {
        AutoScrollStart();
    } else if (cmd == "as_stop") {
        AutoScrollStop("panel");
    } else if (cmd == "md_list") {
        MdListScripts();
    } else if (cmd == "md_script") {
        MdReadScript(P("name"));
    } else if (cmd == "md_new") {
        MdWriteScript(P("name"), P("content").empty() ? std::string("[]") : P("content"), false);
    } else if (cmd == "md_save") {
        MdWriteScript(P("name"), P("content"), true);
    } else if (cmd == "pong") {
        g_panelPongAt = GetTickCount();
        g_panelFail = 0;
    } else if (cmd == "panel_heal") {          // 面板自身诊断/手动恢复
        PanelHeal("panel request");
    } else if (cmd == "login_open") {
        std::string p = P("platform");
        if (!p.empty()) {
            CreateTab(u8to16(platformHomeUrl(p)), p);
            C.activePlatform = p;
            SetConsoleMode(false);       // 切回浏览模式让用户看到登录页
        }
    } else if (cmd == "ingest_rates") {
        PushIngestRates();
    } else if (cmd == "backup_get") {
        SendPanel("backup_state", BuildBackupState());
    } else if (cmd == "backup_set") {
        if (const Json* v = params ? params->get("enabled") : nullptr)
            g_bkEnabled = (v->type == Json::BOOL) ? v->b : (v->num != 0);
        if (const Json* v = params ? params->get("hours") : nullptr) {
            int n = (v->type == Json::NUM) ? (int)v->num : atoi(v->str.c_str());
            if (n >= 0 && n <= 168) g_bkHours = n;
        }
        if (const Json* v = params ? params->get("keep") : nullptr) {
            int n = (v->type == Json::NUM) ? (int)v->num : atoi(v->str.c_str());
            if (n >= 1 && n <= 999) g_bkKeep = n;
        }
        SaveBackupToIni();
        Json st = BuildBackupState();
        st.set("msg", Json::makeStr("已保存"));
        SendPanel("backup_state", st);
    } else if (cmd == "cfg_backup") {
        CfgBackup(P("path"));                              // UI 线程：无 path 时弹保存对话框
    } else if (cmd == "cfg_restore") {
        CfgRestore(P("path"), P("force") == "1");          // 含模态确认框 → 必须 UI 线程（force=1 供自动化测试）
    } else if (cmd == "backup_now") {
        int n = AlertBackupNow("panel");
        Json st = BuildBackupState();
        st.set("msg", Json::makeStr(n < 0 ? "备份失败（无法写入 backup 目录）"
                                          : ("已备份预警 " + std::to_string(n) + " 条")));
        SendPanel("backup_state", st);
    } else if (cmd == "backup_open") {
        CreateDirectoryW(BkDir().c_str(), nullptr);
        ShellExecuteW(nullptr, L"open", BkDir().c_str(), nullptr, nullptr, SW_SHOWNORMAL);
    } else if (cmd == "sync_token_reset") {
        SyncResetToken();
        Json st = SyncBuildState();
        st.set("msg", Json::makeStr("令牌已重置，其他系统需更新 X-API-Key"));
        SendPanel("sync_state", st);
    } else if (cmd == "sync_get") {
        SendPanel("sync_state", SyncBuildState());
    } else if (cmd == "sync_set") {
        // params: enabled(bool) ip port aclMode aclList
        if (const Json* v = params ? params->get("enabled") : nullptr)
            g_syncEnabled = (v->type == Json::BOOL) ? v->b : (v->num != 0);
        if (const Json* v = params ? params->get("ip") : nullptr) g_syncBindIp = v->str.empty() ? "127.0.0.1" : v->str;
        if (const Json* v = params ? params->get("port") : nullptr) {
            int n = (v->type == Json::NUM) ? (int)v->num : atoi(v->str.c_str());
            if (n >= 1024 && n <= 65535) g_syncPort = n;
        }
        if (const Json* v = params ? params->get("aclMode") : nullptr)
            g_syncAclMode = ((v->type == Json::NUM) ? (int)v->num : atoi(v->str.c_str())) == 1 ? 1 : 0;
        if (const Json* v = params ? params->get("aclList") : nullptr) g_syncAclList = v->str;
        SaveSyncToIni();
        {
            std::string rs = SyncStart();      // 配置变更 → 重启监听
            Json st = SyncBuildState();
            st.set("msg", Json::makeStr(rs));
            SendPanel("sync_state", st);
            MobileDebug(("alertapi: apply -> " + rs).c_str());
        }
    } else if (cmd == "sync_restart") {
        std::string rs = SyncStart();
        Json st = SyncBuildState();
        st.set("msg", Json::makeStr(rs));
        SendPanel("sync_state", st);
    } else if (cmd == "refresh_state") {
        PushState();                      // 概览/统计随时可拉（面板每 5s 自动同步）
    } else if (cmd == "md_play") {
        MdPlayStart(P("content"));
    } else if (cmd == "md_play_stop") {
        MdPlayStop("panel");
    } else if (cmd == "md_del") {
        MdDeleteScript(P("name"));
    } else if (cmd == "md_rename") {
        MdRenameScript(P("name"), P("newName"));

        int id = (int)PN("id");
        auto rows = C.findPostsByIds({ id });
        if (rows.empty()) {
            SendPanel("post_done", Json::makeStr("加入预警失败：条目不存在"));
        } else {
            auto& p = rows[0];
            // 复用采集链路同一门卫：AI研判勾选且大模型可用 → 先研判后入库；否则直接入库
            AiGatePush(p.platform, p.title, p.author, p.url, false, 3);
            SendPanel("post_done", Json::makeStr(g_aiJudge ? "已提交 AI 研判，通过后加入预警" : "已加入预警信息"));
            PostMessageW(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);
            PushState();
        }
    } else if (cmd == "kw_list") {
        PushKeywordList();   // 词库全量 → 面板
    } else if (cmd == "kw_seed") {
        // 一键预置涉军敏感词库（幂等：已存在的词条不重复插入）
        int n = C.seedMilitaryKeywords();
        PushKeywordList();
        Json st = Json::makeObj();
        std::string msg = n > 0 ? ("已预置涉军敏感词 " + std::to_string(n) + " 条")
                                : std::string("涉军敏感词库已是最新（无新增）");
        st.set("msg", Json::makeStr(msg));
        SendPanel("browse", st);
        ToastMsg(msg);
    } else if (cmd == "kw_add") {
        std::string w = P("word"), ty = P("type");
        if (ty != "filter" && ty != "sensitive") ty = "filter";
        std::string kwpl = (ty == "sensitive") ? P("platform") : "";
        int kv = PN("sev");
        if (ty != "sensitive" || kv < 1 || kv > 5) kv = 3;
        C.addKeyword(w, ty, kwpl, kv);
        Json st = Json::makeObj();
        st.set("msg", Json::makeStr("词条已添加：" + w + (kwpl.empty() ? "" : "（" + kwpl + " Lv" + std::to_string(kv) + "）")));
        SendPanel("browse", st);
        PushState();
    } else if (cmd == "kw_update") {
        // 规则编辑：platform/sev/enabled 任一字段存在即更新（用 params 键存在性判定缺省）
        int kid = PN("id");
        if (params && params->get("platform")) C.kwSetPlatform(kid, P("platform"));
        if (params && params->get("sev")) {
            int kv2 = PN("sev");
            if (kv2 >= 1 && kv2 <= 5) C.kwSetSev(kid, kv2);
        }
        if (params && params->get("enabled")) C.kwSetEnabled(kid, P("enabled") == "1");
        PushState();
    } else if (cmd == "kw_del") {
        C.delKeyword(PN("id"));
        PushState();
    } else if (cmd == "spoof_set") {
        // 浏览器伪装（系统设置卡 → 全局预设 + 已开标签即时生效）
        int pp = PN("p");
        if (pp >= 0 && pp <= 6) SetSpoofProfile(pp);
        PushState();
    } else if (cmd == "notify_set") {
        std::string on = P("on");
        if (!on.empty()) g_notifyOn = on == "1";
        int mn = PN("min");
        if (mn >= 1 && mn <= 5) g_notifyMin = mn;
        SaveAlertCfgToIni();
        Json st = Json::makeObj();
        st.set("msg", Json::makeStr("预警推送设置已保存" + std::string(g_notifyOn ? "（开启）" : "（关闭）")));
        SendPanel("browse", st);
        PushState();
    } else if (cmd == "bm_toggle") {
        g_bmBarShown = !g_bmBarShown;
        IniSetLine("bm_bar", g_bmBarShown ? "1" : "0");
        RefreshBookmarkBar(); SetLayout(); InvalidateRect(g_hwnd, nullptr, TRUE);
        MobileDebug(("bm-bar: shown=" + std::string(g_bmBarShown ? "1" : "0")).c_str());
    } else if (cmd == "bm_manager") {
        ShowBmManager();          // 书签管理器（Chrome 结构）
    } else if (cmd == "bm_export") {
        bool ok = BmExportHtml(u8to16(P("path")));
        MobileDebug(("bm-export: " + std::string(ok ? "ok" : "fail")).c_str());
    } else if (cmd == "bm_import") {
        std::string e;
        int n = BmImportHtml(u8to16(P("path")), &e);
        MobileDebug(("bm-import: n=" + std::to_string(n) + " err=" + e).c_str());
        RefreshBookmarkBar();
        PushState();
    } else if (cmd == "theme_set") {
        int tid = (int)PN("id");
        if (g_ignorePanelThemeOnce) {
            // 刚恢复备份：面板会把 localStorage 里旧主题推上来，忽略一次，避免覆盖 ini 中的恢复值
            g_ignorePanelThemeOnce = false;
            int iniTheme = atoi(IniGetLine("theme").c_str());
            ApplyTheme(iniTheme >= 0 ? iniTheme : tid);
            SaveThemeToIni(iniTheme >= 0 ? iniTheme : tid);
        } else {
            ApplyTheme(tid);
            SaveThemeToIni(tid);
        }
    } else if (cmd == "set_default_tab") {
        // 系统设置：保存默认新标签页网站（空 = 恢复空白页）
        SaveDefaultTabToIni(P("url"));
    } else if (cmd == "llm_set") {
        // 系统设置·大模型：保存配置与 AI 过滤状态
        std::string b = P("base"), m = P("model"), k = P("key"), pr = P("prompt"), af = P("aifilter"),
                    fp = P("filter_prompt"), aj = P("aijudge");
        if (!b.empty()) g_llmBase = b;
        if (!m.empty()) g_llmModel = m;
        if (!k.empty()) g_llmKey = k;
        g_llmPrompt = pr;
        if (!fp.empty()) g_llmFilterPrompt = fp;   // 仅保存非空（清空=恢复默认）
        g_aiFilter = (af == "1");
        g_aiJudge = (aj == "1");
        SaveLlmCfgToIni();
        ToastMsg("大模型配置已保存");
    } else if (cmd == "llm_test") {
        // 连通性测试
        if (g_llmBase.empty() || g_llmKey.empty()) { ToastMsg("请先填写大模型地址与 API Key"); }
        else LlmAskAsync(LLM_TEST, 0, "你是连接测试助手", "请只回复两个字：正常");
    } else if (cmd == "panel_goto") {
        // 让面板切到指定栏目（供系统设置指引链接 / 自动化测试使用）
        std::string pg = P("page");
        if (g_panelWebview && !pg.empty()) {
            std::string js = "switchPage('" + pg + "')";
            g_panelWebview->ExecuteScript(u8to16(js).c_str(), nullptr);
        }
    } else if (cmd == "llm_ch_list") {
        Json arr = Json::makeArr();
        for (auto& c : AppCore::inst().listLlmChannels()) {
            Json o = Json::makeObj();
            o.set("id", Json::makeNum(c.id));
            o.set("name", Json::makeStr(c.name));
            o.set("base", Json::makeStr(c.base));
            o.set("model", Json::makeStr(c.model));
            o.set("models", Json::makeStr(c.models));
            o.set("hasKey", Json::makeBool(!c.key.empty()));
            o.set("isDefault", Json::makeBool(c.isDefault));
            arr.push(o);
        }
        PushState();
    } else if (cmd == "llm_ch_save") {
        std::string name = P("name"), base = P("base"), key = P("key"), model = P("model"), models = P("models");
        int id = (int)PN("id");
        if (base.empty()) { ToastMsg("请填写接口地址（如 https://api.deepseek.com/v1）"); }
        else {
            if (name.empty()) name = base;
            int nid = AppCore::inst().saveLlmChannel(id, name, base, key, model, models);
            if (nid > 0) { ApplyDefaultLlmChannel(); PushState(); ToastMsg(id > 0 ? "渠道已更新" : "渠道已新增"); }
            else ToastMsg("渠道保存失败");
        }
    } else if (cmd == "llm_ch_del") {
        int id = (int)PN("id");
        if (id > 0 && AppCore::inst().delLlmChannel(id)) {
            ApplyDefaultLlmChannel(); PushState(); ToastMsg("渠道已删除");
        } else ToastMsg("删除失败");
    } else if (cmd == "llm_ch_default") {
        int id = (int)PN("id");
        if (id > 0 && AppCore::inst().setDefaultLlmChannel(id)) {
            ApplyDefaultLlmChannel(); PushState();
            ToastMsg("默认模型已切换：" + g_llmModel);
        } else ToastMsg("切换失败");
    } else if (cmd == "llm_models") {
        // 获取模型列表（GET {base}/models，Key 可来自表单或已保存渠道）
        std::string base = P("base"), key = P("key");
        int id = (int)PN("id");
        if (base.empty() || key.empty()) {
            for (auto& c : AppCore::inst().listLlmChannels())
                if (c.id == id) { if (base.empty()) base = c.base; if (key.empty()) key = c.key; }
        }
        if (base.empty()) { PanelSendJson("llm_models", "{\"ok\":false,\"msg\":\"请先填写接口地址\"}"); }
        else {
            std::string b = base, k = key;
            std::thread([b, k]() {
                std::string url = b;
                if (url.size() && url.back() == '/') url.pop_back();
                std::string resp;
                bool ok = HttpGetJsonAuth(url + "/models", k, 20, resp);
                auto ids = ok ? ExtractModelIds(resp) : std::vector<std::string>();
                Json d = Json::makeObj();
                d.set("ok", Json::makeBool(!ids.empty()));
                if (ids.empty())
                    d.set("msg", Json::makeStr(ok ? "接口返回里没有模型（检查地址是否以 /v1 结尾）"
                                                  : "请求失败：检查地址、Key 与网络"));
                Json arr = Json::makeArr();
                for (auto& s : ids) arr.push(Json::makeStr(s));
                d.set("models", arr);
                PanelSendThreadSafe("llm_models", d.dump());
            }).detach();
        }
    } else if (cmd == "llm_ch_test") {
        int id = (int)PN("id");
        for (auto& c : AppCore::inst().listLlmChannels())
            if (c.id == id) { g_llmBase = c.base; g_llmModel = c.model; g_llmKey = c.key; break; }
        if (g_llmBase.empty() || g_llmKey.empty()) ToastMsg("请先保存接口地址与 API Key");
        else LlmAskAsync(LLM_TEST, 0, "你是连接测试助手", "请只回复两个字：正常");
    } else if (cmd == "tr_status") {
        Json d = Json::makeObj();
        d.set("engine", Json::makeStr(g_trEngine));
        d.set("gate", Json::makeBool(TpIsRunning()));
        d.set("local", Json::makeBool(TpLocalUp()));
        d.set("on", Json::makeBool(g_trOn));
        d.set("req", Json::makeNum((double)TpCounter(0)));
        d.set("segs", Json::makeNum((double)TpCounter(1)));
        d.set("fail", Json::makeNum((double)TpCounter(2)));
        d.set("fallback", Json::makeNum((double)TpCounter(3)));
        d.set("llmReady", Json::makeBool(!g_llmBase.empty() && !g_llmModel.empty() && !g_llmKey.empty()));
        d.set("llmModel", Json::makeStr(g_llmModel));
        {
            TpLlmMetrics mm = TpLlmGetMetrics();
            d.set("llmCalls", Json::makeNum((double)mm.calls));
            d.set("llmAvgMs", Json::makeNum(mm.calls ? (double)mm.msTotal / (double)mm.calls : 0));
            d.set("llm429", Json::makeNum((double)mm.c429));
            d.set("parallel", Json::makeNum((double)mm.parallel));
            d.set("qps", Json::makeNum((double)mm.qps));
        }
        d.set("lastErr", Json::makeStr(TpLastError()));
        PanelSendJson("tr_status", d.dump());
    } else if (cmd == "tr_engine") {
        std::string e = P("engine");
        if (e == "local" || e == "llm") {
            g_trEngine = e;
            IniSetLine("translate_engine", e);
            ToastMsg(e == "local" ? "翻译引擎：本地离线模型" : "翻译引擎：大模型（默认渠道）");
        }
    } else if (cmd == "tr_local") {
        // 面板本地翻译：本进程代理到 127.0.0.1:18460/translate_text（纯文本返回，且避开面板 https→http 的 PNA 限制）
        std::string text = P("text"), target = P("target");
        if (text.empty()) {
            PanelSendJson("tr_llm", "{\"ok\":false,\"engine\":\"local\",\"msg\":\"请先输入要翻译的文本\"}");
        } else {
            auto t0 = GetTickCount64();
            std::thread([text, target, t0]() {
                Json d = Json::makeObj();
                d.set("engine", Json::makeStr("local"));
                if (!MtEnsure(true)) {
                    d.set("ok", Json::makeBool(false));
                    d.set("msg", Json::makeStr("本地翻译服务未就绪（缺少 tools/MiniMT 或翻译模型）"));
                } else {
                    std::string esc;
                    for (size_t i = 0; i < text.size(); i++) {
                        unsigned char ch = (unsigned char)text[i];
                        if (ch == 34) esc += "\\\"";
                        else if (ch == 92) esc += "\\\\";
                        else if (ch == 10) esc += "\n";
                        else if (ch == 13) {}
                        else if (ch == 9) esc += "\t";
                        else esc += (char)ch;
                    }
                    std::string req = "{\"text\":\"" + esc + "\",\"to\":\"" +
                                      (target == "en" ? "en" : "zh") + "\"}";
                    std::string resp;
                    int status = 0;
                    bool sent = HttpPostJsonSt("http://127.0.0.1:18460/translate_text", req, 120, resp, &status);
                    std::wstring w = TrimWs(u8to16(resp));
                    std::string bodyU8 = u16to8(w);
                    if (!sent) {
                        d.set("ok", Json::makeBool(false));
                        d.set("msg", Json::makeStr("本地翻译服务无响应（端口 18460）"));
                    } else if (status < 200 || status >= 300) {
                        // 关键：错误响应体不能当译文（历史缺陷：面板把它显示成"译文"）
                        // 服务端错误体可能是非 UTF-8（历史 GBK 残留），此时用固定可读文案兜底
                        bool utf8ok = true;
                        for (size_t i = 0; i < bodyU8.size();) {
                            unsigned char ch = (unsigned char)bodyU8[i];
                            int n = (ch < 0x80) ? 1 : ((ch >> 5) == 6 ? 2 : ((ch >> 4) == 14 ? 3 : ((ch >> 3) == 30 ? 4 : 0)));
                            if (n == 0 || i + n > bodyU8.size()) { utf8ok = false; break; }
                            i += n;
                        }
                        if (!utf8ok || bodyU8.empty()) {
                            bodyU8 = (status == 409 || status == 400)
                                ? "本地引擎缺少该语言对模型（当前仅 en→zh，ja/ru 经英语中转）；可在「翻译引擎」改用大模型"
                                : ("本地引擎返回 HTTP " + std::to_string(status));
                        } else {
                            bodyU8 += "（HTTP " + std::to_string(status) + "）";
                        }
                        d.set("ok", Json::makeBool(false));
                        d.set("msg", Json::makeStr(bodyU8));
                    } else if (bodyU8.empty()) {
                        d.set("ok", Json::makeBool(false));
                        d.set("msg", Json::makeStr("本地引擎返回空译文"));
                    } else {
                        d.set("ok", Json::makeBool(true));
                        d.set("text", Json::makeStr(bodyU8));
                    }
                }
                d.set("ms", Json::makeNum((double)(GetTickCount64() - t0)));
                PanelSendThreadSafe("tr_llm", d.dump());
            }).detach();
        }
    } else if (cmd == "tr_llm") {
        std::string text = P("text"), target = P("target");
        if (text.empty()) { PanelSendJson("tr_llm", "{\"ok\":false,\"engine\":\"llm\",\"msg\":\"请先输入要翻译的文本\"}"); }
        else {
            auto t0 = GetTickCount64();
            std::string sys = "你是专业翻译引擎。把用户给出的文本准确、通顺地翻译成" +
                              std::string(target == "en" ? "English" : "简体中文") +
                              "。硬性要求：只输出译文，不要任何解释、前后缀、引号或 Markdown 代码块；"
                              "保留原文的段落分隔与专有名词。";
            std::thread([text, sys, t0]() {
                // 长文本分段：每段 ≤3000 字符，按空行/换行切，避免超出上下文或超时
                std::vector<std::string> segs;
                {
                    std::string cur;
                    size_t i = 0;
                    while (i < text.size()) {
                        size_t nl = text.find('\n', i);
                        std::string line = text.substr(i, (nl == std::string::npos ? text.size() : nl) - i);
                        if (!cur.empty() && cur.size() + line.size() + 1 > 3000) { segs.push_back(cur); cur.clear(); }
                        if (line.size() > 3000) {                 // 单行超长：硬切
                            if (!cur.empty()) { segs.push_back(cur); cur.clear(); }
                            for (size_t k = 0; k < line.size(); k += 3000) segs.push_back(line.substr(k, 3000));
                        } else {
                            cur += (cur.empty() ? "" : "\n") + line;
                        }
                        i = (nl == std::string::npos) ? text.size() : nl + 1;
                    }
                    if (!cur.empty()) segs.push_back(cur);
                }
                std::string outAll, errMsg;
                bool allOk = true;
                for (auto& seg : segs) {
                    if (seg.empty()) continue;
                    std::string part, err;
                    int tmo = 30 + (int)(seg.size() / 40);         // 动态超时：3k 字 ≈ 105s 上限
                    if (tmo > 180) tmo = 180;
                    bool ok = LlmChatOnceEx(sys, seg, part, err, tmo);
                    if (!ok) { allOk = false; errMsg = err; break; }
                    if (!outAll.empty()) outAll += "\n";
                    outAll += part;
                }
                Json d = Json::makeObj();
                d.set("engine", Json::makeStr("llm"));
                d.set("ok", Json::makeBool(allOk && !outAll.empty()));
                if (!allOk || outAll.empty())
                    d.set("msg", Json::makeStr(errMsg.empty() ? "大模型返回空译文" : errMsg));
                else
                    d.set("text", Json::makeStr(LlmCleanOutput(outAll)));
                d.set("segs", Json::makeNum((double)segs.size()));
                d.set("ms", Json::makeNum((double)(GetTickCount64() - t0)));
                PanelSendThreadSafe("tr_llm", d.dump());
            }).detach();
        }
    } else if (cmd == "ai_judge") {
        // 单条预警 AI 研判（修正情感/等级/备注）
        int aid = (int)PN("id");
        auto& Cc = AppCore::inst();
        bool found = false;
        for (auto& al : Cc.listAlerts())
            if (al.id == aid) {
                found = true;
                std::string sys = "你是舆情研判专家。请对下一条预警信息做专业研判，只输出 JSON（不要其它文字）："
                                  "{\"sentiment\":\"负面/中性/正面\",\"severity\":1-5的整数,"
                                  "\"note\":\"研判要点与处置建议(80字内)\"}。severity 1最低5最高。";
                std::string user = "平台:" + al.platform + "\n标题:" + al.title +
                                   (al.url.empty() ? "" : "\n链接:" + al.url) +
                                   (al.note.empty() ? "" : "\n备注:" + al.note);
                LlmAskAsync(LLM_JUDGE, aid, sys, user);
                break;
            }
        if (!found) ToastMsg("预警不存在（可能已被删除）");
    } else if (cmd == "ai_analyze") {
        // 智能分析：全部预警交给 LLM 做专业研判总览
        if (g_llmBase.empty() || g_llmKey.empty()) { ToastMsg("请先在系统设置配置大模型"); return; }
        auto& Cc = AppCore::inst();
        auto als = Cc.listAlerts();
        if (als.empty()) { ToastMsg("暂无预警信息可分析"); return; }
        std::string user = "请对以下 " + std::to_string(als.size()) + " 条预警信息进行专业研判：\n";
        int cnt = 0;
        for (auto& al : als) {
            if (cnt >= 60) { user += "...(其余略)\n"; break; }
            cnt++;
            user += "- [" + std::to_string(al.severity) + "级] " + al.title +
                    " (平台:" + (al.platform.empty() ? "未知" : al.platform) +
                    ", 情感:" + (al.sentiment.empty() ? "未标" : al.sentiment) + ")";
            if (!al.url.empty()) user += " " + al.url;
            user += "\n";
        }
        std::string sys = g_llmPrompt.empty()
            ? "你是资深舆情分析师。请基于预警信息，从事件敏感性、传播态势、涉及主体、潜在风险等维度给出总览研判与处置建议。"
            : g_llmPrompt;
        LlmAskAsync(LLM_ANALYZE, 0, sys, user);
        ToastMsg("AI 智能分析中…（数据量较大时需等待）");
    } else if (cmd == "ai_judge_batch") {
        // 批量 AI 研判：面板勾选多条预警 → 入批量队列（每批≤10）研判回写
        if (g_llmBase.empty() || g_llmKey.empty()) { ToastMsg("请先在系统设置配置大模型"); return; }
        auto& Cc = AppCore::inst();
        auto als = Cc.listAlerts();
        const Json* ids = params ? params->get("ids") : nullptr;
        int pushed = 0;
        if (ids && ids->type == Json::ARR) {
            for (auto& v : ids->arr) {
                int aid = (int)v.num;
                for (auto& al : als) {
                    if (al.id == aid) {
                        BatchJudgePush(aid, al.platform, al.title, al.url, al.note, al.sentiment, al.severity);
                        pushed++;
                        break;
                    }
                }
            }
        }
        if (!pushed) ToastMsg("未选择可研判的预警");
    } else if (cmd == "judge_log_list") {
        SendJudgeLogList();
    } else if (cmd == "judge_log_del") {
        C.delJudgeLog(PN("id"));
        SendJudgeLogList();
    } else if (cmd == "judge_log_clear") {
        C.clearJudgeLogs();
        SendJudgeLogList();
        ToastMsg("AI 研判历史已清空");
    } else if (cmd == "daily_summary") {
        if (g_llmBase.empty() || g_llmKey.empty()) { ToastMsg("请先在系统设置配置大模型"); return; }
        DailySummaryRun();
    } else if (cmd == "report_export") {
        AlertReportExport(P("range") == "today" ? "today" : "all");
    } else if (cmd == "bm_icons") {
        // 面板快捷入口请求收藏网站图标（PNG data URL 数组）
        Json arr = Json::makeArr();
        for (auto& b : C.listBookmarks()) {
            if (b.isFolder) continue;
            std::string d = BmIconDataUrl(b.id);
            if (d.empty()) continue;
            Json o = Json::makeObj();
            o.set("id", Json::makeNum(b.id));
            o.set("icon", Json::makeStr(d));
            arr.push(o);
        }
        SendPanel("bm_icons", arr);
    }
}

// ---------------- 网页截图 / 保存网页（CDP） ----------------
// 地址栏胶囊底色（无边框圆角输入框）：父窗自绘底与 Edit 背景必须同色
static COLORREF AddrPillColor() { return BlendCol(g_chromeActive, g_chromeTextOn, 7); }   // ≈ #F1F3F4（Chrome 胶囊）

// 应用所在目录（exe 目录 + 尾分隔符）
static std::wstring AppDir() {
    wchar_t exe[MAX_PATH] = {};
    GetModuleFileNameW(nullptr, exe, MAX_PATH);
    std::wstring d(exe);
    size_t sl = d.find_last_of(L"\\/");
    return (sl != std::wstring::npos) ? d.substr(0, sl + 1) : L"";
}
// base64 解码（CDP 返回 data:base64）
static std::vector<unsigned char> Base64Decode(const std::string& in) {
    static const char* B64C = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    std::vector<unsigned char> out;
    int val = 0, bits = 0;
    for (char c : in) {
        if (c == '=' || c == '\n' || c == '\r' || c == ' ') continue;
        const char* p = strchr(B64C, c);
        if (!p) continue;
        int d = (int)(p - B64C);
        val = (val << 6) | d;
        bits += 6;
        if (bits >= 8) {
            bits -= 8;
            out.push_back((unsigned char)((val >> bits) & 0xFF));
        }
    }
    return out;
}

static std::wstring TimestampName() {
    SYSTEMTIME st;
    GetLocalTime(&st);
    wchar_t b[32];
    swprintf_s(b, L"%04d%02d%02d_%02d%02d%02d", st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond);
    return b;
}

static void ToastMsg(const std::string& msg) {
    Json st = Json::makeObj();
    st.set("msg", Json::makeStr(msg));
    SendPanel("browse", st);   // 兼容：仍更新自动浏览状态行
    SendPanel("toast", st);    // 全局可见浮层（任何页面右上角弹出）
}

// ---------------- 预警信息 导入/导出（Excel 兼容 CSV） ----------------
static bool AskSavePath(const std::wstring& defName, const wchar_t* filter, const wchar_t* defExt,
                        std::wstring& outPath);  // 定义于本文件后部
// CSV 字段转义（含逗号/引号/换行时用引号包裹）
static std::string CsvEsc(const std::string& s) {
    bool need = s.find_first_of(",\"\n\r") != std::string::npos;
    if (!need) return s;
    std::string o = "\"";
    for (char c : s) {
        if (c == '"') o += "\"\"";
        else o += c;
    }
    o += '"';
    return o;
}
// ==================== 预警自动备份（只备份「预警信息」，不含实时信息）====================
// 目的：预警是人工累积的高价值数据，实时信息是流水可重采。因此自动备份只导预警，
// 格式沿用「预警信息 → 导出备份」的同一套 CSV（含 UTF-8 BOM），
// 恢复时直接用「⬆ 导入备份」选备份文件即可 —— 不新增恢复代码（DRY）。
static void LoadBackupFromIni() {
    std::string v;
    if (!(v = IniGetLine("backup_enabled")).empty()) g_bkEnabled = (v == "1");
    if (!(v = IniGetLine("backup_hours")).empty()) { int n = atoi(v.c_str()); if (n >= 0 && n <= 168) g_bkHours = n; }
    if (!(v = IniGetLine("backup_keep")).empty())  { int n = atoi(v.c_str()); if (n >= 1 && n <= 999) g_bkKeep = n; }
    if (!(v = IniGetLine("backup_last")).empty())  g_bkLast = v;
}
static void SaveBackupToIni() {
    IniSetLine("backup_enabled", g_bkEnabled ? "1" : "0");
    IniSetLine("backup_hours", std::to_string(g_bkHours));
    IniSetLine("backup_keep", std::to_string(g_bkKeep));
    IniSetLine("backup_last", g_bkLast);
}

// 预警 → CSV（与「导出备份」完全同格式，可直接用「导入备份」还原）
static std::string AlertsToCsv(int* outCount) {
    auto& C = AppCore::inst();
    auto als = C.listAlerts();
    std::string csv = "\xEF\xBB\xBF";
    csv += "平台,标题,作者,情感,备注,链接,时间\n";
    for (auto& a : als)
        csv += CsvEsc(a.platform) + "," + CsvEsc(a.title) + "," + CsvEsc(a.author) + "," +
               CsvEsc(a.sentiment) + "," + CsvEsc(a.note) + "," + CsvEsc(a.url) + "," +
               CsvEsc(a.time) + "\n";
    if (outCount) *outCount = (int)als.size();
    return csv;
}

// 清理旧备份：按文件名（alerts_YYYYMMDD_HHMMSS.csv）倒序，保留最新 keep 份
static void BackupPrune() {
    WIN32_FIND_DATAW fd;
    std::wstring pat = BkDir() + L"alerts_*.csv";
    HANDLE hFind = FindFirstFileW(pat.c_str(), &fd);
    if (hFind == INVALID_HANDLE_VALUE) return;
    std::vector<std::wstring> files;
    do {
        if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) continue;
        files.push_back(fd.cFileName);
    } while (FindNextFileW(hFind, &fd));
    FindClose(hFind);
    if ((int)files.size() <= g_bkKeep) return;
    std::sort(files.begin(), files.end(), std::greater<std::wstring>());   // 名字含时间戳 → 字典序=时间序
    int removed = 0;
    for (size_t i = g_bkKeep; i < files.size(); i++) {
        if (DeleteFileW((BkDir() + files[i]).c_str())) removed++;
    }
    if (removed) MobileDebug(("backup: pruned " + std::to_string(removed) + " old files").c_str());
}

// 立即备份一次；返回备份条数，-1 表示失败

// ===================== 完整配置备份 / 恢复（.mebbak） =====================
// 备份不仅含预警，而是整个应用状态：SQLite 全库（收藏/关键词/账号/帖子/预警/模型渠道/任务…）+ ini 全部设置。
// 容器为无压缩 ZIP（STORE），带 CRC32，可用 7-Zip/WinRAR 直接打开，便于排障与人工核对。
#pragma comment(lib, "bcrypt.lib")
#include <sqlite3.h>
#include <bcrypt.h>

static void CfgLog(const std::string& line) {
    CreateDirectoryW(L"logs", nullptr);
    FILE* f = nullptr;
    if (_wfopen_s(&f, L"logs\app.log", L"a, ccs=UTF-8") == 0 && f) {
        SYSTEMTIME st; GetLocalTime(&st);
        fwprintf(f, L"%04d-%02d-%02d %02d:%02d:%02d | %s\n", st.wYear, st.wMonth, st.wDay,
                 st.wHour, st.wMinute, st.wSecond, u8to16(line).c_str());
        fclose(f);
    }
}

static unsigned int Crc32(const unsigned char* p, size_t n) {
    static unsigned int tbl[256];
    static bool init = false;
    if (!init) {
        for (unsigned int i = 0; i < 256; i++) {
            unsigned int c = i;
            for (int k = 0; k < 8; k++) c = (c & 1) ? (0xEDB88320u ^ (c >> 1)) : (c >> 1);
            tbl[i] = c;
        }
        init = true;
    }
    unsigned int c = 0xFFFFFFFFu;
    for (size_t i = 0; i < n; i++) c = tbl[(c ^ p[i]) & 0xFF] ^ (c >> 8);
    return c ^ 0xFFFFFFFFu;
}

static std::string Sha256Hex(const std::string& data) {
    BCRYPT_ALG_HANDLE alg = nullptr;
    BCRYPT_HASH_HANDLE h = nullptr;
    std::string out;
    DWORD cbObj = 0, cbHash = 0, cbData = 0;
    if (BCryptOpenAlgorithmProvider(&alg, BCRYPT_SHA256_ALGORITHM, nullptr, 0) != 0) return out;
    if (BCryptGetProperty(alg, BCRYPT_OBJECT_LENGTH, (PUCHAR)&cbObj, sizeof(cbObj), &cbData, 0) != 0) {
        BCryptCloseAlgorithmProvider(alg, 0); return out;
    }
    if (BCryptGetProperty(alg, BCRYPT_HASH_LENGTH, (PUCHAR)&cbHash, sizeof(cbHash), &cbData, 0) != 0) {
        BCryptCloseAlgorithmProvider(alg, 0); return out;
    }
    std::vector<UCHAR> obj(cbObj), digest(cbHash);
    if (BCryptCreateHash(alg, &h, obj.data(), cbObj, nullptr, 0, 0) == 0) {
        if (BCryptHashData(h, (PUCHAR)data.data(), (ULONG)data.size(), 0) == 0 &&
            BCryptFinishHash(h, digest.data(), cbHash, 0) == 0) {
            char hex[3];
            for (DWORD i = 0; i < cbHash; i++) { sprintf_s(hex, "%02x", digest[i]); out += hex; }
        }
        BCryptDestroyHash(h);
    }
    BCryptCloseAlgorithmProvider(alg, 0);
    return out;
}

static void Put16(std::string& s, unsigned v) { s += (char)(v & 0xFF); s += (char)((v >> 8) & 0xFF); }
static void Put32(std::string& s, unsigned v) {
    s += (char)(v & 0xFF); s += (char)((v >> 8) & 0xFF); s += (char)((v >> 16) & 0xFF); s += (char)((v >> 24) & 0xFF);
}

// 写 STORE（不压缩）ZIP：entries = (文件名, 内容)
static bool ZipStoreWrite(const std::wstring& outPath,
                          const std::vector<std::pair<std::string, std::string>>& entries) {
    std::string zip;
    struct CD { std::string name; unsigned crc; unsigned size; unsigned off; };
    std::vector<CD> cds;
    for (auto& e : entries) {
        CD cd;
        cd.name = e.first; cd.size = (unsigned)e.second.size(); cd.off = (unsigned)zip.size();
        cd.crc = Crc32((const unsigned char*)e.second.data(), e.second.size());
        Put32(zip, 0x04034b50); Put16(zip, 20); Put16(zip, 0x0800); Put16(zip, 0);   // name 用 UTF-8
        Put16(zip, 0); Put16(zip, 0x21);                                             // 时间/日期（固定值）
        Put32(zip, cd.crc); Put32(zip, cd.size); Put32(zip, cd.size);
        Put16(zip, (unsigned)cd.name.size()); Put16(zip, 0);
        zip += cd.name;
        if (cd.size) zip.append(e.second);
        cds.push_back(cd);
    }
    unsigned cdStart = (unsigned)zip.size();
    for (auto& cd : cds) {
        Put32(zip, 0x02014b50); Put16(zip, 20); Put16(zip, 20); Put16(zip, 0x0800); Put16(zip, 0);
        Put16(zip, 0); Put16(zip, 0x21);
        Put32(zip, cd.crc); Put32(zip, cd.size); Put32(zip, cd.size);
        Put16(zip, (unsigned)cd.name.size()); Put16(zip, 0); Put16(zip, 0);
        Put16(zip, 0); Put16(zip, 0); Put32(zip, 0); Put32(zip, cd.off);
        zip += cd.name;
    }
    unsigned cdSize = (unsigned)zip.size() - cdStart;
    Put32(zip, 0x06054b50); Put16(zip, 0); Put16(zip, 0);
    Put16(zip, (unsigned)cds.size()); Put16(zip, (unsigned)cds.size());
    Put32(zip, cdSize); Put32(zip, cdStart); Put16(zip, 0);
    FILE* f = nullptr;
    if (_wfopen_s(&f, outPath.c_str(), L"wb") != 0 || !f) return false;
    fwrite(zip.data(), 1, zip.size(), f);
    fclose(f);
    return true;
}

static unsigned Rd16(const std::string& s, size_t p) {
    if (p + 2 > s.size()) return 0;
    return (unsigned char)s[p] | ((unsigned)(unsigned char)s[p + 1] << 8);
}
static unsigned Rd32(const std::string& s, size_t p) {
    if (p + 4 > s.size()) return 0;
    return (unsigned)(unsigned char)s[p] | ((unsigned)(unsigned char)s[p + 1] << 8) |
           ((unsigned)(unsigned char)s[p + 2] << 16) | ((unsigned)(unsigned char)s[p + 3] << 24);
}

static bool ZipStoreRead(const std::wstring& inPath, std::vector<std::pair<std::string, std::string>>& out) {
    FILE* f = nullptr;
    if (_wfopen_s(&f, inPath.c_str(), L"rb") != 0 || !f) return false;
    fseek(f, 0, SEEK_END);
    long len = ftell(f);
    fseek(f, 0, SEEK_SET);
    if (len <= 0 || len > (long)(512 * 1024 * 1024)) { fclose(f); return false; }
    std::string buf((size_t)len, 0);
    fread(&buf[0], 1, (size_t)len, f);
    fclose(f);
    // 找 EOCD
    long eocd = -1;
    for (long i = (long)buf.size() - 22; i >= 0 && i > (long)buf.size() - 66000; i--) {
        if (Rd32(buf, (size_t)i) == 0x06054b50) { eocd = i; break; }
    }
    if (eocd < 0) return false;
    unsigned nEnt = Rd16(buf, (size_t)eocd + 10);
    unsigned cdOff = Rd32(buf, (size_t)eocd + 16);
    size_t p = cdOff;
    for (unsigned i = 0; i < nEnt; i++) {
        if (Rd32(buf, p) != 0x02014b50) return false;
        unsigned method = Rd16(buf, p + 10);
        unsigned crc = Rd32(buf, p + 16);
        unsigned csize = Rd32(buf, p + 20), usize = Rd32(buf, p + 24);
        unsigned nlen = Rd16(buf, p + 28), elen = Rd16(buf, p + 30), clen = Rd16(buf, p + 32);
        unsigned lho = Rd32(buf, p + 42);
        std::string name = buf.substr(p + 46, nlen);
        p += 46 + nlen + elen + clen;
        if (method != 0) return false;                       // 只支持 STORE
        if (csize != usize) return false;
        if (lho + 30 > buf.size()) return false;
        unsigned lnlen = Rd16(buf, lho + 26), lelen = Rd16(buf, lho + 28);
        size_t dataOff = (size_t)lho + 30 + lnlen + lelen;
        if (dataOff + csize > buf.size()) return false;
        std::string data = buf.substr(dataOff, csize);
        if (Crc32((const unsigned char*)data.data(), data.size()) != crc) return false;
        out.push_back(std::make_pair(name, data));
    }
    return !out.empty();
}

// SQLite 在线快照：VACUUM INTO（含 WAL 未落盘内容，一致性强于文件复制）
static bool DbSnapshotTo(const std::wstring& dst) {
    std::wstring dbsrc = AppDir() + L"mediaeye.db";
    if (::GetFileAttributesW(dbsrc.c_str()) == INVALID_FILE_ATTRIBUTES) return false;
    ::DeleteFileW(dst.c_str());
    sqlite3* db = nullptr;
    if (sqlite3_open(u16to8(dbsrc).c_str(), &db) != SQLITE_OK) { if (db) sqlite3_close(db); return false; }
    std::string sql = "VACUUM INTO '" + u16to8(dst) + "'";
    char* errmsg = nullptr;
    bool ok = sqlite3_exec(db, sql.c_str(), nullptr, nullptr, &errmsg) == SQLITE_OK;
    if (errmsg) sqlite3_free(errmsg);
    sqlite3_close(db);
    return ok;
}

static std::string ReadWholeFile(const std::wstring& p) {
    std::string out;
    FILE* f = nullptr;
    if (_wfopen_s(&f, p.c_str(), L"rb") != 0 || !f) return out;
    fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET);
    if (n > 0) { out.resize((size_t)n); fread(&out[0], 1, (size_t)n, f); }
    fclose(f);
    return out;
}

static void CfgReport(const std::string& kind, bool ok, const std::string& msg, const std::string& path = "") {
    Json d = Json::makeObj();
    d.set("ok", Json::makeBool(ok));
    d.set("msg", Json::makeStr(msg));
    if (!path.empty()) d.set("path", Json::makeStr(path));
    PanelSendJson(kind, d.dump());
}

static void CfgBackup(const std::string& wantPath) {
    std::wstring outPath;
    if (!wantPath.empty()) {
        outPath = u8to16(wantPath);
    } else {
        wchar_t buf[MAX_PATH] = {};
        SYSTEMTIME st; GetLocalTime(&st);
        swprintf_s(buf, L"MediaEyeBrowser-全量备份-%04d%02d%02d-%02d%02d.mebbak",
                   st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute);
        OPENFILENAMEW ofn = { sizeof(ofn) };
        ofn.hwndOwner = g_hwnd;
        ofn.lpstrFilter = L"MediaEye 备份 (*.mebbak)\0*.mebbak\0所有文件\0*.*\0";
        ofn.lpstrFile = buf;
        ofn.nMaxFile = MAX_PATH;
        ofn.lpstrDefExt = L"mebbak";
        ofn.Flags = OFN_OVERWRITEPROMPT | OFN_PATHMUSTEXIST;
        ofn.lpstrTitle = L"备份全部配置与数据";
        if (!GetSaveFileNameW(&ofn)) { CfgReport("cfg_result", false, "已取消备份"); return; }
        outPath = buf;
    }
    // 1) 快照数据库到临时文件
    std::wstring tmpDb = outPath + L".dbtmp";
    if (!DbSnapshotTo(tmpDb)) {
        CfgReport("cfg_result", false, "数据库快照失败（VACUUM INTO）：请确认磁盘空间与权限");
        return;
    }
    std::string dbData = ReadWholeFile(tmpDb);
    ::DeleteFileW(tmpDb.c_str());
    if (dbData.empty()) { CfgReport("cfg_result", false, "数据库快照为空"); return; }
    std::string iniData = ReadWholeFile(IniPath());

    // 2) 统计各表行数（写进 manifest，恢复后可比对）
    Json counts = Json::makeObj();
    {
        std::wstring tmp2 = outPath + L".stmp";
        FILE* f = nullptr;
        if (_wfopen_s(&f, tmp2.c_str(), L"wb") == 0 && f) { fwrite(dbData.data(), 1, dbData.size(), f); fclose(f); }
        sqlite3* db = nullptr;
        if (sqlite3_open(u16to8(tmp2).c_str(), &db) == SQLITE_OK) {
            const char* tables[] = { "bookmarks", "keywords", "accounts", "posts", "alerts",
                                     "llm_channels", "agent_memories", "tasks", "ingest_stats" };
            for (const char* t : tables) {
                std::string q = std::string("select count(*) from ") + t;
                sqlite3_stmt* s = nullptr;
                if (sqlite3_prepare_v2(db, q.c_str(), -1, &s, nullptr) == SQLITE_OK && s) {
                    if (sqlite3_step(s) == SQLITE_ROW) counts.set(t, Json::makeNum((double)sqlite3_column_int(s, 0)));
                    sqlite3_finalize(s);
                }
            }
            sqlite3_close(db);
        }
        ::DeleteFileW(tmp2.c_str());
    }

    // 3) 写 manifest + 打包
    SYSTEMTIME st; GetLocalTime(&st);
    char iso[64];
    sprintf_s(iso, "%04d-%02d-%02dT%02d:%02d:%02d", st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond);
    Json man = Json::makeObj();
    man.set("app", Json::makeStr("MediaEyeBrowser"));
    man.set("format", Json::makeNum(1));
    man.set("created", Json::makeStr(iso));
    man.set("dbBytes", Json::makeNum((double)dbData.size()));
    man.set("iniBytes", Json::makeNum((double)iniData.size()));
    man.set("dbSha256", Json::makeStr(Sha256Hex(dbData)));
    man.set("iniSha256", Json::makeStr(Sha256Hex(iniData)));
    man.set("counts", counts);

    std::vector<std::pair<std::string, std::string>> entries;
    entries.push_back(std::make_pair(std::string("manifest.json"), man.dump()));
    entries.push_back(std::make_pair(std::string("mediaeye.db"), dbData));
    entries.push_back(std::make_pair(std::string("mediaeye.ini"), iniData));
    if (!ZipStoreWrite(outPath, entries)) {
        CfgReport("cfg_result", false, "写入备份文件失败（路径不可写？）");
        return;
    }
    std::string msg = "备份完成：" + u16to8(outPath) + "（" +
                      std::to_string((dbData.size() + iniData.size()) / 1024) + " KB，含数据库与全部设置）";
    CfgLog("[INFO] " + msg);
    CfgReport("cfg_result", true, msg, u16to8(outPath));
}

static void CfgRestore(const std::string& wantPath, bool force) {
    std::wstring inPath;
    if (!wantPath.empty()) {
        inPath = u8to16(wantPath);
    } else {
        wchar_t buf[MAX_PATH] = {};
        OPENFILENAMEW ofn = { sizeof(ofn) };
        ofn.hwndOwner = g_hwnd;
        ofn.lpstrFilter = L"MediaEye 备份 (*.mebbak)\0*.mebbak\0所有文件\0*.*\0";
        ofn.lpstrFile = buf;
        ofn.nMaxFile = MAX_PATH;
        ofn.Flags = OFN_FILEMUSTEXIST | OFN_PATHMUSTEXIST;
        ofn.lpstrTitle = L"恢复全部配置与数据";
        if (!GetOpenFileNameW(&ofn)) { CfgReport("cfg_result", false, "已取消恢复"); return; }
        inPath = buf;
    }
    if (::GetFileAttributesW(inPath.c_str()) == INVALID_FILE_ATTRIBUTES) {
        CfgReport("cfg_result", false, "备份文件不存在"); return;
    }
    std::vector<std::pair<std::string, std::string>> ents;
    if (!ZipStoreRead(inPath, ents)) { CfgReport("cfg_result", false, "备份文件损坏或格式不支持（需 .mebbak）"); return; }
    std::string manRaw, dbData, iniData;
    for (auto& e : ents) {
        if (e.first == "manifest.json") manRaw = e.second;
        else if (e.first == "mediaeye.db") dbData = e.second;
        else if (e.first == "mediaeye.ini") iniData = e.second;
    }
    if (manRaw.empty() || dbData.empty()) { CfgReport("cfg_result", false, "备份缺少 manifest 或数据库"); return; }
    Json man = Json::parse(manRaw);
    if (man.type != Json::OBJ) { CfgReport("cfg_result", false, "manifest 解析失败"); return; }
    std::string wantDb = (man.get("dbSha256") && man.get("dbSha256")->type == Json::STR) ? man.get("dbSha256")->str : "";
    if (!wantDb.empty() && Sha256Hex(dbData) != wantDb) {
        CfgReport("cfg_result", false, "数据库校验失败（SHA256 不符），已中止恢复"); return;
    }
    std::string cntText;
    if (const Json* c = man.get("counts")) {
        if (c->type == Json::OBJ) {
            for (auto& kv : c->obj)
                if (kv.second.type == Json::NUM) cntText += kv.first + "=" + std::to_string((long long)kv.second.num) + " ";
        }
    }
    std::string msgText = "将恢复备份中的全部数据与设置：\r\n\r\n" + cntText + "\r\n\r\n" +
                          "当前数据会先自动备份到 backup\\pre_restore_*，然后关闭程序并重启完成恢复。\r\n\r\n继续？";
    if (!force && MessageBoxW(g_hwnd, u8to16(msgText).c_str(), L"恢复全部配置与数据",
                              MB_ICONWARNING | MB_YESNO | MB_DEFBUTTON2) != IDYES) {
        CfgReport("cfg_result", false, "已取消恢复"); return;
    }
    // 1) 安全备份当前数据
    SYSTEMTIME st; GetLocalTime(&st);
    wchar_t safe[MAX_PATH];
    swprintf_s(safe, L"%sbackup\\pre_restore_%04d%02d%02d_%02d%02d%02d",
               AppDir().c_str(), st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond);
    CreateDirectoryW((AppDir() + L"backup").c_str(), nullptr);
    CreateDirectoryW(safe, nullptr);
    std::wstring safeDir = safe;
    ::CopyFileW((AppDir() + L"mediaeye.db").c_str(), (safeDir + L"\\mediaeye.db").c_str(), FALSE);
    ::CopyFileW((AppDir() + L"mediaeye.db-wal").c_str(), (safeDir + L"\\mediaeye.db-wal").c_str(), FALSE);
    ::CopyFileW((AppDir() + L"mediaeye.db-shm").c_str(), (safeDir + L"\\mediaeye.db-shm").c_str(), FALSE);
    ::CopyFileW(IniPath().c_str(), (safeDir + L"\\mediaeye.ini").c_str(), FALSE);

    // 2) 落盘待替换文件 + 批处理（关程序后替换并重启）
    std::wstring stage = AppDir() + L".restore";
    CreateDirectoryW(stage.c_str(), nullptr);
    auto writeFile = [&](const std::wstring& p, const std::string& d) {
        FILE* f = nullptr;
        if (_wfopen_s(&f, p.c_str(), L"wb") == 0 && f) { fwrite(d.data(), 1, d.size(), f); fclose(f); return true; }
        return false;
    };
    if (!writeFile(stage + L"\\mediaeye.db", dbData) || !writeFile(stage + L"\\mediaeye.ini", iniData)) {
        CfgReport("cfg_result", false, "写入临时文件失败（磁盘空间/权限）"); return;
    }
    std::wstring bat = AppDir() + L"_do_restore.cmd";
    {
        std::wstring b;
        b += L"@echo off\r\n";
        b += L"setlocal\r\n";
        b += L"set LOG=\"" + AppDir() + L"_restore.log\"\r\n";
        b += L"echo [start] %DATE% %TIME% > %LOG%\r\n";
        b += L":waitproc\r\n";
        b += L"tasklist /fi \"imagename eq MediaEyeBrowser.exe\" | find /i \"MediaEyeBrowser.exe\" >nul\r\n";
        b += L"if not errorlevel 1 ( ping -n 2 127.0.0.1 >nul & goto waitproc )\r\n";
        b += L"echo [app exited] >> %LOG%\r\n";
        b += L"taskkill /f /im MediaEyeBrowser.exe >nul 2>&1\r\n";
        b += L"echo [kill fallback done] >> %LOG%\r\n";
        b += L"del /f /q \"" + AppDir() + L"mediaeye.db-wal\" >> %LOG% 2>&1\r\n";
        b += L"del /f /q \"" + AppDir() + L"mediaeye.db-shm\" >> %LOG% 2>&1\r\n";
        b += L"del /f /q \"" + AppDir() + L"mediaeye.db\" >> %LOG% 2>&1\r\n";
        b += L"move /y \"" + stage + L"\\mediaeye.db\" \"" + AppDir() + L"mediaeye.db\" >> %LOG% 2>&1\r\n";
        b += L"copy /y \"" + stage + L"\\mediaeye.ini\" \"" + IniPath() + L"\" >> %LOG% 2>&1\r\n";
        b += L"echo [files replaced] >> %LOG%\r\n";
        b += L"echo. > \"" + AppDir() + L".restored_once\"\r\n";
        b += L"rmdir /s /q \"" + stage + L"\"\r\n";
        b += L"start \"\" \"" + AppDir() + L"MediaEyeBrowser.exe\"\r\n";
        b += L"echo [restarted] >> %LOG%\r\n";
        b += L"del /f /q \"%~f0\"\r\n";
        int need = WideCharToMultiByte(CP_ACP, 0, b.c_str(), (int)b.size(), nullptr, 0, nullptr, nullptr);
        std::string ab(need > 0 ? need : 0, 0);
        if (need > 0) WideCharToMultiByte(CP_ACP, 0, b.c_str(), (int)b.size(), &ab[0], need, nullptr, nullptr);
        FILE* f = nullptr;
        if (_wfopen_s(&f, bat.c_str(), L"wb") != 0 || !f) { CfgReport("cfg_result", false, "无法写入恢复脚本"); return; }
        fwrite(ab.data(), 1, ab.size(), f);                              // ANSI 批处理（cmd 直接可执行）
        fclose(f);
    }
    CfgLog("[INFO] 恢复已排程：" + u16to8(inPath) + " 安全备份=" + u16to8(safeDir));
    CfgReport("cfg_result", true, "恢复已开始：程序即将重启并载入备份（当前数据已存至 backup\\pre_restore_*）");
    ToastMsg("正在恢复全部配置，程序将自动重启…");
    Sleep(600);
    // 3) 启动批处理并退出（释放 SQLite 句柄）
    ShellExecuteW(nullptr, L"open", bat.c_str(), nullptr, AppDir().c_str(), SW_HIDE);
    Sleep(400);
    // 直接终止自身：恢复必须先释放 SQLite 句柄，WM_CLOSE 可能被关闭确认/托盘逻辑拦截
    TerminateProcess(GetCurrentProcess(), 0);
}

static int AlertBackupNow(const char* reason) {
    CreateDirectoryW(BkDir().c_str(), nullptr);
    int cnt = 0;
    std::string csv = AlertsToCsv(&cnt);
    std::wstring name = L"alerts_" + TimestampName() + L".csv";
    std::wstring full = BkDir() + name;
    FILE* f = nullptr;
    if (_wfopen_s(&f, full.c_str(), L"wb") != 0 || !f) {
        MobileDebug(("backup: FAILED write " + u16to8(full)).c_str());
        return -1;
    }
    fwrite(csv.data(), 1, csv.size(), f);
    fclose(f);
    g_bkLastN = cnt;
    {
        // 记录本次备份时间（用文件时间，展示方便）
        time_t t = time(nullptr);
        tm lt{};
        localtime_s(&lt, &t);
        char b[32] = {};
        strftime(b, sizeof(b), "%Y-%m-%d %H:%M", &lt);
        g_bkLast = b;
    }
    SaveBackupToIni();
    BackupPrune();
    MobileDebug(("backup: alerts=" + std::to_string(cnt) + " -> " + u16to8(name) +
                 " (" + reason + ", keep " + std::to_string(g_bkKeep) + ")").c_str());
    return cnt;
}

// 定时器/启动时调用：到期才备份（hours=0 → 仅启动）
static void AlertBackupTick(bool startup) {
    if (!g_bkEnabled) return;
    if (!startup && g_bkHours <= 0) return;
    // 到期判断：backup_last 形如 "YYYY-MM-DD HH:MM"
    if (!g_bkLast.empty() && g_bkHours > 0) {
        int Y = 0, M = 0, D = 0, h = 0, m = 0;
        if (sscanf_s(g_bkLast.c_str(), "%d-%d-%d %d:%d", &Y, &M, &D, &h, &m) == 5) {
            tm lt{};
            lt.tm_year = Y - 1900; lt.tm_mon = M - 1; lt.tm_mday = D;
            lt.tm_hour = h; lt.tm_min = m; lt.tm_isdst = -1;
            time_t last = mktime(&lt);
            double hrs = difftime(time(nullptr), last) / 3600.0;
            if (hrs < (double)g_bkHours && hrs >= 0) return;      // 还没到期
        }
    }
    AlertBackupNow(startup ? "startup" : "timer");
}

static Json BuildBackupState() {
    Json o = Json::makeObj();
    o.set("enabled", Json::makeBool(g_bkEnabled));
    o.set("hours", Json::makeNum(g_bkHours));
    o.set("keep", Json::makeNum(g_bkKeep));
    o.set("last", Json::makeStr(g_bkLast));
    o.set("lastCount", Json::makeNum(g_bkLastN));
    // 现有备份份数
    int files = 0;
    WIN32_FIND_DATAW fd;
    HANDLE hFind = FindFirstFileW((BkDir() + L"alerts_*.csv").c_str(), &fd);
    if (hFind != INVALID_HANDLE_VALUE) {
        do { if (!(fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY)) files++; } while (FindNextFileW(hFind, &fd));
        FindClose(hFind);
    }
    o.set("files", Json::makeNum(files));
    o.set("dir", Json::makeStr(u16to8(BkDir())));
    o.set("alerts", Json::makeNum((long long)AppCore::inst().listAlerts().size()));
    return o;
}

static void AlertExportToCsv() {
    auto& C = AppCore::inst();
    auto als = C.listAlerts();
    std::string csv = "\xEF\xBB\xBF";  // UTF-8 BOM（Excel 双击中文不乱码）
    csv += "平台,标题,作者,情感,备注,链接,时间\n";
    for (auto& a : als)
        csv += CsvEsc(a.platform) + "," + CsvEsc(a.title) + "," + CsvEsc(a.author) + "," +
               CsvEsc(a.sentiment) + "," + CsvEsc(a.note) + "," + CsvEsc(a.url) + "," +
               CsvEsc(a.time) + "\n";
    std::wstring path;
    // 默认文件名用纯 ASCII（避免中文经 ANSI fopen 写盘乱码）；实际写盘走 _wfopen 宽字符
    if (!AskSavePath(L"alerts_" + TimestampName() + L".csv", L"Excel/CSV 文件 (*.csv)\0*.csv\0\0", L"csv", path))
        return;
    FILE* f = nullptr;
    if (_wfopen_s(&f, path.c_str(), L"wb") == 0 && f) {
        fwrite(csv.data(), 1, csv.size(), f);
        fclose(f);
        ToastMsg("已导出预警 " + std::to_string(als.size()) + " 条 → " + u16to8(path));
    } else {
        ToastMsg("导出失败（无法写入文件）");
    }
}
// 简单 CSV 行解析（引号感知）
static std::vector<std::string> CsvLine(const std::string& line) {
    std::vector<std::string> out;
    std::string cur;
    bool q = false;
    for (size_t i = 0; i < line.size(); i++) {
        char c = line[i];
        if (q) {
            if (c == '"' && i + 1 < line.size() && line[i + 1] == '"') { cur += '"'; i++; }
            else if (c == '"') q = false;
            else cur += c;
        } else if (c == '"') q = true;
        else if (c == ',') { out.push_back(cur); cur.clear(); }
        else if (c == '\r' || c == '\n') break;
        else cur += c;
    }
    out.push_back(cur);
    return out;
}
static void AlertImportFromCsv() {
    // 系统打开对话框选 CSV
    wchar_t file[MAX_PATH] = {};
    OPENFILENAMEW ofn = {};
    ofn.lStructSize = sizeof(ofn);
    ofn.hwndOwner = g_hwnd;
    ofn.lpstrFilter = L"CSV 文件 (*.csv)\0*.csv\0所有文件 (*.*)\0*.*\0\0";
    ofn.lpstrFile = file;
    ofn.nMaxFile = MAX_PATH;
    ofn.lpstrInitialDir = (AppDir() + L"captures").c_str();
    ofn.Flags = OFN_FILEMUSTEXIST | OFN_PATHMUSTEXIST | OFN_EXPLORER;
    if (!GetOpenFileNameW(&ofn)) return;
    FILE* f = nullptr;
    if (_wfopen_s(&f, file, L"rb") != 0 || !f) { ToastMsg("导入失败：无法读取文件"); return; }
    std::string all;
    char buf[8192];
    size_t n;
    while ((n = fread(buf, 1, sizeof(buf), f)) > 0) all.append(buf, n);
    fclose(f);
    if (all.size() >= 3 && (unsigned char)all[0] == 0xEF) all = all.substr(3);  // 去 BOM
    auto& C = AppCore::inst();
    int ok = 0;
    size_t pos = 0;
    bool first = true;
    while (pos < all.size()) {
        size_t e = all.find('\n', pos);
        std::string line = (e == std::string::npos) ? all.substr(pos) : all.substr(pos, e - pos);
        pos = (e == std::string::npos) ? all.size() : e + 1;
        if (line.empty() || line.find_first_not_of(",\r ") == std::string::npos) continue;
        if (first) { first = false; continue; }  // 表头
        auto fld = CsvLine(line);
        if (fld.size() < 2) continue;
        // 平台,标题,作者,情感,备注,链接,时间
        std::string pl = fld[0], ti = fld[1];
        std::string au = fld.size() > 2 ? fld[2] : "";
        std::string se = fld.size() > 3 ? fld[3] : "";
        std::string no = fld.size() > 4 ? fld[4] : "";
        std::string ur = fld.size() > 5 ? fld[5] : "";
        if (ti.empty()) continue;
        if (pl.empty() || pl == "generic") pl = ur.empty() ? "generic" : PlatformFromUrl(ur);  // 从链接推断平台
        if (C.addAlert(pl.empty() ? "generic" : pl, ti, au, se, no, ur)) ok++;
    }
    PostMessageW(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);
    PushState();
    ToastMsg("导入完成：新增预警 " + std::to_string(ok) + " 条");
}
static void AlertClearAll() {
    AppCore::inst().clearAlerts();
    PostMessageW(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);
    PushState();
    ToastMsg("预警信息已全部清空");
}

// 弹出系统"保存"对话框：选位置 + 可改文件名；返回 false=用户取消
static bool AskSavePath(const std::wstring& defName, const wchar_t* filter, const wchar_t* defExt,
                        std::wstring& outPath) {
    std::wstring dir = AppDir() + L"captures";
    CreateDirectoryW(dir.c_str(), nullptr);
    wchar_t file[MAX_PATH] = {};
    wcscpy_s(file, defName.c_str());
    OPENFILENAMEW ofn = {};
    ofn.lStructSize = sizeof(ofn);
    ofn.hwndOwner = g_hwnd;
    ofn.lpstrFilter = filter;
    ofn.lpstrFile = file;
    ofn.nMaxFile = MAX_PATH;
    ofn.lpstrInitialDir = dir.c_str();
    ofn.lpstrDefExt = defExt;
    ofn.Flags = OFN_OVERWRITEPROMPT | OFN_PATHMUSTEXIST | OFN_EXPLORER;
    if (!GetSaveFileNameW(&ofn)) return false;  // 用户取消
    outPath = file;
    return true;
}

// ---------------- 预警分析报告导出（Markdown + UTF-8 BOM） ----------------
static std::string MdEsc(const std::string& s) {
    std::string o;
    for (char ch : s) {
        if (ch == '\r' || ch == '\n') o += ' ';
        else if (ch == '|') o += ' ';
        else o += ch;
    }
    return o;
}
static std::string BuildAlertReportMd(const std::string& range) {
    auto& C = AppCore::inst();
    SYSTEMTIME stt;
    GetLocalTime(&stt);
    char tbuf[32];
    sprintf_s(tbuf, "%04d-%02d-%02d %02d:%02d", stt.wYear, stt.wMonth, stt.wDay, stt.wHour, stt.wMinute);
    char d10[16];
    sprintf_s(d10, "%04d-%02d-%02d", stt.wYear, stt.wMonth, stt.wDay);
    std::vector<Alert> als;
    for (auto& a : C.listAlerts())
        if (range != "today" || a.time.compare(0, 10, d10) == 0) als.push_back(a);
    std::map<std::string, int> plat, sent;
    int lv[6] = { 0, 0, 0, 0, 0, 0 };
    for (auto& a : als) {
        plat[a.platform.empty() ? "未知" : a.platform]++;
        sent[a.sentiment.empty() ? "未标" : a.sentiment]++;
        lv[(a.severity >= 1 && a.severity <= 5) ? a.severity : 3]++;
    }
    std::string md = "# 舆情预警分析报告\n\n- 生成时间：" + std::string(tbuf) +
                     "\n- 统计范围：" + (range == "today" ? "今日预警" : "全部预警") +
                     "\n- 预警总数：" + std::to_string(als.size()) + " 条\n\n";
    md += "## 一、等级分布\n\n| 等级 | 数量 |\n|---|---|\n";
    for (int i = 5; i >= 1; i--) md += "| " + std::to_string(i) + " 级 | " + std::to_string(lv[i]) + " |\n";
    md += "\n## 二、平台分布\n\n| 平台 | 数量 |\n|---|---|\n";
    for (auto& pp : plat) md += "| " + MdEsc(pp.first) + " | " + std::to_string(pp.second) + " |\n";
    md += "\n## 三、情感分布\n\n| 情感 | 数量 |\n|---|---|\n";
    for (auto& pp : sent) md += "| " + MdEsc(pp.first) + " | " + std::to_string(pp.second) + " |\n";
    md += "\n## 四、预警明细（按等级降序）\n\n| 时间 | 平台 | 等级 | 情感 | 标题 | 研判/备注 |\n|---|---|---|---|---|---|\n";
    std::vector<Alert> sorted = als;
    std::sort(sorted.begin(), sorted.end(), [](const Alert& x, const Alert& y) {
        return x.severity > y.severity || (x.severity == y.severity && x.id > y.id); });
    for (auto& a : sorted)
        md += "| " + MdEsc(a.time) + " | " + MdEsc(a.platform) + " | " + std::to_string(a.severity) +
               " | " + MdEsc(a.sentiment) + " | " + MdEsc(a.title) + " | " + MdEsc(a.note) + " |\n";
    md += "\n> 由 MediaEyeBrowser 生成";
    return md;
}
static void AlertReportExport(const std::string& range) {
    std::string md = "\xEF\xBB\xBF" + BuildAlertReportMd(range);  // UTF-8 BOM
    std::wstring path;
    if (!AskSavePath(L"alert_report_" + TimestampName() + L".md",
                     L"Markdown 报告 (*.md)\0*.md\0文本文件 (*.txt)\0*.txt\0所有文件 (*.*)\0*.*\0\0",
                     L"md", path))
        return;
    FILE* f = nullptr;
    if (_wfopen_s(&f, path.c_str(), L"wb") == 0 && f) {
        fwrite(md.data(), 1, md.size(), f);
        fclose(f);
        ToastMsg("报告已导出 → " + u16to8(path));
    } else ToastMsg("报告导出失败（无法写入文件）");
}

static bool SaveBase64ToPath(const std::wstring& path, const std::wstring& base64data) {
    auto bytes = Base64Decode(u16to8(base64data));
    if (bytes.empty()) return false;
    HANDLE h = CreateFileW(path.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (h == INVALID_HANDLE_VALUE) return false;
    DWORD written = 0;
    WriteFile(h, bytes.data(), (DWORD)bytes.size(), &written, nullptr);
    CloseHandle(h);
    return written == (DWORD)bytes.size();
}

static void RunCdp(ICoreWebView2* wv, const std::wstring& method, const std::wstring& params,
                   std::function<void(HRESULT, const std::wstring&)> cb) {
    if (!wv) return;
    ComPtr<ICoreWebView2_5> wv5;
    if (FAILED(wv->QueryInterface(__uuidof(ICoreWebView2_5), (void**)&wv5))) return;
    wv5->CallDevToolsProtocolMethod(method.c_str(), params.c_str(),
        Make<CDPMethodHandler>(std::move(cb)).Get());
}

// ================= 浏览器伪装（UA 预设 + doc-start 指纹脚本） =================
// ================= 崩溃转储（MiniDump，便于事后定位）=================
#include <dbghelp.h>
#pragma comment(lib, "dbghelp.lib")
static LONG WINAPI MebCrashHandler(EXCEPTION_POINTERS* ep) {
    CreateDirectoryW(L"crash", nullptr);
    SYSTEMTIME st{}; GetLocalTime(&st);
    wchar_t name[80] = {};
    _snwprintf_s(name, _TRUNCATE, L"crash\\crash_%04d%02d%02d_%02d%02d%02d.dmp",
                 st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond);
    HANDLE hf = CreateFileW(name, GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (hf != INVALID_HANDLE_VALUE) {
        MINIDUMP_EXCEPTION_INFORMATION ei{};
        ei.ThreadId = GetCurrentThreadId();
        ei.ExceptionPointers = ep;
        ei.ClientPointers = FALSE;
        MiniDumpWriteDump(GetCurrentProcess(), GetCurrentProcessId(), hf,
                          (MINIDUMP_TYPE)(MiniDumpWithDataSegs | MiniDumpWithHandleData),
                          ep ? &ei : nullptr, nullptr, nullptr);
        CloseHandle(hf);
    }
    MobileDebug("CRASH: unhandled exception -> crash\\*.dmp");
    return EXCEPTION_EXECUTE_HANDLER;
}

void MobileDebug(const char* s) {
    if (!s) return;
    LogRotateIfBig(L"mobile_debug.log");
    FILE* f = nullptr;
    if (_wfopen_s(&f, L"mobile_debug.log", L"ab") == 0 && f) {
        fwrite(s, 1, strlen(s), f);
        fwrite("\n", 1, 1, f);
        fclose(f);
    }
}
static BrowserTab* TabOfWebview(ICoreWebView2* wv) {
    for (auto& t : g_tabs) if (t.webview.Get() == wv) return &t;
    return nullptr;
}
// doc-start 注入脚本（ASCII）：按 UA 特征自决定伪装/还原（UA 由 Settings2 在导航前改写）
static void SpoofRemoveDocScript(ICoreWebView2* wv) {
    BrowserTab* t = TabOfWebview(wv);
    if (!t || t->mobileScriptId[0] == 0) return;
    ComPtr<ICoreWebView2_10> w10;
    if (SUCCEEDED(wv->QueryInterface(IID_PPV_ARGS(&w10))))
        w10->RemoveScriptToExecuteOnDocumentCreated(t->mobileScriptId);
    t->mobileScriptId[0] = 0;
    MobileDebug("spoof: docscript removed");
}
// 应用/还原浏览器伪装：UA（Settings2）+ doc-start 指纹脚本
static void ApplySpoof(ICoreWebView2* wv, bool on) {
    if (!wv) return;
    ComPtr<ICoreWebView2Settings> s;
    if (SUCCEEDED(wv->get_Settings(&s))) {
        ComPtr<ICoreWebView2Settings2> s2;
        if (SUCCEEDED(s->QueryInterface(IID_PPV_ARGS(&s2)))) {
            if (g_uaDesktop.empty()) {
                LPWSTR ua = nullptr;
                if (SUCCEEDED(s2->get_UserAgent(&ua)) && ua) { g_uaDesktop = ua; CoTaskMemFree(ua); }
                MobileDebug(("spoof: desktopUA len=" + std::to_string(g_uaDesktop.size())).c_str());
            }
            const wchar_t* want = on ? UaOfProfile(g_uaProfile) : (g_uaDesktop.empty() ? nullptr : g_uaDesktop.c_str());
            if (want) {
                s2->put_UserAgent(want);
                MobileDebug(on ? ("spoof: UA->profile" + std::to_string(g_uaProfile)).c_str()
                               : "spoof: UA->desktop");
            }
        }
    }
    if (on) {
        BrowserTab* t = TabOfWebview(wv);
        if (t && t->mobileScriptId[0] == 0) {
            wv->AddScriptToExecuteOnDocumentCreated(kSpoofJs,
                Make<DocScriptHandler>([wv](HRESULT, LPCWSTR id) {
                    BrowserTab* tt = TabOfWebview(wv);
                    if (tt && id) { tt->mobileScriptId[0] = 0; wcsncpy_s(tt->mobileScriptId, id, _TRUNCATE); }
                    MobileDebug("spoof: docscript registered");
                }).Get());
        }
    } else {
        SpoofRemoveDocScript(wv);
    }
}
// 切换伪装预设：应用/还原所有浏览器标签；活动标签已加载则刷新一次立即生效
static void SetSpoofProfile(int p) {
    if (p < 0 || p > 6) return;
    if (g_uaProfile == p) { PushState(); return; }
    g_uaProfile = p;
    bool on = p != 0;
    bool reloadActive = false;
    for (auto& t : g_tabs) {
        if (!t.webview) continue;
        if (on || t.mobileApplied) ApplySpoof(t.webview.Get(), on);
        if (on && &t == ActiveTab() && !t.url.empty() &&
            (t.url.find(L"http://") == 0 || t.url.find(L"https://") == 0)) reloadActive = true;
    }
    SaveSpoofToIni();
    PushState();
    if (reloadActive && ActiveTab() && ActiveTab()->webview) ActiveTab()->webview->Reload();
    ToastMsg(on ? (std::string("浏览器伪装：") + NameOfProfile(p) +
                    "（UA+指纹，已开标签即时刷新；平台登录态按身份隔离，若提示未登录请重新登录一次）")
                : "浏览器伪装：已还原为真实浏览器指纹");
    if (on) SetTimer(g_hwnd, ID_ACC_TIMER, 3500, nullptr);  // 切换后延迟全量刷新账号登录态
    MobileDebug(on ? ("spoof: profile=" + std::to_string(p)).c_str() : "spoof: profile=0");
}
static void SaveSpoofToIni() {
    IniSetLine("ua_profile", std::to_string(g_uaProfile));
}
static void LoadSpoofFromIni() {
    std::string v = IniGetLine("ua_profile");
    if (v.empty()) {  // 旧键迁移：mobile_emu=1 → 苹果手机预设
        if (IniGetLine("mobile_emu") == "1") { g_uaProfile = 6; SaveSpoofToIni(); }
        return;
    }
    int p = atoi(v.c_str());
    if (p >= 0 && p <= 6) g_uaProfile = p;
    MobileDebug(("spoof: ini profile=" + std::to_string(g_uaProfile)).c_str());
}

// 从 CDP 返回的 JSON 文本里取 "key":<number>
static double CdpNum(const std::string& s, const char* key) {
    std::string k = std::string("\"") + key + "\":";
    size_t p = s.find(k);
    if (p == std::string::npos) return -1;
    p += k.size();
    while (p < s.size() && (s[p] == ' ' || s[p] == '\t')) p++;
    char* end = nullptr;
    double v = strtod(s.c_str() + p, &end);
    return (end && end != s.c_str() + p) ? v : -1;
}

// 截取当前页面（整页）：CDP 截图 → 写入路径
// 流程：Page.getLayoutMetrics 取整页内容尺寸 → captureScreenshot + clip + captureBeyondViewport
//      超长页（>16000 CSS px）等比降采样，避免位图过大
static const double kCaptureMaxH = 16000.0;

static void CapturePageTo(const std::wstring& path) {
    BrowserTab* t = ActiveTab();
    if (!t || !t->webview) { ToastMsg("当前没有可截图的页面"); return; }
    ComPtr<ICoreWebView2> wv = t->webview;
    auto saveShot = [path](HRESULT err, const std::wstring& json, int pw, int ph) {
        if (FAILED(err) || json.empty()) { ToastMsg("网页截图失败"); return; }
        std::string s = u16to8(json);
        size_t p = s.find("\"data\":\"");
        if (p == std::string::npos) { ToastMsg("网页截图失败(无数据)"); return; }
        p += 8;
        size_t q = s.find('"', p);
        std::string b64 = q == std::string::npos ? s.substr(p) : s.substr(p, q - p);
        if (SaveBase64ToPath(path, u8to16(b64))) {
            std::string dim = (pw > 0 && ph > 0) ? ("（整页 " + std::to_string(pw) + "×" + std::to_string(ph) + "）") : "";
            ToastMsg("网页截图已保存" + dim + "：" + u16to8(path));
        } else {
            ToastMsg("网页截图保存失败");
        }
    };
    RunCdp(wv.Get(), L"Page.getLayoutMetrics", L"{}",
        [path, wv, saveShot](HRESULT err, const std::wstring& json) {
            double w = -1, h = -1;
            if (SUCCEEDED(err) && !json.empty()) {
                std::string s = u16to8(json);
                // 优先 cssContentSize（CSS 像素，不受缩放影响），否则 contentSize
                size_t p = s.find("\"cssContentSize\":");
                std::string sub = (p != std::string::npos) ? s.substr(p) : s;
                if (p == std::string::npos) { size_t q2 = s.find("\"contentSize\":"); if (q2 != std::string::npos) sub = s.substr(q2); }
                w = CdpNum(sub, "width");
                h = CdpNum(sub, "height");
            }
            if (w <= 0 || h <= 0) {   // 取不到尺寸：退回可视区截图
                RunCdp(wv.Get(), L"Page.captureScreenshot", L"{\"format\":\"png\",\"fromSurface\":true}",
                    [saveShot](HRESULT e2, const std::wstring& j2) { saveShot(e2, j2, 0, 0); });
                return;
            }
            if (w < 1) w = 1;
            if (h < 1) h = 1;
            double scale = 1.0;
            if (h > kCaptureMaxH) scale = kCaptureMaxH / h;     // 超长页等比缩小
            wchar_t cfg[512];
            swprintf(cfg, 512,
                     L"{\"format\":\"png\",\"fromSurface\":true,\"captureBeyondViewport\":true,"
                     L"\"clip\":{\"x\":0,\"y\":0,\"width\":%.2f,\"height\":%.2f,\"scale\":%.4f}}",
                     w, h, scale);
            int pw = (int)(w * scale + 0.5), ph = (int)(h * scale + 0.5);
            RunCdp(wv.Get(), L"Page.captureScreenshot", cfg,
                [saveShot, pw, ph](HRESULT e3, const std::wstring& j3) { saveShot(e3, j3, pw, ph); });
        });
}

static void CapturePage() {
    BrowserTab* t = ActiveTab();
    if (!t || !t->webview) { ToastMsg("当前没有可截图的页面"); return; }
    std::wstring path;
    if (!AskSavePath(L"web_" + TimestampName() + L".png",
                     L"PNG 图片 (*.png)\0*.png\0所有文件 (*.*)\0*.*\0\0", L"png", path))
        return;  // 用户取消
    CapturePageTo(path);
}

// 保存完整网页（先弹保存对话框 → MHTML 单文件，离线可用）
// 注意：CDP Page.captureSnapshot 的 data 是纯文本 mhtml（非 base64，与 captureScreenshot 不同）
static void SavePage() {
    BrowserTab* t = ActiveTab();
    if (!t || !t->webview) { ToastMsg("当前没有可保存的页面"); return; }
    std::wstring path;
    if (!AskSavePath(L"page_" + TimestampName() + L".mhtml",
                     L"MHTML 网页 (*.mhtml)\0*.mhtml\0网页文件 (*.htm;*.html)\0*.htm;*.html\0所有文件 (*.*)\0*.*\0\0",
                     L"mhtml", path))
        return;  // 用户取消
    RunCdp(t->webview.Get(), L"Page.captureSnapshot", L"{\"format\":\"mhtml\"}",
        [path](HRESULT err, const std::wstring& json) {
            if (FAILED(err) || json.empty()) { ToastMsg("保存网页失败"); return; }
            std::string s = u16to8(json);
            size_t p = s.find("\"data\":\"");
            if (p == std::string::npos) { ToastMsg("保存网页失败(无数据)"); return; }
            p += 8;
            // mhtml 内含 JSON 转义：\n \" \\ \uXXXX → 完整反转义（否则中文乱码）
            std::string content;
            for (size_t i = p; i < s.size(); i++) {
                char c = s[i];
                if (c == '\\' && i + 1 < s.size()) {
                    char c2 = s[++i];
                    if (c2 == 'n') content += '\n';
                    else if (c2 == 'r') content += '\r';
                    else if (c2 == 't') content += '\t';
                    else if (c2 == 'u' && i + 4 < s.size()) {
                        unsigned cp = 0;
                        bool ok = true;
                        for (int k = 0; k < 4; k++) {
                            char h = s[++i];
                            cp <<= 4;
                            if (h >= '0' && h <= '9') cp |= (unsigned)(h - '0');
                            else if (h >= 'a' && h <= 'f') cp |= (unsigned)(h - 'a' + 10);
                            else if (h >= 'A' && h <= 'F') cp |= (unsigned)(h - 'A' + 10);
                            else { ok = false; break; }
                        }
                        if (ok) {
                            // UTF-8 编码（BMP）
                            if (cp < 0x80) content += (char)cp;
                            else if (cp < 0x800) {
                                content += (char)(0xC0 | (cp >> 6));
                                content += (char)(0x80 | (cp & 0x3F));
                            } else {
                                content += (char)(0xE0 | (cp >> 12));
                                content += (char)(0x80 | ((cp >> 6) & 0x3F));
                                content += (char)(0x80 | (cp & 0x3F));
                            }
                        }
                    } else content += c2;
                }
                else if (c == '"') break;
                else content += c;
            }
            if (content.empty()) { ToastMsg("保存网页失败(空内容)"); return; }
            HANDLE h = CreateFileW(path.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
            if (h == INVALID_HANDLE_VALUE) { ToastMsg("网页保存失败"); return; }
            DWORD written = 0;
            WriteFile(h, content.data(), (DWORD)content.size(), &written, nullptr);
            CloseHandle(h);
            if (written == (DWORD)content.size())
                ToastMsg("网页已保存：" + u16to8(path));
            else ToastMsg("网页保存失败");
        });
}
static void AddTrayIcon(HWND hwnd) {
    NOTIFYICONDATAW nid = {};
    nid.cbSize = sizeof(nid);
    nid.hWnd = hwnd;
    nid.uID = 1;
    nid.uFlags = NIF_ICON | NIF_MESSAGE | NIF_TIP;
    nid.uCallbackMessage = WM_TRAYICON;
    nid.hIcon = LoadIcon(GetModuleHandleW(nullptr), MAKEINTRESOURCE(1));
    if (!nid.hIcon) nid.hIcon = LoadIcon(nullptr, IDI_APPLICATION);
    wcscpy_s(nid.szTip, L"MediaEye 全网媒体智能监测");
    Shell_NotifyIconW(NIM_ADD, &nid);
}

static void ShowTrayMenu(HWND hwnd) {
    HMENU m = CreatePopupMenu();
    AppendMenuW(m, MF_STRING, ID_TRAY_OPEN, L"打开主窗口");
    AppendMenuW(m, MF_STRING, ID_TRAY_NEWTAB, L"新标签页");
    AppendMenuW(m, MF_STRING, ID_TRAY_HOME, L"打开工作台");
    AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
    AppendMenuW(m, MF_STRING, ID_TRAY_REFRESH, L"刷新页面");
    AppendMenuW(m, MF_STRING, ID_TRAY_DEVTOOLS, L"开发者工具");
    AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
    AppendMenuW(m, MF_STRING, ID_TRAY_EXIT, L"退出");
    POINT pt;
    GetCursorPos(&pt);
    SetForegroundWindow(hwnd);    StyleMenu(m);

    int r = (int)TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, g_hwnd, nullptr);   // 原生菜单（保证可点）
    DestroyMenu(m);
    // 菜单命令统一投递到消息队列（延迟处理，避免在菜单/托盘消息中直接销毁窗口）
    if (r == ID_TRAY_OPEN || r == ID_TRAY_NEWTAB || r == ID_TRAY_HOME ||
        r == ID_TRAY_REFRESH || r == ID_TRAY_DEVTOOLS || r == ID_TRAY_EXIT)
        PostMessageW(hwnd, WM_COMMAND, r, 0);
}

// 右栏宿主（STATIC）子类化：子控件（按钮/ListView）的通知、命令与自绘请求转发到主窗口处理
static LRESULT CALLBACK RightHostProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    // WM_CTLCOLOR* 也要转发：否则右栏宿主（STATIC）及其子控件用系统默认灰底（240,240,240）
    if (m == WM_NOTIFY || m == WM_COMMAND || m == WM_DRAWITEM ||
        m == WM_CTLCOLORSTATIC || m == WM_CTLCOLORBTN || m == WM_CTLCOLOREDIT)
        return SendMessageW(g_hwnd, m, w, l);
    return CallWindowProcW(g_origRightProc, h, m, w, l);
}

// ---------------- 按钮微动效：hover 跟踪（自绘按钮底色/文字提亮反馈） ----------------
static LRESULT CALLBACK HoverBtnProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    WNDPROC orig = (WNDPROC)GetPropW(h, L"ME_ORIG");
    if (m == WM_ERASEBKGND) {
        int cid = GetDlgCtrlID(h);
        if (cid >= ID_BM_BASE && cid < ID_BM_MANAGE) return 1;   // 收藏项：自绘已铺满，禁止擦背景
        if (cid == ID_BTN_TRANS) return 1;                        // 翻译图标：透明底，露出工具栏背景
        // 标签栏全套自绘按钮（标签 3000+/✕ 4000+/工作台标签及其✕/＋）：
        // WM_DRAWITEM 每次都整块铺满，若再让系统擦背景，hover 动画 60fps 就变成「擦→画」逐帧闪动。
        if ((cid >= 3000 && cid < 4100) || cid == ID_TAB_WORKBENCH || cid == ID_TAB_WB_CLOSE ||
            cid == ID_TAB_NEW) return 1;
        {   // 诊断：谁在擦标签背景
            static int dOn = -1;
            if (dOn < 0) dOn = (::GetFileAttributesW((AppDir() + L"_dev/draw_on").c_str()) != INVALID_FILE_ATTRIBUTES) ? 1 : 0;
            if (dOn) {
                FILE* df = nullptr;
                if (_wfopen_s(&df, (AppDir() + L"_dev/draw.log").c_str(), L"a") == 0 && df) {
                    fprintf(df, "erase id=%d t=%lu\n", cid, (unsigned long)GetTickCount());
                    fclose(df);
                }
            }
        }
    }
    if (m == WM_RBUTTONUP && GetDlgCtrlID(h) == ID_BTN_TRANS) {
        PostMessageW(g_hwnd, WM_APP_TRANS_MENU, 0, 0);   // 翻译图标右键 → 设置菜单
        return 0;
    }
    if (m == WM_MOUSEMOVE) {
        if (!GetPropW(h, L"ME_HOT")) {
            SetPropW(h, L"ME_HOT", (HANDLE)1);
            HoverKick(h);  // 启动 hover 过渡动画（100ms 渐变）
            TRACKMOUSEEVENT tme = { sizeof(tme), TME_LEAVE, h, 0 };
            TrackMouseEvent(&tme);
        }
    } else if (m == WM_MOUSELEAVE) {
        if (GetPropW(h, L"ME_HOT")) {
            RemovePropW(h, L"ME_HOT");
            HoverKick(h);  // 启动淡出动画
        }
    } else if (m == WM_SETCURSOR) {
        // 悬停可点击元素 → 手型光标（链接/按钮语义）
        SetCursor(LoadCursorW(nullptr, IDC_HAND));
        return TRUE;
    }
    return CallWindowProcW(orig, h, m, w, l);
}

// ==================== 一键网页翻译（本地离线 MiniMT 服务） ====================
// 引擎：CTranslate2 + SentencePiece（OPUS-MT/Argos 模型），仅监听 127.0.0.1:18460，
// 全程本地推理不出网；页面翻译在 JS 侧遍历文本节点 → 批量调用本机服务 → 回填译文。

static std::wstring MtHome() {
    wchar_t exe[MAX_PATH] = {};
    GetModuleFileNameW(nullptr, exe, MAX_PATH);
    std::wstring dir = exe;
    std::wstring::size_type k = dir.find_last_of((wchar_t)92);
    if (k != std::wstring::npos) dir = dir.substr(0, k);
    return dir + (wchar_t)92 + L"tools" + (wchar_t)92 + L"MiniMT";
}

static bool MtFileExists(const std::wstring& p) {
    DWORD a = GetFileAttributesW(p.c_str());
    return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY);
}

// 端口探活（非阻塞 connect + 300ms select）
static bool MtPortOpen() {
    SOCKET s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (s == INVALID_SOCKET) return false;
    sockaddr_in a = {};
    a.sin_family = AF_INET;
    a.sin_port = htons(18460);
    inet_pton(AF_INET, "127.0.0.1", &a.sin_addr);
    u_long nb = 1;
    ioctlsocket(s, FIONBIO, &nb);
    bool ok = false;
    if (connect(s, (sockaddr*)&a, sizeof(a)) == 0) ok = true;
    else if (WSAGetLastError() == WSAEWOULDBLOCK) {
        fd_set wf, ef;
        FD_ZERO(&wf); FD_SET(s, &wf);
        FD_ZERO(&ef); FD_SET(s, &ef);
        timeval tv = { 0, 300000 };
        int r = select(0, nullptr, &wf, &ef, &tv);
        if (r > 0 && FD_ISSET(s, &wf) && !FD_ISSET(s, &ef)) ok = true;
    }
    closesocket(s);
    return ok;
}

static void MtStopOurs();            // 前置声明

// 确保本地翻译服务在跑：优先发布版 MiniMT.exe，回退开发版 .venv\pythonw.exe server.py
static bool MtEnsure(bool quiet = false) {
    if (MtPortOpen()) return true;
    if (g_mtStarting) {                      // 别的线程正在拉起，等待就绪
        for (int i = 0; i < 80; i++) { if (MtPortOpen()) return true; Sleep(100); }
        return false;
    }
    g_mtStarting = true;
    std::wstring home = MtHome();
    std::wstring exe, cmd, work;
    const wchar_t sep = (wchar_t)92;
    const wchar_t qt = (wchar_t)34;
    std::wstring mtModels = qt + home + sep + L"models" + qt;
    if (MtFileExists(home + sep + L"MiniMT.exe")) {
        exe = home + sep + L"MiniMT.exe";
        cmd = qt + exe + qt + L" --host 127.0.0.1 --port 18460 --models-dir " + mtModels;
    } else if (MtFileExists(home + sep + L".venv" + sep + L"Scripts" + sep + L"pythonw.exe")) {
        exe = home + sep + L".venv" + sep + L"Scripts" + sep + L"pythonw.exe";
        cmd = qt + exe + qt + L" " + qt + home + sep + L"server.py" + qt +
              L" --host 127.0.0.1 --port 18460 --models-dir " + mtModels;
    } else {
        g_mtStarting = false;
        if (!quiet) ToastMsg("翻译服务未安装：缺少 tools/MiniMT");
        return false;
    }
    work = home;
    if (!quiet) ToastMsg("正在启动本地翻译服务…");
    STARTUPINFOW si = { sizeof(si) };
    si.dwFlags = STARTF_USESHOWWINDOW;
    si.wShowWindow = SW_HIDE;
    PROCESS_INFORMATION pi = {};
    std::vector<wchar_t> buf(cmd.begin(), cmd.end());
    buf.push_back(0);
    BOOL okProc = CreateProcessW(nullptr, buf.data(), nullptr, nullptr, FALSE,
                                 CREATE_NO_WINDOW, nullptr, work.c_str(), &si, &pi);
    if (okProc) {
        g_mtPid = (DWORD)pi.dwProcessId;
        CloseHandle(pi.hThread);
        CloseHandle(pi.hProcess);
    }
    bool ready = false;
    for (int i = 0; i < 100; i++) { if (MtPortOpen()) { ready = true; break; } Sleep(100); }
    g_mtStarting = false;
    if (!ready && !quiet) ToastMsg(MtFileExists(home + sep + L"MiniMT.exe")
                                   ? "翻译服务启动超时（MiniMT.exe）"
                                   : "翻译服务启动超时（请检查 tools/MiniMT/.venv 与模型目录）");
    return ready;
}

static bool TpLocalUp() { return MtPortOpen(); }

static void MtStopOurs() {
    if (!g_mtPid) return;
    HANDLE h = OpenProcess(PROCESS_TERMINATE, FALSE, g_mtPid);
    if (h) { TerminateProcess(h, 0); CloseHandle(h); }
    g_mtPid = 0;
}

// ---- 页面侧脚本：遍历文本节点 → 批量 POST /translate → 回填，支持一键还原 ----

// ============ 整页翻译本地网关（127.0.0.1:18463） ============
// 页面侧只依赖一个端点，由本网关按「当前引擎」路由：
//   local → 转发 MiniMT(18460)；llm → 本地分批调用大模型（失败自动回退本地并在响应里标注）
// 这样「设置为大模型」时整页翻译真的走大模型，且气泡/提示能显示真实引擎。
static std::atomic<bool> g_tpRun(false);
static SOCKET g_tpSock = INVALID_SOCKET;
static std::thread g_tpThread;
static std::mutex g_tpStatMu;
static long g_tpReq = 0, g_tpSeg = 0, g_tpFail = 0, g_tpFallback = 0;
static std::string g_tpLastErr;
static const int TP_PORT = 18463;

static void TpLog(const std::string& line) {
    // 结构化日志：时间 | 级别 | 内容（不含任何密钥）
    CreateDirectoryW(L"logs", nullptr);
    FILE* f = nullptr;
    if (_wfopen_s(&f, L"logs\\translate.log", L"a, ccs=UTF-8") == 0 && f) {
        SYSTEMTIME st; GetLocalTime(&st);
        fwprintf(f, L"%04d-%02d-%02d %02d:%02d:%02d | %s\n", st.wYear, st.wMonth, st.wDay,
                 st.wHour, st.wMinute, st.wSecond, u8to16(line).c_str());
        fclose(f);
    }
}

static void TpStatBump(long* counter) { std::lock_guard<std::mutex> g(g_tpStatMu); (*counter)++; }

// ---- 大模型调用：令牌桶限流 + 并发闸门 + 429/5xx 退避（生产必需，否则整页并发会把渠道打满）----
static std::mutex g_tpLlmMu;
static std::condition_variable g_tpLlmCv;
static int g_tpLlmInflight = 0;
static int g_tpLlmParallel = 3;          // 并发上限（ini translate_llm_parallel）
static int g_tpLlmQps = 10;              // 每秒上限（ini translate_llm_qps）
static double g_tpLlmTokens = 10.0;      // 令牌桶当前令牌
static ULONGLONG g_tpLlmLastRefill = 0;
static long g_tpLlmCalls = 0, g_tpLlmMsTotal = 0, g_tpLlm429 = 0;

static void TpLlmLoadCfg() {
    std::string par = IniGetLine("translate_llm_parallel");
    std::string qps = IniGetLine("translate_llm_qps");
    int p = par.empty() ? 3 : atoi(par.c_str());
    int q = qps.empty() ? 10 : atoi(qps.c_str());
    if (p < 1) p = 1; if (p > 8) p = 8;
    if (q < 1) q = 1; if (q > 100) q = 100;
    g_tpLlmParallel = p;
    g_tpLlmQps = q;
}

// 取一个令牌（阻塞直到允许）；保证不超 QPS
static void TpLlmAcquireToken() {
    std::unique_lock<std::mutex> lk(g_tpLlmMu);
    for (;;) {
        ULONGLONG now = GetTickCount64();
        if (!g_tpLlmLastRefill) g_tpLlmLastRefill = now;
        double add = (double)(now - g_tpLlmLastRefill) * (double)g_tpLlmQps / 1000.0;
        if (add > 0) {
            g_tpLlmTokens += add;
            if (g_tpLlmTokens > g_tpLlmQps) g_tpLlmTokens = g_tpLlmQps;
            g_tpLlmLastRefill = now;
        }
        if (g_tpLlmTokens >= 1.0) { g_tpLlmTokens -= 1.0; return; }
        lk.unlock();
        Sleep(30);
        lk.lock();
    }
}

// 并发闸门（RAII）
struct TpLlmSlot {
    TpLlmSlot() {
        std::unique_lock<std::mutex> lk(g_tpLlmMu);
        g_tpLlmCv.wait(lk, [] { return g_tpLlmInflight < g_tpLlmParallel; });
        g_tpLlmInflight++;
    }
    ~TpLlmSlot() {
        { std::lock_guard<std::mutex> lk(g_tpLlmMu); g_tpLlmInflight--; }
        g_tpLlmCv.notify_one();
    }
};

static void TpLlmStatCall(long ms, bool was429) {
    std::lock_guard<std::mutex> lk(g_tpLlmMu);
    g_tpLlmCalls++;
    g_tpLlmMsTotal += ms;
    if (was429) g_tpLlm429++;
}

static TpLlmMetrics TpLlmGetMetrics() {
    std::lock_guard<std::mutex> lk(g_tpLlmMu);
    TpLlmMetrics m;
    m.calls = g_tpLlmCalls;
    m.msTotal = g_tpLlmMsTotal;
    m.c429 = g_tpLlm429;
    m.parallel = g_tpLlmParallel;
    m.qps = g_tpLlmQps;
    return m;
}



// 把若干段落交给大模型翻译：分批 + 严格 JSON 输出 + 一次重试
static bool TpLlmBatch(const std::vector<std::string>& texts, const std::string& to, bool* fallback,
                       std::string& err, std::vector<std::string>& out) {
    *fallback = false;
    out.assign(texts.size(), std::string());
    if (g_llmBase.empty() || g_llmModel.empty() || g_llmKey.empty()) {
        err = "大模型渠道未配置（接口地址/模型/Key）";
        *fallback = true;
        return false;
    }
    const size_t BATCH = 10;
    std::string tgtName = (to == "en") ? "English" : "简体中文";
    for (size_t i = 0; i < texts.size(); i += BATCH) {
        size_t n = (texts.size() - i < BATCH) ? (texts.size() - i) : BATCH;
        Json arr = Json::makeArr();
        for (size_t k = 0; k < n; k++) arr.push(Json::makeStr(texts[i + k]));
        std::string sys = "你是翻译引擎。用户给出一个 JSON 字符串数组，请逐条翻译成" + tgtName +
                          "，输出同样长度的 JSON 字符串数组，顺序一一对应。"
                          "硬性要求：只输出 JSON 数组本身，不要任何解释、不要 Markdown 代码块、不要额外键。";
        std::string usr = arr.dump();
        std::string resp, e2;
        bool ok = false;
        for (int attempt = 0; attempt < 3; attempt++) {          // 429/5xx/网络：指数退避最多 3 次
            TpLlmAcquireToken();                                  // 全局 QPS 限流
            TpLlmSlot slot;                                       // 全局并发闸门
            auto c0 = GetTickCount64();
            ok = LlmChatOnceEx(sys, usr, resp, e2, 120);
            long ms = (long)(GetTickCount64() - c0);
            bool is429 = (e2.find("429") != std::string::npos);
            TpLlmStatCall(ms, is429);
            if (ok) break;
            bool retriable = is429 || e2.find("超时") != std::string::npos ||
                             e2.find("不可达") != std::string::npos ||
                             e2.find("HTTP 5") != std::string::npos;
            if (!retriable) break;
            if (attempt < 2) Sleep(400 * (attempt + 1) * (is429 ? 2 : 1));
        }
        bool parsed = false;
        if (ok) {
            Json j = Json::parse(resp);
            if (j.type == Json::ARR && j.arr.size() == n) {
                for (size_t k = 0; k < n; k++)
                    if (j.arr[k].type == Json::STR) out[i + k] = j.arr[k].str;
                parsed = true;
            }
        }
        if (!parsed) {
            err = ok ? ("大模型返回格式不符（期望 " + std::to_string(n) + " 条数组）") : e2;
            *fallback = true;
            return false;
        }
    }
    return true;
}

static std::string TpRouteBody(const std::string& body, std::string& errOut, bool& fallback) {
    Json req = Json::parse(body);
    std::vector<std::string> texts;
    std::string to = "zh";
    if (req.type == Json::OBJ) {
        const Json* ts = req.get("texts");
        const Json* t2 = req.get("to");
        if (t2 && t2->type == Json::STR && !t2->str.empty()) to = t2->str;
        if (ts && ts->type == Json::ARR) {
            for (auto& v : ts->arr)
                if (v.type == Json::STR) texts.push_back(v.str);
        }
    }
    if (texts.empty()) { errOut = "texts 不能为空"; return "{\"ok\":false,\"error\":\"texts 不能为空\"}"; }
    if (texts.size() > 300) { errOut = "单次段数超限（>300）"; return "{\"ok\":false,\"error\":\"单次段数超限（>300）\"}"; }
    size_t chars = 0;
    for (auto& t : texts) chars += t.size();
    if (chars > 60000) { errOut = "单次字符超限（>60000）"; return "{\"ok\":false,\"error\":\"单次字符超限（>60000）\"}"; }

    std::string engine = (g_trEngine == "llm") ? "llm" : "local";
    TpStatBump(&g_tpReq);
    { std::lock_guard<std::mutex> g(g_tpStatMu); g_tpSeg += (long)texts.size(); }

    if (engine == "llm") {
        std::vector<std::string> out;
        std::string err;
        bool fb = false;
        auto t0 = GetTickCount64();
        if (TpLlmBatch(texts, to, &fb, err, out)) {
            Json res = Json::makeObj();
            res.set("ok", Json::makeBool(true));
            res.set("engine", Json::makeStr("llm"));
            Json arr = Json::makeArr();
            for (auto& s : out) arr.push(Json::makeStr(s));
            res.set("texts", arr);
            TpLog("[INFO] engine=llm segs=" + std::to_string(texts.size()) + " ms=" +
                  std::to_string((long)(GetTickCount64() - t0)) + " ok");
            return res.dump();
        }
        TpStatBump(&g_tpFail);
        if (fb) {                                   // 渠道未配置或模型不可用 → 明确回退本地，不静默
            TpStatBump(&g_tpFallback);
            { std::lock_guard<std::mutex> g(g_tpStatMu); g_tpLastErr = err; }
            TpLog("[ERROR] engine=llm fallback→local : " + err);
            fallback = true;
        } else {
            errOut = err;
            TpLog("[ERROR] engine=llm : " + err);
            Json e = Json::makeObj();
            e.set("ok", Json::makeBool(false));
            e.set("engine", Json::makeStr("llm"));
            e.set("error", Json::makeStr(err));
            return e.dump();
        }
    }
    // local（以及 llm 回退）：转发 MiniMT
    std::string req2 = "{\"texts\":[";
    for (size_t i = 0; i < texts.size(); i++) {
        if (i) req2 += ",";
        req2 += Json::makeStr(texts[i]).dump();
    }
    req2 += "],\"from\":\"auto\",\"to\":" + Json::makeStr(to).dump() + "}";
    std::string resp;
    int status = 0;
    bool sent = HttpPostJsonSt("http://127.0.0.1:18460/translate", req2, 180, resp, &status);
    if (!sent || status < 200 || status >= 300) {
        TpStatBump(&g_tpFail);
        std::string err = sent ? ("本地引擎 HTTP " + std::to_string(status)) : "本地引擎不可用（18460）";
        { std::lock_guard<std::mutex> g(g_tpStatMu); g_tpLastErr = err; }
        TpLog("[ERROR] engine=local : " + err);
        Json e = Json::makeObj();
        e.set("ok", Json::makeBool(false));
        e.set("engine", Json::makeStr("local"));
        e.set("error", Json::makeStr(err));
        return e.dump();
    }
    Json j = Json::parse(resp);
    if (j.type == Json::OBJ) {
        j.set("engine", Json::makeStr(fallback ? "local" : "local"));
        if (fallback) j.set("fallback", Json::makeBool(true));
        if (fallback) j.set("fallbackMsg", Json::makeStr(g_tpLastErr));
        return j.dump();
    }
    return resp;
}

static void TpServe(SOCKET c) {
    std::string head, body;
    char buf[8192];
    size_t contentLen = 0;
    bool haveHead = false;
    while (true) {
        int n = recv(c, buf, sizeof(buf), 0);
        if (n <= 0) break;
        if (!haveHead) {
            head.append(buf, n);
            size_t he = head.find("\r\n\r\n");
            if (he != std::string::npos) {
                std::string h = head.substr(0, he);
                std::string lower = h;
                for (auto& ch : lower) ch = (char)tolower((unsigned char)ch);
                size_t cl = lower.find("content-length:");
                if (cl != std::string::npos) contentLen = (size_t)atoi(h.c_str() + cl + 15);
                body = head.substr(he + 4);
                haveHead = true;
            }
        } else {
            body.append(buf, n);
        }
        if (haveHead && body.size() >= contentLen) break;
        if (head.size() > 200000) break;
    }
    std::string method = "GET", path = "/";
    if (head.size() > 4) {
        size_t sp1 = head.find(' '), sp2 = head.find(' ', sp1 + 1);
        if (sp1 != std::string::npos && sp2 != std::string::npos) {
            method = head.substr(0, sp1);
            path = head.substr(sp1 + 1, sp2 - sp1 - 1);
        }
    }
    std::string out, err;
    bool fb = false;
    int code = 200;
    if (path.rfind("/engine", 0) == 0) {
        out = std::string("{\"ok\":true,\"engine\":\"") + (g_trEngine == "llm" ? "llm" : "local") + "\"}";
    } else if (path.rfind("/health", 0) == 0) {
        out = "{\"ok\":true,\"engine\":\"" + std::string(g_trEngine == "llm" ? "llm" : "local") + "\"}";
    } else if (path.rfind("/translate", 0) == 0 && method == "POST") {
        out = TpRouteBody(body, err, fb);
        if (!err.empty()) code = 400;
    } else if (method == "OPTIONS") {
        out = "";
    } else {
        out = "{\"ok\":false,\"error\":\"not found\"}";
        code = 404;
    }
    std::string resp = "HTTP/1.1 " + std::to_string(code) + (code == 200 ? " OK" : " Error") + "\r\n"
        "Content-Type: application/json; charset=utf-8\r\n"
        "Access-Control-Allow-Origin: *\r\n"
        "Access-Control-Allow-Headers: *\r\n"
        "Access-Control-Allow-Methods: POST, GET, OPTIONS\r\n"
        "Access-Control-Allow-Private-Network: true\r\n"
        "Content-Length: " + std::to_string(out.size()) + "\r\n"
        "Connection: close\r\n\r\n" + out;
    send(c, resp.data(), (int)resp.size(), 0);
    shutdown(c, SD_BOTH);
    closesocket(c);
}

static bool TpStart() {
    if (g_tpRun) return true;
    WSADATA wsa;
    if (WSAStartup(MAKEWORD(2, 2), &wsa) != 0 && WSAGetLastError() != WSAEINPROGRESS) return false;
    SOCKET s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (s == INVALID_SOCKET) return false;
    sockaddr_in a = {};
    a.sin_family = AF_INET;
    a.sin_port = htons((u_short)TP_PORT);
    a.sin_addr.s_addr = inet_addr("127.0.0.1");
    BOOL yes = TRUE;
    setsockopt(s, SOL_SOCKET, SO_REUSEADDR, (const char*)&yes, sizeof(yes));
    if (bind(s, (sockaddr*)&a, sizeof(a)) != 0 || listen(s, 16) != 0) {
        closesocket(s);
        return false;
    }
    g_tpSock = s;
    g_tpRun = true;
    g_tpThread = std::thread([] {
        while (g_tpRun) {
            SOCKET c = accept(g_tpSock, nullptr, nullptr);
            if (c == INVALID_SOCKET) { if (!g_tpRun) break; Sleep(50); continue; }
            std::thread([c] { TpServe(c); }).detach();
        }
    });
    TpLog("[INFO] TransProxy listening 127.0.0.1:" + std::to_string(TP_PORT));
    return true;
}

static void TpStop() {
    g_tpRun = false;
    if (g_tpSock != INVALID_SOCKET) { closesocket(g_tpSock); g_tpSock = INVALID_SOCKET; }
    if (g_tpThread.joinable()) g_tpThread.join();
}

static bool TpIsRunning() { return g_tpRun.load(); }

static long TpCounter(int which) {
    std::lock_guard<std::mutex> g(g_tpStatMu);
    switch (which) {
        case 0: return g_tpReq;
        case 1: return g_tpSeg;
        case 2: return g_tpFail;
        default: return g_tpFallback;
    }
}

static std::string TpLastError() {
    std::lock_guard<std::mutex> g(g_tpStatMu);
    return g_tpLastErr;
}

static const wchar_t kTranslateJs[] = LR"JS(
(function () {
  if (window.__mebTr) return 'mebtr-exists';
  var GATE = 'http://127.0.0.1:18463';
  var API = GATE + '/translate';
  var ENGTXT = '本地模型';          // 由网关 /engine 与每次响应的 engine 字段刷新
  fetch(GATE + '/engine').then(function (r) { return r.json(); }).then(function (j) {
    if (j && j.engine) ENGTXT = (j.engine === 'llm') ? '大模型' : '本地模型';
  }).catch(function () {});
  var SKIP = { SCRIPT:1, STYLE:1, NOSCRIPT:1, CODE:1, PRE:1, TEXTAREA:1, INPUT:1,
               SELECT:1, OPTION:1, SVG:1, CANVAS:1, IFRAME:1, KBD:1, SAMP:1, VAR:1, MATH:1 };
  var orig = new Map();
  var cache = new Map();   // 原文→译文（React/Vue 重渲染回滚后可零成本重贴）
  var busy = false;

  function zhRatio(s) {
    var z = (s.match(/[\u4e00-\u9fff]/g) || []).length;
    var a = (s.match(/[A-Za-z]/g) || []).length;
    return (z + a) ? z / (z + a) : 0;
  }
  function toastEl() {
    var el = document.getElementById('meb-tr-toast');
    if (!el) {
      el = document.createElement('div');
      el.id = 'meb-tr-toast';
      el.setAttribute('data-meb-tr-keep', '1');
      el.style.cssText = 'position:fixed;z-index:2147483647;right:16px;bottom:16px;max-width:360px;' +
        'padding:8px 12px;border-radius:8px;font:13px/1.5 "Microsoft YaHei",sans-serif;' +
        'background:rgba(28,30,34,.92);color:#fff;box-shadow:0 4px 16px rgba(0,0,0,.28);' +
        'transition:opacity .25s;opacity:0;';
      (document.body || document.documentElement).appendChild(el);
    }
    return el;
  }
  function say(msg, hold) {
    try {
      var el = toastEl();
      el.textContent = msg;
      el.style.opacity = '1';
      if (hold) return;
      clearTimeout(el.__t);
      el.__t = setTimeout(function () { el.style.opacity = '0'; }, 2600);
    } catch (e) {}
  }
  function hide() { try { var el = document.getElementById('meb-tr-toast'); if (el) el.style.opacity = '0'; } catch (e) {} }

  function collect() {
    var out = [], root = document.body || document.documentElement;
    if (!root) return out;
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
    var n;
    while ((n = w.nextNode())) {
      var t = n.nodeValue;
      if (!t) continue;
      var s = t.trim();
      if (s.length < 8) continue;                 // 跳过导航/时间戳等碎片，减少无效段数
      if (!/[A-Za-z\u00c0-\u024f\u0400-\u04ff\u3040-\u30ff\uac00-\ud7af\u0600-\u06ff\u0e00-\u0e7f]/.test(s)) continue;
      var p = n.parentElement;
      if (!p || SKIP[p.tagName]) continue;
      if (p.closest && p.closest('[contenteditable="true"],[data-meb-tr-keep]')) continue;
      if (p.offsetWidth === 0 && p.offsetHeight === 0) continue;
      if (orig.has(n)) continue;
      out.push([n, t]);
      if (out.length >= 5000) break;
    }
    return out;
  }

  function restore() {
    var n = 0;
    orig.forEach(function (v, k) { try { k.nodeValue = v; n++; } catch (e) {} });
    orig.clear();
    hide();
    return n;
  }

  function run(attempt) {
    if (busy) return 'busy';
    attempt = attempt || 0;
    var pageZh = zhRatio(((document.body && document.body.innerText) || '').slice(0, 3000));
    if (pageZh > 0.35) { say('页面已是中文，无需翻译'); return 'is-zh(p=' + pageZh.toFixed(2) + ',url=' + location.href.slice(0, 40) + ')'; }
    var nodes = collect();
    // 页面可能仍在渲染（SPA/异步首屏）：正文不足则轮询等待，最多约 14 秒
    if (nodes.length < 3 && attempt < 16) {
      setTimeout(function () { try { run(attempt + 1); } catch (e) {} }, 900);
      return 'waiting';
    }
    if (!nodes.length) { say('未找到可翻译的外文正文'); return 'empty(attempt=' + attempt + ',bodyLen=' + ((document.body && document.body.innerText || '').length) + ')'; }
    // 首屏优先：按距顶部距离排序，先出可见区域的译文（长页面不用等全文）
    try {
      nodes.sort(function (a, b) {
        var ra = a[0].parentElement ? a[0].parentElement.getBoundingClientRect().top : 1e9;
        var rb = b[0].parentElement ? b[0].parentElement.getBoundingClientRect().top : 1e9;
        return ra - rb;
      });
    } catch (e) {}
    busy = true;
    var total = nodes.length, done = 0, t0 = Date.now(), failed = 0, cursor = 0;
    var isLLM = (ENGTXT === '大模型');
    var CH = isLLM ? 10 : 24;                    // 大模型：1 批 = 1 次调用，进度更平滑
    var PAR = isLLM ? 4 : 3;                     // 大模型：4 路并发（网关侧还有 QPS/并发闸门兜底）
    fetch(GATE + '/engine').then(function (r) { return r.json(); }).then(function (j) {
      if (j && j.engine) ENGTXT = (j.engine === 'llm') ? '大模型' : '本地模型';
    }).catch(function () {});
    say('正在翻译 0/' + total + ' 段（' + ENGTXT + '）…', true);
    function pump() {
      if (cursor >= total) {
        if (done >= total) {
          busy = false;
          var sec = ((Date.now() - t0) / 1000).toFixed(1);
          say(ENGTXT + '翻译完成：' + done + '/' + total + ' 段，' + sec + 's' + (failed ? '（' + failed + ' 段失败）' : '') + (window.__mebTrFb ? '（大模型不可用，已回退本地）' : ''));
          // 重站点（CNN/React 等）会因前端重渲染把译文覆盖回原文 → 每 2.5s 用缓存补贴
          if (!window.__mebTrKeeper) {
            window.__mebTrKeeper = setInterval(function () {
              if (!orig.size) return;
              var fixed = 0;
              orig.forEach(function (srcTxt, node2) {
                try {
                  if (node2.nodeValue === srcTxt) {
                    var d2 = cache.get(srcTxt);
                    if (d2) {
                      var l2 = srcTxt.match(/^\s*/)[0], t2 = srcTxt.match(/\s*$/)[0];
                      node2.nodeValue = l2 + d2 + t2;
                      fixed++;
                    }
                  }
                } catch (e) {}
              });
              if (fixed) say('已补译 ' + fixed + ' 处（页面重渲染回滚）');
            }, 2500);
          }
        }
        return;
      }
      var start = cursor; cursor = Math.min(total, cursor + CH);
      var chunk = nodes.slice(start, cursor);
      fetch(API, { method: 'POST', headers: { 'Content-Type': 'application/json' },
                   body: JSON.stringify({ texts: chunk.map(function (x) { return x[1].trim(); }), from: 'auto', to: 'zh' }) })
        .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
        .then(function (j) {
          if (j && j.engine) ENGTXT = (j.engine === 'llm') ? '大模型' : '本地模型';
          if (j && j.fallback) window.__mebTrFb = true;
          if (!j || !j.texts) throw new Error((j && j.error) ? j.error : 'bad response');
          for (var i = 0; i < chunk.length; i++) {
            var node = chunk[i][0], src = chunk[i][1], dst = j.texts[i];
            if (!dst || dst === src) continue;
            orig.set(node, src);
            cache.set(src, dst);
            var lead = src.match(/^\s*/)[0], tail = src.match(/\s*$/)[0];
            node.nodeValue = lead + dst + tail;
          }
          done += chunk.length;
          var pct = Math.round(done * 100 / total);
          say('正在翻译 ' + done + '/' + total + ' 段（' + pct + '% · ' + ENGTXT + '）…', true);
        })
        .catch(function (e) {
          failed += chunk.length; done += chunk.length;
          if (failed >= total && done >= total) {
            busy = false;
            say('翻译失败：' + (e && e.message ? e.message : e) + '（' + ENGTXT + '引擎）');
            return;
          }
        })
        .then(function () { pump(); });
    }
    for (var k = 0; k < PAR; k++) pump();
    return 'started';
  }

  window.__mebTr = {
    run: run,
    restore: restore,
    isZh: function () { return zhRatio(((document.body && document.body.innerText) || '').slice(0, 3000)) > 0.35; },
    isBusy: function () { return busy; },
    count: function () { return orig.size; }
  };
  return 'mebtr-ok';
})();
)JS";

static BrowserTab* TabById(int id) {
    for (auto& t : g_tabs) if (t.id == id) return &t;
    return nullptr;
}

static void TransRestore(int tabId) {
    BrowserTab* t = TabById(tabId);
    if (!t || !t->webview) return;
    t->webview->ExecuteScript(L"window.__mebTr ? window.__mebTr.restore() : 0", nullptr);
}

// 注入脚本并翻译指定标签页（autoMode=true 表示由导航完成自动触发）
static void TransRunTab(int tabId, bool autoMode) {
    BrowserTab* t = TabById(tabId);
    if (!t || !t->webview) return;
    // 自动模式不看 t->url（导航刚完成时该字段可能仍是创建标签时的 about:blank）；
    // 改由页面脚本自身判定内容是否可翻（is-zh / empty 都会安全返回）
    if (!autoMode) {
        std::wstring url = t->url;
        if (url.empty() || url.find(L"about:") == 0 || url.find(L"chrome-error") != std::wstring::npos) {
            ToastMsg("当前页没有可翻译的内容");
            return;
        }
    }
    if (!MtEnsure(!autoMode)) return;
    // 每次注入都幂等（脚本内部若已存在直接返回）
    t->webview->ExecuteScript(kTranslateJs, nullptr);
    t->webview->ExecuteScript(L"window.__mebTr ? window.__mebTr.run() : 'no-api'",
        Make<ScriptHandler>([autoMode](HRESULT hr, const std::wstring& res) {
            if (FAILED(hr)) { ToastMsg("翻译脚本执行失败"); return; }
            std::wstring r = res;
            if (r.size() > 1 && r.front() == L'"' && r.back() == L'"') r = r.substr(1, r.size() - 2);
            if (r.rfind(L"is-zh", 0) == 0 && autoMode) return;         // 中文页面：自动模式静默跳过
            if (r.rfind(L"empty", 0) == 0) { if (!autoMode) ToastMsg("未找到可翻译的外文正文"); }
            else if (r.rfind(L"busy", 0) == 0) { if (!autoMode) ToastMsg("正在翻译中，请稍候…"); }
        }).Get());
}

static void TransRestoreActive() {
    if (g_activeTab < 0) return;
    int tid = g_tabs[g_activeTab].id;
    TransRestore(tid);
}

static void TransRunActive(bool autoMode) {
    if (g_activeTab < 0) { if (!autoMode) ToastMsg("请先打开一个网页"); return; }
    TransRunTab(g_tabs[g_activeTab].id, autoMode);
}

// 轮询：开关为开时检测活动标签 URL 变化 → 自动整页翻译。
// 重站点（如 CNN）URL 不变但会整体换文档，故同 URL 再补 2 次；JS 侧对已翻节点幂等。
static void TransWatchTick() {
    if (!g_trOn || g_activeTab < 0 || g_activeTab >= (int)g_tabs.size()) return;
    BrowserTab* t = &g_tabs[g_activeTab];
    if (!t->webview) return;
    std::wstring src;
    {
        LPWSTR sp = nullptr;
        if (SUCCEEDED(t->webview->get_Source(&sp)) && sp) { src = sp; CoTaskMemFree(sp); }
    }
    if (src.empty() || src.find(L"about:") == 0) return;
    bool changed = (src != g_trLastUrl);
    if (changed) { g_trLastUrl = src; g_trRetryLeft = 2; }
    if (changed || g_trRetryLeft > 0) {
        if (!changed) g_trRetryLeft--;
        PostMessageW(g_hwnd, WM_APP_TRANS_AUTO, (WPARAM)t->id, 0);
    }
}

static void TransRefreshBtn() {
    if (HWND b = GetDlgItem(g_hwnd, ID_BTN_TRANS)) InvalidateRect(b, nullptr, TRUE);
}

// 开关：亮=开（并立即翻译当前页），暗=关（还原原文）
static void TransSetOn(bool on) {
    if (on) {
        if (!MtEnsure(false)) { g_trOn = false; IniSetLine("translate_on", "0"); TransRefreshBtn(); return; }
        TpStart();                                  // 整页翻译网关（按引擎路由）
        g_trOn = true;
        IniSetLine("translate_on", "1");
        TransRefreshBtn();
        ToastMsg(g_trEngine == "llm" ? "翻译已开启（大模型 · 整页）" : "翻译已开启（本地离线模型）");
        TransRunActive(false);
    } else {
        g_trOn = false;
        IniSetLine("translate_on", "0");
        TransRefreshBtn();
        TransRestoreActive();
        ToastMsg("网页翻译已关闭，已还原原文");
    }
}

static void TransShowMenu() {
    HMENU m = CreatePopupMenu();
    AppendOwned(m, 1, L"翻译此页", true, false);
    AppendOwned(m, 2, L"还原原文", true, false);
    AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
    AppendOwned(m, 4, g_trOn ? L"关闭翻译" : L"开启翻译", true, false);
    AppendOwned(m, 5, L"翻译服务：检测状态", true, false);
    POINT pt = {};
    GetCursorPos(&pt);
    SetForegroundWindow(g_hwnd);
    int cmd = (int)TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD | TPM_LEFTALIGN, pt.x, pt.y, 0, g_hwnd, nullptr);
    DestroyMenu(m);
    if (cmd == 1) { if (!g_trOn) { g_trOn = true; IniSetLine("translate_on", "1"); TransRefreshBtn(); } TransRunActive(false); }
    else if (cmd == 2) TransRestoreActive();
    else if (cmd == 4) TransSetOn(!g_trOn);
    else if (cmd == 5) ToastMsg(MtPortOpen() ? "翻译服务运行中：127.0.0.1:18460（本地离线）"
                                             : "翻译服务未运行（点击图标即可拉起）");
}

// ==================== 一键网页翻译 结束 ====================

static void EnableHover(HWND h) {
    if (!h) return;
    SetPropW(h, L"ME_ORIG", (HANDLE)GetWindowLongPtrW(h, GWLP_WNDPROC));
    SetWindowLongPtrW(h, GWLP_WNDPROC, (LONG_PTR)HoverBtnProc);
}

// JS 字符串转义（嵌入 ExecuteScript）
static std::wstring JsStr(const std::wstring& s) {
    std::wstring o;
    for (wchar_t c : s) {
        if (c == L'\\' || c == L'"') { o += L'\\'; o += c; }
        else if (c == L'\n') o += L"\\n";
        else if (c == L'\r') {}
        else o += c;
    }
    return o;
}
// Ctrl+D：把当前标签页加入收藏（跳收藏夹页并预填名称/网址，消息桥送达）
static void AddCurrentToBookmarks() {
    // 仿普通浏览器 Ctrl+D：弹出添加收藏确认对话框，确定即加入收藏栏
    // 无浏览标签（仅工作台）或页面为 about: 空白时，仍弹窗（URL 取地址栏内容），避免"点了没反应"
    {
        std::wstring ttl, url;
        if (BrowserTab* t = ActiveTab(); t) {
            ttl = t->title;
            if (!t->url.empty() && t->url.find(L"about:") != 0) url = t->url;
        }
        if (url.empty() && g_addrEdit) {
            wchar_t abuf[2048] = {};
            GetWindowTextW(g_addrEdit, abuf, 2048);
            std::wstring au = TrimWs(abuf);
            if (au.find(L"://") != std::wstring::npos) url = au;
        }
        BmDlgCtx r = ShowBmDlg(g_hwnd, L"添加收藏", ttl, url);
        if (r.ok) {
            std::wstring u = TrimWs(r.url);
            std::wstring nm = TrimWs(r.name);
            if (nm.empty()) nm = u;
            if (!u.empty() && u.find(L"://") == std::wstring::npos && u.find(L'.') != std::wstring::npos)
                u = L"https://" + u;
            int nid = AppCore::inst().addBookmark(u16to8(nm), u16to8(u), "", r.folderId);  // 加入所选文件夹
            if (nid > 0) FetchIconAsync(nid, u16to8(u));  // 收藏后下载网站图标（favicon）
            RefreshBookmarkBar();
            PushState();
        }
    }
}


// 内容采集器：进入页面抓快照；滚动/点击后抓新增文本（含评论区虚拟列表）

static void RbInjectContentWatch(ICoreWebView2* wv, int tabId) {
    if (!wv) return;
    std::wstring pre = L"window.__MEB_TAB=" + std::to_wstring(tabId) + L";";
    wv->ExecuteScript((pre + kContentWatchJs).c_str(), nullptr);
}


// WebView2 送达的是 JSON 字符串字面量（内部引号带反斜杠），先还原成普通 JSON
static std::string RbUnesc(const std::string& in) {
    std::string o; o.reserve(in.size());
    for (size_t i = 0; i < in.size(); i++) {
        if ((unsigned char)in[i] == 92 && i + 1 < in.size()) {
            char c = in[i + 1];
            if (c == 34 || c == 92 || c == 47) { o += c; i++; continue; }
            if (c == 110 || c == 114 || c == 116) { o += 32; i++; continue; }
            if (c == 117 && i + 5 < in.size()) { i += 5; continue; }
            i++; continue;
        }
        o += in[i];
    }
    return o;
}

// ---- 图标绘制：空闲=空心圆，录制=红实心，回放=绿三角 ----
static void RbDrawIcon(HDC dc, RECT rc) {
    // 自动鼠标：圆角鼠身 + 分隔线 + 滚轮
    int w = rc.right - rc.left, h = rc.bottom - rc.top;
    int bw = (std::min)(D(11), (std::max)(D(8), w / 5));
    int bh = (std::min)(D(17), (std::max)(D(12), h / 3));
    int cx = (rc.left + rc.right) / 2, cy = (rc.top + rc.bottom) / 2;
    int l = cx - bw / 2, t = cy - bh / 2, r2 = cx + bw / 2, b2 = cy + bh / 2;
    COLORREF ink = g_chromeTextOff;  // 与 ★💾📷📥 同色（录制/回放已下线，图标常色）
    HPEN pen = CreatePen(PS_SOLID, (std::max)(1, D(2)), ink);
    HGDIOBJ op = SelectObject(dc, pen);
    HGDIOBJ ob = SelectObject(dc, GetStockObject(NULL_BRUSH));
    RoundRect(dc, l, t, r2, b2, bw, bw);
    MoveToEx(dc, l, t + bh * 2 / 5, nullptr);
    LineTo(dc, r2, t + bh * 2 / 5);
    MoveToEx(dc, cx, t, nullptr);
    LineTo(dc, cx, t + bh * 2 / 5);
    Ellipse(dc, cx - D(2), t + D(3), cx + D(2), t + D(8));
    SelectObject(dc, ob);
    SelectObject(dc, op);
    DeleteObject(pen);
}

// ---- 敏感词剪贴板：点击图标时先放一个敏感词，便于 Ctrl+V 填入网页输入框 ----
static void RbLoadSensWords() {
    g_sensWords.clear();
    std::string raw = IniGetLine("sens_words");
    if (raw.empty()) {                       // 首次运行：预置涉军搜索词（不再写「示例敏感词」占位）
        for (int i = 0; i < kSensPresetN; i++) raw += (raw.empty() ? "" : "|") + std::string(kSensPresets[i]);
        IniSetLine("sens_words", raw);
        IniSetLine("sens_preset_v1", "1");
    }
    SplitSensWords(raw, g_sensWords);        // 兼容 ; ； | 换行 四种分隔
    // 一次性补全预置涉军搜索词（保留用户已有词条；ini 标记避免反复追加）
    if (atoi(IniGetLine("sens_preset_v1").c_str()) < 1) {
        int added = 0;
        for (int i = 0; i < kSensPresetN; i++) {
            bool exists = false;
            for (auto& x : g_sensWords) if (x == kSensPresets[i]) { exists = true; break; }
            if (!exists) { g_sensWords.push_back(kSensPresets[i]); added++; }
        }
        std::string pk;
        for (auto& w : g_sensWords) pk += (pk.empty() ? "" : "|") + w;
        IniSetLine("sens_words", pk);
        IniSetLine("sens_preset_v1", "1");
        MobileDebug(("sens-seed: preset added=" + std::to_string(added)).c_str());
    }
    g_sensIdx = atoi(IniGetLine("sens_idx").c_str());
}
static bool RbCopySensWord() {
    if (g_sensWords.empty()) return false;
    if (g_sensIdx < 0 || g_sensIdx >= (int)g_sensWords.size()) g_sensIdx = 0;
    std::string w = g_sensWords[(size_t)g_sensIdx];
    g_sensIdx = (g_sensIdx + 1) % (int)g_sensWords.size();
    IniSetLine("sens_idx", std::to_string(g_sensIdx));
    std::wstring ww = u8to16(w);
    if (!OpenClipboard(g_hwnd)) return false;
    EmptyClipboard();
    size_t bytes = (ww.size() + 1) * sizeof(wchar_t);
    HGLOBAL hMem = GlobalAlloc(GMEM_MOVEABLE, bytes);
    if (hMem) {
        void* dst = GlobalLock(hMem);
        if (dst) { memcpy(dst, ww.c_str(), bytes); GlobalUnlock(hMem); SetClipboardData(CF_UNICODETEXT, hMem); }
        else GlobalFree(hMem);
    }
    CloseClipboard();
    MobileDebug(("sens: copied " + w).c_str());
    return true;
}

// ---- 智能操作助手（MouseDash 第三方插件）----
static HWND RbFindHelper() {
    HWND w = FindWindowW(nullptr, L"AI键鼠小助手");
    if (!w) w = FindWindowW(nullptr, L"智能操作助手");
    if (!w) w = FindWindowW(nullptr, L"老鼠大师");
    return w;
}
static void RbLaunchHelper() {
    HWND w = RbFindHelper();
    if (!w) {
        wchar_t exe[MAX_PATH] = {};
        GetModuleFileNameW(nullptr, exe, MAX_PATH);
        std::wstring dir = exe;
        std::wstring::size_type k = dir.find_last_of((wchar_t)92);
        if (k != std::wstring::npos) dir = dir.substr(0, k);
        const wchar_t sep = (wchar_t)92;
        std::wstring home = dir + sep + L"tools" + sep + L"MouseDash";
        const wchar_t qt = (wchar_t)34;
        // 发布版优先：PyInstaller 打包入口 tools\MouseDash\MouseDash.exe（安装包内无 .venv）
        // 开发版回退：tools\MouseDash\dist\MouseDash\MouseDash.exe，再退 .venv\pythonw.exe main.py
        std::wstring exePack = home + sep + L"MouseDash.exe";
        std::wstring exeDist = home + sep + L"dist" + sep + L"MouseDash" + sep + L"MouseDash.exe";
        std::wstring py = home + sep + L".venv" + sep + L"Scripts" + sep + L"pythonw.exe";
        std::wstring app, cmd, workDir;
        if (GetFileAttributesW(exePack.c_str()) != INVALID_FILE_ATTRIBUTES) {
            app = exePack; workDir = home;
            cmd = std::wstring(1, qt) + exePack + std::wstring(1, qt);
        } else if (GetFileAttributesW(exeDist.c_str()) != INVALID_FILE_ATTRIBUTES) {
            app = exeDist; workDir = home + sep + L"dist" + sep + L"MouseDash";
            cmd = std::wstring(1, qt) + exeDist + std::wstring(1, qt);
        } else {
            app = py; workDir = home;
            cmd = std::wstring(1, qt) + py + std::wstring(1, qt) + L" " + std::wstring(1, qt) + home + sep + L"main.py" + std::wstring(1, qt);
        }
        STARTUPINFOW si = { sizeof(si) };
        PROCESS_INFORMATION pi = {};
        if (CreateProcessW(app.c_str(), &cmd[0], nullptr, nullptr, FALSE, CREATE_NO_WINDOW,
                           nullptr, workDir.c_str(), &si, &pi)) {
            CloseHandle(pi.hThread);
            CloseHandle(pi.hProcess);
            MobileDebug("helper: launched");
        } else {
            MobileDebug(("helper: launch failed err=" + std::to_string(GetLastError())).c_str());
        }
        for (int i = 0; i < 60 && !w; i++) { Sleep(150); w = RbFindHelper(); }
    }
    if (!w) { ToastMsg(u16to8(L"智能操作助手启动失败：请检查 tools/MouseDash 目录")); return; }
    SetWindowLongPtrW(w, GWLP_HWNDPARENT, (LONG_PTR)g_hwnd);
    // 位置与尺寸交给插件自己决定（启动即按屏幕可用区居中）；
    // 宿主只负责置顶显示，避免「先出现在右上角、再被插件挪到中间」的跳变。
    // 注意：不要 SWP_SHOWWINDOW —— 插件此刻还是隐藏的默认尺寸窗口，
    // 抢在插件自己 show() 之前显示会看到「小窗口先出现」，然后才被插件摆到中间。
    SetWindowPos(w, HWND_TOPMOST, 0, 0, 0, 0,
                 SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE);
    MobileDebug("helper: shown");
}

static void RbOnContent(const std::string& raw, bool snap) {
    // 右栏「启用」未勾选时一律不采集（历史行为：关掉后仍会入库，用户可见记录乱增）
    if (!g_streamEnabled) return;
    const std::string json = RbUnesc(raw);
    auto& C = AppCore::inst();
    // 按消息里的 tab 定位来源标签：隐形巡检标签的页面不入库（否则用户页/搜索页会混进采集列表）
    int msgTab = 0;
    {
        size_t tp = json.find("\"tab\":");
        if (tp != std::string::npos) msgTab = atoi(json.c_str() + tp + 6);
    }
    BrowserTab* t = nullptr;
    if (msgTab) {
        for (auto& tt : g_tabs) if (tt.id == msgTab) { t = &tt; break; }
        if (!t) return;                    // 标签已关闭 → 丢弃
        if (t->hidden) return;             // 隐形巡检标签 → 丢弃
    } else {
        t = ActiveTab();                   // 老脚本/未注入 tab：退回当前标签
    }
    std::string plat = t ? t->platform : "";
    size_t u = json.find("\"url\":\"");
    std::string url;
    if (u != std::string::npos) { size_t s2 = u + 7; size_t e2 = s2; while (e2 < json.size() && json[e2] != '"') e2++; url = json.substr(s2, e2 - s2); }
    // 地址栏直接输网址 / 收藏没填平台的标签：platform 为空 → 按 URL 反查（否则记录一律显示「通用」）
    if (plat.empty() || plat == "generic") {
        std::string byUrl = PlatformFromUrl(url);
        if (byUrl != "generic") plat = byUrl;
    }
    // 页面标题（同标题+链接只保留一条记录）
    std::string pageTitle;
    {
        size_t tp = json.find("\"title\":\"");
        if (tp != std::string::npos) {
            size_t b2 = tp + 9, e2 = b2;
            while (e2 < json.size() && json[e2] != '"') e2++;
            pageTitle = json.substr(b2, e2 - b2);
        }
    }
    // 去掉「标题：」「标题:」这类前缀（有的站点/中间层会加），再判进度噪声
    for (const char* pfx : {"标题：", "标题:", "题目：", "描述："}) {
        size_t pl2 = strlen(pfx);
        if (pageTitle.size() > pl2 && pageTitle.compare(0, pl2, pfx) == 0) pageTitle = pageTitle.substr(pl2);
    }
    // 进度/时长类噪声不能当记录标题（现象：点开网页和标题完全对不上）
    if (LooksLikeProgressTitle(pageTitle)) pageTitle.clear();
    if (pageTitle.empty()) pageTitle = url;
    if (pageTitle.size() > 120) pageTitle = pageTitle.substr(0, 120);
    size_t it = json.find("\"items\":[");
    if (it == std::string::npos) return;
    size_t i = it + 9;
    int nBlocks = 0;
    std::vector<std::string> blocks;   // 先收集，AI 过滤需要整条记录一起判定
    while (i < json.size()) {
        while (i < json.size() && (json[i] == ' ' || json[i] == ',' || json[i] == '[')) i++;
        if (i >= json.size() || json[i] == ']') break;
        if (json[i] != '"') { i++; continue; }
        std::string txt; i++;
        for (; i < json.size() && json[i] != '"'; i++) {
            if (json[i] == '\\' && i + 1 < json.size()) {
                char c = json[i + 1];
                if (c == 'n') txt += ' '; else if (c == 'u') { i += 5; } else { txt += c; i++; }
                continue;
            }
            txt += json[i];
        }
        i++;
        if (txt.size() < 4) continue;                         // 评论常在 4~12 字，别把评论区整段过滤掉
        if (IsJunkTitle(txt)) continue;                       // 广告/噪声块丢弃（AI 过滤同样作用到全文字段）
        nBlocks++;
        blocks.push_back(txt);
    }
    // 搜索页/个人主页/首页信息流不能当记录（否则列表里点开是搜索页，和标题对不上）
    if (!IsContentPageUrl(plat, url)) {
        XTrace("skip non-content page: plat=%s url=%.60s", plat.c_str(), url.c_str());
        return;
    }
    // 整页导航文字当标题 = 抓错了容器（搜索结果页/首页出现时）→ 丢弃，避免污染实时信息
    if (LooksLikeChromeTitle(pageTitle)) {
        XTrace("skip chrome-title: %.60s", pageTitle.c_str());
        return;
    }
    if (LooksLikeDateTitle(pageTitle)) {
        XTrace("skip date-title: %.60s", pageTitle.c_str());
        return;
    }
    // 入库：一律「一个页面/一个视频 = 一条记录」累积到全文。
    // 勾选「AI过滤」且已配置大模型时，整条记录先过本地初筛 + LLM 判定，有效才入库。
    if (!blocks.empty()) {
        const bool aiReady = g_aiFilter && !g_llmBase.empty() && !g_llmKey.empty();
        if (aiReady) {
            std::string why;
            if (ContentLocalReject(plat, pageTitle, url, &why)) {
                XTrace("content-filtered(local): %s url=%.60s", why.c_str(), url.c_str());
                return;
            }
            if (g_aiCont.ti.size() < 20) {   // 单批上限 20 条（LLM 未及时返回时丢弃溢出，避免拖爆内存）
                g_aiCont.pl.push_back(plat);
                g_aiCont.ti.push_back(pageTitle);
                g_aiCont.ur.push_back(url);
                std::string joined;
                for (auto& b : blocks) { joined += b; joined += "\n"; }
                g_aiCont.tx.push_back(joined);
                AiContentFilterRun();
            } else {
                XTrace("ai-content-queue-full url=%.60s", url.c_str());
            }
            return;   // 入库由 LLM 回调统一完成
        }
        // 标题兜底：仍是 url 或空 → 用首块正文当标题（比进度行/裸链接可读）
        const std::string t0 = blocks.empty() ? std::string() : blocks[0].substr(0, 60);
        // 站点通用标题（「抖音精选电脑版 - 抖音旗下优质视频平台」这类）也不算标题 → 用正文首块
        const bool genericSiteTitle = pageTitle.find("抖音") == 0 &&
            (pageTitle.find("电脑版") != std::string::npos || pageTitle.find("记录美好生活") != std::string::npos ||
             pageTitle.find("旗下") != std::string::npos || pageTitle.find("精选") != std::string::npos);
        if (!t0.empty() && (pageTitle == url || pageTitle.empty() || genericSiteTitle ||
                            LooksLikeProgressTitle(pageTitle)))
            pageTitle = t0;
        // DOM 通道口径：按「页面」计一次 seen，入库任一区块即算 stored
        // （旧实现按区块计，分母虚高，成功率不可比）
        C.bumpIngest(plat, "dom", "seen");
        bool domStored = false;
        bool domDupe = false, domRej = false;
        for (auto& b : blocks) {
            bool nw = false;
            if (C.appendContent(plat, pageTitle, url, b, nullptr, &nw)) {
                if (nw) domStored = true; else domDupe = true;
            } else domRej = true;
        }
        if (!domStored) {                       // 页面级归因，与 seen 同粒度
            if (domDupe) C.bumpIngest(plat, "dom", "dupe");
            else if (domRej) {
                C.bumpIngest(plat, "dom", "rejected");
                MobileDebug(("dom-reject: plat=" + plat + " t=" + pageTitle.substr(0, 40) +
                             " u=" + url.substr(0, 90)).c_str());
            }
        }
        if (domStored) C.bumpIngest(plat, "dom", "stored");
    }
    {
        char dbg[300];
        _snprintf_s(dbg, sizeof(dbg), _TRUNCATE, "content: %s%s blocks=%d url=%.60s",
                    pageTitle.c_str(), "", (int)nBlocks, url.c_str());
        MobileDebug(dbg);
    }
    if (snap) MobileDebug(("content-snap: " + url).c_str());
    NotifyStreamUpdate();   // 有内容进来就刷新右栏「实时信息」（1s 节流）
}

// ---------------- 书签导入 / 导出（Chrome 兼容的 Netscape Bookmark HTML） ----------------
static std::string BmHtmlEsc(const std::string& in) {
    std::string o;
    o.reserve(in.size() + 16);
    for (char c : in) {
        switch (c) {
        case '&': o += "&amp;"; break;
        case '<': o += "&lt;"; break;
        case '>': o += "&gt;"; break;
        case '"': o += "&quot;"; break;
        default: o += c;
        }
    }
    return o;
}

static std::string BmHtmlUnesc(const std::string& in) {
    std::string o;
    o.reserve(in.size());
    for (size_t i = 0; i < in.size();) {
        if (in.compare(i, 5, "&amp;") == 0) { o += '&'; i += 5; }
        else if (in.compare(i, 4, "&lt;") == 0) { o += '<'; i += 4; }
        else if (in.compare(i, 4, "&gt;") == 0) { o += '>'; i += 4; }
        else if (in.compare(i, 6, "&quot;") == 0) { o += '"'; i += 6; }
        else if (in.compare(i, 6, "&#39;") == 0) { o += '\''; i += 6; }
        else { o += in[i]; ++i; }
    }
    return o;
}

static void BmExportSub(std::string& out, const std::vector<Bookmark>& all, int pid, int depth) {
    std::string ind((size_t)depth * 4, ' ');
    for (auto& b : all) {
        if (b.parentId != pid) continue;
        if (b.isFolder) {
            out += ind + "<DT><H3>" + BmHtmlEsc(b.name) + "</H3>\n";
            out += ind + "<DL><p>\n";
            BmExportSub(out, all, b.id, depth + 1);
            out += ind + "</DL><p>\n";
        } else {
            out += ind + "<DT><A HREF=\"" + BmHtmlEsc(b.url) + "\">" + BmHtmlEsc(b.name) + "</A>\n";
        }
    }
}

// 导出：Chrome 可直接导入的 HTML
static bool BmExportHtml(const std::wstring& path) {
    auto all = AppCore::inst().listBookmarks();
    std::string out =
        "<!DOCTYPE NETSCAPE-Bookmark-file-1>\n"
        "<!-- This is an automatically generated file.\n"
        "     It will not be changed unless you add or remove bookmarks. -->\n"
        "<META HTTP-EQUIV=\"Content-Type\" CONTENT=\"text/html; charset=UTF-8\">\n"
        "<TITLE>Bookmarks</TITLE>\n<H1>Bookmarks</H1>\n<DL><p>\n";
    out += "    <DT><H3>书签栏</H3>\n    <DL><p>\n";
    BmExportSub(out, all, 0, 2);
    out += "    </DL><p>\n</DL><p>\n";
    HANDLE f = CreateFileW(path.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (f == INVALID_HANDLE_VALUE) return false;
    DWORD wrote = 0;
    BOOL ok = WriteFile(f, out.data(), (DWORD)out.size(), &wrote, nullptr);
    CloseHandle(f);
    return ok && wrote == out.size();
}

// 导入：解析 Netscape Bookmark HTML（Chrome / Edge / Firefox 通用）
static int BmImportHtml(const std::wstring& path, std::string* err) {
    HANDLE f = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (f == INVALID_HANDLE_VALUE) { if (err) *err = "无法打开文件"; return -1; }
    LARGE_INTEGER sz{}; GetFileSizeEx(f, &sz);
    if (sz.QuadPart <= 0 || sz.QuadPart > 64LL * 1024 * 1024) { CloseHandle(f); if (err) *err = "文件为空或超过 64MB"; return -1; }
    std::string buf((size_t)sz.QuadPart, '\0');
    DWORD rd = 0;
    BOOL okRead = ReadFile(f, &buf[0], (DWORD)buf.size(), &rd, nullptr);
    CloseHandle(f);
    if (!okRead) { if (err) *err = "读取失败"; return -1; }

    std::vector<int> stack{0};        // 当前文件夹栈（0 = 书签栏根）
    int pendingFolder = -1;           // 最近的 <H3> 文件夹（等它的 <DL>）
    int count = 0;
    size_t i = 0;
    while (i < buf.size()) {
        size_t h3 = buf.find("<H3", i);
        size_t a = buf.find("<A HREF", i);
        size_t dlOpen = buf.find("<DL", i);
        size_t dlClose = buf.find("</DL", i);
        // 取最近的一个标记
        size_t pos = std::string::npos; int kind = 0;
        auto take = [&](size_t p, int k) { if (p != std::string::npos && (pos == std::string::npos || p < pos)) { pos = p; kind = k; } };
        take(h3, 1); take(a, 2); take(dlOpen, 3); take(dlClose, 4);
        if (pos == std::string::npos) break;
        if (kind == 1) {                                   // <H3>文件夹名</H3>
            size_t gt = buf.find('>', pos), end = buf.find("</H3", gt == std::string::npos ? pos : gt);
            if (gt == std::string::npos || end == std::string::npos) break;
            std::string nm = BmHtmlUnesc(buf.substr(gt + 1, end - gt - 1));
            if (nm == "书签栏" || nm == "Bookmarks Bar" || nm == "Bookmarks bar") pendingFolder = 0;   // 根
            else if (nm == "其他书签" || nm == "Other bookmarks") {
                pendingFolder = AppCore::inst().addFolder(nm, stack.back());
            } else {
                pendingFolder = AppCore::inst().addFolder(nm, stack.back());
            }
            i = end + 5;
        } else if (kind == 3) {                            // <DL>：进入 pendingFolder
            stack.push_back(pendingFolder >= 0 ? pendingFolder : stack.back());
            pendingFolder = -1;
            i = dlOpen + 3;
        } else if (kind == 4) {                            // </DL>：回到上一级
            if (stack.size() > 1) stack.pop_back();
            i = dlClose + 4;
        } else {                                           // <A HREF="url">name</A>
            size_t q1 = buf.find('"', pos), q2 = (q1 == std::string::npos) ? std::string::npos : buf.find('"', q1 + 1);
            size_t gt = (q2 == std::string::npos) ? std::string::npos : buf.find('>', q2);
            size_t end = (gt == std::string::npos) ? std::string::npos : buf.find("</A", gt);
            if (q1 == std::string::npos || q2 == std::string::npos || gt == std::string::npos || end == std::string::npos) break;
            std::string url = BmHtmlUnesc(buf.substr(q1 + 1, q2 - q1 - 1));
            std::string nm = BmHtmlUnesc(buf.substr(gt + 1, end - gt - 1));
            if (!url.empty() && url.compare(0, 11, "javascript:") != 0) {
                if (nm.empty()) nm = url;
                AppCore::inst().addBookmark(nm, url, "", stack.back());
                ++count;
            }
            i = end + 3;
        }
    }
    return count;
}

// 文件对话框（导入/导出书签）
static bool BmFileDlg(bool save, std::wstring& path) {
    wchar_t file[MAX_PATH] = L"bookmarks.html";
    OPENFILENAMEW of = {};
    of.lStructSize = sizeof(of);
    of.hwndOwner = GetActiveWindow() ? GetActiveWindow() : g_hwnd;
    of.lpstrFilter = L"书签 HTML (*.html)\0*.html\0所有文件 (*.*)\0*.*\0";
    of.lpstrFile = file;
    of.nMaxFile = MAX_PATH;
    of.lpstrDefExt = L"html";
    of.Flags = OFN_EXPLORER | OFN_NOCHANGEDIR | (save ? OFN_OVERWRITEPROMPT : OFN_FILEMUSTEXIST | OFN_HIDEREADONLY);
    BOOL ok = save ? GetSaveFileNameW(&of) : GetOpenFileNameW(&of);
    if (!ok) return false;
    path = file;
    return true;
}

// ---------------- 书签管理器（Chrome 结构 + Material 自绘列表） ----------------
// 布局：顶部 面包屑 + 搜索框 + ⋮ ；左侧原生树；右侧自绘列表（卡片行 / 细滚动条 / 行尾 ⋮）
static HWND g_bmmWnd = nullptr;
static HWND g_bmmTree = nullptr;
static HWND g_bmmList = nullptr;
static HWND g_bmmSearch = nullptr;
static HWND g_bmmCrumb = nullptr;
static HWND g_bmmMore = nullptr;
static int  g_bmmFolder = 0;
static std::wstring g_bmmQuery;

// ---- 自绘列表数据 ----
struct BmmRow {
    int id = 0;
    std::wstring name, url;
    bool isFolder = false;
    HBITMAP icon = nullptr;
};
static std::vector<BmmRow> g_bmmRows;
static int  g_bmmSel = -1;                        // 焦点行（锚点）
static std::set<int> g_bmmSelSet;                 // 多选集合（Ctrl/Shift）
static int  g_bmmHoverRow = -1;
static int  g_bmmScroll = 0;
static bool g_bmmDragOn = false;
static int  g_bmmDragFrom = -1;
static int  g_bmmDragY0 = 0;
static bool g_bmmListReg = false;

// 前向声明（定义在本块后部）
static void BmmFillTree();
static void BmmFillList();
static bool BmmRowBookmark(int row, Bookmark& out);
static void BmmListMenu(int row);
static void BmmEditDialog(const Bookmark* existing, int parentId);
static void BmmOpenRow(int row);
static void BmmTreeRebuild();

static int BmmRowH() { return D(40); }

static int BmmMaxScroll(HWND h) {
    RECT rc; GetClientRect(h, &rc);
    int total = (int)g_bmmRows.size() * BmmRowH();
    int view = rc.bottom - rc.top;
    return total > view ? total - view : 0;
}
static void BmmClampScroll(HWND h) {
    int ms = BmmMaxScroll(h);
    if (g_bmmScroll < 0) g_bmmScroll = 0;
    if (g_bmmScroll > ms) g_bmmScroll = ms;
}
static bool BmmMoreHit(HWND h, int x) {
    RECT rc; GetClientRect(h, &rc);
    return x >= rc.right - D(60) && x < rc.right - D(18);   // 避开右侧细滚动条
}
static int BmmRowAt(HWND h, int x, int y) {
    if (x >= 0) {
        RECT rc; GetClientRect(h, &rc);
        if (x >= rc.right - D(12)) return -1;          // 滚动条区域
    }
    int idx = (y + g_bmmScroll) / BmmRowH();
    if (idx < 0 || idx >= (int)g_bmmRows.size()) return -1;
    return idx;
}

// 路径面包屑
static std::wstring BmmPathOf(int folderId) {
    std::wstring path = L"书签栏";
    if (folderId <= 0) return path;
    auto all = AppCore::inst().listBookmarks();
    std::vector<std::wstring> segs;
    int cur = folderId, guard = 0;
    while (cur > 0 && guard++ < 32) {
        bool found = false;
        for (auto& b : all) if (b.id == cur) { segs.push_back(u8to16(b.name)); cur = b.parentId; found = true; break; }
        if (!found) break;
    }
    for (auto it = segs.rbegin(); it != segs.rend(); ++it) { path += L" / "; path += *it; }
    return path;
}

// 树
static void BmmFillTree() {
    if (!g_bmmTree) return;
    BmmTreeRebuild();
    InvalidateRect(g_bmmTree, nullptr, FALSE);
}

// Gdiplus::Image → HBITMAP
static HBITMAP BmmImageToBitmap(Gdiplus::Image* img, int w, int h) {
    if (!img) return nullptr;
    BITMAPINFO bi = {};
    bi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bi.bmiHeader.biWidth = w;
    bi.bmiHeader.biHeight = -h;
    bi.bmiHeader.biPlanes = 1;
    bi.bmiHeader.biBitCount = 32;
    bi.bmiHeader.biCompression = BI_RGB;
    void* bits = nullptr;
    HDC sdc = GetDC(nullptr);
    HDC mdc = CreateCompatibleDC(sdc);
    HBITMAP bmp = CreateDIBSection(mdc, &bi, DIB_RGB_COLORS, &bits, nullptr, 0);
    if (bmp && bits) {
        HGDIOBJ old = SelectObject(mdc, bmp);
        Gdiplus::Graphics g(mdc);
        g.SetInterpolationMode(Gdiplus::InterpolationModeHighQuality);
        g.SetSmoothingMode(Gdiplus::SmoothingModeHighQuality);
        g.Clear(Gdiplus::Color(0, 0, 0, 0));
        g.DrawImage(img, 0, 0, w, h);
        SelectObject(mdc, old);
    }
    DeleteDC(mdc);
    ReleaseDC(nullptr, sdc);
    return bmp;
}

// 列表数据
static void BmmFillList() {
    g_bmmRows.clear();
    g_bmmSel = -1;
    g_bmmHoverRow = -1;
    g_bmmScroll = 0;
    auto all = AppCore::inst().listBookmarks();
    std::wstring q = SugLower(TrimWs(g_bmmQuery.c_str()));
    for (auto& b : all) {
        if (q.empty()) {
            if (b.parentId != g_bmmFolder) continue;
        } else {
            std::wstring nm = SugLower(u8to16(b.name)), ur = SugLower(u8to16(b.url));
            if (nm.find(q) == std::wstring::npos && ur.find(q) == std::wstring::npos) continue;
        }
        BmmRow r;
        r.id = b.id;
        r.name = u8to16(b.name);
        r.url = u8to16(b.url);
        r.isFolder = b.isFolder;
        if (!b.isFolder) {
            auto ic = g_iconCache.find(b.id);
            if (ic != g_iconCache.end() && ic->second) r.icon = BmmImageToBitmap(ic->second, D(16), D(16));
        }
        g_bmmRows.push_back(r);
    }
    if (g_bmmCrumb)
        SetWindowTextW(g_bmmCrumb, (q.empty() ? BmmPathOf(g_bmmFolder) : L"搜索结果（全部文件夹）").c_str());
    if (g_bmmList) InvalidateRect(g_bmmList, nullptr, TRUE);
}

static bool BmmRowBookmark(int row, Bookmark& out) {
    if (row < 0 || row >= (int)g_bmmRows.size()) return false;
    int id = g_bmmRows[row].id;
    for (auto& b : AppCore::inst().listBookmarks()) if (b.id == id) { out = b; return true; }
    return false;
}

static void BmmOpenRow(int row) {
    if (row < 0 || row >= (int)g_bmmRows.size()) return;
    Bookmark b;
    if (!BmmRowBookmark(row, b)) return;
    if (b.isFolder) {
        g_bmmFolder = b.id;
        g_bmmQuery.clear();
        if (g_bmmSearch) SetWindowTextW(g_bmmSearch, L"");
        BmmFillList();
    } else {
        CreateTab(u8to16(b.url), b.platform, b.id);
        SetConsoleMode(false);
    }
}

// 绘制
static void BmmDrawRow(HDC dc, HWND h, int row, const RECT& rcRow) {
    const BmmRow& r = g_bmmRows[row];
    const bool sel = (!g_bmmSelSet.empty() ? (g_bmmSelSet.count(row) > 0) : (row == g_bmmSel));
    const bool hot = (row == g_bmmHoverRow);
    if (sel || hot) {
        COLORREF bg = sel ? RGB(232, 240, 254) : BlendCol(g_chromeActive, g_chromeTextOn, 6);
        HBRUSH b = CreateSolidBrush(bg);
        FillRect(dc, &rcRow, b);
        DeleteObject(b);
    }
    RECT rc; GetClientRect(h, &rc);
    const int padL = D(16), iconS = D(16);
    const int urlX = rc.left + (rc.right - rc.left) / 2;
    int cy = (rcRow.top + rcRow.bottom) / 2;
    int icX = rcRow.left + padL;
    if (r.isFolder) {
        DrawFolderIcon(dc, icX, cy - iconS / 2, 16, RGB(236, 190, 84), RGB(198, 145, 40));
    } else if (r.icon) {
        HDC mdc = CreateCompatibleDC(dc);
        HGDIOBJ old = SelectObject(mdc, r.icon);
        BitBlt(dc, icX, cy - iconS / 2, iconS, iconS, mdc, 0, 0, SRCCOPY);
        SelectObject(mdc, old);
        DeleteDC(mdc);
    }
    SetBkMode(dc, TRANSPARENT);
    SetTextColor(dc, g_chromeTextOn);
    HFONT of = (HFONT)SelectObject(dc, GetFontBm());
    RECT nr = { icX + iconS + D(10), rcRow.top, urlX - D(16), rcRow.bottom };
    DrawTextW(dc, r.name.c_str(), -1, &nr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS | DT_NOPREFIX);
    SetTextColor(dc, g_chromeTextOff);
    RECT ur = { urlX, rcRow.top, rc.right - D(64), rcRow.bottom };
    DrawTextW(dc, r.url.c_str(), -1, &ur, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS | DT_NOPREFIX);
    SelectObject(dc, of);
    if (hot) {
        int ccx = rc.right - D(38), ccy = cy, rad = D(14);
        COLORREF hc = BlendCol(sel ? RGB(232, 240, 254) : BlendCol(g_chromeActive, g_chromeTextOn, 6),
                               g_chromeTextOn, 12);
        HBRUSH hb = CreateSolidBrush(hc);
        HPEN hp = CreatePen(PS_SOLID, 1, hc);
        HGDIOBJ o1 = SelectObject(dc, hb), o2 = (HGDIOBJ)SelectObject(dc, hp);
        Ellipse(dc, ccx - rad, ccy - rad, ccx + rad + 1, ccy + rad + 1);
        SelectObject(dc, o1); SelectObject(dc, o2);
        DeleteObject(hb); DeleteObject(hp);
        SetTextColor(dc, g_chromeTextOn);
        HFONT of2 = (HFONT)SelectObject(dc, GetFontAddr());
        RECT mr = { ccx - D(16), rcRow.top, ccx + D(16), rcRow.bottom };
        DrawTextW(dc, L"⋮", -1, &mr, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        SelectObject(dc, of2);
    }
}

static void BmmDrawScrollbar(HDC dc, HWND h) {
    RECT rc; GetClientRect(h, &rc);
    int total = (int)g_bmmRows.size() * BmmRowH();
    int view = rc.bottom - rc.top;
    if (total <= view) return;
    int sbW = D(8);
    int x0 = rc.right - sbW - D(2);
    HBRUSH tb = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 4));
    RECT tr = { x0, D(4), x0 + sbW, rc.bottom - D(4) };
    HRGN rg = CreateRoundRectRgn(tr.left, tr.top, tr.right, tr.bottom, sbW, sbW);
    FillRgn(dc, rg, tb);
    DeleteObject(rg);
    DeleteObject(tb);
    int trackH = tr.bottom - tr.top;
    int thumbH = (int)((long long)trackH * view / total);
    if (thumbH < D(24)) thumbH = D(24);
    int thumbY = tr.top + (int)((long long)(trackH - thumbH) * g_bmmScroll / (total - view));
    HBRUSH thb = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 32));
    RECT hr = { x0, thumbY, x0 + sbW, thumbY + thumbH };
    HRGN hg = CreateRoundRectRgn(hr.left, hr.top, hr.right, hr.bottom, sbW, sbW);
    FillRgn(dc, hg, thb);
    DeleteObject(hg);
    DeleteObject(thb);
}

static LRESULT CALLBACK BmmListProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_PAINT: {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps);
        RECT rc; GetClientRect(h, &rc);
        HBRUSH bg = CreateSolidBrush(g_chromeActive);
        FillRect(dc, &rc, bg);
        DeleteObject(bg);
        int rh = BmmRowH();
        int first = g_bmmScroll / rh;
        int last = (g_bmmScroll + (rc.bottom - rc.top)) / rh + 1;
        for (int i = first; i <= last && i < (int)g_bmmRows.size(); ++i) {
            if (i < 0) continue;
            RECT rr = { rc.left, i * rh - g_bmmScroll, rc.right, (i + 1) * rh - g_bmmScroll };
            if (rr.bottom < 0 || rr.top > rc.bottom) continue;
            BmmDrawRow(dc, h, i, rr);
        }
        BmmDrawScrollbar(dc, h);
        EndPaint(h, &ps);
        return 0;
    }
    case WM_ERASEBKGND:
        return 1;
    case WM_MOUSEMOVE: {
        int x = GET_X_LPARAM(l), y = GET_Y_LPARAM(l);
        if (g_bmmDragFrom >= 0 && (w & MK_LBUTTON) && !g_bmmDragOn) {
            if (abs(y - g_bmmDragY0) > D(6)) { g_bmmDragOn = true; SetCursor(LoadCursorW(nullptr, IDC_SIZENS)); }
        }
        if (!g_bmmDragOn) {
            int row = BmmRowAt(h, x, y);
            if (row != g_bmmHoverRow) { g_bmmHoverRow = row; InvalidateRect(h, nullptr, FALSE); }
            TRACKMOUSEEVENT tme = { sizeof(tme), TME_LEAVE, h, 0 };
            TrackMouseEvent(&tme);
        }
        return 0;
    }
    case WM_MOUSELEAVE:
        if (g_bmmHoverRow != -1) { g_bmmHoverRow = -1; InvalidateRect(h, nullptr, FALSE); }
        return 0;
    case WM_LBUTTONDOWN: {
        int x = GET_X_LPARAM(l), y = GET_Y_LPARAM(l);
        int row = BmmRowAt(h, x, y);
        if (row >= 0 && BmmMoreHit(h, x)) {
            g_bmmSel = row;
            InvalidateRect(h, nullptr, FALSE);
            BmmListMenu(row);
            return 0;
        }
        if (row >= 0) {
            const bool ctrl = (GetKeyState(VK_CONTROL) & 0x8000) != 0;
            const bool shift = (GetKeyState(VK_SHIFT) & 0x8000) != 0;
            if (ctrl) {                                  // Ctrl：切换单行
                if (g_bmmSelSet.count(row)) g_bmmSelSet.erase(row); else g_bmmSelSet.insert(row);
                g_bmmSel = row;
            } else if (shift && g_bmmSel >= 0) {         // Shift：范围选择
                int a = g_bmmSel < row ? g_bmmSel : row;
                int b = g_bmmSel < row ? row : g_bmmSel;
                g_bmmSelSet.clear();
                for (int i = a; i <= b; ++i) g_bmmSelSet.insert(i);
            } else {                                     // 普通：单选
                g_bmmSelSet.clear();
                g_bmmSelSet.insert(row);
                g_bmmSel = row;
            }
            g_bmmDragFrom = row; g_bmmDragY0 = y; g_bmmDragOn = false;
            InvalidateRect(h, nullptr, FALSE);
        }
        SetFocus(h);
        return 0;
    }
    case WM_LBUTTONUP: {
        int from = g_bmmDragFrom;
        bool dragged = g_bmmDragOn;
        g_bmmDragFrom = -1;
        g_bmmDragOn = false;
        if (dragged && from >= 0) {
            int to = BmmRowAt(h, GET_X_LPARAM(l), GET_Y_LPARAM(l));
            if (to >= 0 && to != from) {
                Bookmark a, b2;
                if (BmmRowBookmark(from, a) && BmmRowBookmark(to, b2)) {
                    AppCore::inst().moveBookmark(a.id, b2.sort, b2.parentId);
                    BmmFillTree(); BmmFillList(); RefreshBookmarkBar(); PushState();
                }
            }
            return 0;
        }
        return 0;
    }
    case WM_LBUTTONDBLCLK: {
        int row = BmmRowAt(h, GET_X_LPARAM(l), GET_Y_LPARAM(l));
        if (row >= 0) BmmOpenRow(row);
        return 0;
    }
    case WM_MOUSEWHEEL: {
        int delta = GET_WHEEL_DELTA_WPARAM(w);
        g_bmmScroll -= (delta / WHEEL_DELTA) * BmmRowH() * 3;
        BmmClampScroll(h);
        InvalidateRect(h, nullptr, FALSE);
        return 0;
    }
    case WM_KEYDOWN: {
        int n = (int)g_bmmRows.size();
        if (w == VK_DOWN && g_bmmSel + 1 < n) { ++g_bmmSel; InvalidateRect(h, nullptr, FALSE); }
        else if (w == VK_UP && g_bmmSel > 0) { --g_bmmSel; InvalidateRect(h, nullptr, FALSE); }
        else if (w == VK_RETURN && g_bmmSel >= 0) { BmmOpenRow(g_bmmSel); }
        else if (w == VK_DELETE && (g_bmmSel >= 0 || !g_bmmSelSet.empty())) {
            int nSel = g_bmmSelSet.empty() ? 1 : (int)g_bmmSelSet.size();
            wchar_t q[128];
            _snwprintf_s(q, 128, _TRUNCATE, L"删除所选 %d 项书签？", nSel);
            if (MessageBoxW(h, q, L"书签管理器", MB_OKCANCEL | MB_ICONQUESTION) == IDOK) {
                std::vector<int> ids;
                if (g_bmmSelSet.empty()) { Bookmark b; if (BmmRowBookmark(g_bmmSel, b)) ids.push_back(b.id); }
                else for (int row : g_bmmSelSet) { Bookmark b; if (BmmRowBookmark(row, b)) ids.push_back(b.id); }
                for (int id : ids) AppCore::inst().delBookmark(id);
                g_bmmSelSet.clear();
                BmmFillTree(); BmmFillList(); RefreshBookmarkBar(); PushState();
            }
        }
        return 0;
    }
    }
    return DefWindowProcW(h, m, w, l);
}

// ---------------- 自绘树（Chrome 文件夹树：旋转箭头 + 文件夹图标 + 淡灰选中条） ----------------
struct BmmNode {
    int id = 0;
    std::wstring name;
    int depth = 0;
    bool hasChildren = false;
    bool expanded = true;
};
static std::vector<BmmNode> g_bmmNodes;
static std::map<int, bool> g_bmmExpanded;      // folderId → 是否展开（默认展开）
static int  g_bmmTreeSel = 0;                  // 选中文件夹 id（0=书签栏）
static int  g_bmmTreeHover = -1;               // 悬停行
static int  g_bmmTreeScroll = 0;
static bool g_bmmTreeReg = false;
static int  g_bmmWinHot = -1;                      // 窗口按钮悬停（0=最小 1=最大 2=关闭）
static int  BmmTitleH() { return D(40); }          // 自绘标题栏高度

static int BmmTreeRowH() { return D(32); }

// 重建可见节点（按展开状态展开）
static void BmmTreeRebuild() {
    g_bmmNodes.clear();
    auto all = AppCore::inst().listBookmarks();
    // 根
    bool rootHasChild = false;
    for (auto& b : all) if (b.isFolder && b.parentId == 0) { rootHasChild = true; break; }
    BmmNode root;
    root.id = 0;
    root.name = L"书签栏";
    root.depth = 0;
    root.hasChildren = rootHasChild;
    root.expanded = true;                       // 根始终展开
    g_bmmNodes.push_back(root);

    std::function<void(int, int)> walk = [&](int pid, int depth) {
        if (depth > 8) return;
        for (auto& b : all) {
            if (!b.isFolder || b.parentId != pid) continue;
            bool kid = false;
            for (auto& c : all) if (c.isFolder && c.parentId == b.id) { kid = true; break; }
            BmmNode n;
            n.id = b.id;
            n.name = u8to16(b.name);
            n.depth = depth;
            n.hasChildren = kid;
            auto it = g_bmmExpanded.find(b.id);
            n.expanded = (it == g_bmmExpanded.end()) ? true : it->second;
            g_bmmNodes.push_back(n);
            if (kid && n.expanded) walk(b.id, depth + 1);
        }
    };
    walk(0, 1);
}

static int BmmTreeRowAt(HWND h, int x, int y) {
    int idx = (y + g_bmmTreeScroll) / BmmTreeRowH();
    if (idx < 0 || idx >= (int)g_bmmNodes.size()) return -1;
    (void)h; (void)x;
    return idx;
}

// 展开箭头命中区（行首缩进后 D(0..20)）
static bool BmmTreeArrowHit(int x, int depth) {
    int base = D(10) + depth * D(16);
    return x >= base && x < base + D(20);
}

static void BmmTreeDrawRow(HDC dc, HWND h, int i, const RECT& rr) {
    const BmmNode& n = g_bmmNodes[i];
    bool sel = (n.id == g_bmmTreeSel);
    bool hot = (i == g_bmmTreeHover);
    if (sel || hot) {
        COLORREF bg = sel ? BlendCol(g_chromeActive, g_chromeTextOn, 8) : BlendCol(g_chromeActive, g_chromeTextOn, 4);
        HBRUSH b = CreateSolidBrush(bg);
        RECT ir = { rr.left + D(6), rr.top + D(2), rr.right - D(6), rr.bottom - D(2) };
        HRGN rg = CreateRoundRectRgn(ir.left, ir.top, ir.right, ir.bottom, D(8), D(8));
        FillRgn(dc, rg, b);
        DeleteObject(rg);
        DeleteObject(b);
    }
    int x = rr.left + D(10) + n.depth * D(16);
    int cy = (rr.top + rr.bottom) / 2;
    // 展开箭头（Chrome：小三角，展开时朝下）
    if (n.hasChildren) {
        int s = D(4);
        POINT tri[3];
        if (n.expanded) { tri[0].x = x - s; tri[0].y = cy - s / 2; tri[1].x = x + s; tri[1].y = cy - s / 2; tri[2].x = x; tri[2].y = cy + s; }
        else { tri[0].x = x - s / 2; tri[0].y = cy - s; tri[1].x = x + s / 2; tri[1].y = cy + s; tri[2].x = x - s / 2; tri[2].y = cy + s; }
        HBRUSH ab = CreateSolidBrush(g_chromeTextOff);
        HGDIOBJ oa = SelectObject(dc, ab);
        Polygon(dc, tri, 3);
        SelectObject(dc, oa);
        DeleteObject(ab);
    }
    // 文件夹图标
    int ix = x + D(14);
    DrawFolderIcon(dc, ix, cy - D(7), 14, RGB(236, 190, 84), RGB(198, 145, 40));
    // 名称
    SetBkMode(dc, TRANSPARENT);
    SetTextColor(dc, sel ? g_chromeTextOn : g_chromeTextOff);
    HFONT of = (HFONT)SelectObject(dc, GetFontBm());
    RECT tr = { ix + D(20), rr.top, rr.right - D(8), rr.bottom };
    DrawTextW(dc, n.name.c_str(), -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS | DT_NOPREFIX);
    SelectObject(dc, of);
}

static LRESULT CALLBACK BmmTreeProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_PAINT: {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps);
        RECT rc; GetClientRect(h, &rc);
        HBRUSH bg = CreateSolidBrush(g_chromeActive);
        FillRect(dc, &rc, bg);
        DeleteObject(bg);
        int rh = BmmTreeRowH();
        int first = g_bmmTreeScroll / rh;
        int last = (g_bmmTreeScroll + (rc.bottom - rc.top)) / rh + 1;
        for (int i = first; i <= last && i < (int)g_bmmNodes.size(); ++i) {
            if (i < 0) continue;
            RECT rr = { rc.left, i * rh - g_bmmTreeScroll, rc.right, (i + 1) * rh - g_bmmTreeScroll };
            if (rr.bottom < 0 || rr.top > rc.bottom) continue;
            BmmTreeDrawRow(dc, h, i, rr);
        }
        EndPaint(h, &ps);
        return 0;
    }
    case WM_ERASEBKGND:
        return 1;
    case WM_MOUSEMOVE: {
        int i = BmmTreeRowAt(h, GET_X_LPARAM(l), GET_Y_LPARAM(l));
        if (i != g_bmmTreeHover) { g_bmmTreeHover = i; InvalidateRect(h, nullptr, FALSE); }
        TRACKMOUSEEVENT tme = { sizeof(tme), TME_LEAVE, h, 0 };
        TrackMouseEvent(&tme);
        return 0;
    }
    case WM_MOUSELEAVE:
        if (g_bmmTreeHover != -1) { g_bmmTreeHover = -1; InvalidateRect(h, nullptr, FALSE); }
        return 0;
    case WM_LBUTTONDOWN: {
        int x = GET_X_LPARAM(l), y = GET_Y_LPARAM(l);
        int i = BmmTreeRowAt(h, x, y);
        if (i < 0) return 0;
        const BmmNode n = g_bmmNodes[i];
        if (n.hasChildren && BmmTreeArrowHit(x, n.depth)) {     // 点箭头：只展开/折叠
            g_bmmExpanded[n.id] = !n.expanded;
            BmmTreeRebuild();
            InvalidateRect(h, nullptr, FALSE);
            return 0;
        }
        g_bmmTreeSel = n.id;
        g_bmmFolder = n.id;
        g_bmmQuery.clear();
        if (g_bmmSearch) SetWindowTextW(g_bmmSearch, L"");
        BmmFillList();
        InvalidateRect(h, nullptr, FALSE);
        SetFocus(h);
        return 0;
    }
    case WM_LBUTTONDBLCLK: {
        int i = BmmTreeRowAt(h, GET_X_LPARAM(l), GET_Y_LPARAM(l));
        if (i >= 0 && g_bmmNodes[i].hasChildren) {
            g_bmmExpanded[g_bmmNodes[i].id] = !g_bmmNodes[i].expanded;
            BmmTreeRebuild();
            InvalidateRect(h, nullptr, FALSE);
        }
        return 0;
    }
    case WM_MOUSEWHEEL: {
        int delta = GET_WHEEL_DELTA_WPARAM(w);
        RECT rc; GetClientRect(h, &rc);
        int total = (int)g_bmmNodes.size() * BmmTreeRowH();
        int maxS = total > (rc.bottom - rc.top) ? total - (rc.bottom - rc.top) : 0;
        g_bmmTreeScroll -= (delta / WHEEL_DELTA) * BmmTreeRowH() * 3;
        if (g_bmmTreeScroll < 0) g_bmmTreeScroll = 0;
        if (g_bmmTreeScroll > maxS) g_bmmTreeScroll = maxS;
        InvalidateRect(h, nullptr, FALSE);
        return 0;
    }
    case WM_KEYDOWN: {
        int n = (int)g_bmmNodes.size();
        int cur = -1;
        for (int i = 0; i < n; ++i) if (g_bmmNodes[i].id == g_bmmTreeSel) { cur = i; break; }
        if (w == VK_DOWN && cur + 1 < n) {
            g_bmmTreeSel = g_bmmNodes[cur + 1].id; g_bmmFolder = g_bmmTreeSel; BmmFillList(); InvalidateRect(h, nullptr, FALSE);
        } else if (w == VK_UP && cur > 0) {
            g_bmmTreeSel = g_bmmNodes[cur - 1].id; g_bmmFolder = g_bmmTreeSel; BmmFillList(); InvalidateRect(h, nullptr, FALSE);
        } else if (w == VK_LEFT && cur >= 0) {
            if (g_bmmNodes[cur].expanded && g_bmmNodes[cur].hasChildren) {
                g_bmmExpanded[g_bmmNodes[cur].id] = false; BmmTreeRebuild(); InvalidateRect(h, nullptr, FALSE);
            }
        } else if (w == VK_RIGHT && cur >= 0) {
            if (!g_bmmNodes[cur].expanded && g_bmmNodes[cur].hasChildren) {
                g_bmmExpanded[g_bmmNodes[cur].id] = true; BmmTreeRebuild(); InvalidateRect(h, nullptr, FALSE);
            }
        }
        return 0;
    }
    }
    return DefWindowProcW(h, m, w, l);
}

// 修改/新建收藏弹窗
static void BmmEditDialog(const Bookmark* existing, int parentId) {
    BmDlgCtx r = ShowBmDlg(g_bmmWnd ? g_bmmWnd : g_hwnd, existing ? L"修改书签" : L"添加书签",
                           existing ? u8to16(existing->name) : L"",
                           existing ? u8to16(existing->url) : L"",
                           existing ? existing->parentId : parentId);
    if (!r.ok) return;
    std::wstring u = TrimWs(r.url), nm = TrimWs(r.name);
    if (u.empty()) return;
    if (u.find(L"://") == std::wstring::npos && u.find(L'.') != std::wstring::npos) u = L"https://" + u;
    if (nm.empty()) nm = u;
    if (existing) AppCore::inst().updateBookmark(existing->id, u16to8(nm), u16to8(u), existing->platform);
    else AppCore::inst().addBookmark(u16to8(nm), u16to8(u), "", r.folderId);
    BmmFillTree(); BmmFillList(); RefreshBookmarkBar(); PushState();
}

// 行菜单（Chrome 条目/文件夹两套）
static void BmmListMenu(int row) {
    Bookmark b;
    bool ok = BmmRowBookmark(row, b);
    HMENU m = CreatePopupMenu();
    if (ok && !b.isFolder) {
        AppendOwned(m, 101, L"在新标签页中打开");
        AppendOwned(m, 102, L"在新窗口中打开");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        AppendOwned(m, 110, L"修改…");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        AppendOwned(m, 121, L"复制");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        AppendOwned(m, 130, L"删除");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        AppendOwned(m, 140, L"添加书签");
        AppendOwned(m, 141, L"添加文件夹…");
    } else if (ok && b.isFolder) {
        AppendOwned(m, 160, L"打开全部书签");
        AppendOwned(m, 161, L"在新窗口中打开全部书签");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        AppendOwned(m, 111, L"重命名…");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        AppendOwned(m, 121, L"复制");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        AppendOwned(m, 130, L"删除");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        AppendOwned(m, 140, L"添加书签");
        AppendOwned(m, 141, L"添加文件夹…");
    } else {
        AppendOwned(m, 140, L"添加书签");
        AppendOwned(m, 141, L"添加文件夹…");
    }
    POINT pt;
    GetCursorPos(&pt);    StyleMenu(m);

    int r = (int)TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, g_bmmWnd, nullptr);
    DestroyMenu(m);
    if (!r) return;
    if (r == 101 || r == 102) { CreateTab(u8to16(b.url), b.platform, b.id); SetConsoleMode(false); }
    else if (r == 110) BmmEditDialog(&b, b.parentId);
    else if (r == 111) {
        BmDlgCtx rr = ShowBmDlg(g_bmmWnd, L"重命名文件夹", u8to16(b.name), L"", b.parentId);
        if (rr.ok) { std::wstring nm = TrimWs(rr.name); if (!nm.empty()) AppCore::inst().renameBookmark(b.id, u16to8(nm)); }
        BmmFillTree(); BmmFillList(); RefreshBookmarkBar(); PushState();
    } else if (r == 121) { AppCore::inst().copyBookmark(b.id); BmmFillList(); RefreshBookmarkBar(); }
    else if (r == 130) {
        if (MessageBoxW(g_bmmWnd, b.isFolder ? L"删除该文件夹及其中的所有书签？" : L"删除该书签？",
                        L"书签管理器", MB_OKCANCEL | MB_ICONQUESTION) == IDOK) {
            AppCore::inst().delBookmark(b.id);
            BmmFillTree(); BmmFillList(); RefreshBookmarkBar(); PushState();
        }
    } else if (r == 160 || r == 161) {
        for (auto& x : AppCore::inst().listBookmarks())
            if (x.parentId == b.id && !x.isFolder) CreateTab(u8to16(x.url), x.platform, x.id, true);
        SetConsoleMode(false);
    } else if (r == 140) BmmEditDialog(nullptr, g_bmmFolder);
    else if (r == 141) {
        BmDlgCtx rf = ShowBmDlg(g_bmmWnd, L"添加文件夹", L"新建文件夹", L"", g_bmmFolder);
        if (rf.ok) {
            std::wstring nm = TrimWs(rf.name);
            if (nm.empty()) nm = L"新建文件夹";
            AppCore::inst().addFolder(u16to8(nm), rf.folderId);
            BmmFillTree(); BmmFillList(); RefreshBookmarkBar(); PushState();
        }
    }
}

static LRESULT CALLBACK BmmProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_MEASUREITEM:
        if (OwnedMenuMeasure((LPMEASUREITEMSTRUCT)l)) return TRUE;
        break;
    case WM_DRAWITEM:
        if (OwnedMenuDraw((LPDRAWITEMSTRUCT)l)) return TRUE;
        break;
    case WM_CREATE: {
        HFONT fb = GetFontBm();
        g_bmmCrumb = CW(L"STATIC", L"书签栏", WS_CHILD | WS_VISIBLE, 0, 0, 10, 10, h, nullptr, nullptr, nullptr);
        SendMessageW(g_bmmCrumb, WM_SETFONT, (WPARAM)fb, TRUE);
        g_bmmSearch = CW(L"EDIT", L"", WS_CHILD | WS_VISIBLE | ES_AUTOHSCROLL | WS_BORDER, 0, 0, 10, 10, h,
                         (HMENU)(INT_PTR)9001, nullptr, nullptr);
        SendMessageW(g_bmmSearch, WM_SETFONT, (WPARAM)GetFontAddr(), TRUE);
        SendMessageW(g_bmmSearch, EM_SETCUEBANNER, TRUE, (LPARAM)L"搜索书签");
        g_bmmMore = CW(L"BUTTON", L"⋮", WS_CHILD | WS_VISIBLE | BS_PUSHBUTTON, 0, 0, 10, 10, h,
                       (HMENU)(INT_PTR)9004, nullptr, nullptr);
        SendMessageW(g_bmmMore, WM_SETFONT, (WPARAM)GetFontAddr(), TRUE);
        if (!g_bmmTreeReg) {
            WNDCLASSEXW wt2 = { sizeof(wt2) };
            wt2.lpfnWndProc = BmmTreeProc;
            wt2.hInstance = GetModuleHandleW(nullptr);
            wt2.hCursor = LoadCursorW(nullptr, IDC_ARROW);
            wt2.lpszClassName = L"MEBBmTree";
            RegisterClassExW(&wt2);
            g_bmmTreeReg = true;
        }
        g_bmmTree = CW(L"MEBBmTree", L"", WS_CHILD | WS_VISIBLE, 0, 0, 10, 10, h,
                       (HMENU)(INT_PTR)9002, nullptr, nullptr);
        // 自绘列表
        if (!g_bmmListReg) {
            WNDCLASSEXW wc = { sizeof(wc) };
            wc.lpfnWndProc = BmmListProc;
            wc.hInstance = GetModuleHandleW(nullptr);
            wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
            wc.lpszClassName = L"MEBBmList";
            RegisterClassExW(&wc);
            g_bmmListReg = true;
        }
        g_bmmList = CW(L"MEBBmList", L"", WS_CHILD | WS_VISIBLE, 0, 0, 10, 10, h,
                       (HMENU)(INT_PTR)9003, nullptr, nullptr);
        BmmFillTree();
        BmmFillList();
        return 0;
    }
    case WM_SIZE: {
        RECT rc; GetClientRect(h, &rc);
        int th = BmmTitleH();
        int top = th + D(52), sbW = D(240);
        if (g_bmmCrumb) MoveWindow(g_bmmCrumb, D(16), th + D(14), D(560), D(26), TRUE);
        if (g_bmmSearch) MoveWindow(g_bmmSearch, rc.right - D(400), th + D(12), D(340), D(28), TRUE);
        if (g_bmmMore) MoveWindow(g_bmmMore, rc.right - D(52), th + D(10), D(36), D(30), TRUE);
        if (g_bmmTree) MoveWindow(g_bmmTree, 0, top, sbW, rc.bottom - top, TRUE);
        if (g_bmmList) MoveWindow(g_bmmList, sbW + D(1), top, rc.right - sbW - D(1), rc.bottom - top, TRUE);
        InvalidateRect(h, nullptr, FALSE);
        return 0;
    }
    case WM_NCCALCSIZE:
        if (w) return 0;                    // 去掉系统非客户区（保留 WS_THICKFRAME 缩放）
        break;
    case WM_NCHITTEST: {
        POINT pt = { GET_X_LPARAM(l), GET_Y_LPARAM(l) };
        ScreenToClient(h, &pt);
        RECT rc; GetClientRect(h, &rc);
        const int E = D(7), th = BmmTitleH();
        bool l2 = pt.x < E, r2 = pt.x >= rc.right - E, t2 = pt.y < E, b2 = pt.y >= rc.bottom - E;
        if (t2 && l2) return HTTOPLEFT;
        if (t2 && r2) return HTTOPRIGHT;
        if (b2 && l2) return HTBOTTOMLEFT;
        if (b2 && r2) return HTBOTTOMRIGHT;
        if (l2) return HTLEFT;
        if (r2) return HTRIGHT;
        if (t2) return HTTOP;
        if (b2) return HTBOTTOM;
        if (pt.y < th && pt.x < rc.right - 3 * D(46)) return HTCAPTION;
        return HTCLIENT;
    }
    case WM_MOUSEMOVE: {
        POINT pt = { GET_X_LPARAM(l), GET_Y_LPARAM(l) };
        RECT rc; GetClientRect(h, &rc);
        int old = g_bmmWinHot;
        g_bmmWinHot = -1;
        if (pt.y < BmmTitleH() && pt.x >= rc.right - 3 * D(46)) {
            int i = (pt.x - (rc.right - 3 * D(46))) / D(46);
            if (i >= 0 && i < 3) g_bmmWinHot = i;
        }
        if (old != g_bmmWinHot) {
            RECT inv = { rc.right - 3 * D(46), 0, rc.right, BmmTitleH() };
            InvalidateRect(h, &inv, FALSE);
        }
        break;
    }
    case WM_LBUTTONDOWN: {
        POINT pt = { GET_X_LPARAM(l), GET_Y_LPARAM(l) };
        RECT rc; GetClientRect(h, &rc);
        if (pt.y < BmmTitleH() && pt.x >= rc.right - 3 * D(46)) {
            int i = (pt.x - (rc.right - 3 * D(46))) / D(46);
            if (i == 0) ShowWindow(h, SW_MINIMIZE);
            else if (i == 1) ShowWindow(h, IsZoomed(h) ? SW_RESTORE : SW_MAXIMIZE);
            else if (i == 2) PostMessageW(h, WM_CLOSE, 0, 0);
            return 0;
        }
        break;
    }
    case WM_PAINT: {   // 自绘标题栏 + 树/列表分割线
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps);
        RECT rc; GetClientRect(h, &rc);
        HBRUSH bg = CreateSolidBrush(g_chromeActive);
        FillRect(dc, &rc, bg);
        DeleteObject(bg);
        int th = BmmTitleH();
        COLORREF barCol = BlendCol(g_chromeActive, g_chromeTextOn, 3);
        RECT trc = { 0, 0, rc.right, th };
        HBRUSH tb = CreateSolidBrush(barCol);
        FillRect(dc, &trc, tb);
        DeleteObject(tb);
        SetBkMode(dc, TRANSPARENT);
        SetTextColor(dc, g_chromeTextOn);
        HFONT of = (HFONT)SelectObject(dc, GetFontAddr());
        RECT tt = { D(16), 0, rc.right - 3 * D(46) - D(12), th };
        DrawTextW(dc, L"书签管理器", -1, &tt, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX);
        SelectObject(dc, of);
        const int bw = D(46);
        for (int i = 0; i < 3; i++) {
            RECT br = { rc.right - 3 * bw + i * bw, 0, rc.right - 3 * bw + (i + 1) * bw, th };
            bool hov = (g_bmmWinHot == i);
            COLORREF btnBg = hov ? (i == 2 ? RGB(232, 17, 35) : BlendCol(barCol, g_chromeTextOn, 14)) : barCol;
            HBRUSH bb = CreateSolidBrush(btnBg);
            FillRect(dc, &br, bb);
            DeleteObject(bb);
            COLORREF glyph = (hov && i == 2) ? RGB(255, 255, 255) : RGB(32, 33, 36);
            int cx = (br.left + br.right) / 2, cy = th / 2;
            if (i == 0) {
                HPEN p = CreatePen(PS_SOLID, max(1, D(1)), glyph);
                HPEN op = (HPEN)SelectObject(dc, p);
                MoveToEx(dc, cx - D(5), cy, nullptr);
                LineTo(dc, cx + D(5), cy);
                SelectObject(dc, op);
                DeleteObject(p);
            } else if (i == 1) {
                HPEN p = CreatePen(PS_SOLID, max(1, D(1)), glyph);
                HPEN op = (HPEN)SelectObject(dc, p);
                HBRUSH ob = (HBRUSH)SelectObject(dc, (HBRUSH)GetStockObject(NULL_BRUSH));
                RECT mr = { cx - D(5), cy - D(5), cx + D(5), cy + D(5) };
                Rectangle(dc, mr.left, mr.top, mr.right, mr.bottom);
                SelectObject(dc, ob);
                SelectObject(dc, op);
                DeleteObject(p);
            } else {
                DrawX(dc, cx, cy, 5, glyph);
            }
        }
        int sbW = D(240);
        if (rc.right > sbW + D(4)) {
            HBRUSH sep = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 10));
            RECT sr = { sbW, th + D(52), sbW + 1, rc.bottom };
            FillRect(dc, &sr, sep);
            DeleteObject(sep);
        }
        EndPaint(h, &ps);
        return 0;
    }
    case WM_NOTIFY: {
        LPNMHDR nh = (LPNMHDR)l;
        break;
    }
    case WM_COMMAND: {
        int id = LOWORD(w);
        if (id == 9004) {   // ⋮ 菜单
            HMENU m = CreatePopupMenu();
            AppendOwned(m, 1, L"添加新书签");
            AppendOwned(m, 2, L"添加新文件夹");
            AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
            AppendOwned(m, 4, L"导入书签（HTML）…");
            AppendOwned(m, 5, L"导出书签（HTML）…");
            AppendOwned(m, 3, L"返回书签栏");
            RECT br; GetWindowRect(g_bmmMore, &br);
            int r = (int)TrackPopupMenu(m, TPM_LEFTBUTTON | TPM_RETURNCMD, br.left, br.bottom, 0, h, nullptr);
            DestroyMenu(m);
            if (r == 1) BmmEditDialog(nullptr, g_bmmFolder);
            else if (r == 2) {
                BmDlgCtx rf = ShowBmDlg(h, L"添加文件夹", L"新建文件夹", L"", g_bmmFolder);
                if (rf.ok) {
                    std::wstring nm = TrimWs(rf.name);
                    if (nm.empty()) nm = L"新建文件夹";
                    AppCore::inst().addFolder(u16to8(nm), rf.folderId);
                    BmmFillTree(); BmmFillList(); RefreshBookmarkBar(); PushState();
                }
            } else if (r == 4) {
                std::wstring path;
                if (BmFileDlg(false, path)) {
                    std::string err;
                    int n = BmImportHtml(path, &err);
                    wchar_t msg[256];
                    if (n < 0) _snwprintf_s(msg, 256, _TRUNCATE, L"导入失败：%s", u8to16(err).c_str());
                    else _snwprintf_s(msg, 256, _TRUNCATE, L"已导入 %d 条书签", n);
                    MessageBoxW(h, msg, L"导入书签", MB_OK | MB_ICONINFORMATION);
                    BmmFillTree(); BmmFillList(); RefreshBookmarkBar(); PushState();
                }
            } else if (r == 5) {
                std::wstring path;
                if (BmFileDlg(true, path)) {
                    bool ok = BmExportHtml(path);
                    MessageBoxW(h, ok ? L"已导出为 Chrome 兼容的书签 HTML" : L"导出失败（无法写入文件）",
                                L"导出书签", MB_OK | MB_ICONINFORMATION);
                }
            } else if (r == 3) {
                g_bmmFolder = 0;
                g_bmmQuery.clear();
                if (g_bmmSearch) SetWindowTextW(g_bmmSearch, L"");
                BmmFillList();
            }
            return 0;
        }
        if (id == 9001 && HIWORD(w) == EN_CHANGE) {
            wchar_t buf[256] = {};
            GetWindowTextW(g_bmmSearch, buf, 256);
            g_bmmQuery = buf;
            BmmFillList();
            return 0;
        }
        break;
    }
    case WM_CLOSE:
        DestroyWindow(h);
        return 0;
    case WM_DESTROY:
        g_bmmWnd = nullptr;
        return 0;
    }
    return DefWindowProcW(h, m, w, l);
}

static void ShowBmManager() {
    if (g_bmmWnd && IsWindow(g_bmmWnd)) {
        ShowWindow(g_bmmWnd, SW_SHOW);
        SetForegroundWindow(g_bmmWnd);
        return;
    }
    static bool reg = false;
    if (!reg) {
        WNDCLASSEXW wc = { sizeof(wc) };
        wc.lpfnWndProc = BmmProc;
        wc.hInstance = GetModuleHandleW(nullptr);
        wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
        wc.hbrBackground = CreateSolidBrush(g_chromeActive);
        wc.lpszClassName = L"MEBBmManager";
        RegisterClassExW(&wc);
        reg = true;
    }
    int w = D(1100), hh = D(720);
    RECT mr; GetWindowRect(g_hwnd, &mr);
    int x = mr.left + ((mr.right - mr.left) - w) / 2;
    int y = mr.top + ((mr.bottom - mr.top) - hh) / 2;
    g_bmmWnd = CreateWindowExW(0, L"MEBBmManager", L"书签管理器",
                               WS_POPUP | WS_THICKFRAME | WS_MINIMIZEBOX | WS_MAXIMIZEBOX | WS_CLIPCHILDREN,
                               x, y, w, hh, g_hwnd, nullptr, GetModuleHandleW(nullptr), nullptr);
    if (g_bmmWnd) { ShowWindow(g_bmmWnd, SW_SHOW); UpdateWindow(g_bmmWnd); }
}

// ---------------- 窗口 ----------------
static LRESULT CALLBACK WndProc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp) {
    switch (msg) {
    case WM_HOTKEY:
        if (wp == kHotkeyAddBm) AddCurrentToBookmarks();
        else if (wp == kHotkeyFocusAddr) {  // Ctrl+L：聚焦地址栏并全选
            ShowWindow(hwnd, SW_SHOW);
            SetForegroundWindow(hwnd);
            if (g_addrEdit) {
                SetFocus(g_addrEdit);
                SendMessageW(g_addrEdit, EM_SETSEL, 0, -1);
            }
        }
        return 0;
    case WM_CREATE: {
        g_hwnd = hwnd;
        RegisterHotKey(hwnd, kHotkeyAddBm, MOD_CONTROL, 'D');    // Ctrl+D 添加收藏
        RegisterHotKey(hwnd, kHotkeyFocusAddr, MOD_CONTROL, 'L');  // Ctrl+L 聚焦地址栏
        SetTimer(hwnd, ID_TIP_TIMER, 400, nullptr);
        {
            { std::string v = IniGetLine("bm_bar"); if (v == "0") g_bmBarShown = false; }
            std::string v = IniGetLine("tab_sleep_min");
            if (!v.empty()) { try { g_tabSleepMin = std::stoi(v); } catch (...) {} }
            SetTimer(hwnd, ID_TAB_SLEEP_TIMER, 60000, nullptr);   // 标签休眠巡检
        }  // 悬停提示轮询（常驻，仅浏览模式右栏可见时动作）
        RECT wrc;
        GetClientRect(hwnd, &wrc);
        int rcR = wrc.right;
        auto mkBtn = [&](int id, const wchar_t* txt, int x, int w, int y = 30) {
            HWND b = CW(L"BUTTON", txt, WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                   x, y, w, 30, hwnd, (HMENU)(INT_PTR)id, nullptr, nullptr);
            SendMessageW(b, WM_SETFONT, (WPARAM)GetFontTool(), TRUE);  // 大号导航图标
            EnableHover(b);  // 导航工具按钮 hover 背景/手型
            return b;
        };
        // ---- 工具栏（标签栏下方 y=36-78，内容上下居中于 y42-72）：后退/前进/刷新/停止 + 地址栏 + GO ----
        mkBtn(ID_BTN_BACK, L"◀", 4, 34);
        mkBtn(ID_BTN_FWD, L"▶", 40, 34);
        mkBtn(ID_BTN_REFRESH, L"⟳", 76, 34);
            mkBtn(ID_BTN_STOP, L"⏹", 76, 34);      // Chrome：✕ 与 ⟳ 占同一格（互斥显示）
        g_addrEdit = CW(L"EDIT", L"", WS_CHILD | WS_VISIBLE | ES_AUTOHSCROLL,   // 无边框（自绘圆角胶囊底）
                                   162, 35, 606, 20, hwnd, (HMENU)(INT_PTR)ID_ADDR_EDIT, nullptr, nullptr);
        SendMessageW(g_addrEdit, WM_SETFONT, (WPARAM)GetFontAddr(), TRUE);  // 大号字体
        SendMessageW(g_addrEdit, EM_SETMARGINS, EC_LEFTMARGIN | EC_RIGHTMARGIN, MAKELPARAM(D(4), D(2)));  // 胶囊内文字留白（已内缩，故取小）
        g_origEditProc = (WNDPROC)SetWindowLongPtrW(g_addrEdit, GWLP_WNDPROC, (LONG_PTR)AddrEditProc);
        MobileDebug(("addr-diag: created hwnd=" + std::to_string((long long)(intptr_t)g_addrEdit)).c_str());
        // 保存网页 / 网页截图 / 添加收藏（纯图标按钮，贴工具栏行右侧；SetLayout 负责随窗口宽度贴右定位）
        // 无 GO 按钮：地址栏回车即导航当前标签（AddrEditProc → ID_BTN_GO 命令）
        {
            HWND st = CW(L"BUTTON", L"★", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                    rcR - 240, 42, 34, 30, hwnd, (HMENU)(INT_PTR)ID_BTN_ADDBM, nullptr, nullptr);
            SendMessageW(st, WM_SETFONT, (WPARAM)GetFontBar(), TRUE);
            EnableHover(st);
            // 一键网页翻译图标：紧邻键鼠图标左侧（亮=开启，暗=关闭）
            HWND trb = CW(L"BUTTON", L"译", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                    rcR - 200, 42, 34, 30, hwnd, (HMENU)(INT_PTR)ID_BTN_TRANS, nullptr, nullptr);
            SendMessageW(trb, WM_SETFONT, (WPARAM)GetFontBar(), TRUE);
            EnableHover(trb);
            HWND rcb = CW(L"BUTTON", L"🖱", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                    rcR - 160, 42, 30, 30, hwnd, (HMENU)(INT_PTR)ID_BTN_REC, nullptr, nullptr);
            SendMessageW(rcb, WM_SETFONT, (WPARAM)GetFontBar(), TRUE);
            EnableHover(rcb);
            HWND sb = CW(L"BUTTON", L"💾", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                    rcR - 124, 42, 38, 30, hwnd, (HMENU)(INT_PTR)ID_BTN_SAVEPAGE, nullptr, nullptr);
            SendMessageW(sb, WM_SETFONT, (WPARAM)GetFontBar(), TRUE);
            EnableHover(sb);
            HWND cp = CW(L"BUTTON", L"📷", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                    rcR - 84, 42, 38, 30, hwnd, (HMENU)(INT_PTR)ID_BTN_CAPTURE, nullptr, nullptr);
            SendMessageW(cp, WM_SETFONT, (WPARAM)GetFontBar(), TRUE);
            EnableHover(cp);
            HWND dlt = CW(L"BUTTON", L"📥", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                    rcR - 44, 42, 38, 30, hwnd, (HMENU)(INT_PTR)ID_BTN_DOWNLOAD, nullptr, nullptr);
            SendMessageW(dlt, WM_SETFONT, (WPARAM)GetFontBar(), TRUE);
            EnableHover(dlt);
        }

        // 内容区：面板 + 浏览器 + 右实时流（无左栏）
            g_panelHost = CW(L"STATIC", L"", WS_CHILD | WS_VISIBLE | WS_CLIPSIBLINGS,
                                        0, 106, 800, 100, hwnd, nullptr, nullptr, nullptr);
            g_contentHost = CW(L"STATIC", L"", WS_CHILD | WS_VISIBLE | WS_CLIPSIBLINGS,
                                          0, 106, 800, 100, hwnd, nullptr, nullptr, nullptr);
            // 右侧实时流栏：浏览控制 + 标题/收缩 + ListView
            g_rightHost = CW(L"STATIC", L"", WS_CHILD | WS_VISIBLE | WS_CLIPSIBLINGS,
                                        1000, 106, 300, 100, hwnd, nullptr, nullptr, nullptr);
            // 右栏子控件的 WM_NOTIFY/WM_COMMAND 转发到主窗口（ListView 右键/按钮点击）
            g_origRightProc = (WNDPROC)SetWindowLongPtrW(g_rightHost, GWLP_WNDPROC, (LONG_PTR)RightHostProc);
            // 窗口控制按钮（最小化/最大化/关闭）由主窗口 WM_PAINT 自绘于右上角
            // （子窗口方案在最大化/初始化时序下不重绘；父绘制始终完整）
        // 「启用」复选框：信息流获取总开关（位于"» 实时信息流"标签左侧）
        HWND enR = CW(L"BUTTON", L"", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                 4, 34, 62, 26, hwnd, (HMENU)(INT_PTR)ID_BM_STREAM_EN, nullptr, nullptr);
        SendMessageW(enR, WM_SETFONT, (WPARAM)UiFont(), TRUE);
        EnableHover(enR);
        // 「AI过滤」勾选框：信息流标题行（启用 右侧，SetLayout 负责最终定位）
        HWND aifR = CW(L"BUTTON", L"", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                  68, 34, 86, 26, hwnd, (HMENU)(INT_PTR)ID_STREAM_AIFILTER, nullptr, nullptr);
        SendMessageW(aifR, WM_SETFONT, (WPARAM)UiFont(), TRUE);
        EnableHover(aifR);
        // 「清空列表」按钮：清空实时信息列表（AI过滤 右侧；底色/hover 与相邻勾选框一致）
        HWND clrR = CW(L"BUTTON", L"开始刷屏", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                  150, 34, 96, 26, hwnd, (HMENU)(INT_PTR)ID_BTN_STREAM_CLEAR, nullptr, nullptr);
        SendMessageW(clrR, WM_SETFONT, (WPARAM)UiFont(), TRUE);
        EnableHover(clrR);
        g_streamList = CreateWindowExW(0, WC_LISTVIEWW, L"",
                                       WS_CHILD | WS_VISIBLE | LVS_REPORT | LVS_SINGLESEL | LVS_NOSORTHEADER,
                                       D(4), D(64), D(292), D(300), g_rightHost, (HMENU)(INT_PTR)ID_STREAM_LIST, nullptr, nullptr);
        SendMessageW(g_streamList, WM_SETFONT, (WPARAM)UiFont(), TRUE);
        SendMessageW(g_streamList, LVM_SETEXTENDEDLISTVIEWSTYLE, 0,
                     LVS_EX_FULLROWSELECT | LVS_EX_DOUBLEBUFFER);
        {   // 行高（ImageList 撑高，Chrome 密度）
            HIMAGELIST il = ImageList_Create(1, D(24), ILC_COLOR32, 1, 1);
            SendMessageW(g_streamList, LVM_SETIMAGELIST, LVSIL_SMALL, (LPARAM)il);
        }
        LVCOLUMNW col;
        col.mask = LVCF_TEXT | LVCF_WIDTH;
        col.cx = D(64); col.pszText = (LPWSTR)L"平台";
        SendMessageW(g_streamList, LVM_INSERTCOLUMNW, 0, (LPARAM)&col);
        col.cx = D(224); col.pszText = (LPWSTR)L"标题";      // 宽度让给标题，链接改由悬浮提示看
        SendMessageW(g_streamList, LVM_INSERTCOLUMNW, 1, (LPARAM)&col);
        RefreshStreamList();   // 启动即填充（数据来自 loadRecentStream）
        // ---- 预警信息区（实时信息流下方）：AI研判勾选（右）+ 状态行（左） ----
        g_alertJudge = CW(L"BUTTON", L"", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                      186, 368, 104, 24, g_rightHost, (HMENU)(INT_PTR)ID_ALERT_JUDGE, nullptr, nullptr);
        SendMessageW(g_alertJudge, WM_SETFONT, (WPARAM)UiFont(), TRUE);
        EnableHover(g_alertJudge);
        g_alertCap = CW(L"BUTTON", L"⚠ 预警信息（右键条目移出）", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,

                                   4, 368, 292, 24, g_rightHost, (HMENU)(INT_PTR)ID_ALERT_CAP, nullptr, nullptr);
        SendMessageW(g_alertCap, WM_SETFONT, (WPARAM)UiFont(), TRUE);
    EnableHover(g_alertCap);
        // 右栏小节标签（靠右，纯静态文本；底色由 WM_CTLCOLORSTATIC 提供 = 面板底色）
        {
            HWND l1 = CW(L"BUTTON", L"实时信息", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                         158, 34, 138, 26, g_rightHost, (HMENU)(INT_PTR)ID_STREAM_LABEL, nullptr, nullptr);
            SendMessageW(l1, WM_SETFONT, (WPARAM)UiFont(), TRUE);
            HWND l2 = CW(L"BUTTON", L"预警信息", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                         200, 368, 96, 24, g_rightHost, (HMENU)(INT_PTR)ID_ALERT_LABEL, nullptr, nullptr);
            SendMessageW(l2, WM_SETFONT, (WPARAM)UiFont(), TRUE);
            EnableHover(l1);   // 小节标签可点击（预警信息 → 工作台栏目），加 hover 反馈
            EnableHover(l2);
        }
        g_alertList = CreateWindowExW(0, WC_LISTVIEWW, L"",
                                      WS_CHILD | WS_VISIBLE | LVS_REPORT | LVS_SINGLESEL | LVS_NOSORTHEADER,
                                      D(4), D(400), D(292), D(200), g_rightHost, (HMENU)(INT_PTR)ID_ALERT_LIST, nullptr, nullptr);
        SendMessageW(g_alertList, WM_SETFONT, (WPARAM)UiFont(), TRUE);
        SendMessageW(g_alertList, LVM_SETEXTENDEDLISTVIEWSTYLE, 0,
                     LVS_EX_FULLROWSELECT | LVS_EX_DOUBLEBUFFER);
        {
            HIMAGELIST il = ImageList_Create(1, D(24), ILC_COLOR32, 1, 1);
            SendMessageW(g_alertList, LVM_SETIMAGELIST, LVSIL_SMALL, (LPARAM)il);
        }
        col.mask = LVCF_TEXT | LVCF_WIDTH;
        col.cx = D(64); col.pszText = (LPWSTR)L"平台";
        SendMessageW(g_alertList, LVM_INSERTCOLUMNW, 0, (LPARAM)&col);
        col.cx = D(224); col.pszText = (LPWSTR)L"标题";
        SendMessageW(g_alertList, LVM_INSERTCOLUMNW, 1, (LPARAM)&col);

        // 支持把网页上链接拖到预警列表 → 作为一条预警入库（IDropTarget）
        RegisterDragDrop(g_alertList, new AlertDropTarget());

        AddTrayIcon(hwnd);
        InitPanel();
        RefreshTabBar();
        RefreshBookmarkBar();
        RefreshStreamList();
        RefreshAlertList();
        // 启动时补一次缺失的收藏图标（后台下载 → 局部刷新，不会循环闪烁）
        EnsureIconDir();
        for (auto& b : AppCore::inst().listBookmarks()) {
            std::wstring ip = g_iconDir + L"bm_" + std::to_wstring(b.id) + L".ico";
            if (GetFileAttributesW(ip.c_str()) == INVALID_FILE_ATTRIBUTES)
                FetchIconAsync(b.id, b.url);
        }
        SetTimer(hwnd, ID_TASK_TIMER, 10000, nullptr);  // 任务轮询
        SetConsoleMode(true);
        return 0;
    }
    case WM_PAINT: {
        // 主窗口自绘：右上角窗口控制按钮（最小化/最大化/关闭）
        PAINTSTRUCT pp;
        HDC dc = BeginPaint(hwnd, &pp);
        RECT rc;
        GetClientRect(hwnd, &rc);
        // 标签栏底色：覆盖窗口顶端整条（标签按钮为子窗口，会覆盖其上）→ 与 Chrome 一致
        {
            RECT barStrip = { 0, 0, rc.right, D(30) };
            HBRUSH bsBr = CreateSolidBrush(g_chromeBar);
            FillRect(dc, &barStrip, bsBr);
            DeleteObject(bsBr);
        }
        // 地址栏无边框圆角胶囊底（Edit 内缩绘制其上，同色 → 视觉即胶囊；不依赖窗口区域）
        {
            int px = D(112), py = D(32), pw = rc.right - D(206) - D(112), ph = D(26);   // 与 SetLayout 的 pillW 保持一致（右端让出 ★/译 两个图标）
            if (pw > D(80)) {
                HRGN pill = CreateRoundRectRgn(px, py, px + pw, py + ph, ph, ph);   // 椭圆=高 → 两端半圆
                HBRUSH pb = CreateSolidBrush(AddrPillColor());
                FillRgn(dc, pill, pb);
                DeleteObject(pb);
                DeleteObject(pill);
                // 空态占位提示（Chrome：搜索或输入网址）
                if (g_addrEdit && GetWindowTextLengthW(g_addrEdit) == 0) {
                    RECT tr = { px + D(14), py, px + pw - D(14), py + ph };
                    SetBkMode(dc, TRANSPARENT);
                    HFONT of2 = (HFONT)SelectObject(dc, GetFontAddr());
                    SetTextColor(dc, BlendCol(g_chromeTextOff, g_chromeActive, 25));
                    DrawTextW(dc, L"搜索或输入网址", -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX);
                    SelectObject(dc, of2);
                }
            }
        }
        // 窗口控制按钮（最小化/最大化/关闭）：本窗口自绘（无子按钮），坐标按 DPI 换算
        {
            const int bw = D(46), bh = D(30);
            int bx0 = rc.right - 3 * bw;   // 三个按钮总宽（设计 138px）
            for (int i = 0; i < 3; i++) {
                RECT br = { bx0 + i * bw, 0, bx0 + (i + 1) * bw, bh };
                if (pp.rcPaint.right <= br.left || pp.rcPaint.left >= br.right) continue;
                const bool hov = (g_winBtnHover == i);
                COLORREF btnBg = hov ? (i == 2 ? RGB(232, 17, 35) : BlendCol(g_chromeBar, g_chromeIcon, 14)) : g_chromeBar;
                HBRUSH bg = CreateSolidBrush(btnBg);
                FillRect(dc, &br, bg);
                DeleteObject(bg);
                COLORREF glyph = (hov && i == 2) ? RGB(255, 255, 255) : RGB(32, 33, 36);   // Chrome #202124
                int cx = (br.left + br.right) / 2, cy = (br.top + br.bottom) / 2;
                if (i == 0) {  // 最小化 —（细线，不加粗）
                    HPEN p = CreatePen(PS_SOLID, max(1, D(1)), glyph);
                    HPEN op = (HPEN)SelectObject(dc, p);
                    MoveToEx(dc, cx - D(5), cy, nullptr);
                    LineTo(dc, cx + D(5), cy);
                    SelectObject(dc, op);
                    DeleteObject(p);
                } else if (i == 1) {  // 最大化 □（最大化时画还原双框）
                    HPEN p = CreatePen(PS_SOLID, max(1, D(1)), glyph);
                    HPEN op = (HPEN)SelectObject(dc, p);
                    HBRUSH ob = (HBRUSH)SelectObject(dc, (HBRUSH)GetStockObject(NULL_BRUSH));
                    if (IsZoomed(hwnd)) {   // 还原：Chrome 是前后两个错位小方框
                        RECT mr2 = { cx - D(1), cy - D(5), cx + D(5), cy + D(1) };
                        Rectangle(dc, mr2.left, mr2.top, mr2.right, mr2.bottom);
                        RECT mr0 = { cx - D(5), cy - D(1), cx + D(1), cy + D(5) };
                        Rectangle(dc, mr0.left, mr0.top, mr0.right, mr0.bottom);
                    } else {
                        RECT mr = { cx - D(5), cy - D(5), cx + D(5), cy + D(5) };   // 约 11px 方框
                        Rectangle(dc, mr.left, mr.top, mr.right, mr.bottom);
                    }
                    SelectObject(dc, ob);
                    SelectObject(dc, op);
                    DeleteObject(p);
                } else {  // 关闭 ✕
                    DrawX(dc, cx, cy, 5, glyph);
                }
            }
        }
        // 收藏栏拖拽排序：插入指示线（深灰细线，仿 Chrome）
        if (g_dragActive) {
            POINT dp2 = { g_dragScreenX, 0 };
            ScreenToClient(hwnd, &dp2);
            if (dp2.x >= 0 && dp2.x < rc.right) {
                HPEN dp = CreatePen(PS_SOLID, 2, RGB(110, 114, 122));
                HPEN odp = (HPEN)SelectObject(dc, dp);
                MoveToEx(dc, dp2.x, D(80), nullptr);
                LineTo(dc, dp2.x, D(102));
                SelectObject(dc, odp);
                DeleteObject(dp);
            }
        }
        EndPaint(hwnd, &pp);
        return 0;
    }
    case WM_LBUTTONDOWN: {
        // 右上角窗口控制按钮命中（父窗口自绘，无子按钮）
        POINT pt = { (short)LOWORD(lp), (short)HIWORD(lp) };
        RECT rc;
        GetClientRect(hwnd, &rc);
        if (pt.y >= 0 && pt.y < D(30) && pt.x >= rc.right - D(138) && pt.x < rc.right) {
            int idx = (pt.x - (rc.right - D(138))) / D(46);
            if (idx == 0) ShowWindow(hwnd, SW_MINIMIZE);
            else if (idx == 1) {
                if (IsZoomed(hwnd)) ShowWindow(hwnd, SW_RESTORE);
                else ShowWindow(hwnd, SW_MAXIMIZE);
                SetTimer(hwnd, ID_REPAINT_TIMER, 200, nullptr);  // 状态变化后补一次整树重绘
            } else PostMessageW(hwnd, WM_CLOSE, 0, 0);
            return 0;
        }
        return DefWindowProcW(hwnd, msg, wp, lp);
    }
    case WM_DRAWITEM: {
        if (OwnedMenuDraw((LPDRAWITEMSTRUCT)lp)) return TRUE;   // 自绘菜单项（MF_OWNERDRAW）
        // Chrome 自绘：标签 / × / ＋ / 窗口按钮 / 扁平功能按钮
        DRAWITEMSTRUCT* ds = (DRAWITEMSTRUCT*)lp;
        if (ds && ChromeDrawItem(ds->CtlID, ds)) return TRUE;
        return DefWindowProcW(hwnd, msg, wp, lp);
    }
    case WM_CTLCOLOREDIT:
    case WM_CTLCOLORSTATIC: {
        // 地址栏/静态文本控件：跟随主题（暗色主题深底亮字）
        HDC cdc = (HDC)wp;
        COLORREF bg = g_themeEditBg;
        HWND who2 = (HWND)lp;
        if (who2 == g_addrEdit) bg = AddrPillColor();   // 地址栏：浅灰胶囊底（与父窗自绘同色）
        else if (who2 == g_rightHost || GetParent(who2) == g_rightHost) bg = g_chromeActive;  // 右栏面板内：与面板底色一致
        if (!g_editBrush || g_editBrushCol != bg) {
            if (g_editBrush) DeleteObject(g_editBrush);
            g_editBrush = CreateSolidBrush(bg);
            g_editBrushCol = bg;
        }
        SetBkColor(cdc, bg);
        SetTextColor(cdc, g_themeEditTxt);
        return (LRESULT)g_editBrush;
    }
    case WM_CTLCOLORBTN: {
        // OWNERDRAW 按钮背景：按所在区域返回对应背景刷（标签栏/工具栏），使按钮平时透明透出背景色
        HWND btn = (HWND)lp;
        int id = GetDlgCtrlID(btn);
        bool inTabBar = (id >= 2990 && id < 5000);  // 标签/关闭/＋/工作台标签在标签栏（0-36）
        HDC cdc = (HDC)wp;
        if (inTabBar) {
            if (!g_brushBar) g_brushBar = CreateSolidBrush(g_chromeBar);
            SetBkColor(cdc, g_chromeBar);
            return (LRESULT)g_brushBar;
        }
        if (id >= 6000 && id < 7000) {   // 右栏面板内按钮：底色 = 面板底色（g_chromeActive）
            SetBkColor(cdc, g_chromeActive);
            return (LRESULT)g_brushActive;
        }
        if (!g_brushActive) g_brushActive = CreateSolidBrush(g_chromeActive);
        SetBkColor(cdc, g_chromeActive);
        return (LRESULT)g_brushActive;
    }
    case WM_ERASEBKGND: {
        // 背景：内容区白 + 顶部标签栏条淡蓝（Chrome 顶部配色）
        HDC dc = (HDC)wp;
        RECT rc;
        GetClientRect(hwnd, &rc);
        // 内容区底色 = 激活标签色（工作台面板/网页 WebView 会覆盖其上）
        HBRUSH ba = CreateSolidBrush(g_chromeActive);
        FillRect(dc, &rc, ba);
        DeleteObject(ba);
        // 标签栏条 0-36：主题条色
        RECT tb = { 0, 0, rc.right, D(30) };
        HBRUSH b = CreateSolidBrush(g_chromeBar);
        FillRect(dc, &tb, b);
        DeleteObject(b);
        // 工具栏(+收藏栏)区：激活标签同色（视觉连通成一片）
        int midBottom = g_bmBarShown ? D(90) : D(60);
        RECT mid = { 0, D(30), rc.right, midBottom };
        HBRUSH bm = CreateSolidBrush(g_chromeActive);
        FillRect(dc, &mid, bm);
        DeleteObject(bm);
        // 与网页浏览区分隔线（1px，随主题）
        HBRUSH sep0 = CreateSolidBrush(g_themeSep);
        RECT sr = { 0, midBottom - D(1), rc.right, midBottom };
        FillRect(dc, &sr, sep0);
        DeleteObject(sep0);
        return 1;
    }
    case WM_NCHITTEST: {
        // 无边框窗口：边缘 resize + 顶部空白拖动
        POINT pt = { (short)LOWORD(lp), (short)HIWORD(lp) };
        ScreenToClient(hwnd, &pt);
        RECT rc;
        GetClientRect(hwnd, &rc);
        const int E = D(7);
        if (!IsZoomed(hwnd)) {
            bool l = pt.x < E, r2 = pt.x >= rc.right - E, t2 = pt.y < E, b2 = pt.y >= rc.bottom - E;
            if (t2 && l) return HTTOPLEFT;
            if (t2 && r2) return HTTOPRIGHT;
            if (b2 && l) return HTBOTTOMLEFT;
            if (b2 && r2) return HTBOTTOMRIGHT;
            if (l) return HTLEFT;
            if (r2) return HTRIGHT;
            if (t2) return HTTOP;
            if (b2) return HTBOTTOM;
        }
        // 子窗口（标签/＋/收藏/工具栏按钮/地址栏等）上：HTCLIENT，让系统路由点击到子窗口
        if (ChildWindowFromPoint(hwnd, pt) != hwnd) return HTCLIENT;
        // 顶部三栏（标签/工具栏/收藏栏）空白区：可拖动窗口
        if (pt.y >= 0 && pt.y < D(90) && pt.x < rc.right - D(152)) return HTCAPTION;
        return HTCLIENT;
    }
    case WM_NOTIFY: {
        // ListView：左键单击 → 有条目链接则新标签打开；右键 → 添加预警/移出预警
        NMHDR* hd = (NMHDR*)lp;
        if (hd && hd->code == NM_CLICK) {
            auto& Cc = AppCore::inst();
            if (hd->idFrom == ID_STREAM_LIST) {
                LVHITTESTINFO ht = {};
                POINT pt;
                GetCursorPos(&pt);
                ScreenToClient(g_streamList, &pt);
                ht.pt = pt;
                int row = (int)SendMessageW(g_streamList, LVM_HITTEST, 0, (LPARAM)&ht);
                if (row >= 0 && row < (int)Cc.streamBuf.size() && ht.flags & LVHT_ONITEM) {
                    const Post& p = Cc.streamBuf[row];
                    if (!p.url.empty() && (p.url.find("http://") == 0 || p.url.find("https://") == 0)) {
                        SetConsoleMode(false);
                        CreateTab(u8to16(p.url), p.platform, p.id);
                        Cc.activePlatform = p.platform;
                    }
                }
                return 0;
            }
            if (hd->idFrom == ID_ALERT_LIST) {
                LVHITTESTINFO ht = {};
                POINT pt;
                GetCursorPos(&pt);
                ScreenToClient(g_alertList, &pt);
                ht.pt = pt;
                int row = (int)SendMessageW(g_alertList, LVM_HITTEST, 0, (LPARAM)&ht);
                auto alerts = Cc.listAlerts();
                if (row >= 0 && row < (int)alerts.size() && ht.flags & LVHT_ONITEM) {
                    const Alert& al = alerts[row];
                    if (!al.url.empty() && (al.url.find("http://") == 0 || al.url.find("https://") == 0)) {
                        SetConsoleMode(false);
                        CreateTab(u8to16(al.url), al.platform);
                        Cc.activePlatform = al.platform;
                    }
                }
                return 0;
            }
        }
        if (hd && hd->code == NM_RCLICK) {
            if (hd->idFrom == ID_STREAM_LIST) {
                LVHITTESTINFO ht = {};
                POINT pt;
                GetCursorPos(&pt);
                ScreenToClient(g_streamList, &pt);
                ht.pt = pt;
                int row = (int)SendMessageW(g_streamList, LVM_HITTEST, 0, (LPARAM)&ht);
                auto& C = AppCore::inst();
                if (row >= 0 && row < (int)C.streamBuf.size()) {
                    HMENU m = CreatePopupMenu();
                    AppendOwned(m, 1, L"⚠ 添加预警");
                    const Post& sp = C.streamBuf[row];
                    if (sp.url.empty())
                        AppendOwned(m, 2, L"网址加入过滤（该条无链接）");
                    else
                        AppendOwned(m, 2, L"🔗 网址加入过滤");
                    std::wstring mi3 = L"标题加入过滤：" + u8to16(sp.title.substr(0, 18));
                    AppendMenuW(m, MF_STRING, 3, mi3.c_str());
                    AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
                    AppendOwned(m, 4, L"🗑 清空列表");
                    POINT mpt;
                    GetCursorPos(&mpt);
                    SetForegroundWindow(hwnd);
                    int r = TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD, mpt.x, mpt.y, 0, hwnd, nullptr);
                    DestroyMenu(m);
                    if (r == 1) StreamRowToAlert(row);
                    else if (r == 2) AddToFilterLib(sp.url);
                    else if (r == 3) AddToFilterLib(sp.title);
                    else if (r == 4) {
                        C.streamBuf.clear();
                        ResetContentWatchAllTabs();     // 同上：清空列表不阻断后续采集
                        RefreshStreamList();
                        SendPanel("posts", Json::makeArr());
                        PushState();
                        ToastMsg("实时信息流已清空");
                    }
                }
                return 0;
            }
            if (hd->idFrom == ID_ALERT_LIST) {
                LVHITTESTINFO ht = {};
                POINT pt;
                GetCursorPos(&pt);
                ScreenToClient(g_alertList, &pt);
                ht.pt = pt;
                int row = (int)SendMessageW(g_alertList, LVM_HITTEST, 0, (LPARAM)&ht);
                auto alerts = AppCore::inst().listAlerts();
                if (row >= 0 && row < (int)alerts.size()) {
                    HMENU m = CreatePopupMenu();
                    AppendOwned(m, 1, L"移出预警");
                    AppendOwned(m, 2, L"打开预警管理");
                    const Alert& sa = alerts[row];
                    if (sa.url.empty())
                        AppendOwned(m, 3, L"网址加入过滤（该条无链接）");
                    else
                        AppendOwned(m, 3, L"🔗 网址加入过滤");
                    std::wstring am4 = L"标题加入过滤：" + u8to16(sa.title.substr(0, 18));
                    AppendMenuW(m, MF_STRING, 4, am4.c_str());
                    POINT mpt;
                    GetCursorPos(&mpt);
                    SetForegroundWindow(hwnd);
                    int r = TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD, mpt.x, mpt.y, 0, hwnd, nullptr);
                    DestroyMenu(m);
                    if (r == 1) {
                        AppCore::inst().delAlert(sa.id);
                        PostMessageW(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);
                        PushState();
                    } else if (r == 2) {
                        SetConsoleMode(true);
                        if (g_panelWebview) g_panelWebview->ExecuteScript(L"switchPage('alerts')", nullptr);
                    } else if (r == 3) AddToFilterLib(sa.url);
                    else if (r == 4) AddToFilterLib(sa.title);
                }
                return 0;
            }
        }
        return DefWindowProcW(hwnd, msg, wp, lp);
    }
    case WM_APP_UAB:
        UpdateAddressBarForce();  // 导航命令后的地址栏强制刷新
        return 0;
    case WM_MEASUREITEM: {                     // 自绘菜单项：量尺寸（ownerdraw 菜单）
        if (OwnedMenuMeasure((LPMEASUREITEMSTRUCT)lp)) return TRUE;
        break;
    }
    case WM_APP_BM_MENU: {
        // 收藏栏右键菜单：打开/修改/复制/删除 + 新建文件夹/重命名（文件夹与网站菜单区分）
        int idx = (int)wp - ID_BM_BASE;
        auto all = AppCore::inst().listBookmarks();
        std::vector<Bookmark> bms;
        for (auto& b : all) if (b.parentId == 0) bms.push_back(b);
        if (idx < 0 || idx >= (int)bms.size()) return 0;
        const Bookmark& b = bms[idx];
        HMENU m = CreatePopupMenu();
        if (b.isFolder) {
            // Chrome 文件夹菜单：打开全部 → 重命名 → 剪切/复制/粘贴 → 删除 → 添加 → 管理器
            AppendOwned(m, 7, L"打开全部书签");
            AppendOwned(m, 8, L"在新窗口中打开全部书签");
            AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
            AppendOwned(m, 1, L"打开文件夹");
            AppendOwned(m, 5, L"重命名…");
            AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
            AppendOwned(m, 10, L"剪切");
            AppendOwned(m, 11, L"复制");
            AppendOwned(m, 12, L"粘贴");
            if (!g_bmClipId) EnableMenuItem(m, 12, MF_BYCOMMAND | MF_GRAYED);
            AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
            AppendOwned(m, 4, L"删除");
            AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
            AppendOwned(m, 21, L"添加书签");
            AppendOwned(m, 13, L"添加文件夹…");
            AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
            AppendOwned(m, 14, L"打开我的收藏");
        } else {
            AppendOwned(m, 1, L"打开");
            AppendOwned(m, 9, L"在新标签页中打开");
            AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
            AppendOwned(m, 2, L"修改…");
            AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
            AppendOwned(m, 10, L"剪切");
            AppendOwned(m, 11, L"复制");
            AppendOwned(m, 12, L"粘贴");
            if (!g_bmClipId) EnableMenuItem(m, 12, MF_BYCOMMAND | MF_GRAYED);
            AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
            AppendOwned(m, 4, L"删除");
            AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
            AppendOwned(m, 21, L"添加书签");
            AppendOwned(m, 13, L"添加文件夹…");
            AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
            AppendOwned(m, 14, L"打开我的收藏");
        }
        POINT pt;
        GetCursorPos(&pt);
        SetForegroundWindow(hwnd);        StyleMenu(m);

        int r = (int)TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, g_hwnd, nullptr);   // 原生菜单（保证可点）
        DestroyMenu(m);
        if (r == 1) {
            if (b.isFolder) {
                RECT ar = { pt.x, pt.y, pt.x + 1, pt.y + 1 };
                BmPanelShowFolder(ar, b.id);
            } else {
                CreateTab(u8to16(b.url), b.platform, b.id);
                AppCore::inst().activePlatform = b.platform;
                SetConsoleMode(false);
            }
        } else if (r == 2) {
            // 修改：弹出修改对话框，确认后更新（可同时移动到所选文件夹）
            BmDlgCtx rr = ShowBmDlg(hwnd, L"修改收藏", u8to16(b.name), u8to16(b.url), b.parentId);
            if (rr.ok) {
                std::wstring u = TrimWs(rr.url);
                std::wstring nm = TrimWs(rr.name);
                if (nm.empty()) nm = u;
                if (!u.empty() && u.find(L"://") == std::wstring::npos && u.find(L'.') != std::wstring::npos)
                    u = L"https://" + u;
                AppCore::inst().updateBookmark(b.id, u16to8(nm), u16to8(u), b.platform);
                if (rr.folderId != b.parentId) {  // 选择了不同文件夹 → 移过去
                    int ms = -1;
                    auto all2 = AppCore::inst().listBookmarks();
                    for (auto& x : all2) if (x.parentId == rr.folderId && x.sort > ms) ms = x.sort;
                    AppCore::inst().moveBookmark(b.id, ms + 1, rr.folderId);
                }
                RefreshBookmarkBar();
                PushState();
            }
        } else if (r == 9) {
            CreateTab(u8to16(b.url), b.platform, b.id, true);   // 新标签页打开（后台）
            SetConsoleMode(false);
        } else if (r == 10) {                                   // 剪切
            g_bmClipId = b.id;
            g_bmClipCut = true;
        } else if (r == 11) {                                   // 复制
            g_bmClipId = b.id;
            g_bmClipCut = false;
        } else if (r == 12) {                                   // 粘贴：复制一份到当前文件夹
            if (g_bmClipId) {
                int nid = AppCore::inst().copyBookmark(g_bmClipId);
                if (nid > 0) AppCore::inst().moveBookmark(g_bmClipId == 0 ? nid : nid, 0, b.isFolder ? b.id : b.parentId);
                if (g_bmClipCut) g_bmClipId = 0;
                RefreshBookmarkBar();
                PushState();
            }
        } else if (r == 14) {                                   // 打开我的收藏（工作台栏目）
            OpenPanelCollect();
        } else if (r == 21) {                                   // 添加书签：直接走当前页收藏对话框
            AddCurrentToBookmarks();
        } else if (r == 13) {                                   // 添加文件夹
            BmDlgCtx rf = ShowBmDlg(g_hwnd, L"添加文件夹", L"新建文件夹", L"", b.isFolder ? b.id : b.parentId);
            if (rf.ok) {
                std::wstring nm = TrimWs(rf.name);
                if (nm.empty()) nm = L"新建文件夹";
                AppCore::inst().addFolder(u16to8(nm), rf.folderId);
                RefreshBookmarkBar();
                PushState();
            }
        } else if (r == 3) {
            AppCore::inst().copyBookmark(b.id);
            RefreshBookmarkBar();
            PushState();
        } else if (r == 4) {
            std::wstring q = b.isFolder
                ? (L"确定删除文件夹「" + u8to16(b.name) + L"」及其全部子项吗？")
                : (L"确定删除收藏「" + u8to16(b.name) + L"」吗？");
            if (MessageBoxW(hwnd, q.c_str(), L"删除", MB_YESNO | MB_ICONQUESTION) == IDYES) {
                AppCore::inst().delBookmark(b.id);
                RefreshBookmarkBar();
                PushState();
            }
        } else if (r == 7) {          // 打开全部书签（新标签页）
            auto all3 = AppCore::inst().listBookmarks();
            for (auto& x : all3) if (x.parentId == b.id && !x.isFolder)
                CreateTab(u8to16(x.url), x.platform, x.id, true);
            SetConsoleMode(false);
        } else if (r == 5) {
            // 重命名文件夹（保持所在文件夹）
            BmDlgCtx rr = ShowBmDlg(hwnd, L"重命名文件夹", u8to16(b.name), L"", b.parentId);
            if (rr.ok) {
                std::wstring nm = TrimWs(rr.name);
                if (!nm.empty()) {
                    AppCore::inst().renameBookmark(b.id, u16to8(nm));
                    if (rr.folderId != b.parentId) {  // 也允许移动文件夹
                        int ms = -1;
                        auto all2 = AppCore::inst().listBookmarks();
                        for (auto& x : all2) if (x.parentId == rr.folderId && x.sort > ms) ms = x.sort;
                        AppCore::inst().moveBookmark(b.id, ms + 1, rr.folderId);
                    }
                    RefreshBookmarkBar();
                    PushState();
                }
            }
        } else if (r == 6) {
            // 新建文件夹（可选择父文件夹）
            BmDlgCtx rr = ShowBmDlg(hwnd, L"新建文件夹", L"", L"", 0);
            if (rr.ok) {
                std::wstring nm = TrimWs(rr.name);
                if (nm.empty()) nm = L"新建文件夹";
                AppCore::inst().addFolder(u16to8(nm), rr.folderId);
                RefreshBookmarkBar();
                PushState();
            }
        }
        return 0;
    }
    case WM_APP_BM_OPEN_NEW: {        // 收藏中键：新标签页打开（文件夹=打开全部）
        int ctrl = (int)wp;
        int idx = ctrl - ID_BM_BASE;
        auto all = AppCore::inst().listBookmarks();
        std::vector<Bookmark> bms;
        for (auto& b : all) if (b.parentId == 0) bms.push_back(b);
        if (idx >= 0 && idx < (int)bms.size()) {
            if (bms[idx].isFolder) {
                for (auto& x : all) if (x.parentId == bms[idx].id && !x.isFolder)
                    CreateTab(u8to16(x.url), x.platform, x.id, true);   // 后台标签
            } else {
                CreateTab(u8to16(bms[idx].url), bms[idx].platform, bms[idx].id);
            }
            SetConsoleMode(false);
        }
        return 0;
    }
    case WM_APP_BM_FOLDER_DROP: {     // 文件夹单击：自绘 Material 下拉（支持条目右键 + 拖动排序）
        int folderId = (int)wp;
        auto all = AppCore::inst().listBookmarks();
        bool found = false;
        for (auto& b : all) if (b.id == folderId) { found = true; break; }
        if (!found) return 0;
        // 锚点：该文件夹按钮的左下角
        // 锚点：该文件夹在「根级列表」中的下标 → 对应按钮左下角（原实现按全量列表取下标 → 取错按钮）
        POINT anchor = { 0, 0 };
        GetCursorPos(&anchor);
        std::vector<Bookmark> roots;
        for (auto& b : all) if (b.parentId == 0) roots.push_back(b);
        for (int i = 0; i < (int)roots.size(); i++) {
            if (roots[i].id != folderId) continue;
            if (HWND fb = GetDlgItem(g_hwnd, ID_BM_BASE + i)) {
                RECT fr; GetWindowRect(fb, &fr);
                anchor.x = fr.left;
                anchor.y = fr.bottom + D(2);
            }
            break;
        }
        BmPopShow(folderId, anchor);
        return 0;
    }
    case WM_APP_TAB_MENU: {          // 右键标签：重新加载 / 复制 / 关闭 / 关闭其他 / 关闭右侧
        int idx = (int)wp;
        if (idx < 0 || idx >= (int)g_tabs.size()) return 0;
        POINT pt; GetCursorPos(&pt);
        HMENU m = CreatePopupMenu();
        AppendOwned(m, 1, L"重新加载");
        AppendOwned(m, 2, L"复制标签页");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        AppendOwned(m, 3, L"关闭标签页");
        AppendOwned(m, 4, L"关闭其他标签页");
        AppendOwned(m, 5, L"关闭右侧标签页");        StyleMenu(m);

        int r = (int)TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, g_hwnd, nullptr);   // 原生菜单（保证可点）
        DestroyMenu(m);
        if (r == 1) { if (g_tabs[idx].webview) g_tabs[idx].webview->Reload(); }
        else if (r == 2) { CreateTab(g_tabs[idx].url, g_tabs[idx].platform, g_tabs[idx].bmId); SetConsoleMode(false); }
        else if (r == 3) { PostMessageW(g_hwnd, WM_APP_CLOSE_TAB, (WPARAM)g_tabs[idx].id, 0); }
        else if (r == 4) {
            std::vector<int> ids;
            for (size_t i = 0; i < g_tabs.size(); i++) if ((int)i != idx && !g_tabs[i].hidden) ids.push_back(g_tabs[i].id);
            for (int id : ids) PostMessageW(g_hwnd, WM_APP_CLOSE_TAB, (WPARAM)id, 0);
        } else if (r == 5) {
            std::vector<int> ids;
            for (size_t i = idx + 1; i < g_tabs.size(); i++) if (!g_tabs[i].hidden) ids.push_back(g_tabs[i].id);
            for (int id : ids) PostMessageW(g_hwnd, WM_APP_CLOSE_TAB, (WPARAM)id, 0);
        }
        return 0;
    }
    case WM_MOUSEWHEEL: {            // 光标在标签条上：滚轮切换上一个/下一个标签（Chrome 行为）
        POINT pt = { GET_X_LPARAM(lp), GET_Y_LPARAM(lp) };
        ScreenToClient(g_hwnd, &pt);
        if (pt.y < D(30) && g_tabs.size() > 1) {
            int dir = GET_WHEEL_DELTA_WPARAM(wp) > 0 ? -1 : 1;
            int n = (int)g_tabs.size();
            for (int step = 1; step <= n; step++) {
                int nx = ((g_activeTab + dir * step) % n + n) % n;
                if (!g_tabs[nx].hidden) { g_activeTab = nx; break; }
            }
            if (g_activeTab >= 0 && g_activeTab < n) {
                for (int i = 0; i < n; i++) if (g_tabs[i].controller) g_tabs[i].controller->put_IsVisible(i == g_activeTab ? TRUE : FALSE);
                SetConsoleMode(false); RefreshTabBar(); SetLayout(); UpdateAddressBar();
            }
            return 0;
        }
        break;
    }
    case WM_LBUTTONDBLCLK: {         // 标签条空白处双击：新建标签页（Chrome 行为）
        POINT pt = { GET_X_LPARAM(lp), GET_Y_LPARAM(lp) };
        if (pt.y < D(30)) { CreateTab(u8to16(platformHomeUrl(AppCore::inst().activePlatform))); SetConsoleMode(false); return 0; }
        break;
    }
    case WM_RBUTTONUP: {             // 收藏栏空白处右键 → Chrome 同款菜单
        POINT pt = { GET_X_LPARAM(lp), GET_Y_LPARAM(lp) };
        if (pt.y >= D(60) && pt.y < D(90)) {
            PostMessageW(hwnd, WM_APP_BM_EMPTY_MENU, 0, 0);
            return 0;
        }
        break;
    }
    case WM_APP_BM_EMPTY_MENU: {
        HMENU m = CreatePopupMenu();
        AppendOwned(m, 1, L"添加书签");
        AppendOwned(m, 2, L"添加文件夹…");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        AppendOwned(m, 3, L"打开书签管理器");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        AppendOwned(m, 4, L"显示书签栏", true, g_bmBarShown);
        POINT pt; GetCursorPos(&pt);        StyleMenu(m);

        int r = (int)TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, g_hwnd, nullptr);   // 原生菜单（保证可点）
        DestroyMenu(m);
        if (r == 1) AddCurrentToBookmarks();
        else if (r == 2) {
            BmDlgCtx rf = ShowBmDlg(hwnd, L"添加文件夹", L"新建文件夹", L"", 0);
            if (rf.ok) {
                std::wstring nm = TrimWs(rf.name);
                if (nm.empty()) nm = L"新建文件夹";
                AppCore::inst().addFolder(u16to8(nm), rf.folderId);
                RefreshBookmarkBar();
                PushState();
            }
        } else if (r == 3) ShowBmManager();
        else if (r == 4) {
            g_bmBarShown = !g_bmBarShown;
            IniSetLine("bm_bar", g_bmBarShown ? "1" : "0");
            RefreshBookmarkBar();
            SetLayout();
            InvalidateRect(hwnd, nullptr, TRUE);
        }
        return 0;
    }
    case WM_MOUSEMOVE: {             // 窗口控制按钮 hover 高亮（Chrome：关闭键红底白叉）
        int old = g_winBtnHover;
        RECT cr; GetClientRect(hwnd, &cr);
        int bw = D(46), bx0 = cr.right - 3 * bw;
        POINT mp = { GET_X_LPARAM(lp), GET_Y_LPARAM(lp) };
        g_winBtnHover = (mp.y >= 0 && mp.y < D(30) && mp.x >= bx0) ? (mp.x - bx0) / bw : -1;
        if (g_winBtnHover > 2) g_winBtnHover = -1;
        if (g_winBtnHover != old) {
            RECT inv = { bx0, 0, cr.right, D(30) };
            InvalidateRect(hwnd, &inv, FALSE);
            TRACKMOUSEEVENT tme = { sizeof(tme), TME_LEAVE, hwnd, 0 };
            TrackMouseEvent(&tme);
        }
        break;
    }
    case WM_MOUSELEAVE: {
        if (g_winBtnHover != -1) {
            RECT cr; GetClientRect(hwnd, &cr);
            g_winBtnHover = -1;
            RECT inv = { cr.right - D(138), 0, cr.right, D(30) };
            InvalidateRect(hwnd, &inv, FALSE);
        }
        break;
    }
    case WM_APP_CLOSE_TAB:
        // 按标签 id 定位关闭（延迟执行：按钮消息已处理完，安全销毁重建）
        for (size_t i = 0; i < g_tabs.size(); i++) {
            if (g_tabs[i].id == (int)wp) { CloseTab((int)i); break; }
        }
        return 0;
    case WM_APP_PANEL_READY:
        // 面板就绪：第一个"标签"即工作台（不自动建抖音标签），显示面板全屏
        RefreshTabBar();
        RefreshBookmarkBar();
        ApplyTheme(LoadThemeFromIni());  // 恢复上次主题（面板 JS 会以 localStorage 同步并覆盖）
        LoadAutoScrollFromIni();         // 自动刷屏参数（间隔/抖动/步长/时长）
        SetUnhandledExceptionFilter(MebCrashHandler);   // 崩溃转储（crash/*.dmp）
        LoadSyncFromIni();               // 预警同步 API（IP/端口/白黑名单）
        LoadBackupFromIni();             // 预警自动备份（只备份预警，不含实时信息）
        AlertBackupTick(true);           // 启动时按需备份一次
        SetTimer(g_hwnd, ID_ALERT_BACKUP_TIMER, 30 * 60 * 1000, nullptr);
        { std::string rs = SyncStart(); MobileDebug(("alertapi: start -> " + rs).c_str()); }
        LoadDefaultTabFromIni();         // 恢复默认新标签页设置
        LoadStreamEnabledFromIni();
    LoadTranslateFromIni();     // 恢复信息流获取开关
        LoadLlmCfgFromIni();
    MigrateLlmChannelFromIni();   // 旧单渠道 ini → 渠道表（幂等）
    ApplyDefaultLlmChannel();     // 默认渠道 → g_llm*（所有 AI 功能沿用）
    g_trEngine = IniGetLine("translate_engine").empty() ? "local" : IniGetLine("translate_engine");
    // 刚从备份恢复（.restored_once）：本次启动以 ini 为准，忽略面板 localStorage 的首次主题同步
    {
        std::wstring mk = AppDir() + L".restored_once";
        if (::GetFileAttributesW(mk.c_str()) != INVALID_FILE_ATTRIBUTES) {
            ::DeleteFileW(mk.c_str());
            g_ignorePanelThemeOnce = true;
        }
    }
    TpLlmLoadCfg();   // 大模型并发/限流参数（translate_llm_parallel / translate_llm_qps）             // 恢复大模型配置与 AI 过滤开关
        LoadAlertCfgFromIni();           // 恢复预警推送设置
        LoadSpoofFromIni();               // 恢复浏览器伪装预设
        LoadBrowseFromIni();             // 恢复采集入库开关（旧 ini 键 browse_store 兼容）
        SetConsoleMode(true);
        return 0;
    case WM_SIZE: {
        static bool s_lastZoom = false;
        static int s_lastW = 0, s_lastH = 0;
        bool zooming = IsZoomed(hwnd) != FALSE;
        SetLayout();
        // 最大化/还原切换时全窗口失效重绘：擦除旧位置按钮/控件残影
        if (zooming != s_lastZoom) {
            s_lastZoom = zooming;
            InvalidateRect(hwnd, nullptr, TRUE);
        }
        // 尺寸变化（缩放窗口）→ 防抖重建标签/收藏栏（等比收缩/贴边跟随窗口）
        RECT szr;
        GetClientRect(hwnd, &szr);
        if (abs(szr.right - s_lastW) > 24 || abs(szr.bottom - s_lastH) > 24) {
            s_lastW = szr.right;
            s_lastH = szr.bottom;
            SetTimer(hwnd, ID_LAYOUT_TIMER, 220, nullptr);
        }
        return 0;
    }
    case WM_GETMINMAXINFO: {
        // 最小窗口尺寸 + 最大化尺寸 = 工作区（不盖 Windows 任务栏）
        MINMAXINFO* mmi = (MINMAXINFO*)lp;
        mmi->ptMinTrackSize.x = D(940);
        mmi->ptMinTrackSize.y = D(600);
        HMONITOR mon = MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST);
        MONITORINFO mi = {};
        mi.cbSize = sizeof(mi);
        if (GetMonitorInfoW(mon, &mi)) {
            mmi->ptMaxPosition.x = mi.rcWork.left;
            mmi->ptMaxPosition.y = mi.rcWork.top;
            mmi->ptMaxSize.x = mi.rcWork.right - mi.rcWork.left;
            mmi->ptMaxSize.y = mi.rcWork.bottom - mi.rcWork.top;
        }
        return 0;
    }
    case WM_APP_STREAM_UPDATE:
        RefreshStreamList();
        return 0;
    case WM_APP_TEST_CMD:
        RunTestPanelCmd();
        return 0;
    case WM_APP_TRANS_AUTO:
        if (g_trOn) TransRunTab((int)wp, true);
        return 0;
    case WM_APP_PANEL_SEND: {
        auto* pk = (PanelPending*)lp;
        if (pk) { PanelSendJson(pk->type, pk->json); delete pk; }
        return 0;
    }
    case WM_APP_TRANS_MENU:
        TransShowMenu();
        return 0;
    case WM_APP_ICON_READY: {
        if (g_bmPanelHwnd && IsWindowVisible(g_bmPanelHwnd)) InvalidateRect(g_bmPanelHwnd, nullptr, FALSE);
        // favicon 下载完成：只加载该图标并局部重绘对应按钮（不重建整栏）
        g_iconFetching.erase((int)wp);
        RefreshBookmarkIcon((int)wp);
        return 0;
    }
    case WM_APP_LLM_DONE: {
        // 大模型异步请求完成
        int kind = (int)wp, rid = (int)lp;
        std::string out;
        bool ok = LlmTakeResult(kind, rid, out);
        if (kind == LLM_FILTER) AiFlushFiltered(rid, ok, out);
        if (kind == LLM_CONTENT) AiContentFilterDone(rid, ok, out);
        else if (kind == LLM_JUDGE) JudgeAlertDone(rid, ok, out);
        else if (kind == LLM_ANALYZE) AnalyzeDone(rid, ok, out);
        else if (kind == LLM_ALERTGATE) AiGateDone(rid, ok, out);
        else if (kind == LLM_BATCH) BatchJudgeDone(rid, ok, out);
        else if (kind == LLM_SUMMARY) SummaryDone(ok, out);
        else if (kind == LLM_TEST) {
            if (ok) ToastMsg("大模型连接正常：" + out.substr(0, 90));
            else ToastMsg("大模型连接失败：" + out.substr(0, 140));
        }
        return 0;
    }
    case WM_APP_RESTORE_CURSOR:
        // 拖放/其它 OLE 会话收尾：释放捕获并强制箭头（延迟执行，避免被 OLE 结束时覆盖）
        ReleaseCapture();
        SetCursor(LoadCursorW(nullptr, IDC_ARROW));
        return 0;
    case WM_APP_ALERT_UPDATE:
        RefreshAlertList();
        PushState();  // 预警变更实时同步工作台列表（右栏敏感命中 → 面板立即可见）
        return 0;
    case WM_APP_DELAY_EXTRACT:
        // 导航完成 2.2s 后提取（SPA 首屏渲染完成）
        SetTimer(hwnd, ID_DELAY_TIMER, 2200, nullptr);
        SetTimer(hwnd, ID_EXTRACT_TIMER, 6000, nullptr);  // 之后每 6s 周期提取（去重保护）
        g_delayTabId = (int)wp;
        return 0;
    case WM_TIMER:
        if (wp == ID_TRANS_WATCH_TIMER) { TransWatchTick(); return 0; }   // 翻译开关轮询
        if (wp == ID_TAB_SLEEP_TIMER) { TabSleepTick(); return 0; }
        if (wp == ID_AUTOSCROLL_TIMER) { AutoScrollTick(); return 0; }
        if (wp == ID_MDPLAY_TIMER) { MdPlayTick(); return 0; }
        if (wp == ID_PANEL_WD_TIMER) { PanelWatchdogTick(); return 0; }
        if (wp == ID_ALERT_BACKUP_TIMER) { AlertBackupTick(false); return 0; }
        if (wp == ID_INGEST_PUSH_TIMER) { PushIngestRates(); KillTimer(g_hwnd, ID_INGEST_PUSH_TIMER); return 0; }
        if (wp == ID_STREAM_DEFER_TIMER) {
            KillTimer(g_hwnd, ID_STREAM_DEFER_TIMER);
            RefreshStreamList();          // 补刷：把节流窗口内被丢掉的那次更新补上
            return 0;
        }
        if (wp == ID_ACCT_VERIFY_TIMER) {
            KillTimer(g_hwnd, ID_ACCT_VERIFY_TIMER);
            int idx = TabIndexById(g_acctVerifyTabId);
            g_acctVerifyTabId = 0;
            if (idx >= 0) CloseTab(idx);
            AccountVerifyNext();
            return 0;
        }
        if (wp == ID_ACCT_RECHECK_TIMER) {
            KillTimer(g_hwnd, ID_ACCT_RECHECK_TIMER);
            int tid = g_acctRecheckTab; g_acctRecheckTab = 0;
            for (auto& t : g_tabs) {
                if (t.id == tid && t.webview) {
                    DetectLogin(t.webview.Get(), t.platform, u16to8(t.url));
                    break;
                }
            }
            return 0;
        }
        if (wp == ID_TIP_TIMER) {
            // 悬停提示：浏览模式轮询（顶部按钮提示 + 右栏展开时的 ListView 行提示）
            if (!g_consoleMode) TipPoll();
            AiGateWatchdog();  // AI 预警门卫看门狗（45s 无回强制落库）
            BatchJudgeWatchdog();  // AI 批量研判看门狗（60s 无回强制收尾）
            FlushAlertNotify();        // 预警推送聚合发出（托盘气泡 + 提示音）
            if (!g_gateStatus.empty() && GetTickCount() - g_gateStatusStamp > 10000) {
                g_gateStatus.clear();
                UpdateGateStatus("", 0);
                if (g_alertCap) InvalidateRect(g_alertCap, nullptr, TRUE);
            }
            return 0;
        }
        if (wp == ID_ACC_TIMER) { KillTimer(hwnd, ID_ACC_TIMER); SyncAccountStates(); return 0; }
        if (wp == ID_TASK_INJECT_TIMER) TaskInjectStep();
        if (wp == ID_TASK_START_TIMER) StartTaskBrowse();
        if (wp == ID_TASK_SCROLL_TIMER) { TaskScrollTick(); return 0; }
        if (wp == ID_EXTRACT_TIMER) {
            // 周期自动提取：不依赖滚动事件（抖音等 SPA 重载会使滚动监听失效）
            if (!g_streamEnabled || g_consoleMode || g_tabs.empty()) { KillTimer(hwnd, ID_EXTRACT_TIMER); return 0; }
            for (auto& tt : g_tabs) {
                if (tt.id == g_delayTabId && tt.webview) { g_extractPlatform = tt.platform; break; }
            }
            BrowserTab* at = ActiveTab();
            if (at && at->webview) {
                g_extractPlatform = at->platform;
                g_extractCb = OnExtractResult;
                ExtractFromPage(at->webview.Get());
            }
        }
        if (wp == ID_LAYOUT_TIMER) {
            // 缩放停止后重建标签/收藏栏（等比收缩跟随窗口宽度）
            KillTimer(hwnd, ID_LAYOUT_TIMER);
            RefreshTabBar();
            RefreshBookmarkBar();
            SetLayout();
        }
        if (wp == ID_HOVER_ANIM_TIMER) { HoverAnimTick(); return 0; }
        if (wp == ID_DELAY_TIMER) {
            KillTimer(hwnd, ID_DELAY_TIMER);
            if (!g_streamEnabled) return 0;  // 获取关闭：跳过延迟提取
            for (auto& tt : g_tabs) {
                if (tt.id == g_delayTabId && tt.webview) {
                    g_extractPlatform = tt.platform;
                    g_extractCb = OnExtractResult;
                    ExtractFromPage(tt.webview.Get());
                    break;
                }
            }
        }
        if (wp == ID_LOAD_TIMER) {
            // 标签加载动画：旋转角度 + 重绘加载中的标签
            g_loadAngle = (g_loadAngle + 24) % 360;
            bool any = false;
            for (int i = 0; i < (int)g_tabs.size(); i++) {
                if (g_tabs[i].loading) {
                    any = true;
                    HWND hb = GetDlgItem(g_hwnd, 3000 + i);
                    if (hb) InvalidateRect(hb, nullptr, TRUE);
                }
            }
            if (!any) KillTimer(hwnd, ID_LOAD_TIMER);
        }
        if (wp == ID_REPAINT_TIMER) {
            KillTimer(hwnd, ID_REPAINT_TIMER);
            // 布局稳定后后台线程整树重绘（同线程/单按钮重绘均无效——最大化时序缺陷，整树最可靠）
            std::thread([]() {
                Sleep(100);
                if (g_hwnd) RedrawWindow(g_hwnd, nullptr, nullptr,
                                         RDW_INVALIDATE | RDW_UPDATENOW | RDW_ALLCHILDREN);
            }).detach();
        }
        if (wp == WM_DPICHANGED) {
            // 跨显示器 / 缩放变化：更新 DPI、重建原生字体、刷新 WebView 光栅化并按新比例重排
            int ndpi = HIWORD(wp);
            if (ndpi >= 96 && ndpi != g_dpi) {
                g_dpi = ndpi;
                if (g_uiFont) { DeleteObject(g_uiFont); g_uiFont = nullptr; }
                EnumChildWindows(g_hwnd, [](HWND c, LPARAM) -> BOOL {
                    SendMessageW(c, WM_SETFONT, (WPARAM)UiFont(), TRUE);
                    return TRUE;
                }, 0);
                ApplyRasterScale(g_panelController.Get());
                for (auto& t : g_tabs) ApplyRasterScale(t.controller.Get());
                SetLayout();
                RedrawWindow(g_hwnd, nullptr, nullptr, RDW_INVALIDATE | RDW_ALLCHILDREN);
            }
            return 0;
        }
        if (wp == ID_DLCHK_TIMER) {
            KillTimer(hwnd, ID_DLCHK_TIMER);
            ICoreWebView2* wv = nullptr;
            if (BrowserTab* t = ActiveTab(); t && t->webview) wv = t->webview.Get();
            else if (g_panelWebview) wv = g_panelWebview.Get();
            if (wv) {
                ComPtr<ICoreWebView2_9> w9;
                if (SUCCEEDED(wv->QueryInterface(IID_PPV_ARGS(&w9))) && w9) {
                    BOOL op = FALSE;
                    w9->get_IsDefaultDownloadDialogOpen(&op);
                    (void)op;   // 复核结果仅用于开发验证，不再写入调试日志
                }
            }
            return 0;
        }
        if (wp == ID_TASK_TIMER) {
            AppCore::inst().taskTick();
            if (AppCore::inst().dueTaskId) {
                // 到期任务：按任务自身的平台/模式/关键词执行（搜索 → 下滑采集入库）
                int dueId = AppCore::inst().dueTaskId;
                AppCore::inst().dueTaskId = 0;
                if (!g_taskBusy) StartTask(dueId);
            }
        }
        return 0;
    case WM_TRAYICON:
        if (LOWORD(lp) == WM_RBUTTONUP) ShowTrayMenu(hwnd);
        else if (LOWORD(lp) == WM_LBUTTONDBLCLK) { ShowWindow(hwnd, SW_SHOW); SetForegroundWindow(hwnd); }
        return 0;
    case WM_KEYDOWN:
        // Ctrl+L：聚焦地址栏并全选（主窗聚焦时的键盘路径；无焦点时由全局热键兜底）
        if (wp == 'L' && (GetKeyState(VK_CONTROL) & 0x8000)) {
            if (g_addrEdit) {
                SetFocus(g_addrEdit);
                SendMessageW(g_addrEdit, EM_SETSEL, 0, -1);
            }
            return 0;
        }
        break;
    case WM_COMMAND: {
        int id = LOWORD(wp);
        auto act = [&](auto fn) { if (BrowserTab* t = ActiveTab(); t && t->webview) fn(t->webview.Get()); };
        if (id == ID_TRAY_OPEN) { ShowWindow(hwnd, SW_SHOW); SetForegroundWindow(hwnd); return 0; }
        if (id == ID_WIN_MIN) { ShowWindow(hwnd, SW_MINIMIZE); return 0; }
        if (id == ID_WIN_MAX) {
            if (IsZoomed(hwnd)) ShowWindow(hwnd, SW_RESTORE);
            else ShowWindow(hwnd, SW_MAXIMIZE);
            // 最大化/还原后延迟重绘窗口按钮（避开首次布局/WebView2 初始化竞态）
            SetTimer(hwnd, ID_REPAINT_TIMER, 400, nullptr);
            return 0;
        }
        if (id == ID_WIN_CLOSE) { PostMessageW(hwnd, WM_CLOSE, 0, 0); return 0; }  // 隐藏到托盘
        if (id == ID_TRAY_NEWTAB || id == ID_TAB_NEW) {
            // 新标签：默认打开系统设置中指定的默认标签页（未设置 → about:blank 空白页）
            CreateTab(g_defaultTabUrl.empty() ? L"about:blank" : u8to16(g_defaultTabUrl), "");
            SetConsoleMode(false);
            return 0;
        }
        if (id == ID_TRAY_HOME || id == ID_BTN_WORKBENCH) {
            // 打开工作台（收藏栏最左功能图标 / 托盘）—— 重新显示工作台标签
            g_workbenchTab = true;
            SetConsoleMode(true);
            if (g_panelWebview) g_panelWebview->ExecuteScript(L"switchPage('work')", nullptr);
            RefreshTabBar();
            return 0;
        }
        if (id == ID_TRAY_REFRESH) { act([](ICoreWebView2* w) { w->Reload(); }); return 0; }
        if (id == ID_TRAY_DEVTOOLS) {
            // 打开面板 WebView2 开发者工具（排查面板 JS）
            if (g_panelWebview) g_panelWebview->OpenDevToolsWindow();
            else act([](ICoreWebView2* w) { w->OpenDevToolsWindow(); });
            return 0;
        }
        if (id == ID_TRAY_EXIT) { DestroyWindow(hwnd); return 0; }
        if (id == ID_BTN_BACK) { act([](ICoreWebView2* w) { w->GoBack(); }); PostMessage(g_hwnd, WM_APP_UAB, 0, 0); return 0; }
        if (id == ID_BTN_FWD) { act([](ICoreWebView2* w) { w->GoForward(); }); PostMessage(g_hwnd, WM_APP_UAB, 0, 0); return 0; }
        if (id == ID_BTN_REFRESH) { act([](ICoreWebView2* w) { w->Reload(); }); PostMessage(g_hwnd, WM_APP_UAB, 0, 0); return 0; }
        if (id == ID_BTN_STOP) { act([](ICoreWebView2* w) { w->Stop(); }); return 0; }
        if (id == ID_BTN_STREAM_CLEAR) {
            // 「开始刷屏 / 停止刷屏」（原「清空列表」移到右栏右键菜单，仍在）
            if (g_asRun) AutoScrollStop("button");
            else AutoScrollStart();
            return 0;
        }
        if (id == ID_ALERT_LABEL || id == ID_STREAM_LABEL) {
            // 点击右栏小节标签 → 工作台切到对应栏目（「预警信息」/「实时信息」）
            const wchar_t* page = (id == ID_ALERT_LABEL) ? L"alerts" : L"stream";
            g_workbenchTab = true;
            SetConsoleMode(true);
            if (g_panelWebview) {
                std::wstring js = L"switchPage('" + std::wstring(page) + L"')";
                g_panelWebview->ExecuteScript(js.c_str(), nullptr);
            }
            RefreshTabBar();
            ToastMsg(id == ID_ALERT_LABEL ? "已打开工作台 · 预警信息" : "已打开工作台 · 实时信息");
            return 0;
        }
        if (id == ID_BTN_TRANS) { TransSetOn(!g_trOn); return 0; }   // 一键网页翻译开关（亮/暗）
        if (id == ID_BTN_ADDBM) { AddCurrentToBookmarks(); return 0; }  // 地址栏 ⭐ 收藏当前页
        if (id == ID_BTN_REC) {
            RbCopySensWord();          // 1) 先放敏感词到剪贴板
            RbLaunchHelper();          // 2) 再打开智能操作助手
            return 0;
        }                 // 录制/播放功能框
        if (id == ID_BTN_GO) {
            HWND atgo = AddrTarget();
            wchar_t buf[2048] = {};
            GetWindowTextW(atgo, buf, 2048);
            std::wstring u = TrimWs(buf);
            {
                BrowserTab* dbgAt = ActiveTab();
                std::string ua; for (wchar_t c : u) ua.push_back((char)(c & 0x7F));
                MobileDebug(("addr-diag: GO text=[" + ua + "] tab=" +
                             (dbgAt ? "1" : "0") + " webview=" +
                             ((dbgAt && dbgAt->webview) ? "1" : "0") +
                             " console=" + (g_consoleMode ? "1" : "0")).c_str());
            }
            if (u.empty()) return 0;
            if (u.find(L"://") == std::wstring::npos && u.find(L'.') != std::wstring::npos) u = L"https://" + u;
            else if (u.find(L"://") == std::wstring::npos) u = L"https://www.baidu.com/s?wd=" + u;
            BrowserTab* at = ActiveTab();
            if (at && at->webview) {
                // 已有浏览标签：直接导航；若当前显示工作台则切回浏览模式（否则看不到结果）
                at->url = u;
                at->platform = "";
                at->webview->Navigate(u.c_str());
                if (g_consoleMode) SetConsoleMode(false);
            } else {
                // 仅"工作台"标签（如刚启动）：新开标签并导航到该网址
                CreateTab(u, "");
                AppCore::inst().activePlatform = "";
                SetConsoleMode(false);
            }
            // 地址栏保持用户输入（导航完成/离开焦点时自动刷新为实际 URL）
            return 0;
        }
        // 收藏栏：收藏项（5000+i）→ 打开收藏网站
        if (id >= ID_BM_BASE && id < ID_BM_MANAGE) {
            int idx = id - ID_BM_BASE;
            auto all = AppCore::inst().listBookmarks();
            std::vector<Bookmark> bms;
            for (auto& b : all) if (b.parentId == 0) bms.push_back(b);
            if (idx >= 0 && idx < (int)bms.size()) {
                if (bms[idx].isFolder) {
                    RECT br;
                    HWND bb = GetDlgItem(g_hwnd, id);
                    if (bb) GetWindowRect(bb, &br);
                    else { POINT cp; GetCursorPos(&cp); br = { cp.x, cp.y, cp.x + 1, cp.y + 1 }; }
                    BmPanelShowFolder(br, bms[idx].id);  // 文件夹：圆角面板显示子项
                }
                else {
                    EnsureIconForOpen(bms[idx].id, bms[idx].url);  // 无 favicon → 后台补下载
                    CreateTab(u8to16(bms[idx].url), bms[idx].platform, bms[idx].id);
                    AppCore::inst().activePlatform = bms[idx].platform;
                    SetConsoleMode(false);
                }
            }
            return 0;
        }
        if (id == ID_BM_MORE) {
            RECT mr;
            HWND mo = GetDlgItem(g_hwnd, id);
            if (mo) GetWindowRect(mo, &mr);
            else { POINT cp; GetCursorPos(&cp); mr = { cp.x, cp.y, cp.x + 1, cp.y + 1 }; }
            BmPanelShowOverflow(mr);  // 收藏栏">>"：圆角面板列出放不下的收藏
            return 0;
        }
        if (id == ID_BM_STREAM_EN) {
            // 「启用」复选框：信息流信息获取总开关（立即停掉周期提取定时器）
            g_streamEnabled = !g_streamEnabled;
            IniSetLine("stream_enabled", g_streamEnabled ? "1" : "0");
            if (!g_streamEnabled) KillTimer(hwnd, ID_EXTRACT_TIMER);
            HWND enB = GetDlgItem(hwnd, id);
            if (enB) InvalidateRect(enB, nullptr, TRUE);
            return 0;
        }
        if (id == ID_STREAM_AIFILTER) {
            // 「AI过滤」：勾选后采集内容经大模型剔除广告等无效信息再入流
            g_aiFilter = !g_aiFilter;
            IniSetLine("stream_aifilter", g_aiFilter ? "1" : "0");
            HWND aifB = GetDlgItem(hwnd, id);
            if (aifB) InvalidateRect(aifB, nullptr, TRUE);
            ToastMsg(g_aiFilter ? "AI 过滤已开启：采集内容先剔除广告等无效信息再入流"
                                : "AI 过滤已关闭：采集内容直接入流");
            return 0;
        }
        if (id == ID_ALERT_JUDGE) {
            // 「AI研判」：勾选后敏感命中/手工拖入的预警先经大模型研判（情感/等级/备注）再入库
            g_aiJudge = !g_aiJudge;
            IniSetLine("ai_judge", g_aiJudge ? "1" : "0");
            if (g_alertJudge) InvalidateRect(g_alertJudge, nullptr, TRUE);
            ToastMsg(g_aiJudge ? "AI 研判已开启：敏感命中/手工拖入的预警先研判再入库"
                               : "AI 研判已关闭：预警直接入库");
            return 0;
        }
        if (id == ID_BM_MANAGE) {
            // 信息流管理：展开/收缩右侧信息流面板（收藏栏最右按钮，始终靠右）
            g_rightShown = !g_rightShown;
            SetLayout();
            return 0;
        }
        if (id == ID_BTN_DOWNLOAD) {
            // 打开 WebView2 默认下载界面（Edge 内置下载浮层，ICoreWebView2_9）
            ICoreWebView2* wv = nullptr;
            if (BrowserTab* t = ActiveTab(); t && t->webview) wv = t->webview.Get();
            else if (g_panelWebview) wv = g_panelWebview.Get();
            if (!wv) { ToastMsg("请先打开一个网页标签，再查看下载"); return 0; }
            ComPtr<ICoreWebView2_9> w9;
            HRESULT hr = wv->QueryInterface(IID_PPV_ARGS(&w9));
            if (SUCCEEDED(hr) && w9) {
                HRESULT hr2 = w9->OpenDefaultDownloadDialog();
                BOOL open = FALSE;
                w9->get_IsDefaultDownloadDialogOpen(&open);
                (void)open;
                SetTimer(hwnd, ID_DLCHK_TIMER, 1500, nullptr);   // 1.5s 后复核是否真的打开
            } else {
                ToastMsg("当前 WebView2 运行时不支持下载面板，请更新 Edge WebView2 Runtime");
                MobileDebug("dl: QueryInterface(ICoreWebView2_9) failed");
            }
            return 0;
        }
        if (id == ID_BTN_CAPTURE) {
            // 网页截图：当前标签页 → PNG
            CapturePage();
            return 0;
        }
        if (id == ID_BTN_SAVEPAGE) {
            // 保存网页：当前标签页 → MHTML
            SavePage();
            return 0;
        }
        // 信息流标签（右栏内标题）：不再响应展开/收缩（由收藏栏"信息流管理"按钮控制）
        // "工作台"标签 → 切到工作台（面板）模式；不 switchPage，保持面板当前页不重载
        if (id == ID_TAB_WORKBENCH) {
            SetConsoleMode(true);
            RefreshTabBar();
            return 0;
        }
        // 工作台标签 ✕ → 关闭工作台标签（同关闭浏览器标签）
        if (id == ID_TAB_WB_CLOSE) {
            g_workbenchTab = false;
            if (g_tabs.empty()) CreateTab(L"about:blank", "");  // 无标签时新建空白页，避免空态
            SetConsoleMode(false);
            UpdateAddressBar();
            RefreshTabBar();
            return 0;
        }
        // 标签切换（3000+i）→ 浏览模式
        if (id >= 3000 && id < 4000) {
            int idx = id - 3000;
            if (idx < (int)g_tabs.size() && idx != g_activeTab) {
                if (BrowserTab* old = ActiveTab(); old && old->controller) old->controller->put_IsVisible(FALSE);
                g_activeTab = idx;
                if (g_tabs[idx].controller) { g_tabs[idx].controller->put_IsVisible(TRUE); SetLayout(); }
                UpdateAddressBar();
                RefreshTabBar();
                ApplyTabMemoryLevels();  // 前台 Normal / 后台 Low 内存降级
            }
            SetConsoleMode(false);
            return 0;
        }
        if (id >= 4000 && id < 4100) {
            // 延迟关闭：携带标签 id（非索引，避免连续关闭时 erase 后索引失效）
            int idx = id - 4000;
            if (idx >= 0 && idx < (int)g_tabs.size())
                PostMessage(g_hwnd, WM_APP_CLOSE_TAB, g_tabs[idx].id, 0);
            return 0;
        }
        return 0;
    }
    case WM_CLOSE:
        ShowWindow(hwnd, SW_HIDE);
        return 0;
    case WM_DESTROY:
        SyncStop();                       // 关掉预警同步 API 监听线程
        UnregisterHotKey(hwnd, kHotkeyAddBm);
        UnregisterHotKey(hwnd, kHotkeyFocusAddr);
        KillTimer(hwnd, ID_TIP_TIMER);
        KillTimer(hwnd, ID_HOVER_ANIM_TIMER);
        g_hoverAnim.clear();
        if (g_tipWin) { DestroyWindow(g_tipWin); g_tipWin = nullptr; }
        NOTIFYICONDATAW nid = {};
        nid.cbSize = sizeof(nid);
        nid.hWnd = hwnd;
        nid.uID = 1;
        Shell_NotifyIconW(NIM_DELETE, &nid);
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(hwnd, msg, wp, lp);
}

// ---------------- 入口 ----------------
int WINAPI wWinMain(HINSTANCE hInst, HINSTANCE, PWSTR, int nCmdShow) {
    HANDLE mutex = CreateMutexW(nullptr, TRUE, kMutexName);
    if (!mutex || GetLastError() == ERROR_ALREADY_EXISTS) {
        HWND existing = FindWindowW(L"MediaEyeBrowserClass", kAppTitle);
        if (existing) { ShowWindow(existing, SW_SHOW); SetForegroundWindow(existing); }
        return 0;
    }
    wchar_t exe[MAX_PATH] = {};
    GetModuleFileNameW(nullptr, exe, MAX_PATH);
    std::wstring dir(exe);
    size_t sl = dir.find_last_of(L"\\/");
    dir = (sl != std::wstring::npos) ? dir.substr(0, sl + 1) : L"";
    wcscpy_s(g_userData, (dir + L"webview2-data").c_str());

    // ListView 等公共控件初始化（必须，否则 ListView 创建失败）
    INITCOMMONCONTROLSEX icc = {};
    icc.dwSize = sizeof(icc);
    icc.dwICC = ICC_LISTVIEW_CLASSES | ICC_BAR_CLASSES | ICC_STANDARD_CLASSES;
    InitCommonControlsEx(&icc);

    // 初始化核心（SQLite 存于应用目录）
    if (!AppCore::inst().init(u16to8(dir + L"mediaeye.db"))) {
        MessageBoxW(nullptr, L"数据库初始化失败", kAppTitle, MB_ICONERROR);
        return 1;
    }
    AppCore::inst().loadRecentStream(200);   // 重启后右栏「实时信息」立即有内容（不用等新采集）

    // 规则表达式自检入口（无界面，供自动化验证）：
    //   MediaEyeBrowser.exe --kw-test  →  读 _dev\kw_test_in.txt（每行一条待测文本，UTF-8）
    //                                  写 _dev\kw_test_out.txt（每条一行：HIT/MISS + 命中规则）
    {
        int argc2 = 0;
        LPWSTR* argv2 = CommandLineToArgvW(GetCommandLineW(), &argc2);
        bool wantKwTest = false;
        for (int i = 1; i < argc2; i++) if (wcscmp(argv2[i], L"--kw-test") == 0) wantKwTest = true;
        if (argv2) LocalFree(argv2);
        if (wantKwTest) {
            std::string inPath = u16to8(dir + L"_dev\\kw_test_in.txt");
            std::string outPath = u16to8(dir + L"_dev\\kw_test_out.txt");
            FILE* fin = nullptr; fopen_s(&fin, inPath.c_str(), "rb");
            FILE* fout = nullptr; fopen_s(&fout, outPath.c_str(), "wb");
            if (fin && fout) {
                std::string all; char buf[8192]; size_t got = 0;
                while ((got = fread(buf, 1, sizeof(buf), fin)) > 0) all.append(buf, got);
                fclose(fin);
                auto kws = AppCore::inst().listKeywords();
                size_t ls = 0;
                while (ls <= all.size()) {
                    size_t le = all.find('\n', ls);
                    std::string line = all.substr(ls, le == std::string::npos ? std::string::npos : le - ls);
                    if (!line.empty() && line.back() == '\r') line.pop_back();
                    if (!line.empty()) {
                        std::string best; int bestSev = 0;
                        for (auto& k : kws) {
                            if (k.type != "sensitive" || !k.enabled || !k.platform.empty()) continue;
                            if (!KwRuleMatch(k.word, line)) continue;
                            if (k.sev > bestSev) { bestSev = k.sev; best = k.word; }
                        }
                        std::string out = (best.empty()
                            ? std::string("MISS")
                            : ("HIT sev=" + std::to_string(bestSev) + " rule=[" + best + "]")) + "  << " + line + "\n";
                        fwrite(out.data(), 1, out.size(), fout);
                    }
                    if (le == std::string::npos) break;
                    ls = le + 1;
                }
            } else { if (fin) fclose(fin); }
            if (fout) fclose(fout);
            return 0;
        }
    }

    // 首次启动预置涉军敏感词库（ini 标记 kw_preset_v2；用户删掉的词条不会被反复塞回来）
    {
        std::string all;
        FILE* f = nullptr; fopen_s(&f, u16to8(IniPath()).c_str(), "rb");
        if (f) {
            char b[4096]; size_t n = 0;
            while ((n = fread(b, 1, sizeof(b), f)) > 0) all.append(b, n);
            fclose(f);
        }
        if (ReadIniInt(all, "kw_preset_v2", 0) < 1) {
            int seeded = AppCore::inst().seedMilitaryKeywords();
            IniSetLine("kw_preset_v2", "1");
            MobileDebug(("kw-seed: preset inserted=" + std::to_string(seeded)).c_str());
        }
    }

    CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);
    OleInitialize(nullptr);  // OLE 拖放（网页链接 → 预警列表 DropTarget）所需
    Gdiplus::GdiplusStartupInput gsi;
    Gdiplus::GdiplusStartup(&g_gdiplusToken, &gsi, nullptr);
    WNDCLASSEXW wc = {};
    wc.cbSize = sizeof(wc);
    wc.lpfnWndProc = WndProc;
    wc.hInstance = hInst;
    wc.hIcon = LoadIcon(hInst, MAKEINTRESOURCE(1));
    wc.hCursor = LoadCursor(nullptr, IDC_ARROW);
    wc.lpszClassName = L"MediaEyeBrowserClass";
    RegisterClassExW(&wc);

    g_dpi = GetDpiForSystem();          // 感知进程：系统/主监视器 DPI（240 = 250%）
    if (g_dpi < 96) g_dpi = 96;

    g_hwnd = CreateWindowExW(WS_EX_APPWINDOW, L"MediaEyeBrowserClass", kAppTitle,
                             WS_POPUP | WS_MINIMIZEBOX | WS_MAXIMIZEBOX | WS_CLIPCHILDREN | WS_CLIPSIBLINGS,
                             CW_USEDEFAULT, CW_USEDEFAULT, D(1440), D(920),
                             nullptr, nullptr, hInst, nullptr);
    if (!g_hwnd) return 1;
    (void)nCmdShow;
    ShowWindow(g_hwnd, SW_MAXIMIZE);   // 启动即最大化（产品要求）
    UpdateWindow(g_hwnd);

    MSG msg;
    while (GetMessageW(&msg, nullptr, 0, 0)) {
        // 地址栏键盘：在消息循环层拦截（不依赖子类化，Chrome 行为：Enter 打开 / Esc 还原 / Alt+Enter 新标签）
        if (msg.message == WM_KEYDOWN && (msg.wParam == VK_RETURN || msg.wParam == VK_ESCAPE)) {
            MobileDebug(("addr-diag: key hwnd=" + std::to_string((long long)(intptr_t)msg.hwnd) +
                         " addrEdit=" + std::to_string((long long)(intptr_t)g_addrEdit) +
                         " focus=" + std::to_string((long long)(intptr_t)GetFocus())).c_str());
        }
        HWND at_ = nullptr;
        if (msg.message == WM_KEYDOWN) at_ = AddrTarget();
        if (msg.message == WM_KEYDOWN && at_ && msg.hwnd == at_) {
            if (msg.wParam == VK_RETURN) {
                if (SugVisible() && !SugSelected().empty()) {      // 有选中建议 → 直接打开它
                    std::wstring pick = SugSelected();
                    SugHide();
                    SugNavigate(pick);
                    continue;
                }
                SugHide();
                if (GetKeyState(VK_MENU) & 0x8000) {
                    wchar_t buf[2048] = {};
                    GetWindowTextW(at_, buf, 2048);
                    std::wstring u = buf;
                    if (!u.empty() && u.find(L"://") == std::wstring::npos && u.find(L'.') != std::wstring::npos)
                        u = L"https://" + u;
                    if (!u.empty()) { CreateTab(u, "", 0, false); SetConsoleMode(false); }
                } else {
                    SugHide();
                    SendMessageW(g_hwnd, WM_COMMAND, ID_BTN_GO, 0);
                }
                continue;
            }
            if (msg.wParam == VK_ESCAPE) {
                if (SugVisible()) { SugHide(); continue; }          // 第一次 Esc 只收起建议
                std::wstring cur;
                if (BrowserTab* t = ActiveTab()) {
                    cur = t->url;
                    if (cur.empty() && t->webview) {
                        LPWSTR src = nullptr;
                        if (SUCCEEDED(t->webview->get_Source(&src)) && src) { cur = src; CoTaskMemFree(src); }
                    }
                }
                { std::string ca; for (wchar_t c : cur) ca.push_back((char)(c & 0x7F));
                  MobileDebug(("addr-diag: ESC cur=[" + ca + "]").c_str()); }
                SetWindowTextW(at_, cur.c_str());
                SendMessageW(at_, EM_SETSEL, 0, 0);
                if (BrowserTab* t2 = ActiveTab()) if (t2->controller)
                    t2->controller->MoveFocus(COREWEBVIEW2_MOVE_FOCUS_REASON_PROGRAMMATIC);
                continue;
            }
        }
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
    AppCore::inst().close();
    for (auto& kv : g_iconCache) delete kv.second;
    g_iconCache.clear();
    Gdiplus::GdiplusShutdown(g_gdiplusToken);
    CoUninitialize();
    ReleaseMutex(mutex);
    return 0;
}
