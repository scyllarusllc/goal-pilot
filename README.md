# GoalPilot

A Codex skill for carrying a project goal across sessions. It reads prior work, selects a useful next action, checks the result, and leaves a record for the next run. The instructions and goal template are in Chinese.

## Install

```sh
git clone https://github.com/scyllarusllc/goal-pilot.git
mkdir -p ~/.codex/skills
ln -s "$PWD/goal-pilot" ~/.codex/skills/goal-pilot
```

Use an unused destination. Restart Codex to discover the skill.

## Try it

Open the target project and ask Codex:

> Use $goal-pilot to reduce cold start time. Establish a baseline, make one reversible improvement, and measure again under the same conditions.

> 用 $goal-pilot 继续上次的目标。读取历史记录，选择一个尚未验证的方案，执行并记录结果。

For a read-only review, ask for progress only. A recurring schedule requires a separate request and a scheduler. The skill does not run a background service.

## Files

- [Skill instructions](SKILL.md)
- [Optional project goal template](assets/GOAL.md)
- [Plan index](scripts/plan_index.py) uses Python 3 and the standard library. Run `python3 scripts/plan_index.py /path/to/project` to see gaps, duplicate numbers and the next plan filename. It treats PLAN.md as plan 1 and never writes files.

Keep private project records in the target workspace. Review changes before publishing any project data.

## Local memory and strategy selection (v0.2–v0.3)

For a single measurable goal, follow the [worked example](references/workflow.md).
Use Python 3.9+ on macOS or Linux. Run `python3 scripts/pilot.py --project /path/to/project status`
to reconstruct progress and rank ready strategies without writing files.
The journal tracks one primary metric, evidence, outcomes and retry conditions.
Recommendations never execute actions. Exclude
`.goal-pilot/` from version control when records are private.

The plan index ignores zero and valid YYYYMMDD dates, and follows the highest
numbered plan's filename style. Run tests with `python3 -m unittest discover -s tests -v`.

## v0.4 — Coordinated runs

Use `due` for a read-only JSON queue and `status` for ranked suggestions.
Claim a strategy with `state ID running EVIDENCE TRIGGER --run-id KEY`
before any work. Only proceed on success. Keep the same key through
`round`, optional `reschedule` and final receipt settlement with `state`. Use `recover` after interruption to rebuild the snapshot and inspect
unfinished work. A local directory lock serializes writers and file replacement
publishes complete journal and snapshot files individually.

`budget LIMIT` sets a cumulative cap for new attempts. Record actual cost with
`round --spent AMOUNT`. See the [scheduler example](references/workflow.md#v04)
for timing, recovery and cost accounting. No scheduler is installed or started.

## v1.0 — Multiple goals, lessons and evaluation

Run `python3 scripts/pilot.py goals` for a project overview. Use
`--goal NAME` before a command to select a separate journal. Existing journals
remain available as `default`. Use `init ... --target VALUE` for a numeric target
and `evaluate` for a read-only progress report. Goals share a project lock and
run IDs, with independent budgets and measurements.

The [v1.0 walkthrough](references/workflow.md#v10) covers exporting a selected
lesson and adapting it as a proposed experiment elsewhere. Review text for
sensitive information before sharing it. No cross-project scan or network service
is required.

Run `python3 -B -m unittest discover -s tests -p test_scenarios.py -v` to exercise
lossless compression on local documentation, SQLite query work before and after
indexing, goal isolation, legacy journals and lesson validation. These local
scenarios use temporary projects and do not measure production traffic.

If `goals` includes `_errors`, treat it as diagnostics and pause new work.
Healthy goals can still settle existing attempts. Restore missing journals from
backup before resuming. Imported lesson text stays in JSON history and is omitted
from newly generated Markdown summaries.
