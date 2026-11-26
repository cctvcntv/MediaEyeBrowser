"""p192_main_split.py —— main.cpp 第一步模块化（行为零变化）

搬出三块零耦合/低耦合代码：
  ① 采集注入 JS  kContentWatchJs  → web/capture_js.{h,cpp}
  ② 浏览器伪装 JS kSpoofJs        → web/spoof_js.{h,cpp}
  ③ 预警同步 API  Sync* 区块       → net/alert_api.{h,cpp}
并把 main.cpp 里的通用设施（IniGetLine/IniSetLine/MobileDebug）提升为外部可见（声明进 core.h），
供新编译单元复用 —— 只去掉 static，不动实现。
"""
import io, os, sys

ROOT = r'D:\AIbrower\MediaEyeBrowser'
MAIN = os.path.join(ROOT, 'main.cpp')
lines = io.open(MAIN, encoding='utf-8', newline='').read().split('\n')
orig_n = len(lines)

def L(n):          # 1-based 取行
    return lines[n - 1]

def expect(n, needle, tag):
    if needle not in L(n):
        sys.exit('[FAIL] 边界校验 %s 行%d 期望含 %r，实际: %r' % (tag, n, needle, L(n)[:100]))

# ---- 边界校验（改前必须命中，防错位）----
expect(8045, 'kContentWatchJs = LR"JS((function(){', 'JS 起')
expect(8377, '})())JS";', 'JS 止')
expect(7735, 'kSpoofJs =', '伪装 JS 起')
expect(7757, 'L"return true;})();";', '伪装 JS 止')
expect(5396, '预警信息同步 API', '同步 API 起')
expect(5729, '}', '同步 API 止')
expect(5732, 'static void RefreshAlertList()', '同步 API 之后')

js_block   = '\n'.join(lines[8044:8377])     # 8045..8377
spoof_block= '\n'.join(lines[7734:7757])     # 7735..7757
sync_block = '\n'.join(lines[5395:5729])     # 5396..5729

os.makedirs(os.path.join(ROOT, 'web'), exist_ok=True)
os.makedirs(os.path.join(ROOT, 'net'), exist_ok=True)

# ---------- ① 采集 JS ----------
js_body = js_block.replace('static const wchar_t* kContentWatchJs', 'const wchar_t* const kContentWatchJs', 1)
io.open(os.path.join(ROOT, 'web', 'capture_js.h'), 'w', encoding='utf-8', newline='\n').write(
"""// 采集注入脚本（零依赖）：内容观察器 + 搜索结果卡识别 + 卡片/评论抽取
#pragma once
#ifndef MEDIAEYE_CAPTURE_JS_H
#define MEDIAEYE_CAPTURE_JS_H

// 页面 document-start 注入：MutationObserver + 捕获阶段 scroll + 轮询兜底
extern const wchar_t* const kContentWatchJs;

#endif
""")
io.open(os.path.join(ROOT, 'web', 'capture_js.cpp'), 'w', encoding='utf-8', newline='\n').write(
"// 由 main.cpp 搬出（p192）：纯字面量，零依赖\n#include \"capture_js.h\"\n\n" + js_body + "\n")

# ---------- ② 浏览器伪装 JS ----------
spoof_body = spoof_block.replace('static const wchar_t* kSpoofJs =', 'const wchar_t* const kSpoofJs =', 1)
io.open(os.path.join(ROOT, 'web', 'spoof_js.h'), 'w', encoding='utf-8', newline='\n').write(
"""// 浏览器伪装脚本（零依赖）：按 UA 特征改写 navigator / WebGL 指纹
#pragma once
#ifndef MEDIAEYE_SPOOF_JS_H
#define MEDIAEYE_SPOOF_JS_H

extern const wchar_t* const kSpoofJs;

#endif
""")
io.open(os.path.join(ROOT, 'web', 'spoof_js.cpp'), 'w', encoding='utf-8', newline='\n').write(
"// 由 main.cpp 搬出（p192）：纯字面量，零依赖\n#include \"spoof_js.h\"\n\n" + spoof_body + "\n")

# ---------- ③ 预警同步 API ----------
sync_body = sync_block
for a, b in [
    ('static bool        g_syncEnabled  = false;', 'bool        g_syncEnabled  = false;'),
    ('static std::string g_syncBindIp   = "127.0.0.1";', 'std::string g_syncBindIp   = "127.0.0.1";'),
    ('static int         g_syncPort     = 8899;', 'int         g_syncPort     = 8899;'),
    ('static int         g_syncAclMode  = 0;', 'int         g_syncAclMode  = 0;'),
    ('static std::string g_syncAclList;', 'std::string g_syncAclList;'),
    ('static std::string g_syncLastReq;', 'std::string g_syncLastReq;'),
    ('static int         g_syncReqCount = 0;', 'int         g_syncReqCount = 0;'),
    ('static void LoadSyncFromIni()', 'void LoadSyncFromIni()'),
    ('static void SaveSyncToIni()', 'void SaveSyncToIni()'),
    ('static std::string SyncStart()', 'std::string SyncStart()'),
    ('static void SyncStop()', 'void SyncStop()'),
    ('static Json SyncBuildState()', 'Json SyncBuildState()'),
]:
    if a not in sync_body:
        sys.exit('[FAIL] 同步区块缺少待替换片段: %r' % a)
    sync_body = sync_body.replace(a, b, 1)

io.open(os.path.join(ROOT, 'net', 'alert_api.h'), 'w', encoding='utf-8', newline='\n').write(
"""// 预警信息同步 API（只读 HTTP，供其他系统读取预警）
// 端点：/api/health | /api/stats | /api/alerts?limit=&offset=&platform=&since_id=&content=1 | /api/alerts/<id>
// 授权：IP 白名单/黑名单；127.0.0.1 永远放行
#pragma once
#ifndef MEDIAEYE_ALERT_API_H
#define MEDIAEYE_ALERT_API_H

#include <winsock2.h>
#include <ws2tcpip.h>
#include <string>
#include <atomic>
#include <thread>
#include "core.h"

#pragma comment(lib, "ws2_32.lib")

// 配置状态（工作台「系统设置 → 同步预警」可改；持久化在 mediaeye.ini 的 sync_* 键）
extern bool        g_syncEnabled;
extern std::string g_syncBindIp;
extern int         g_syncPort;
extern int         g_syncAclMode;
extern std::string g_syncAclList;
extern std::string g_syncLastReq;
extern int         g_syncReqCount;

void        LoadSyncFromIni();
void        SaveSyncToIni();
std::string SyncStart();      // 启动/重启监听，返回状态文案
void        SyncStop();
Json        SyncBuildState(); // 供面板 sync_state 渲染

#endif
""")
io.open(os.path.join(ROOT, 'net', 'alert_api.cpp'), 'w', encoding='utf-8', newline='\n').write(
"// 由 main.cpp 搬出（p192）：预警只读 HTTP 服务（独立线程 + select 轮询）\n#include \"alert_api.h\"\n\n" + sync_body + "\n")

# ---------- ④ 从 main.cpp 删除三块（倒序删除，行号不漂移）----------
for start, end, tag in [(8045, 8377, '采集 JS'), (7735, 7757, '伪装 JS'), (5396, 5729, '同步 API')]:
    del lines[start - 1:end]
    print('[ok] 已移除 %s（%d-%d，共 %d 行）' % (tag, start, end, end - start + 1))

src = '\n'.join(lines)

# ---------- ⑤ 通用设施去 static + 头文件声明 ----------
for a, b in [
    ('static void MobileDebug(const char* s);   // 定义于本文件后部\n', ''),
    ('static void MobileDebug(const char* s);\n', ''),
    ('static void MobileDebug(const char* s) {', 'void MobileDebug(const char* s) {'),
    ('static std::string IniGetLine(const char* key) {', 'std::string IniGetLine(const char* key) {'),
    ('static void IniSetLine(const char* key, const std::string& val) {', 'void IniSetLine(const char* key, const std::string& val) {'),
]:
    if a in src:
        src = src.replace(a, b, 1)
        print('[ok] %s' % a.strip()[:60])
    else:
        print('[WARN] 未找到: %s' % a.strip()[:60])

# ---------- ⑥ 注入新头文件 ----------
anchor = '#include "core.h"'
if src.count(anchor) != 1:
    sys.exit('[FAIL] core.h include 定位失败 %d' % src.count(anchor))
src = src.replace(anchor, anchor + '''
#include "web/capture_js.h"    // 采集注入脚本（p192 搬出）
#include "web/spoof_js.h"      // 浏览器伪装脚本（p192 搬出）
#include "net/alert_api.h"     // 预警只读 HTTP 服务（p192 搬出）''', 1)

io.open(MAIN, 'w', encoding='utf-8', newline='').write(src)

# ---------- ⑦ core.h 增加声明 ----------
coreh = os.path.join(ROOT, 'core.h')
ch = io.open(coreh, encoding='utf-8', newline='').read()
decl = '''
// —— 通用设施（实现留在 main.cpp；声明在此以便其他编译单元复用）——
std::string IniGetLine(const char* key);                    // 读取 mediaeye.ini 的 key=value
void        IniSetLine(const char* key, const std::string& val);
void        MobileDebug(const char* s);                     // 追加诊断日志（自动轮转）

#endif // MEDIAEYE_CORE_H
'''
if 'IniGetLine(const char* key);' not in ch:
    ch = ch.replace('#endif // MEDIAEYE_CORE_H', decl.lstrip('\n'), 1)
    io.open(coreh, 'w', encoding='utf-8', newline='').write(ch)
    print('[ok] core.h 增加 3 个声明')

new_n = len(io.open(MAIN, encoding='utf-8').read().split('\n'))
print('\nmain.cpp: %d → %d 行（-%.1f%%）' % (orig_n, new_n, (orig_n - new_n) * 100.0 / orig_n))
