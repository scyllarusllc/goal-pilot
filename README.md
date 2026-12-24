# skill-achieve-goal

A Codex skill for carrying a project goal across sessions. It reads prior work, selects a useful next action, checks the result, and leaves a record for the next run. The instructions and goal template are in Chinese.

## Install

```sh
git clone https://github.com/scyllarusllc/skill-achieve-goal.git
mkdir -p ~/.codex/skills
ln -s "$PWD/skill-achieve-goal" ~/.codex/skills/skill-achieve-goal
```

Use an unused destination. Restart Codex to discover the skill.

## Try it

Open the target project and ask Codex:

> Use $skill-achieve-goal to reduce cold start time. Establish a baseline, make one reversible improvement, and measure again under the same conditions.

> 用 $skill-achieve-goal 继续上次的目标。读取历史记录，选择一个尚未验证的方案，执行并记录结果。

For a read-only review, ask for progress only. A recurring schedule requires a separate request and a scheduler. The skill does not run a background service.

## Files

- [Skill instructions](SKILL.md)
- [Optional project goal template](assets/GOAL.md)
- [Plan index](scripts/plan_index.py) uses Python 3 and the standard library. Run `python3 scripts/plan_index.py /path/to/project` to see gaps, duplicate numbers and the next plan filename. It treats PLAN.md as plan 1 and never writes files.

Keep private project records in the target workspace. Review changes before publishing any project data.
