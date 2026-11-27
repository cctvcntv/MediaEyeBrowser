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
                pendingFolder = AppCore::inst().addBookmark(nm, "", "", stack.back());
            } else {
                pendingFolder = AppCore::inst().addBookmark(nm, "", "", stack.back());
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
    of.hwndOwner = g_bmmWnd ? g_bmmWnd : g_hwnd;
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
