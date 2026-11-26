# 数据来源与接口说明（KNOWLEDGE）

> 这一页记录本项目依赖的平台事实：接口名、字段路径、CDP 用法、环境坑，以及判读阈值的
> **基线数据**（2026-11-26，10 个关键词 × 30 条实采）。
>
> 代码里每一处"为什么这么写"都能在这里找到出处；改代码前先读这里，能省掉大半调试时间。

## 1. 平台层面

| 事实 | 影响 |
|---|---|
| 闲鱼**没有**面向个人的开放 API | 所有数据只能从网页自身发出的 mtop 接口取 |
| 网页端是 mtop（淘宝系）协议，`h5api` 风格 | 需要 `_m_h5_tk` 签名；但**抓自己浏览器已签好的响应**就绕过了签名问题 |
| 有官方 MCP/CLI 吗 | 没有。社区有 `goofish-cli`（PyPI）、`ai-goofish-monitor` 等，都是 cookie + 逆向或 Playwright |
| 游客也能看搜索结果 | 但看不到"想要数"等字段的完整值，且容易被弹验证；**必须用登录态** |

## 2. 搜索接口与字段（本项目唯一依赖的接口）

接口名：

```
mtop.taobao.idlemtopsearch.pc.search
```

⚠️ **同名前缀还有一个 `.shade` 变体**（`...pc.search.shade`），返回的是壳数据，
`data.resultList` 恒为空。如果抓错，表现是"接口调通了但 0 条商品"——
这是最容易误判成"被风控"的坑。

字段路径（实测）：

```text
data.resultList[i].data.item.main.exContent.detailParams.title        商品标题
data.resultList[i].data.item.main.exContent.detailParams.soldPrice    现价（字符串！）
data.resultList[i].data.item.main.exContent.detailParams.itemId       商品 id
data.resultList[i].data.item.main.exContent.detailParams.userNick     卖家昵称
data.resultList[i].data.item.main.exContent.area                      地区
data.resultList[i].data.item.main.exContent.fishTags.r3.tagList[].data.content  标签文案
data.resultList[i].data.item.main.clickParam.args.publishTime         发布时间戳
data.resultList[i].data.item.main.clickParam.args.tbCatId             类目 id
data.resultList[i].data.item.main.clickParam.args.item_id             商品 id（备用）
```

三个反直觉的点：

1. **"N人想要"不在 `wantNum` 里。** `clickParam.args.wantNum` 常年是 `"0"`。
   真实数字藏在标签文案：`fishTags.r3.tagList[].data.content == "2167人想要"`。
   必须正则提取；取不到就返回 `None`，**不要回退成 0**（回退会让想要中位数全错）。
2. **`soldPrice` 是字符串**，可能是 `""`（议价/面议）。`""` → `None`，不是 `0`。
3. **`resultList` 会重复下发同一批商品**（翻页/懒加载）。必须按 `itemId` 去重。

翻页信号：`data.resultInfo.hasNextPage`（bool）。

## 3. CDP 使用细节（踩过才知道的）

| 现象 | 原因 | 正确做法 |
|---|---|---|
| 收不到 Network 事件 | 没 `Page.enable` / `Network.enable` | 导航前两个都要 enable |
| `getResponseBody` 返回空 | 在 `responseReceived` 里就取 body | 等 `Network.loadingFinished` 再取 |
| `send()` 一直超时 | 事件和能力响应共用一个 ws，主协程把事件吃掉了 | 单独起 reader 任务收事件进队列 |
| 拿不到登录 cookie | 用了页面级 ws | `Storage.getCookies` 要**浏览器级** ws（`/json/version` 的 `webSocketDebuggerUrl`） |
| 新窗口打开是空白 | 端口起来了但页面还没加载 | 等 `/json/list` 里有 `type=page` 且带 ws url |

## 4. 登录态判定

- 有效登录 = cookie 里 **同时**有 `unb` 和 `_m_h5_tk`。
- **只判断 `_m_h5_tk` 会误判**：游客态也会下发 token，但没有 `unb`。
- cookie 域：`.goofish.com`（业务）+ `passport.goofish.com`（登录）。
- 昵称在 `tracknick`；`unb` 是用户 id，**不要写进日志或回答里**。

## 5. 环境坑（Windows）

| 坑 | 现象 | 解法 |
|---|---|---|
| 控制台编码 | 输出中文 JSON 报 `UnicodeEncodeError` | `sys.stdout.reconfigure(encoding="utf-8")`，入口处就要做 |
| Playwright 起浏览器 | `PermissionError: [WinError 5]`（受限/沙箱环境） | 别用 Playwright；直接 `subprocess` 起带 `--remote-debugging-port` 的 Chrome |
| 新进程 = 新指纹 | 每次 Playwright 都新 profile，容易弹验证 | 复用**同一个长期存活的 Chrome profile** |
| `Path.home()` 被改 | 环境里设了 `USERPROFILE`，home 指向别处，状态文件找不到 | 状态目录显式走 `%LOCALAPPDATA%`，别依赖 `home` |
| PowerShell 执行策略 | 未签名 `.ps1` 直接被拒 | 用 `.bat`/`.cmd` 包一层，或 `-ExecutionPolicy Bypass` |
| 端口被占用 | 上一个 Chrome 没退，`--remote-debugging-port` 静默失败 | 启动后必须验证 `/json/version` 可访问，不能只看 Popen 返回 |

## 6. 风控与节奏（经验值，不是平台文档）

- 关键词间隔 **≥4 秒**；一次会话建议 ≤6 个关键词。
- 每个关键词 1 页（约 30 条）足够算分位；连续翻 5 页以上明显更容易被验证。
- **抓不到就停，不要重试**。连续重试是最快的封号路径。
- 有头模式比无头稳（无头指纹更容易被识别）。
- 不要在短时间内反复登录/登出同一账号。

## 7. 基线数据（2026-11-26，300 条实采）

10 个关键词 × 30 条。这张表是**判读阈值的来源**，也是回归基准。

| 关键词 | 中位价 | P75 | P90 | ≥100 元占比 | 想要中位 | 单条最高想要 |
|---|---|---|---|---|---|---|
| 猎头 | 66 | 299 | 1540 | 50% | 5 | 1,275 |
| 面试辅导 | 45 | 69 | 96 | 10% | 34 | 827 |
| BOSS直聘 | 30 | 34 | 73 | 10% | 45 | 1,622 |
| 简历优化 | 12 | 20 | 31 | 0% | 2,188 | 79,857 |
| 自动化脚本 | 5 | 10 | 44 | 7% | 284 | 3,280 |
| 简历代写 | 5 | 9 | 89 | 10% | 26 | 1,903 |
| 人才报告 | 4 | 7 | 9 | 0% | 6 | 54 |
| 招聘 | 3 | 10 | 10 | 0% | 8 | 912 |
| 招聘自动化 | 2 | 7 | 10 | 0% | 24 | 3,083 |
| AI智能体 | 2 | 4 | 7 | 0% | 24 | 664 |

由此得出的四条判断（已写进 `goofish` skill）：

1. **"工具"类词只值 2–5 元**（招聘自动化 / AI智能体 / 自动化脚本）。
2. **"报告"是个坑词**：人才报告中位 4 元、想要中位 6。
3. **只有"人的时间"能卖上价**：面试辅导 45、猎头 66 且 50% 商品过百元。
4. **BOSS直聘 是最大流量口**，但买家在买"省平台费"（竞招转普招、免会员），
   这类玩法有合规风险，**不要碰**；可借用的是它的搜索词热度。

## 8. 方法论教训（比数据更值钱）

- **最初的价格估算全部高估 2–6 倍**。原因：拿"行业知识"推电商平台成交价。
  教训：批发/服务类定价，必须用**该平台上同类在售商品的中位数**，不能用行业均价。
- 样本量 30 条/词就足以定分位；100 条带来的精度提升远小于风控成本。
- 单看"中位价"会误判：`简历优化` 中位 12 元但想要中位数 2,188 ——
  它是**海量低价的流量池**，适合当引流款，不适合当主力。
  所以判读必须同时看 `median` / `ge100_share` / `want_median` 三个量。
