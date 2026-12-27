#!/usr/bin/env bash
# 把构建产物 dist/<sub>/ 发布到 gh-pages 分支（GitHub Pages 托管源）。
# 用法：bash _generator/publish_ghpages.sh <sub>
set -eu
SUB="${1:?usage: publish_ghpages.sh <sub>}"

echo "[1/6] prepare /tmp/ghp"
rm -rf /tmp/ghp && mkdir -p /tmp/ghp
cp -a "dist/${SUB}/." /tmp/ghp/
cd /tmp/ghp

echo "[2/6] required deploy files"
for f in .nojekyll CNAME sitemap.xml; do
  if [ ! -f "$f" ]; then echo "ERROR: missing $f in dist/${SUB}"; ls -la; exit 1; fi
done
ls -la .nojekyll CNAME _redirects _headers sitemap.xml 2>&1 || true

echo "[3/6] git init gh-pages"
git init -q -b gh-pages
git config user.name "nhpwr-bot"
git config user.email "18766446695@163.com"
git add -A
echo "[4/6] commit"
git commit -q -m "daily: $(date +%F) ${SUB} 站点发布"
git log --oneline -1

echo "[5/6] push"
if [ -z "${GH_TOKEN:-}" ]; then echo "ERROR: GH_TOKEN is empty"; exit 1; fi
git remote add origin "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git"
git push --force origin gh-pages
echo "[6/6] done"
