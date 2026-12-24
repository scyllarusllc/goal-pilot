# 本地记录与决策

适合单目标、单写入者。使用 Python 3.9+ 标准库。以下命令在目标项目目录执行，替换技能路径和示例数据。也可在子命令前传入 `--project /path/to/project`。只问进度时只用 status 和 history，缺少记录时读取已有材料，不初始化。

```sh
pilot="$HOME/.codex/skills/goal-pilot/scripts/pilot.py"
python3 "$pilot" init "减少冷启动时间" "冷启动中位数(ms)" 900 --direction min
python3 "$pilot" add cache "缓存解析结果可减少重复计算" explore 80 0.7 2 --reversible
python3 "$pilot" state cache ready "已核对本地修改权限和基线" "测试环境空闲"
python3 "$pilot" state cache running "工作区已隔离" "完成同条件测量"
python3 "$pilot" round cache verified "bench/after.csv，30次" "下版检查回归" --action "缓存解析结果" --value 820
python3 "$pilot" status
python3 "$pilot" history --id cache
```

- init 仅用于首次建档。方向 min 表示越小越好，max 表示越大越好。可设 `--thresholds 2,3,5,10`。在项目目标文件中保留成功条件、授权、指标口径、成本单位和基线证据。
- add 参数依次为稳定 ID、假设、类别、预期增量绝对值、置信度（0 到 1）、正成本。统一计量单位。脚本拦截重复 ID 和忽略大小写后相同的假设。另按对象和预期结果检查语义重复。不要编造估计，无可靠估计时使用定性记录。
- 扩大策略须指定来源，例如 `python3 "$pilot" add rollout "将缓存扩展至其他模块" scale 40 0.6 3 --source cache`。核实来源证据与扩大范围的关联。仅在来源当前为 verified 时允许就绪、推荐和启动。来源失效后仍可记录已启动工作的结果。旧版无来源的扩大策略不会被推荐。
- state 和 round 都依次传入 ID、状态、证据或原因、下次触发条件。proposed 经核实可转 ready。执行前标记 running，恢复时先核对是否已产生副作用。round 结束一次尝试，写明实际动作、成本和证据路径。verified 和 failed 可附当前项目绝对读数，缺失则省略。blocked、pending 和 inconclusive 不附读数。
- 待审或结果不明时先用 round 记录 pending 或 inconclusive 和实际动作，再查询回执，确认后例如 `python3 "$pilot" state cache verified "回执编号及测量来源" "下次复测" --value 820`，只结算一次。按测量时间顺序录入，旧读数仅写入证据。failed 需改变方法，blocked 需解除阻塞，verified 需确认维护或扩大范围的必要性，才可附新依据转 ready。forbidden 永久锁定。
- 只推荐 ready。按累计尝试次数计算各类别到下一轮的目标次数与实际次数之差，优先补足缺口。扩大有效策略 scale、改进 improve、探索 explore 的常规比例为 60/25/15，停滞时为 20/30/50。无已验证策略时为 10/20/70，并排除 scale。第二级停滞起排除上一轮假设。缺口相同时按预期增量 × 置信度 × 可逆系数（可逆 1，否则 0.5）÷ 成本降序排列。比例是启发式建议，优先遵守约束，记录偏离原因。
- .goal-pilot/events.jsonl 是追加记录，STATE.md 为自动生成的摘要。用 status 从日志重算，history 查看原始事件。init 创建本地 .gitignore 排除新日志，已有目录需单独核对忽略规则。保留本地备份，避免提交敏感信息。若写入中断，先检查末条事件和实际结果，勿盲目重试。
