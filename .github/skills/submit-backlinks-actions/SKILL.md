# submit-backlinks-actions（服务器侧无浏览器版）

来源（GitHub 开源 skill，经改造后在 GitHub Actions 内无浏览器运行）：

- `Ce-Legend/ce-legend-skills` → `submit-backlinks`
- `flaqai/backlink_skills` → `backlink-autopilot`

## 与原 skill 的差异

| 原 skill | 本仓库实现 |
| --- | --- |
| 浏览器/登录态提交目录站与社交平台 | 仅使用免费、免注册、无验证码、公开可核验的通道，在 Actions 中纯 HTTP 运行 |
| 本地手动执行 | 每天 09:40（北京时间）由 `.github/workflows/daily-backlinks.yml` 自动执行 |
| 只看提交响应 | 提交后重新抓取公开页，确认存在指向本站的 `<a href>` 才记为 `published`，并记录 `rel` |
| 无账本 | `data/backlinks.json` 入库：记录 date / platform / topic_title / article_url / target_url / public_url / status / link_verified / rel / http_status / verified_at / error |

## 通道

- 免登录内容页（每日）：`yeet.md`、`rentry.org`、`markdown.page` —— 围绕当日最新文章发布摘要 + 官网/文章/产品链接
- 免登录目录站（每站一次性）：`TerraLink (rjcwild.xyz)`、`DevElif (develif.com/api/submit)`

## 纪律

- 不保存任何私有 token / Cookie；账本只记录公开 URL
- 按 (date, platform) 去重；`FORCE_BACKLINKS=true` 可强制重发
- 当日没有任何 `published` 记录时工作流返回非 0（GitHub 会通知）

## 运行

```bash
python3 _generator/daily_backlinks.py --site maichongdianyuan
```

## 每日自动文章（配套）

- `_generator/daily_gen.py`：三站场景库 + 12 类写作角度 + 数值核算生成器，幂等（同日重复运行跳过）
- `_generator/daily_publish.py`：生成 → 只重建本站 → 输出新增 URL 清单 → 写 `_generator/data/daily_log.json`
- `_generator/submit_daily.py`：IndexNow 推送新增 URL（+ 可选 Bing SubmitUrlBatch）
- `_generator/https_check.py`：HTTPS 证书剩余天数、HTTPS 可用性、HTTP→HTTPS 跳转巡检
