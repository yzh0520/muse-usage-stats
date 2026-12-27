# muse-usage-stats — Muse 用量统计技能

> A Muse skill that reports your Muse usage with honest data semantics:
> official quota (weekly %, reset time, extra token pool) is checked live via
> Muse's `subscription_status` skill, while per-category breakdowns come from
> your local JSONL usage log. Local shares include repeated context, run high,
> and are **not** official quota deductions. If data is missing, it says so —
> it never fabricates numbers.

把「我用了多少 Muse 额度」拆成两个口径，老老实实分别报：

- **官方口径**：当前计划、本周已用百分比、重置时间、额外 token 池剩余——用 Muse 的 `subscription_status` 技能现查。
- **本机口径**：最近 N 天每日合计、分类占比（主对话 / 子代理 / 浏览器 / 定时任务 / Feed / 自我改善……）——用本仓库脚本汇总你的本地 JSONL 用量日志。

![报表截图占位](docs/screenshot.png)

> 📸 截图占位：发布前请把 `--demo` 输出或真实报表（注意遮住私人数字）截图存为 `docs/screenshot.png` 后替换本行。仓库里不放任何人的真实用量。

## 安装

```bash
git clone https://github.com/yzh0520/muse-usage-stats.git ~/workspace/custom-skills/muse-usage-stats
```

克隆到 Muse 的自定义技能目录后，Muse 会自动发现 `SKILL.md`。之后直接问它「我这周用了多少额度」「哪类任务最费 token」即可。

脚本本身零依赖：Python 3.9+ 标准库，不用装任何包。

## 使用示例

```bash
# 汇总本地日志，最近 14 天（默认）
python3 ~/workspace/custom-skills/muse-usage-stats/scripts/usage_report.py ~/usage.jsonl

# 最近 7 天，JSON 输出（给空间/页面用）
python3 scripts/usage_report.py ~/usage.jsonl --days 7 --json

# 没有日志时先看报表长什么样（合成示例数据，输出会明确标注 DEMO）
python3 scripts/usage_report.py --demo

# 用仓库自带的合成样例试跑
python3 scripts/usage_report.py examples/sample_usage.jsonl
```

输出示例（`--demo` 合成数据）：

```text
Muse 用量统计（本地日志口径）【DEMO 合成示例数据，非真实用量】
来源：内置合成示例数据（demo）
窗口：2026-12-14 ~ 2026-12-27（最近 14 天，共 15 条记录）
合计：input 1,357,000 + output 76,300 = 1,433,300 tokens

分类占比（本机记录口径）：
  主对话        █████████████████████░░░░░░░░░  71.6%  1,025,800 tokens
  子代理        ████░░░░░░░░░░░░░░░░░░░░░░░░░░  12.6%  179,900 tokens
  …
口径说明：分类占比为本机记录口径，含每轮重复上下文，数字会虚高，不等于官方额度扣减；官方口径以 subscription_status 现查的本周百分比为准。
```

### 日志格式

JSONL，每行一条记录：

```json
{"date": "2026-12-27", "category": "主对话", "input_tokens": 182000, "output_tokens": 9400}
{"ts": "2026-12-27T08:30:00+08:00", "category": "子代理", "input_tokens": 96000, "output_tokens": 6100}
```

- `date`（`YYYY-MM-DD`）或 `ts`（ISO 时间 / 秒 / 毫秒时间戳）二选一。
- `category`、`input_tokens`、`output_tokens` 必填；缺字段或文件不存在时脚本直接报错，不补假数。
- 统计窗口以日志中最新日期为终点，向前推 `--days` 天。

## 数据口径说明（请认真看）

1. **官方只给总量百分比，不拆分类。** 本周已用百分比、重置时间、额外池以 `subscription_status` 现查为准。
2. **分类占比是本机记录口径**，含每轮重复发送的上下文，数字天然虚高，**不等于官方额度扣减**。不要拿占比去乘官方百分比推算「某分类扣了多少」。
3. **查不到就说查不到。** 没有日志、字段缺失、官方没返回——都如实报错，绝不编数。
4. `--demo` 与 `examples/` 里全是**合成示例数据**，与任何人的真实用量无关。

## 路线图

- [ ] v0.1.0：本地 JSONL 汇总（每日合计 + 分类占比条形图）、`--json` / `--days` / `--demo`
- [ ] 自动发现 Muse 本机用量记录路径，免手动传日志
- [ ] 周环比与异常日标注（哪天突然烧了很多）
- [ ] 导出 Markdown 周报，可直接贴到空间/文档
- [ ] 分类名映射表（英文 category 自动译中文展示）

## 开发

```bash
python3 -m unittest discover -s tests -v
```

欢迎 issue 与 PR，见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 许可证

MIT，见 [LICENSE](LICENSE)。
