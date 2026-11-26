# -*- coding: utf-8 -*-
"""p118: 过滤播放进度/时长噪声，并按「去掉尾部进度」归一化去重
现象：全文里堆满「03:13 7988 00:05 / 03:13」这类每秒变化的进度行。"""
import io
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()

old = """  function good(t){ if(!t) return false; t=t.replace(/\\s+/g,' ').trim();
    if(t.length<4||t.length>1200) return false;
    if(/^(登录|注册|关注|点赞|收藏|分享|评论|回复|更多|展开|收起|查看翻译|复制链接)$/.test(t)) return false;
    return true; }"""
new = """  function good(t){ if(!t) return false; t=t.replace(/\\s+/g,' ').trim();
    if(t.length<4||t.length>1200) return false;
    if(/^(登录|注册|关注|点赞|收藏|分享|评论|回复|更多|展开|收起|查看翻译|复制链接)$/.test(t)) return false;
    // 播放进度/时长噪声：纯时间、"时长+播放量"、"…00:05 / 03:13"
    if(/^\\d{1,2}:\\d{2}(:\\d{2})?(\\s*\\/\\s*\\d{1,2}:\\d{2}(:\\d{2})?)?$/.test(t)) return false;
    if(/^\\d{1,2}:\\d{2}\\s+[\\d.]+\\s*[万千百]?$/.test(t)) return false;
    if(/\\d{1,2}:\\d{2}\\s*\\/\\s*\\d{1,2}:\\d{2}$/.test(t) && t.length<40) return false;
    return true; }
  // 归一化：去掉尾部「00:05 / 03:13」，让同一块的不同进度帧落在同一个 hash 上
  function norm(t){ return t.replace(/\\s*\\d{1,2}:\\d{2}\\s*\\/\\s*\\d{1,2}:\\d{2}\\s*$/,'').replace(/\\s+/g,' ').trim(); }"""
if s.count(old) != 1:
    print('[FAIL] good() anchor count=%d' % s.count(old)); sys.exit(1)
s = s.replace(old, new)

# cardBlocks / pageBlocks / commentBlocks 里改用 norm(t) 做去重键
s = s.replace("""      t=clip(t,900);
      var h=hash(t); if(seen[h]) continue; seen[h]=1; out.push(t);
      if(out.length>=70) break;""",
"""      t=clip(t,900);
      var key=norm(t), h=hash(key); if(seen[h]) continue; seen[h]=1; out.push(key);
      if(out.length>=70) break;""")

io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
print('[ok] progress-noise filter + normalized dedupe')
