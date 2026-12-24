import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class Pilot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / ".goal-pilot"
        self.call("init reduce ms 100 --direction min")
        self.call("add a cache explore 5 0.8 2 --reversible")
        self.call("state a ready authorized start")

    def call(self, args, fail=False):
        p = subprocess.run(
            [sys.executable, SCRIPTS / "pilot.py", *args.split()],
            check=False,
            cwd=self.root,
            text=True,
            capture_output=True,
        )
        self.assertEqual(p.returncode, 2 if fail else 0, p.stderr)
        return p.stdout

    def test_restart_and_read_only(self):
        self.call("round a verified benchmark monitor --action cache --value 80")
        files = {p: p.stat().st_mtime_ns for p in self.folder.iterdir()}
        status = self.call("status")
        self.assertEqual(status, (self.folder / "STATE.md").read_text(encoding="utf8"))
        self.assertIn("-20", status)
        self.assertEqual(len(self.call("history --id a").splitlines()), 3)
        self.assertEqual(
            files, {p: p.stat().st_mtime_ns for p in self.folder.iterdir()}
        )

    def test_guards(self):
        log = self.folder / "events.jsonl"
        before = log.read_bytes()
        for cmd in [
            "init again ms 10 --direction min",
            "add b CACHE explore 1 1 1",
            "add a new scale 1 1 1",
            "add b new improve 1 1 0",
            "round a verified test stop --action act --value nan",
        ]:
            self.call(cmd, True)
        self.assertEqual(before, log.read_bytes())
        self.call("state a forbidden policy never")
        self.call("state a ready override now", True)

    def test_pending(self):
        self.call("round a pending receipt later --action submit")
        self.call("state a ready retry now", True)
        self.call("round a pending retry later --action submit", True)
        self.assertIn("连续无增量 0", self.call("status"))
        out = self.call("state a failed receipt change --value 110")
        self.assertIn("轮次 1，连续无增量 1", out)
        self.call("state a failed receipt change --value 110", True)

    def test_ranking(self):
        self.call("add b lazy explore 6 1 2")
        self.call("state b ready ok now")
        self.call("add c inline improve 100 1 1")
        out = self.call("state c ready ok now")
        self.assertLess(out.index("a explore"), out.index("b explore"))
        self.assertLess(out.index("b explore"), out.index("c improve"))
        self.call("round a verified measured maintain --action cache --value 70")
        out = self.call("status")
        self.assertLess(out.index("c improve"), out.index("b explore"))

    def test_stagnation(self):
        for i in range(1, 11):
            out = self.call("round a failed measured change --action try --value 100")
            for threshold, action in [
                (2, "测量"),
                (3, "切换"),
                (5, "根本瓶颈"),
                (10, "可行性"),
            ]:
                if i == threshold:
                    self.assertIn(action, out)
            out = self.call("state a ready changed now")
            if i >= 3:
                self.assertNotIn("a explore", out)
        self.assertIn(
            "连续无增量 0",
            self.call("round a verified measured stop --action fix --value 90"),
        )

    def test_index(self):
        for name in [
            "PLAN.md",
            "plan1.md",
            "PLAN-003.md",
            "plan20261224.md",
            "plan0.md",
        ]:
            (self.root / name).touch()
        out = subprocess.check_output(
            [sys.executable, SCRIPTS / "plan_index.py", self.root], text=True
        )
        self.assertIn("DUPLICATE", out)
        self.assertIn("Missing: 2\n", out)
        self.assertIn("Next: PLAN-004.md", out)
        self.assertNotIn("plan0.md", out)

    def test_max_and_custom_thresholds(self):
        (self.root / "other").mkdir()
        self.call(
            "--project other init grow users 1 --direction max --thresholds 1,2,3,4"
        )
        self.call("--project other add b demo explore 1 1 1")
        self.call("--project other state b ready checked now")
        self.call("--project other state b running begun wait")
        self.call("--project other state b ready retry now", True)
        out = self.call(
            "--project other round b failed checked change --action run --value 1"
        )
        self.assertIn("检查执行质量", out)
        self.call("--project other state b ready changed now")
        out = self.call(
            "--project other round b verified checked stop --action run --value 4"
        )
        self.assertIn("本轮变化 +3", out)
        self.assertIn("连续无增量 0", out)

    def test_incomplete_log(self):
        log = self.folder / "events.jsonl"
        damaged = log.read_bytes() + b'{"id":'
        log.write_bytes(damaged)
        self.call("state a running checked now", True)
        self.assertEqual(log.read_bytes(), damaged)

    def test_unresolved_requires_round(self):
        self.call("state a running authorized start")
        for state in ("pending", "inconclusive"):
            self.call(f"state a {state} receipt wait", True)
        self.call("round a inconclusive receipt wait --action submit")
        out = self.call("state a verified receipt done --value 90")
        self.assertIn("轮次 1，", out)
        self.assertIn("submit", out)
        self.assertIn("净变化 -10", out)

    def test_legacy_pending_replayed_once(self):
        self.call("state a running authorized start")
        log = self.folder / "events.jsonl"
        with log.open("a", encoding="utf8") as stream:
            stream.write(
                '{"id":"a","type":"state","state":"pending","evidence":"ticket","trigger":"wait","at":"2026-01-01"}\n'
            )
        before = log.read_bytes()
        self.assertIn("轮次 1，", self.call("status"))
        self.assertEqual(log.read_bytes(), before)
        self.assertIn("轮次 1，", self.call("state a verified receipt done --value 90"))

    def test_scale_requires_own_verified_source(self):
        self.call("add b lazy explore 1 1 1")
        self.call("add c rollout scale 1 1 1", True)
        self.call("add c rollout scale 1 1 1 --source missing", True)
        self.call("add c rollout scale 1 1 1 --source b")
        self.call("round a verified bench done --action cache --value 90")
        self.call("state c ready authorized start", True)
        self.call("state b ready authorized start")
        self.call("round b verified bench done --action lazy --value 80")
        self.assertIn("c scale", self.call("state c ready authorized start"))
        self.assertNotIn("c scale", self.call("state b blocked regression wait"))
        self.call("state c running start wait", True)
        self.call("round c verified result done --action rollout", True)

    def test_private_records_ignored(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        for root in (self.root, SCRIPTS.parent):
            for name in ("events.jsonl", "STATE.md"):
                subprocess.run(
                    ["git", "check-ignore", "--no-index", "-q", f".goal-pilot/{name}"],
                    cwd=root,
                    check=True,
                )

    def test_due_times_and_receipt(self):
        self.call("add b lazy explore 1 1 1")
        self.call("state b ready ok wait --due 2099-01-01T00:00:00", True)
        self.call("state b ready ok wait --due 2099-01-01T00:00:00+08:00")
        self.call("state b running ok wait", True)
        self.call("round b verified ok next --action premature", True)
        self.assertEqual(json.loads(self.call("due"))["ready"], ["a"])
        self.call(
            "round a pending ticket wait --action send --due 2020-01-01T00:00:00Z"
        )
        self.assertEqual(json.loads(self.call("due"))["review"], ["a"])
        self.call("state a verified receipt done")
        self.assertEqual(json.loads(self.call("due"))["review"], [])

    def test_budget_and_overrun(self):
        self.call("budget -1", True)
        self.call("budget 1")
        self.call("state a running ok start", True)
        self.call("round a failed bench done --action bypass", True)
        self.call("budget 2")
        self.call("state a running ok start --run-id once")
        self.call(
            "round a failed bench done --run-id once --action cache --spent -1", True
        )
        self.call("round a failed bench done --run-id once --action cache --spent 2.5")
        self.call("state a ready changed now")
        tasks = json.loads(self.call("due"))
        self.assertEqual(tasks["remaining"], "-0.5")
        self.assertEqual(tasks["ready"], [])
        self.call("budget 4.5")
        self.call("round a verified bench done --action cache")
        tasks = json.loads(self.call("due"))
        self.assertEqual(tasks["estimated_rounds"], 1)
        self.assertEqual(float(tasks["remaining"]), 0)

    def test_concurrent_claim_and_recovery(self):
        self.call("add b lazy explore 1 1 1")
        self.call("state b ready ok start")
        jobs = [
            subprocess.Popen(
                [
                    sys.executable,
                    SCRIPTS / "pilot.py",
                    "state",
                    key,
                    "running",
                    "ok",
                    "check",
                    "--run-id",
                    key,
                ],
                cwd=self.root,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            for key in ("a", "b")
        ]
        self.assertEqual(sorted(job.wait(timeout=15) for job in jobs), [0, 2])
        snapshot = self.folder / "STATE.md"
        snapshot.unlink()
        log = self.folder / "events.jsonl"
        before = log.read_bytes()
        tasks = json.loads(self.call("recover"))
        self.assertEqual(before, log.read_bytes())
        self.assertEqual(snapshot.read_text(encoding="utf8"), self.call("status"))
        self.assertEqual(tasks["ready"], [])
        self.assertEqual(len(tasks["active"]), 1)
        key = tasks["active"][0]["id"]
        self.call(f"round {key} failed checked stop --action run --run-id stale", True)
        self.call(f"round {key} inconclusive check wait --action run --run-id {key}")
        self.call(f"state {key} failed receipt change --run-id {key}")
        self.call(f"state {key} ready changed now")
        self.call(f"state {key} running ok start --run-id {key}", True)

    def test_parallel_writes_preserve_history(self):
        jobs = [
            subprocess.Popen(
                [
                    sys.executable,
                    SCRIPTS / "pilot.py",
                    "add",
                    str(i),
                    str(i),
                    "explore",
                    "1",
                    "1",
                    "1",
                ],
                cwd=self.root,
                stdout=subprocess.DEVNULL,
            )
            for i in range(6)
        ]
        self.assertEqual([job.wait(timeout=15) for job in jobs], [0] * 6)
        self.assertEqual(len(self.call("history").splitlines()), 9)
        self.assertEqual(
            (self.folder / "STATE.md").read_text(encoding="utf8"), self.call("status")
        )

    def test_interrupted_publish(self):
        import runpy
        from unittest.mock import patch

        publish = runpy.run_path(str(SCRIPTS / "pilot.py"))["atomic_write"]
        log = self.folder / "events.jsonl"
        before = log.read_bytes()
        files = set(self.folder.iterdir())
        with (
            patch("os.replace", side_effect=OSError("interrupted")),
            self.assertRaises(OSError),
        ):
            publish(log, "partial")
        self.assertEqual(log.read_bytes(), before)
        self.assertEqual(set(self.folder.iterdir()), files)

    def test_late_receipt_cannot_settle_another_attempt(self):
        self.call("round a pending t1 check --action submit --run-id r1")
        self.call("state a failed receipt retry --run-id r1")
        self.call("state a ready changed start")
        self.call("state a running authorized start --run-id r2")
        self.call("round a inconclusive t2 check --action retry --run-id r2")
        before = self.call("history")
        for suffix in ("", " --run-id r1"):
            self.call("state a verified stale stop --value 10" + suffix, True)
        self.assertEqual(self.call("history"), before)
        self.call("state a verified receipt stop --value 90 --run-id r2")
        self.call("state a verified duplicate stop --run-id r2", True)
        self.assertIn("净变化 -10", self.call("status"))

    def test_direct_round_budget_boundary(self):
        self.call("budget 10")
        self.call("round a failed bench retry --action try --spent 4")
        self.call("state a ready changed now")
        before = self.call("history")
        self.call(
            "round a verified bench done --action try --spent 6.01 --run-id x", True
        )
        self.assertEqual(before, self.call("history"))
        self.call("round a verified bench done --action try --spent 6 --run-id x")
        self.assertEqual(float(json.loads(self.call("due"))["remaining"]), 0)

    def test_restart_partial_init(self):
        for name in ("empty", "ignored", "staged", "unknown"):
            folder = self.root / name / ".goal-pilot"
            folder.mkdir(parents=True)
            if name == "staged":
                (folder / ".pilot-events.jsonl-abandoned").write_bytes(b'{"partial"')
            if name == "ignored":
                (folder / ".gitignore").write_bytes(b"*\n")
            if name == "unknown":
                (folder / "STATE.md").write_bytes(b"old")
            cmd = f"--project {name} init goal ms 1 --direction min"
            self.call(cmd, name == "unknown")
            if name == "unknown":
                self.assertEqual((folder / "STATE.md").read_bytes(), b"old")
                self.assertFalse((folder / "events.jsonl").exists())
                continue
            self.assertEqual((folder / ".gitignore").read_bytes(), b"*\n")
            self.call(cmd, True)
            self.assertEqual(
                len(self.call(f"--project {name} history").splitlines()), 1
            )

    def test_reconcile_estimate_once(self):
        self.call("budget 5")
        self.call("round a pending t check --action send --run-id r")
        self.call("add b lazy explore 1 1 1")
        self.call("state b ready ok now")
        self.call("round b pending t2 wait --action submit --spent 1")
        self.call("state b failed receipt done --spent 2", True)
        self.call("state a verified receipt done --run-id r --spent -1", True)
        self.call("state a verified receipt done --run-id r --spent 5")
        self.call("state a verified receipt done --run-id r --spent 5", True)
        tasks = json.loads(self.call("due"))
        self.assertEqual(float(tasks["spent"]), 6)
        self.assertEqual(tasks["estimated_rounds"], 0)
        self.assertEqual(float(tasks["remaining"]), -1)
        self.assertIn("轮次 2，", self.call("status"))

    def test_reschedule_preserves_claim_and_estimate(self):
        self.call("round a pending ticket check --action send --run-id r")
        before = json.loads(self.call("due"))
        self.assertEqual(before["review_runs"], {"a": "r"})
        cmd = "reschedule a later --due 2099-03-01T10:00:00+08:00"
        self.call(cmd, True)
        self.call(cmd + " --run-id stale", True)
        self.call("reschedule a later --due 2000-01-01T00:00:00Z --run-id r", True)
        self.call(cmd + " --run-id r")
        after = json.loads(self.call("recover"))
        self.assertEqual(after["review"], [])
        self.assertEqual(after["spent"], before["spent"])
        self.assertEqual(after["estimated_rounds"], 1)
        self.call("state a verified ticket done --run-id r --spent 0.5")
        self.assertEqual(json.loads(self.call("due"))["spent"], "0.5")
        self.call(cmd + " --run-id r", True)
