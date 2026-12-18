# 命令速查（hw-data.py）

所有命令都是 `python3 {baseDir}/scripts/hw-data.py [--limit N] <命令> <子命令> [参数]`。
`--limit N` 控制返回里每个列表最多保留几条（默认 20，0 = 不截），写在命令前后都可以。
输出 JSON：成功 `{"ok":true,"data":...}`，失败 `{"ok":false,"error":"..."}`。

## 通用

| 命令 | 说明 |
|---|---|
| `check` | 检查地址和钥匙；返回数据最近更新时间 |
| `meta` | 可用的品牌、品类、关键词、三个索引的最近更新时间（秒级时间戳） |

## TikTok 视频、账号、话题

### `videos search`（视频搜索，按播放等排序）
`--keyword` 文案/话题关键词　`--country` 市场代码（FR DE ES IT SA AE TH MY US）　`--brand` 品牌（按视频里认出的机型）
`--category` 折叠屏/手机/耳机/手表/平板/品牌活动　`--model` 机型，如 `Galaxy Z Fold8`　`--creator local|overseas`（要和 --country 一起用：博主就在这个市场 / 在别的国家）
`--days` 只看最近几天发布的　`--sort-by` play_count（默认）/ digg_count / interaction_count / create_time / market_count
`--page` `--page-size`（最大 100）
返回 `{total, list:[{aweme_id, desc, play_count, digg_count, comment_count, share_count, author_unique_id, region, models, model_brands, cover_url, ...}]}`

### `accounts search`（账号，含各品牌官号和竞品官号）
`--keyword` `--brand` `--account-type` `--market` `--sort-by`（follower_count 默认 / heart_count / video_count）`--page` `--page-size`
> 不确定 `--account-type` 取值时先不带它，看返回里的 `account_type` 字段再用。

### `accounts get --sec-uid <sec_uid>`
账号详情 + 最近 20 条作品。`sec_uid` 从 `accounts search` 的结果里取。

### `hashtags trending --country <代码>`
`--source official`（默认，官方榜）/ `app`（App 内实时榜）　`--snapshot-date YYYY-MM-DD` 看某天的快照　`--page` `--page-size`
返回里带实际使用的 `snapshot_date`，回答时要说明"榜单日期"。

### `comments get --aweme-id <视频ID>`
只读已缓存的热门评论（不会触发抓取）。`status` 为 `none`、列表为空，表示这条视频还没人在平台上抓过评论。

## 洞察（TikTok）

| 命令 | 参数 | 说明 |
|---|---|---|
| `insight overview` | `--category` `--country` | 品类大盘：各品牌播放份额、华为排名和份额、领先者、5 个品类的排名、9 个市场的对比、播放最高的 6 条视频 |
| `insight creators` | `--category` `--country` `--origin local\|overseas` `--brand` `--focus no_self` `--sort plays\|videos\|followers\|avg` | 达人库：把所有视频的博主汇总成名单（品牌官号不算）。`--focus no_self` = 聊过竞品、没聊过华为的达人；`--brand 三星` = 聊过三星的达人。返回前 100 位 |
| `insight sponsored` | `--category` `--country` | 竞品达人投放：带"品牌合作/广告"标记的视频，各品牌的投放条数、播放、达人数，和自然内容对比。`coverage.since` 之前的数据没有这个标记 |
| `insight launches` | — | 发布会列表（含我方新品和对标机型） |
| `insight launch` | `--id <发布会 id>` | 一场发布会：各机型视频数、播放、达人数、9 个市场分布、最近 10 周走势、前 5 位第三方博主、每个机型前 3 条视频 |
| `insight campaign` | `--since YYYY-MM-DD` | 品牌活动（如 XMAGE）：我方活动话题和官号发布的表现 |
| `insight account-report` | `--uid <官号> --since --until --hashtag` | 一个官号一段时间的发布报告：按月汇总、话题、逐条。官号必须是平台跟踪的号；更早的作品库里没有就是看不到 |
| `insight launch-data` | — | 客户自己账号导出的发布会热门内容（Q3/Q4）：整体和按内容类型的平均数据、Q4 相对 Q3 的变化幅度 |

## Instagram / 社媒（一律带 `--platform instagram`）

| 命令 | 参数 | 说明 |
|---|---|---|
| `social platforms` | — | 有哪些社媒平台 |
| `social accounts` | `--platform` | 跟踪的官号（华为 + 竞品） |
| `social overview` | `--platform --since` | 帖子/互动总览 |
| `social posts` | `--platform --q --brand --scope official --sort plays\|likes\|new --since --page --page-size` | 帖子列表；`--scope official` 只看跟踪的官号发的；含付费合作标记 |
| `social insight-overview` | `--platform --category` | 品类份额（同 TikTok 的 overview，社媒不分市场） |
| `social creators` | `--platform --category --brand --focus no_self --sort` | 达人库 |
| `social sponsored` | `--platform --category` | 竞品达人投放 |
| `social launches` / `social launch` | `--platform --id` | 发布会 |
| `social account-report` | `--platform --uid --since --until --hashtag` | 官号发布报告 |

## 常用组合

- **"折叠屏里华为排第几？哪个市场最弱？"** → `insight overview --category 折叠屏`，看 `self.rank`、`markets[].self_rank`。
- **"德国哪些本地博主在讲三星折叠屏但没讲过华为？"** → `insight creators --category 折叠屏 --country DE --origin local --brand 三星 --focus no_self`。
- **"12-10 发布会 Pura X Max 声量怎么样？"** → `insight launches` 拿 id → `insight launch --id <id>`。
- **"官号这半年哪个月最好？"** → `insight account-report --uid huaweimobile --since 2026-04-01`，看 `months`。
- **"这季度发布会内容比上季度好还是差？"** → `insight launch-data`，用 `compare` 里的变化幅度，注意 Q4 内容发布时间短。
