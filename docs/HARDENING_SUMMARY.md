# Safe Coding Agent Harness 0.2.0 工程增强总结

> 完成日期：2026-08-05
> 分支：`agent/harness-hardening`
> 结论：计划内工程增强与本地交付验证全部完成，PR #4 Push CI 与 PR CI 均已通过

## 1. 本轮目标与结果

本轮工作把项目从“课程核心机制已经成立”提升到“契约更严格、运行更可观察、持久化有边界、可以构建分发”的 0.2.0 版本。LLM 仍只负责选择下一步动作；Schema 校验、治理、工具副作用、审计、记忆和停机继续由 Harness 的确定性代码控制。

完成内容：

1. 安全 JSONL 审计：`--audit-log` 写入字段白名单化、凭据脱敏的版本化事件，不保存文件正文或原始工具数据。
2. 统一动作 Schema：`action_schema.py` 同时驱动模型提示和解析器校验，拒绝未知顶层字段、未知参数与缺少的必填参数。
3. 无副作用 dry-run：`--dry-run` 保留模型决策和治理判断，但跳过工具、HITL 与记忆写入，并输出 `[DRYRUN]` 事件。
4. Policy v1：策略必须声明 `version: 1`，缺失、未知或规则对象中的额外字段均明确失败。
5. 命令反馈边界：命令使用统一引号分词并保持 `shell=False`；非法引号成为结构化失败；stdout/stderr 各限制为 8000 字符并标记截断。
6. 正式打包：版本单一来源为 `safe_harness.__version__ = "0.2.0"`，提供 `safe-harness` 控制台入口，CI 增加 wheel 构建。
7. 有界持久化：记忆只保留最近 1000 条并原子压缩；审计文件达到 2 MB 前轮转，最多保留两个备份。

## 2. 关键设计关系

```text
Action Schema ──> LLM 系统提示
      │
      └────────> JSON 动作解析与严格参数校验

LLM 动作 ──> Guardrail ──> allow / ask / deny
                              │
                    dry-run ──┴──> 只记录，不执行
                              │
                    normal run ──> ToolDispatcher ──> 有界反馈

运行事件 ──> 实时 Trace
       ├──> 可选、轮转的安全审计 JSONL
       └──> 终止时的有界跨会话记忆（dry-run 除外）
```

统一 Schema 消除了“提示允许一种格式、解析器实际接受另一种格式”的漂移风险。dry-run 位于治理之后、工具之前，因此可以观察真实策略判断，又不会产生工具副作用。

## 3. 验证证据

在 Windows PowerShell、MSYS2 Python 3.14 虚拟环境中完成：

```text
pytest: 44 passed
deterministic mechanism demo: PASS
python compileall: PASS
package version: 0.2.0
wheel build: safe_coding_agent_harness-0.2.0-py3-none-any.whl
fresh temporary venv + wheel install: PASS
installed CLI --version / --help: PASS
```

验证覆盖动作契约、反馈闭环、路径与命令治理、HITL、实时 Trace、审计隐私、dry-run 无副作用、Policy 严格失败、命令截断、持久化上限和打包入口。CI 使用 Linux/Python 3.11，且无需 API Key。

远程交付证据：GitHub PR #4（`agent/harness-hardening -> main`）已创建为草稿；Push CI 运行 `30965337422` 和 PR CI 运行 `30965379870` 均成功。分支可进入人工审阅与合并阶段。

## 4. 使用入口

安装开发环境并验证：

```powershell
python -m venv .venv
.\.venv\bin\python.exe -m pip install -e ".[dev]"
.\.venv\bin\python.exe -m pytest -q
.\.venv\bin\python.exe demos\mechanism_demo.py
```

真实运行、预演与审计：

```powershell
safe-harness "运行测试并修复失败" --workspace . --show-events
safe-harness "检查拟执行动作" --workspace . --show-events --dry-run
safe-harness "运行测试并修复失败" --workspace . --show-events --audit-log
```

真实模型运行需要本地 `.env.local`；确定性测试、机制演示、版本和帮助入口不需要 API Key。

## 5. 明确保留的边界

项目已经足够完整地展示 A 路线 Harness，但并不宣称达到生产级隔离：

- workspace 路径围栏不是容器或操作系统级沙箱；
- 命令规则基于字符串和正则，不能理解全部 shell 语义；
- 审计和记忆尚无多进程并发写锁；
- 记忆检索仍是确定性的关键词重叠，不是语义检索；
- 尚未实现多用户身份、配额、成本限制、模型重试与生产监控。

这些能力会显著扩大部署和安全范围，不属于当前课程项目的最低 Harness 目标。若继续增强，优先级应是系统级执行隔离，其次是并发持久化和可查询审计，而不是继续无边界增加工具数量。

## 6. 交付结论

0.2.0 已形成完整、可解释、可离线复现的执行链：模型提出结构化动作，统一 Schema 校验契约，Guardrail 决定权限，dry-run 或工具层处理副作用，客观结果被有界回灌，Trace/审计/记忆分别服务于观察、追责和后续会话。代码、测试、演示、文档、构建和干净安装证据已经对齐。

正式过程与验收文档已统一整理到 `docs/`，入口为 `DELIVERABLES.md`；仓库根目录只保留 README 作为使用入口。
