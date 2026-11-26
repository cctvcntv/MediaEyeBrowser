"""p193c_security.py —— main.cpp：崩溃转储 + 重置令牌命令（raw string，避免转义坑）"""
import io, os, sys
ROOT = r'D:\AIbrower\MediaEyeBrowser'
MAIN = os.path.join(ROOT, 'main.cpp')
m = io.open(MAIN, encoding='utf-8', newline='').read()

CRASH = r'''// ================= 崩溃转储（MiniDump，便于事后定位）=================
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

'''

a1 = 'void MobileDebug(const char* s) {'
if 'MebCrashHandler' in m:
    print('[skip] 崩溃转储已存在')
elif m.count(a1) != 1:
    sys.exit('[FAIL] MobileDebug 锚点 %d' % m.count(a1))
else:
    m = m.replace(a1, CRASH + a1, 1); print('[ok] 崩溃转储')

a2 = '        LoadSyncFromIni();               // 预警同步 API（IP/端口/白黑名单）'
if 'SetUnhandledExceptionFilter(MebCrashHandler)' in m:
    print('[skip] 处理器已安装')
elif m.count(a2) != 1:
    sys.exit('[FAIL] LoadSyncFromIni 锚点 %d' % m.count(a2))
else:
    m = m.replace(a2, '        SetUnhandledExceptionFilter(MebCrashHandler);   // 崩溃转储（crash/*.dmp）\n' + a2, 1)
    print('[ok] 安装崩溃处理器')

a3 = '    } else if (cmd == "sync_get") {'
CMD = r'''    } else if (cmd == "sync_token_reset") {
        SyncResetToken();
        Json st = SyncBuildState();
        st.set("msg", Json::makeStr("令牌已重置，其他系统需更新 X-API-Key"));
        SendPanel("sync_state", st);
'''
if 'sync_token_reset' in m:
    print('[skip] 重置令牌命令已存在')
elif m.count(a3) != 1:
    sys.exit('[FAIL] sync_get 锚点 %d' % m.count(a3))
else:
    m = m.replace(a3, CMD + a3, 1); print('[ok] 重置令牌命令')

io.open(MAIN, 'w', encoding='utf-8', newline='').write(m)
print('main.cpp 行数:', len(m.split('\n')))
