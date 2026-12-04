# -*- coding: utf-8 -*-
"""p300: 平台首页「使用说明」全面更新（18 条 / 4 组）+ 译图标提示文案修正"""
import io, sys

PNL = r"D:\AIbrower\MediaEyeBrowser\panel\panel.html"
MAIN = r"D:\AIbrower\MediaEyeBrowser\main.cpp"
done = []


def patch(path, edits):
    s = io.open(path, encoding="utf-8", newline="").read()
    for tag, old, new, cnt in edits:
        n = s.count(old)
        if n != cnt:
            print("[FAIL] %s/%s 期望 %d 实际 %d\n  %r" % (path.split("\\")[-1], tag, cnt, n, old[:130]))
            sys.exit(1)
        s = s.replace(old, new, cnt)
        done.append(tag)
    io.open(path, "w", encoding="utf-8", newline="").write(s)


HELP = '''      <div class="help help-c">
        <p class="help-h">浏览器</p>
        <p><b>打开网站</b>：点顶部收藏栏的网站按钮；或点标签栏「＋」新建空白标签，在地址栏输入网址回车（Ctrl+L 直接聚焦地址栏并全选）。</p>
        <p><b>标签操作</b>：Ctrl+T 新建、Ctrl+W 关闭、Ctrl+R 刷新；中键点标签直接关闭，右键弹出标签菜单（复制网址 / 关闭其他 / 关闭右侧），按住标签左右拖拽可换位；鼠标停在标签上会显示完整标题与网址。</p>
        <p><b>我的收藏</b>：收藏栏点击即打开，右键有「打开 / 新标签打开 / 编辑 / 删除」，中键后台新标签；点「☆ 管理」进入收藏管理器，可建文件夹、拖拽调整层级、导入导出。</p>
        <p><b>网页保存</b>：地址栏右侧 💾 保存整页为 MHTML、📷 截取可视区域为 PNG（均弹系统"另存为"），📥 打开下载管理。</p>
        <p><b>一键整页翻译</b>：点工具栏「译」图标即开关整页翻译；开启后打开外文页面自动整页译成中文，中文页面自动跳过（右下气泡显示段数与耗时）。<b>右键「译」图标</b>进入翻译设置，可在「本地离线引擎」与「大模型渠道」之间切换——大模型按每批 10 段合并调用、3 路并发、10 QPS 限流，不可用时自动回退本地并在气泡里标注。</p>

        <p class="help-h">采集与预警</p>
        <p><b>实时信息</b>：右侧边栏随当前标签页滚动实时显示标题与正文并逐条入库；悬停条目看原文网址，单击带链接条目新开标签打开原文，右键可「添加预警 / 网址加入过滤 / 标题加入过滤」。</p>
        <p><b>预警信息</b>：含敏感词的采集内容自动进入「预警信息」栏目与右侧 ⚠ 列表；可改标题、移出或删除，支持检索、导出/导入备份，勾选多行可 🤖 AI 批量研判。</p>
        <p><b>快捷刷短视频（自动刷屏）</b>：先打开抖音 / 快手 / B站 / 小红书等目标页，点右栏「开始刷屏」（或「自动键鼠」栏目「▶ 开始刷屏」）即按「间隔±抖动」自动下滑并持续采集，再点一次停止。间隔 / 抖动 / 单次滚动 / 时长在「自动键鼠」里设，时长填 0 = 不限时。</p>
        <p><b>自动键鼠 · 鼠标大师脚本</b>：脚本支持新建 / 重命名 / 删除；点「编辑」进入<b>动作编辑器</b>逐步设置动作（移动 / 单击 / 双击 / 右键 / 滚轮 / 按键 / 输入文本 / 等待 / 打开网址）及坐标、延时、时长，可上下移、复制、删除；「▶ 在当前标签试运行」用真实输入事件回放，随时可停。脚本与 tools/MouseDash 共用同一份文件。</p>

        <p class="help-h">账号与任务</p>
        <p><b>账号中心</b>：集中管理各平台账号与 Chrome 登录态，支持打开平台首页去登录、登录后自动复检并同步 Cookie。</p>
        <p><b>任务中心</b>：按关键词建定时任务，到点自动打开平台首页（或按关键词搜索），逐屏下滑采集并实时入库；任务状态、命中条数在列表里可查。</p>

        <p class="help-h">设置与数据</p>
        <p><b>翻译引擎</b>：本页可做<b>左右对照翻译</b>（左原文右译文），与浏览器整页翻译共用同一引擎；此处翻译不写库、不留痕。本地引擎需工具栏「译」图标已启动服务（127.0.0.1:18460）。</p>
        <p><b>模型渠道</b>：配置多个 OpenAI 兼容渠道（地址 / 密钥 / 模型），可一键获取模型列表并设默认渠道；整页翻译、对照翻译与 AI 研判都走默认渠道。</p>
        <p><b>监控设置</b>：词库治理（普通词 / 敏感词分级）、预警推送、运行指标查看。</p>
        <p><b>系统设置 · 存储 / 预警自动备份</b>：只备份预警信息（实时信息是流水，不备份）；可设启用、间隔小时、保留份数，也能「立即备份」并打开备份目录。恢复用预警栏目的「⬆ 导入备份」。</p>
        <p><b>系统设置 · 存储 / 完整配置备份 · 恢复</b>：一键打包<b>全部数据与设置</b>——收藏、关键词、账号、帖子、预警、模型渠道以及主题等所有选项，存成单个 <code>.mebbak</code> 文件（内含 manifest 校验清单，可用 7-Zip 打开核对，5MB 库约 210KB）。恢复前会自动校验 SHA256 与数据库完整性，并把当前数据整份存到 <code>backup\\pre_restore_时间</code>，随后自动重启载入备份。</p>
        <p><b>采集概览</b>：累计 / 今日采集、正负中性分布、覆盖平台数在<b>打开本页时</b>统计一次，也可点「🔄 立即刷新」；不在其他栏目后台轮询，减少数据库压力。</p>
        <p><b>主题皮肤</b>：深色 6 套 + 浅色 14 套 + 跟随浏览器 1 套（共 21 套），在「系统设置」一键切换，重启记忆。</p>
      </div>'''

patch(PNL, [
    ("1 CSS",
     ".help-c p{font-size:13px;margin:3px 0}",
     ".help-c p{font-size:13px;margin:3px 0}\n"
     ".help-h{margin:12px 0 5px;font-size:12.5px;font-weight:700;color:var(--acc);"
     "letter-spacing:.03em;display:flex;align-items:center;gap:7px}\n"
     ".help-h::before{content:\"\";width:3px;height:12px;border-radius:2px;background:var(--acc);display:block}\n"
     ".help-h:first-child{margin-top:2px}", 1),

    ("2 标题计数",
     '<span class="dim" style="font-weight:400;font-size:12px">— 10 条要点，点下方展开/收起</span>',
     '<span class="dim" style="font-weight:400;font-size:12px">— 18 条要点 · 浏览器 / 采集与预警 / 账号与任务 / 设置与数据，点下方展开</span>', 1),
])

# 替换整个 help 区块
s = io.open(PNL, encoding="utf-8", newline="").read()
a = s.index('<summary>展开使用说明</summary>') + len('<summary>展开使用说明</summary>')
b = s.index('</div>\n      </details>', a)
s = s[:a] + "\n" + HELP + "\n      " + s[b:]
io.open(PNL, "w", encoding="utf-8", newline="").write(s)
done.append("3 help 内容")

patch(MAIN, [
    ("4 译图标提示",
     'else if (id == ID_BTN_TRANS) return g_trOn ? L"翻译：已开启（本地离线）· 点击关闭"',
     'else if (id == ID_BTN_TRANS) return g_trOn ? L"翻译：已开启 · 点击关闭（右键进入翻译设置）"', 1),
    ("5 缓存版本",
     'panel.html?v=20261204d', 'panel.html?v=20261205a', 1),
])
print("[OK] 应用 %d 处: %s" % (len(done), ", ".join(done)))
