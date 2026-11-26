# -*- coding: utf-8 -*-
"""F1b：LogRotateIfBig 定义位置修正（GateLog 在前，需先声明）"""
f = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(f, encoding='utf-8').read()

DEF = '''// 有界调试日志：单文件超过 2MB 时轮转为 <name>.1（只保留最近一份），避免安装目录无限增长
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

'''
assert s.count(DEF) == 1, s.count(DEF)
s = s.replace(DEF, '')
anchor = 'static void GateLog(const std::string& msg) {'
assert s.count(anchor) == 1
s = s.replace(anchor, DEF + anchor)
open(f, 'w', encoding='utf-8', newline='').write(s)
print('ok: LogRotateIfBig 前置到 GateLog 之前')
