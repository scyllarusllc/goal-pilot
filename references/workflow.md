# 本地记录与决策

适合 macOS 或 Linux 本地文件系统上的单目标项目。使用 Python 3.9+ 标准库。以下命令在目标项目目录执行，替换技能路径和示例数据。也可在子命令前传入 `--project /path/to/project`。只问进度时只用 status 和 history，缺少记录时读取已有材料，不初始化。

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

## v0.4

以下是独立示例。先按上文初始化，并添加仍为 proposed 的 cache 策略。仅在用户授权的范围内执行。调度由外部系统触发，脚本不安装定时任务。

```sh
python3 "$pilot" budget 12
python3 "$pilot" state cache ready "已核对权限" "测试窗口" --due 2026-01-01T09:00:00+08:00
python3 "$pilot" due
python3 "$pilot" status
python3 "$pilot" state cache running "授权有效" "核对测试输出" --run-id bench-001
# 领取成功后才执行实际测试。以下仅演示如何记录待审结果。
python3 "$pilot" round cache pending "任务编号 81" "查询结果" --action "运行基准测试" --spent 1.5 --run-id bench-001 --due 2026-01-02T09:00:00+08:00
```

- **调度**。due 按 UTC 比较带时区的 ISO 时间。未设时间即刻可检查。review 为待核实的结果或阻塞项，只查状态。ready 为已到期且预算允许的列表，不代表优先级，按 status 建议和用户约束筛选。高频检查回执，低频复盘候选。定时检查使用实时命令，快照不会随时钟更新。
- **领取**。同一目录的协作进程使用系统文件锁。每个项目一次只允许一个 running。调度器对同一次计划触发使用相同的项目内唯一键，禁止复用旧键。领取失败或响应丢失时先查 due 和 history。旧版无键命令仅适合人工串行使用。不要混用旧版写入器、网络盘或多机副本。
- **中断**。recover 从日志重建 STATE.md 并返回与 due 相同的队列，不改历史。active 包含运行键、开始时间与核对提示。进程退出会释放文件锁，任务仍保留。确认原执行者已停止后，用原键补记 round。结果不明用 inconclusive，确认从未执行可用 blocked 和 --spent 0。待审结算用 state，不重复记账。日志损坏时停止写入，从可信备份核对恢复。两个文件分别原子替换，日志优先。
- **预算**。使用与策略成本相同的单位。默认无上限，budget 设置自项目开始的累计上限，0 可暂停新尝试。每轮只计一次，未填 --spent（含旧记录）按预估成本计入，estimated_rounds 显示估算轮数。成本等于余额时允许启动。已启动任务仍可登记超支并显示负余额。脚本不能限制外部服务扣费，执行前另行核对实际最高花费。

### 回执、复查和成本结算

`due` 的 review_runs 将到期策略映射到待核对的运行 ID。先用历史记录确认回执属于本轮，再沿用提交时的键。旧版无键记录继续无键结算，无法自动区分迟到回执。以下示例接续 bench-001，仅在回执仍未到时改期，收到回执后即可结算。

```sh
python3 "$pilot" reschedule cache "再次查询任务 81" --due 2099-01-01T09:00:00+08:00 --run-id bench-001
python3 "$pilot" state cache verified "任务 81 已完成" "检查下版" --run-id bench-001 --value 820
```

- reschedule 仅接受 pending 或 inconclusive，以及带时区的未来时间。改期不新增尝试、不收费、不改变运行键。
- 若 round 没有填实际成本，可在最终 verified 或 failed 的 state 命令中用 --spent 填实际总额，替换本轮估算。已记实付金额不可重复结算。示例中已记 1.5，因此省略 --spent。
- 未领取直接记 round 时，预估和所填实际成本均不得超出余额。已领取的工作和迟到的账单允许如实登记超支。
- 首次初始化若在日志落盘前中断，核对目录后用原参数重新运行 init。已有日志时改用 recover。发现未知文件应先检查备份，不要清空目录。
