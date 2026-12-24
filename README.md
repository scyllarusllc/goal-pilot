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
