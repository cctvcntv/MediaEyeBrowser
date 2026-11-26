# -*- coding: utf-8 -*-
p = 'panel/panel.html'
s = open(p, encoding='utf-8').read()

o1 = '''function drawAnalysis() {
  // 智能分析页统计 = 预警信息维度（需求 5：对预警做总览/平台分布/情感占比）
  const als = P.alerts || [];'''
n1 = '''function drawAnalysis(force) {
  if (!force && !$('#cvPlat')) return;
  const cv = $('#cvPlat'), cv2 = $('#cvSent');
  // 页面刚切换（display 由 none→block）时布局未就绪 canvas 尺寸为 0 → 延迟一帧重画
  if (cv && cv.clientWidth < 10) { setTimeout(() => drawAnalysis(true), 80); return; }
  // 智能分析页统计 = 预警信息维度（需求 5：对预警做总览/平台分布/情感占比）
  const als = P.alerts || [];'''
assert s.count(o1) == 1
s = s.replace(o1, n1)

o2 = "  const st = P.stats || {};\n  const neg = als.filter(a => (a.sentiment || '') === '负面').length;"
assert s.count(o2) == 1
s = s.replace(o2, "  const neg = als.filter(a => (a.sentiment || '') === '负面').length;")

o3 = "  renderLlmForm(); bindLlm(); renderAlertInsight();"
n3 = "  renderLlmForm(); bindLlm(); renderAlertInsight();\n  drawAnalysis(true);"
assert s.count(o3) == 1
s = s.replace(o3, n3)

open(p, 'w', encoding='utf-8').write(s)
print('canvas fix ok')
