# -*- coding: utf-8 -*-
"""账号中心增强（续）：有效期采集/展示 + 隐形标签后台巡检"""
ROOT = r'D:\AIbrower\MediaEyeBrowser'
C, M, P = ROOT + r'\core.cpp', ROOT + r'\main.cpp', ROOT + r'\panel\panel.html'


def rep(path, old, new, tag, cnt=1):
    s = open(path, encoding='utf-8', errors='replace').read()
    n = s.count(old)
    assert n == cnt, '%s: 命中 %d' % (tag, n)
    open(path, 'w', encoding='utf-8', newline='').write(s.replace(old, new, cnt))
    print('ok:', tag)


# ---------- 1. core.cpp：listAccounts 填充新字段 ----------
rep(C, '''            out.push_back({sqlite3_column_int(st, 0), c(1), c(2), c(3), c(4)});''',
'''            Account a{sqlite3_column_int(st, 0), c(1), c(2), c(3), c(4), c(5), sqlite3_column_int(st, 6)};
            out.push_back(a);''', 'listAccounts 填充有效期')

# ---------- 2. main.cpp：过期时间转换 + DetectLogin 采集 ----------
rep(M, '''            bool logged = false;
            if (list) {
                UINT n = 0;
                list->get_Count(&n);
                for (UINT i = 0; i < n && !logged; i++) {''',
'''            bool logged = false;
            double loginExp = 0;   // 登录 Cookie 到期（秒，1970 起）
            if (list) {
                UINT n = 0;
                list->get_Count(&n);
                for (UINT i = 0; i < n && !logged; i++) {''', 'DetectLogin 准备捕获过期')

rep(M, '''                    if (IsLoginCookie(platform, name)) logged = true;
                }
            }''',
'''                    if (IsLoginCookie(platform, name)) {
                        logged = true;
                        double e = 0;
                        if (SUCCEEDED(ck->get_Expires(&e))) loginExp = e;
                    }
                }
            }''', 'DetectLogin 捕获过期')

# 有效期写入：放在 probe 回调内（此时已知 status）
rep(M, '''                    for (auto& a : C2.listAccounts()) {
                        if (a.platform == platform && a.status != want) {''',
'''                    if (expSec > 0) {   // 记录 Cookie 到期日与剩余天数（便于 UI 展示）
                        time_t t = (time_t)expSec;
                        struct tm tmv {};
                        localtime_s(&tmv, &t);
                        char buf[32] = {};
                        strftime(buf, sizeof(buf), "%Y-%m-%d", &tmv);
                        int days = (int)((expSec - (double)time(nullptr)) / 86400.0);
                        if (days < 0) days = 0;
                        C2.setAccountCookieInfo(platform, buf, days);
                        PushState();
                    }
                    for (auto& a : C2.listAccounts()) {
                        if (a.platform == platform && a.status != want) {''', '探测结果写入有效期')

# probe lambda 需要捕获 expSec
rep(M, '''                Make<ScriptHandler>([platform, exists](HRESULT hr, const std::wstring& j) {''',
'''                Make<ScriptHandler>([platform, exists, loginExp](HRESULT hr, const std::wstring& j) {
                    double expSec = loginExp;''', 'probe 捕获 expSec')

# ---------- 3. PushState：账号带有效期 ----------
rep(M, '''        o.set("status", Json::makeStr(a.status));
        accs.push(o);''',
'''        o.set("status", Json::makeStr(a.status));
        o.set("cookieExp", Json::makeStr(a.cookieExp));
        o.set("cookieDays", Json::makeNum(a.cookieDays));
        accs.push(o);''', 'PushState 账号有效期')

# ---------- 4. 面板：有效期列 ----------
rep(P, '''<table><thead><tr><th>平台</th><th>手机号</th><th>昵称</th><th>状态</th><th>操作</th></tr></thead>''',
'''<table><thead><tr><th>平台</th><th>手机号</th><th>昵称</th><th>状态</th><th style="width:168px">Cookie 有效期</th><th>操作</th></tr></thead>''',
    '账号表头加有效期列')

rep(P, '''    tr.innerHTML = `<td><span class="pill" style="background:${m.c}22;color:${m.c}">${m.n}</span></td><td>${a.phone||'—'}</td><td>${a.nickname||'—'}</td>
      <td>${bd}</td>''',
'''    let expTxt = '<span class="dim">—</span>';
    if (a.cookieDays != null && a.cookieDays >= 0) {
      const d = a.cookieDays;
      const col = d === 0 ? 'var(--err)' : (d < 7 ? 'var(--warn)' : 'var(--dim)');
      expTxt = `<span title="登录 Cookie 到期日：${a.cookieExp||'未知'}">${a.cookieExp||'—'}`
        + ` <b style="color:${col}">${d === 0 ? '已过期' : '剩 ' + d + ' 天'}</b></span>`;
    }
    tr.innerHTML = `<td><span class="pill" style="background:${m.c}22;color:${m.c}">${m.n}</span></td><td>${a.phone||'—'}</td><td>${a.nickname||'—'}</td>
      <td>${bd}</td><td>${expTxt}</td>''', '账号行加有效期单元格')

print('A 完成')
