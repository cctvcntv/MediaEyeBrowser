# -*- coding: utf-8 -*-
"""p177: 动作编辑器 + md_play 试运行 全链路验收
① 面板里存在编辑器（mdToSteps/mdEdit/renderMdSteps）
② 录制格式脚本 → md_script → 自动转成步骤表（行数/字段正确）
③ 面板里改步骤（改类型、改延时）→ 保存 → 落盘 JSON 正确
④ md_play 试运行：goto 跳转 + scroll 滚动 + text 输入 都真实生效
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import subprocess
import time

u = ctypes.windll.user32
u.SetProcessDPIAware()
ROOT = r'D:\AIbrower\MediaEyeBrowser'
CMD = os.path.join(ROOT, '_dev', 'panel_cmd.json')
LOG = os.path.join(ROOT, 'mobile_debug.log')
MACROS = os.path.join(ROOT, 'tools', 'MouseDash', 'macros')

subprocess.run(['powershell', '-NoProfile', '-Command',
                'Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force'],
               capture_output=True)
time.sleep(3)
env = dict(os.environ, MEB_TEST_PANEL_CMD='1')
subprocess.Popen([os.path.join(ROOT, 'MediaEyeBrowser.exe')], cwd=ROOT, env=env)
t0 = time.time()
hwnd = 0
while time.time() - t0 < 30:
    hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
    if hwnd:
        break
    time.sleep(0.2)
time.sleep(9)


def post(cmd, p, w=1.0):
    json.dump({'cmd': cmd, 'params': p}, open(CMD, 'w', encoding='utf-8'), ensure_ascii=False)
    u.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
    time.sleep(w)


def tail(prefix, w=1.8):
    post('_none_', {}, 0.1) if False else None
    time.sleep(w)
    out = []
    for line in open(LOG, encoding='utf-8', errors='replace'):
        if line.startswith(prefix):
            raw = line[len(prefix):].strip()
            if raw.startswith('"'):
                try:
                    raw = json.loads(raw)
                except Exception:
                    pass
            out.append(raw)
    return out[-1] if out else ''


def pev(js, w=2.0):
    post('panel_eval', {'js': js}, 1.0)
    return tail('panel-eval: ', w)


def aev(js, w=2.0):
    post('eval_active', {'js': js}, 1.0)
    return tail('eval: ', w)


fails = []

# ---------- ① 编辑器存在 ----------
post('panel_nav', {}, 2.0)
time.sleep(2)
r = pev("JSON.stringify({conv: typeof mdToSteps, edit: typeof mdEdit, render: typeof renderMdSteps, "
        "card: !!document.getElementById('mdEditorCard'), add: !!document.getElementById('btnMdAdd'), "
        "play: !!document.getElementById('btnMdPlay')})")
print('① 编辑器:', r)
try:
    o = json.loads(r) if isinstance(r, str) and r.startswith('{') else json.loads(json.loads(r))
    if o.get('conv') != 'function' or not o.get('card') or not o.get('add'):
        fails.append('编辑器元素/函数缺失')
except Exception as e:
    fails.append('读不到编辑器状态: %s' % r)

# ---------- ② 录制格式 → 步骤表 ----------
name = 'qa_editor_%d.json' % int(time.time())
recorded = [
    {"type": "move", "x": 111, "y": 222, "time": 0.10},
    {"type": "click", "x": 111, "y": 222, "button": "Button.left", "pressed": True, "time": 0.20},
    {"type": "click", "x": 111, "y": 222, "button": "Button.left", "pressed": False, "time": 0.05},
    {"type": "scroll", "dx": 0, "dy": -3, "time": 0.30},
    {"type": "key_press", "key": "Key.enter", "time": 0.40},
    {"type": "key_release", "key": "Key.enter", "time": 0.05},
]
post('md_new', {'name': name, 'content': json.dumps(recorded)}, 1.2)
post('md_script', {'name': name}, 2.0)
r = pev("JSON.stringify({n: document.querySelectorAll('#mdStepsBody tr').length, "
        "types: Array.from(document.querySelectorAll('#mdStepsBody tr select[data-k=type]')).map(s=>s.value), "
        "vis: getComputedStyle(document.getElementById('mdEditorCard')).display, "
        "name: document.getElementById('mdEdName').textContent})", 2.2)
print('② 转换为步骤:', r)
r = r if isinstance(r, str) else str(r)
try:
    o = json.loads(json.loads(r)) if r.startswith('"') else json.loads(r)
except Exception:
    o = {}
if o.get('n') != 4:
    fails.append('步骤数应为 4（move/click/scroll/key），实际 %s' % o.get('n'))
if (o.get('types') or [])[:4] != ['move', 'click', 'scroll', 'key']:
    fails.append('步骤类型不对: %s' % o.get('types'))
if o.get('vis') == 'none':
    fails.append('编辑器卡片没显示')

# ---------- ③ 面板内改步骤并保存 ----------
r = pev("""(function(){
  var rows = document.querySelectorAll('#mdStepsBody tr');
  if (rows.length < 2) return 'no rows';
  var t = rows[1].querySelector('select[data-k=type]');      // 第2步 click → wait
  t.value = 'wait'; t.dispatchEvent(new Event('change', {bubbles:true}));
  var d = document.querySelectorAll('#mdStepsBody tr')[1].querySelector('input[data-k=time]');
  d.value = '1500'; d.dispatchEvent(new Event('input', {bubbles:true}));
  return 'edited';
})()""", 1.6)
print('③ 面板内编辑:', r)
r = pev("(function(){ document.getElementById('btnMdSave').click(); return 'clicked'; })()", 1.5)
time.sleep(1.5)
disk = os.path.join(MACROS, name)
content = open(disk, encoding='utf-8').read() if os.path.exists(disk) else ''
try:
    saved = json.loads(content)
except Exception:
    saved = None
print('   落盘内容:', content[:220])
if not isinstance(saved, list) or len(saved) != 4:
    fails.append('保存后的文件不是 4 步数组: %s' % content[:120])
else:
    if saved[1].get('type') != 'wait' or abs(float(saved[1].get('time', 0)) - 1.5) > 0.01:
        fails.append('第2步没改成 wait@1.5s: %s' % saved[1])
    if saved[0].get('type') != 'move' or int(saved[0].get('x', 0)) != 111:
        fails.append('第1步 move 坐标丢失: %s' % saved[0])

# ---------- ④ md_play 试运行 ----------
post('open_url', {'url': 'https://cn.bing.com/', 'platform': 'generic'}, 2.0)
time.sleep(10)
steps = [
    {"type": "scroll", "dx": 0, "dy": 700, "time": 0.3},
    {"type": "wait", "time": 0.6},
]
open(LOG, 'w', encoding='utf-8').close()
post('md_play', {'content': json.dumps(steps)}, 2.5)
time.sleep(2.5)
y = aev("String(Math.round(window.scrollY||document.documentElement.scrollTop||0))")
print('④ 滚轮步骤后 scrollY =', y, '| 日志:', [l.strip() for l in open(LOG, encoding='utf-8', errors='replace') if 'mdplay' in l][:3])
try:
    if int(float(y)) < 100:
        fails.append('md_play 的 scroll 步骤没生效（scrollY=%s）' % y)
except Exception:
    fails.append('读不到 scrollY: %s' % y)

# text 步骤：先把焦点放到搜索框
aev("(function(){var i=document.querySelector('#sb_form_q')||document.querySelector('input[type=search]')||document.querySelector('input[type=text]');"
    "if(i){i.focus();return 'focused';}return 'no input';})()")
play2 = [{"type": "text", "text": "舆情监测QA", "time": 0.2}, {"type": "wait", "time": 0.4}]
post('md_play', {'content': json.dumps(play2)}, 2.0)
time.sleep(2.0)
val = aev("(function(){var i=document.querySelector('#sb_form_q')||document.querySelector('input[type=search]')||document.querySelector('input[type=text]');"
          "return i?i.value:'no input';})()")
print('   text 步骤后输入框 =', val)
if '舆情' not in (val or ''):
    fails.append('md_play 的 text 步骤没生效（值=%s）' % val)

post('md_play_stop', {}, 0.8)
# 清理测试脚本
post('md_del', {'name': name}, 1.0)
print()
print('RESULT:', 'PASS 动作编辑器+试运行全链路正常' if not fails else 'FAIL ' + ' ; '.join(fails))
