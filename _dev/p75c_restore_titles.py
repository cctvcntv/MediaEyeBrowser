# -*- coding: utf-8 -*-
"""恢复误删的 TITLES 常量与导航点击绑定，并做「调用但未定义函数」的静态体检"""
import re

P = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
s = open(P, encoding='utf-8', errors='replace').read()

assert 'const TITLES' not in s, 'TITLES 已存在，勿重复插入'
assert "document.querySelectorAll('.nav').forEach(n => n.onclick" not in s, '导航绑定已存在'

restore = '''const TITLES = {
  work:['平台首页','监控总览 · 平台直通 · 快捷入口'],
  browse:['自动浏览','拟人化浏览 · 方案选择 · 使用说明'],
  plans:['浏览方案','多套拟人节奏 · 站点专属'],
  alerts:['预警信息','预警管理 · 增删改查 · 数据检索'],
  stream:['实时信息','采集流水 · 分页 · AI 研判入库'],
  accounts:['账号中心','平台账号 · 登录状态 · Cookie 同步'],
  tasks:['任务中心','定时采集 · 关键词任务'],
  analysis:['智能分析','数据概览 · 趋势 · 研判历史'],
  monitor:['监控设置','词库治理 · 预警推送 · 运行指标'],
  bookmarks:['我的收藏','收藏夹 · 文件夹 · 层级管理'],
  history:['浏览历史','最近访问 · 一键清除'],
  settings:['系统设置','大模型 · 主题 · 存储管理']};
document.querySelectorAll('.nav').forEach(n => n.onclick = () => {
  switchPage(n.dataset.p);
  call('panel_nav', {page: n.dataset.p});
});

'''
anchor = 'function switchPage(name) {'
assert s.count(anchor) == 1
s = s.replace(anchor, restore + anchor, 1)
open(P, 'w', encoding='utf-8', newline='').write(s)
print('ok: TITLES + 导航绑定已恢复')

# ---- 静态体检：被调用但未定义的函数 ----
defs = set(re.findall(r'function\s+([A-Za-z_$][\w$]*)\s*\(', s))
defs |= set(re.findall(r'(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:function|\()', s))
calls = set(re.findall(r'(?<![\w.$])([A-Za-z_$][\w$]*)\s*\(', s))
builtins = set('''if for while switch catch return typeof function new delete void throw case do else try
Array Object String Number Boolean Math JSON Date RegExp Promise Set Map URL Image Event CustomEvent
parseInt parseFloat isNaN setTimeout setInterval clearTimeout clearInterval encodeURIComponent decodeURIComponent
confirm alert prompt fetch require console document window'''.split())
missing = sorted(c for c in calls - defs - builtins if c not in ('$',) and not c.startswith('webkit'))
print('可疑：被调用但无定义的标识符 →', missing[:24])
