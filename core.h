// MediaEye C++ 原生核心：存储(SQLite) / 采集 / 分析 / 账号 / 任务 / 统计
#pragma once
#ifndef MEDIAEYE_CORE_H
#define MEDIAEYE_CORE_H

#include <string>
#include <vector>
#include <map>
#include <mutex>

struct Post {
    int id = 0;
    std::string platform, title, author, url, content, sentiment, category, time;
};

struct Account {
    int id = 0;
    std::string platform, phone, nickname, status;
    std::string cookieExp;    // 登录 Cookie 到期日（YYYY-MM-DD，空=会话级/未知）
    int cookieDays = -1;      // 距到期天数（-1=未知，0=已过期）
};

struct Task {
    int id = 0;
    std::string name, platform, mode, keyword;
    int interval = 900;
    bool enabled = true;
    int count = 0;
    long long lastRun = 0;
};

struct Bookmark {
    int id = 0;
    std::string name, url, platform;
    int sort = 0;
    int parentId = 0;      // 父文件夹 id（0=根级）
    bool isFolder = false; // 是否为文件夹（子收藏夹）
};

// 采集成功率（平台 × 通道 × 当日；seen=平台给出条数，stored=实际入库，rejected=质量闸门拒收）
struct IngestRate {
    std::string platform, source;
    int seen = 0, stored = 0, rejected = 0, dupe = 0;
};

struct Alert {
    int id = 0;
    std::string platform, title, author, sentiment, note, time;
    std::string url;  // 来源链接（可新标签打开）
    std::string content;  // 全文（可选，缺省按 url 回溯 posts）
    int severity = 3;  // 五级严重度 1-5（AI 研判写入；默认 3 级）
};

// AI 研判历史（judge_log：单条/批量/门卫研判留痕 + 每日摘要）
struct JudgeLog {
    int id = 0;
    int alertId = 0;      // 关联预警 id；0=非单条预警（如每日摘要）
    std::string platform, title, sentiment, note, model, time;
    int severity = 0;     // 五级 1-5（摘要类记录=0）
};

struct Kw {
    int id = 0;
    std::string word, type;  // type: filter(过滤词) / sensitive(敏感词)
    std::string platform;    // 生效平台（''=全部平台）；仅 sensitive 规则使用
    int sev = 3;             // 命中后预警等级 1-5（敏感词规则）
    bool enabled = true;     // 规则启用开关
};

// 敏感词/过滤词「规则表达式」：';' = 与（全部满足），'|' = 或（任一满足，优先级低于与），前缀 '!' = 非（不得出现）
// 全角 ；｜！，、 自动归一为半角；组件内允许混用，例："军演;!招聘"、"演习|演练;伤亡"
std::string KwRuleNormalize(const std::string& raw);
bool KwRuleMatch(const std::string& rule, const std::string& text);

struct HistoryItem {
    int id = 0;
    std::string url, title, platform;
    std::string time;  // "2026-09-04 10:30:00"
};

// 极简 JSON（值 + 解析 + 生成）
struct Json {
    enum Type { NUL, BOOL, NUM, STR, ARR, OBJ } type = NUL;
    bool b = false;
    double num = 0;
    std::string str;
    std::vector<Json> arr;
    std::vector<std::pair<std::string, Json>> obj;

    static Json parse(const std::string& s);
    std::string dump() const;
    const Json* get(const std::string& k) const;
    static Json makeStr(const std::string& v);
    static Json makeNum(double v);
    static Json makeBool(bool v);
    static Json makeArr();
    static Json makeObj();
    void set(const std::string& k, Json v);
    void push(Json v);
};

class AppCore {
public:
    static AppCore& inst();

    bool init(const std::string& dbPath);
    void close();

    // ---- 存储 ----
    // 全文累积：同标题+链接只保留一条，新文本追加到 content（块级去重）
    bool appendContent(const std::string& platform, const std::string& title,
                       const std::string& url, const std::string& block, int* outId = nullptr, bool* wasNew = nullptr);   // wasNew: true=真新增，false=命中已有记录（去重）
    std::string postContentById(int id);
    std::string postContentByUrl(const std::string& url);
    bool addPost(const std::string& platform, const std::string& title, const std::string& author,
                 const std::string& url, const std::string& content, const std::string& timeStr);  // 返回是否真正插入(去重忽略=false)
    std::vector<Post> search(const std::string& kw, const std::string& platform, const std::string& sent, int limit);
    void loadRecentStream(int limit = 200);   // 启动时把最近入库信息载入实时流缓冲（否则重启后右栏实时信息为空）
    std::vector<Post> listPostsPaged(int page, int size, int& total, const std::string& kw = "");  // 工作台实时信息分页
    std::vector<Post> findPostsByIds(const std::vector<int>& ids);   // 按 id 取条目（加入预警等）
    bool delPost(int id);                     // 删除单条实时信息
    bool alertExists(const std::string& url, const std::string& title);  // 是否已在预警列表（界面标记）
    int countAll();
    int countToday();
    int normalizePlatforms();   // 历史数据平台规范化（幂等）
    std::vector<std::pair<std::string, int>> platformDist();
    int countSentiment(const std::string& s);

    // ---- 账号 ----
    std::vector<Account> listAccounts();
    bool setAccountStatusByPlatform(const std::string& platform, const std::string& status);
    bool setAccountCookieInfo(const std::string& platform, const std::string& exp, int days);
    // 采集成功率埋点：kind = seen | stored | rejected
    std::string lastIngestReason();   // 最近一次 appendContent 拒收原因（诊断用）
    void bumpIngest(const std::string& platform, const std::string& source, const char* kind);
    std::vector<IngestRate> listIngestRates(bool todayOnly = true);

    bool addAccount(const std::string& platform, const std::string& phone, const std::string& nickname, const std::string& cookie);
    bool delAccount(int id);
    std::string syncChromeCookies();  // 复制 Chrome 登录态文件，返回执行结果描述  // 复制本机 Chrome 登录态文件到应用目录

    // ---- 任务 ----
    std::vector<Task> listTasks();
    int createTask(const std::string& name, const std::string& platform, const std::string& mode,
                   const std::string& keyword, int interval);
    bool delTask(int id);
    bool toggleTask(int id);
    void runTask(int id);
    void taskTick();  // 定时检查到期任务

    // ---- 收藏夹 ----
    std::vector<Bookmark> listBookmarks();
    int addBookmark(const std::string& name, const std::string& url, const std::string& platform, int parentId = 0);
    bool updateBookmark(int id, const std::string& name, const std::string& url, const std::string& platform);
    bool delBookmark(int id);            // 删收藏；若为文件夹则级联删子项
    int copyBookmark(int id);            // 复制收藏（名称加"副本"）
    int addFolder(const std::string& name, int parentId = 0);       // 新建子收藏夹
    bool renameBookmark(int id, const std::string& name);           // 重命名（文件夹/收藏通用）
    bool moveBookmark(int id, int newSort, int newParentId = -1);   // 拖动排序/移入文件夹

    // ---- 预警信息 ----
    std::vector<Alert> listAlerts();
    int addAlert(const std::string& platform, const std::string& title, const std::string& author,
                 const std::string& sentiment, const std::string& note, const std::string& url = "", int severity = 3);
    bool updateAlert(int id, const std::string& title, const std::string& note);  // 修改
    bool updateAlertJudge(int id, const std::string& sentiment, const std::string& note, int severity);  // AI 研判回写
    bool updateAlertUrl(int id, const std::string& url);  // 修改/补充链接
    bool delAlert(int id);
    void clearAlerts();  // 一键清空全部预警

    // ---- AI 研判历史（judge_log） ----
    std::vector<JudgeLog> listJudgeLogs(int limit = 100);
    int addJudgeLog(int alertId, const std::string& platform, const std::string& title,
                    const std::string& sentiment, int severity, const std::string& note,
                    const std::string& model);
    bool delJudgeLog(int id);
    void clearJudgeLogs();

    // ---- 浏览历史 ----
    std::vector<HistoryItem> listHistory(int limit = 200);
    int addHistory(const std::string& url, const std::string& title, const std::string& platform);
    bool delHistory(int id);
    void clearHistory();  // 清空全部历史

    // ---- 大模型渠道（多渠道；API Key 用 DPAPI 加密入库）----
    struct LlmChannel {
        int id = 0;
        std::string name, base, key, model, models;   // key = 解密后的明文；models = 逗号分隔缓存
        bool isDefault = false;
    };
    std::vector<LlmChannel> listLlmChannels();                 // key 已解密（仅内存）
    int  saveLlmChannel(int id, const std::string& name, const std::string& base,
                        const std::string& key, const std::string& model,
                        const std::string& models);            // id<=0 新建；key 为空表示不修改
    bool delLlmChannel(int id);
    bool setDefaultLlmChannel(int id);
    LlmChannel defaultLlmChannel();                            // 无默认则返回 id=0

    // ---- 词库（过滤词 / 敏感词）----
    std::vector<Kw> listKeywords();
    int seedMilitaryKeywords();   // 预置涉军敏感词库（幂等：已存在的跳过），返回新增条数
    bool addKeyword(const std::string& word, const std::string& type,
                    const std::string& platform = "", int sev = 3);
    bool delKeyword(int id);
    bool kwSetPlatform(int id, const std::string& platform);  // 敏感词分平台（''=全部平台）
    bool kwSetSev(int id, int sev);                           // 命中预警等级 1-5
    bool kwSetEnabled(int id, bool on);                       // 规则启用/停用
    bool kwHit(const std::string& text, const std::string& type);  // 文本是否命中该类词

    // ---- 指标 ----
    void noteRun(bool ok, int items);
    void clearPosts();  // 清空全部采集数据
    int runs() { return m_runs; }
    int runOk() { return m_runOk; }
    int runFail() { return m_runs - m_runOk; }

    // ---- 分析 ----
    std::string analyzeSentiment(const std::string& text);
    std::string classify(const std::string& text);

    // ---- 浏览状态 ----
    std::string activePlatform;       // 当前浏览的平台标签（采集归类用）
    std::vector<Post> streamBuf;      // 实时流（内存 2000 条滚动窗口；DB 全量不设限）
    int streamMax = 2000;
    int dueTaskId = 0;                // taskTick 发现的到期任务
    bool schedArmed = false;          // 调度器已"重新计时"（程序启动后首次巡检不执行任务，仅把 last_run 重置为启动时刻）

    // ---- 行为参数 ----
    bool storePosts = false;  // 实时情报流是否写入数据库（默认仅内存流；采集任务执行时置真）

private:
    AppCore() = default;
    struct Impl;
    Impl* m = nullptr;
    int m_runs = 0, m_runOk = 0;
};

// 平台 URL 映射
std::string platformHomeUrl(const std::string& platform);
// UTF-8 <-> UTF-16
// 平台识别（域名 → 平台 id / 中文名），main 与 core 共用同一张表
std::string  PlatformFromUrl(const std::string& url);
std::string  PlatGuess(const std::string& url);
std::wstring PlatZh(const std::string& platformId);

std::wstring u8to16(const std::string& s);
std::string u16to8(const std::wstring& s);

// —— 通用设施（实现留在 main.cpp；声明在此以便其他编译单元复用）——
std::string IniGetLine(const char* key);            // 读取 mediaeye.ini 的 key=value
void        IniSetLine(const char* key, const std::string& val);
void        MobileDebug(const char* s);             // 追加诊断日志（自动轮转）

// —— 凭据加密（DPAPI）：accounts.cookie 落库前密封，读取时透明解密 ——
std::string DpapiSeal(const std::string& plain);
std::string DpapiOpen(const std::string& stored);

#endif
