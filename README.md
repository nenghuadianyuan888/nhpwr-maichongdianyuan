# nhpwr-maichongdianyuan

脉冲电源产品站 · <https://maichongdianyuan.nhpwr.com/> · 长期托管与每日自动运营仓库。

## 托管结构

| 分支 | 内容 |
| --- | --- |
| `main` | 源码：`_generator/` 站点生成器与每日运营脚本、`.github/workflows/`、`data/backlinks.json` 外链账本、`_generator/data/` 每日文章与台账 |
| `gh-pages` | 构建后的纯静态站点（GitHub Pages 托管源；根目录含 `CNAME`、`.nojekyll`、`sitemap.xml`、`rss.xml`、`llms.txt`），由工作流自动强制推送 |

- 域名：`maichongdianyuan.nhpwr.com` → CNAME `nenghuadianyuan888.github.io`（Cloudflare DNS，仅 DNS / 灰云，直连 GitHub Pages）
- HTTPS：GitHub Pages 为自定义域自动签发 Let's Encrypt 证书并自动续期；`https-cert-watch.yml` 每周一巡检证书剩余天数与 HTTP→HTTPS 跳转

## 自动化（GitHub Actions）

| 工作流 | 时间（北京时间） | 做什么 |
| --- | --- | --- |
| `daily.yml` | 每天 07:10 | 生成当日 4 篇脉冲电源文章（全站群三站合计 10 篇：4+3+3）→ 只重建本站 → IndexNow 推送当日新增 URL（配置 `BING_API_KEY` Secret 后追加 Bing SubmitUrlBatch）→ 提交 `main` 并同步 `gh-pages` |
| `daily-backlinks.yml` | 每天 09:40 | 发布当日外链：免登录内容页 yeet.md / rentry.org / markdown.page 围绕当日最新文章发布并核验回链；免登录目录站 TerraLink / MeWebLink / ChipJourney / Zearches / DevElif 一次性提交（published / submitted_unverified / awaiting_email / failed 四种状态如实记账） → 写入 `data/backlinks.json` |
| `https-cert-watch.yml` | 每周一 09:17 | 证书剩余有效期 < 21 天或 HTTPS 异常时工作流失败（GitHub 通知管理员） |

手动触发：仓库 → Actions → 选择工作流 → Run workflow（`daily-backlinks` 可填 `force=true` 强制重发当日外链）。

可选 Secret：`BING_API_KEY`（Bing Webmaster API key，不配置也可用，IndexNow 本身已覆盖 Bing）。

## 本地运行

```bash
pip install requests
python3 _generator/daily_publish.py --site maichongdianyuan          # 生成当日文章 + 重建本站 + 输出 dist/new_urls_*.txt
python3 _generator/submit_daily.py dist/new_urls_*.txt     # IndexNow 推送
python3 _generator/daily_backlinks.py --site maichongdianyuan         # 发布外链并记账
python3 _generator/https_check.py --host maichongdianyuan.nhpwr.com --url https://maichongdianyuan.nhpwr.com/ --min-days 21
```

外链通道来源与纪律见 `.github/skills/submit-backlinks-actions/SKILL.md`（改写自 GitHub 开源 skill：`Ce-Legend/ce-legend-skills` 的 submit-backlinks、`flaqai/backlink_skills` 的 backlink-autopilot）。
