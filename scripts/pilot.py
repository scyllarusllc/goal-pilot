"""Local single-goal journal and read-only strategy recommendations."""

import argparse
import fcntl
import json
import math
import os
import tempfile
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

STATES = [
    "proposed",
    "ready",
    "running",
    "verified",
    "failed",
    "blocked",
    "pending",
    "inconclusive",
    "forbidden",
]
KINDS = ["scale", "improve", "explore"]
ACTIONS = [
    "检查执行质量与测量",
    "切换到不同假设",
    "重新分析根本瓶颈",
    "复盘目标可行性、资源与约束",
]


def number(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("expected finite number")
    return result


def nonempty(value):
    if not value.strip() or "\n" in value or "\r" in value:
        raise ValueError("expected nonempty single line")
    return value.strip()


def thresholds(value):
    levels = list(map(int, value.split(",")))
    if len(levels) != 4 or sorted(set(levels)) != levels or levels[0] < 1:
        raise ValueError("expected four increasing positive thresholds")
    return levels


def timestamp(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("include UTC offset")
    return dt.astimezone(timezone.utc).isoformat()


def atomic_write(path, text):
    # Publish only complete files. The directory lock survives replacement.
    with tempfile.NamedTemporaryFile(
        dir=path.parent, prefix=f".pilot-{path.name}-", delete=False
    ) as stream:
        temp = Path(stream.name)
        try:
            stream.write(text.encode("utf8"))
            stream.flush()
            os.fsync(stream.fileno())
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def finances(events, strategies):
    limit = None
    spent = Decimal(0)
    estimated = 0
    estimates = {}
    for row in events:
        if row["type"] == "budget":
            limit = Decimal(str(row["limit"]))
        elif row["type"] == "round" or (
            row["type"] == "state" and row["state"] in ("pending", "inconclusive")
        ):
            cost = row.get("spent")
            if cost is None:
                estimated += 1
                cost = strategies[row["id"]]["cost"]
            amount = Decimal(str(cost))
            spent += amount
            estimates[row["id"]] = amount if row.get("spent") is None else None
        elif row["type"] == "state" and row.get("spent") is not None:
            # Settlement replaces the estimate for the latest unresolved round.
            spent += Decimal(str(row["spent"])) - estimates.pop(row["id"])
            estimated -= 1
    return limit, spent, estimated


def queue(events, strategies, now):
    limit, spent, estimated = finances(events, strategies)
    active = []
    ready = []
    review = []
    review_runs = {}
    for key, item in strategies.items():
        if item["state"] == "running":
            active.append(
                {
                    "id": key,
                    "run_id": item.get("run_id"),
                    "since": item["at"],
                    "trigger": item["trigger"],
                }
            )
        if item.get("due") and item["due"] > now:
            continue
        if item["state"] in ("pending", "inconclusive", "blocked"):
            review.append(key)
            review_runs[key] = item.get("run_id")
        if (
            item["state"] == "ready"
            and eligible(item, strategies)
            and (limit is None or spent + Decimal(str(item["cost"])) <= limit)
        ):
            ready.append(key)
    return {
        "active": active,
        "ready": [] if active else ready,
        "review": review,
        "review_runs": review_runs,
        "spent": str(spent),
        "estimated_rounds": estimated,
        "remaining": None if limit is None else str(limit - spent),
    }


def summarize(events):
    goal = events[0]
    strategies = {}
    counts = dict.fromkeys(KINDS, 0)
    current = goal["baseline"]
    streak = rounds = 0
    last = None
    for event in events[1:]:
        if event["type"] == "budget":
            continue
        key = event["id"]
        if event["type"] == "add":
            strategies[key] = event.copy()
            continue
        strategy = strategies[key]
        if event["type"] == "reschedule":
            strategy.update(due=event["due"], trigger=event["trigger"])
            continue
        # Older journals allowed unresolved attempts through state, without a round.
        if (
            event["type"] == "state"
            and strategy["state"] == "running"
            and event["state"] in ("pending", "inconclusive")
        ):
            event = dict(event, type="round", action="旧记录未注明动作", value=None)
        strategy.update(
            at=event["at"], due=event.get("due"), run_id=event.get("run_id")
        )
        strategy.update(
            state=event["state"], evidence=event["evidence"], trigger=event["trigger"]
        )
        if event["type"] == "round":
            strategy["estimated"] = event.get("spent") is None
            rounds += 1
            counts[strategy["kind"]] += 1
            last = event
        if event.get("value") is not None:
            delta = event["value"] - current
            improved = delta > 0 if goal["direction"] == "max" else delta < 0
            streak = 0 if improved else streak + 1
            current = event["value"]
    level = sum(streak >= limit for limit in goal["thresholds"])
    return goal, strategies, counts, current, streak, level, rounds, last


def eligible(strategy, strategies):
    if strategy["kind"] != "scale":
        return True
    source = strategies.get(strategy.get("source"))
    return source is not None and source["state"] == "verified"


def report(events):
    goal, strategies, counts, current, streak, level, rounds, last = summarize(events)
    lines = [
        "# GoalPilot",
        goal["goal"],
        f"{goal['metric']} ({goal['direction']}) 基线 {goal['baseline']:g} → {current:g}，净变化 {current - goal['baseline']:+g}",
        f"轮次 {rounds}，连续无增量 {streak}，建议 {ACTIONS[level - 1] if level else '按计划推进'}",
    ]
    tasks = queue(events, strategies, datetime.now(timezone.utc).isoformat())
    remaining = tasks["remaining"] if tasks["remaining"] is not None else "未设置"
    lines.append(
        f"成本 {tasks['spent']}（含 {tasks['estimated_rounds']} 轮估算），剩余预算 {remaining}"
    )
    if tasks["active"]:
        lines.append("有进行中的任务，先核对回执，禁止自动重试。")
    if last:
        lines.append(
            f"最近一轮 {last['at']} {last['id']} · {last['action']} · 本轮读数 {last['value'] if last['value'] is not None else '未知'}"
        )
        if "delta" in last:
            lines.append(f"本轮变化 {last['delta']:+g}")
        lines.append(f"证据 {last['evidence']} · 下次 {last['trigger']}")
    latest = next((e for e in reversed(events) if "delta" in e), None)
    if latest and latest["type"] == "state":
        lines.append(
            f"最新回执 {latest['id']} · {latest['evidence']} · 变化 {latest['delta']:+g}"
        )
    weights = [20, 30, 50] if level else [60, 25, 15]
    proven = any(e.get("state") == "verified" for e in events)
    if not proven:
        weights = [10, 20, 70]
    deficits = {k: (rounds + 1) * w / 100 - counts[k] for k, w in zip(KINDS, weights)}
    ranked = []
    lines.append("\n## 策略")
    for key, s in strategies.items():
        lines.append(
            f"- {key} [{s['state']}] {s['hypothesis']} · {s.get('trigger', '')}"
        )
        if key not in tasks["ready"]:
            continue
        if (
            level >= 2
            and last
            and s["hypothesis"].casefold()
            == strategies[last["id"]]["hypothesis"].casefold()
        ):
            continue
        score = (
            s["gain"] * s["confidence"] * (1 if s["reversible"] else 0.5) / s["cost"]
        )
        ranked.append((deficits[s["kind"]], score, key))
    lines.append("\n## 候选（先核对权限和实时状态）")
    for _, score, key in sorted(ranked, reverse=True):
        lines.append(f"- {key} {strategies[key]['kind']} 得分 {score:.6g}")
    if not ranked:
        lines.append("无可执行候选，检查触发条件或提出新假设。")
    return "\n".join(lines) + "\n"


def validate(event, events):
    kind = event["type"]
    if kind == "init":
        return
    strategies = summarize(events)[1]
    if kind == "budget":
        if event["limit"] < 0:
            raise ValueError("negative budget")
        return
    s = strategies.get(event["id"])
    if kind == "add":
        if s or any(
            x["hypothesis"].casefold() == event["hypothesis"].casefold()
            for x in strategies.values()
        ):
            raise ValueError("duplicate id or hypothesis")
        if event["kind"] == "scale":
            if event.get("source") not in strategies:
                raise ValueError("scale requires --source with an existing strategy ID")
        elif event.get("source") is not None:
            raise ValueError("--source is only for scale")
        if event["gain"] < 0 or event["cost"] <= 0 or not 0 <= event["confidence"] <= 1:
            raise ValueError("invalid gain, cost or confidence")
        return
    if not s or s["state"] == "forbidden":
        raise ValueError("unknown or forbidden strategy")
    run_id = event.get("run_id")
    if event.get("spent") is not None and event["spent"] < 0:
        raise ValueError("negative spend")
    unresolved = s["state"] in ("pending", "inconclusive")
    if unresolved and run_id != s.get("run_id"):
        raise ValueError("receipt must match the outstanding run ID")
    if kind == "reschedule":
        if not unresolved or event["due"] <= event["at"]:
            raise ValueError(
                "reschedule requires an unresolved attempt and a future time"
            )
        return
    if (
        kind == "state"
        and event.get("spent") is not None
        and not (
            unresolved
            and event["state"] in ("verified", "failed")
            and s.get("estimated")
        )
    ):
        raise ValueError("only replace an estimate when settling an outstanding round")
    if event.get("due") and event["state"] not in (
        "ready",
        "pending",
        "inconclusive",
        "blocked",
    ):
        raise ValueError("invalid due state")
    if s["state"] == "running":
        if run_id != s.get("run_id"):
            raise ValueError("run ID mismatch")
        if kind != "round":
            raise ValueError(
                "finish active work with round, use blocked and --spent 0 if cancelled before execution"
            )
    elif unresolved:
        if kind != "state":
            raise ValueError("resolve outstanding attempt first")
    elif event["state"] == "running" or (kind == "round" and s["state"] == "ready"):
        if run_id and any(e.get("run_id") == run_id for e in events):
            raise ValueError("duplicate run ID")
        tasks = queue(events, strategies, event["at"])
        if (
            event.get("spent") is not None
            and tasks["remaining"] is not None
            and Decimal(str(event["spent"])) > Decimal(tasks["remaining"])
        ):
            raise ValueError("unclaimed round exceeds remaining budget")
        if event["id"] not in tasks["ready"]:
            raise ValueError(
                "not ready, not due, active work, invalid source or insufficient budget"
            )
    elif run_id:
        raise ValueError("run ID only for starting or finishing work")
    starting = (kind == "state" and event["state"] in ("ready", "running")) or (
        kind == "round" and s["state"] == "ready"
    )
    if starting and not eligible(s, strategies):
        raise ValueError("scale requires a currently verified source strategy")
    if kind == "state" and event["state"] != "forbidden":
        allowed = {
            "proposed": {"ready", "blocked"},
            "ready": {"running", "blocked"},
            "failed": {"ready", "blocked"},
            "blocked": {"ready"},
            "verified": {"ready", "blocked"},
            "pending": {"verified", "failed"},
            "inconclusive": {"verified", "failed"},
        }
        if event["state"] not in allowed[s["state"]]:
            raise ValueError("invalid strategy transition")
    if kind == "round":
        if s["state"] not in ("ready", "running"):
            raise ValueError("round requires ready or running")
        if (
            event["state"] in ("pending", "inconclusive", "blocked")
            and event["value"] is not None
        ):
            raise ValueError("unresolved rounds cannot supply a measurement")
    elif event.get("value") is not None and (
        s["state"] not in ("pending", "inconclusive")
        or event["state"] not in ("verified", "failed")
    ):
        raise ValueError("only resolve an outstanding measurement once")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=Path.cwd())
    commands = parser.add_subparsers(dest="type", required=True)
    init = commands.add_parser("init")
    init.add_argument("goal", type=nonempty)
    init.add_argument("metric", type=nonempty)
    init.add_argument("baseline", type=number)
    init.add_argument("--direction", choices=["min", "max"], required=True)
    init.add_argument("--thresholds", type=thresholds, default="2,3,5,10")
    add = commands.add_parser("add")
    add.add_argument("id", type=nonempty)
    add.add_argument("hypothesis", type=nonempty)
    add.add_argument("kind", choices=KINDS)
    for field in ["gain", "confidence", "cost"]:
        add.add_argument(field, type=number)
    add.add_argument("--reversible", action="store_true")
    add.add_argument("--source", type=nonempty, help="source strategy ID for scale")
    add.set_defaults(state="proposed")
    for name in ["state", "round"]:
        cmd = commands.add_parser(name)
        cmd.add_argument("id", type=nonempty)
        cmd.add_argument(
            "state", choices=STATES[1:] if name == "state" else STATES[3:-1]
        )
        cmd.add_argument("evidence", type=nonempty)
        cmd.add_argument("trigger", type=nonempty)
        if name == "round":
            cmd.add_argument("--action", required=True, type=nonempty)
        cmd.add_argument("--spent", type=number)
        cmd.add_argument("--run-id", type=nonempty)
        cmd.add_argument("--due", type=timestamp)
        cmd.add_argument("--value", type=number)
    defer = commands.add_parser("reschedule")
    defer.add_argument("id", type=nonempty)
    defer.add_argument("trigger", type=nonempty)
    defer.add_argument("--run-id", type=nonempty)
    defer.add_argument("--due", type=timestamp, required=True)
    commands.add_parser("budget").add_argument("limit", type=number)
    commands.add_parser("due")
    commands.add_parser("recover")
    commands.add_parser("status")
    commands.add_parser("history").add_argument("--id")
    event = vars(parser.parse_args())
    root = event.pop("project").expanduser().resolve()
    folder = root / ".goal-pilot"
    log = folder / "events.jsonl"
    snapshot = folder / "STATE.md"
    kind = event["type"]
    lock = None
    try:
        if not root.is_dir() or any(p.is_symlink() for p in (folder, log, snapshot)):
            raise ValueError("invalid project or linked journal")
        if kind == "init":
            folder.mkdir(exist_ok=True)
        lock = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        readonly = kind in ("status", "history", "due")
        fcntl.flock(lock, fcntl.LOCK_SH if readonly else fcntl.LOCK_EX)
        if kind == "init":
            ignore = folder / ".gitignore"
            # A killed writer can leave unpublished staging files. Never replay them.
            staged = (".pilot-.gitignore-", ".pilot-events.jsonl-")
            if any(
                entry != ignore
                and not (
                    entry.name.startswith(staged)
                    and not entry.is_symlink()
                    and entry.is_file()
                )
                for entry in folder.iterdir()
            ):
                raise ValueError(
                    "existing journal or unknown files; inspect before initializing"
                )
            if ignore.is_symlink() or (
                ignore.exists() and ignore.read_bytes() != b"*\n"
            ):
                raise ValueError("unexpected .gitignore")
            if not ignore.exists():
                atomic_write(ignore, "*\n")
            events = []
            raw = ""
        else:
            if not log.exists():
                raise ValueError(
                    "no journal; retry init with original parameters if interrupted before first save"
                )
            raw = log.read_text(encoding="utf8")
            if not raw.endswith("\n"):
                raise ValueError("incomplete journal")
            events = [json.loads(line) for line in raw.split("\n")[:-1]]
        if kind in ("due", "recover"):
            tasks = queue(
                events, summarize(events)[1], datetime.now(timezone.utc).isoformat()
            )
            if kind == "recover":
                atomic_write(snapshot, report(events))
            print(json.dumps(tasks, ensure_ascii=False))
            return
        if kind == "status":
            print(report(events), end="")
            return
        if kind == "history":
            for row in events:
                if event["id"] is None or event["id"] == row.get("id"):
                    print(json.dumps(row, ensure_ascii=False))
            return
        event["at"] = datetime.now(timezone.utc).isoformat()
        validate(event, events)
        if event.get("value") is not None:
            event["delta"] = event["value"] - summarize(events)[3]
        summary = report(events + [event])
        atomic_write(log, raw + json.dumps(event, ensure_ascii=False) + "\n")
        try:
            os.fsync(lock)
            atomic_write(snapshot, summary)
        except OSError as exc:
            parser.error(
                f"event published, sync or snapshot failed: {exc}. Use status, do not retry"
            )
        print(summary, end="")
    except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
        parser.error(str(exc))
    finally:
        if lock is not None:
            os.close(lock)


if __name__ == "__main__":
    main()
