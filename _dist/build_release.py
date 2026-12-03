# -*- coding: utf-8 -*-
"""一键生成 Windows 安装包（MediaEye 安全浏览器）

流程：
  1) 清理并重建 _dist/stage（发布目录布局 = 安装后的目录布局）
  2) 复制主程序 / panel / 鼠标大师打包版 / 文档 / 默认配置
  3) 调 Inno Setup 编译出单文件安装程序 → _dist/out/*.exe
  4) 打印体积与 SHA256（发布留档）

用法：python _dist/build_release.py
前置：已 build.bat 生成 MediaEyeBrowser.exe；
      tools/MouseDash/dist/MouseDash/MouseDash.exe 已由 PyInstaller 生成
"""
import hashlib
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, '_dist')
STAGE = os.path.join(DIST, 'stage')
ISCC = os.path.join(os.environ.get('LOCALAPPDATA', ''),
                    r'Programs\Inno Setup 6\ISCC.exe')
MD = os.path.join(ROOT, 'tools', 'MouseDash')
MD_DIST = os.path.join(MD, 'dist', 'MouseDash')

def fail(msg):
    print('[FAIL] ' + msg)
    sys.exit(1)

def copy_tree(src, dst, ignore=None):
    if not os.path.isdir(src):
        print('  [skip] 缺少目录 %s' % src)
        return
    shutil.copytree(src, dst, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns(*(ignore or [])))

def main():
    # ---- 前置检查 ----
    exe = os.path.join(ROOT, 'MediaEyeBrowser.exe')
    if not os.path.isfile(exe):
        fail('缺少 MediaEyeBrowser.exe，请先运行 build.bat')
    if not os.path.isfile(os.path.join(MD_DIST, 'MouseDash.exe')):
        fail('缺少 tools/MouseDash/dist/MouseDash/MouseDash.exe（先跑 PyInstaller）')
    if not os.path.isfile(ISCC):
        fail('缺少 Inno Setup 编译器：%s' % ISCC)
    for f in ('mediaeye.default.ini', 'build_installer.iss'):
        if not os.path.isfile(os.path.join(DIST, f)):
            fail('缺少 _dist/%s' % f)
    # WebView2 引导器：缺失则自动下载（1.8MB，微软官方 fwlink；便于干净环境出包）
    boot = os.path.join(DIST, 'MicrosoftEdgeWebview2Setup.exe')
    if not os.path.isfile(boot):
        print('[i] 下载 WebView2 离线引导器…')
        try:
            import urllib.request
            urllib.request.urlretrieve('https://go.microsoft.com/fwlink/p/?LinkId=2124703', boot)
        except Exception as e:
            fail('WebView2 引导器下载失败（可手动放入 _dist/%s）：%s' % (os.path.basename(boot), e))
        if os.path.getsize(boot) < 500000:
            fail('WebView2 引导器下载不完整')
        print('    完成：%.1f MB' % (os.path.getsize(boot) / 1048576.0))

    # ---- 1) 重建 stage ----
    if os.path.isdir(STAGE):
        shutil.rmtree(STAGE)
    os.makedirs(STAGE)
    print('[1/4] 清理并重建 stage')

    # ---- 2) 铺文件 ----
    shutil.copy2(exe, os.path.join(STAGE, 'MediaEyeBrowser.exe'))
    shutil.copy2(os.path.join(ROOT, 'app.ico'), os.path.join(STAGE, 'app.ico'))
    # WebView2 加载器（主程序动态依赖，缺了会启动即退出）
    for dll in ('WebView2Loader.dll',):
        src = os.path.join(ROOT, dll)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(STAGE, dll))
        else:
            fail('缺少运行时依赖 %s' % dll)
    copy_tree(os.path.join(ROOT, 'panel'), os.path.join(STAGE, 'panel'))

    docs = os.path.join(STAGE, 'docs')
    os.makedirs(docs, exist_ok=True)
    if os.path.isfile(os.path.join(ROOT, 'README.md')):
        shutil.copy2(os.path.join(ROOT, 'README.md'), docs)
    for name in os.listdir(os.path.join(ROOT, 'docs')):
        if name.lower().endswith('.md'):
            shutil.copy2(os.path.join(ROOT, 'docs', name), docs)

    # ---- 本地离线翻译服务（MiniMT）：冻结 exe + 内置 en->zh 模型（约 81MB）----
    mt = os.path.join(ROOT, 'tools', 'MiniMT')
    mtst = os.path.join(STAGE, 'tools', 'MiniMT')
    os.makedirs(mtst, exist_ok=True)
    mt_exe = os.path.join(mt, 'MiniMT.exe')
    if not os.path.isfile(mt_exe):
        fail('缺少 tools/MiniMT/MiniMT.exe（先跑 tools/MiniMT/build_exe.bat）')
    shutil.copy2(mt_exe, mtst)
    for extra in ('server.py', 'fetch_models.py', 'README.md'):
        src2 = os.path.join(mt, extra)
        if os.path.isfile(src2):
            shutil.copy2(src2, mtst)
    mdir = os.path.join(mt, 'models', 'en-zh')
    if not os.path.isfile(os.path.join(mdir, 'model', 'model.bin')):
        fail('缺少模型 tools/MiniMT/models/en-zh/model/model.bin（先跑 fetch_models.py install en-zh）')
    copy_tree(mdir, os.path.join(mtst, 'models', 'en-zh'))
    print('      内置翻译模型 en-zh: %.1f MB' % (
        sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(mdir) for f in fs) / 1048576))

    mdst = os.path.join(STAGE, 'tools', 'MouseDash')
    os.makedirs(mdst, exist_ok=True)
    shutil.copy2(os.path.join(MD_DIST, 'MouseDash.exe'), mdst)
    copy_tree(os.path.join(MD_DIST, '_internal'), os.path.join(mdst, '_internal'))
    copy_tree(os.path.join(MD, 'docs'), os.path.join(mdst, 'docs'))
    os.makedirs(os.path.join(mdst, 'config'), exist_ok=True)
    cfg = os.path.join(MD, 'config', 'config.json')
    if os.path.isfile(cfg):
        shutil.copy2(cfg, os.path.join(mdst, 'config'))
    os.makedirs(os.path.join(mdst, 'macros'), exist_ok=True)
    msrc = os.path.join(MD, 'macros')
    for name in os.listdir(msrc):
        if name.endswith('.json') and not name.startswith('__'):
            shutil.copy2(os.path.join(msrc, name), os.path.join(mdst, 'macros'))
    for extra in ('LICENSE', 'README.md'):
        p = os.path.join(MD, extra)
        if os.path.isfile(p):
            shutil.copy2(p, mdst)

    shutil.copy2(os.path.join(DIST, 'mediaeye.default.ini'),
                 os.path.join(STAGE, 'mediaeye.ini'))
    print('[2/4] 发布目录就绪：%s' % STAGE)

    # ---- 3) 编译安装包 ----
    outdir = os.path.join(DIST, 'out')
    os.makedirs(outdir, exist_ok=True)
    print('[3/4] 调用 Inno Setup 编译…')
    r = subprocess.run([ISCC, 'build_installer.iss'], cwd=DIST,
                       capture_output=True, text=True, errors='replace')
    if r.returncode != 0:
        print(r.stdout[-3000:])
        print(r.stderr[-2000:])
        fail('Inno Setup 编译失败')

    # ---- 4) 结果 ----
    outs = [os.path.join(outdir, f) for f in os.listdir(outdir) if f.lower().endswith('.exe')]
    outs.sort(key=os.path.getmtime)
    if not outs:
        fail('未生成安装包')
    setup = outs[-1]
    size = os.path.getsize(setup)
    h = hashlib.sha256(open(setup, 'rb').read()).hexdigest()
    print('[4/4] 安装包生成成功')
    print('  路径：%s' % setup)
    print('  体积：%.1f MB' % (size / 1024.0 / 1024.0))
    print('  SHA256：%s' % h)

if __name__ == '__main__':
    main()
