#!/usr/bin/env python3
"""Muse 用量统计：汇总本地 JSONL 用量日志（纯标准库）。

数据口径（重要）：
- 本脚本只统计你提供的本地日志。分类占比是本机记录口径，
  含每轮重复上下文，数字会虚高，不等于官方额度扣减。
- 官方口径（本周已用百分比、重置时间、额外 token 池）请用
  Muse 的 subscription_status 技能现查，本脚本不提供、也不推算。
- 日志缺失或字段不全时如实报错，绝不编造数字。
- --demo 使用内置合成数据，仅用于演示格式，输出会明确标注 demo。
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

DISCLAIMER = (
    "口径说明：分类占比为本机记录口径，含每轮重复上下文，数字会虚高，"
    "不等于官方额度扣减；官方口径以 subscription_status 现查的本周百分比为准。"
)

REQUIRED_FIELDS = ("category", "input_tokens", "output_tokens")


class UsageDataError(ValueError):
    """日志数据不合规时抛出，消息里写清哪一行、缺什么。"""


def _parse_day(record: dict, line_no: int) -> date:
    """从 date 或 ts 字段解析出日期。"""
    raw_date = record.get("date")
    if raw_date is not None:
        try:
            return date.fromisoformat(str(raw_date)[:10])
        except ValueError:
            raise UsageDataError(
                f"第 {line_no} 行：date 无法解析：{raw_date!r}（期望 YYYY-MM-DD）"
            ) from None

    raw_ts = record.get("ts")
    if raw_ts is None:
        raise UsageDataError(f"第 {line_no} 行：缺少 date/ts 字段")

    # 数字型时间戳（秒或毫秒）
    if isinstance(raw_ts, (int, float)) and not isinstance(raw_ts, bool):
        seconds = raw_ts / 1000 if raw_ts > 1e11 else raw_ts
        try:
            return datetime.fromtimestamp(seconds, tz=timezone.utc).date()
        except (OverflowError, OSError, ValueError):
            raise UsageDataError(
                f"第 {line_no} 行：ts 时间戳无法解析：{raw_ts!r}"
            ) from None

    # ISO 字符串，如 2026-12-27T08:00:00+08:00 或 2026-12-27 08:00:00
    text = str(raw_ts).strip().replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(text).date()
    except ValueError:
        try:
            return date.fromisoformat(text[:10])
        except ValueError:
            raise UsageDataError(
                f"第 {line_no} 行：ts 无法解析：{raw_ts!r}（期望 ISO 时间或时间戳）"
            ) from None


def _parse_tokens(record: dict, field: str, line_no: int) -> int:
    value = record[field]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise UsageDataError(
            f"第 {line_no} 行：{field} 必须是数字，实际为 {value!r}"
        )
    if value < 0:
        raise UsageDataError(f"第 {line_no} 行：{field} 不能为负数：{value!r}")
    return int(value)


def normalize_record(record: object, line_no: int) -> dict:
    """校验并规范化一条记录；字段缺失直接报错，不补默认值编数。"""
    if not isinstance(record, dict):
        raise UsageDataError(f"第 {line_no} 行：每行必须是 JSON 对象")
    for field in REQUIRED_FIELDS:
        if field not in record:
            raise UsageDataError(f"第 {line_no} 行：缺少字段 {field}")
    category = record["category"]
    if not isinstance(category, str) or not category.strip():
        raise UsageDataError(f"第 {line_no} 行：category 必须是非空字符串")
    return {
        "day": _parse_day(record, line_no),
        "category": category.strip(),
        "input_tokens": _parse_tokens(record, "input_tokens", line_no),
        "output_tokens": _parse_tokens(record, "output_tokens", line_no),
    }


def load_records(path: Path) -> list[dict]:
    """读取 JSONL 日志。文件不存在或内容不合规时抛错，不返回假数据。"""
    if not path.is_file():
        raise UsageDataError(f"日志文件不存在：{path}")
    records: list[dict] = []
    with path.open("r", encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                parsed = json.loads(line)
            except json.JSONDecodeError as exc:
                raise UsageDataError(
                    f"第 {line_no} 行：不是合法 JSON（{exc.msg}）"
                ) from None
            records.append(normalize_record(parsed, line_no))
    if not records:
        raise UsageDataError(f"日志文件为空，没有可统计的记录：{path}")
    return records


def demo_records(today: date | None = None) -> list[dict]:
    """内置合成示例数据（demo），与任何真实用量无关。"""
    today = today or date.today()
    # (距今天数, 分类, input, output) —— 全部为编造的演示数字
    sample = [
        (0, "主对话", 182000, 9400),
        (0, "子代理", 96000, 6100),
        (0, "浏览器", 41000, 2300),
        (1, "主对话", 154000, 8800),
        (1, "定时任务", 38000, 1900),
        (1, "Feed", 27000, 1500),
        (2, "主对话", 201000, 11200),
        (2, "子代理", 73000, 4800),
        (3, "主对话", 99000, 5600),
        (3, "自我改善", 46000, 2700),
        (5, "主对话", 131000, 7300),
        (5, "浏览器", 35000, 1800),
        (8, "主对话", 118000, 6600),
        (8, "定时任务", 29000, 1400),
        (12, "主对话", 87000, 4900),
    ]
    return [
        {
            "day": today - timedelta(days=offset),
            "category": category,
            "input_tokens": inp,
            "output_tokens": out,
        }
        for offset, category, inp, out in sample
    ]


def aggregate(records: list[dict], days: int) -> dict:
    """按最近 days 天聚合（以日志中最新日期为终点向前推）。

    返回每日合计与分类占比。占比分母为窗口内 input+output 总量。
    """
    if days <= 0:
        raise UsageDataError("--days 必须是正整数")
    if not records:
        raise UsageDataError("没有可统计的记录")

    end_day = max(r["day"] for r in records)
    start_day = end_day - timedelta(days=days - 1)
    window = [r for r in records if start_day <= r["day"] <= end_day]

    daily_map: dict[date, dict] = defaultdict(
        lambda: {"input_tokens": 0, "output_tokens": 0, "records": 0}
    )
    category_map: dict[str, dict] = defaultdict(
        lambda: {"input_tokens": 0, "output_tokens": 0, "records": 0}
    )
    for r in window:
        for bucket in (daily_map[r["day"]], category_map[r["category"]]):
            bucket["input_tokens"] += r["input_tokens"]
            bucket["output_tokens"] += r["output_tokens"]
            bucket["records"] += 1

    total_input = sum(b["input_tokens"] for b in daily_map.values())
    total_output = sum(b["output_tokens"] for b in daily_map.values())
    grand_total = total_input + total_output

    daily = []
    cursor = start_day
    while cursor <= end_day:
        bucket = daily_map.get(
            cursor, {"input_tokens": 0, "output_tokens": 0, "records": 0}
        )
        daily.append(
            {
                "date": cursor.isoformat(),
                "input_tokens": bucket["input_tokens"],
                "output_tokens": bucket["output_tokens"],
                "total_tokens": bucket["input_tokens"] + bucket["output_tokens"],
                "records": bucket["records"],
            }
        )
        cursor += timedelta(days=1)

    categories = []
    for name, bucket in category_map.items():
        total = bucket["input_tokens"] + bucket["output_tokens"]
        categories.append(
            {
                "category": name,
                "input_tokens": bucket["input_tokens"],
                "output_tokens": bucket["output_tokens"],
                "total_tokens": total,
                "records": bucket["records"],
                "share": (total / grand_total) if grand_total else 0.0,
            }
        )
    categories.sort(key=lambda c: c["total_tokens"], reverse=True)

    return {
        "days": days,
        "start_date": start_day.isoformat(),
        "end_date": end_day.isoformat(),
        "record_count": len(window),
        "total_input_tokens": total_input,
        "total_output_tokens": total_output,
        "total_tokens": grand_total,
        "daily": daily,
        "categories": categories,
    }


def _bar(share: float, width: int = 30) -> str:
    filled = round(share * width)
    return "█" * filled + "░" * (width - filled)


def render_text(report: dict, *, demo: bool, source: str) -> str:
    lines: list[str] = []
    title = "Muse 用量统计（本地日志口径）"
    if demo:
        title += "【DEMO 合成示例数据，非真实用量】"
    lines.append(title)
    lines.append(f"来源：{source}")
    lines.append(
        f"窗口：{report['start_date']} ~ {report['end_date']}"
        f"（最近 {report['days']} 天，共 {report['record_count']} 条记录）"
    )
    lines.append(
        f"合计：input {report['total_input_tokens']:,} + "
        f"output {report['total_output_tokens']:,} = "
        f"{report['total_tokens']:,} tokens"
    )
    lines.append("")
    lines.append("每日合计：")
    for day in report["daily"]:
        lines.append(
            f"  {day['date']}  total {day['total_tokens']:>10,}  "
            f"(in {day['input_tokens']:,} / out {day['output_tokens']:,}, "
            f"{day['records']} 条)"
        )
    lines.append("")
    lines.append("分类占比（本机记录口径）：")
    if not report["categories"]:
        lines.append("  （窗口内无记录）")
    for cat in report["categories"]:
        lines.append(
            f"  {cat['category']:<10} {_bar(cat['share'])} "
            f"{cat['share'] * 100:5.1f}%  {cat['total_tokens']:,} tokens"
        )
    lines.append("")
    lines.append(DISCLAIMER)
    if demo:
        lines.append("注意：以上为 --demo 内置合成数据，仅演示格式。")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="汇总本地 JSONL 用量日志：每日合计 + 分类占比（本机口径）。"
    )
    parser.add_argument(
        "path",
        nargs="?",
        help="JSONL 日志路径，每行含 date/ts、category、input_tokens、output_tokens",
    )
    parser.add_argument("--input", dest="input_path", help="同位置参数 path，二选一")
    parser.add_argument("--days", type=int, default=14, help="统计最近 N 天（默认 14）")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出")
    parser.add_argument(
        "--demo", action="store_true", help="使用内置合成示例数据（明确标注 demo）"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.demo:
        records = demo_records()
        source = "内置合成示例数据（demo）"
    else:
        raw_path = args.input_path or args.path
        if not raw_path:
            print(
                "错误：请提供 JSONL 日志路径，或用 --demo 看合成示例。查不到数据时不编数。",
                file=sys.stderr,
            )
            return 2
        path = Path(raw_path).expanduser()
        try:
            records = load_records(path)
        except UsageDataError as exc:
            print(f"错误：{exc}", file=sys.stderr)
            return 2
        source = str(path)

    try:
        report = aggregate(records, args.days)
    except UsageDataError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2

    if args.json:
        payload = {
            "demo": bool(args.demo),
            "source": source,
            "disclaimer": DISCLAIMER,
            **report,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(render_text(report, demo=bool(args.demo), source=source))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
