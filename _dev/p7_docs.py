# -*- coding: utf-8 -*-
# p7_docs: 全文档同步至 v20260910c（A/B 两轮功能 + 05 构建 + README）
import io, os

BASE = r'D:\AIbrower\MediaEyeBrowser'
def load(p):
    s = open(p, encoding='utf-8').read()
    if '\r\n' in s:
        s = s.replace('\r\n', '\n')
    return s
def save(p, s):
    open(p, 'w', encoding='utf-8', newline='').write(s)
def rep(h, old, new, tag):
    assert h.count(old) == 1, 'anchor x%d: %s' % (h.count(old), tag)
    return h.replace(old, new)

print('01 ok (applied in prior run)')

# ---------------- 02 用户手册 ----------------
p = BASE + r'\docs\02-用户手册.md'
h = load(p)
h = rep(h, '## 7. 过滤词敏感词与预警',
           '## 7. 过滤词敏感词与预警\n\n> 敏感词已升级为**规则**：同词可为不同平台建多条规则（如「事故」抖音 Lv5 / 全平台 Lv3 / 微博 Lv2）；每条规则可**单独停用**；规则可设定**命中后预警等级 Lv1-5**（影响预警初始等级与是否推送）。\n> - 添加敏感词时选择「生效平台」（默认全部平台）与「命中等级」（默认 Lv3）\n> - 词条 chip 显示：词 + 平台徽章 + Lv 徽章 + 停用/启用 + ✎ 修改（平台/等级）+ ✕ 删除；停用词半透明不再命中\n> - 过滤词仍为全局（不分平台/等级），命中不入情报流', '02 kw intro')
h = rep(h, '输入词 → ＋ 添加；chips 上 ✕ 删除。',
           '输入词 → ＋ 添加（敏感词可选手台/等级）；chips 上可停用/修改/删除。', '02 kw manage')
h = rep(h, '| 智能分析 | 情感统计（正面/中性/负面）+ 平台分布图（自动图表） |',
           '| 预警信息 | 手动添加预警（选平台）、表格管理（改/删/检索/分页）、勾选多行 **🤖 AI 批量研判**、AI研判/导出备份/导入备份 |\n| 智能分析 | 本地统计（总览/平台分布/情感占比/五级清单）+ **🧠 AI 智能分析**（全部预警 LLM 总览）+ **📅 生成今日摘要**（LLM 摘要当日预警并存入研判历史）+ **📄 导出报告**（Markdown，全部/今日）+ **AI 研判历史**（每次研判留痕，可删/清空） |\n| 监控设置 | 过滤词或广告链接库 + 敏感词规则库（分平台/等级/启停）+ **预警推送**（开关 + 最低推送等级）+ 运行指标 + 最近告警 |', '02 columns')
h = rep(h, '系统内置 **6 套主题**（3 深 3 浅）：',
           '系统内置 **20 套主题**（深色 6 款：曜石墨/深空蓝/暮紫幻/石墨青/酒红夜/咖啡夜；浅色 14 款：晴空蓝/暖阳米/薄荷晨/樱粉雾/丁香紫/海盐蓝/蜜橘/曜石白/暮山茶/春芽绿/青瓷/金盏/红梅/靛光）。系统设置 → 主题皮肤卡片点色卡即全局换肤：', '02 themes')
h = rep(h, '| 薄荷晨 | ☀️ 浅 | 薄荷绿晨光（当前默认） |',
           '| 薄荷晨 | ☀️ 浅 | 薄荷绿晨光 |\n| …（另 17 款） | | 见主题皮肤卡片实时预览 |', '02 theme table')
h = rep(h, '**Q8 为什么点 ✕ / 最小化程序还在？**\nA. 设计如此：✕ 与最小化都只是**驻留托盘**继续后台运行；请用托盘右键菜单「退出」结束程序。',
           '**Q8 为什么点 ✕ / 最小化程序还在？**\nA. 设计如此：✕ 与最小化都只是**驻留托盘**继续后台运行；请用托盘右键菜单「退出」结束程序。\n\n**Q9 AI 研判/摘要点了没反应？**\nA. 先到「系统设置 → 大模型」确认已填接口地址与 API Key 并点「测试连接」通过；研判/摘要为异步请求，数据量大或网络慢时需等待数秒至数十秒，期间按钮显示「研判中…/生成中…」。\n\n**Q10 没收到预警推送气泡？**\nA. ①「监控设置 → 预警推送」确认开关已开；②预警等级需 ≥ 设置的最低推送等级（默认 Lv3）；③程序驻留托盘时系统可能合并气泡，可调整最低等级观察。', '02 faq')
save(p, h)
print('02 ok')

# ---------------- 03 开发者指南 ----------------
p = BASE + r'\docs\03-开发者指南.md'
h = load(p)
h = rep(h, '**面板 → C++**（call(\'cmd\', params)，28 条）：',
           '**面板 → C++**（call(\'cmd\', params)，40 条）：', '03 count')
h = rep(h, '`alert_add|update|del` / `kw_list|add|del` / `theme_set`',
           '`alert_add|update|del` / `kw_list|add|del|update` / `theme_set` / `notify_set`（预警推送开关+最低等级）\n`ai_judge`(单条) / `ai_judge_batch`(勾选批量) / `ai_analyze`(全量智能分析) / `daily_summary`(今日摘要) / `judge_log_list|del|clear`(研判历史) / `report_export`(Markdown 报告) / `llm_set` / `llm_test`', '03 bridge')
h = rep(h, '**C++ → 面板**：SendPanel(type, data) → 面板 `d.type` 分支：`init`（全量状态）/`refresh`（增量）/`posts`（新情报）/`browse`（浏览状态文本）/`alert`（新预警）/`bm_prefill`（Ctrl+D 预填）/`bm_edit`/`kw`（词库列表）。',
           '**C++ → 面板**：SendPanel(type, data) → 面板 `d.type` 分支：`init`/`refresh`/`posts`/`browse`/`kw`/`toast`/`ai_gate_state`（门卫状态条）/`ai_analysis`/`judge_log`（研判历史）/`ai_batch`（批量研判进度）/`daily_done`（每日摘要结果）/`bm_icons`/`bm_prefill`/`bm_edit`。\n> ⚠ 载荷统一为 `{type, data:{...}}`：面板 handler 一律读 `d.data.xxx`（toast/browse/ai_gate_state 曾按扁平读 `d.msg/d.txt` 导致 toast 空白，已修）。', '03 out')
h = rep(h, '| 6091 | 右栏收缩开关 |', '| 6091 | 右栏收缩开关 |\n| 6092 | 预警区标题行（cap） |\n| 6093 | 信息流标题行「AI过滤」勾选（g_aiFilter） |\n| 6094 | 预警区「AI研判」勾选（g_aiJudge，**创建即存全局 g_alertJudge**） |', '03 ids')
h = rep(h, '## 7. 已知限制与注意事项',
           '## 6.5 AI/词库/推送扩展速查\n- LLM kind：1 过滤 / 2 单条研判 / 3 智能分析 / 4 测试 / 5 入库门卫(ALERTGATE) / 6 批量研判 / 7 每日摘要；完成一律 `PostMessage(WM_APP_LLM_DONE)` 主线程分发（LlmTakeResult 一次取走）。\n- 批量研判队列：g_batchQ ≤10 条/批 + 60s 看门狗；**失败不写回不落痕**（原值保留可重试）；落库走 updateAlertJudge + JudgeLogWrite。\n- 研判留痕统一入口 `JudgeLogWrite(alertId, pl, ti, senti, sev, note)`（model=g_llmModel）；alertId=0 = 每日摘要。\n- 敏感词规则字段在 Kw 结构：platform（\'\'=全部）、sev(1-5)、enabled；采集命中把规则等级带入门卫（AiGateItem.kwSev），LLM 无返回时回退该等级。\n- 预警推送：NotifyAlert(pl,ti,sev) 登记 → ID_TIP_TIMER 400ms 拍里 FlushAlertNotify 聚合发 NIF_INFO 气泡 + MessageBeep；阈值 g_notifyOn/g_notifyMin（ini alert_notify/alert_notify_min）。\n- keywords 表已去 word UNIQUE（同词多平台）：加词判重键 = (word,type,platform)。\n\n## 7. 已知限制与注意事项', '03 extra')
save(p, h)
print('03 ok')

# ---------------- 04 数据与存储 ----------------
p = BASE + r'\docs\04-数据与存储.md'
h = load(p)
h = rep(h, '**alerts —— 预警信息（= 用户所称"敏感信息表"）**\n```sql\nCREATE TABLE alerts(id INTEGER PRIMARY KEY AUTOINCREMENT,\n  platform TEXT, title TEXT, author TEXT,\n  sentiment TEXT, note TEXT, time TEXT,\n  url TEXT);      -- 来源链接（敏感词命中自动带，可单击新标签打开）\n```\n> 旧库升级：alerts 缺 url 列时启动自动 `ALTER TABLE alerts ADD COLUMN url TEXT`（PRAGMA table_info 检测）',
           '**alerts —— 预警信息（= 用户所称"敏感信息表"）**\n```sql\nCREATE TABLE alerts(id INTEGER PRIMARY KEY AUTOINCREMENT,\n  platform TEXT, title TEXT, author TEXT,\n  sentiment TEXT, note TEXT, time TEXT,\n  url TEXT,      -- 来源链接（敏感词命中自动带，可单击新标签打开）\n  severity INTEGER DEFAULT 3);  -- 五级严重度 1-5（AI 研判写入；默认 3）\n```\n> 旧库升级：缺 url / severity 列时启动自动 ALTER 补齐（PRAGMA table_info 检测）\n\n**judge_log —— AI 研判历史（留痕表）**\n```sql\nCREATE TABLE judge_log(id INTEGER PRIMARY KEY AUTOINCREMENT,\n  alert_id INTEGER DEFAULT 0,   -- 关联预警 id；0=非单条（每日摘要）\n  platform TEXT, title TEXT, sentiment TEXT,\n  severity INTEGER DEFAULT 0,   -- 五级 1-5（摘要=0）\n  note TEXT, model TEXT, created_at TEXT);\n```\n- 写入时机：单条 ai_judge / 批量研判 / 入库门卫研判（keep 命中）成功回写后、每日摘要生成后；model = 当前 g_llmModel\n- 面板「智能分析 → AI 研判历史」最多展示最近 100 条，可单删/清空', '04 alerts')
h = rep(h, "**keywords —— 词库**\n```sql\nCREATE TABLE keywords(id INTEGER PRIMARY KEY AUTOINCREMENT,\n  word TEXT UNIQUE, type TEXT DEFAULT 'filter', ctime TEXT);\n-- type: filter=过滤词或广告链接（命中不入情报流）/ sensitive=敏感词（命中入流+入预警）\n```",
           "**keywords —— 词库（v20260910c 升级为规则表）**\n```sql\nCREATE TABLE keywords(id INTEGER PRIMARY KEY AUTOINCREMENT,\n  word TEXT, type TEXT DEFAULT 'filter',\n  platform TEXT DEFAULT '',  -- 生效平台；''=全部平台（仅 sensitive 使用）\n  sev INTEGER DEFAULT 3,     -- 敏感词命中预警等级 1-5\n  enabled INTEGER DEFAULT 1, -- 规则启用/停用\n  ctime TEXT);\n-- type: filter=过滤词或广告链接（全局）/ sensitive=敏感词规则（分平台+等级+开关）\n```\n- 旧库自动迁移：去 word UNIQUE（重建表）→ 同词可为多平台建多条规则；去重键 = (word, type, platform)\n- 采集命中敏感词时按规则等级定预警初始等级；命中停用词 / 非本平台规则不触发", '04 keywords')
h = rep(h, '| theme | 主题索引 0–5 | theme=5（薄荷晨） |',
           '| theme | 主题索引 0–19（20 套） | theme=11 |', '04 ini theme')
h = rep(h, '| browse_readsec | 停读基准秒 | 4 |',
           '| browse_readsec | 停读基准秒 | 4 |\n| stream_enabled | 信息流获取总开关 0/1 | 1 |\n| stream_aifilter | 信息流 AI 过滤（g_aiFilter）0/1 | 0 |\n| ai_judge | AI 研判门卫（g_aiJudge）0/1 | 0 |\n| llm_base / llm_model / llm_key | OpenAI 兼容接口地址 / 模型 / 密钥（明文） | https://api.deepseek.com/v1 |\n| llm_prompt / llm_filter_prompt | 智能分析提示词 / AI 过滤提示词 | 内置默认 |\n| default_tab | 新标签默认网址（空=空白） | https://… |\n| alert_notify | 预警推送开关 0/1（托盘气泡+提示音） | 1 |\n| alert_notify_min | 预警推送最低等级 1-5 | 3 |', '04 ini keys')
h = rep(h, '→ posts 入库（真新增才继续）\n   → 若命中敏感词 → alerts 入库（platform/title/url/note=\'敏感词命中\'）',
           '→ posts 入库（真新增才继续）\n   → 若命中敏感词（规则启用 + 平台匹配）→ 门卫：ai_judge 开启则先交 LLM 研判（keep 才入库，等级=LLM 或规则 sev）否则按规则等级直接入库（platform/title/url/note）\n   → 入库成功 → 若等级 ≥ alert_notify_min 触发托盘气泡+提示音（1s 聚合）', '04 lifecycle')
save(p, h)
print('04 ok')

# ---------------- 05 构建部署与测试 ----------------
p = BASE + r'\docs\05-构建部署与测试.md'
h = load(p)
h = rep(h, '| 编译 OK 但面板旧 | panel.html 改动后 bump 面板 URL `?v=20260903x` |',
           '| 编译 OK 但面板旧 | panel.html 改动后 bump 面板 URL `?v=20260910x`（当前 v20260910c） |', '05 bump')
h = rep(h, '- [ ] 6 套主题点切即时生效；重启保持',
           '- [ ] 20 套主题点切即时生效；重启保持（ini theme=0-19）', '05 theme')
h = rep(h, '### 词库与预警\n- [ ] 加过滤词 → 含该词内容不再入流（新采集）\n- [ ] 加敏感词 → 新命中条目进情报流 + ⚠ 预警自动出现（alerts.url 非空）\n- [ ] 情报流/预警列表**单击带链接条目 → 新标签打开原文**',
           '### 词库与预警\n- [ ] 加过滤词 → 含该词内容不再入流（新采集）\n- [ ] 加敏感词（含分平台规则）→ 新命中条目进情报流 + ⚠ 预警自动出现（alerts.url 非空；等级=规则 Lv）\n- [ ] 停用词/非本平台规则不命中；同词多平台规则互不干扰\n- [ ] 情报流/预警列表**单击带链接条目 → 新标签打开原文**\n\n### AI 研判与推送\n- [ ] 预警行「AI研判」→ 完成后情感/等级/备注更新且 judge_log +1（含 model）\n- [ ] 勾选多行 → 批量研判逐条回写 + 留痕；LLM 失败不落库可重试\n- [ ] 智能分析 →「生成今日摘要」→ aiOut 出文本且 judge_log 落 alert_id=0 摘要\n- [ ] 「导出报告」→ 系统另存为 .md（等级/平台/情感分布 + 明细，UTF-8 BOM）\n- [ ] 手动添加预警（≥最低推送等级）→ 托盘气泡 + 提示音（1s 聚合多条）\n- [ ] 系统设置 → 大模型「测试连接」通过后各 AI 功能可用', '05 checklist')
h = rep(h, '## 6. 备份与版本',
           '## 5.5 QA 报告\n- 历次功能轮 QA 报告见 `tests/reports/`（如 2026-09-09_qa_AB.md：A/B 功能 E2E 实测 + 数据灾难复盘）\n\n## 6. 备份与版本', '05 qa')
save(p, h)
print('05 ok')

# ---------------- README ----------------
p = BASE + r'\README.md'
h = load(p)
h = rep(h, '> 文档版本：v1.0（2026-09-03）· 代码行数：main.cpp ≈2900 / core.cpp ≈860 / panel.html ≈870',
           '> 文档版本：v1.1（2026-09-10，同步至代码 v20260910c）· 代码行数：main.cpp ≈5900 / core.cpp ≈1150 / panel.html ≈1400', 'readme ver')
h = rep(h, '| 预警与任务 | 预警信息库增删改查；定时任务到点自动拟人浏览一轮 |',
           '| 预警与任务 | 预警信息库增删改查；**AI 研判**（单条/批量/入库门卫/每日摘要/智能分析，全部留痕可查）；**预警托盘推送**（等级阈值可配）；定时任务到点自动拟人浏览一轮 |', 'readme table')
h = rep(h, '| 工作台面板 | 平台首页/预警/账号/任务/分析/监控设置/收藏/系统设置 八栏目 |',
           '| 工作台面板 | 平台首页/预警/账号/任务/分析/监控设置/收藏/历史/系统设置 九栏目 |\n| 词库规则 | 敏感词**分平台 + 命中等级 + 启停**（同词多平台并存）；过滤词全局 |', 'readme table2')
h = rep(h, '## 最近更新要点（2026-09-03）',
           '## 最近更新要点（2026-09-10，v20260910c）\n\n1. **AI 研判深化**：预警行单条研判、表格勾选**批量研判**（≤10/批+看门狗，失败可重试）、入库门卫研判——全部写入 **judge_log 研判历史**（智能分析页历史卡，可删/清空）；智能分析页新增「📅 生成今日摘要」（LLM 当日总览，入历史）与「📄 导出报告」（全部/今日 Markdown：等级/平台/情感分布+明细）\n2. **预警推送**：新预警按等级（默认 ≥Lv3，可配）→ 系统托盘气泡 + 提示音，1 秒内多条自动聚合\n3. **敏感词规则化**：同词多平台（如 事故=抖音 Lv5 / 全平台 Lv3）、命中预警等级、单条停用；词条 chip 可视化编辑；词库表自动迁移\n4. 修复面板 toast/browse/门卫状态条消息读取（SendPanel 载荷为 {type,data}，统一读 d.data.*）\n5. 数据事故复盘：SQLite 重建须保留原始 DDL 主键（PRAGMA 拼表会丢 PK 致按 id 操作静默失效）——详见 tests/reports/2026-09-09_qa_AB.md\n\n## 最近更新要点（2026-09-03）', 'readme news')
save(p, h)
print('README ok')
print('ALL DOCS SYNCED')
