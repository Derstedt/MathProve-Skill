"""One local Lake replay for a manifest of independently audited declarations."""
from __future__ import annotations

from pathlib import Path
import re
import subprocess
import uuid

from . import runner
from .core import ProtocolError, Store, atomic_write, dumps, safe_path, utc

SCHEMA = "mathprove.lean-group-replay.v9"
_TRUST = "local Lean compilation and axiom inspection; historical result for the recorded targets"
_ERRORS = (OSError, ValueError, subprocess.SubprocessError)  # Includes ProtocolError.


def _plan(spec, group, directory, lake):
    """Derive the same unique commands and paths for execution and receipt validation."""
    builds, checks = {}, {}
    token = directory.rsplit("-", 1)[-1]
    for i, target in enumerate(spec["lean"]["targets"]):
        if group is not None and target["group"] != group:
            continue
        module = target["module"]
        if module not in builds:
            builds[module] = ([lake, "build", "+" + module], f"{directory}/build-{i}.log")
        audit = f"mathprove_audit_{token}_{i}.lean"
        checks[target["declaration"]] = ([lake, "env", "lean", audit], f"{directory}/target-{i}.log")
    return builds, checks


def _command_result(command, plan) -> tuple[bool, str | None]:
    """Report a planned log even for a failed command, but not an unstarted attempt."""
    argv, log = plan
    if (not isinstance(command, dict) or command.get("argv") != argv or command.get("log_path") != log
            or type(command.get("exit_code")) is not int or type(command.get("timed_out")) is not bool):
        return False, None
    return command["exit_code"] == 0 and not command["timed_out"], log


def _invoke(root, project, record, plan, timeout, label):
    argv, path = plan
    log = safe_path(root, path)
    record["command"] = {"argv": argv, "log_path": path}  # Keep the attempt even if launch fails.
    command = runner.run_process(argv, project, log, timeout)
    if not isinstance(command, dict):
        raise ProtocolError(f"{label} returned no command result")
    record["command"] = {**command, "log_path": path}
    if command.get("timed_out"):
        raise ProtocolError(f"{label} timed out")
    passed, _ = _command_result(record["command"], plan)
    if not passed or not log.is_file():
        raise ProtocolError(f"{label} failed or missing log")
    return log


def _axioms(log, name):
    return runner.parse_axioms(log.read_text(encoding="utf-8", errors="replace"), name)


def _execute(root, receipt, timeout):
    spec = receipt["spec"]
    directory = receipt["replay_directory"]
    safe_path(root, directory).mkdir(parents=True)
    project = safe_path(root, spec["lean"]["project"], exists=True)
    problems = runner.lock_errors(project)
    lake = runner.shutil.which("lake")
    if not lake:
        problems.append("lake is unavailable")
    if problems:
        raise ProtocolError("Lean verification preflight failed: " + "; ".join(problems))
    tools = receipt["toolchain"] = {
        "lake": lake, "lean_version": runner._command_output([lake, "env", "lean", "--version"], project, timeout),
        "lake_version": runner._command_output([lake, "--version"], project, timeout),
    }
    toolchain = safe_path(root, project / "lean-toolchain")
    if toolchain.is_file():
        tools["lean_toolchain"] = toolchain.read_text(encoding="utf-8").strip()
    builds, checks = _plan(spec, receipt["group"], directory, lake)
    failures = {}
    for module, plan in builds.items():
        build = {"module": module, "status": "checked", "reason": None}
        try:
            _invoke(root, project, build, plan, timeout, "Lake build")
        except _ERRORS as exc:
            failures[module] = f"Build +{module}: {exc}"
            build.update(status="failed", reason=failures[module])
        receipt["builds"].append(build)

    for target in spec["lean"]["targets"]:
        row = {**target, "status": "not_checked", "reason": None, "target_type_checked": False, "axioms": None}
        receipt["targets"].append(row)
        plan = checks.get(target["declaration"])
        if plan is None:
            continue
        if target["module"] in failures:
            row.update(status="failed", reason=failures[target["module"]])
            continue
        try:
            source = Path(spec["lean"]["project"]) / plan[0][-1]
            audit = safe_path(root, source)
            atomic_write(audit, runner._audit_code({"lean": target}, audit.stem))
            row["audit_source"] = {"path": source.as_posix()}
            log = _invoke(root, project, row, plan, timeout, "Target type check")
            row["target_type_checked"] = True
            axioms = row["axioms"] = _axioms(log, audit.stem)
            if "sorryAx" in axioms:
                raise ProtocolError("Target depends on sorryAx (sorry/admit)")
            unexpected = set(axioms) - runner.ALLOWED_AXIOMS
            if unexpected:
                raise ProtocolError("Unexpected axioms: " + ", ".join(sorted(unexpected)))
            row["status"] = "checked"
        except _ERRORS as exc:
            row.update(status="failed", reason=str(exc))


def verify_grouped(store: Store, run: str, spec: dict, revision: str, *, group: str | None, timeout: int) -> dict:
    if spec.get("mode") != "formal" or not spec["lean"].get("targets"):
        raise ProtocolError("Grouped verification requires a formal Lean target list")
    if group is not None and not any(t["group"] == group for t in spec["lean"]["targets"]):
        raise ProtocolError(f"Unknown Lean group: {group}")
    if not 1 <= timeout <= 86400:
        raise ProtocolError("timeout must be 1..86400 seconds per build/check command")

    def current(connection):
        row = store._run(connection, run)
        if row["status"] != "active" or row["spec_hash"] != revision or row["spec"] != dumps(spec):
            raise ProtocolError("Run changed or inactive; logs retained but receipt is not accepted")
        return row

    with store.connect() as connection:
        current(connection)
    header = {"schema": SCHEMA, "spec_hash": revision, "group": group, "created": utc(),
              "replay_directory": f".mathprove/replays/{run}-{uuid.uuid4().hex}", "trust_scope": _TRUST}
    receipt = {**header, "spec": spec, "result": "failed", "failure": None,
               "toolchain": {}, "builds": [], "targets": []}
    try:
        _execute(store.root, receipt, timeout)
    except _ERRORS as exc:
        receipt["failure"] = str(exc)

    summary = coverage(spec, receipt)
    selected = summary if group is None else summary["groups"][group]
    if receipt["failure"] is None:
        if selected["checked"] == selected["total"]:
            receipt["result"] = "partial" if group is not None else "checked_local"
        else:
            receipt["failure"] = next((f"{t['declaration']}: {t['reason']}" for t in summary["targets"]
                                       if t["status"] == "failed"), "Incomplete grouped Lean replay")

    data = (dumps(receipt) + "\n").encode("utf-8")
    if len(data) > 4 * 1024 * 1024:  # core.strict_json must be able to read the latest failure.
        receipt = {**header, "result": "failed", "failure": "Grouped Lean replay exceeds 4 MiB"}
        data = (dumps(receipt) + "\n").encode("utf-8")
        summary = coverage(spec, receipt)
    with store.tx() as connection:
        row = current(connection)
        eid = store._evidence(connection, row, "lean_replay", data,
                              {"project": spec["lean"]["project"], "group": group}, "mathprove.runner.v9")
    return {"evidence_id": eid, "result": receipt["result"], "failure": receipt["failure"],
            "replay_directory": header["replay_directory"], "trust_scope": _TRUST, "coverage": summary}


def _in_order(rows, key, expected):
    return (isinstance(rows, list) and all(isinstance(row, dict) for row in rows)
            and [row.get(key) for row in rows] == list(expected))


def _outcomes(spec, receipt):
    if (not isinstance(receipt, dict) or receipt.get("schema") != SCHEMA
            or not isinstance(receipt.get("spec_hash"), str) or not receipt["spec_hash"] or "group" not in receipt
            or receipt.get("result") not in ("checked_local", "partial", "failed")):
        return {}
    targets, group = spec["lean"]["targets"], receipt["group"]
    # Preflight failures have no rows; the size-limit fallback can omit even the spec.
    if (receipt["result"] == "failed" and not receipt.get("targets")
            and receipt.get("spec", spec) == spec and isinstance(receipt.get("failure"), str)):
        return {t["declaration"]: {"reason": receipt["failure"]} for t in targets
                if group is None or t["group"] == group}
    directory, tools = receipt.get("replay_directory"), receipt.get("toolchain")
    if (receipt.get("spec") != spec or not isinstance(directory, str)
            or not re.fullmatch(r"\.mathprove/replays/[\w-]+-[0-9a-f]{32}", directory)
            or not isinstance(tools, dict) or not all(isinstance(tools.get(k), str) and tools[k].strip()
                                                      for k in ("lake", "lean_version", "lake_version"))):
        return {}
    builds, checks = _plan(spec, group, directory, tools["lake"])
    records, rows = receipt.get("builds"), receipt.get("targets")
    # Only selected modules are built, but every declaration has a row, in manifest order.
    if (not _in_order(records, "module", builds)
            or not _in_order(rows, "declaration", (t["declaration"] for t in targets))):
        return {}
    modules = {b["module"]: b for b in records}
    outcomes = {}
    for target, row in zip(targets, rows):
        name, module = target["declaration"], target["module"]
        if name not in checks or any(row.get(k) != v for k, v in target.items()):
            continue
        build = modules[module]
        built, build_log = _command_result(build.get("command"), builds[module])
        checked, target_log = _command_result(row.get("command"), checks[name])
        outcome = outcomes[name] = {"build_log": build_log, "target_log": target_log}
        if row.get("status") == "failed" and isinstance(row.get("reason"), str):
            outcome.update(status="failed", reason=row["reason"])
            continue
        source = Path(spec["lean"]["project"]) / checks[name][0][-1]
        axioms = row.get("axioms")
        if (built and checked and build.get("status") == row.get("status") == "checked"
                and build.get("reason", "missing") is None and row.get("reason", "missing") is None
                and row.get("audit_source") == {"path": source.as_posix()} and row.get("target_type_checked") is True
                and isinstance(axioms, list) and all(isinstance(a, str) and a in runner.ALLOWED_AXIOMS for a in axioms)):
            outcome["status"] = "checked"
    return outcomes


def coverage(spec: dict, receipt: dict) -> dict:
    """Historical coverage of one receipt, without reading files or accumulating prior runs."""
    outcomes = _outcomes(spec, receipt)
    empty = {"total": 0, "checked": 0, "failed": 0, "not_checked": 0}
    result = {**empty, "groups": {}, "targets": []}
    for target in spec["lean"]["targets"]:
        item = {key: target[key] for key in ("group", "module", "declaration")}
        item.update(status="not_checked", reason=None, build_log=None, target_log=None)
        item.update(outcomes.get(target["declaration"], {}))
        result["targets"].append(item)
        for counts in (result, result["groups"].setdefault(target["group"], empty.copy())):
            counts["total"] += 1
            counts[item["status"]] += 1
    return result


def check_receipt(root: Path, spec: dict, revision: str, receipt: dict) -> list[str]:
    """Require one unfiltered replay and recheck the retained wrappers and original reports."""
    if (not isinstance(receipt, dict) or receipt.get("result") != "checked_local"
            or receipt.get("group", "missing") is not None or receipt.get("failure", "missing") is not None
            or receipt.get("spec_hash") != revision or receipt.get("schema") != SCHEMA):
        return ["Need a successful, unfiltered Lean replay of this revision"]
    try:
        if dumps(receipt["spec"]) != dumps(spec):
            return ["Grouped Lean replay belongs to a different goal"]
        targets = spec["lean"]["targets"]
        outcomes = _outcomes(spec, receipt)
        if not outcomes:
            return ["Grouped replay does not match the module and target manifest"]
        errors = [f"Incomplete or failed Lean check: {t['declaration']}" for t in targets
                  if outcomes.get(t["declaration"], {}).get("status") != "checked"]
        if errors:
            return errors
        for build in receipt["builds"]:
            if not safe_path(root, build["command"]["log_path"], exists=True).is_file():
                errors.append(f"Missing build log: {build['module']}")
        for target, row in zip(targets, receipt["targets"]):
            audit = safe_path(root, row["audit_source"]["path"], exists=True)
            log = safe_path(root, row["command"]["log_path"], exists=True)
            if not audit.is_file() or audit.read_text(encoding="utf-8") != runner._audit_code({"lean": target}, audit.stem):
                errors.append(f"Mismatched target audit: {target['declaration']}")
            if not log.is_file() or _axioms(log, audit.stem) != row["axioms"]:
                errors.append(f"Mismatched axiom report: {target['declaration']}")
        return errors
    except (KeyError, TypeError, ValueError, OSError, RuntimeError) as exc:
        return [f"Invalid or unreadable grouped Lean replay: {exc}"]
