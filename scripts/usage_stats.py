#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""统计 usage-log.jsonl 的误问率、漏问率、采纳率，并给出复盘提示。

门槛：有效计分样本（verdict≠NORMAL 且 signal≠pending）达到 20 条时
才计算并输出总体比例；不足 20 条只显示计数与「样本不足」，不输出
总体比例或达标结论。NORMAL 与 pending 不凑门槛。

用法（Windows）：
    py -3 scripts\\usage_stats.py usage-log.jsonl
用法（macOS / Linux）：
    python3 scripts/usage_stats.py usage-log.jsonl

退出码：
    0  正常完成（存在至少 1 条有效记录；坏行会警告并跳过）
    2  参数错误
    3  文件不存在或不可读
    4  文件不是合法 UTF-8
    5  文件为空，或没有任何有效记录

隐私：脚本只读取匿名枚举字段；旧日志里的 utterance 等自由文本字段
会被忽略，不会出现在输出中。旧版自由文本 gap 归一为 other/空，
非法 verdict/signal 不打印原值；脚本不写文件、不联网。
"""
import json
import os
import sys
from collections import Counter, defaultdict

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_FILE = 3
EXIT_DECODE = 4
EXIT_EMPTY = 5

VALID_VERDICTS = ("NORMAL", "CLEAR", "A", "B")
VALID_SIGNALS = ("accepted", "partial", "rejected", "silent", "pending")
VALID_GAPS = (
    "none",
    "wrong_object",
    "missing_context",
    "over_ask",
    "under_ask",
    "format",
    "other",
)
MIN_SCORED_SAMPLES = 20


def normalize_row(obj):
    """校验并归一化一行记录；无效时返回 (None, 原因)。"""
    if not isinstance(obj, dict):
        return None, "不是 JSON 对象"
    verdict = obj.get("verdict")
    if verdict not in VALID_VERDICTS:
        return None, "verdict 非法"
    signal = obj.get("signal", "pending")
    if signal is None:
        signal = "pending"
    if signal not in VALID_SIGNALS:
        return None, "signal 非法"
    gap = obj.get("gap")
    if not isinstance(gap, str):
        gap = ""
    gap = gap.strip()
    # 只保留枚举值；旧版自由文本/非法枚举归一为 other，绝不输出原值
    if gap and gap not in VALID_GAPS:
        gap = "other"
    asked = obj.get("asked")
    if not isinstance(asked, bool):
        asked = verdict in ("A", "B")
    n_q = obj.get("n_q")
    if not isinstance(n_q, int) or isinstance(n_q, bool):
        n_q = 0
    ts = obj.get("ts")
    if not isinstance(ts, str):
        ts = ""
    return {
        "ts": ts,
        "verdict": verdict,
        "asked": asked,
        "n_q": n_q,
        "signal": signal,
        "gap": gap,
    }, None


def load(path):
    """只读载入记录。返回 (rows, bad_count, error_message, exit_code)。"""
    # Windows 上 open(目录) 抛的是 PermissionError，先显式判目录
    if os.path.isdir(path):
        return None, 0, f"路径是目录而不是文件：{path}", EXIT_FILE
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except FileNotFoundError:
        return None, 0, f"文件不存在：{path}", EXIT_FILE
    except IsADirectoryError:
        return None, 0, f"路径是目录而不是文件：{path}", EXIT_FILE
    except OSError as exc:
        return None, 0, f"无法读取文件：{path}（{exc}）", EXIT_FILE

    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        return None, 0, f"文件不是合法 UTF-8：{path}（{exc}）", EXIT_DECODE

    rows = []
    bad = 0
    for lineno, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            bad += 1
            print(f"第 {lineno} 行不是合法 JSON，已跳过（{exc.msg}）", file=sys.stderr)
            continue
        row, reason = normalize_row(obj)
        if row is None:
            bad += 1
            print(f"第 {lineno} 行无效，已跳过（{reason}）", file=sys.stderr)
            continue
        rows.append(row)
    return rows, bad, None, EXIT_OK


def report(rows):
    total = len(rows)
    pending = [r for r in rows if r["signal"] == "pending"]
    non_pending = [r for r in rows if r["signal"] != "pending"]
    # 有效计分样本：排除 NORMAL 与 pending；NORMAL/pending 不凑门槛
    scored = [r for r in non_pending if r["verdict"] != "NORMAL"]

    asked_valid = [
        r
        for r in rows
        if r["verdict"] in ("A", "B") and r["signal"] != "pending"
    ]
    mis_ask = [r for r in asked_valid if r["signal"] == "silent"]

    clear_valid = [
        r
        for r in rows
        if r["verdict"] == "CLEAR" and r["signal"] != "pending"
    ]
    miss_ask = [
        r for r in clear_valid if r["signal"] in ("partial", "rejected")
    ]

    acc = sum(1 for r in scored if r["signal"] == "accepted")
    par = sum(1 for r in scored if r["signal"] == "partial")

    print(
        f"总记录 {total} 条，待回填 {len(pending)} 条，"
        f"非 pending {len(non_pending)} 条，"
        f"有效计分样本 {len(scored)} 条（不含 NORMAL、pending）"
    )
    if len(scored) >= MIN_SCORED_SAMPLES:
        if asked_valid:
            print(
                f"误问率 {len(mis_ask)}/{len(asked_valid)} = "
                f"{len(mis_ask) / len(asked_valid):.1%}"
            )
        else:
            print("误问率 无有效样本")
        if clear_valid:
            print(
                f"漏问率 {len(miss_ask)}/{len(clear_valid)} = "
                f"{len(miss_ask) / len(clear_valid):.1%}"
            )
        else:
            print("漏问率 无有效样本")
        print(
            f"采纳率 ({acc} + {par}×0.5)/{len(scored)} = "
            f"{(acc + par * 0.5) / len(scored):.1%}"
        )
    else:
        print(
            f"总体指标：样本不足（有效计分样本 {len(scored)} 条，"
            f"需 ≥ {MIN_SCORED_SAMPLES}；NORMAL 与 pending 不计入），"
            "仅显示计数："
        )
        print(
            f"  误问计数：{len(mis_ask)} 条 / "
            f"A、B 非 pending {len(asked_valid)} 条"
        )
        print(
            f"  漏问计数：{len(miss_ask)} 条 / "
            f"CLEAR 非 pending {len(clear_valid)} 条"
        )
        print(
            f"  采纳计数：accepted {acc} 条，partial {par} 条 / "
            f"有效计分样本 {len(scored)} 条"
        )

    a_not_asked = [
        r for r in rows if r["verdict"] == "A" and r["asked"] is False
    ]
    if a_not_asked:
        print(f"A 档未提问 {len(a_not_asked)} 条（单条规则违例）")

    gaps = Counter(r["gap"] for r in rows if r["gap"] and r["gap"] != "none")
    if gaps:
        print("\n偏差代码频次：")
        for gap, count in gaps.most_common():
            flag = "  <- 已满 3 次，补进常见误判" if count >= 3 else ""
            print(f"  {count}× {gap}{flag}")

    by_verdict = defaultdict(list)
    for r in rows:
        by_verdict[r["verdict"]].append(r["signal"])
    print("\n各档位信号分布：")
    for verdict, signals in sorted(by_verdict.items()):
        counts = Counter(signals)
        print(
            f"  {verdict}: "
            + "，".join(f"{key} {value}" for key, value in counts.items())
        )


def main(argv):
    if len(argv) != 1:
        print("用法：usage_stats.py <usage-log.jsonl>", file=sys.stderr)
        return EXIT_USAGE

    rows, bad, error, code = load(argv[0])
    if error is not None:
        print(error, file=sys.stderr)
        return code
    if not rows:
        suffix = f"（跳过 {bad} 条坏行）" if bad else ""
        print(f"记录为空{suffix}", file=sys.stderr)
        return EXIT_EMPTY
    report(rows)
    if bad:
        print(f"注意：共跳过 {bad} 条坏行", file=sys.stderr)
    return EXIT_OK


if __name__ == "__main__":
    # 统一 UTF-8 输出，避免 Windows 管道/重定向下按本地代码页乱码
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
