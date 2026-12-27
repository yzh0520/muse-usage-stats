# Changelog

## v0.1.0 — 2026-12-27

首个公开版本。

- `SKILL.md`：Muse 技能定义，明确官方口径（`subscription_status` 现查）与本机分类口径的红线——分类占比含重复上下文、会虚高，不等于官方扣减；查不到不编数。
- `scripts/usage_report.py`：纯 Python 标准库，汇总本地 JSONL 用量日志（`date`/`ts`、`category`、`input_tokens`、`output_tokens`），输出最近 N 天（默认 14）每日合计与分类占比文本条形图；支持 `--json`、`--days`、`--demo`（内置合成数据并明确标注）。
- 缺文件、缺字段、坏 JSON 时如实报错退出，不返回假数据。
- `examples/sample_usage.jsonl`：合成示例数据。
- 单元测试覆盖聚合、占比、demo 与报错路径。
