# Goofish Agent Toolkit

<p align="center"><strong>让智能体能够流畅地读取闲鱼行情。</strong></p>

<p align="center">Windows · Python 3.10+ · Chrome / Edge · MIT License</p>

---

一个给智能体用的闲鱼能力工具箱：**一个 Skill 说明有哪些动作怎么调，一套本地 CLI 真正干活。**

它不规定流程。智能体想先看两个品类再决定查第三个，或者只想统计手上已有的数据，
都由它自己判断；工具箱只保证每个动作可预测、可组合、出错有明确去处。

## 解决的问题

「这个东西在闲鱼上到底卖多少钱？」这个问题没有官方接口可以回答，手工翻几十个链接
既慢又不准。本工具复用你已登录的浏览器，直接读页面自己发出的接口，把同类商品的
价格、想要数、标签拉平成结构化数据，再提供一层统计。

参考价值：一次 300 条样本的实测里，凭经验估算的价格比真实中位数**高估了 2–6 倍**。
这类判断只能看平台上同类商品的实际分布。

## 功能

### 会话：登录一次，之后一直用

- 启动一个**专用 Chrome**（独立 profile），不碰你日常浏览器
- 扫码一次即可；之后所有命令复用同一个会话
- 已登录时重复执行 `login` 不会刷新二维码，是安全的
- 会话失效时会自动把窗口导航到登录页，而不是让你对着搜索结果干等

### 取数：按关键词读取在售商品

一条命令跑多个关键词，每个词单独成败、单独落盘。每个商品拿到：

| 字段 | 说明 |
|---|---|
| 标题、现价 | 价格缺失（面议/拍卖）时是 `null`，不会伪造成 0 |
| 想要数 | 从标签文案解析，取不到是 `null` |
| 地区、卖家昵称 | 直接可用 |
| 标签、类目、发布时间 | 用于后续筛选与分组 |

### 统计：价格分布与机械判读

对一组商品给出 P25 / 中位 / P75 / P90 / 最高价、≥100 元占比、想要数中位数，
并附上「想要数最高的 5 条商品」和「标题高频词」——前者说明什么形态卖得动，
后者是可以直接复用的搜索词。

判读结论有五档，含义固定、可核对：

| verdict | 条件 | 含义 |
|---|---|---|
| `priceable` | 中位价 25–99 元 | 有真实成交 |
| `high_price_gap` | ≥100 元占比 >30% | 低价与高价并存 |
| `low_ticket` | 中位价 10–25 元 | 能做量，撑不起客单价 |
| `no_purchase_power` | 中位价 <10 元 | 这个品类不值钱 |
| `weak_demand` | 想要数中位数 <5 | 需求弱，价格不是主因 |

结论可以引用，也可以忽略——工具不强制你接受它的判断。

### 任意数据：不绑死在自己的产物上

`analyze --input <目录>` 能统计任何来源的 JSON，接受三种形状：
商品数组、`{"items":[…]}`、`{"keywords":{kw:[…]}}`，文件名即关键词。

### 产物：可追溯

每次采集一个独立目录，包含原始商品、统计结果、Markdown 报告与过程日志。
历史任务用 `runs` 列出，可以随时重跑统计。

## 安装

准备 Windows、Python 3.10+、本机 Chrome（或 Edge）。

```powershell
cd goofish-agent-toolkit
.\install-windows.bat
python -m goofish_agent --help
```

源码工具包，采用 editable install；请保留完整目录，移动后重新安装。
唯一依赖是 `websockets`，安装脚本会自动处理。

## 快速开始

```powershell
python -m goofish_agent doctor                 # 自检，data.ready 为 true 即可用
python -m goofish_agent login                  # 起专用浏览器，扫码一次
python -m goofish_agent search "简历优化" "BOSS直聘"
python -m goofish_agent analyze                # 分位表 + 判读
```

`analyze` 的返回里带 `data.analysis_md`，打开就是完整报告。

已有数据也可以直接统计：

```powershell
python -m goofish_agent analyze --input D:\my-data
```

## 命令一览

| 命令 | 作用 | 需要登录 | 写磁盘 |
|---|---|---|---|
| `goofish-agent doctor` | 自检：Python / 依赖 / 浏览器 / 目录 / 端口 / 登录态 | 否 | 只写探针 |
| `goofish-agent login` | 建立会话（用户扫码） | 否 | profile |
| `goofish-agent status` | 查会话、昵称、路径、历史任务数 | 否 | 否 |
| `goofish-agent search <kw...>` | 按关键词取数，建一个 run | 是 | run 目录 |
| `goofish-agent analyze` | 统计 run，或 `--input` 任意目录 | 否 | 报告 |
| `goofish-agent runs` | 列出历史 run | 否 | 否 |

`python -m goofish_agent` 与 `goofish-agent` 等价（后者需先跑安装脚本）。

### 输出约定

所有命令 stdout 只有一行 JSON，进度写 stderr：

```json
{"ok": true, "command": "search", "status": "collected", "run_id": "gf-20261126-153012-9jw5",
 "data": {"keywords": {"简历优化": {"n": 30, "priced": 30, "responses": 1}},
          "out_dir": "...\\gf-20261126-153012-9jw5"},
 "next_action": "goofish-agent analyze --run-id gf-20261126-153012-9jw5"}

{"ok": false, "command": "search",
 "error": {"code": "LOGIN_REQUIRED", "message": "未登录",
           "next_action": "goofish-agent login"}}
```

`next_action` 是建议，任务用不上就忽略。退出码用于分流：30 端口没开 / 31 没浏览器 /
32 未登录 / 33 扫码超时 / 34 抓取异常 / 35 run 不存在 / 36 样本为空 / 99 内部错误。

## 输出目录

```text
~/Desktop/goofish-output/            ← 根目录，首次运行自动创建
└── gf-20261126-153012-9jw5/         ← 每次 search 一个
    ├── run.json                     元数据与进度（含每词成败）
    ├── items/<关键词>.json          原始商品
    ├── analysis.json                统计结果（机器读）
    ├── analysis.md                  统计报告（人读）
    └── process/log.jsonl            过程日志
```

绝对路径都在返回值里（`data.out_dir` / `data.output_root` / `data.analysis_md`），不需要自己拼。
桌面不可写时（受限环境）自动回退到当前目录或系统临时目录，并在 `doctor` 的 `notes` 里说明。

## 环境变量

| 变量 | 用途 | 默认 |
|---|---|---|
| `GOOFISH_OUTPUT_DIR` | 输出根目录 | `~/Desktop/goofish-output` |
| `GOOFISH_STATE_DIR` | 状态根目录 | `%LOCALAPPDATA%\goofish-agent` |
| `GOOFISH_PROFILE_DIR` | 浏览器 profile | `<state_dir>/chrome-profile` |
| `GOOFISH_CDP_PORT` | CDP 端口 | 9222 |
| `GOOFISH_BROWSER_PATH` | 指定 Chrome/Edge | 自动探测 |

## 适用边界

- 只读：**没有**发消息、下单、出价、改价、上架、删除的能力。
- 只采集**搜索列表页**；商品详情、我买到的、我发布的都不支持。
- 每个关键词默认 1 页（约 30 条）；翻页靠滚动触发，多页更容易被平台验证。
- 需要浏览器窗口保持打开；关掉等于结束会话。
- 依赖页面结构：平台改版可能让解析返回空（表现为 `responses>0` 但 `n=0`），
  修复点集中在 `adapters/goofish.py`。
- 这是逆向工具，接口随时可能变。**不做**绕过验证码、改指纹、多账号轮换。

详见 [边界与限制](docs/LIMITS.md)。

## 安全与隐私

- 登录态只存在专用 Chrome profile，**不生成明文 cookie 文件**。
- 日志与产物里不记录用户 id，只记昵称。
- 商品数据是本机公开信息，写入本地目录，不联网上传。
- 卸载：删掉 `%LOCALAPPDATA%\goofish-agent` 与 `~/Desktop/goofish-output` 即可，无注册表、无服务。

## 给智能体用

把 [`goofish/SKILL.md`](goofish/SKILL.md) 配到智能体宿主，或让它在动手前先读这个文件。

**只有这一个 skill，而且是能力手册不是流程单**：命令怎么调、参数含义、返回哪些字段、
每种错误该做什么——没有「必须按这个顺序」的步骤。怎么组合由智能体自己判断。

`AGENTS.md` 开头是 30 秒上手摘要，其余是**开发这个仓库的协作约定**（分层、功能闭环、F 编号登记、验证门槛、Git 纪律）。

## 文档

| 文件 | 内容 |
|---|---|
| [goofish/SKILL.md](goofish/SKILL.md) | 能力手册：命令、参数、返回字段、错误分流、边界 |
| [docs/CLI_WORKFLOW.md](docs/CLI_WORKFLOW.md) | 命令细节、参数默认值、目录约定 |
| [docs/KNOWLEDGE.md](docs/KNOWLEDGE.md) | 接口字段、CDP 用法、环境坑、基线数据 |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | 分层结构、数据流、改哪里要注意、离线测试 |
| [docs/LIMITS.md](docs/LIMITS.md) | 支持与不支持、已知限制、兼容性约定 |
| [docs/REFERENCE.md](docs/REFERENCE.md) | 定价与文案经验（选读，与工具使用无关） |
| [AGENTS.md](AGENTS.md) | 开发协作约定：分层、功能闭环、功能编号登记、验证门槛、Git 纪律 |

## 开发

```powershell
python -m pytest tests -q      # 52 个用例，不需要网络和浏览器
```

离线测试覆盖字段解析（含 `.shade` 变体、`wantNum` 陷阱、空价格、BOM）、
分位数与五档判读、JSON 契约与退出码、run 目录与日志、CLI 参数与报错、
登录行为矩阵（用 monkeypatch，不碰真实浏览器）。

## License

[MIT](LICENSE)
