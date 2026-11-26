# -*- coding: utf-8 -*-
# p18: ① Chrome同步改真实反馈 ② 导入 Chrome/Yandex 收藏夹（core.cpp/core.h/main.cpp）
def patch_file(path, edits):
    s = open(path, encoding='utf-8').read()
    for old, new, tag in edits:
        assert s.count(old) == 1, '%s anchor x%d: %s' % (path, s.count(old), tag)
        s = s.replace(old, new)
        print('ok:', tag)
    open(path, 'w', encoding='utf-8', newline='').write(s)

# ---- core.h：同步返回明细串 ----
ch = open(r'D:\AIbrower\MediaEyeBrowser\core.h', encoding='utf-8').read()
assert 'syncChromeCookies' in ch, 'decl missing'
old = ch[ch.find('syncChromeCookies') - 40:ch.find('syncChromeCookies') + 60]
if 'std::string syncChromeCookies()' in ch:
    old = '    std::string syncChromeCookies();'
else:
    old = '    bool syncChromeCookies();'
assert ch.count(old) == 1, 'decl anchor x%d' % ch.count(old)
ch = ch.replace(old, '    std::string syncChromeCookies();  // 复制 Chrome 登录态文件，返回执行结果描述')
open(r'D:\AIbrower\MediaEyeBrowser\core.h', 'w', encoding='utf-8', newline='').write(ch)
print('ok: core.h decl')

# ---- core.cpp：syncChromeCookies 重写（逐文件统计 + 结果串）----
c = open(r'D:\AIbrower\MediaEyeBrowser\core.cpp', encoding='utf-8').read()
A = c.find('bool AppCore::syncChromeCookies() {')
B = c.find('// ---- 任务 ----')
assert A != -1 and B > A, 'slice %d %d' % (A, B)
newimpl = '''std::string AppCore::syncChromeCookies() {
    // 复制本机 Chrome 登录态（Local State + Cookies + Login Data）到应用目录 chrome_profile/
    wchar_t exe[MAX_PATH] = {};
    GetModuleFileNameW(nullptr, exe, MAX_PATH);
    std::wstring dir(exe);
    size_t sl = dir.find_last_of(L"\\\\/");
    dir = (sl != std::wstring::npos) ? dir.substr(0, sl + 1) : L"";
    std::wstring src = L"";
    wchar_t la[MAX_PATH] = {};
    if (SHGetFolderPathW(nullptr, CSIDL_LOCAL_APPDATA, nullptr, 0, la) == S_OK) {
        src = std::wstring(la) + L"\\\\Google\\\\Chrome\\\\User Data";
    }
    std::wstring srcDef = src + L"\\\\Default";
    if (GetFileAttributesW((srcDef + L"\\\\Network\\\\Cookies").c_str()) == INVALID_FILE_ATTRIBUTES &&
        GetFileAttributesW((src + L"\\\\Local State").c_str()) == INVALID_FILE_ATTRIBUTES) {
        return "未找到 Chrome 配置（LocalAppData\\\\Google\\\\Chrome\\\\User Data），请确认已安装 Chrome 并至少登录过一次";
    }
    std::wstring dst = dir + L"chrome_profile";
    CreateDirectoryW(dst.c_str(), nullptr);
    CreateDirectoryW((dst + L"\\\\Default").c_str(), nullptr);
    CreateDirectoryW((dst + L"\\\\Default\\\\Network").c_str(), nullptr);
    auto copyIf = [](const std::wstring& s, const std::wstring& d) {
        if (GetFileAttributesW(s.c_str()) == INVALID_FILE_ATTRIBUTES) return -1;   // 源不存在
        return CopyFileW(s.c_str(), d.c_str(), FALSE) ? 1 : 0;                     // 0=被占用/失败（Chrome 未关）
    };
    int ok = 0, miss = 0, fail = 0;
    auto one = [&](const std::wstring& s, const std::wstring& d) {
        int r = copyIf(s, d);
        if (r == 1) ok++;
        else if (r == -1) miss++;
        else fail++;
    };
    one(src + L"\\\\Local State", dst + L"\\\\Local State");
    one(srcDef + L"\\\\Network\\\\Cookies", dst + L"\\\\Default\\\\Network\\\\Cookies");
    one(srcDef + L"\\\\Login Data", dst + L"\\\\Default\\\\Login Data");
    std::string msg = "Chrome 登录态同步完成：已复制 " + std::to_string(ok) + " 个文件";
    if (fail) msg += "，" + std::to_string(fail) + " 个被占用（请关闭 Chrome 后重试）";
    if (miss) msg += "，" + std::to_string(miss) + " 个不存在";
    msg += " → chrome_profile\\\\。说明：受浏览器安全限制，Chrome 的登录态无法直接在本应用生效，各平台请在本浏览器内登录一次（会自动检测记录到账号中心）";
    return msg;
}

'''
c = c[:A] + newimpl + c[B:]
open(r'D:\AIbrower\MediaEyeBrowser\core.cpp', 'w', encoding='utf-8', newline='').write(c)
print('ok: core.cpp sync rewrite')

# ---- main.cpp ----
m = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(m, encoding='utf-8').read()
def rep(old, new, tag):
    global s
    assert s.count(old) == 1, 'anchor x%d: %s' % (s.count(old), tag)
    s = s.replace(old, new)
    print('ok:', tag)

# 1) sync_chrome 命令：回显到账号中心（acc_sync）并清「正在同步…」态
rep('''    } else if (cmd == "sync_chrome") {
        bool ok = C.syncChromeCookies();
        Json st = Json::makeObj();
        st.set("msg", Json::makeStr(ok ? "已同步 Chrome 登录态（Cookie/密码文件）" : "同步失败：请确认 Chrome 已关闭"));
        SendPanel("browse", st);
        PushState();
    }''',
    '''    } else if (cmd == "sync_chrome") {
        // 复制 Chrome 登录态并回显明细；面板 acc_sync 消息会清掉「正在同步…」
        std::string r = C.syncChromeCookies();
        Json st = Json::makeObj();
        st.set("msg", Json::makeStr(r));
        SendPanel("acc_sync", st);
        SendPanel("browse", st);
        PushState();
    } else if (cmd == "import_bm") {
        // 导入 Chrome / Yandex 浏览器收藏夹（含文件夹层级）
        std::string srcn = P("src");
        std::wstring f = (srcn == "yandex") ? L"Yandex\\\\YandexBrowser\\\\User Data\\\\Default\\\\Bookmarks"
                                            : L"Google\\\\Chrome\\\\User Data\\\\Default\\\\Bookmarks";
        wchar_t la[MAX_PATH] = {};
        std::wstring path;
        if (SHGetFolderPathW(nullptr, CSIDL_LOCAL_APPDATA, nullptr, 0, la) == S_OK)
            path = std::wstring(la) + L"\\\\" + f;
        std::wstring who = (srcn == "yandex") ? L"Yandex 浏览器" : L"谷歌浏览器";
        if (path.empty() || GetFileAttributesW(path.c_str()) == INVALID_FILE_ATTRIBUTES) {
            ToastMsg("未找到 " + u16to8(who) + " 收藏夹文件（Bookmarks），请先在该浏览器中登录并收藏过网站");
            break;
        }
        std::ifstream ifs(path, std::ios::binary);
        std::string txt((std::istreambuf_iterator<char>(ifs)), std::istreambuf_iterator<char>());
        if (txt.empty()) { ToastMsg("收藏夹文件为空，无法导入"); break; }
        Json root = Json::parse(txt);
        const Json* roots = root.get("roots");
        if (!roots) { ToastMsg("收藏夹文件解析失败（roots 缺失）"); break; }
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
    }''',
    'sync+import cmds')

# 2) 导入辅助（平台猜测 + 文件读取头）插入到面板命令处理之前
s = s.replace('// ---------------- 面板命令处理 ----------------',
'''// URL → 平台猜测（导入收藏夹用；未识别留空走通用）
static std::string PlatGuess(const std::string& url) {
    struct HK { const char* k; const char* p; };
    static const HK h[] = {
        {"douyin.com","douyin"},{"xiaohongshu.com","xiaohongshu"},{"bilibili.com","bilibili"},
        {"weibo.com","weibo"},{"kuaishou.com","kuaishou"},{"zhihu.com","zhihu"},{"toutiao.com","toutiao"},
        {"baidu.com","baidu"},{"tieba.baidu.com","tieba"},{"163.com","netease"},{"qq.com","qq"},
        {"sina.com","sina"},{"sohu.com","sohu"},{"csdn.net","csdn"}
    };
    for (auto& x : h) if (url.find(x.k) != std::string::npos) return x.p;
    return "";
}

// ---------------- 面板命令处理 ----------------''', 1)
print('ok: PlatGuess')

open(m, 'w', encoding='utf-8', newline='').write(s)
print('p18 ALL OK')
