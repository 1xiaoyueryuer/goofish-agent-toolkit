# 给智能体的 30 秒上手

这个目录是一个**闲鱼能力工具箱**：一个 Skill（说明有哪些能力、怎么调）+ 一个本地 CLI（真正干活）。

设计取向：**给能力，不规定流程**。你决定什么时候用哪个命令，工具不替你排步骤。

## 三件事

1. 命令统一用 `python -m goofish_agent <cmd>`（在本目录下执行）。
   `goofish-agent <cmd>` 需要先跑过 `install-windows.bat`。
2. **登录必须由用户亲手扫码**。你不能代替，也不该去找 cookie 文件——本工具不生成。
3. 所有命令输出单行 JSON；`next_action` 是**建议**，用不上就忽略。

## 六个命令

```powershell
python -m goofish_agent doctor              # 自检（可选，报错时用）
python -m goofish_agent login                # 建立会话（用户扫码）
python -m goofish_agent status               # 查会话
python -m goofish_agent search "词A" "词B"   # 取数，落一个 run 目录
python -m goofish_agent analyze              # 统计最近一个 run
python -m goofish_agent analyze --input <目录>   # 统计任意 JSON
python -m goofish_agent runs                 # 列历史 run
```

## 读哪个文件

| 场景 | 文件 |
|---|---|
| **命令怎么调、返回什么字段、出错怎么办** | `goofish/SKILL.md`（唯一的 skill） |
| 命令细节与目录结构 | `docs/CLI_WORKFLOW.md` |
| 接口字段与踩坑（改代码前必读） | `docs/KNOWLEDGE.md` |
| 定价/文案/配图经验（选读，非工具要求） | `docs/REFERENCE.md` |
| 分层与测试 | `docs/ARCHITECTURE.md` |

**只有一个 skill。**

## 硬约束（违反会出问题）

- 只读工具。**不要**试图发消息、下单、改价、上架——这些能力不存在。
- 一个 profile 一个账号；不要并发跑多个 `search`。
- 关键词间隔别低于 3 秒；抓不到**不要重试**（34/99 类错误一律不重试）。
- 端口 9222 上如果已有别的 Chrome，要么复用（它就是会话），要么 `--port 9223`。
- 不要在回答里编造"已保存 cookie 到某文件"。
