---
name: goofish
description: 智能体操作闲鱼的一组能力：建立登录会话、按关键词读取在售行情、统计价格分布、检索本地采集产物。只读、全部 JSON 输出、六个命令。适用于需要"从闲鱼取真实数据"或"对已有商品数据做统计"的任何任务；不含下单、改价、发消息等写操作。
---

# 闲鱼能力接口

这是给智能体用的**动作集合**，不是流程。没有"必须先 A 再 B"的规定——按你的任务挑命令。

## 命令索引

| 命令 | 干什么 | 副作用 | 典型耗时 |
|---|---|---|---|
| `goofish-agent doctor` | 自检：Python/websockets/Chrome/目录/端口/登录态 | 无（只写探针文件） | <2s |
| `goofish-agent login` | 起专用 Chrome 并等用户扫码 | 可能启动浏览器进程 | 扫码为止（默认 180s 上限） |
| `goofish-agent status` | 查当前会话：登录态/昵称/路径/历史任务数 | 无 | <2s |
| `goofish-agent search <kw...>` | 按关键词读取在售商品 | 新建一个 run 目录 | 每词约 10–15s |
| `goofish-agent analyze` | 对商品列表做价格分布与判读 | 写 analysis.md/json | <1s |
| `goofish-agent runs` | 列出历史 run | 无 | <1s |

命令前缀：`python -m goofish_agent` 与 `goofish-agent` 等价（后者需先跑 `install-windows.bat`）。

## 输出约定

所有命令 stdout 只有一行 JSON；进度写 stderr。

```json
// 成功
{"ok": true, "command": "search", "status": "collected", "run_id": "gf-...",
 "data": {...}, "next_action": "goofish-agent analyze --run-id gf-..."}
// 失败
{"ok": false, "command": "search",
 "error": {"code": "LOGIN_REQUIRED", "message": "...", "next_action": "goofish-agent login"}}
```

`next_action` 是一句可直接执行的话。**它是建议不是命令**——你的任务用不上就忽略它。

## 能力 A：会话

### doctor

```powershell
goofish-agent doctor [--port 9222] [--skip-browser]
```

返回 `data.checks[]`，每项 `{name, ok, detail, hint?}`；`data.ready` 是全通过。
`--skip-browser` 只查本地（不碰端口和登录态）。

什么时候用：第一次上手、命令报错后、换了机器。**不是每个任务都必须先跑**。

### login

```powershell
goofish-agent login [--port 9222] [--timeout 180] [--no-wait] [--reset] [--headless]
```

| 现状 | 行为 |
|---|---|
| 端口开着且已登录 | 返回 `already_logged_in`，**不动现场**（不刷新二维码） |
| 端口开着但未登录 | 打开登录页并等待，不重启浏览器 |
| 端口没开 | 启动专用 Chrome（独立 profile）后等待 |
| 超时 | 退出码 33，`next_action` 让你确认扫码后重跑 |

**登录必须由用户亲手掌扫码。** 你无法代替；也不存在"读一个 cookie 文件"的路径——本工具不生成 cookie 文件。

`--reset` 只在浏览器已关闭时可用，用于清 profile 重来。

### status

```powershell
goofish-agent status [--port 9222]
```

返回 `cdp_alive` / `logged_in` / `cookie_count` / `cookie_domains` / `nick` / `runs`，
以及 `profile_dir` `state_dir` `output_root` 三个路径。排障先看返回里的路径，不要自己拼。

## 能力 B：取数

### search

```powershell
goofish-agent search "关键词A" ["关键词B" ...] [--limit 30] [--pages 1]
                       [--sleep 4] [--settle 8] [--dry-run] [--port 9222]
```

| 参数 | 默认 | 说明 |
|---|---|---|
| `keywords` | 必填 | 一个或多个；每个词单独抓、单独落盘 |
| `--limit` | 30 | 每词保留条数（页面相关性顺序，截尾） |
| `--pages` | 1 | 每词抓几页；≥2 靠滚动触发懒加载，更慢也更容易被验证 |
| `--sleep` | 4 | 词之间停顿秒数 |
| `--settle` | 8 | 打开页面后等接口落地的秒数，网络慢可到 12 |
| `--dry-run` | 关 | 只校验登录态与参数，不抓 |

返回：

```json
"data": {"keywords": {"简历优化": {"n": 30, "priced": 30, "responses": 1}},
         "total_items": 30, "pages_per_keyword": 1,
         "out_dir": "...\\gf-20261126-150445-ajie",
         "output_root": "...\\goofish-output"}
```

字段含义：
- `n`：解析出的商品条数。
- `priced`：其中价格非空的条数（面议/拍卖会缺失价格）。
- `responses`：捕获到的接口响应条数。**`responses>0` 而 `n==0` 说明抓到了 `.shade` 壳接口**，
  属于已知问题，别当成"被风控"。

副作用：新建 `output_root/gf-<时间>-<随机>/`，写 `items/<关键词>.json` 和 `run.json`。

**每个词单独成败**：某词失败不影响其他词；失败信息留在 `run.json` 的 `results` 里。

## 能力 C：算数与产物

### analyze

```powershell
goofish-agent analyze                      # 最近一个 run
goofish-agent analyze --run-id gf-...
goofish-agent analyze --input D:\my-data   # 任意目录的 JSON，不依赖 search
```

`--input` 接受三种 JSON 形状：商品数组、`{"items":[...]}`、`{"keywords":{kw:[...]}}`。
一个目录里可以有多个文件，文件名就是关键词名。

返回每个关键词的 `n` / `median` / `p90` / `ge100_share` / `want_median` / `verdict` / `verdict_text`，
并写 `analysis.md`（分位表 + 判读明细 + 想要数 Top5 + 标题高频词）与 `analysis.json`。

`verdict` 是工具给的机械判断，取值和含义固定：

| verdict | 触发条件 | 话术 |
|---|---|---|
| `priceable` | 中位价 25–99 元 | 有真实成交 |
| `high_price_gap` | ≥100 元商品占比 >30% | 低价高价并存 |
| `low_ticket` | 中位价 10–25 元 | 能做量，撑不起客单价 |
| `no_purchase_power` | 中位价 <10 元 | 这个品类不值钱 |
| `weak_demand` | 想要中位数 <5 | 需求弱，价格不是主因 |

你可以直接引用 `verdict_text`，也可以自己按 `analysis.json` 的原始数字做别的判断——
**工具不强制你接受它的结论**。

### runs

```powershell
goofish-agent runs [--limit 20]
```

返回 `run_id` / `created_at` / `status` / `keywords` / `items` / `out_dir`。
`status`：`created` → `running` → `collected` → `analyzed`（中途失败会停在 `running`）。

## 商品数据结构（items/*.json 里每一行）

| 字段 | 类型 | 说明 |
|---|---|---|
| `item_id` | str | 商品 id，可拼 `https://www.goofish.com/item?id=<id>` |
| `title` | str | 标题 |
| `price` | float \| null | 现价；面议/拍卖为 `null`（不是 0） |
| `want` | int \| null | "N人想要"；无该标签时为 `null`（不是 0） |
| `area` | str | 地区 |
| `nick` | str | 卖家昵称 |
| `publish_time` | str | 发布时间戳（毫秒字符串） |
| `category_id` | str | 类目 id |
| `tags` | list[str] | 标签文案（"回复超快"/"包邮"…） |

输出目录：

```text
<output_root>/<run_id>/
├── run.json           元数据与进度（含每词成败）
├── items/<关键词>.json  商品数组
├── analysis.json      统计结果
├── analysis.md        统计报告
└── process/log.jsonl  过程日志
```

`output_root` 默认 `~/Desktop/goofish-output`（自动创建）；桌面不可写时回退到当前目录或
系统临时目录。**绝对路径看返回值，不要自己拼。**

## 出错怎么办

| 退出码 | code | 含义 | 你该做什么 |
|---|---|---|---|
| 30 | `CDP_NOT_RUNNING` | 端口没监听 | `login`（或让用户开窗口） |
| 31 | `BROWSER_NOT_FOUND` | 没有 Chrome/Edge | 让用户装，或设 `GOOFISH_BROWSER_PATH` |
| 32 | `LOGIN_REQUIRED` | 未登录 | 让用户在窗口扫码，再 `status` |
| 33 | `LOGIN_TIMEOUT` | 等扫码超时 | 确认扫码完成，最多再试一次 |
| 34 | `SCRAPE_FAILED` | 抓取异常 | 报给维护者；不要连试 |
| 35 | `RUN_NOT_FOUND` | run 不存在 | `runs` 拿正确 id |
| 36 | `NO_DATA` | 样本为 0 | 先 `status`；再单独重抓一词一次 |
| 99 | `INTERNAL` | 内部错误 | 把 `message` 原文转给用户 |

**重试纪律**：只有 30/32/33/36 值得再试一次；34/99 不要重试。
同一个关键词连续失败两次就停手，把原始报错交给用户。

## 边界（别越线）

- **只读**：没有发消息、下单、出价、改价、上架、删除的能力，别假装有。
- 一个浏览器 profile 一个账号；不要并发跑多个 `search`（会互相跳页）。
- 关键词间隔别低于 3 秒；一次会话建议 ≤6 个词。
- 抓不到就停。连续重试是最快把账号推进风控的方式。
- 不要说"cookie 已保存到某文件"——不存在这个文件。

## 组合示例

以下只是**参考用法**，不是必做流程：

| 你想知道 | 可以怎么组合 |
|---|---|
| 某个词现在什么价 | `search "词"` → `analyze` |
| 两个品类谁的客单价更高 | `search "A" "B"` → `analyze` 看 `median` |
| 我手上这份数据（别处导的）分布如何 | `analyze --input <目录>` |
| 上次采的还在不在 | `runs` → `analyze --run-id <id>` |
| 为什么命令报错 | `status` → 按 `next_action` 修 |

需要"看完价格顺便写文案/定价格档位"时，方法在 `docs/REFERENCE.md`，
那是参考资料，不是这个工具的运行要求。
