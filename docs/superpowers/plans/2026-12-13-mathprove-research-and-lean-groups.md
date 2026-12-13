# MathProve Research Strategies & Lean Groups Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让证明方法落到具体引理，允许单组试验，只凭同轮无过滤全量成功回执通过形式验证。

**Architecture:** 以 `docs/superpowers/specs/2026-12-13-mathprove-research-and-lean-groups-design.md` 为约定。入口按需读方法；现有控制器负责结构、当前修订和证据生命周期；分组执行器复用原 runner 的进程、类型、公理检查。不向旧单目标工作流注入分组字段或新门禁。

**Tech Stack:** Python 3.11+ 标准库、SQLite、JSON Schema 2020-12、Lean 4 / Lake、PowerShell、Snow。命令相对 `MathProve-Skill/`，使用 @test-driven-development，小范围验证。

---

## Chunk 1: 按证明目标组织研究与验证

执行顺序按依赖而非下面的文件分工序号：先执行 3 的红灯与输入结构校验，1 的写作可同时开始；2 的执行器测试只模拟外部 Lake，使用已支持分组的控制器建档。随后完成 3 的命令、门禁，在旧预检前分流；用同一门禁用例断言两次局部成功不能合并、全量成功后的局部重跑使验收降级，撤回后也不恢复。1 的示例验收延到 4 集成时。用户已对本任务明确授予 Git 操作权限；仅本地按文件提交，不推送。

### 1. 研究指令与便携分发

- [x] 在 `skill/SKILL.md`、`skill/agent.md`、`skill/assets/v9/roles/common.md` 添加短触发指引，保留直接研究、盲译隔离、本地执行与既有安装元数据。新增 `skill/references/v9/proof-strategies.md`，每法给出触发、动作、失败见证、下个引理。包含辫关系与可逆性拆分、次数界插值、完整可用的策略节点示例和三组来源定位。
- [x] 在 `skill/references/v9/operations.md`、`skill/references/v9/protocol.md`、`README.md` 补全组模式、失败和重跑语义，说明 `verify r --group algebra` 仅试验。`RELEASE-MANIFEST.json` 增补新资源、`skill/runtime_v9/grouped.py` 和两个测试文件路径。保留 CoMath 的现有生成源。
- [x] 读回 Markdown 的 JSON 示例，以 `validate_spec` 或 `validate_plan` 对照。用 `python -B -m unittest discover -s tests_v9 -p test_research_workflow.py -k skill_entries` 确认原入口约定不变。

### 2. 分组执行器（独立文件）

- [x] 新增 `tests_v9/test_groups.py`，只用 `helpers.WorkspaceCase` 的临时工程及 mock。先跑 `python -B -m unittest discover -s tests_v9 -p test_groups.py`，确认缺失分组执行器而失败。覆盖一次构建两声明、局部失败、整次成功、命令或目标缺失、公理异常与失败预检；不在此运行真实 Lean。
- [x] 新增 `skill/runtime_v9/grouped.py`，提供 `verify_grouped(store, run, spec, revision, *, group, timeout)`、`check_receipt(root, spec, revision, receipt) -> list[str]`、`coverage(spec, receipt) -> dict`。由控制器传入已经校验的 spec 和 `spec_hash` 修订 ID，`group=None` 表示全量。分组文件可导入 `core` 与 `runner`；反向调用用局部导入。拒绝不存在的组。按 `dict.fromkeys(t['module'] for t in selected)` 排序去重；`[lake, 'build', '+' + module]` 每模块一次，`_audit_code({'lean': target}, name)`、`[lake, 'env', 'lean', audit.name]` 每条各一次。每次独立名称、日志。失败保留已完成项，继续独立模块。只在全部成功且未选组时返回 `checked_local`，选组全通过为 `partial`，其余为 `failed`。
- [x] 生成单份 `mathprove.lean-group-replay.v9` 回执，含 `spec`、`spec_hash`、`group`、`result`、工具链、按模块构建记录和按原顺序的目标记录。复用 `Store._evidence` 的 `lean_replay` 和 `mathprove.runner.v9`。预检异常或超 4 MiB 时也登记简短失败回执。提交前事务检查修订、spec、active 完全一致。`check_receipt` 对照当前完整清单、构建和审阅命令、类型、公理、日志、状态逐项检查，不信任计数。`coverage` 不读文件，返回 `{total,checked,failed,not_checked,groups,targets}`，`groups` 为组名到同四项计数，`targets` 列出组名、模块、声明、状态与失败原因；缺失记录不计成功。`verify_grouped` 返回现有结果字段加 `coverage`。重跑同文件期望 PASS。

### 3. 控制器、结构和命令接入

- [x] 新增 `tests_v9/test_group_workflow.py`，基于 `helpers.WorkspaceCase` 检查策略漏引、混合格式/重复声明/旧格式、当前门禁与撤回；先跑 `python -B -m unittest discover -s tests_v9 -p test_group_workflow.py`，确认旧控制器不满足新契约。
- [x] `skill/runtime_v9/core.py` 提取单目标共用校验，分组 `targets` 非空、同项目、声明唯一、组名合法。`proof_strategy` 可选，严格依照规格 §3 检查对应键与直接依赖。同步 `skill/assets/v9/schemas/spec.schema.json`、`skill/assets/v9/schemas/plan.schema.json` 的结构约束，跨节点和跨声明规则由 Python 检查。
- [x] `skill/runtime_v9/runner.py::verify` 与 `skill/runtime_v9/cli.py` 增加可选 `group`，旧单目标不得带组。`core.py` 分组模式先按当前 run 和修订查询 `lean_replay ORDER BY rowid DESC LIMIT 1`，再判断撤回、producer 与可读性；`status` 返回最近历史 `coverage` 及证据 ID，`gate` 调用 `check_receipt`，不跨回执累计。旧模式保留 `verify_current_receipt`。盲译仅给形式字段。重跑本文件期望 PASS。

### 4. 集成、核验和交付

- [x] 审阅上述三个单元的差异与验收条件。`python -m compileall -q skill/runtime_v9`，运行 `python -B -m unittest discover -s tests_v9 -p test_runner.py -k mock_pipeline_binds_target`。对照清单与新增路径，`git diff --check`。仅修复与规格相关的失败。
- [x] 用本机 Lean 4.36.0 对文档中的两项目标 `Demo.target` 和 `Nat.add_zero` 实测。`verify r --group algebra` 返回 1/2 `partial`，不能通过完整回执校验；`verify r` 返回 2/2 `checked_local`，同模块只构建一次，两个公理列表均为空。此项只验证工作流，未重放 OpenAI 研究库。
- [x] 分范围本地提交通过检查的路径，不推送。将 `skill/` 下实际变更与原基线和用户已授权的 Snow 有效目录比较，仅更新未发生外部冲突的文件。原文件先备份到技能扫描根之外，检查字节一致、CLI 帮助与技能 ID/状态。同步失败保留备份并报告，绝不整目录覆盖。
