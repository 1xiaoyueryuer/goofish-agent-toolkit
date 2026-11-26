# CLI 使用指南

## 通用约定

- 所有命令输出**单行 JSON** 到 stdout；进度/诊断写 stderr。
- 成功：`{"ok":true,"command":...,"status":...,"run_id":...,"data":{...},"next_action":"..."}`
- 失败：`{"ok":false,"command":...,"error":{"code":...,"message":...,"next_action":"..."}}`
- **`next_action` 是可以直接复制执行的下一步**，优先照做，不要自己猜命令。
- Windows 建议 `python -X utf8 -m goofish_agent ...`；入口已强制 UTF-8 输出，通常不需要。

## 命令一览

| 命令 | 建 run | 需要浏览器 | 需要登录 | 写磁盘 |
|---|---|---|---|---|
| `doctor` | 否 | 可选（`--skip-browser`） | 否 | 只写探针文件 |
| `login` | 否 | 是（会启动） | 否（它就是去登录的） | profile 目录 |
| `status` | 否 | 是 | 否 | 否 |
| `search` | **是** | 是 | **是** | run 目录 |
| `analyze` | 否 | 否 | 否 | run 目录 |
| `runs` | 否 | 否 | 否 | 否 |

## doctor

```powershell
goofish-agent doctor
goofish-agent doctor --skip-browser     # 只查本地：Python/websockets/Chrome/目录
goofish-agent doctor --port 9223
```

检查项：`python` `websockets` `browser` `state_dir` `output_dir` `cdp_port` `login`。
每项都带 `ok` / `detail`，失败项额外带 `hint`（可直接照做的修法）。

## login

```powershell
goofish-agent login                    # 启动 + 等扫码 180 秒
goofish-agent login --timeout 300
goofish-agent login --no-wait          # 只开窗口
goofish-agent login --reset            # 清 profile（必须先关浏览器）
goofish-agent login --port 9223        # 9222 被占用时
```

行为矩阵：

| 现状 | 结果 |
|---|---|
| 端口开着且已登录 | `already_logged_in`，**不动现场**（不会刷新二维码） |
| 端口开着但未登录 | 打开登录页并等待，不重启浏览器 |
| 端口没开 | 启动专用 Chrome（独立 profile）后等待 |
| 等超时 | 退出码 33 + `next_action` |

**登录态不落明文文件。** 不要去找 `cookies.json`，本工具不生成。

### 端口 9222 被别的 Chrome 占了怎么办

`login` 只看端口，不认进程：如果 9222 上已经有一个 Chrome（哪怕是你平时用的），
它会把那个浏览器当作会话。

- 那个浏览器**已登录闲鱼** → 直接可用，`status` 会显示 `logged_in`（省一次扫码）。
- 那个浏览器**没登录** → 它会被导航到登录页，你扫完码也是有效的，但 profile 不是本工具的。
- 想彻底隔离 → 先关掉那个浏览器，或换端口：`python -m goofish_agent login --port 9223`，
  之后所有命令都要带 `--port 9223`（或设 `GOOFISH_CDP_PORT=9223`）。

## status

```powershell
goofish-agent status
```

返回 `cdp_alive` / `logged_in` / `cookie_count` / `cookie_domains` / `nick` / `runs`，
以及 `state_dir` `profile_dir` `output_root` 三个路径——排障时先看这三个。

## search

```powershell
goofish-agent search "简历优化"                       # 单关键词
goofish-agent search "简历优化" "BOSS直聘" "面试辅导"   # 多关键词
goofish-agent search "招聘" --limit 50 --pages 2
goofish-agent search "招聘" --dry-run                 # 只校验登录态和参数
```

| 参数 | 默认 | 说明 |
|---|---|---|
| `keywords` | 必填 | 一个或多个 |
| `--port` | 9222 | CDP 端口 |
| `--pages` | 1 | 每词抓几页；≥2 会滚动触发懒加载，更慢也更容易被验证 |
| `--limit` | 30 | 每词保留条数（截断在末尾，保留的是页面顺序，即相关性排序） |
| `--sleep` | 4.0 | 关键词之间停顿秒数 |
| `--settle` | 8.0 | 打开页面后等接口落地的秒数 |
| `--dry-run` | 关 | 不抓，返回预计耗时 |

返回 `data.keywords.<kw> = {n, priced, responses}`。`responses` 是捕获到的接口响应条数：
**`responses>0` 但 `n=0` 通常意味着抓到了 `.shade` 变体**（见 `docs/KNOWLEDGE.md`）。

## analyze

```powershell
goofish-agent analyze                       # 最近一次 run
goofish-agent analyze --run-id gf-20261126-145457-d4j2
goofish-agent analyze --input D:\my-data    # 任意目录的商品 JSON
```

两种输入：

- **run 模式**（默认 / `--run-id`）：读 `items/*.json`，报告写回该 run 目录。
- **目录模式**（`--input`）：读目录下所有 `*.json`，文件名即关键词；报告写回该目录。
  接受三种 JSON 形状：商品数组、`{"items":[...]}`、`{"keywords":{kw:[...]}}`。
  这条路径**不依赖 `search`**，别处导出的数据也能算。

产出：

- `analysis.md`：分位表 + 判读明细 + 想要 Top5 + 标题高频词
- `analysis.json`：同样内容的机器可读版

`data.keywords[]` 每项含 `median` / `p90` / `ge100_share` / `want_median` / `verdict` /
`verdict_text`。`verdict` 是工具的机械判断，可以引用也可以忽略。

## runs

```powershell
goofish-agent runs
goofish-agent runs --limit 5
```

列出历史 run：`run_id` / `created_at` / `status` / `keywords` / `items` / `out_dir`。
`status` 取值：`created` → `running` → `collected` → `analyzed`（中途失败会停在 `running`）。

## 环境变量

| 变量 | 作用 | 默认 |
|---|---|---|
| `GOOFISH_OUTPUT_DIR` | 输出根目录 | `~/Desktop/goofish-output` |
| `GOOFISH_STATE_DIR` | 状态根目录（profile 等） | `%LOCALAPPDATA%\goofish-agent` |
| `GOOFISH_PROFILE_DIR` | 专用 Chrome profile | `<state_dir>/chrome-profile` |
| `GOOFISH_CDP_PORT` | 默认 CDP 端口 | 9222 |
| `GOOFISH_BROWSER_PATH` | 指定 Chrome/Edge 可执行文件 | 自动探测 |

## 目录结构

```text
<output_root>/<run_id>/
├── run.json                元数据与进度
├── items/<关键词>.json     原始商品（扁平化后）
├── analysis.json           分析结果
├── analysis.md             分析报告
└── process/log.jsonl       过程日志（每行一个事件）
```

关键词里的 `\ / : * ? " < > |` 会被替换成 `_`。
