# Safe Coding Agent Harness：项目进度与待办

> 更新日期：2026-08-14
> 当前阶段：0.3.0 工程收尾完成；WebUI、中文场景、Windows 安全凭据、hosted wheel、PR #8 与 merged-main Tests/Pages 均已验证

## 文档维护约定

后续每完成一项项目任务，必须在同一轮工作中同步更新本文件，包括：

- 更新顶部日期和当前阶段（如有变化）。
- 更新对应模块的完成状态与说明。
- 勾选已完成的待办项。
- 记录新增或变化后的测试结果与演示证据。
- 补充新发现的限制、风险和下一优先任务。

代码、测试或交付物已完成但本文件尚未更新时，该任务不视为完整收尾。

## 1. 项目目标

构建一个自行实现的 Coding Agent Harness。LLM 只负责选择下一步动作；主循环、动作解析、工具分发、治理护栏、反馈闭环、配置与停机判断均由本项目代码实现，并能在移除真实 LLM 后通过 Mock LLM 确定性验证。

当前重点贡献为治理机制：workspace 路径围栏、危险命令拒绝、声明式权限策略和人工审批状态机。

## 2. 当前总体状态

| 维度 | 状态 | 说明 |
| --- | --- | --- |
| 决策封装 | 已完成 | 已实现多轮主循环、上下文组织、动作执行、反馈回灌和停机判断 |
| 结构化动作 | 已完成 | 已实现严格 JSON 解析以及 list/read/write/test/command/finish 动作校验 |
| 工具系统 | 已完成 | 支持跨平台列目录、读写文件、运行 pytest 和受控命令；启动错误与超时返回结构化反馈 |
| 治理护栏 | 已完成 | 支持路径围栏、秘密文件拒绝、危险命令拒绝、非白名单命令审批 |
| 反馈闭环 | 已完成 | pytest 退出码、stdout、stderr 会作为客观结果进入后续轮次 |
| 声明式配置 | 已完成 | Policy v1 严格控制轮数、可写目录、命令规则和秘密文件名，并拒绝未知或缺失字段 |
| Mock LLM | 已完成 | `ScriptedMockLLM` 可离线驱动 Harness |
| 真实 LLM | 已完成 | 已实现 OpenAI 兼容适配器，并以 `deepseek-v4-pro` 完成真实闭环验证 |
| CLI | 已完成 | 支持任务、workspace、策略、审批、Trace、审计、`--dry-run` 和 `--version` |
| 实时可观察性 | 已完成 | 每次运行实时显示 trace ID、记忆、LLM 动作、治理、工具反馈、HITL 和停机 |
| JSONL 审计 | 已完成 | 显式启用后追加版本化、脱敏、字段白名单化事件，并进行 2 MB/两个备份轮转 |
| 会话内记忆 | 已完成 | 最近事件保存在 `RunState.history` 并按需注入下一轮上下文 |
| 跨会话记忆 | 已完成 | JSONL 持久化、限量检索、上下文注入、脱敏、损坏容错和最近 1000 条原子压缩 |
| 可重复机制演示 | 已完成 | 每次创建临时错误项目，固定演示失败反馈、动作改变、修复通过、危险动作拒绝和 HITL 审批 |
| CI | 已完成 | 无密钥 GitHub Actions 工作流已在 GitHub 托管 runner 上首次运行成功 |
| Git/PR 历史 | 已完成 | PR #1（Trace/跨平台工具）、PR #2（过程文档）、PR #3（冷启动）均通过 CI 并合并 |
| 0.2.0 过程文档 | 已完成 | 旧阶段的 `AGENT_LOG.md`、`SPEC_PROCESS.md`、`REFLECTION.md` 与 `PLAN.md` 已形成基线；新合规阶段需继续追加或重构 |
| 0.2.0 安装冷启动 | 已完成 | 全新 clone 与 Python 3.14.3 虚拟环境中完成安装、23 项测试、机制演示和本地产物检查；这不等于课程要求的不同类型 Agent 规格冷启动 |
| Superpowers 新阶段 | 已完成（含披露的偏离） | WebUI brainstorming/plan/TDD/review/branch finishing 已留证；不同类型 Agent 冷启动保持 unsatisfied/waived |
| WebUI | 已实现、合并并部署 | 原生 HTML/CSS/JS 双模式界面已消费批准设计；最终技术复审关闭 Important findings；PR #5 已合并，Pages 公网 Demo 可访问 |
| WebUI 实施计划 | Task 1–11 与 whole-branch review 已完成 | 11 个 Task、120+ 个细步骤、最终 path fix、PR/merged-main CI 与 Pages 部署均已有证据；当前仅做交付后中文化增量 |
| WebUI Task 2：协作式取消 | 已完成 | Harness 在 LLM 决策前的步骤边界检查取消回调，支持清除待审批动作的显式取消；不会中止正在执行的 LLM 调用或进程 |
| WebUI Task 3：安全事件投影 | 已完成 | 浏览器只接收白名单化、脱敏、有界且 JSON 可序列化的事件；审批投影不会泄露 write content |
| WebUI Task 4：确定性演示场景 | 已完成 | 五个真实 Mock/Harness 场景可重复生成 canonical JSON；独立复审批准，完整测试 127 passed |
| WebUI Task 5：会话状态机 | 已完成 | 单活动会话、一次性审批、协作取消与后台 worker 生命周期通过两轮独立修复审查；完整测试 150 passed |
| WebUI Task 7：回环 HTTP API | 已完成 | loopback/token/Host/Origin/JSON/framing/deadline/静态服务边界通过三轮独立安全修复审查；完整测试 241 passed |
| WebUI Task 8：原生双模式前端 | 已完成并批准 | 人工裁定的双栏与确定焦点保持；LOCAL 取消投递失败由权威 session view 恢复 approval/cancel retry，并由 non-skippable Chrome gate 覆盖 ownership、代次隔离和单调终态；第二轮复审批准，控制端完整测试 251 passed |
| WebUI Task 9：打包与交付配置 | 已完成并远程验证 | GitHub Tests/Pages 在合并提交 `3917232d` 上通过并发布；GitLab `unit-test` 配置存在但 hosted run 仍待执行 |
| WebUI Task 10：本地端到端闭环 | 已完成并批准 | stdout/stderr 扫描器移除 URL query/fragment 或 wrapper 后的 clear drive/rooted/UNC；既有 ANSI/direct/multiple/CRLF/secret/8000/command/I2 行为保持；第三次 scoped re-review 批准，控制端完整 pytest 284 passed；嵌套 URL 保真度与 payload-string 断言作为 Minor deferred |
| WebUI Task 11：本地文档与交付准备 | 已完成并批准（local scoped review） | `b2dba39`；fixes `4479f8f`、`d7b0b9c`、`a3b3aa5`；7-doc audit `0/17 -> 17/17`，binding pytest `284 passed in 92.00s`，demo/3.11.7 compileall/catalog PASS，clean wheel smoke PASS；whole-branch/remote pending |
| Open Design | 已完成并批准 | 0.17.0 已校验安装并生成原生 HTML/设计系统/截图；三轮 critique、正确性修订、响应式证据和人工批准已记录 |
| 不同类型 Agent 冷启动 | 已豁免/未满足 | Claude Code 2.1.92 因未登录未读取规格或产生 diff；用户于 2026-08-07 决定跳过，仅解除实现阻塞 |
| 安全凭据管理 | 已完成（Windows） | Windows Credential Manager 后端、隐藏 set、非回显 status、覆盖更新/clear 与真实临时 target smoke 已通过；Linux/macOS 安全后端未实现 |
| Wheel 分发 | 已完成并 hosted 验证 | branch artifact 已完成全新 Python 3.11 冷安装；merged-main Tests run `31790351072` 也上传未过期 artifact |
| 课程 CI 补充 | GitHub 已验证；GitLab 待托管验证 | merged-main Tests run `31790351072` 与 Pages run `31790351112` 已成功；`.gitlab-ci.yml` 的 `unit-test` 尚无 hosted 通过记录 |

## 3. 已完成的主要实现

### 3.1 Harness 内核

- `src/safe_harness/agent.py`
  - 创建与维护 `RunState`。
  - 调用 LLM 获取下一步动作。
  - 将解析错误记录为反馈，而不是直接崩溃。
  - 支持最大轮数、完成、拒绝、等待审批和协作式取消等状态。
  - 支持人工批准后恢复原有运行状态。
- `src/safe_harness/models.py`
  - 定义动作类型、运行状态、工具结果和运行状态模型。
- `src/safe_harness/llm.py`
  - 定义可替换的 LLM 抽象。
  - 提供确定性的 `ScriptedMockLLM`。

### 3.2 动作解析与真实模型

- `src/safe_harness/action_parser.py`
  - 只接受一个 JSON 对象。
  - 校验 `kind`、`arguments` 和动作专属参数。
  - 拒绝未知动作、自然语言输出和缺失参数。
- `src/safe_harness/openai_compatible.py`
  - 从本地环境加载 API 地址、模型名和凭据。
  - 调用 OpenAI 兼容的 `/v1/chat/completions` 接口。
  - 将模型返回内容交给确定性动作解析器。
  - 错误信息不会包含 API Key。

### 3.3 工具、治理与配置

- `src/safe_harness/tools.py`
  - 实现跨平台目录枚举、文件读取、受限写入、测试运行和命令执行。
  - `list_files` 使用 `pathlib` 返回最多 200 个结构化条目，目录优先排序，并隐藏策略中的秘密文件。
  - 命令不存在、超时或操作系统启动错误会返回失败 `ToolResult`，不会让 Harness 崩溃。
  - 运行测试时使用启动 Harness 的虚拟环境 Python。
- `src/safe_harness/governance.py`
  - 所有文件动作先检查 workspace 边界。
  - 秘密文件和危险命令返回 `deny`。
  - 白名单外的普通命令返回 `ask`。
- `src/safe_harness/policy.py`
  - 读取并验证声明式策略。
  - 拒绝无效 JSON、危险目录配置和无效正则表达式。
- `config/policy.json`
  - 配置最大轮数、可写目录、命令白名单、秘密文件和拒绝规则。

### 3.4 CLI 与演示

- `src/safe_harness/cli.py`
  - 可指定任务、workspace、策略文件和最大轮数。
  - 可显示经过缩减的安全事件摘要。
  - 对需要审批的动作进行人工确认。
- `demos/mechanism_demo.py`
  - 每次在全新的临时目录中生成相同错误代码和测试。
  - 使用 Mock LLM 固定执行 `run_tests -> read_file -> write_file -> run_tests -> finish`。
  - 断言首次测试失败、失败反馈进入下一轮、动作发生改变、第二次测试通过。
  - 确定性演示危险动作被拒绝且受保护文件仍存在。
  - 确定性演示非白名单命令等待审批及批准后执行。
  - 全部验证无需 API Key 和网络。
- `demo_workspace/`
  - 已用于真实 LLM 的反馈闭环实验。
  - 真实 LLM 曾在五轮内完成：测试失败、读取代码、修改代码、测试通过、结束。

### 3.5 跨会话记忆

- `src/safe_harness/memory.py`
  - 将筛选后的运行摘要追加到 workspace 内的 `.safe-harness/memory.jsonl`。
  - 只持久化任务、终止状态、动作/结果摘要和有限治理决定。
  - 不持久化文件正文、stdout、stderr 或工具结果的原始 `data`。
  - 对常见 API Key、token、password、secret、Bearer 和 `sk-...` 凭据进行脱敏。
  - 使用确定性关键词重叠检索最多三条相关记忆，优先选择相关度高且较新的记录。
  - 最多加载最近 1000 条记录，跳过损坏、版本不符或字段不合法的 JSONL 行。
- `src/safe_harness/agent.py`
  - 新会话开始时检索相关记忆并以 `relevant_memories` 注入 LLM 上下文。
  - 运行进入完成、拒绝或最大轮数状态时保存一次摘要，避免重复写入。
- `src/safe_harness/cli.py`
  - 默认启用 workspace 本地记忆。
  - 支持 `--no-memory` 对单次运行禁用读取和保存。
- `.safe-harness/` 已加入 `.gitignore`，不会作为项目源码提交。

### 3.6 实时 Harness Trace

- 每次运行生成独立的短 trace ID，所有事件使用同一 ID 关联。
- `AgentHarness` 支持事件 observer，在动作实际发生时实时发出事件，而不是结束后回放。
- 当前事件包括：运行开始、记忆加载、LLM 决策、治理决定、工具反馈、解析错误、HITL 批准/拒绝、记忆保存和停机。
- `decision` 事件显示动作类型及安全目标，但写文件内容不会进入事件。
- 命令目标中的常见 API Key、token、password、secret、Bearer 和 `sk-...` 会先脱敏。
- `src/safe_harness/trace.py` 将事件渲染为 `[TRACE]`、`[MEMORY]`、`[STEP]`、`[GUARD]`、`[FEEDBACK]`、`[HITL]` 和 `[STOP]` 标签。
- 真实 CLI 使用 `--show-events` 开启实时显示；离线 `demos/mechanism_demo.py` 默认显示完整 trace。
- observer 自身异常不会中断 Harness，而会记录为 `observer_error`。

### 3.7 JSONL 审计日志

- `src/safe_harness/audit.py` 将安全事件追加到 `.safe-harness/audit.jsonl`。
- 每行包含版本号、UTC 时间、trace ID、事件类型和有限事件字段。
- 只允许步骤、动作、治理决定、状态、摘要、退出码和错误类型等白名单字段。
- 文件正文、原始工具 `data`、完整 stdout/stderr 不会写入。
- 常见凭据会脱敏，文本字段最长 500 字符。
- 多次运行追加到同一文件，并使用不同 trace ID 区分。
- 路径被限制在 workspace 内；写入失败成为 `observer_error`，不改变任务终止状态。
- CLI 使用 `--audit-log` 显式启用，并可与 `--show-events` 同时使用。

## 4. 当前验证证据

### 4.1 自动化测试

运行命令：

```powershell
.\.venv\bin\python.exe -m pytest -q
```

2026-08-05 的复验结果：

```text
44 passed
```

测试覆盖：

- 危险删除命令不会执行。
- 测试失败会进入下一轮模型上下文。
- 非白名单命令必须先审批。
- `.env`、`.env.local` 和 workspace 外路径被拒绝。
- 达到最大轮数后确定性停止。
- 合法 JSON 可转换成 `Action`。
- 非 JSON、未知动作和错误参数被拒绝。
- 解析错误成为运行反馈，而不是导致 Harness 崩溃。
- OpenAI 兼容地址和配置可离线验证。
- `policy.json` 中的白名单和拒绝规则确实驱动治理行为。
- 不安全的可写目录配置会被拒绝。
- 完整机制演示连续运行两次均产生相同关键结果。
- 新 `MemoryStore` 实例可以重新加载旧会话摘要。
- 无关记忆不会注入，相关结果最多返回三条。
- API Key、Bearer 凭据和工具原始数据不会写入记忆文件。
- 损坏 JSONL 行会被跳过，不影响其他有效记忆。
- Agent 会把相关记忆注入 Mock LLM 上下文，并在终止时保存本次摘要。
- observer 按真实执行顺序收到决策、治理、反馈和停机事件，且事件共享同一 trace ID。
- 写文件内容和凭据不会出现在决策 trace 中。
- Trace 渲染器不会输出文件正文或工具原始 `data`。
- `list_files` 在 Windows/Linux 无关的 Python 路径 API 上返回结构化目录结果，并隐藏 `.env.local`。
- 不存在目录和非目录路径会产生可解释的失败结果。
- 已批准但不存在的命令会成为下一轮反馈，而不是抛出 `FileNotFoundError`。
- 命令超时会转换为包含 `error_type=timeout` 的结构化结果。
- 审计 JSONL 每行均可解析并带版本号、UTC 时间与 trace ID。
- 审计日志会脱敏凭据，并排除文件正文、原始工具数据和完整 stdout/stderr。
- 多次运行会追加到同一文件并使用不同 trace ID。
- 审计路径不能逃逸 workspace，写入失败不会中断 Harness。

### 4.2 机制演示

运行命令：

```powershell
.\.venv\bin\python.exe demos\mechanism_demo.py
```

当前结果：

```text
feedback loop: failed -> passed
feedback final status: completed (5 steps)
dangerous action: denied destructive command
protected file survived: yes
before approval: awaiting_approval
after approval: command passed
deterministic mechanism demo: PASS
```

已连续执行两次并得到相同结果。首次连续验证曾发现错误代码与修复代码长度相同、快速改写时可能触发 Python 旧字节码缓存；现已让修复后的源文件长度明确变化，并由自动化测试连续运行两次防止回归。

### 4.3 真实 LLM 验证

已人工执行真实模型 CLI，观察到以下事件序列：

```text
run_tests -> failed
read_file -> succeeded
write_file -> succeeded
run_tests -> passed
finish -> completed
```

该实验验证了真实适配器可以驱动反馈闭环，但它依赖外部 API，不替代 Mock LLM 的离线确定性测试。

### 4.4 Git 与 CI

- 已初始化本地 Git 仓库，默认分支为 `main`。
- 已创建基线提交 `f5fb071`：`chore: establish tested harness baseline with CI`。
- `.env.local`、`.venv/`、`.safe-harness/`、缓存和 `*.egg-info/` 均已确认不会进入提交。
- 提交候选文件经过文件名级凭据扫描，未发现明文 Key 模式。
- `.github/workflows/tests.yml` 使用官方 `actions/checkout@v6` 与 `actions/setup-python@v6`。
- CI 使用 Python 3.11，安装 `.[dev]` 后运行全部 pytest 和确定性机制演示。
- CI 不加载 `.env.local`，不需要 API Key，不调用真实 LLM 或付费接口。
- `main` 首次远端 CI 的基线结果为 `16 passed`，确定性机制演示为 `PASS`。
- `feature/live-harness-trace` 分支结果为 `23 passed`，可视化确定性机制演示为 `PASS`，分支 Push CI 与 PR CI 均已执行。
- 已连接远端仓库 `https://github.com/Mikasa-79/safe-coding-agent-harness` 并推送 `main`。
- 首次远端工作流 `Tests #1` 针对提交 `7381b84` 运行成功，总耗时约 19 秒。
- 首次成功页面位于仓库的 GitHub Actions 运行记录中，可作为 CI 证据。
- PR #1 将 `feature/live-harness-trace` 合并到 `main`，合并提交为 `edc258e`。
- 本地 `main` 已快进同步到 `edc258e`；合并后复验结果为 `23 passed`，确定性机制演示为 `PASS`。
- PR #2 将 `docs/core-process-docs` 合并到 `main`，合并提交为 `227a7a0`，两次 `Tests` 检查均成功。
- 冷启动副本和本次收尾分支均基于 `227a7a0`。
- PR #3 将 `agent/cold-start-validation` 合并到 `main`，合并提交为 `ba8f60f`，远程功能分支已删除。
- PR #3 的两次检查均成功；合并后的 `main` 工作流运行 `30920932217` 也成功。

### 4.5 冷启动验证

- 2026-08-04 从 GitHub `main` 的 `227a7a0` 创建独立副本，没有复用开发目录。
- 使用 Windows PowerShell、MSYS2 Python 3.14.3 和全新 `.venv`。
- 严格按照 README 安装 `.[dev]`，项目 editable location 指向冷启动副本。
- 离线测试结果为 `23 passed in 3.26s`。
- 确定性机制演示输出 `PASS`，并显示完整安全实时 Trace。
- `python -m safe_harness.cli --help` 正常显示全部 CLI 参数。
- 验证后 Git 工作区干净；`.venv`、缓存和 egg-info 均被忽略。
- 副本不存在 `.env.local` 和 `.safe-harness`，验证无需 API Key。
- 完整证据见 `COLD_START_VALIDATION.md`。

## 5. 当前已知不足

1. 当前记忆检索只使用关键词重叠，不理解语义；文件已限制为最近 1000 条，但尚无长期归档。
2. JSONL 审计需要显式启用，已具备 2 MB 有界轮转，但尚无并发写锁或按 trace ID 查询的 CLI。
3. 冷启动已在 MSYS2 Python 3.14.3 上通过，但尚未人工覆盖标准 Windows Python；Linux/Python 3.11 由 CI 覆盖。
4. 课程通用要求现以未跟踪文件 `通用要求.md` 提供，尚未决定是否归档进仓库 `docs`；不得擅自提交或丢弃。
5. 当前 `.env.local` 是明文文件，不满足课程要求的操作系统安全凭据存储、隐藏录入、状态、更新与清除流程。
6. 0.3.0 wheel 已能构建和隔离 no-index 安装，但尚未发布到正式包索引；README 已披露 `.env.local` 是明文开发来源，操作系统安全凭据存储仍未实现。
7. GitHub Tests wheel gate 与 Pages workflow 已有 hosted 成功记录；`.gitlab-ci.yml` 的 `unit-test` 仍无 GitLab hosted 通过记录。
8. WebUI 已部署到 `https://mikasa-79.github.io/safe-coding-agent-harness/` 并验证 HTTP 200/HTTPS；不同类型 Agent 冷启动经用户豁免但仍未满足课程过程要求。
9. Task 6 direct coverage Minor：policy/settings 恰好一次加载、invalid-step no-load、scripted double-close 与 simultaneous multi-handle isolation 待 whole-branch review 分级。
10. Task 7 M1/M2/M3：唯一 token meta placeholder、HEAD 保留 GET `Content-Length`、支持的 `Content-Type` 参数严格解析待 whole-branch review 分级。
11. Task 8 M1/M2/N2/N3：真正 ES module scope、catalog load/validation 页内 Retry、成功恢复后清除陈旧 connection-error card、外部终态关闭审批 dialog/恢复焦点待 whole-branch review 分级。
12. Task 9 M1/M2：workflow wheel shell gate 使用 substring match、一次性 `Browser.close` exit-13 波动待 whole-branch review 分级；M3 README 当前版本已在 Task 11 从 0.2.0 修正为 0.3.0。
13. Task 10 两项 Minor：缺少 distinctive repair source payload string 的直接浏览器排除断言；nested safe URL query/fragment 可能被部分误删，属于输出保真度限制而非路径泄露。
14. 最终 REFLECTION 必须由学生本人撰写；Task 11 未修改其正文。

## 6. 待完成任务与优先级

### P0：Superpowers 合规与 WebUI 实施门禁

- [x] 使用 superpowers:brainstorming 逐节澄清并批准双模式 WebUI 设计。
- [x] 明确历史回溯映射与当前真实流程的边界，拒绝伪造早期 Superpowers 证据。
- [x] 将批准设计写入 `docs/superpowers/specs/2026-08-05-webui-design.md` 并重构总 `SPEC.md`。
- [x] 用户审阅并批准书面设计与总 SPEC。
- [x] 调用 superpowers:writing-plans 生成细粒度、含失败测试与依赖的实施计划。
- [x] 用户选择 Subagent-Driven 执行模式；已开始建立 `.worktrees/` 隔离工作区并启用任务级双阶段评审。
- [x] 安装并真实使用 Open Design，保存 DESIGN.md、原型、提示、迭代、人工修改与 1280/768/390 响应式证据，并于 2026-08-06 获用户明确批准。
- [ ] 使用不同类型陌生 Agent，仅凭 SPEC + PLAN 冷启动 1–2 个任务并据此修订。（2026-08-07 用户明确豁免；保持未勾选，不作为完成证据。）
- [x] 使用独立 worktree、bounded subagent、TDD 和两阶段评审实现 WebUI。（Task 1–11、whole-branch review 与 branch finishing 已完成。）
- [x] 发布 GitHub Pages，提供无需 Key 的公开 DEMO URL。

### P0：课程通用强制缺口

- [x] 单独设计并实现 Windows Credential Manager 安全凭据存储、隐藏录入、状态、覆盖更新和清除。
- [x] 完成最终分支 hosted Tests，使命名 wheel artifact 可下载并按 README 冷启动。（run `31789808709` artifact 验证通过。）
- [ ] 增加 `.gitlab-ci.yml`，包含名为 `unit-test` 的 job，并保留通过记录。（配置已增加；尚无 GitLab hosted 通过记录。）
- [ ] 由学生本人完成 1500–2500 字 `REFLECTION.md`，AI 辅助范围须如实标注。

### P0：最终机制成立所必需

- [x] 实现可重复的确定性反馈闭环演示。
  - 每次在全新临时目录中写入相同的错误代码和测试。
  - 使用 Mock LLM 固定执行 `run_tests -> read_file -> write_file -> run_tests -> finish`。
  - 断言首次测试失败、第二次测试通过、最终状态为 `completed`。
- [x] 扩展 `demos/mechanism_demo.py`，使其覆盖失败反馈与动作改变、危险动作拦截、HITL 审批三类行为。
- [x] 增加跨会话记忆最低实现。
  - 建议采用 workspace 内 JSONL 文件。
  - 保存经过筛选的任务摘要、治理决定和关键结果。
  - 禁止保存 API Key、`.env` 内容和完整秘密数据。
  - 用 Mock LLM 测试写入、检索和上下文注入。

### P1：工程交付所必需

- [x] 初始化 Git 仓库并创建可运行的基线提交；后续任务继续保持清晰的分阶段历史。
- [x] 创建 GitHub Actions CI，在 Linux/Python 3.11 上安装项目、运行 `pytest` 和确定性演示。
- [x] 编写 `AGENT_LOG.md`，记录设计决策、真实闭环证据、失败与修正过程。
- [x] 编写 `SPEC_PROCESS.md`，说明 SPEC 如何形成和迭代。
- [x] 编写早期 `REFLECTION.md` 草稿，反思 LLM 与 Harness 的职责边界、Mock 测试和治理取舍；最终版仍须由学生本人按通用要求重写。
- [x] 更新 `PLAN.md`，为每个阶段标注完成状态，并与当前实现保持一致。
- [x] 将 SPEC、计划、日志、过程和反思文档集中到 `docs/`，并建立 `DELIVERABLES.md` 统一索引。

### P2：质量与易用性增强

- [x] 为运行事件提供实时安全输出和统一 trace ID。
- [x] 将筛选后的运行事件写入可审计的 JSONL 日志。
- [x] 给工具参数增加统一 Schema，由同一来源生成模型提示并执行严格参数校验。
- [x] 将命令不存在、超时和操作系统启动错误转换为结构化工具反馈。
- [x] 为命令执行增加平台无关的引号参数解析和 stdout/stderr 长度限制。
- [x] 增加 CLI 的 `--dry-run`，只显示治理决定而不执行工具。
- [x] 增加对策略文件版本号、缺失字段和未知字段的校验。
- [x] 增加单一包版本源、`safe-harness` 入口和可分发 wheel 构建验证。
- [x] 为记忆增加最近 1000 条原子压缩，为审计日志增加 2 MB/两个备份轮转。
- [x] 完成冷启动验证并根据观察修订 README。

## 7. 当前交付判断

0.2.0 Harness 工程基线、远程验收和合并已经完成：

```text
44 项离线测试和确定性机制演示在远程 CI 中通过
safe-coding-agent-harness 0.2.0 wheel 构建成功
统一 Schema、dry-run、严格 Policy、命令边界和有界持久化保持通过
审计文件不包含凭据、文件正文或原始工具 data
```

历史证据、Task 1–11 approvals、最终技术复审、PR #5/#6 合并以及 merged-main Tests/Pages 成功证明 Harness/WebUI 已形成并部署 0.3.0 基线。Windows 安全凭据和 CI wheel artifact 已完成本地补强；只有在最终分支 hosted Tests 生成可下载 artifact 并合并后，才可描述为本次工程收尾完成。GitLab hosted `unit-test`、被豁免的不同类型 Agent 冷启动和学生本人最终反思继续按事实披露，不能描述为通过。

## 9. WebUI Task 2 验证（2026-08-07）

- 新增步骤边界、待审批、running、终态拒绝和一次性持久化等八项离线取消测试；
- `tests/test_web_cancellation.py tests/test_harness.py tests/test_memory.py`：22 passed；
- 审查补测后的完整 `pytest`：52 passed（在既有 44 项基线之上新增 8 项）；
- 下一优先项：Task 3，安全 Web 事件投影。

## 10. WebUI Task 3 验证（2026-08-07）

- 新增事件投影与一次性审批投影离线测试；
- 审查修复后 `tests/test_web_events.py`：34 passed；`tests/test_tools.py`：6 passed；`tests/test_harness.py`：9 passed；
- 完整 `pytest`：86 passed；
- round 2 审查修复后 `tests/test_web_events.py`：45 passed；`tests/test_tools.py`：6 passed；`tests/test_harness.py`：9 passed；
- 完整 `pytest`：97 passed；
- round 3 审查修复后 `tests/test_web_events.py`：65 passed；`tests/test_tools.py`：6 passed；`tests/test_harness.py`：9 passed；
- 完整 `pytest`：117 passed；
- 下一优先项：Task 4，五个真实 Mock 场景与确定性 JSON。

## 11. WebUI Task 4 验证（2026-08-07）

- 新增五个固定 ID 的真实 `ScriptedMockLLM`/Harness 公网演示场景，全部使用全新临时 fixture workspace；
- 测试覆盖测试失败后修复通过、DENY 后无工具结果、ASK 后独立批准/拒绝、跨会话记忆加载、MAX_STEPS 终态、重复生成、秘密/路径/流输出排除和提交文件相等；
- `tests/test_web_scenarios.py tests/test_mechanism_demo.py`：9 passed；
- 完整 `pytest`：125 passed；`demos/mechanism_demo.py`：`deterministic mechanism demo: PASS`；
- 下一优先项：Task 5，单活动会话、审批和后台执行。

### Task 4 review round 1（2026-08-08）

- 直接 runtime 测试覆盖 fresh/distinct workspace 与真实组件身份、repair 精确动作链和完成态、DENY 前后零工具分发、独立审批分支、fixture-local completed seed memory 与 MAX_STEPS；
- 逐字节测试覆盖 canonical sorted JSON、UTF-8、LF/no-CR、恰好一个末尾换行，并通过临时输出真实调用生成器；
- Task 4 再生成是 `.[dev]` 开发流程，并要求 `PATH` 中存在场景规定的 `python` 命令；公网/运行时读取提交 JSON，不承诺 zero-dependency base install 可执行生成器；
- package-data 声明和 installed-wheel resource 验证由 Task 9 负责，本轮没有修改 `pyproject.toml` 或包元数据；
- review round 1 后场景与机制测试 11 passed，完整 `pytest` 127 passed，机制演示与 compileall 均为 `PASS`；Task 5 仍为下一项。
- 独立 scoped re-review 判定 I3/I4 均已解决、I1/I2 按用户选择的 A 方案完成范围裁决，新增 Critical/Important 均为 0；
- 控制端重新运行完整 `pytest`：127 passed；生成文件与提交 JSON 逐字节相等，SHA-256 均为 `738AC6D1C84AE7F6C63EC7ACB2CBAC2911532EDF7A4F45B99BFD7E83C6120B22`，且无 CR、恰好一个末尾 LF；机制演示、compileall 与任务范围 `git diff --check` 均通过。

## 12. WebUI Task 5 验证（2026-08-08）

- 新增 `RuntimeHandle`/`RuntimeFactory` 边界，以及用 `RLock`、`Event` 和 daemon worker 实现的内存 `SessionManager`；
- 单活动会话检查与记录插入保持原子性；running/awaiting_approval 均视为活动态，终态历史严格保留最近 20 条；
- 一次性 `approval_id` 在调用 Harness 前失效；正确批准仅执行一次工具并后台续跑，拒绝直接进入终态；
- running 取消设置协作式事件，awaiting_approval 通过 Harness 立即取消；worker 异常只投影异常类与固定安全消息，不发布异常文本或 traceback；
- runtime 仅在终态关闭；等待审批时保持开放，cursor 事件连续编号且返回深拷贝；
- `tests/test_web_sessions.py`：13 passed；完整 `pytest`：140 passed；
- 未实现 Task 6+，未修改设计工件、`REFLECTION.md`、凭据、`pyproject.toml` 或 Task 9 package-data 责任；下一优先项为 Task 6 runtime factory。

### Task 5 review round 1（2026-08-08）

- I1：审批 ID 仍在锁内一次性消费，但 Harness/tool 在锁外运行；内部 `approval_in_progress` 保持排他过渡，期间 `get` 可读取，`cancel` 可设置协作事件，续跑在下一 Harness 边界进入 cancelled 而不发起第二次 LLM 决策；
- I2：初始 worker constructor/start 纳入可回滚创建事务，失败时移除记录并 close 一次；续跑 worker 使用 readiness gate，constructor/start 失败均映射安全 failed、清除不可 join worker 并 close 一次；
- I3：拒绝与待审批取消在 terminal close 后重新读取 `SessionView`，close 失败时公共返回值、`get` 和 cursor error 统一为 failed；
- 确定性 RED：I1 两项均因并发调用在 0.2 秒内未返回失败；I2 校正注入层后为 3 failed/1 working control，另以 mutation 证明 start 进行中若无 readiness 则 `wait` 会提前 join 并失败；I3 deny/cancel 均以返回快照和存储状态不一致失败；
- GREEN/回归：`tests/test_web_sessions.py`：22 passed；完整 `pytest`：149 passed；无 Task 6+、`pyproject.toml`、设计工件、`REFLECTION.md` 或凭据变更。

### Task 5 review round 2（2026-08-08）

- I1/I3 保持已解决；本轮仅修复 I2 残留：续跑 `start()` 失败曾先打开 readiness、后发布 failed，使并发 waiter 可返回 `worker=None/status=running`；
- 确定性 Event 探针与 RED 均在 `_fail_record` 前阻塞，不使用 sleep：实际观察 `wait_status_before_failure=running`、`worker=None`，测试以期望 failed、实际 running 失败；
- 修复将失败事务顺序调整为：锁内清除 unstarted worker 并捕获 gate，完成 safe failed 投影与 exactly-once terminal close，最后打开该 gate；worker/gate 身份循环保持不变；
- GREEN/回归：I2 相关 7 nodes passed；`tests/test_web_sessions.py`：23 passed；完整 `pytest`：150 passed；无 Task 6+ 或 package/config 范围变化。
- 第二次 scoped re-review 判定 I2 为 `ADDRESSED`，I1/I3 无回退，新增 Critical/Important 均为 0，Task 5 获得批准；
- 控制端重新运行完整 `pytest`：150 passed；`compileall -q src tests demos` 与 `git diff --check d2e5fbd..8f6fc72` 均通过，tracked worktree 干净；下一项为 Task 6。

## 13. WebUI Task 6 验证（2026-08-08）

- `LocalRuntimeFactory` 在构造时解析并固定真实启动 workspace；真实 runtime 的 Guardrail、ToolDispatcher、MemoryStore 与 AuditLogWriter 均绑定该 workspace，`close()` 不删除用户 workspace；
- scripted runtime 仅委托 `create_demo_runtime` 创建独立临时 fixture，不接收或复用启动 workspace；公开标签固定为 `temporary demo`，handle 存续期间 fixture 存在，`close()` 后清理；
- `safe_config()` 仅返回 workspace basename、LLM 配置布尔值及 1–50 步数边界，不返回凭据、模型端点或绝对路径；`real_llm_configured()` 委托该安全结果；
- 真实 runtime 每次创建只加载一次 policy/settings，不发送网络请求；session observer 与审计各收到事件副本，单个 observer 失败继续由 AgentHarness 隔离；
- `max_steps` 的 0 和 51 均以精确消息拒绝；focused runtime/session 测试 32 passed，完整 `pytest` 159 passed；
- 未实现 Task 7+，未修改 `pyproject.toml`、package-data、设计工件、`REFLECTION.md` 或凭据；下一优先项为 Task 7。

### Task 6 review round 1（2026-08-08）

- 修复 Important I1：所有依赖测试 env file 的 settings 路径显式清理 `OPENAI_API_KEY`、`OPENAI_BASE_URL` 与 `LLM_MODEL` 进程覆盖，credentialed process 不再改变测试结论；
- 审查污染命令先稳定复现两项 False/True 差异，修复后两节点 2 passed，污染环境下整个 runtime 测试 9 passed；
- production 语义无变更；M1/M2 作为 Minor 留在最终审查清单，本轮不扩大范围。
- scoped re-review 判定 I1 为 `ADDRESSED`，污染环境下 runtime 测试 9 passed，production diff 为空，新增 Critical/Important 为 0；
- 控制端复验：污染环境 9 passed、完整 pytest 159 passed、Python 3.11 compileall 与 `git diff --check db2f371..12e65f9` 均通过，工作树干净；M1/M2 继续作为 deferred Minor 交最终整分支审查。

## 14. WebUI Task 7 验证（2026-08-08）

- 仅回环 HTTP 服务固定绑定 `127.0.0.1`；CLI 提供 `--workspace`、`--policy`、`--env-file`、`--port`，不允许配置 host，启动输出仅含本地 URL 与 workspace basename；
- 每个 `WebApplication` 在内存生成独立能力令牌；除 health 外所有 API 都只从 `X-Safe-Harness-Token` 请求头认证，并使用恒定时间比较；URL、日志、配置响应、错误响应与静态源文件均不保存或回显令牌；
- 严格拒绝非 loopback Host、跨源 Origin、OPTIONS/PUT/PATCH/DELETE/TRACE、错误 route method、非 JSON media type、超过 65536 bytes、非法/重复/未知 JSON 字段和非法事件 cursor；
- create/get/events/audit/approval/cancel 是唯一会话端点；`SessionNotFound`/`SessionConflict` 分别映射固定 404/409，未知异常只映射固定 500，不返回异常文本、认证头或 raw `RunState`；
- 静态白名单只有四个共享 package-source 文件；HTML token 仅注入响应副本并带 CSP、nosniff、no-referrer、no-store，其他资产为 no-cache；路径穿越及非白名单文件返回 404；
- TDD focused 测试 51 passed；完整 `pytest` 210 passed；没有实现 Task 8、Task 9、凭据存储、设计变更或 `REFLECTION.md`；下一优先项为 Task 8。

### Task 7 review round 1（2026-08-08）

- I1：HTTP adapter 在转换字典前检查 singleton cardinality，要求恰好一个 Host，Origin/token 至多一个；重复的合法末值不再覆盖前值；
- I2：拒绝 Transfer-Encoding、duplicate/missing-for-POST/malformed/negative Content-Length；只接受 ASCII decimal，以字符串比较实施 65536 cap，exact read 且 short EOF 固定 400；socket 从 header 解析前即设置 5 秒有界 timeout；
- I3：任意语法有效但不支持的 method 经通用 `do_*` fallback 进入应用门禁，PROPFIND/CONNECT 与既有动词统一返回 405 JSON；
- I4：method/target/header/body 显式类型校验，target/JSON/schema 解析由外层安全边界收口；`http://[`、非字符串 header、mode list、5000 位 JSON/Content-Length 整数均不再 abort handler；
- I5：误跟踪的本地 `.superpowers/.../task-7-report.md` 已从 Git index 删除，本地 ignored 协调报告仍保留，review 工件也不进入产品提交；
- review focused 为 75 passed，完整 pytest 为 234 passed；M1/M2/M3 按审查登记继续 deferred，本轮未实现。

### Task 7 review round 2（2026-08-08）

- I2：请求行、headers 与 declared body 共用从 handler 进入时计算的单调绝对读取 deadline；逐片发送不再重置总预算，读取完成后 deadline 取消，不把 application dispatch 计入读取预算；
- I3：只接受大小写精确的 `GET`、`POST`、`HEAD`；小写标准动词经既有通用 fallback 返回固定 405 JSON，uppercase HEAD 保持 200 且不写 wire body；
- I4：精确 40,010-byte、20,000 层 JSON 的 `RecursionError` 被解析边界收口为固定 400 `invalid_request`，direct 与 socket 路径均不 abort、不回显；
- I1/I5 无回退，M1/M2/M3 继续 deferred；focused 80 passed，完整 pytest 239 passed，deadline 参数节点连续三轮均通过。

### Task 7 review round 3（2026-08-08）

- I2-R1：单一 lock/state 使读取完成与 deadline expiry 原子二选一；read-complete 赢时 timer callback 永不 shutdown，expiry 赢时 handler 不 dispatch；timer 在 dispatch 前 cancel+join，不把应用执行计入读取预算；
- I2-R2：仅当同步状态为本 handler 的 `expired` 时抑制 deadline shutdown 引发的 Windows `OSError`，header/body drip 不再输出 traceback 或绝对路径；dispatch 后无关 `OSError` 仍保留标准诊断；
- 竞态与 Windows deadline 三节点连续五轮通过；focused 82 passed，完整 pytest 241 passed；I1/I3/I4/I5 保持 addressed，M1/M2/M3 继续 deferred。
- 第三次 scoped security re-review 判定 I2-R1/I2-R2 均为 `ADDRESSED`，I1/I3/I4/I5 无回退，新增 Critical/Important 为 0，Task 7 获得批准；
- 控制端重新运行完整 pytest：241 passed；Python 3.11 compileall、`git diff --check decbc59..b13d2ec` 和 tracked `.superpowers` 空检查均通过，工作树干净；M1/M2/M3 继续交最终整分支审查。

## 15. WebUI Task 8 验证（2026-08-08）

- 新增无构建 `index.html`、`styles.css` 与 `app.js`；初始提交遵循 Task 8 brief 的三栏语言，但独立审查确认它与批准 Open Design 冲突。2026-08-08 人工裁定 Option A：批准设计的约 292px task/approval 组合侧栏 + 弹性时间线双栏具有权威并覆盖 brief；fix round 1 已按该裁定重排，820px 及以下按 timeline/task/approval 堆叠，390px 事件改为时间/序号在上、卡片在下；
- 精确采用批准的 OKLCH、字体、间距、圆角、focus-ring 与 reduced-motion token；ALLOW/ASK/DENY 同时使用文字、符号/形状、边框和颜色，disabled 主操作立即退回中性 surface，不短暂保留可执行绿色；
- DEMO 只读取 canonical `scenarios.json`，验证 version 1 与五个固定 ID，以单一内存 cursor 支持播放/暂停/单步/重启/速度及人工审批分支，不调用 session API、工具或 LLM；
- LOCAL 只使用相对 API 与响应注入的 top-level lexical token（不进入 `window`、不持久化；真正 ES module scope 为 deferred M1），请求头固定为 `X-Safe-Harness-Token`；real/scripted 请求体、500ms `after` 游标轮询、终态停止、一次性 approval_id、取消等待和版本化 audit 导出均由真实 loopback 浏览器测试覆盖；
- HTML/CSS/JS 三个初始 brief 契约和 disabled transition 均保留原 RED/GREEN 记录；fix round 1 新增四个 tracked real-Chrome gates，在原提交上分别观察到布局、确认后焦点、乱序生命周期和 transport 假终态 RED 后 GREEN；浏览器运行时缺失现在明确失败而非 skip；
- LOCAL 以 session generation、AbortController、single in-flight poll 和每个 await 后 identity check 隔离旧响应；approval/cancel/restart/terminal 会使旧请求失效，取消同时禁用审批，terminal 只能由 server session view 建立且保持单调。503、invalid JSON 和 network error 进入非权威连接错误视图，保留 server status 并通过“重试连接”恢复同一会话；
- fix round 2 的真实 Chrome gate 在 round 1 提交上先得到 N1 RED：取消 POST 投递前 `TypeError` 后，权威同 session `awaiting_approval` 已恢复但 `cancelling` 仍锁住审批与再次取消；cancel-specific recovery marker 现在只由当前代有效非终态 session view 释放，并实测 approval POST、cancel retry、单 active cancel、action interlock 与 terminal 后零新增请求；
- Chrome 151/CDP 实测 1280 为 `292px 908px` 双栏/事件 `78px 786px`，768 为 `736px` 单栏/事件 `78px 614px`，390 为 `358px` 单栏/`336px` 事件卡；另由 tracked gate 精确覆盖 899/821/820/769 边界且全部无横向 overflow；批准/拒绝后焦点均转移到可见 `status-output`；资产 10 passed、资产+Task 7 API 59 passed、完整 pytest 251 passed；
- 第二轮 scoped re-review 以真实 Chrome 复验失败取消恢复、重试互斥、正常非终态取消锁、旧代次隔离与 terminal silence，判定 N1 已解决、无新 Critical/Important，Visual/Quality/Task 8 均 APPROVED；N2/N3/M1/M2 继续作为 deferred Minor；
- 控制端重新运行完整 pytest：251 passed in 59.80s；Python 3.11 compileall、两个 Node syntax check、`git diff --check 9fce6fa..ebe9588`、跟踪范围与三档截图目视均通过。`index.html` 只提交一个 well-formed 空 `safe-harness-token` meta；未修改 Task 9 packaging、设计源、`REFLECTION.md` 或凭据；下一项为 Task 9。

## 16. WebUI Task 9 验证（2026-08-08）

- 将包版本更新为 `0.3.0`，保留 `safe-harness` 并新增 `safe-harness-web`；显式将 `web_assets/*.html`、`*.css`、`*.js`、`*.json` 纳入 wheel；
- 新增的交付测试实际构建并打开 wheel，检查四个精确资产路径、版本和两个 entry point；随后 `--no-index --target` 隔离安装，并从该 target 读取资源，解决 Task 4 延后的 package-data / installed-artifact finding；
- packaging RED：source version 为 `0.2.0`；实际 wheel RED：产物名为 `safe_coding_agent_harness-0.2.0-py3-none-any.whl`；最小 metadata 实现后 source/resource/CLI/wheel/install 三项 GREEN；
- CI RED 依次为缺少 `.gitlab-ci.yml`、GitLab-only 后缺少 Pages、现有 Tests workflow 缺 wheel listing；修正断言顺序并完成 mutation proof 后，最终 `tests/test_delivery_config.py` 为 `5 passed in 7.91s`；
- GitLab job 名固定为 `unit-test` 并只运行安装、离线 pytest 与确定性机制演示；Pages 在同样验证及 canonical catalog diff 后只上传共享 asset root；Tests workflow 在 wheel build 后列出并逐项查验四个资产；配置不引用项目 secret；
- clean wheel：`safe_coding_agent_harness-0.3.0-py3-none-any.whl`，51,213 bytes，SHA-256 `C739221055C5FCFA431A41ACC133E6D13E6BBD3AEB74A4EF8C640CCF7E3DD81E`；四项资产均位于 `safe_harness/web_assets/`；
- Python 3.11 `-S`、no-index target smoke 证明导入来自隔离安装目录，版本/四项资源/CLI help 全部通过；catalog 重生成无 diff且 SHA-256 保持 `738AC6D1C84AE7F6C63EC7ACB2CBAC2911532EDF7A4F45B99BFD7E83C6120B22`；机制演示 `PASS`；
- 最终精确树完整 pytest 为 `256 passed in 80.85s`，Python 3.11 compileall 通过。pre-edit 基线曾出现一次 Task 8 Node 在 `Browser.close` 的 exit 13 / unsettled top-level await（250 passed、1 failed），focused 重跑立即通过且两次最终全套均未复现；没有为隐藏该波动而修改 Task 8；
- 本节只记录实现者本地证据。Task 9 仍等待独立规格/质量评审；GitLab hosted `unit-test`、Pages deployment 和公网 URL 均无通过证据，不得描述为已发布。

### Task 9 review fix round 1（2026-08-08）

- 初始独立评审只保留一个 blocking Important I1：GitLab `python:3.11-slim` 不含 non-skippable browser pytest 所需的 Node/Chromium，导致 pytest 在 demo 前失败；review 同时记录的 M1 wheel substring grep、M2 `Browser.close` 波动、M3 README 版本均维持 deferred，fix round 未修改；
- strict RED：新增 provisioning/order contract 后，原配置稳定以 `GitLab unit-test must provision Node and Chromium before full pytest` 失败（`1 failed in 0.11s`）；
- GREEN：job 名与 image 不变；pytest 前 apt 安装 `nodejs chromium gosu` 并删除 `/var/lib/apt/lists/*`。当前 `_chrome_path()` 已查找 `chromium`，`_require_browser_runtime()` 已查找 `node`；
- sandbox 边界：Task 8 Chromium launch 不含 `--no-sandbox` 且本轮禁止修改；root 完成 apt/pip 后，job 创建 non-root HOME、将 checkout 交给 `nobody`，通过 `gosu nobody` 先运行完整 pytest、再运行 deterministic demo，未 skip/xfail 任何 browser gate；
- focused provisioning 节点 `1 passed in 0.02s`；完整交付契约 `6 passed in 7.88s`；完整 pytest `257 passed in 67.71s`；机制演示 `PASS`；Python 3.11 compileall 通过；
- 本机 `docker` 命令不存在，因此没有容器或 hosted GitLab 成功证据；这里只依据精确配置、Debian command path 与已有 runtime discovery 合同验证。Task 9 继续等待 scoped re-review，不进入 Task 10。

### Task 9 review fix round 2（2026-08-08）

- 第一轮 scoped re-review 接受既有 runtime、non-root、HOME/ownership 与顺序修复，但指出 Debian 的 Chromium sandbox 是独立推荐包；`--no-install-recommends` 会排除它，因此 I1 仍为 blocking Important；
- strict RED：先将现有 provisioning contract 扩展为显式要求 `chromium-sandbox`，原 `4f06134` 只因该包缺失而失败（`1 failed in 0.11s`）；
- 最小 GREEN：apt install 集合改为 `nodejs chromium chromium-sandbox gosu`；保留 `--no-install-recommends` 和 `gosu nobody`，没有加入 `--no-sandbox`、没有修改 Task 8；focused 节点 `1 passed in 0.01s`，完整交付文件 `6 passed in 7.25s`；
- 完整 pytest `257 passed in 65.39s`，机制演示 `PASS`，Python 3.11 compileall 通过；M1/M2/M3 未修改；
- 本机仍无 Docker，未执行 `python:3.11-slim` container 或 hosted GitLab job，不能声称远端成功。Task 9 fix round 2 等待 scoped re-review，不进入 Task 10。

### Task 9 独立批准与控制端收尾（2026-08-08）

- 第二轮 scoped re-review 判定 I1 ADDRESSED：显式 `chromium-sandbox` 在 `--no-install-recommends` 下仍会安装，删除该包的 mutation 被 contract 精确捕获；Node/Chromium discovery、non-root `gosu`、HOME/checkout ownership、pytest→demo 顺序及正常 sandbox 均无回退；无新 Critical/Important，Task 9 APPROVED；
- 控制端重新运行完整 pytest：`257 passed in 67.97s`；确定性机制演示 `PASS`；Python 3.11 compileall、canonical scenario 重生成 diff、`git diff --check 498ad12..e21687a`、跟踪范围及临时产物检查均通过；
- Task 9 M1（wheel shell 子串匹配）、M2（一次性 Browser.close exit-13 波动）与 M3（README 当前版本）继续交最终 whole-branch/Task 11 审查；本地未安装 Docker，GitLab hosted job、Pages deployment 与公网 URL 仍无远端成功证据。下一项为 Task 10。

## 17. WebUI Task 10 本地端到端集成验证（2026-08-08）

- 初始新增 `tests/test_web_integration.py` 五项集成覆盖：真实 `WebApplication`、`SessionManager` 与 `LocalRuntimeFactory` 从实际 index HTML 提取注入 token，经鉴权 POST/游标轮询完成 `test-repair`；外层临时 workspace sentinel 保持原值，但初始绝对路径断言只检查该无关外层路径，未捕获 pytest stdout 中真实 isolated runtime `rootdir`；
- 修复闭环、批准、拒绝、活动工具步骤取消和 throwing LLM 安全失败五个边界在未修改 production 的 baseline 上首次行为运行均直接通过，因此如实记为 characterization/integration coverage，没有伪造 RED，也没有为制造失败而改动 adapter；
- 两个审批测试各自使用全新的 app/manager/runtime：决定前均无 `tool_result`；批准后恰好一个 `run_command` 结果并 completed，拒绝后得到 `approval_rejected`/denied 且始终无工具结果；
- 受控 fake runtime 只替换运行时依赖与工具时序，仍运行真实 Harness：活动工具期间经鉴权 API 请求取消，释放步骤后得到单一 cancelled 事件；throwing LLM 得到 failed 与单一固定、有界 ERROR 投影。初始 `close_calls` 断言紧跟 API terminal view，未 join worker，因而不能证明 exactly-once close 已完成；
- 初始条件轮询使用 5 秒单调 deadline、10ms 检查间隔与 terminal 后 cursor drain，但没有将 API terminal publication 与 worker/close completion 区分。初始 focused integration 为 5 passed，完整 pytest 为 262 passed；该证据随后被独立审查发现两项 Important 缺口；
- 从不存在的干净 `dist/` 构建 51,213-byte 0.3.0 wheel（SHA-256 `0E525D37E4E6163255236008E1366CB907D9AFED37BC111AC544263A02326C97`）。全新 Python 3.11 OS-temp venv 以 no-index/no-deps 安装，`safe-harness --version` 为 0.3.0、Web CLI help 成功、安装资源 `index.html` 为 True；临时目录先解析/检查后删除并确认不存在；
- Task 10 初始实现未修改 production；独立审查发现 runtime-path 泄露后 fix round 1 对中央 Web 投影作最小 production 修复。当前等待 scoped re-review；设计源、`REFLECTION.md`、凭据、远端配置与 Task 11 仍未修改或声明完成。

## 18. WebUI Task 10 独立审查修复 round 1（2026-08-08）

- 初审判定 Task 10 NOT APPROVED：I1 为真实 `test-repair` 的两次 pytest stdout 均投影 `rootdir: C:\...\safe-harness-test-repair-*`，泄露 isolated runtime 绝对路径；I2 为 `_poll_terminal` 在 terminal 状态发布后、worker close 前即可返回，使 cancel/failure 的 `close_calls` 断言未同步；payload distinctive-string 断言作为 Minor 明确 deferred，本轮未实现；
- I1 integration RED：在真实鉴权 repair 流中提取 stdout/stderr 的 `rootdir:`，用 `PurePosixPath`/`PureWindowsPath` 分类而不依赖用户名；baseline 两个值均为随机 runtime 绝对路径，节点 `1 failed`。projection RED：Windows/POSIX/UNC 的 stdout/stderr 四例全部保留路径，`4 failed`；
- I1 最小 GREEN：仅在 `WebEventProjector` 工具输出分支逐行查找既有绝对路径边界，保留安全前缀、相对路径行及换行，只将命中位置至行尾替换为 `[REDACTED]`；stdout/stderr 共用中央函数，其他字符串字段不变。额外 bounded RED 证明替换可把 8000 字符扩为 8009，最终再施加 `MAX_WEB_TEXT_CHARS` 后恢复确定性上限；
- I2 deterministic RED：fake runtime 的 close 在 Event barrier 阻塞；terminal API poll 返回时 `SessionManager.wait` 尚未调用，节点以 `wait_called=False` 失败。GREEN 让 terminal poll 与 awaiting-approval poll 在同一单调 deadline 内调用 manager `wait`/join，核对 settled status，并确认该 session 命名 worker 不存活；cancel/failure 在 exactly-once close 断言旁再次核对 no-worker；未修改 production lifecycle ordering；
- 验证：关键七节点 7 passed；`tests/test_web_events.py tests/test_web_sessions.py tests/test_web_integration.py` 为 99 passed；focused integration 为 6 passed；最终精确树完整 pytest 为 `268 passed in 70.09s`。随后 scoped re-review 判定 I2 ADDRESSED；I1 因 ANSI、反引号和 `#` 前缀仍可绕过而保持 Important OPEN，并记录 HTTPS 被误投影为 `https:[REDACTED]` 的 fix-induced Minor。

## 19. WebUI Task 10 独立审查修复 round 2（2026-08-08）

- round 1 scoped re-review：I2 cleanup 同步已接受且本轮不改；I1 仍开放，因为 `\x1b[31m/home/...`、反引号包裹 `/home/...`、`#/home/...` 与 ANSI+UNC 会原样投影。新增紧耦合 Minor 为安全 URL `downloaded https://example.com/packages/tool.whl` 被误删成 `https:[REDACTED]`；
- RED：四个 reviewer probe 全部泄露、HTTPS 保留断言失败，安全 ANSI/相对路径 working control 通过；混合多路径、CRLF、秘密和 URL 合同也失败，合计 `6 failed, 1 passed`。根因是 round 1 的 `_safe_output` 复用了 command token boundary，ANSI 的可见边界和任意输出标点未建模，同时把 URL scheme 后的 `//` 当成绝对路径；
- GREEN：stdout/stderr 改用专用 display-stream scanner；ANSI CSI 原样保留并作为格式边界，HTTP(S) token 原样保留，POSIX、drive、rooted 与 UNC 路径在行/显式 wrapper 边界内替换为 `[REDACTED]`。安全前后文、反引号/`#`/ANSI reset、相对路径、CRLF 与秘密脱敏均保留，替换后仍最终强制 `MAX_WEB_TEXT_CHARS=8000`；command-target scanner 未修改；
- mutation/adversarial 证据：临时移除 ANSI 边界时为 `1 failed, 4 passed`；临时移除 URL exemption 时为 `2 failed, 1 passed`；临时移除反引号终止符时为 `2 failed, 4 passed`。三处均恢复，随后 reviewer/adversarial/command/I2 cleanup gate 为 `42 passed`；
- 验证：`tests/test_web_events.py tests/test_web_sessions.py tests/test_web_integration.py` 为 `107 passed in 3.23s`；integration 为 `6 passed in 1.10s`；最终精确树 pytest 为 `276 passed in 90.23s`；deterministic mechanism demo PASS、Python 3.11 compileall 通过、canonical catalog 重生成 diff 为空。Task 10 fix round 2 本地实现完成，等待第二次 scoped re-review；原 distinctive write-payload Minor 继续 deferred，Task 11 与远端动作未执行。

## 20. WebUI Task 10 独立审查修复 round 3（2026-08-09）

- round 2 scoped re-review 判定 I2 无回退、普通 URL over-redaction Minor 已解决，但 I1 仍 Important OPEN：HTTP(S) whole-token exemption 使 query/fragment 或 backtick wrapper 后的 drive/rooted-Windows/UNC 原样到达浏览器；
- genuine RED/GREEN：临时恢复 base URL exemption 后四个精确 bypass 与 combined multi-parameter/wrapper case 为 `5 failed`，三个 ordinary remote URL controls 为 `3 passed`；恢复最小 fix 后 `8 passed`；
- 最小修复：explicit output wrapper 结束 URL exemption；URL token 内只扫描 clear drive/rooted-Windows/UNC，并在 `&/#/?` 或 closing wrapper 分段替换。普通非嵌套 HTTP(S) path/query/fragment、相对路径、direct POSIX、ANSI/backtick/`#`、multiple span/CRLF、secret-first、8000 cap 与 command scanner 保持；I2 production lifecycle 未改；
- focused/relevant：`tests/test_web_events.py` 为 `86 passed`，真实 repair/I2 cleanup 为 `2 passed in 0.92s`，projection/session/integration 为 `115 passed in 2.38s`；deterministic mechanism demo PASS、Python 3.11 compileall 与 canonical catalog regenerate/no-diff 通过；
- 完整 sandbox pytest 在 `58.90s` 内结束为 `276 passed, 8 failed`：一项 isolated wheel build 因 sandbox 禁止依赖下载失败，七项 Chromium gate 在 `Runtime.enable` 前 exit 13；repo-local TEMP 单节点仍复现 exit 13。未跳过/弱化门禁，未声称 full GREEN；除该 full-pytest 内嵌 contract 外未另行运行 standalone wheel build。Task 10 待第三次 scoped re-review及允许浏览器启动、具备离线 build dependencies 的环境补跑；原 payload-string Minor 继续 deferred，`REFLECTION.md`、Task 11 与远端状态未改。

## 21. WebUI Task 10 独立批准与控制端收尾（2026-08-09）

- 第三次 scoped re-review 判定 URL exemption I1 ADDRESSED、cleanup I2 无回归；四个原 bypass、多参数/wrapper、ANSI/CRLF/truncation 与 ordinary remote URL 均通过独立探针，无新 Critical/Important，Task 10 APPROVED；
- 新增 Minor 为嵌套 safe URL 值可能被误识别为 drive path 而部分删除，属于显示保真度而非安全泄露；与原 distinctive write-payload assertion Minor 一并 deferred 到 Task 11/整分支审查；
- 控制端在具备正常 wheel isolation 与 Chromium 能力的环境运行完整 pytest：`284 passed in 84.84s`；机制演示 `PASS`；Python 3.11.7 compileall、canonical catalog regenerate/no-diff、Task 10 range diff 与跟踪产物卫生均通过；
- Task 10 已完成并批准，下一项为 Task 11。尚未推送或执行 GitLab hosted job、Pages deployment、公网 URL 验证，不声明远端成功。

## 22. WebUI Task 11 本地文档与交付准备（2026-08-10）

- 基线为 `09d3777c2a47e05280621f17aa6ee11c4aa4dbc0`，分支为 `feature/webui`，开始时工作树干净；
- 范围只包含 README 与六份 Task 11 docs；production、CI、tests 和 `docs/REFLECTION.md` 没有修改；
- 文档 pre-audit 得到 `0 passed, 17 failed`：九项 README WebUI/交付章节、0.3.0 当前版本、expected/pending URL、逐 Task commit matrix、cold-start exact prompt/空结果、Task 1–11 evidence index、WebUI deliverable index 与 Task 11 状态尚未齐备；这是真实 contract audit failure，不是伪造 production TDD RED；
- README 现给出 MSYS2 `.\.venv\bin\python.exe`/`.\.venv\bin\safe-harness-web.exe` 与标准 Windows `.\.venv\Scripts\python.exe`/`.\.venv\Scripts\safe-harness-web.exe` 两套精确路径；当前 package 版本改正为 0.3.0；
- Claude Code 2.1.92 exact prompt 与实际空证据已逐字段记录：未登录、未读规格、questions/interpretations/diff/commit 均未产生，用户 waiver 只解除阻塞，结论仍是 unsatisfied/waived—not passed；
- 预期 Pages URL 为 `https://mikasa-79.github.io/safe-coding-agent-harness/`，保持 expected/pending；本任务没有 push、PR、merge、hosted CI、GitLab、Pages deploy 或 URL 访问；
- after-audit 为 `17 passed, 0 failed`；`git diff --check` 通过，changed-file list 精确为七份允许文档，`docs/REFLECTION.md` diff 为空；tracked `.env`/`.env.local`/`.venv`/`.safe-harness`/`dist` 均为 none；
- scoped credential scan 现为 3 个 intentional test-fixture matches，均在 `tests/test_web_events.py`；为避免扫描自指，文档不重复 token-shaped fixture literal，未识别真实凭据；
- Task 11 实施提交为 `b2dba39`。binding controller run：完整 pytest `284 passed in 92.00s`、机制演示 PASS、Python 3.11.7 compileall PASS、canonical catalog regenerate/no-diff PASS；
- 干净 wheel smoke：临时 `safe_coding_agent_harness-0.3.0-py3-none-any.whl` 为 51,965 bytes，SHA-256 `FDB3F30F02C884AED76BEBB387AB4DE824DC8287A3B41889B4CBFC8E20CFE841`；安装版本 0.3.0，Web CLI help exit 0，installed `index.html` asset true，cleanup true。第一个 piped-help 尝试受 broken-pipe 行为影响而不计数，随后的 clean rerun 通过；该临时 wheel 已清理，不是当前 `dist/` 文件；
- 2026-08-11 未变更 `b2dba39` 的 supplementary check：完整 pytest `284 passed in 80.18s`，机制演示 PASS；不替代 binding 92.00s run；
- Task 11 scoped re-review 已 APPROVED：三个 Important 全部 ADDRESSED、无新 Critical/Important；`4479f8f`、`d7b0b9c`、`a3b3aa5` 完成 evidence reconciliation。未改历史 plan 示例的 bare token-shaped fake literal 不匹配 Task 11 exact credential regex、且位于七份文档 fix-diff 外；精确 regex 返回 3 个 intentional test fixtures。whole-branch review、branch finishing、PR/merge、hosted CI/GitLab/Pages/public URL 与学生最终 REFLECTION 仍 pending。

本地基线证据与剩余生产级边界见 `HARDENING_SUMMARY.md`，现有交付文件索引见 `DELIVERABLES.md`；这些文档后续还需随新阶段同步更新。

历史远程证据：PR #4 已于 2026-08-05 合并，合并提交为 `5a86c18`；当时合并后的 `main` CI 运行 `30969781974` 成功。这些历史记录不证明当前 `feature/webui` 的 WebUI workflow、GitLab job 或 Pages deployment 成功；当前分支保留本地未推送提交，所有新远端项目继续 pending。

## 8. 安全提醒

- `.env` 和 `.env.local` 已在 `.gitignore` 中，绝不能提交。
- API Key 不应出现在聊天、截图、日志、测试数据或代码中。
- 若 Key 曾以明文泄露，应立即在服务端撤销并重新生成。
- 真实 LLM 验证用于证明可用性；核心机制验收应继续以 Mock LLM 和确定性测试为准。

## 23. Whole-branch stage 1 acceptance evidence reconciliation（2026-08-11）

- stage 1 review 的三项 Important 已修复。一个被忽略的同版本 `dist` wheel 在删除前为 51,213 bytes、SHA-256 `0E525D37E4E6163255236008E1366CB907D9AFED37BC111AC544263A02326C97`，且早于 reviewed security fixes；验证其 resolved path 位于此 worktree 的 `dist/` 后，仅删除该文件并确认 `Test-Path` 为 false。
- Task 11 的 51,965-byte、SHA-256 `FDB3F30F02C884AED76BEBB387AB4DE824DC8287A3B41889B4CBFC8E20CFE841` wheel 仅为已清理的临时 clean-smoke 历史证据。当前不交付 `dist/` artifact；安装必须从 reviewed HEAD 构建，正式包发布仍 pending。
- `SPEC.md` 的历史 requirements 保留不改，文末 amendment 记录 0.3.0 local WebUI 和本地 GitLab/task evidence 已完成；细粒度 approved plan 的未勾选 boxes 现明确是历史 requirements/expected steps，不是 live execution state。stage 2/final review、branch finishing、remote CI/Pages/public URL、OS-backed credential store、formal package publication、waived-unsatisfied cold start 与学生 `REFLECTION.md` 继续 pending。

## 2026-08-11 final technical fix status

- Both stage-2 Important findings are locally implemented in `5609f0a` with strict RED/GREEN evidence. Absolute paths are removed from every allowlisted browser-visible free-text route before truncation, including real missing-file summaries, parse errors, wrapped command targets, URL query/fragment values, event responses, and `/audit`.
- Runtime cleanup now owns an internal finalizing phase. API/browser consumers see only a nonterminal `running` view until cleanup finishes; second creation is rejected; `wait()` includes cleanup; close success publishes the intended terminal once and close failure publishes `failed` as the first/only terminal status.
- Current local evidence: Web events `91 passed`; SessionManager `29 passed`; focused event/session/integration/API `177 passed in 3.50s`; first browser-inclusive full suite `297 passed in 72.14s`; final required-status/report-tree rerun `297 passed in 65.52s`; deterministic demo/Python 3.11 compileall/canonical catalog no-diff/diff check PASS.
- Disposition: implementation is ready for the single scoped final re-review, which is still pending. No push, PR, merge, hosted CI/GitLab run, Pages deployment/public URL verification, formal publication, credential-store work, or student reflection edit has occurred.

## 2026-08-14 final technical path fix wave 2 status

- Human-authorized scope was only the residual punctuation-wrapped POSIX absolute-path leak inside HTTP(S) query/fragment values. Clean baseline: `3251b1371dce0f0b9740faba786d50fee5209482`.
- Root cause is fixed in `ec6db96`: after confirming a slash is inside query/fragment text, URL-value detection now uses the established visible-boundary semantics, so `(`, `[`, `{` and equivalent punctuation cannot hide a clear POSIX value from redaction. Outer scheme/authority/remote pathname and prior fidelity/safety behavior remain covered.
- Strict RED/GREEN evidence: the new direct and authenticated API selection changed from `7 failed, 99 deselected` to `7 passed, 99 deselected`. Full Web events: `97 passed`; related events/sessions/integration/API: `184 passed`; browser-inclusive full production/test tree: `304 passed in 71.99s`; required-status documentation tree rerun: `304 passed in 74.21s`; demo, explicit Python 3.11.7 compileall, canonical catalog no-diff, and diff check all pass.
- Independent scoped re-review is complete. `.superpowers/sdd/2026-08-05-webui-implementation/final-path-fix2-rereview.md` marks the original residual ADDRESSED, reports no new Critical/Important breakage, and gives the total verdict `All findings addressed, no new Critical/Important breakage`.
- Fresh controller evidence on the approved tree: full pytest `304 passed in 73.65s` (exit 0), deterministic mechanism demo PASS, Python 3.11.7 and compileall exit 0, canonical catalog regenerate/no-diff exit 0, and clean diff check. Before bookkeeping the feature worktree was clean; `.superpowers`/`dist`/`build`/wheel artifacts were untracked, `REFLECTION.md` had no diff, and the secret scan found only known intentional fake test fixtures.
- Temporary clean-wheel smoke: `safe_coding_agent_harness-0.3.0-py3-none-any.whl`, 52,349 bytes, SHA-256 `A74D5F9DDD95878DEA96CA7D3823E4F8DB2DF73A63EC3AAA697E170EFD1831A0`; fresh Python 3.11 venv installation used `--no-index --no-deps` and verified version 0.3.0, installed index asset `True`, and Web CLI help exit 0. Parent-directory/prefix validation preceded removal and `TEMP_CLEANED=True`; this is not a current `dist` artifact or release.
- The second wave was explicitly authorized by the user on 2026-08-14. Local final technical findings are closed; no lifecycle/frontend/CI/dependency/deferred-Minor work, push, PR, merge, deploy, hosted run, publication, credential storage, or `docs/REFLECTION.md` change is claimed.

## 2026-08-14 feature branch publication status

- `feature/webui` was pushed to `origin` after the final local branch test (`304 passed in 74.08s`) and now tracks `origin/feature/webui`.
- Draft PR [#5](https://github.com/Mikasa-79/safe-coding-agent-harness/pull/5) targets `main` with the complete governed WebUI implementation and its local verification evidence.
- GitHub CLI authentication remained valid. The earlier connection failure was caused by command-line tools attempting direct access while the browser used the Windows proxy at `127.0.0.1:18081`; temporary process-level `HTTP_PROXY`/`HTTPS_PROXY` settings restored GitHub connectivity without persisting credentials or proxy settings.
- GitHub Actions evidence for implementation SHA `069ab6d`: PR-event run `31773767682` passed on its first attempt. Push run `31773764736` first ended with `1 failed, 303 passed` because the real Chrome DevTools endpoint did not start within its 30-second probe; the same-SHA failed-job rerun then passed the full test, deterministic demo, wheel build, and Web-asset gates in 1m29s without a code change. This is recorded as a browser-startup transient, not a suppressed test.
- 该时间点 PR 仍为 draft、尚未合并部署；这一历史快照已由下一节的 merged-main/Pages 成功证据取代。

## 2026-08-14 merged-main deployment and deterministic scenario localization

- PR #5 已合并到 `main`，合并提交为 `3917232d68d88f284bc3eecb9c31d68e01467ad1`。GitHub Tests run `31775157883` 与 Pages run `31775157919` 均成功；Pages 使用 GitHub Actions，HTTPS 已启用，公网入口返回 HTTP 200。
- 用户要求确定性场景中的内容使用中文。实现保留 `scenario_id`、event/action/status/decision 枚举和审计 JSON 合同，只翻译公开 task/purpose、事件 summary/reason，以及浏览器中的事件序号、类别、动作、决策和终态显示标签。
- TDD RED：目录中文合同与真实 Chromium 呈现为 `2 failed`；GREEN 为 `2 passed in 3.84s`。相关场景/前端/会话/集成回归为 `59 passed in 42.32s`；实现收尾前完整 pytest 为 `305 passed in 79.08s`，最终文档树复验为 `305 passed in 75.13s`；机制演示与 compileall 通过。
- canonical catalog 连续两次重生成 SHA-256 均为 `D1E24EC8B67D6D22D7F2E785D029E622FCC0CEC35249D36DB02ACD1C65831D47`，证明本次中文输出可重复。
- 中文化提交 `d2bb0c8` 与文档提交 `1a5f11a` 经 PR #6 合并为 `9111e0a7`。PR-event Tests run `31779687587` 首次通过；push run `31779632833` 与 merged-main Tests run `31780065996` 首次各因 Chrome DevTools 端点未在 30 秒内启动而得到 `1 failed, 304 passed`，同一 SHA 的一次有界 failed-job rerun均通过，未修改或弱化测试。
- merged-main Pages run `31780065984` 的 test-and-build、canonical no-diff、artifact upload 与 deploy 全部通过。公网 `scenarios.json`/`app.js` 返回 HTTP 200，并直接确认中文任务、用途、事件序号、治理决策和动作标签已上线。

## 2026-08-14 final common-requirements closeout

- 收尾前基线重新验证：完整 pytest `305 passed in 85.80s`，确定性机制演示 PASS，Python 3.11.7 compileall、canonical catalog regenerate/no-diff 与 diff check 均通过；本地 Web 服务已停止，8765 端口释放。
- 通用要求复核确认安全凭据存储与实际分发产物是必做项，拒绝把 `.env.local` 明文方案和仅能本地构建的 wheel 描述成最终完成。
- TDD RED：新增凭据/设置/交付合同后，聚焦测试因 `safe_harness.credential_cli` 不存在而在收集阶段失败。GREEN：Windows Credential Manager 抽象、真实 Win32 generic credential API、隐藏 `set`、非回显 `status`、`clear`、默认配置安全回退、console entry 和 Actions artifact 上传实现后，聚焦矩阵为 `22 passed in 9.31s`。
- 真实 Credential Manager smoke 使用唯一临时 target 完成 write/read/delete，输出 `WINDOWS_CREDENTIAL_MANAGER_SMOKE=PASS; CLEANUP=PASS`；没有写入或回显用户真实 Key。
- `submission.jsonc` 已填写公开仓库地址、`is_deployed=true` 与 GitHub Pages URL；`通用要求.md` 是用户未跟踪原始要求文件，继续保留不动。
- 完整 Git refs 高置信扫描只发现一个已知伪 OpenAI-style 测试 fixture；GitHub token、AWS access key、private key 与未知 OpenAI-style token 均为 0。`.env.local` 由 `.gitignore` 命中，不进入提交。
- 最终变更树验证：完整 pytest `317 passed in 75.72s`；机制演示 PASS；Python 3.11.7 compileall、catalog no-diff、credential status 和 diff check 通过。clean wheel 为 56,558 bytes、SHA-256 `5C9FD64FE4D718ABA547C3184AB823792E309CD1075BC0DBA3B8311BBE14E14D`；全新 Python 3.11 venv 离线安装后版本 0.3.0、installed index asset `True`，Harness/Web/Credential 三个 console CLI 均通过，临时树 `TEMP_CLEANED=True`。
- 提交 `c01c1f8` 已推送并创建 PR #8。branch run `31789808709` 首次通过；PR run `31789857328` 首次因两个 Chrome DevTools endpoint 启动超时得到 `2 failed, 315 passed`，同 SHA failed-job attempt 2 未改代码即通过全部九个步骤并上传 artifact。
- run `31789808709` 的 `safe-coding-agent-harness-wheel` 已下载验证：wheel 56,466 bytes、SHA-256 `47825378138FC7950135A1263A47BB9D12F03B64F04AE2B106D3F0C494B77774`；全新 Python 3.11 离线安装后版本 0.3.0、Web asset `True`、三个 CLI 通过，`HOSTED_TEMP_CLEANED=True`。
- PR #8 已合并为 `efd3233d52eae996e8e32121d864749b91b72509`；merged-main Tests run `31790351072` 与 Pages run `31790351112` 均成功，wheel upload 步骤通过。公网入口再次返回 HTTP 200，并包含中文“执行时间线”和 `DEMO MODE`。
- 远端 `final/compliance-closeout` 已删除。工程收尾没有剩余代码/分发/部署门禁；GitLab hosted job、不同类型 Agent 冷启动和学生本人反思继续按事实披露，不改写为通过。
