# -*- coding: utf-8 -*-
m = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(m, encoding='utf-8').read()
old = '''    } else if (cmd == "acc_state") {
        SyncAccountStates();  // 进入账号中心/手动刷新：按登录 Cookie 实时更新各账号状态'''
new = '''    } else if (cmd == "acc_open") {
        // 打开平台首页 → 切浏览模式，供用户登录（登录后导航完成会自动检测更新状态）
        std::string ap = P("platform");
        std::string ah = ap.empty() ? "" : platformHomeUrl(ap);
        if (!ah.empty()) { CreateTab(u8to16(ah), ap); C.activePlatform = ap; SetConsoleMode(false); }
        else ToastMsg("该平台暂无可打开的首页地址");
    } else if (cmd == "acc_state") {
        SyncAccountStates();  // 进入账号中心/手动刷新：按登录 Cookie 实时更新各账号状态'''
assert s.count(old) == 1, 'anchor x%d' % s.count(old)
open(m, 'w', encoding='utf-8', newline='').write(s.replace(old, new))
print('acc_open added')
