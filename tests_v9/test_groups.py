"""Grouped replay contracts with a real Store and simulated Lake, not Lean proofs."""
from pathlib import Path
from unittest.mock import patch

from helpers import RESEARCH, WorkspaceCase
from runtime_v9 import grouped


FIRST = {"group": "identity", "module": "Demo", "declaration": "Demo.target",
         "expected_type": "∀ n : Nat, n = n"}
SECOND = {**FIRST, "declaration": "Demo.other"}


class GroupReplay(WorkspaceCase):
    def setUp(self):
        super().setUp()
        self.artifact("lean/lakefile.toml", 'name = "demo"\n')
        self.lake = self.enterContext(patch("runtime_v9.runner.shutil.which", return_value="lake"))
        self.enterContext(patch("runtime_v9.runner._command_output", return_value="mock version"))
        self.calls = []
        self.enterContext(patch("runtime_v9.runner.run_process", side_effect=self.process))

    def process(self, argv, cwd, log, timeout):
        self.assertEqual((cwd, timeout), (self.store.root / "lean", 20))
        self.calls.append(argv)
        output = "mock build"
        if argv[1] == "env":
            source = (cwd / argv[-1]).read_text(encoding="utf-8")
            axiom = "sorryAx" if "@Demo.placeholder" in source else "propext"
            output = f"'{Path(argv[-1]).stem}' depends on axioms: [{axiom}]"
        log.write_text(output, encoding="utf-8")
        return {"argv": argv, "exit_code": int(argv[-1] == "+Broken"), "timed_out": False}

    def register(self, *targets):
        self.spec = {**RESEARCH, "mode": "formal", "lean": {"project": "lean", "targets": list(targets)}}
        self.revision = self.store.revise("r", self.spec, "group fixture")["spec_hash"]

    def verify(self, group=None):
        result = grouped.verify_grouped(self.store, "r", self.spec, self.revision, group=group, timeout=20)
        with self.store.connect() as c:
            row = c.execute("SELECT * FROM evidence WHERE id=?", (result["evidence_id"],)).fetchone()
            self.assertEqual((row["kind"], row["producer"]), ("lean_replay", "mathprove.runner.v9"))
            receipt = self.store._json_evidence(row)
        self.assertEqual(receipt["result"], result["result"])
        return result, receipt

    def errors(self, receipt):
        return grouped.check_receipt(self.store.root, self.spec, self.revision, receipt)

    def test_one_build_two_audits_and_bound_receipt(self):
        self.register(FIRST, SECOND)
        result, receipt = self.verify()
        self.assertEqual(result["result"], "checked_local")
        build, left, right = self.calls
        self.assertEqual(build, ["lake", "build", "+Demo"])
        self.assertNotEqual(left[-1], right[-1])
        self.assertIsNone(receipt["group"])
        self.assertEqual(self.errors(receipt), [])
        first, second = receipt["targets"]
        with self.subTest("shared build and independent audit logs"):
            rows = result["coverage"]["targets"]
            self.assertEqual([r.get("build_log") for r in rows], [receipt["builds"][0]["command"]["log_path"]] * 2)
            self.assertEqual([r["target_log"] for r in rows], [t["command"]["log_path"] for t in receipt["targets"]])
        for field, records in (("targets", [first]), ("targets", [first, first]), ("targets", [second, first]),
                               ("targets", [first, second, {**second, "declaration": "Demo.extra"}]),
                               ("builds", [*receipt["builds"], {"module": "Other"}])):
            with self.subTest(field=field, size=len(records)):
                changed = {**receipt, field: records}
                self.assertTrue(self.errors(changed))
                self.assertLess(grouped.coverage(self.spec, changed)["checked"], 2)
        for bad in ({"command": second["command"]}, {"target_type_checked": 1},
                    {"command": {**first["command"], "timed_out": True}}):
            changed = {**receipt, "targets": [{**first, **bad}, second]}
            self.assertTrue(self.errors(changed))
            self.assertEqual(grouped.coverage(self.spec, changed)["checked"], 1)
        short = {"schema": grouped.SCHEMA, "spec_hash": self.revision, "group": None,
                 "result": "failed", "failure": "Grouped Lean replay exceeds 4 MiB"}
        self.assertEqual(grouped.coverage(self.spec, short)["targets"][0]["reason"], short["failure"])
        receipt["builds"][0]["command"]["argv"][-1] = "+Other"
        self.assertTrue(self.errors(receipt))
        self.assertIsNone(grouped.coverage(self.spec, receipt)["targets"][0]["build_log"])

    def test_failed_module_and_sorry_preserve_independent_success(self):
        broken = {**FIRST, "module": "Broken", "declaration": "Broken.one"}
        self.register(broken, {**broken, "declaration": "Broken.two"},
                      {**FIRST, "declaration": "Demo.placeholder"}, SECOND)
        result, receipt = self.verify()
        self.assertEqual(result["result"], "failed")
        self.assertEqual([cmd[-1] for cmd in self.calls[:2]], ["+Broken", "+Demo"])
        self.assertEqual(len(self.calls), 4)
        rows = result["coverage"]["targets"]
        self.assertEqual([row["status"] for row in rows], ["failed", "failed", "failed", "checked"])
        self.assertIn("build", rows[0]["reason"].lower())
        self.assertIn("sorryAx", rows[2]["reason"])
        self.assertTrue(self.errors(receipt))

    def test_filter_covering_every_target_is_partial_and_preflight_failure_is_recorded(self):
        self.register(FIRST, SECOND)
        result, receipt = self.verify("identity")
        self.assertEqual(result["result"], "partial")
        self.assertEqual(result["coverage"]["groups"]["identity"]["checked"], 2)
        self.assertTrue(self.errors({**receipt, "result": "checked_local"}))
        self.lake.return_value = None
        failed, latest = self.verify()
        self.assertNotEqual(result["evidence_id"], failed["evidence_id"])
        self.assertEqual(latest["result"], "failed")
        self.assertIn("lake", latest["failure"].lower())
        self.assertEqual(failed["coverage"]["checked"], 0)
