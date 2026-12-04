# -*- coding: utf-8 -*-
"""p290: 系统设置·存储 —— 完整配置备份/恢复（.mebbak）
- 存储卡"预警自动备份"下方加分割线 + 「完整备份 / 恢复全部配置」
- 备份内容：mediaeye.db（SQLite 在线快照 VACUUM INTO，含全部表：收藏/关键词/账号/帖子/预警/模型渠道…）
            + mediaeye.ini（全部设置）
            + manifest.json（版本/时间/各文件 SHA256/各表行数，便于校验与排障）
- 恢复：校验 manifest 与 SHA256 → 自动安全备份当前数据到 backup/pre_restore_* → 关闭程序 → 替换 → 重启
- 打包格式：无压缩 ZIP（单文件 .mebbak），自带 CRC32，可用 7-Zip 直接打开
"""
import io, sys

MAIN = r"D:\AIbrower\MediaEyeBrowser\main.cpp"
PNL = r"D:\AIbrower\MediaEyeBrowser\panel\panel.html"
done = []


def patch(path, edits):
    s = io.open(path, encoding="utf-8", newline="").read()
    for tag, old, new, cnt in edits:
        n = s.count(old)
        if n != cnt:
            print("[FAIL] %s/%s 期望 %d 实际 %d\n  %r" % (path.split("\\")[-1], tag, cnt, n, old[:160]))
            sys.exit(1)
        s = s.replace(old, new, cnt)
        done.append(tag)
    io.open(path, "w", encoding="utf-8", newline="").write(s)


CFG = r'''
// ===================== 完整配置备份 / 恢复（.mebbak） =====================
// 备份不仅含预警，而是整个应用状态：SQLite 全库（收藏/关键词/账号/帖子/预警/模型渠道/任务…）+ ini 全部设置。
// 容器为无压缩 ZIP（STORE），带 CRC32，可用 7-Zip/WinRAR 直接打开，便于排障与人工核对。
#pragma comment(lib, "bcrypt.lib")
#include <bcrypt.h>

static void CfgLog(const std::string& line) {
    CreateDirectoryW(L"logs", nullptr);
    FILE* f = nullptr;
    if (_wfopen_s(&f, L"logs\app.log", L"a, ccs=UTF-8") == 0 && f) {
        SYSTEMTIME st; GetLocalTime(&st);
        fwprintf(f, L"%04d-%02d-%02d %02d:%02d:%02d | %s
", st.wYear, st.wMonth, st.wDay,
                 st.wHour, st.wMinute, st.wSecond, u8to16(line).c_str());
        fclose(f);
    }
}

static unsigned int Crc32(const unsigned char* p, size_t n) {
    static unsigned int tbl[256];
    static bool init = false;
    if (!init) {
        for (unsigned int i = 0; i < 256; i++) {
            unsigned int c = i;
            for (int k = 0; k < 8; k++) c = (c & 1) ? (0xEDB88320u ^ (c >> 1)) : (c >> 1);
            tbl[i] = c;
        }
        init = true;
    }
    unsigned int c = 0xFFFFFFFFu;
    for (size_t i = 0; i < n; i++) c = tbl[(c ^ p[i]) & 0xFF] ^ (c >> 8);
    return c ^ 0xFFFFFFFFu;
}

static std::string Sha256Hex(const std::string& data) {
    BCRYPT_ALG_HANDLE alg = nullptr;
    BCRYPT_HASH_HANDLE h = nullptr;
    std::string out;
    DWORD cbObj = 0, cbHash = 0, cbData = 0;
    if (BCryptOpenAlgorithmProvider(&alg, BCRYPT_SHA256_ALGORITHM, nullptr, 0) != 0) return out;
    if (BCryptGetProperty(alg, BCRYPT_OBJECT_LENGTH, (PUCHAR)&cbObj, sizeof(cbObj), &cbData, 0) != 0) {
        BCryptCloseAlgorithmProvider(alg, 0); return out;
    }
    if (BCryptGetProperty(alg, BCRYPT_HASH_LENGTH, (PUCHAR)&cbHash, sizeof(cbHash), &cbData, 0) != 0) {
        BCryptCloseAlgorithmProvider(alg, 0); return out;
    }
    std::vector<UCHAR> obj(cbObj), digest(cbHash);
    if (BCryptCreateHash(alg, &h, obj.data(), cbObj, nullptr, 0, 0) == 0) {
        if (BCryptHashData(h, (PUCHAR)data.data(), (ULONG)data.size(), 0) == 0 &&
            BCryptFinishHash(h, digest.data(), cbHash, 0) == 0) {
            char hex[3];
            for (DWORD i = 0; i < cbHash; i++) { sprintf_s(hex, "%02x", digest[i]); out += hex; }
        }
        BCryptDestroyHash(h);
    }
    BCryptCloseAlgorithmProvider(alg, 0);
    return out;
}

static void Put16(std::string& s, unsigned v) { s += (char)(v & 0xFF); s += (char)((v >> 8) & 0xFF); }
static void Put32(std::string& s, unsigned v) {
    s += (char)(v & 0xFF); s += (char)((v >> 8) & 0xFF); s += (char)((v >> 16) & 0xFF); s += (char)((v >> 24) & 0xFF);
}

// 写 STORE（不压缩）ZIP：entries = (文件名, 内容)
static bool ZipStoreWrite(const std::wstring& outPath,
                          const std::vector<std::pair<std::string, std::string>>& entries) {
    std::string zip;
    struct CD { std::string name; unsigned crc; unsigned size; unsigned off; };
    std::vector<CD> cds;
    for (auto& e : entries) {
        CD cd;
        cd.name = e.first; cd.size = (unsigned)e.second.size(); cd.off = (unsigned)zip.size();
        cd.crc = Crc32((const unsigned char*)e.second.data(), e.second.size());
        Put32(zip, 0x04034b50); Put16(zip, 20); Put16(zip, 0x0800); Put16(zip, 0);   // name 用 UTF-8
        Put16(zip, 0); Put16(zip, 0x21);                                             // 时间/日期（固定值）
        Put32(zip, cd.crc); Put32(zip, cd.size); Put32(zip, cd.size);
        Put16(zip, (unsigned)cd.name.size()); Put16(zip, 0);
        zip += cd.name;
        if (cd.size) zip.append(e.second);
        cds.push_back(cd);
    }
    unsigned cdStart = (unsigned)zip.size();
    for (auto& cd : cds) {
        Put32(zip, 0x02014b50); Put16(zip, 20); Put16(zip, 20); Put16(zip, 0x0800); Put16(zip, 0);
        Put16(zip, 0); Put16(zip, 0x21);
        Put32(zip, cd.crc); Put32(zip, cd.size); Put32(zip, cd.size);
        Put16(zip, (unsigned)cd.name.size()); Put16(zip, 0); Put16(zip, 0);
        Put16(zip, 0); Put16(zip, 0); Put32(zip, 0); Put32(zip, cd.off);
        zip += cd.name;
    }
    unsigned cdSize = (unsigned)zip.size() - cdStart;
    Put32(zip, 0x06054b50); Put16(zip, 0); Put16(zip, 0);
    Put16(zip, (unsigned)cds.size()); Put16(zip, (unsigned)cds.size());
    Put32(zip, cdSize); Put32(zip, cdStart); Put16(zip, 0);
    FILE* f = nullptr;
    if (_wfopen_s(&f, outPath.c_str(), L"wb") != 0 || !f) return false;
    fwrite(zip.data(), 1, zip.size(), f);
    fclose(f);
    return true;
}

static unsigned Rd16(const std::string& s, size_t p) {
    if (p + 2 > s.size()) return 0;
    return (unsigned char)s[p] | ((unsigned)(unsigned char)s[p + 1] << 8);
}
static unsigned Rd32(const std::string& s, size_t p) {
    if (p + 4 > s.size()) return 0;
    return (unsigned)(unsigned char)s[p] | ((unsigned)(unsigned char)s[p + 1] << 8) |
           ((unsigned)(unsigned char)s[p + 2] << 16) | ((unsigned)(unsigned char)s[p + 3] << 24);
}

static bool ZipStoreRead(const std::wstring& inPath, std::vector<std::pair<std::string, std::string>>& out) {
    FILE* f = nullptr;
    if (_wfopen_s(&f, inPath.c_str(), L"rb") != 0 || !f) return false;
    fseek(f, 0, SEEK_END);
    long len = ftell(f);
    fseek(f, 0, SEEK_SET);
    if (len <= 0 || len > (long)(512 * 1024 * 1024)) { fclose(f); return false; }
    std::string buf((size_t)len, 0);
    fread(&buf[0], 1, (size_t)len, f);
    fclose(f);
    // 找 EOCD
    long eocd = -1;
    for (long i = (long)buf.size() - 22; i >= 0 && i > (long)buf.size() - 66000; i--) {
        if (Rd32(buf, (size_t)i) == 0x06054b50) { eocd = i; break; }
    }
    if (eocd < 0) return false;
    unsigned nEnt = Rd16(buf, (size_t)eocd + 10);
    unsigned cdOff = Rd32(buf, (size_t)eocd + 16);
    size_t p = cdOff;
    for (unsigned i = 0; i < nEnt; i++) {
        if (Rd32(buf, p) != 0x02014b50) return false;
        unsigned method = Rd16(buf, p + 10);
        unsigned crc = Rd32(buf, p + 16);
        unsigned csize = Rd32(buf, p + 20), usize = Rd32(buf, p + 24);
        unsigned nlen = Rd16(buf, p + 28), elen = Rd16(buf, p + 30), clen = Rd16(buf, p + 32);
        unsigned lho = Rd32(buf, p + 42);
        std::string name = buf.substr(p + 46, nlen);
        p += 46 + nlen + elen + clen;
        if (method != 0) return false;                       // 只支持 STORE
        if (csize != usize) return false;
        if (lho + 30 > buf.size()) return false;
        unsigned lnlen = Rd16(buf, lho + 26), lelen = Rd16(buf, lho + 28);
        size_t dataOff = (size_t)lho + 30 + lnlen + lelen;
        if (dataOff + csize > buf.size()) return false;
        std::string data = buf.substr(dataOff, csize);
        if (Crc32((const unsigned char*)data.data(), data.size()) != crc) return false;
        out.push_back(std::make_pair(name, data));
    }
    return !out.empty();
}

// SQLite 在线快照：VACUUM INTO（含 WAL 未落盘内容，一致性强于文件复制）
static bool DbSnapshotTo(const std::wstring& dst) {
    std::wstring dbsrc = AppDir() + L"mediaeye.db";
    if (::GetFileAttributesW(dbsrc.c_str()) == INVALID_FILE_ATTRIBUTES) return false;
    ::DeleteFileW(dst.c_str());
    sqlite3* db = nullptr;
    if (sqlite3_open(u16to8(dbsrc).c_str(), &db) != SQLITE_OK) { if (db) sqlite3_close(db); return false; }
    std::string sql = "VACUUM INTO '" + u16to8(dst) + "'";
    char* errmsg = nullptr;
    bool ok = sqlite3_exec(db, sql.c_str(), nullptr, nullptr, &errmsg) == SQLITE_OK;
    if (errmsg) sqlite3_free(errmsg);
    sqlite3_close(db);
    return ok;
}

static std::string ReadWholeFile(const std::wstring& p) {
    std::string out;
    FILE* f = nullptr;
    if (_wfopen_s(&f, p.c_str(), L"rb") != 0 || !f) return out;
    fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET);
    if (n > 0) { out.resize((size_t)n); fread(&out[0], 1, (size_t)n, f); }
    fclose(f);
    return out;
}

static void CfgReport(const std::string& kind, bool ok, const std::string& msg, const std::string& path = "") {
    Json d = Json::makeObj();
    d.set("ok", Json::makeBool(ok));
    d.set("msg", Json::makeStr(msg));
    if (!path.empty()) d.set("path", Json::makeStr(path));
    PanelSendJson(kind, d.dump());
}

static void CfgBackup(const std::string& wantPath) {
    std::wstring outPath;
    if (!wantPath.empty()) {
        outPath = u8to16(wantPath);
    } else {
        wchar_t buf[MAX_PATH] = {};
        SYSTEMTIME st; GetLocalTime(&st);
        swprintf_s(buf, L"MediaEyeBrowser-全量备份-%04d%02d%02d-%02d%02d.mebbak",
                   st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute);
        OPENFILENAMEW ofn = { sizeof(ofn) };
        ofn.hwndOwner = g_hwnd;
        ofn.lpstrFilter = L"MediaEye 备份 (*.mebbak)\0*.mebbak\0所有文件\0*.*\0";
        ofn.lpstrFile = buf;
        ofn.nMaxFile = MAX_PATH;
        ofn.lpstrDefExt = L"mebbak";
        ofn.Flags = OFN_OVERWRITEPROMPT | OFN_PATHMUSTEXIST;
        ofn.lpstrTitle = L"备份全部配置与数据";
        if (!GetSaveFileNameW(&ofn)) { CfgReport("cfg_result", false, "已取消备份"); return; }
        outPath = buf;
    }
    // 1) 快照数据库到临时文件
    std::wstring tmpDb = outPath + L".dbtmp";
    if (!DbSnapshotTo(tmpDb)) {
        CfgReport("cfg_result", false, "数据库快照失败（VACUUM INTO）：请确认磁盘空间与权限");
        return;
    }
    std::string dbData = ReadWholeFile(tmpDb);
    ::DeleteFileW(tmpDb.c_str());
    if (dbData.empty()) { CfgReport("cfg_result", false, "数据库快照为空"); return; }
    std::string iniData = ReadWholeFile(IniPath());

    // 2) 统计各表行数（写进 manifest，恢复后可比对）
    Json counts = Json::makeObj();
    {
        std::wstring tmp2 = outPath + L".stmp";
        FILE* f = nullptr;
        if (_wfopen_s(&f, tmp2.c_str(), L"wb") == 0 && f) { fwrite(dbData.data(), 1, dbData.size(), f); fclose(f); }
        sqlite3* db = nullptr;
        if (sqlite3_open(u16to8(tmp2).c_str(), &db) == SQLITE_OK) {
            const char* tables[] = { "bookmarks", "keywords", "accounts", "posts", "alerts",
                                     "llm_channels", "agent_memories", "tasks", "ingest_stats" };
            for (const char* t : tables) {
                std::string q = std::string("select count(*) from ") + t;
                sqlite3_stmt* s = nullptr;
                if (sqlite3_prepare_v2(db, q.c_str(), -1, &s, nullptr) == SQLITE_OK && s) {
                    if (sqlite3_step(s) == SQLITE_ROW) counts.set(t, Json::makeNum((double)sqlite3_column_int(s, 0)));
                    sqlite3_finalize(s);
                }
            }
            sqlite3_close(db);
        }
        ::DeleteFileW(tmp2.c_str());
    }

    // 3) 写 manifest + 打包
    SYSTEMTIME st; GetLocalTime(&st);
    char iso[64];
    sprintf_s(iso, "%04d-%02d-%02dT%02d:%02d:%02d", st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond);
    Json man = Json::makeObj();
    man.set("app", Json::makeStr("MediaEyeBrowser"));
    man.set("format", Json::makeNum(1));
    man.set("created", Json::makeStr(iso));
    man.set("dbBytes", Json::makeNum((double)dbData.size()));
    man.set("iniBytes", Json::makeNum((double)iniData.size()));
    man.set("dbSha256", Json::makeStr(Sha256Hex(dbData)));
    man.set("iniSha256", Json::makeStr(Sha256Hex(iniData)));
    man.set("counts", counts);

    std::vector<std::pair<std::string, std::string>> entries;
    entries.push_back(std::make_pair(std::string("manifest.json"), man.dump()));
    entries.push_back(std::make_pair(std::string("mediaeye.db"), dbData));
    entries.push_back(std::make_pair(std::string("mediaeye.ini"), iniData));
    if (!ZipStoreWrite(outPath, entries)) {
        CfgReport("cfg_result", false, "写入备份文件失败（路径不可写？）");
        return;
    }
    std::string msg = "备份完成：" + u16to8(outPath) + "（" +
                      std::to_string((dbData.size() + iniData.size()) / 1024) + " KB，含数据库与全部设置）";
    CfgLog("[INFO] " + msg);
    CfgReport("cfg_result", true, msg, u16to8(outPath));
}

static void CfgRestore(const std::string& wantPath) {
    std::wstring inPath;
    if (!wantPath.empty()) {
        inPath = u8to16(wantPath);
    } else {
        wchar_t buf[MAX_PATH] = {};
        OPENFILENAMEW ofn = { sizeof(ofn) };
        ofn.hwndOwner = g_hwnd;
        ofn.lpstrFilter = L"MediaEye 备份 (*.mebbak)\0*.mebbak\0所有文件\0*.*\0";
        ofn.lpstrFile = buf;
        ofn.nMaxFile = MAX_PATH;
        ofn.Flags = OFN_FILEMUSTEXIST | OFN_PATHMUSTEXIST;
        ofn.lpstrTitle = L"恢复全部配置与数据";
        if (!GetOpenFileNameW(&ofn)) { CfgReport("cfg_result", false, "已取消恢复"); return; }
        inPath = buf;
    }
    if (::GetFileAttributesW(inPath.c_str()) == INVALID_FILE_ATTRIBUTES) {
        CfgReport("cfg_result", false, "备份文件不存在"); return;
    }
    std::vector<std::pair<std::string, std::string>> ents;
    if (!ZipStoreRead(inPath, ents)) { CfgReport("cfg_result", false, "备份文件损坏或格式不支持（需 .mebbak）"); return; }
    std::string manRaw, dbData, iniData;
    for (auto& e : ents) {
        if (e.first == "manifest.json") manRaw = e.second;
        else if (e.first == "mediaeye.db") dbData = e.second;
        else if (e.first == "mediaeye.ini") iniData = e.second;
    }
    if (manRaw.empty() || dbData.empty()) { CfgReport("cfg_result", false, "备份缺少 manifest 或数据库"); return; }
    Json man = Json::parse(manRaw);
    if (man.type != Json::OBJ) { CfgReport("cfg_result", false, "manifest 解析失败"); return; }
    std::string wantDb = (man.get("dbSha256") && man.get("dbSha256")->type == Json::STR) ? man.get("dbSha256")->str : "";
    if (!wantDb.empty() && Sha256Hex(dbData) != wantDb) {
        CfgReport("cfg_result", false, "数据库校验失败（SHA256 不符），已中止恢复"); return;
    }
    std::string cntText;
    if (const Json* c = man.get("counts")) {
        if (c->type == Json::OBJ) {
            for (auto& kv : c->obj)
                if (kv.second.type == Json::NUM) cntText += kv.first + "=" + std::to_string((long long)kv.second.num) + " ";
        }
    }
    std::string msgText = "将恢复备份中的全部数据与设置：\r\n\r\n" + cntText + "\r\n\r\n" +
                          "当前数据会先自动备份到 backup\\pre_restore_*，然后关闭程序并重启完成恢复。\r\n\r\n继续？";
    if (MessageBoxW(g_hwnd, u8to16(msgText).c_str(), L"恢复全部配置与数据",
                    MB_ICONWARNING | MB_YESNO | MB_DEFBUTTON2) != IDYES) {
        CfgReport("cfg_result", false, "已取消恢复"); return;
    }
    // 1) 安全备份当前数据
    SYSTEMTIME st; GetLocalTime(&st);
    wchar_t safe[MAX_PATH];
    swprintf_s(safe, L"%sbackup\\pre_restore_%04d%02d%02d_%02d%02d%02d",
               AppDir().c_str(), st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond);
    CreateDirectoryW((AppDir() + L"backup").c_str(), nullptr);
    CreateDirectoryW(safe, nullptr);
    std::wstring safeDir = safe;
    ::CopyFileW((AppDir() + L"mediaeye.db").c_str(), (safeDir + L"\\mediaeye.db").c_str(), FALSE);
    ::CopyFileW(IniPath().c_str(), (safeDir + L"\\mediaeye.ini").c_str(), FALSE);

    // 2) 落盘待替换文件 + 批处理（关程序后替换并重启）
    std::wstring stage = AppDir() + L".restore";
    CreateDirectoryW(stage.c_str(), nullptr);
    auto writeFile = [&](const std::wstring& p, const std::string& d) {
        FILE* f = nullptr;
        if (_wfopen_s(&f, p.c_str(), L"wb") == 0 && f) { fwrite(d.data(), 1, d.size(), f); fclose(f); return true; }
        return false;
    };
    if (!writeFile(stage + L"\\mediaeye.db", dbData) || !writeFile(stage + L"\\mediaeye.ini", iniData)) {
        CfgReport("cfg_result", false, "写入临时文件失败（磁盘空间/权限）"); return;
    }
    std::wstring bat = AppDir() + L"_do_restore.cmd";
    {
        std::wstring b;
        b += L"@echo off\r\n";
        b += L"ping -n 3 127.0.0.1 >nul\r\n";
        b += L"copy /y \"" + stage + L"\\mediaeye.db\" \"" + AppDir() + L"mediaeye.db\"\r\n";
        b += L"copy /y \"" + stage + L"\\mediaeye.ini\" \"" + IniPath() + L"\"\r\n";
        b += L"rmdir /s /q \"" + stage + L"\"\r\n";
        b += L"start \"\" \"" + AppDir() + L"MediaEyeBrowser.exe\"\r\n";
        b += L"del /f /q \"%~f0\"\r\n";
        int need = WideCharToMultiByte(CP_ACP, 0, b.c_str(), (int)b.size(), nullptr, 0, nullptr, nullptr);
        std::string ab(need > 0 ? need : 0, 0);
        if (need > 0) WideCharToMultiByte(CP_ACP, 0, b.c_str(), (int)b.size(), &ab[0], need, nullptr, nullptr);
        FILE* f = nullptr;
        if (_wfopen_s(&f, bat.c_str(), L"wb") != 0 || !f) { CfgReport("cfg_result", false, "无法写入恢复脚本"); return; }
        fwrite(ab.data(), 1, ab.size(), f);                              // ANSI 批处理（cmd 直接可执行）
        fclose(f);
    }
    CfgLog("[INFO] 恢复已排程：" + u16to8(inPath) + " 安全备份=" + u16to8(safeDir));
    CfgReport("cfg_result", true, "恢复已开始：程序即将重启并载入备份（当前数据已存至 backup\\pre_restore_*）");
    ToastMsg("正在恢复全部配置，程序将自动重启…");
    Sleep(600);
    // 3) 启动批处理并退出（释放 SQLite 句柄）
    ShellExecuteW(nullptr, L"open", bat.c_str(), nullptr, AppDir().c_str(), SW_HIDE);
    PostMessageW(g_hwnd, WM_CLOSE, 0, 0);
}

'''

patch(MAIN, [
    # 1) 模块插入（放在 AlertBackupNow 定义之前）
    ("1 备份模块",
     'static int AlertBackupNow(const char* reason) {',
     CFG + 'static int AlertBackupNow(const char* reason) {', 1),

    # 2) 命令分发
    ("2 命令分发",
     '''    } else if (cmd == "backup_now") {''',
     '''    } else if (cmd == "cfg_backup") {
        CfgBackup(P("path"));                              // UI 线程：无 path 时弹保存对话框
    } else if (cmd == "cfg_restore") {
        CfgRestore(P("path"));                             // 含模态确认框 → 必须 UI 线程
    } else if (cmd == "backup_now") {''', 1),
])
print("[OK] main.cpp 应用 %d 处: %s" % (len(done), ", ".join(done)))
