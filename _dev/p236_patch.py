# -*- coding: utf-8 -*-
"""p236: 🖱 启动器优先使用 PyInstaller 打包版 MouseDash.exe（发布包无 .venv）"""
import io, sys
p = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(p, encoding='utf-8', newline='').read()

old = '''        std::wstring home = dir + sep + L"tools" + sep + L"MouseDash";
        std::wstring py = home + sep + L".venv" + sep + L"Scripts" + sep + L"pythonw.exe";
        const wchar_t qt = (wchar_t)34;
        std::wstring cmd = std::wstring(1, qt) + py + std::wstring(1, qt) + L" " + std::wstring(1, qt) + home + sep + L"main.py" + std::wstring(1, qt);'''
new = '''        std::wstring home = dir + sep + L"tools" + sep + L"MouseDash";
        const wchar_t qt = (wchar_t)34;
        // 发布版优先：PyInstaller 打包入口 tools\\MouseDash\\MouseDash.exe（安装包内无 .venv）
        // 开发版回退：tools\\MouseDash\\dist\\MouseDash\\MouseDash.exe，再退 .venv\\pythonw.exe main.py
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
        }'''
if s.count(old) != 1:
    print('FAIL 锚点不匹配 count=%d' % s.count(old)); sys.exit(1)
s = s.replace(old, new, 1)

old2 = '''        if (CreateProcessW(py.c_str(), &cmd[0], nullptr, nullptr, FALSE, CREATE_NO_WINDOW,
                           nullptr, home.c_str(), &si, &pi)) {'''
new2 = '''        if (CreateProcessW(app.c_str(), &cmd[0], nullptr, nullptr, FALSE, CREATE_NO_WINDOW,
                           nullptr, workDir.c_str(), &si, &pi)) {'''
if s.count(old2) != 1:
    print('FAIL 锚点2 不匹配 count=%d' % s.count(old2)); sys.exit(1)
s = s.replace(old2, new2, 1)
io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('[ok] RbLaunchHelper: 打包版优先 → dist 版 → venv 版')
