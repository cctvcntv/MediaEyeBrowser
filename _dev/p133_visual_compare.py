# -*- coding: utf-8 -*-
"""p133: 用 chrome-headless 真实渲染两个栏目页并拼图对比（视觉证据）
产物：_dev/cmp_stream_vs_alerts.png（左：实时信息采集列表，右：预警信息管理列表）
"""
import glob
import html
import os
import subprocess

from PIL import Image

ROOT = r'D:\AIbrower\MediaEyeBrowser'
PANEL = os.path.join(ROOT, 'panel', 'panel.html')
DEV = os.path.join(ROOT, '_dev')

base = os.path.join(os.environ['LOCALAPPDATA'], 'ms-playwright')
shells = glob.glob(os.path.join(base, 'chromium_headless_shell-*', '**', '*.exe'), recursive=True)
if not shells:
    shells = glob.glob(os.path.join(base, 'chromium-*', '**', 'chrome.exe'), recursive=True)
if not shells:
    raise SystemExit('未找到 chrome-headless-shell')
EXE = shells[0]
print('headless:', EXE)

src = open(PANEL, encoding='utf-8').read()

STUMP = """
<script>
setTimeout(function(){
  stItems = [
    {id:11, platform:'toutiao', title:'301248，签近50亿元算力大单（样例标题，用于样式对比）', url:'https://www.toutiao.com/article/1', sentiment:'中性', author:'乌鸦校尉', time:'11-06 12:31'},
    {id:12, platform:'douyin', title:'听到第几首，想起那个没能走到最后的人？（样例标题）', url:'https://www.douyin.com/video/2', sentiment:'负面', author:'方大同', time:'11-06 12:28'},
    {id:13, platform:'mil81', title:'中国军网评论员文章（样例标题）', url:'https://www.81.cn/a/3', sentiment:'正面', author:'中国军网', time:'11-06 12:20'}
  ];
  stTotal = 3; stPage = 1; stSize = 20; stKw = '';
  renderStreamPage();
  window.__ready = 1;
}, 300);
</script>
"""

ALSTUB = """
<script>
setTimeout(function(){
  P.alerts = [
    {id:21, platform:'toutiao', title:'301248，签近50亿元算力大单（样例标题，用于样式对比）', url:'https://www.toutiao.com/article/1', sentiment:'中性', severity:3, note:'乌鸦校尉', time:'11-06 12:31'},
    {id:22, platform:'douyin', title:'听到第几首，想起那个没能走到最后的人？（样例标题）', url:'https://www.douyin.com/video/2', sentiment:'负面', severity:4, note:'方大同', time:'11-06 12:28'},
    {id:23, platform:'mil81', title:'中国军网评论员文章（样例标题）', url:'https://www.81.cn/a/3', sentiment:'正面', severity:2, note:'中国军网', time:'11-06 12:20'}
  ];
  renderAlertManage();
  window.__ready = 1;
}, 300);
</script>
"""


def make(page_id, stub, out):
    doc = src.replace('</body>', stub + '\n</body>')
    # 默认展示目标栏目
    doc = doc.replace('<div class="body on" id="p-work">', '<div class="body" id="p-work">', 1)
    doc = doc.replace('<div class="body" id="%s">' % page_id,
                      '<div class="body on" id="%s">' % page_id, 1)
    p = os.path.join(DEV, '_preview_%s.html' % page_id)
    open(p, 'w', encoding='utf-8').write(doc)
    return p


shots = []
for page_id, stub in (('p-stream', STUMP), ('p-alerts', ALSTUB)):
    path = make(page_id, stub, page_id)
    png = os.path.join(DEV, 'shot_%s.png' % page_id)
    if os.path.exists(png):
        os.remove(png)
    cmd = [EXE, '--headless', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=1',
           '--window-size=1500,1000', '--virtual-time-budget=3500',
           '--screenshot=' + png, 'file:///' + path.replace('\\', '/')]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    print(page_id, 'shot:', os.path.exists(png), 'rc=%s' % r.returncode)
    if not os.path.exists(png):
        print((r.stderr or '')[-400:])
        raise SystemExit(1)
    shots.append(png)

imgs = [Image.open(p) for p in shots]
boxes = [(196, 60, 1490, 470), (196, 60, 1490, 560)]
parts = [im.crop(b) for im, b in zip(imgs, boxes)]
w = max(p.width for p in parts)
h = sum(p.height for p in parts) + 12
comp = Image.new('RGB', (w, h), (255, 255, 255))
y = 0
for p in parts:
    comp.paste(p, (0, y))
    y += p.height + 12
out = os.path.join(DEV, 'cmp_stream_vs_alerts.png')
comp.save(out)
print('saved', out, comp.size)
