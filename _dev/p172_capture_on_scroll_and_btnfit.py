# -*- coding: utf-8 -*-
"""p172: ① 自动刷屏时采不到内容 ② 右栏标题行按钮宽度与文字自适应

① 根因：CDP 滚轮滚的是页面内部容器，而采集脚本只监听 `window` 的 scroll 事件；
   抖音虚拟列表又不改 DOM → 既没有 scroll 也没有 mutation → 不触发抓取（记录停在旧的一条）。
   修法：加捕获阶段监听（能抓到任意元素滚动）+ 1.5s 兜底轮询（比较最大 scrollTop）。
② 需求：右栏「启用 / AI过滤 / 开始刷屏」按钮宽度按文字实测宽度自适应，不再写死 62/86/96。
"""
import io
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()


def rep(old, new, tag, cnt=1):
    global s
    if s.count(old) != cnt:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new, cnt)
    io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


# ---------- ① 采集触发：捕获阶段 + 轮询兜底 ----------
rep("""  window.addEventListener('scroll', function(){ if(timer) return;
    timer=setTimeout(function(){ timer=null; grab(false); }, 700); }, {passive:true});""",
    """  window.addEventListener('scroll', function(){ if(timer) return;
    timer=setTimeout(function(){ timer=null; grab(false); }, 700); }, {passive:true});
  // 关键：CDP/自动刷屏滚的是页面内部容器，scroll 事件不冒泡但会走捕获阶段 →
  // 在 document 上捕获，任何元素的滚动都能触发抓取。
  document.addEventListener('scroll', function(){ if(timer) return;
    timer=setTimeout(function(){ timer=null; grab(false); }, 600); }, {passive:true, capture:true});
  // 兜底轮询：虚拟列表可能既不派发 scroll 也不改 DOM，用「最大 scrollTop 变化」判定
  var __lastSig = -1;
  setInterval(function(){
    try{
      var m = 0, d = document.scrollingElement || document.documentElement;
      if(d && d.scrollTop > m) m = d.scrollTop;
      var all = document.querySelectorAll('div,main,section,article');
      for(var i=0;i<all.length;i++){ var e=all[i];
        if(e.scrollHeight > e.clientHeight + 100 && e.scrollTop > m) m = e.scrollTop; }
      m = Math.round(m);
      if(__lastSig >= 0 && m !== __lastSig && !timer){
        timer = setTimeout(function(){ timer=null; grab(false); }, 500);
      }
      __lastSig = m;
    }catch(e){}
  }, 1500);""", '内容采集器：捕获滚动 + 轮询兜底')

rep("""    L" window.addEventListener('scroll',()=>{ if(t)clearTimeout(t); t=setTimeout(fire,1200); },{passive:true}); })();\";""",
    """    L" window.addEventListener('scroll',()=>{ if(t)clearTimeout(t); t=setTimeout(fire,1200); },{passive:true});\"
    L" document.addEventListener('scroll',()=>{ if(t)clearTimeout(t); t=setTimeout(fire,1200); },{passive:true,capture:true});\"
    L" let sig=-1; setInterval(()=>{ try{ let m=0; const d=document.scrollingElement||document.documentElement;\"
    L" if(d&&d.scrollTop>m)m=d.scrollTop; const all=document.querySelectorAll('div,main,section,article');\"
    L" for(let i=0;i<all.length;i++){const e=all[i]; if(e.scrollHeight>e.clientHeight+100&&e.scrollTop>m)m=e.scrollTop;}\"
    L" m=Math.round(m); if(sig>=0&&m!==sig){ if(t)clearTimeout(t); t=setTimeout(fire,1200);} sig=m; }catch(e){} },1500); })();\";""",
    '滚动看门狗：捕获 + 轮询兜底')

# ---------- ② 右栏按钮宽度自适应 ----------
rep("""static void SetLayout() {
    RECT rc = DesignClientRect(g_hwnd);""",
    """// 用当前 UI 字体实测文字宽度（右栏标题行按钮按文字自适应）
static int UiTextWidth(const wchar_t* s) {
    if (!s || !*s) return 0;
    HDC dc = GetDC(g_hwnd);
    if (!dc) return 0;
    HGDIOBJ old = SelectObject(dc, (HGDIOBJ)UiFont());
    SIZE sz = {};
    GetTextExtentPoint32W(dc, s, (int)wcslen(s), &sz);
    SelectObject(dc, old);
    ReleaseDC(g_hwnd, dc);
    return sz.cx;
}

static void SetLayout() {
    RECT rc = DesignClientRect(g_hwnd);""", 'UiTextWidth 助手')

rep("""        HWND enB = GetDlgItem(g_hwnd, ID_BM_STREAM_EN);
        if (enB) {
            ShowWindow(enB, SW_SHOW);
            MW(enB, midW + 4, top + 4, 62, 26, TRUE);
        }
        HWND aifB = GetDlgItem(g_hwnd, ID_STREAM_AIFILTER);
        if (aifB) {
            ShowWindow(aifB, SW_SHOW);
            MW(aifB, midW + 68, top + 4, 86, 26, TRUE);
        }""",
    """        HWND enB = GetDlgItem(g_hwnd, ID_BM_STREAM_EN);
        // 宽度按文字实测自适应（原来写死 62/86/96，文字短了显空、长了被截）
        int hx = midW + D(6);
        const int hh = 26, gapH = D(5);
        if (enB) {
            ShowWindow(enB, SW_SHOW);
            int w = UiTextWidth(L"启用") + D(24);          // 复选框 + 文本
            if (w < D(46)) w = D(46);
            MW(enB, hx, top + 4, w, hh, TRUE);
            hx += w + gapH;
        }
        HWND aifB = GetDlgItem(g_hwnd, ID_STREAM_AIFILTER);
        if (aifB) {
            ShowWindow(aifB, SW_SHOW);
            int w = UiTextWidth(L"AI过滤") + D(24);
            if (w < D(46)) w = D(46);
            MW(aifB, hx, top + 4, w, hh, TRUE);
            hx += w + gapH;
        }
        if (HWND clrB = GetDlgItem(g_hwnd, ID_BTN_STREAM_CLEAR)) {
            wchar_t txt[32] = {};
            GetWindowTextW(clrB, txt, 32);
            int w = UiTextWidth(txt) + D(16);
            if (w < D(44)) w = D(44);
            MW(clrB, hx, top + 4, w, hh, TRUE);
        }""", '右栏标题行按钮自适应宽度')

# 按钮文案切换后重排（开始/停止两字差）
rep("""    if (HWND b = GetDlgItem(g_hwnd, ID_BTN_STREAM_CLEAR)) SetWindowTextW(b, L"开始刷屏");
}

static void AutoScrollStart() {""",
    """    if (HWND b = GetDlgItem(g_hwnd, ID_BTN_STREAM_CLEAR)) { SetWindowTextW(b, L"开始刷屏"); SetLayout(); }
}

static void AutoScrollStart() {""", '停止后重排')

rep("""    if (HWND b = GetDlgItem(g_hwnd, ID_BTN_STREAM_CLEAR)) SetWindowTextW(b, L"停止刷屏");
}""",
    """    if (HWND b = GetDlgItem(g_hwnd, ID_BTN_STREAM_CLEAR)) { SetWindowTextW(b, L"停止刷屏"); SetLayout(); }
}""", '开始后重排')

print('done')
