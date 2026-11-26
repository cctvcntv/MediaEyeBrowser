# -*- coding: utf-8 -*-
"""p163: 自动刷屏接线（面板命令 / 定时器 / 右栏按钮 / 启动加载 ini）"""
import io
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()


def step(old, new, tag, cnt=1):
    global s
    if s.count(old) != cnt:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new, cnt)
    io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


# ---------- 1) 面板命令 ----------
step("""    } else if (cmd == "post_to_alert") {""",
     """    } else if (cmd == "as_get") {
        AutoScrollPushState(true);
    } else if (cmd == "as_set") {
        // 参数校验（防止面板传入异常值把刷屏调成“抽风”）
        double iv = PN("interval") ? PN("interval") : g_asInterval;
        double jt = PN("jitter");
        int stp = (int)PN("step"), dur = (int)PN("dur");
        if (iv >= 0.5 && iv <= 120) g_asInterval = iv;
        if (jt >= 0 && jt <= 0.9) g_asJitter = jt;
        if (stp >= 100 && stp <= 4000) g_asStep = stp;
        if (dur >= 0 && dur <= 1440) g_asDurMin = dur;
        SaveAutoScrollToIni();
        AutoScrollPushState(true);
        if (g_asRun) AutoScrollScheduleNext();   // 运行中改参数立即生效
        SendPanel("md_result", Json::makeStr("刷屏参数已保存"));
    } else if (cmd == "as_start") {
        AutoScrollStart();
    } else if (cmd == "as_stop") {
        AutoScrollStop("panel");
    } else if (cmd == "md_list") {
        MdListScripts();
    } else if (cmd == "md_script") {
        MdReadScript(P("name"));
    } else if (cmd == "md_new") {
        MdWriteScript(P("name"), P("content").empty() ? std::string("[]") : P("content"), false);
    } else if (cmd == "md_save") {
        MdWriteScript(P("name"), P("content"), true);
    } else if (cmd == "md_del") {
        MdDeleteScript(P("name"));
    } else if (cmd == "md_rename") {
        MdRenameScript(P("name"), P("newName"));
    } else if (cmd == "post_to_alert") {""", '面板命令 as_*/md_*')

# ---------- 2) 定时器 ----------
step("""        if (wp == ID_STREAM_DEFER_TIMER) {
            KillTimer(g_hwnd, ID_STREAM_DEFER_TIMER);
            RefreshStreamList();          // 补刷：把节流窗口内被丢掉的那次更新补上
            return 0;
        }""",
     """        if (wp == ID_STREAM_DEFER_TIMER) {
            KillTimer(g_hwnd, ID_STREAM_DEFER_TIMER);
            RefreshStreamList();          // 补刷：把节流窗口内被丢掉的那次更新补上
            return 0;
        }
        if (wp == ID_AUTOSCROLL_TIMER) {
            AutoScrollTick();             // 自动刷屏（内部自己判断是否到期/该停）
            return 0;
        }""", 'WM_TIMER 自动刷屏')

# ---------- 3) 右栏按钮改为 开始/停止刷屏 ----------
step("""        if (id == ID_BTN_STREAM_CLEAR) {
            // 清空实时信息列表：仅清内存流缓冲与列表视图（DB 已入库数据不受影响）
            AppCore::inst().streamBuf.clear();
            RefreshStreamList();
            SendPanel("posts", Json::makeArr());
            PushState();
            ToastMsg("已清空实时信息列表");
            return 0;
        }""",
     """        if (id == ID_BTN_STREAM_CLEAR) {
            // 「开始刷屏 / 停止刷屏」：不装鼠标大师也能自动滚屏采集短视频
            // （原「清空列表」功能移到右栏列表的右键菜单，仍在）
            if (g_asRun) AutoScrollStop("button");
            else AutoScrollStart();
            return 0;
        }""", '右栏按钮 toggle')

step("""                                 158, 34, 62, 26, hwnd, (HMENU)(INT_PTR)ID_BTN_STREAM_CLEAR, nullptr, nullptr);""",
     """                                 150, 34, 96, 26, hwnd, (HMENU)(INT_PTR)ID_BTN_STREAM_CLEAR, nullptr, nullptr);""",
     '按钮宽度 96')

step("""        HWND clrR = CW(L"BUTTON", L"清空列表", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,""",
     """        HWND clrR = CW(L"BUTTON", L"开始刷屏", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,""",
     '按钮文案 开始刷屏')

step("""        if (clrB) { ShowWindow(clrB, SW_SHOW); MW(clrB, midW + 158, top + 4, 62, 26, TRUE); }""",
     """        if (clrB) { ShowWindow(clrB, SW_SHOW); MW(clrB, midW + 150, top + 4, 96, 26, TRUE); }""",
     '按钮布局位置/宽度')

step("""    else if (id == ID_BTN_STREAM_CLEAR) return L"清空实时信息列表（不影响已入库数据）";""",
     """    else if (id == ID_BTN_STREAM_CLEAR) return L"开始/停止自动刷屏（间隔、抖动、时长可在工作台 · 自动键鼠 里设置）";""",
     '按钮 tooltip')

# ---------- 4) 启动时加载配置 ----------
step("""        ApplyTheme(LoadThemeFromIni());  // 恢复上次主题（面板 JS 会以 localStorage 同步并覆盖）""",
     """        ApplyTheme(LoadThemeFromIni());  // 恢复上次主题（面板 JS 会以 localStorage 同步并覆盖）
        LoadAutoScrollFromIni();         // 自动刷屏参数（间隔/抖动/步长/时长）""",
     '启动加载 as_* 配置')

print('part2 done')
