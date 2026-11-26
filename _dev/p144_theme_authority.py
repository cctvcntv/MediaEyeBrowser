# -*- coding: utf-8 -*-
"""p144: 修「主题被面板 localStorage 覆盖」——工作台启动即加载面板后，
面板用自己 localStorage 里的旧主题 id 调 theme_set，把 ini 里的主题强行改掉，
导致 ini 主题（以及 C3 主题一致性用例）全部失效。

改成「应用侧权威」：
1) C++ BuildState 增加 theme=当前主题索引；
2) 面板启动时只用 localStorage 做首屏防闪，不再回推 theme_set（不再覆盖 ini）；
3) 面板收到 init/refresh 状态后，按 d.data.theme 索引应用主题（THEMES 顺序与 C++ kThemes 完全一致），
   只有用户手动点主题卡时才 theme_set 回写 ini。
"""
import io
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
PANEL = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'

m = io.open(MAIN, 'r', encoding='utf-8', newline='').read()
if 'st.set("theme"' not in m:
    anchor = '    st.set("total", Json::makeNum(C.countAll()));'
    if m.count(anchor) != 1:
        print('[FAIL] BuildState 锚点'); sys.exit(1)
    m = m.replace(anchor, anchor + '\n    st.set("theme", Json::makeNum(g_themeIndex));   // 当前主题索引（应用侧权威，面板据此同步）')
    io.open(MAIN, 'w', encoding='utf-8', newline='').write(m)
    print('[ok] BuildState 增加 theme')
else:
    print('[skip] BuildState 已有 theme')

p = io.open(PANEL, 'r', encoding='utf-8', newline='').read()


def pstep(old, new, tag, cnt=1):
    global p
    if p.count(old) != cnt:
        print('[FAIL] %s count=%d' % (tag, p.count(old)))
        sys.exit(1)
    p = p.replace(old, new, cnt)
    io.open(PANEL, 'w', encoding='utf-8', newline='').write(p)
    print('[ok] %s' % tag)


# 1) 启动不再回推 theme_set（localStorage 只用于首屏防闪）
pstep("""  if (idx > 0) { document.documentElement.setAttribute('data-theme', THEMES[idx].id); call('theme_set', {id: idx}); }
  else document.documentElement.setAttribute('data-theme', 'd0');""",
     """  // 只用 localStorage 做首屏防闪；不再 theme_set 回推（否则会把 ini 里的主题改掉，
  // 表现为「主题设置不生效/主题固定」）。权威主题由应用侧 state.theme 下发。
  if (idx > 0) document.documentElement.setAttribute('data-theme', THEMES[idx].id);
  else document.documentElement.setAttribute('data-theme', 'd0');""", 'initTheme 不再回推')

# 2) 新增按索引应用主题（不回声）
pstep("""function renderThemes() {""",
     """// 按应用侧下发的索引应用主题（不回调 theme_set，避免双向覆盖）
function applyThemeIndex(i) {
  if (typeof i !== 'number' || i < 0 || i >= THEMES.length) return;
  const t = THEMES[i];
  document.documentElement.setAttribute('data-theme', t.id);
  try { localStorage.setItem('me_theme', t.id); } catch (e) {}
  setTheme(i);
}
function renderThemes() {""", '新增 applyThemeIndex')

# 3) init / refresh 时同步应用侧主题
pstep("""  if (d.type === 'init') { P = d.data; refreshAll(); }""",
     """  if (d.type === 'init') { P = d.data; if (d.data && typeof d.data.theme === 'number') applyThemeIndex(d.data.theme); refreshAll(); }""",
     'init 同步主题')
pstep("""  if (d.type === 'refresh') { P = Object.assign(P, d.data || {}); refreshAll(); }""",
     """  if (d.type === 'refresh') { const th = (d.data || {}).theme; P = Object.assign(P, d.data || {}); if (typeof th === 'number') applyThemeIndex(th); refreshAll(); }""",
     'refresh 同步主题')

print('done')
