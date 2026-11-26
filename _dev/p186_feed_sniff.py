# -*- coding: utf-8 -*-
"""p186: 抖音推荐流「每条不漏」—— 网络层嗅探

问题：推荐流全屏播放器一次只有一张卡在视口里，DOM 抓取靠「滚动后 600ms 抓一次」，
      快速滑动时中间几条根本没被当成活动卡 → 漏采；且拿不到 video id（只能退回 #v=封面指纹）。
修法：在 document-start 注入 fetch/XHR 嗅探器，直接读抖音自己的 feed/搜索接口 JSON：
      每条 aweme 都有 aweme_id + desc + author.nickname → 逐条入库，url 用真视频链接
      https://www.douyin.com/video/<id>，与滚动速度完全无关（客户端请求过就一定采到）。
"""
import io
import sys

ROOT = r'D:\AIbrower\MediaEyeBrowser'
P = ROOT + r'\main.cpp'
s = io.open(P, 'r', encoding='utf-8', newline='').read()


def rep(old, new, tag, cnt=1):
    global s
    if s.count(old) != cnt:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new, cnt)
    io.open(P, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


# ① 嗅探脚本常量（放在滚动看门狗 JS 之后）
rep("""static BrowserTab* ActiveTab() {""",
    """// ===== 抖音数据接口嗅探（document-start 注入，推荐流/搜索页「每条不漏」的关键）=====
// 抖音网页端的 feed/搜索接口返回 JSON，含 aweme_list[]，每项都有 aweme_id / desc / author.nickname。
// 只要客户端请求过，我们就入库一条（真视频链接），与滚动速度、DOM 复用、是否在视口内完全无关。
static const wchar_t* kFeedSniffJs =
    L"(function(){try{ if(window.__mebSniff) return; window.__mebSniff=1;"
    L" var send=function(items){ try{ if(items&&items.length){"
    L" chrome.webview.postMessage(JSON.stringify({cmd:'sniff_items',items:items})); } }catch(e){} };"
    L" var take=function(txt){ try{ if(!txt||txt.indexOf('aweme_list')<0) return;"
    L" var j=JSON.parse(txt); var list=j.aweme_list||(j.data&&j.data.aweme_list)||[];"
    L" if(!list.length) return; var out=[];"
    L" for(var i=0;i<list.length;i++){ var a=list[i]; if(!a||!a.aweme_id) continue;"
    L"  out.push({id:String(a.aweme_id), d:(a.desc||'').slice(0,300),"
    L"            n:(a.author&&(a.author.nickname||a.author.unique_id))||''}); }"
    L" send(out); }catch(e){} };"
    L" var of=window.fetch; if(of){ window.fetch=function(input,init){"
    L"  var u=(typeof input==='string')?input:((input&&input.url)||''); var p=of.apply(this,arguments);"
    L"  try{ if(String(u).indexOf('/aweme/')>=0){ p.then(function(r){ try{"
    L"    r.clone().text().then(function(t){ take(t); }); }catch(e){} }); } }catch(e){}"
    L"  return p; }; }"
    L" var oo=XMLHttpRequest.prototype.open, os_=XMLHttpRequest.prototype.send;"
    L" XMLHttpRequest.prototype.open=function(m,u){ this.__u=u; return oo.apply(this,arguments); };"
    L" XMLHttpRequest.prototype.send=function(){ var s=this;"
    L"  try{ s.addEventListener('load',function(){ try{ if(String(s.__u).indexOf('/aweme/')>=0) take(s.responseText); }catch(e){} }); }catch(e){}"
    L"  return os_.apply(this,arguments); };"
    L" setTimeout(function(){ try{ var sc=document.querySelectorAll('script');"
    L"  for(var i=0;i<sc.length;i++){ var t=sc[i].textContent||''; if(t.indexOf('aweme_list')>=0) take(t); } }catch(e){} },1500);"
    L"})();";

// 接口条目 → 逐条入库
static void RbOnSniffItems(const std::string& msg) {
    if (!g_streamEnabled) return;
    Json j = Json::parse(msg);
    if (j.type == Json::STR) j = Json::parse(j.str);              // 消息是字符串化的 JSON
    const Json* arr = nullptr;
    if (j.type == Json::OBJ) arr = j.get("items");
    if (!arr || arr->type != Json::ARR) return;
    auto& C = AppCore::inst();
    int stored = 0;
    for (auto& it : arr->arr) {
        const Json* id = it.get("id");
        const Json* d  = it.get("d");
        const Json* n  = it.get("n");
        if (!id || id->str.size() < 6) continue;
        std::string desc = d ? d->str : "";
        std::string nick = n ? n->str : "";
        if (desc.empty()) desc = "抖音视频 " + id->str;
        std::string url = "https://www.douyin.com/video/" + id->str;
        std::string block = desc;
        if (!nick.empty()) block += "\\n[作者] " + nick;
        if (C.appendContent("douyin", desc.substr(0, 120), url, block)) stored++;
    }
    if (stored) {
        MobileDebug(("sniff: items=" + std::to_string((int)arr->arr.size()) +
                     " stored=" + std::to_string(stored)).c_str());
        PushState();
    }
}

static BrowserTab* ActiveTab() {""", '嗅探脚本 + 入库函数')

# ② 每个标签注册 document-start 脚本
rep("""                // 2.5) 页面滚动消息（用户/自动滚动停止 → 提取当前页入信息流）""",
    """                // 2.4) 数据接口嗅探（推荐流/搜索页「每条不漏」）：document-start 注入
                t.webview->AddScriptToExecuteOnDocumentCreated(kFeedSniffJs,
                    Make<DocScriptHandler>([](HRESULT, LPCWSTR) {}).Get());
                // 2.5) 页面滚动消息（用户/自动滚动停止 → 提取当前页入信息流）""",
    '注册嗅探 doc-start 脚本')

# ③ 消息分派
rep("""                        if (s.find(L"content_inc") != std::wstring::npos) { RbOnContent(u16to8(s), false); return S_OK; }""",
    """                        if (s.find(L"sniff_items") != std::wstring::npos) { RbOnSniffItems(u16to8(s)); return S_OK; }
                        if (s.find(L"content_inc") != std::wstring::npos) { RbOnContent(u16to8(s), false); return S_OK; }""",
    '消息分派 sniff_items')

print('done')
