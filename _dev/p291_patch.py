# -*- coding: utf-8 -*-
"""p291: 存储卡 UI（分割线 + 完整备份/恢复）+ 测试用 force 跳过确认"""
import io, sys

MAIN = r"D:\AIbrower\MediaEyeBrowser\main.cpp"
PNL = r"D:\AIbrower\MediaEyeBrowser\panel\panel.html"
done = []


def patch(path, edits):
    s = io.open(path, encoding="utf-8", newline="").read()
    for tag, old, new, cnt in edits:
        n = s.count(old)
        if n != cnt:
            print("[FAIL] %s/%s 期望 %d 实际 %d\n  %r" % (path.split("\\")[-1], tag, cnt, n, old[:150]))
            sys.exit(1)
        s = s.replace(old, new, cnt)
        done.append(tag)
    io.open(path, "w", encoding="utf-8", newline="").write(s)


patch(MAIN, [
    # 1) CfgRestore 增加 force 参数
    ("1 force 参数",
     'static void CfgRestore(const std::string& wantPath);',
     'static void CfgRestore(const std::string& wantPath, bool force = false);', 1),
    ("1b 定义签名",
     'static void CfgRestore(const std::string& wantPath) {',
     'static void CfgRestore(const std::string& wantPath, bool force) {', 1),
    ("1c 跳过确认",
     '''    if (MessageBoxW(g_hwnd, u8to16(msgText).c_str(), L"恢复全部配置与数据",
                    MB_ICONWARNING | MB_YESNO | MB_DEFBUTTON2) != IDYES) {
        CfgReport("cfg_result", false, "已取消恢复"); return;
    }''',
     '''    if (!force && MessageBoxW(g_hwnd, u8to16(msgText).c_str(), L"恢复全部配置与数据",
                              MB_ICONWARNING | MB_YESNO | MB_DEFBUTTON2) != IDYES) {
        CfgReport("cfg_result", false, "已取消恢复"); return;
    }''', 1),
    # 2) 分发传 force
    ("2 分发",
     '        CfgRestore(P("path"));                             // 含模态确认框 → 必须 UI 线程',
     '        CfgRestore(P("path"), P("force") == "1");          // 含模态确认框 → 必须 UI 线程（force=1 供自动化测试）', 1),
])

patch(PNL, [
    # 3) 分割线 + 完整备份/恢复区块
    ("3 UI 区块",
     '''          <div class="dim" id="bkState" style="font-size:12.5px;margin-top:8px">— 未启用</div>
        </div>
      </div>''',
     '''          <div class="dim" id="bkState" style="font-size:12.5px;margin-top:8px">— 未启用</div>
        </div>
        <div style="margin-top:14px;padding-top:12px;border-top:1px solid var(--line)">
          <div style="font-size:13px;margin-bottom:8px"><b>完整配置备份 / 恢复</b>
            <span class="dim" style="font-size:12px">— 打包全部数据与设置：收藏 · 关键词 · 账号 · 帖子 · 预警 · 模型渠道 · 主题与全部选项</span></div>
          <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap">
            <button type="button" class="ghost sm" id="btnCfgBackup">备份全部配置</button>
            <button type="button" class="ghost sm" id="btnCfgRestore">恢复全部配置</button>
            <span class="dim" style="font-size:12px">文件格式 .mebbak（内含 manifest.json + 数据库 + 设置，可用 7-Zip 打开核对）</span>
          </div>
          <div class="dim" id="cfgState" style="font-size:12.5px;margin-top:8px">— 尚未备份</div>
        </div>
      </div>''', 1),

    # 4) 消息处理
    ("4 cfg_result",
     "  if (d.type === 'tr_status') {",
     '''  if (d.type === 'cfg_result') {
    const x = d.data || {};
    const el = $('#cfgState');
    if (el) el.textContent = (x.ok ? '✔ ' : '✖ ') + (x.msg || '') + (x.path ? '' : '');
    showToast(x.msg || (x.ok ? '完成' : '失败'));
  }
  if (d.type === 'tr_status') {''', 1),

    # 5) 按钮绑定（bindSync 内已有 settings 页绑定，追加即可）
    ("5 按钮绑定",
     "  if (name === 'settings') { bindSync(); call('sync_get'); bindBackup(); call('backup_get'); }",
     '''  if (name === 'settings') { bindSync(); call('sync_get'); bindBackup(); call('backup_get'); bindCfgIO(); }''', 1),
])

# 6) 追加 bindCfgIO 函数（放在 bindSync 之前）
s = io.open(PNL, encoding="utf-8", newline="").read()
anchor = "function bindSync()"
assert s.count(anchor) == 1
fn = '''function bindCfgIO() {
  const b1 = $('#btnCfgBackup'), b2 = $('#btnCfgRestore');
  if (!b1 || b1.__b) return;
  b1.__b = 1;
  b1.onclick = () => {
    b1.disabled = true; $('#cfgState').textContent = '正在备份全部配置…';
    call('cfg_backup', {});
    setTimeout(() => { b1.disabled = false; }, 60000);
  };
  b2.onclick = () => {
    if (!confirm('恢复会覆盖当前全部数据与设置（当前数据会先自动备份到 backup\\\\pre_restore_*，程序随后自动重启）。\\n\\n继续？')) return;
    b2.disabled = true; $('#cfgState').textContent = '正在恢复…';
    call('cfg_restore', {});
    setTimeout(() => { b2.disabled = false; }, 90000);
  };
}

'''
io.open(PNL, "w", encoding="utf-8", newline="").write(s.replace(anchor, fn + anchor, 1))
done.append("6 bindCfgIO")
print("[OK] 应用 %d 处: %s" % (len(done), ", ".join(done)))
