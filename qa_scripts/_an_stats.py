# -*- coding: utf-8 -*-
p = 'panel/panel.html'
s = open(p, encoding='utf-8').read()

# 1) 总览卡 → 预警语义
o1 = '''    <div class="card"><h3><span class="dot"></span>总览</h3>
      <div class="stats">
        <div class="stat c"><b id="anTotal">0</b><span>总采集</span></div>
        <div class="stat g"><b id="anPos">0</b><span>正面</span></div>
        <div class="stat"><b id="anNeu">0</b><span>中性</span></div>
        <div class="stat n"><b id="anNeg">0</b><span>负面</span></div>
      </div>
    </div>
    <div class="grid g2">
      <div class="card"><h3><span class="dot"></span>平台分布</h3><canvas id="cvPlat"></canvas></div>
      <div class="card"><h3><span class="dot"></span>情感占比</h3><canvas id="cvSent"></canvas></div>
    </div>'''
n1 = '''    <div class="card"><h3><span class="dot"></span>总览 <span class="dim" style="font-size:11px">— 基于全部预警信息统计</span></h3>
      <div class="stats">
        <div class="stat c"><b id="anTotal">0</b><span>预警总数</span></div>
        <div class="stat g"><b id="anPos">0</b><span>正面</span></div>
        <div class="stat"><b id="anNeu">0</b><span>中性</span></div>
        <div class="stat n"><b id="anNeg">0</b><span>负面</span></div>
      </div>
    </div>
    <div class="grid g2">
      <div class="card"><h3><span class="dot"></span>平台分布 <span class="dim" style="font-size:11px">— 预警来源平台 Top</span></h3><canvas id="cvPlat"></canvas></div>
      <div class="card"><h3><span class="dot"></span>情感占比 <span class="dim" style="font-size:11px">— 预警情感分布</span></h3><canvas id="cvSent"></canvas></div>
    </div>'''
assert s.count(o1) == 1
s = s.replace(o1, n1)

# 2) drawAnalysis → 预警统计版
o2 = '''function drawAnalysis() {
  const st = P.stats || {};
  drawBar($('#cvPlat'), (st.platforms || []).map(x => ({l: pfMeta(x.p).n, v: x.v})), '#22d3ee');
  drawDonut($('#cvSent'), [{l:'正面',v:st.pos||0,c:'#34d399'},{l:'中性',v:st.neu||0,c:'#8b96ad'},{l:'负面',v:st.neg||0,c:'#f87171'}]);
}'''
n2 = '''function drawAnalysis() {
  // 智能分析页统计 = 预警信息维度（需求 5：对预警做总览/平台分布/情感占比）
  const als = P.alerts || [];
  const st = P.stats || {};
  const neg = als.filter(a => (a.sentiment || '') === '负面').length;
  const pos = als.filter(a => (a.sentiment || '') === '正面').length;
  const neu = als.length - neg - pos;
  $('#anTotal').textContent = als.length;
  $('#anPos').textContent = pos;
  $('#anNeu').textContent = neu;
  $('#anNeg').textContent = neg;
  // 平台分布：预警来源计数（Top 12）
  const pc = {};
  als.forEach(a => { const k = a.platform || '未知'; pc[k] = (pc[k] || 0) + 1; });
  const platTop = Object.entries(pc).sort((a, b) => b[1] - a[1]).slice(0, 12)
    .map(x => ({l: pfMeta(x[0]).n.length > 6 ? pfMeta(x[0]).n.slice(0, 6) : pfMeta(x[0]).n, v: x[1]}));
  drawBar($('#cvPlat'), platTop, '#22d3ee');
  drawDonut($('#cvSent'), [{l:'正面',v:pos,c:'#34d399'},{l:'中性',v:neu,c:'#8b96ad'},{l:'负面',v:neg,c:'#f87171'}]);
}'''
assert s.count(o2) == 1
s = s.replace(o2, n2)

# 3) refreshAll 移除旧 an* 四行（避免旧采集值闪烁/覆盖）
o3 = "  $('#anTotal').textContent = st.total || 0;\n  $('#anPos').textContent = st.pos || 0;\n  $('#anNeu').textContent = st.neu || 0;\n  $('#anNeg').textContent = st.neg || 0;\n"
assert s.count(o3) == 1
s = s.replace(o3, '')
# 注意：如果 drawAnalysis 只在切页时调用，refresh 后切 analysis 页前可能旧值 —— switchPage 会调，OK

open(p, 'w', encoding='utf-8').write(s)
print('analysis alerts stats ok')
