"""Small end-to-end controller checks. Lake is simulated, not a proof."""
import json
from pathlib import Path
from unittest.mock import patch

from helpers import RESEARCH, WorkspaceCase
from runtime_v9.cli import execute, packet, parser
from runtime_v9.core import ProtocolError, validate_plan, validate_spec


FIRST = {"group": "identity", "module": "Demo", "declaration": "Demo.target",
         "expected_type": "∀ n : Nat, n = n"}
SECOND = {**FIRST, "group": "algebra", "declaration": "Nat.add_zero",
          "expected_type": "∀ n : Nat, n + 0 = n"}
FORMAL = {**RESEARCH, "mode": "formal", "lean": {"project": "lean", "targets": [FIRST, SECOND]}}


class GroupWorkflow(WorkspaceCase):
    def test_strategy_references_direct_lemmas_only(self):
        last = {"id": "result", "statement": "Conclude", "depends_on": ["bridge"]}
        plan = {"spec_hash": "r:1", "target": "result", "literature": {"not_needed_reason": "Elementary"},
                "nodes": [{"id": "base", "statement": "Given"},
                          {"id": "bridge", "statement": "Lift", "depends_on": ["base"]}, last]}
        self.assertEqual(validate_plan(plan, "r:1"), [])
        for kind, keys in (("bridge", ("transport", "return")),
                           ("effective", ("coverage", "correctness", "termination")),
                           ("comparison", ("upper", "lower", "alignment"))):
            strategy = {"kind": kind, "parameters": "fixed d", "boundary": "d = 0",
                        "obligations": dict.fromkeys(keys, "bridge")}
            last["proof_strategy"] = strategy
            self.assertEqual(validate_plan(plan, "r:1"), [])
            strategy["obligations"][keys[-1]] = "base"
            self.assertIn(keys[-1], " ".join(validate_plan(plan, "r:1")))
            del strategy["obligations"][keys[-1]]
            self.assertTrue(validate_plan(plan, "r:1"))
            last["depends_on"].append("missing")
            strategy["obligations"][keys[-1]] = "missing"
            self.assertIn(f"result.proof_strategy.obligations.{keys[-1]}", " ".join(validate_plan(plan, "r:1")))
            last["depends_on"].pop()

    def test_grouped_spec_is_unambiguous(self):
        old = {"project": "lean", **{k: v for k, v in FIRST.items() if k != "group"}}
        self.assertEqual(validate_spec({**FORMAL, "lean": old})["lean"], old)
        for lean in ({**old, "targets": [FIRST]}, {"project": "lean", "targets": []},
                     {"project": "lean", "targets": [FIRST, {**FIRST, "group": "other"}]},
                     {"project": "lean", "targets": [SECOND, {**FIRST, "declaration": "_root_.Nat.add_zero"}]},
                     {"project": "lean", "targets": [{**FIRST, "project": "outside"}]}):
            with self.assertRaises(ProtocolError):
                validate_spec({**FORMAL, "lean": lean})
        self.assertEqual(validate_spec(FORMAL), FORMAL)

    def test_only_latest_unfiltered_replay_counts(self):
        self.artifact("lean/lakefile.toml", 'name = "demo"\n')
        self.store.revise("r", FORMAL, "two targets")
        self.assertEqual(self.store.status("r")["coverage"]["not_checked"], 2)
        self.store.add_task("r", "blind", "auditor", "hidden original")
        blind = packet(self.store, "r", "blind", blind=True)
        self.assertNotIn("hidden original", json.dumps(blind))
        self.assertEqual(set(blind["context"]["lean"]["targets"][0]), {"module", "declaration", "expected_type"})
        self.store.cancel_task("r", "blind", "fixture only")
        self.spec_review(); self.plan(); self.evidence("candidate", "fixture"); self.refutation()
        for stage in ("spec", "plan", "candidate", "refutation"):
            self.assertTrue(self.store.gate("r", stage)["accepted"])

        def process(argv, cwd, log, timeout):
            log.write_text(f"'{Path(argv[-1]).stem}' does not depend on any axioms\n", encoding="utf-8")
            return {"argv": argv, "exit_code": 0, "timed_out": False}

        def verify(*args):
            return execute(parser().parse_args(["--root", str(self.root), "verify", "r", *args]))

        def accepted():
            return self.store.gate("r", "verify", record=False)["accepted"]

        with patch("runtime_v9.runner.shutil.which", return_value="lake"), \
             patch("runtime_v9.runner._command_output", return_value="mock"), \
             patch("runtime_v9.runner.run_process", side_effect=process):
            with self.assertRaises(ProtocolError):
                verify("--group", "unknown")
            for group in ("identity", "algebra"):
                self.assertEqual(verify("--group", group)["result"], "partial")
                self.assertEqual(self.store.status("r")["coverage"]["checked"], 1)
            self.assertFalse(accepted())
            self.assertEqual(verify()["result"], "checked_local")
            self.assertTrue(accepted())
            partial = verify("--group", "identity")
            self.assertFalse(accepted())
            # Interleave a real withdrawal on a second connection between the two status reads.
            latest = self.store._latest_group_replay

            def withdraw_after_read(c, row):
                replay = latest(c, row)
                self.store.withdraw("r", partial["evidence_id"], "do not resurrect old success")
                return replay

            with patch.object(self.store, "_latest_group_replay", side_effect=withdraw_after_read):
                snapshot = self.store.status("r")
            self.assertIn(snapshot["latest_replay"]["evidence_id"], {e["id"] for e in snapshot["evidence"]})
            self.assertFalse(accepted())
            self.assertEqual(self.store.status("r")["coverage"]["checked"], 0)
