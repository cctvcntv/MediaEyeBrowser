# -*- coding: utf-8 -*-
"""p120: 采集脚本加异常自报（JS catch → content_err → 写日志），用于定位「一条日志都没有」这类静默失败"""
import io
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()


def rep(old, new, tag):
    global s
    if s.count(old) != 1:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new)
    io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


# 1) JS: grab 包 try/catch，异常回传
rep("""  window.__mebCap = 1;
  grab(true);""",
    """  window.__mebCap = 1;
  var __grabRaw = grab;
  grab = function(snap){
    try { __grabRaw(snap); }
    catch(e){
      try{ if(window.chrome && chrome.webview)
        chrome.webview.postMessage(JSON.stringify({cmd:'content_err', msg:String((e&&e.message)||e).slice(0,300)})); }catch(e2){}
    }
  };
  grab(true);""", 'js grab guard')

# 2) C++: 接收 content_err 并写日志
rep("""                        if (s.find(L"content_inc") != std::wstring::npos) { RbOnContent(u16to8(s), false); return S_OK; }""",
    """                        if (s.find(L"content_err") != std::wstring::npos) {
                            MobileDebug(("js-err: " + u16to8(s)).c_str());
                            return S_OK;
                        }
                        if (s.find(L"content_inc") != std::wstring::npos) { RbOnContent(u16to8(s), false); return S_OK; }""",
    'cpp content_err log')
print('done')
