# -*- coding: utf-8 -*-
# p21: ① 修 SyncAccountStates 的 break 位置 bug（只更新首行）② 账号行加「打开」登录入口 ③ 旧「正常」显示为未检测
m = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(m, encoding='utf-8').read()
def rep(old, new, tag):
    global s
    assert s.count(old) == 1, 'anchor x%d: %s' % (s.count(old), tag)
    s = s.replace(old, new)
    print('ok:', tag)

# ① break 必须落在 if 内
rep('''                auto& C2 = AppCore::inst();
                std::string want = logged ? "已登录" : "未登录";
                for (auto& x : C2.listAccounts()) {
                    if (x.platform == plat && x.status != want) {
                        C2.setAccountStatusByPlatform(plat, want);
                        MobileDebug(("sync: set " + plat + " -> " + want).c_str());
                        PushState();
                    }
                    break;
                }''',
    '''                auto& C2 = AppCore::inst();
                std::string want = logged ? "已登录" : "未登录";
                for (auto& x : C2.listAccounts()) {
                    if (x.platform == plat) {
                        if (x.status != want) {
                            C2.setAccountStatusByPlatform(plat, want);
                            MobileDebug(("sync: set " + plat + " -> " + want).c_str());
                            PushState();
                        }
                        break;   // 命中该平台即停（break 必须在 if 内，否则只处理首行）
                    }
                }''',
    '1 break fix')
open(m, 'w', encoding='utf-8', newline='').write(s)

# 复检 DetectLogin 内的同名循环（应已正确）
s2 = open(m, encoding='utf-8').read()
i = s2.find('bool exists = false;')
print('DetectLogin loop snippet:', 'break OK' if 'break;' in s2[i:i+400] else 'CHECK')

# ② acc_open 命令（打开平台登录）
rep2 = '''    } else if (cmd == "acc_state") {
        SyncAccountStates();  // 进入账号中心/手动刷新：按登录 Cookie 实时更新各账号状态''',
rep2_new = '''    } else if (cmd == "acc_open") {
        // 打开平台首页 → 切浏览模式，供用户登录（登录后导航完成会自动检测更新状态）
        std::string p = P("platform");
        if (!p.empty()) { CreateTab(u8to16(platformHomeUrl(p)), p); C.activePlatform = p; SetConsoleMode(false); }
    } else if (cmd == "acc_state") {
        SyncAccountStates();  // 进入账号中心/手动刷新：按登录 Cookie 实时更新各账号状态'''
rep(rep2, rep2_new, '2 acc_open cmd')

open(m, 'w', encoding='utf-8', newline='').write(s)
print('p21 main OK')
