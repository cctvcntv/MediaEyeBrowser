#!/bin/bash
# publish_oss.sh —— 删库重建 + 开源发布（需 delete_repo 权限；网络可达时执行）
# 1 校验权限与网络 → 2 删除旧库（旧对象彻底消失）→ 3 建公开库 → 4 推送全部提交
# 5 校验：可见性 PUBLIC / License GPL-3.0 / 旧 SHA 404 / 历史无密钥
set -u
export PATH="$PATH:/c/Program Files/GitHub CLI"
REPO="cctvcntv/MediaEyeBrowser"
cd /d/AIbrower/MediaEyeBrowser || exit 1

echo "== 0 前置检查"
SCOPES=$(gh auth status 2>&1 | grep -o "Token scopes:.*" | head -1)
echo "  scopes: $SCOPES"
case "$SCOPES" in *delete_repo*) echo "  ✓ delete_repo 已授权";; *) echo "  ✗ 缺少 delete_repo，请先授权"; exit 2;; esac
# 连通性用 gh api 探测（与后续所有 API 调用同一条链路，比 curl 更贴近真实）
OK=0
for i in 1 2 3 4 5; do
  if gh api user --jq .login >/dev/null 2>&1; then OK=1; break; fi
  echo "  … API 探活第 $i 次失败，3s 后重试"; sleep 3
done
[ "$OK" = "1" ] || { echo "  ✗ api.github.com 不可达（5 次重试均失败）"; exit 3; }
if ! git ls-remote https://github.com/cctvcntv/MediaEyeBrowser.git >/dev/null 2>&1; then
  echo "  ✗ github.com（git 通道）不可达，push 会失败，稍后重试"; exit 3
fi
echo "  ✓ API 与 git 通道均可达"

echo "== 1 删除旧库 $REPO"
gh repo delete "$REPO" --yes || { echo "  ✗ 删除失败"; exit 4; }
sleep 3

echo "== 2 重建公开库"
gh repo create "$REPO" --public \
  --description "MediaEyeBrowser —— 全网媒体智能监测平台（C++17 + Win32 + WebView2 + SQLite 桌面版，内置本地离线翻译）" \
  --disable-wiki || { echo "  ✗ 创建失败"; exit 5; }
sleep 2

echo "== 3 推送全部分支"
git remote remove origin 2>/dev/null
git remote add origin "https://github.com/$REPO.git"
git push -u origin master 2>&1 | tail -3 || { echo "  ✗ 推送失败（网络？）"; exit 6; }

echo "== 4 仓库属性"
gh repo edit "$REPO" --add-topic webview2,sqlite,win32,cpp,media-monitoring,osint,browser,python,offline-translation 2>&1 | tail -1

echo "== 5 校验"
gh repo view "$REPO" --json visibility,licenseInfo,url,defaultBranchRef \
  --jq '{visibility, license:(.licenseInfo.spdxId // "none"), branch:.defaultBranchRef.name, url}'
echo "  远端 HEAD: $(git ls-remote origin master | cut -c1-8)  本地 HEAD: $(git rev-parse --short HEAD)"
echo "  旧提交 10e1c90 可达性（应 404）:"
curl -s -o /dev/null -m 15 -w "    commits/10e1c90 -> HTTP %{http_code}\n" \
  "https://api.github.com/repos/$REPO/commits/10e1c90"
echo "  历史密钥扫描:"
python - <<'PY'
import subprocess, re
out = subprocess.run(['git','rev-list','--all','--objects'], capture_output=True, text=True,
                     encoding='utf-8', errors='replace').stdout
shas = [l.split(' ')[0] for l in out.splitlines() if l.strip()]
shas = [s for s in dict.fromkeys(shas) if re.fullmatch(r'[0-9a-f]{40}', s)]
hits = 0
for i in range(0, len(shas), 200):
    p = subprocess.run(['git','cat-file','--batch'], input='\n'.join(shas[i:i+200]),
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    hits += len(re.findall(r'(?:llm_key|sync_token)\s*=\s*[A-Za-z0-9_\-\.\+\/=]{8,}', p.stdout))
print('    命中 %d（0 = 干净）' % hits)
PY
echo "== 完成：https://github.com/$REPO"
