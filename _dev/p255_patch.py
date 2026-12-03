# -*- coding: utf-8 -*-
"""p255: 四项修正
1 「译」图标：加圆框、去掉方形色块、颜色/尺寸与其他图标一致
2 栏目改名：翻译设置→翻译引擎、模型设置→模型渠道
3 修复「获取模型」下拉只显示 3 个（datalist 会按已填值做前缀过滤 → 改真 select）
4 修复网址栏右端圆角变方（★ 按钮方形填充盖住父窗胶囊右圆角 → 由 ★ 自绘右圆角，胶囊右端与 ★ 右缘对齐）
"""
import io, sys

MAIN = r"D:\AIbrower\MediaEyeBrowser\main.cpp"
PANEL = r"D:\AIbrower\MediaEyeBrowser\panel\panel.html"
ap = []


def patch(path, edits):
    s = io.open(path, encoding="utf-8", newline="").read()
    for tag, old, new, cnt in edits:
        n = s.count(old)
        if n != cnt:
            print("[FAIL] %s / %s 期望 %d 实际 %d" % (path.split("\\")[-1], tag, cnt, n))
            print("       %r" % (old[:150],))
            sys.exit(1)
        s = s.replace(old, new, cnt)
        ap.append("%s/%s" % (path.split("\\")[-1], tag))
    io.open(path, "w", encoding="utf-8", newline="").write(s)


# ==================== main.cpp ====================
patch(MAIN, [
    # ---------- 1 图标：圆形描边，无底色 ----------
    ("1 译图标圆框",
     '''            bool hotT = GetPropW(ds->hwndItem, L"ME_HOT") != nullptr;
            COLORREF ink = g_trOn ? g_chromeAcc : (hotT || pressed ? g_chromeTextOn : g_chromeIcon);
            int hoverT = 0;
            {
                auto ht = g_hoverAnim.find(ds->hwndItem);
                if (ht != g_hoverAnim.end()) hoverT = ht->second;
            }
            COLORREF bgT = g_chromeActive;
            if (pressed) bgT = BlendCol(g_chromeActive, g_chromeAcc, 16);
            else if (g_trOn) bgT = BlendCol(g_chromeActive, g_chromeAcc, 14);
            else if (hoverT > 0) bgT = BlendCol(g_chromeActive, g_chromeTextOn, 7 * hoverT / 100);
            HBRUSH bk = CreateSolidBrush(bgT);
            FillRect(dc, &r, bk);
            DeleteObject(bk);
            if (g_trOn) {   // 开启态：药丸底 + 主色下缘，视觉与主题一致（不引入新色）
                HBRUSH pb2 = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeAcc, 14));
                HRGN pr2 = CreateRoundRectRgn(r.left + D(2), r.top + D(3), r.right - D(2), r.bottom - D(2), D(8), D(8));
                FillRgn(dc, pr2, pb2);
                DeleteObject(pr2);
                DeleteObject(pb2);
            }
            SetBkMode(dc, TRANSPARENT);''',
     '''            bool hotT = GetPropW(ds->hwndItem, L"ME_HOT") != nullptr;
            COLORREF ink = g_trOn ? g_chromeAcc : (hotT || pressed ? g_chromeTextOn : g_chromeIcon);
            // 与其余四个图标一致：无底色方形块；仅 hover 时极淡的圆形反馈
            int hoverT = 0;
            {
                auto ht = g_hoverAnim.find(ds->hwndItem);
                if (ht != g_hoverAnim.end()) hoverT = ht->second;
            }
            int cxT = (r.left + r.right) / 2, cyT = (r.top + r.bottom) / 2;
            int radT = (std::min)((r.right - r.left), (r.bottom - r.top)) * 44 / 100;   // 圆框半径
            if (hoverT > 0 || pressed) {
                HBRUSH hb = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, (pressed ? 9 : 5 * hoverT / 100)));
                HGDIOBJ ob0 = SelectObject(dc, hb);
                HGDIOBJ op0 = SelectObject(dc, GetStockObject(NULL_PEN));
                Ellipse(dc, cxT - radT, cyT - radT, cxT + radT, cyT + radT);
                SelectObject(dc, op0); SelectObject(dc, ob0);
                DeleteObject(hb);
            }
            {   // 圆框：关闭=主题图标色，开启=主题主色（与本图标文字同色）
                HPEN pen = CreatePen(PS_SOLID, (std::max)(1, D(2)), ink);
                HGDIOBJ op = SelectObject(dc, pen);
                HGDIOBJ ob = SelectObject(dc, GetStockObject(NULL_BRUSH));
                Ellipse(dc, cxT - radT, cyT - radT, cxT + radT, cyT + radT);
                SelectObject(dc, ob); SelectObject(dc, op);
                DeleteObject(pen);
            }
            SetBkMode(dc, TRANSPARENT);''', 1),
    # 字号略缩，给圆框留白，视觉与其他图标等大
    ("1b 字号微调", "                    lf.lfHeight = -(int)D(15);", "                    lf.lfHeight = -(int)D(12);", 1),

    # ---------- 4 网址栏右端圆角：胶囊右端与 ★ 右缘对齐 ----------
    ("4a 胶囊宽度",
     "int px = D(112), py = D(32), pw = rc.right - D(204) - D(112), ph = D(26);",
     "int px = D(112), py = D(32), pw = rc.right - D(206) - D(112), ph = D(26);", 1),
    ("4b 布局 pillW", "int pillW = rc.right - D(204) - D(112);", "int pillW = rc.right - D(206) - D(112);", 1),
    # ★ 自绘：左方右圆，接上父窗胶囊的右端
    ("4c ★ 右圆角",
     '''            RECT pr2 = { r.left, r.top + off, r.right, r.top + off + D(26) };
            HBRUSH pb2 = CreateSolidBrush(pillC);
            FillRect(dc, &pr2, pb2);
            DeleteObject(pb2);''',
     '''            // 左方右圆：与父窗胶囊右端圆角拼合，避免右端变成直角
            {
                const int ph2 = D(26), rad2 = ph2 / 2;
                HRGN g1 = CreateRoundRectRgn(r.left + 1, r.top + off, r.right + 1, r.top + off + ph2, ph2, ph2);
                HRGN g2 = CreateRectRgn(r.left, r.top + off, r.right - rad2, r.top + off + ph2);
                CombineRgn(g1, g1, g2, RGN_OR);
                HBRUSH pb2 = CreateSolidBrush(pillC);
                FillRgn(dc, g1, pb2);
                DeleteObject(pb2); DeleteObject(g1); DeleteObject(g2);
            }''', 1),
])

# ==================== panel.html ====================
patch(PANEL, [
    # ---------- 2 栏目改名 ----------
    ("2a 导航文案",
     '''  <div class="nav" data-p="translate"><span class="ico">译</span>翻译设置</div>
  <div class="nav" data-p="models"><span class="ico">🧩</span>模型设置</div>''',
     '''  <div class="nav" data-p="translate"><span class="ico">译</span>翻译引擎</div>
  <div class="nav" data-p="models"><span class="ico">🧩</span>模型渠道</div>''', 1),
    ("2b TITLES",
     """  translate:['翻译设置','本地离线模型 · 大模型 · 左右对照翻译'],
  models:['模型设置','多渠道 · 获取模型列表 · 默认模型'],""",
     """  translate:['翻译引擎','本地离线模型 · 大模型 · 左右对照翻译'],
  models:['模型渠道','多渠道 · 获取模型列表 · 默认渠道'],""", 1),
    ("2c 系统设置指引",
     '前往模型设置 →', '前往模型渠道 →', 1),
    ("2d 页面标题",
     '''<span class="dot" style="background:linear-gradient(135deg,#7c3aed,#2563eb)"></span>大模型渠道''',
     '''<span class="dot" style="background:linear-gradient(135deg,#7c3aed,#2563eb)"></span>模型渠道''', 1),

    # ---------- 3 模型下拉：datalist → select（datalist 会按已填值前缀过滤，导致"只显示 3 个"）----------
    ("3a 改用 select",
     '''        <label style="display:flex;align-items:center;gap:7px">默认模型
          <input id="chModel" placeholder="deepseek-chat" list="chModelList" style="min-width:220px">
          <datalist id="chModelList"></datalist></label>''',
     '''        <label style="display:flex;align-items:center;gap:7px">默认模型
          <input id="chModel" placeholder="deepseek-chat" style="min-width:220px">
          <select id="chModelSel" style="min-width:240px"><option value="">（点「获取模型」后从列表选择）</option></select></label>''', 1),
    ("3b 填充逻辑",
     '''function onModels(x) {
  const dl = $('#chModelList'); if (!dl) return;
  const list = x.models || [];
  dl.innerHTML = list.map(m => `<option value="${esc(m)}">`).join('');
  $('#chMsg').textContent = x.ok ? ('已获取 ' + list.length + ' 个模型，点击输入框选择')
                                 : (x.msg || '获取失败');
  if (x.ok && list.length && !$('#chModel').value) $('#chModel').value = list[0];
}''',
     '''function onModels(x) {
  const sel = $('#chModelSel'); if (!sel) return;
  const list = x.models || [];
  sel.innerHTML = '<option value="">（共 ' + list.length + ' 个，请选择）</option>' +
                  list.map(m => `<option value="${esc(m)}">${esc(m)}</option>`).join('');
  sel.onchange = () => { if (sel.value) $('#chModel').value = sel.value; };
  $('#chMsg').textContent = x.ok ? ('已获取 ' + list.length + ' 个模型，请在下拉框中选择')
                                 : (x.msg || '获取失败');
  if (x.ok && list.length) {
    const cur = ($('#chModel').value || '').trim();
    if (!cur) { $('#chModel').value = list[0]; sel.value = list[0]; }
    else if (list.includes(cur)) sel.value = cur;
  }
}''', 1),
    ("3c 编辑时回填下拉",
     '''  const dl = $('#chModelList'); if (dl) dl.innerHTML = (c.models || '').split(',').filter(Boolean)
    .map(m => `<option value="${esc(m)}">`).join('');''',
     '''  const sel = $('#chModelSel');
  if (sel) {
    const ms = (c.models || '').split(',').filter(Boolean);
    sel.innerHTML = '<option value="">（共 ' + ms.length + ' 个，请选择）</option>' +
      ms.map(m => `<option value="${esc(m)}"${m === c.model ? ' selected' : ''}>${esc(m)}</option>`).join('');
    sel.onchange = () => { if (sel.value) $('#chModel').value = sel.value; };
  }''', 1),
    ("3d 保存时不再读 datalist",
     "      models: Array.from(($('#chModelList') || {}).children || []).map(o => o.value).join(',') });",
     "      models: Array.from(($('#chModelSel') || {}).options || []).map(o => o.value).filter(Boolean).join(',') });", 1),
    ("3e 清空表单",
     "  const dl = $('#chModelList'); if (dl) dl.innerHTML = '';",
     "  const sel = $('#chModelSel'); if (sel) sel.innerHTML = '<option value=\"\">（点「获取模型」后从列表选择）</option>';", 1),
])
print("[OK] 应用 %d 处：" % len(ap))
for a in ap:
    print("     -", a)
