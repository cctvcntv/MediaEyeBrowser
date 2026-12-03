# -*- coding: utf-8 -*-
"""p252b: 修 p252 编译错误
 1 WM_APP+36/37 与既有消息号冲突 → 改 +41/+42
 2 g_trOn/g_trAuto 声明位置晚于使用点（NavigationCompleted 在 1844 行）→ 前移到文件头部
 3 ExecuteScript 的 Make<ScriptHandler> 需显式 .Get()
"""
import io, sys

MAIN = r"D:\AIbrower\MediaEyeBrowser\main.cpp"
src = io.open(MAIN, encoding="utf-8", newline="").read()
applied = []


def rep(old, new, tag, count=1):
    global src
    n = src.count(old)
    if n != count:
        print("[FAIL] %s: 期望 %d，实际 %d" % (tag, count, n))
        print("       %r" % (old[:120],))
        sys.exit(1)
    src = src.replace(old, new, count)
    applied.append(tag)


# 1 消息号
rep("#define WM_APP_TRANS_MENU (WM_APP + 36)   // 翻译图标右键菜单\n#define WM_APP_TRANS_AUTO (WM_APP + 37)   // 导航完成 → 自动翻译（wParam=标签 id）\n",
    "#define WM_APP_TRANS_MENU (WM_APP + 41)   // 翻译图标右键菜单\n#define WM_APP_TRANS_AUTO (WM_APP + 42)   // 导航完成 → 自动翻译（wParam=标签 id）\n",
    "1 消息号 +41/+42")

# 2 状态变量前移
STATE_BLOCK = """
// ---- 一键网页翻译（本地离线 MiniMT）：状态 ----
static bool  g_trOn = false;        // 翻译开关（图标亮=开）
static bool  g_trAuto = false;      // 自动翻译其他语种页面
static DWORD g_mtPid = 0;           // 由本进程拉起的本地翻译服务 PID（0=不是本进程起的）
static bool  g_mtStarting = false;  // 启动中（防并发重复拉起）
"""
rep(STATE_BLOCK, "", "2a 删除原位置声明")
rep("static void ToastMsg(const std::string& msg);   // 定义于本文件后部（非阻塞提示条）\n",
    "static void ToastMsg(const std::string& msg);   // 定义于本文件后部（非阻塞提示条）\n" + STATE_BLOCK,
    "2b 前移到文件头部")

# 3 Make<ScriptHandler> 显式取裸指针
rep("""    t->webview->ExecuteScript(L"window.__mebTr ? window.__mebTr.run() : 'no-api'",
        Make<ScriptHandler>([autoMode](HRESULT hr, const std::wstring& res) {""",
    """    t->webview->ExecuteScript(L"window.__mebTr ? window.__mebTr.run() : 'no-api'",
        Make<ScriptHandler>([autoMode](HRESULT hr, const std::wstring& res) {""",
    "3a 占位")
# 真正的修法：把该调用的收尾 "}));" 改成 "}).Get());"
old_tail = """            else if (r == L"busy") { if (!autoMode) ToastMsg("正在翻译中，请稍候…"); }
        }));"""
new_tail = """            else if (r == L"busy") { if (!autoMode) ToastMsg("正在翻译中，请稍候…"); }
        }).Get());"""
rep(old_tail, new_tail, "3b .Get()")

io.open(MAIN, "w", encoding="utf-8", newline="").write(src)
print("[OK] 应用 %d 处：" % len(applied))
for a in applied:
    print("     -", a)
