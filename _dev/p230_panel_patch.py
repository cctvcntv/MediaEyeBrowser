import io
p = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
s = io.open(p, encoding='utf-8', newline='').read()

def rep(a, b, tag, cnt=1):
    global s
    if s.count(a) != cnt:
        print('[FAIL]', tag, s.count(a))
        return False
    s = s.replace(a, b, cnt)
    print('[ok]', tag)
    return True

# ① 新增「跟随浏览器（中性灰）」主题：索引 20，与应用主题 20（Chrome 浅色）一一对应
rep('''[data-theme="l13"]{''',
''''[data-theme="chrome"]{
  /* 跟随浏览器：与应用侧主题 20「Chrome 浅色」同一套中性灰阶 */
  --bg0:#dee1e6; --bg1:#ffffff; --bg2:#f1f3f4; --line:#dadce0;
  --txt:#202124; --dim:#5f6368; --acc:#0d94b4; --acc2:#11505f;
  --ok:#0c9d6b; --warn:#b26a00; --err:#d93025;
  --side0:#e8eaed; --side1:#f8f9fa; --hover:rgba(32,33,36,.06); --hover2:rgba(32,33,36,.03);
  --nv1:rgba(13,148,180,.14); --nv2:rgba(13,148,180,.08); --nv3:rgba(13,148,180,.45);
  --thinline:rgba(32,33,36,.18); --scroll:#bdc1c6;
  --sh:rgba(32,33,36,.14);
}
[data-theme="l13"]{''', '新增 chrome 中性主题 CSS')

# 主题列表末尾追加（索引 20 = 应用主题 20）
rep("""  {id:'l13', n:'靛光', dark:0, sw:['#e7ebf6','#fdfeff','#68729c']},
];""",
"""  {id:'l13', n:'靛光', dark:0, sw:['#e7ebf6','#fdfeff','#68729c']},
  {id:'chrome', n:'跟随浏览器（中性灰）', dark:0, sw:['#dee1e6','#ffffff','#5f6368']},
];""", 'THEMES 追加 chrome（索引 20）')

# ② 「使用说明」折叠：默认收起，只留一行摘要
rep('''    <div class="card"><h3><span class="dot"></span>使用说明</h3>
      <div class="help help-c">''',
'''    <div class="card"><h3><span class="dot"></span>使用说明
      <span class="dim" style="font-weight:400;font-size:12px">— 10 条要点，点右侧展开/收起</span></h3>
      <details class="help-fold">
      <summary>展开使用说明</summary>
      <div class="help help-c">''', '使用说明改为 details 折叠（开）')

rep('''        <p><b>主题皮肤</b>：深色 6 套 + 浅色 14 套，在「系统设置」一键切换，重启记忆。</p>
      </div>
    </div>''',
'''        <p><b>主题皮肤</b>：深色 6 套 + 浅色 15 套（含「跟随浏览器·中性灰」），在「系统设置」一键切换，重启记忆。</p>
      </div>
      </details>
    </div>''', '使用说明改为 details 折叠（闭）')

# ③ 折叠组件样式（跟主题令牌）
rep('''.num{''',
'''.help-fold>summary{cursor:pointer;list-style:none;display:inline-flex;align-items:center;gap:8px;
  padding:6px 12px;border-radius:8px;border:1px solid var(--line);background:var(--bg2);
  color:var(--acc);font-size:13px;transition:background .15s ease}
.help-fold>summary::-webkit-details-marker{display:none}
.help-fold>summary::before{content:"▸";font-size:11px;color:var(--dim);transition:transform .15s ease}
.help-fold[open]>summary::before{content:"▾"}
.help-fold>summary:hover{background:var(--hover)}
.help-fold[open]>summary{margin-bottom:8px}
.num{''', '折叠组件样式')

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('done')
