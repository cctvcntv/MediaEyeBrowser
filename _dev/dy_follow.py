# -*- coding: utf-8 -*-
"""抖音：按涉军关键词搜索 → 进用户主页看粉丝数 → >1000 则关注。可断点续跑。

用法： python _dev/dy_follow.py 0 5        # 跑第 0~4 个关键词
产物： _dev/dy_follow_log.json（每完成一个关键词追加一条）
"""
import ctypes
import json
import os
import re
import sys
import time
import urllib.parse

u = ctypes.windll.user32
u.SetProcessDPIAware()
ROOT = r'D:\AIbrower\MediaEyeBrowser'
CMD = os.path.join(ROOT, '_dev', 'panel_cmd.json')
LOG = os.path.join(ROOT, 'mobile_debug.log')
OUT = os.path.join(ROOT, '_dev', 'dy_follow_log.json')

KEYWORDS = [
    '涉军', '涉军舆情', '军事 评论', '解放军 装备', '国防 观察',
    '军迷 分析', '军工 新闻', '军事 科普', '退役军人', '军事 历史',
    '军队 训练', '军事 演习', '国防 动员', '军事 时评', '涉台 军事',
    '解放军 军演', '边境 军事', '军事 科技', '军人 生活', '国防 教育',
]

HWND = u.FindWindowW('MediaEyeBrowserClass', None)


def post(cmd, p, w=1.1):
    json.dump({'cmd': cmd, 'params': p}, open(CMD, 'w', encoding='utf-8'), ensure_ascii=False)
    u.PostMessageW(HWND, 0x8000 + 21, 0, 0)
    time.sleep(w)


def ev(js, w=2.4, tries=3):
    """在活动标签执行 JS，返回解析后的值。

    注意：mobile_debug.log 会被 MEB_TRACE_EXTRACT 的采集日志快速撑大并轮转，
    因此不能靠「累计行数是否增加」判断新旧 —— 每次先清空日志再发命令。
    """
    body = ("(function(){try{var v=(function(){%s})();"
            "return (typeof v==='string')?v:JSON.stringify(v);}catch(e){return 'ERR:'+e.message}})()") % js
    for _ in range(tries):
        try:
            open(LOG, 'w', encoding='utf-8').close()
        except Exception:
            pass
        post('eval_active', {'js': body}, 0.8)
        for _ in range(int(w * 5)):
            time.sleep(0.2)
            try:
                lines = [l for l in open(LOG, encoding='utf-8', errors='replace') if l.startswith('eval:')]
            except Exception:
                lines = []
            if lines:
                raw = lines[-1].strip()[5:]
                try:
                    return json.loads(raw)
                except Exception:
                    return raw
    return 'STALE'


def esc(s):
    return json.dumps(s, ensure_ascii=False)


def open_url(url, wait=9):
    post('open_url', {'url': url, 'platform': 'douyin'}, 2.0)
    time.sleep(wait)


def douyin_search(kw):
    """回到抖音首页 → 搜索框填词 → 回车（走 UI，避免 /search 路由 502）"""
    open_url('https://www.douyin.com/', 9)
    ok = ev("""
      var el=document.querySelector('input[data-e2e=searchbar-input]');
      if(!el) return 'no-input';
      el.focus();
      var st=Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype,'value').set;
      st.call(el,%s);
      el.dispatchEvent(new Event('input',{bubbles:true}));
      return el.value;
    """ % esc(kw), 2.0)
    if 'no-input' in str(ok):
        return False
    post('md_play', {'content': json.dumps([{'type': 'key', 'key': 'enter', 'time': 0.4}])}, 2.0)
    time.sleep(7)
    url = str(ev("return location.href", 2.2))
    if 'search' in url:
        return True
    # 再试一次：重新聚焦、重新填词、再回车
    ev("""
      var el=document.querySelector('input[data-e2e=searchbar-input]');
      if(!el) return 'no-input';
      el.focus();
      var st=Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype,'value').set;
      st.call(el,%s); el.dispatchEvent(new Event('input',{bubbles:true}));
      return el.value;
    """ % esc(kw), 1.8)
    post('md_play', {'content': json.dumps([{'type': 'key', 'key': 'enter', 'time': 0.4}])}, 2.0)
    time.sleep(6)
    return 'search' in str(ev("return location.href", 2.2))


def click_user_tab():
    """搜索结果页切到「用户」tab（要真鼠标点击，JS .click() 不触发路由）"""
    rect = ev("""
      var t=null, c=document.querySelectorAll('span,div,a');
      for(var i=0;i<c.length;i++){var e=c[i];var x=(e.textContent||'').trim();
        if(x==='用户'&&e.children.length===0){var r=e.getBoundingClientRect();
          if(r.width>0&&r.height>0){t={x:Math.round(r.left+r.width/2),y:Math.round(r.top+r.height/2)};break;}}}
      return t||{x:0,y:0};
    """, 2.2)
    if isinstance(rect, str):
        try:
            rect = json.loads(rect)
        except Exception:
            return False
    if not rect or not rect.get('x'):
        return False
    # 已经是用户 tab 就不用点
    t0 = str(ev("return (new URLSearchParams(location.search)).get('type')", 1.6))
    if t0 == 'user':
        return True
    post('md_play', {'content': json.dumps([{'type': 'click', 'x': rect['x'], 'y': rect['y'], 'time': 0.3}])}, 1.8)
    time.sleep(4.0)
    t = ev("return (new URLSearchParams(location.search)).get('type')", 1.8)
    if str(t) == 'user':
        return True
    # 再试一次（有时首次点击落在下拉遮罩上）
    post('md_play', {'content': json.dumps([{'type': 'click', 'x': rect['x'], 'y': rect['y'], 'time': 0.3}])}, 1.8)
    time.sleep(3.5)
    t = ev("return (new URLSearchParams(location.search)).get('type')", 1.8)
    return str(t) == 'user'


def parse_fans(card_text):
    m = re.search(r'([0-9]+(?:\.[0-9]+)?)\s*([万亿])?\s*粉丝', card_text)
    if not m:
        return 0
    try:
        v = float(m.group(1))
    except Exception:
        return 0
    if m.group(2) == '万':
        v *= 10000
    elif m.group(2) == '亿':
        v *= 100000000
    return int(v)


def scan_cards():
    """扫描用户结果卡：昵称 / 粉丝数 / 是否已关注 / 关注按钮坐标"""
    raw = ev("""
      var out=[], seen={};
      var as=document.querySelectorAll('a[href*="/user/"]');
      for(var i=0;i<as.length;i++){
        var h=as[i].getAttribute('href')||'';
        var m=h.match(/\/user\/([A-Za-z0-9_\-]{6,})/);
        if(!m||m[1]==='self'||seen[m[1]])continue;
        seen[m[1]]=1;
        var box=as[i].closest('li')||as[i].parentElement.parentElement||as[i].parentElement;
        if(!box)continue;
        var txt=(box.innerText||'').replace(/\s+/g,' ');
        var btn=null;
        var bs=box.querySelectorAll('button,div[role=button],span[role=button]');
        for(var j=0;j<bs.length;j++){var t=(bs[j].innerText||'').trim();
          if(t==='关注'||t==='已关注'||t==='互相关注'){btn=bs[j];break;}}
        var rc=null;
        if(btn){var r=btn.getBoundingClientRect();rc={x:Math.round(r.left+r.width/2),y:Math.round(r.top+r.height/2),w:Math.round(r.width)};}
        out.push({uid:m[1], text:txt.slice(0,120), btnText: btn?(btn.innerText||'').trim():'', btn: rc});
      }
      return out.slice(0,12);
    """, 2.8)
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            return []
    return raw if isinstance(raw, list) else []


def click_at(x, y):
    post('md_play', {'content': json.dumps([{'type': 'click', 'x': int(x), 'y': int(y), 'time': 0.25}])}, 1.6)
    time.sleep(1.6)


def do_keyword(kw):
    rec = {'kw': kw, 'ok': False, 'cards': 0, 'followed': [], 'skipped': 0, 'note': ''}
    if not douyin_search(kw):
        rec['note'] = '搜索失败'
        return rec
    if not click_user_tab():
        rec['note'] = '用户 tab 切换失败'
        return rec
    time.sleep(1.5)
    cards = scan_cards()
    rec['cards'] = len(cards)
    if not cards:
        rec['note'] = '无用户卡片'
        return rec
    for c in cards:
        fans = parse_fans(c.get('text', ''))
        nick = ''
        t = c.get('text', '')
        mm = re.match(r'^(?:认证徽章\s*)?([^ ]{1,20})', t)
        if mm:
            nick = mm.group(1)
        item = {'uid': c['uid'], 'nick': nick, 'fans': fans, 'btn': c.get('btnText', ''), 'action': ''}
        if c.get('btnText') in ('已关注', '互相关注'):
            item['action'] = 'already'
        elif fans > 1000 and c.get('btn'):
            click_at(c['btn']['x'], c['btn']['y'])
            now = ev("""
              var as=document.querySelectorAll('a[href*="/user/"]');
              for(var i=0;i<as.length;i++){var h=as[i].getAttribute('href')||'';
                if(h.indexOf('%s')>=0){var b=as[i].closest('li')||as[i].parentElement.parentElement;
                  if(b){var bs=b.querySelectorAll('button,div[role=button],span[role=button]');
                    for(var j=0;j<bs.length;j++){var t=(bs[j].innerText||'').trim();
                      if(t==='已关注'||t==='互相关注')return t;}}}}
              return '关注';
            """ % c['uid'], 2.0)
            item['action'] = 'follow' if str(now) in ('已关注', '互相关注') else 'clicked?'
            if item['action'] == 'follow':
                rec['followed'].append({'uid': c['uid'], 'nick': nick, 'fans': fans})
        elif fans <= 1000:
            item['action'] = 'skip<1000'
            rec['skipped'] += 1
        else:
            item['action'] = 'no-button'
        rec.setdefault('users', []).append(item)
    rec['ok'] = True
    return rec


def load_log():
    if os.path.exists(OUT):
        try:
            return json.load(open(OUT, encoding='utf-8'))
        except Exception:
            return []
    return []


def save_log(rows):
    json.dump(rows, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def main():
    a = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    b = int(sys.argv[2]) if len(sys.argv) > 2 else len(KEYWORDS)
    rows = load_log()
    done = {r.get('kw') for r in rows if r.get('ok')}
    for i, kw in enumerate(KEYWORDS[a:b], start=a):
        if kw in done:
            print('[skip] 已完成:', kw)
            continue
        t0 = time.time()
        rec = do_keyword(kw)
        if not rec.get('ok'):
            print('     ↻ 重试:', kw)
            time.sleep(1.5)
            rec = do_keyword(kw)
        rec['secs'] = round(time.time() - t0, 1)
        rows.append(rec)
        save_log(rows)
        print('[%02d] %-10s %s 卡片%d 关注%d 跳过%d %s %.0fs' % (
            i + 1, kw, 'OK' if rec.get('ok') else 'FAIL', rec.get('cards', 0),
            len(rec.get('followed', [])), rec.get('skipped', 0), rec.get('note', ''), rec['secs']))
        for f in rec.get('followed', []):
            print('      ✓ %s（粉丝 %s）' % (f['nick'][:18], f['fans']))
    tot = sum(len(r.get('followed', [])) for r in rows)
    print('累计：完成 %d/%d 个关键词，共关注 %d 个用户' % (
        sum(1 for r in rows if r.get('ok')), len(rows), tot))


if __name__ == '__main__':
    main()
