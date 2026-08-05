# PLAN：Safe Coding Agent Harness 实施计划

> 最近更新：2026-08-05
> 当前状态：0.2.0 已通过 PR #4 合并到 `main`，合并后 CI 通过，仓库收尾完成。

## 1. 总体目标

自行实现一个可运行、可治理、可观察、可离线测试的 Coding Agent Harness。真实 LLM 只负责选择下一步动作；主循环、动作解析、工具分发、治理、反馈、记忆、配置与停机均由本项目代码实现。

核心验收原则：移除真实 LLM 后，所有核心机制仍能由 `ScriptedMockLLM`、pytest 和确定性演示验证。

## 2. 阶段总览

| 阶段 | 状态 | 主要结果 | 验证证据 |
| --- | --- | --- | --- |
| 1. 规格与核心模型 | 已完成 | SPEC、动作/状态模型、LLM 抽象 | Mock LLM 与动作解析测试 |
| 2. 工具与治理 | 已完成 | 文件、测试、命令工具及三态治理 | 路径、秘密文件、危险命令测试 |
| 3. 主循环与反馈 | 已完成 | 多轮执行、结果回灌、停机 | 测试失败后动作改变并修复 |
| 4. HITL 与机制演示 | 已完成 | 审批状态机、确定性演示 | `mechanism_demo.py: PASS` |
| 5. 配置、真实 LLM 与记忆 | 已完成 | Policy、兼容适配器、跨会话记忆 | 配置/适配器/记忆测试与真实闭环 |
| 6. 可观察性与跨平台增强 | 已完成 | 实时 Trace、`list_files`、命令错误反馈 | 相关测试；总计 `23 passed` |
| 7. Git、CI 与 PR | 已完成 | 无密钥 CI、功能分支、PR #1 | GitHub Actions 与合并提交 `edc258e` |
| 8. 核心过程文档 | 已完成 | Agent 日志、SPEC 过程、反思、计划 | 四份文档与项目状态一致 |
| 9. 冷启动与最终交付 | 已完成 | 干净克隆完成安装、测试、演示、产物检查和 PR 收尾 | Python 3.14.3；`23 passed`；PR #3/main CI 通过 |
| 10. JSONL 审计日志 | 本地完成 | 安全事件白名单、脱敏、追加、路径围栏和失败隔离 | `tests/test_audit.py`；总计 `29 passed` |
| 11. 统一动作 Schema | 本地完成 | 单一动作契约驱动模型提示与解析校验，拒绝多余字段 | Schema/解析器测试；总计 `30 passed` |
| 12. Dry-run 预演 | 本地完成 | 运行模型与治理但跳过全部工具副作用和人工审批 | Harness/Trace/CLI 测试；总计 `32 passed` |
| 13. Policy 严格契约 | 本地完成 | `version: 1`、必填字段及未知字段拒绝 | Policy 测试；总计 `38 passed` |
| 14. 命令反馈边界 | 本地完成 | 引号分词、非法引号反馈、stdout/stderr 各 8000 字符上限 | Tool 测试；总计 `41 passed` |
| 15. 打包与版本 | 本地完成 | 单一版本源、`safe-harness` 入口、CI wheel 构建 | CLI 测试与本地 wheel 构建；总计 `42 passed` |
| 16. 有界持久化 | 本地完成 | 记忆最多 1000 条，审计 2 MB 轮转且保留两个备份 | Memory/Audit 测试；总计 `44 passed` |
| 17. 0.2.0 交付验证 | 本地完成 | 全量测试、机制演示、compileall、wheel 与干净安装 | `HARDENING_SUMMARY.md` |
| 18. 工程增强 PR | 已合并 | PR #4：`agent/harness-hardening -> main` | 合并提交 `5a86c18`；main CI 成功 |
| 19. 交付文档整合 | 本地完成 | 根目录保留 README，其余正式交付文档集中到 `docs/` | `DELIVERABLES.md` 与链接检查 |
| 20. 仓库收尾 | 已完成 | 同步本地 main、记录最终交付状态、清理已合并分支 | 工作区干净；main 与 origin/main 一致 |

## 3. 已完成阶段

### 阶段 1：规格与核心模型

- [x] 在 `SPEC.md` 中定义问题、用户、范围、非目标和验收标准。
- [x] 明确工具、反馈、危险动作、记忆需求和治理重点。
- [x] 定义 `Action`、`ToolResult`、治理决定和运行状态。
- [x] 建立可替换的 LLM 接口和 `ScriptedMockLLM`。
- [x] 实现严格 JSON 动作解析，拒绝未知动作和错误参数。

完成证据：`tests/test_harness.py`、`tests/test_openai_compatible.py`。

### 阶段 2：工具与治理

- [x] 实现 workspace 路径解析和越界拒绝。
- [x] 实现文件读取、受限写入、测试运行和受控命令执行。
- [x] 拒绝 `.env` 类秘密文件和破坏性/联网命令。
- [x] 允许安全动作，将白名单外普通命令转入人工审批。
- [x] 使用 `config/policy.json` 声明轮数、写目录、命令和秘密文件规则。

完成证据：`tests/test_harness.py`、`tests/test_policy.py`。

### 阶段 3：主循环与反馈

- [x] 实现上下文组织、模型调用、动作分发和停机判断。
- [x] 将工具结果和解析错误回灌到后续轮次。
- [x] 以 pytest 退出码、stdout 和 stderr 作为客观反馈。
- [x] 支持完成、拒绝、等待审批和最大轮数停止。

完成证据：Mock LLM 能稳定复现 `run_tests 失败 -> 修复 -> run_tests 通过 -> finish`。

### 阶段 4：HITL 与确定性演示

- [x] 实现 `awaiting_approval -> approved/rejected` 状态转换。
- [x] 批准后恢复执行，拒绝后终止任务。
- [x] 编写 `demos/mechanism_demo.py`。
- [x] 演示失败反馈、危险动作拒绝和 HITL 审批。
- [x] 连续运行两次，防止字节码缓存导致假通过。

完成证据：`tests/test_mechanism_demo.py` 和 `deterministic mechanism demo: PASS`。

### 阶段 5：配置、真实 LLM 与跨会话记忆

- [x] 实现 OpenAI 兼容的单次补全适配器。
- [x] 从本地环境加载 API 地址、模型和凭据，不提交 `.env.local`。
- [x] 使用真实模型完成五轮反馈闭环。
- [x] 将筛选后的会话摘要持久化到 workspace 内 JSONL。
- [x] 实现最多三条相关记忆检索、上下文注入、脱敏和损坏行容错。

完成证据：`tests/test_openai_compatible.py`、`tests/test_memory.py` 和人工真实 LLM 实验记录。

### 阶段 6：实时可观察性与跨平台增强

- [x] 为每次运行生成短 trace ID。
- [x] 实时输出模型动作、治理结果、工具反馈、审批和停机事件。
- [x] 避免 Trace 输出文件正文、原始工具数据和常见凭据。
- [x] 使用 `pathlib` 实现跨平台 `list_files`。
- [x] 将命令不存在、超时和操作系统启动错误转成结构化反馈。

完成证据：`tests/test_live_trace.py`、`tests/test_tools.py`；完整测试为 `23 passed`。

### 阶段 7：Git、CI 与 PR

- [x] 初始化 Git 仓库并建立可运行基线。
- [x] 配置 Linux/Python 3.11 GitHub Actions。
- [x] CI 无需 API Key，不访问真实 LLM。
- [x] 在 `feature/live-harness-trace` 分支开发可观察性和跨平台增强。
- [x] 完成 Push CI、PR CI 和 PR #1 合并。
- [x] 删除已合并功能分支并同步 `main`。

关键提交：

- `f5fb071`：可测试 Harness 与 CI 基线；
- `b3616eb`：实时执行轨迹；
- `0672a95`：跨平台目录工具；
- `edc258e`：PR #1 合并；
- `63d0b09`：记录合并结果。

### 阶段 8：核心过程文档

- [x] `AGENT_LOG.md`：记录开发阶段、设计决策、失败修正和验证证据。
- [x] `SPEC_PROCESS.md`：说明需求来源、收敛过程、SPEC 迭代和后续变更规则。
- [x] `REFLECTION.md`：反思 LLM/Harness 边界、Mock 测试、治理和工程取舍。
- [x] `PLAN.md`：同步实际阶段、证据与剩余任务。
- [x] `PROJECT_STATUS.md`：持续维护当前状态和待办。

## 4. 已完成阶段：冷启动与最终交付

### 目标

证明一位不了解内部开发过程的使用者，可以只依据 README 在全新环境中安装、运行测试并观察 Harness。

### 待办

- [x] 创建全新 Git clone 和全新 Python 虚拟环境，不复用现有 `.venv`。
- [x] 严格按照 README 安装 `.[dev]`。
- [x] 运行全部 pytest，结果为 `23 passed`。
- [x] 运行确定性机制演示，结果为 `PASS`。
- [x] 使用无密钥机制演示观察实时 Trace，并验证安装后的 CLI `--help` 入口。
- [x] 记录环境、命令、输出和本地产物检查。
- [x] 根据冷启动结果修订 README。
- [x] 复查仓库中不存在 API Key、虚拟环境、缓存和本地记忆。
- [x] 通过 PR #3 合并本阶段过程文档，合并提交为 `ba8f60f`。
- [x] 检查合并后 `main` 的 GitHub Actions，运行 `30920932217` 成功。

### 验收条件

```text
全新环境安装成功
pytest 全部通过
机制演示输出 PASS
无密钥机制演示能显示实时 Harness Trace，CLI 帮助入口正常
README 命令与实际环境一致
仓库不包含秘密或本地运行产物
文档 PR 与 main CI 通过
```

## 5. 当前增强：JSONL 审计日志

- [x] 在 SPEC 中先定义审计范围、隐私边界和验收标准。
- [x] 实现 workspace 内 `.safe-harness/audit.jsonl` 追加写入。
- [x] 为每条记录加入版本号、UTC 时间和 trace ID。
- [x] 使用字段白名单，不持久化原始工具 `data`、文件正文或完整 stdout/stderr。
- [x] 复用凭据脱敏，并将文本字段限制为最多 500 字符。
- [x] 支持 `--audit-log` 与 `--show-events` 同时启用。
- [x] 审计路径不能逃逸 workspace，写入失败不能中断主循环。
- [x] 测试同一文件追加多次运行，并用不同 trace ID 区分。
- [ ] 通过功能分支 PR 和远程 CI 合并到 `main`。

## 6. 后续可选增强

这些工作不阻塞当前课程核心交付，实施前应先更新 SPEC：

- [x] 将筛选后的事件写入可审计 JSONL 日志。
- [x] 为工具参数建立统一、可导出的 Schema。
- [x] 改进 shell 引号解析并限制输出长度。
- [x] 增加 CLI `--dry-run`。
- [x] 校验策略文件版本号和未知字段。
- [x] 增加包版本、控制台入口、构建流程和可分发 wheel 验证。
- [x] 为记忆增加原子压缩，为审计日志增加有界轮转。
- [ ] 研究容器或操作系统级沙箱。

## 7. 当前验证基线

截至 2026-08-05：

```text
pytest current: 44 passed
deterministic mechanism demo: PASS
真实 LLM 闭环: completed (5 steps)
PR #1: merged
PR #2: merged (core process documentation)
PR #3: merged (cold-start validation)
main CI after PR #3: success
cold start: Python 3.14.3, 23 passed, demo PASS
audit branch: 29 passed, demo PASS
```

后续实现不得降低该基线；新增行为必须配套确定性测试或可重复演示。
