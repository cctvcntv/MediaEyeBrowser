# -*- coding: utf-8 -*-
"""p107: 调试钩子 eval_active —— 在活动标签页执行 JS 并把结果写进 mobile_debug.log
   仅用于开发期探查页面 DOM（面板命令，网页无法触达）。"""
import io
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()

old = """    } else if (cmd == "close_work") {"""
new = """    } else if (cmd == "eval_active") {
        // 开发期调试：在活动网页标签执行一段 JS，把结果写进 mobile_debug.log（"eval: ..."）
        // 用途：查页面 DOM 结构、调采集选择器。网页侧无法触达（只能由面板发）。
        std::string js8 = P("js");
        BrowserTab* at = ActiveTab();
        if (at && at->webview && !js8.empty()) {
            std::wstring js = u8to16(js8);
            at->webview->ExecuteScript(js.c_str(), Make<ScriptHandler>([](HRESULT hr, const std::wstring& res) {
                std::string out = u16to8(res);
                if (out.size() > 4000) out = out.substr(0, 4000) + "...(truncated)";
                MobileDebug(("eval: " + out).c_str());
            }).Get());
        } else {
            MobileDebug("eval: no active webview");
        }
    } else if (cmd == "close_work") {"""

if s.count(old) != 1:
    print('[FAIL] anchor count=%d' % s.count(old))
    sys.exit(1)
s = s.replace(old, new)
io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
print('[ok] eval_active hook')
