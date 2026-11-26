# 架构与维护

## 分层

```text
goofish_agent/
├── cli.py                 只做：argparse 注册 → 调 commands → emit JSON → 退出码
├── commands/              一层薄壳：CLI 参数 → application 调用
├── application/           业务编排：前置校验、run 生命周期、落盘、报告渲染
├── adapters/              外部世界：Chrome 启动 / CDP 协议 / 闲鱼字段映射
├── domain/                纯逻辑：价格分位与判读（无 IO，最易测）
└── contracts/             统一结果、退出码、错误对象（等于对外协议）
```

依赖方向**只能向下**：`cli → commands → application → adapters|domain`。
`domain` 不许 import `adapters`；`contracts` 谁都可以 import，但它不 import 任何人。

## 为什么不用 Playwright / 不用第三方闲鱼库

1. 受限环境下 Playwright 起 Chrome 会 `WinError 5`；
2. 每次新进程 = 新浏览器指纹，更容易被风控；
3. 第三方库（`goofish-cli` 等）自己管 cookie 文件，和"专用浏览器"模型冲突。

我们的模型是：**一个长期活着的 Chrome = 一个会话**。所有命令复用同一个进程，
登录态只存在 profile 里。代价是"必须有一个窗口开着"，收益是没有明文 cookie 落盘。

## 数据流

```text
goofish-agent search
  ├─ browser.port_alive(9222)          ← 前置：没端口直接报 CDP_NOT_RUNNING
  ├─ cdp.login_state(9222)             ← 前置：无 unb 直接报 LOGIN_REQUIRED
  ├─ run_service.create()              ← 建 <output_root>/<run_id>/
  └─ per keyword:
       scraper.scrape_keyword()
         ├─ CdpSession.page()          ← 连标签页 ws
         ├─ Page.enable + Network.enable
         ├─ Page.navigate(搜索页)
         ├─ 后台 reader 收事件 → getResponseBody → json
         └─ goofish.parse_search_payload()   ← 唯一字段映射点
       run_service.write_items()       ← items/<kw>.json
```

```text
goofish-agent analyze
  ├─ run_service.load(run_id)
  ├─ per keyword: domain.pricing.summarize() + verdict() + top_tokens()/top_by_want()
  └─ 写 analysis.json + analysis.md
```

## 改哪里要小心

| 想改的东西 | 改哪 | 注意 |
|---|---|---|
| 判读阈值 | `domain/pricing.py` 顶部常量 | 改完跑 `pytest tests/test_pricing.py`，那里有实测基线回归 |
| 闲鱼字段路径 | `adapters/goofish.py` | 这里是唯一事实来源，改前先看 `docs/KNOWLEDGE.md` |
| 抓取节奏 | `application/search_service.py` 默认值 + `commands/search.py` | 不要降低 `--sleep` 默认值 |
| 输出目录约定 | `adapters/paths.py` | 只有这里能拼路径，别在业务层写 `Path(...)` |
| 退出码 | `contracts/errors.py` | 智能体靠它分流，改动等于改协议 |

## 离线测试

```powershell
python -m pytest tests -q
```

52 个用例，**不需要网络、不需要浏览器**。覆盖：

- `test_goofish_parse.py`：字段路径、`.shade` 变体、`wantNum` 陷阱、空价格、去重
- `test_pricing.py`：分位数、五个 verdict 分支（用实测基线做断言）
- `test_contracts.py`：JSON 形状、退出码互不冲突
- `test_paths_and_runs.py`：run 目录、非法字符文件名、jsonl 日志
- `test_cli.py`：参数校验、结构化输出、无浏览器时的可执行报错
- `test_analyze.py`：run 模式与 `--input` 目录模式、三种 JSON 形状、BOM 容忍
- `test_login_service.py`：登录行为矩阵（已登录不扰动、登出时导航登录页、启动失败、超时、reset 拒绝）

改完代码至少跑一次；改 `domain/` 必跑。

## 手工验收（要浏览器）

```powershell
python -m goofish_agent doctor
python -m goofish_agent login          # 用户扫码
python -m goofish_agent search "简历优化" --limit 10
python -m goofish_agent analyze
```

验收标准：`search` 返回 `status=collected` 且 `n>0`；`analyze` 生成的 `analysis.md`
里价格分位不为 `-`。若 `n=0` 但接口有响应，先怀疑抓到了 `.shade`。
