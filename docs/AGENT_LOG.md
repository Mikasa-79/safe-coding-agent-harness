# AGENT_LOG：Safe Coding Agent Harness 开发记录

> 记录范围：从项目规格形成到首个功能 PR 合并、0.3.0 WebUI Task 1–11 本地实施与交付文档阶段。
> 最近更新：2026-08-11
> 安全约定：本文不记录 API Key、`.env.local` 内容、完整模型响应或其他秘密数据。

## 1. 项目命题与开发边界

本项目选择 AI4SE 期末项目 A 路线，自行实现一个 Coding Agent Harness。核心边界是：LLM 只负责选择下一步动作；agent 主循环、结构化动作解析、工具分发、治理、反馈、记忆、配置与停机判断都由本仓库中的 Python 代码完成。

开发过程中使用编码智能体协助分析需求、解释代码、生成候选实现和执行验证，但交付产物没有调用现成 agent 框架的主循环。核心机制可以在移除真实 LLM 后，由 `ScriptedMockLLM` 和 pytest 离线验证。

项目选择“治理”作为重点机制，主要包括：

- workspace 路径围栏；
- 秘密文件与危险命令的确定性拒绝；
- 白名单外命令的人工审批状态机；
- 工具结果的结构化反馈和可观察执行轨迹。

## 2. 开发阶段记录

### 阶段 1：规格、模型与最小主循环

目标是把 A 路线要求转换成可运行的最小闭环：

```text
上下文 -> LLM 决策 -> JSON 动作解析 -> 治理 -> 工具执行
       -> 结果回灌 -> 下一轮决策 -> 停机
```

主要产物：

- `SPEC.md`：定义用户、范围、非目标、工具、反馈、危险动作、记忆和验收标准；
- `src/safe_harness/models.py`：定义动作、工具结果、治理决定和运行状态；
- `src/safe_harness/llm.py`：定义可替换的 LLM 接口与 `ScriptedMockLLM`；
- `src/safe_harness/agent.py`：实现多轮主循环、反馈回灌、最大轮数和停机状态；
- `src/safe_harness/action_parser.py`：把模型输出严格解析为受支持的 JSON 动作。

关键决策：动作解析器只接受单个 JSON 对象，不接受自然语言指令。这样可以把“模型想做什么”转换成 Harness 能校验和治理的确定数据结构。

### 阶段 2：工具、治理与声明式策略

实现了 `read_file`、`write_file`、`run_tests`、`run_command`，随后加入跨平台的 `list_files`。所有动作先经过 `Guardrail`，再决定 `allow`、`ask` 或 `deny`。

`config/policy.json` 将最大轮数、可写目录、命令白名单、秘密文件名和危险命令规则从代码中分离。`policy.py` 对配置进行确定性校验，避免无效 JSON、危险写目录或无效正则进入运行时。

治理规则的设计原则：

- workspace 外路径、`.env` 类秘密文件和破坏性命令直接 `deny`；
- 测试及明确白名单中的命令 `allow`；
- 其他普通命令进入 `awaiting_approval`，必须由人明确批准或拒绝。

这部分规则全部由代码执行，不依赖提示词要求模型“自觉遵守”。

### 阶段 3：客观反馈闭环与确定性演示

`run_tests` 使用启动 Harness 的 Python 解释器运行 pytest，并把退出码、标准输出和标准错误封装成 `ToolResult`。结果会进入下一轮模型上下文，因此模型不能仅靠自然语言声称“测试通过”。

`demos/mechanism_demo.py` 使用 Mock LLM 固定执行：

```text
run_tests -> read_file -> write_file -> run_tests -> finish
```

演示同时覆盖三个关键行为：

1. 首次测试失败，失败结果回灌后下一步动作发生变化，最终测试通过；
2. 危险删除命令被确定性拒绝，受保护文件仍然存在；
3. 非白名单命令暂停等待审批，批准后才执行。

### 阶段 4：真实 LLM 适配与动作解析验证

`src/safe_harness/openai_compatible.py` 实现了 OpenAI 兼容的单次对话补全适配器。地址、模型名称和凭据只从本地环境读取，`.env.local` 被 `.gitignore` 排除。

使用 `deepseek-v4-pro` 人工执行真实闭环，观察到：

```text
run_tests -> failed
read_file -> succeeded
write_file -> succeeded
run_tests -> passed
finish -> completed
```

真实模型实验用于证明适配层可用，但不作为核心机制的唯一证据。日常回归仍使用 Mock LLM，因为它不需要网络、没有调用成本，并且结果可重复。

### 阶段 5：跨会话记忆

`src/safe_harness/memory.py` 将筛选后的运行摘要写入 workspace 内的 `.safe-harness/memory.jsonl`。新会话根据关键词重叠检索最多三条相关记录，再注入模型上下文。

为了控制风险和上下文体积，记忆只保存任务、终止状态、动作/结果摘要和有限治理决定，不保存文件正文、完整 stdout/stderr 或工具原始数据。常见 token、password、secret、Bearer 与 `sk-...` 形式的凭据会被脱敏；损坏或版本不兼容的 JSONL 行会被跳过。

### 阶段 6：Git、CI 与可重复验证

2026-07-22 建立 Git 与 GitHub Actions 基线：

- `f5fb071`：创建可测试 Harness、规格、演示和无密钥 CI；
- `7381b84`：记录 Git 与 CI 基线；
- `2292e9e`：记录首次远程 CI 成功。

CI 使用 Linux/Python 3.11，安装 `.[dev]` 后运行 pytest 和确定性演示。CI 不读取 `.env.local`，也不调用真实 LLM。首次远程基线为 `16 passed`，机制演示为 `PASS`。

### 阶段 7：实时 Harness Trace 与跨平台目录工具

最初 CLI 只在任务结束后给出结果，使用者无法直观看见 Harness 如何决策和治理。因此在 `feature/live-harness-trace` 分支增加事件 observer、短 trace ID 和实时渲染器。

当前可见事件包括：

```text
[TRACE] [MEMORY] [STEP] [GUARD] [FEEDBACK] [HITL] [STOP]
```

事件在动作真实发生时发出，并对凭据和写入正文做缩减或脱敏。observer 自身出错不会中断 Harness。

一次在 Windows/MSYS2 环境中执行类 Unix 命令 `ls -la` 时出现 `FileNotFoundError`。这暴露了两个问题：目录浏览不应依赖操作系统 shell 命令；已批准的命令启动失败也不应使主循环崩溃。修正包括：

- 新增基于 `pathlib` 的跨平台 `list_files`；
- 将命令不存在、超时和操作系统启动错误转换为结构化 `ToolResult`；
- 增加 Windows/Linux 无关的目录工具测试。

对应提交：

- `b3616eb`：实时 Harness 执行轨迹；
- `0672a95`：跨平台目录查看和命令错误处理；
- `edc258e`：PR #1 合并到 `main`；
- `63d0b09`：记录首个 PR 合并结果。

该阶段最终验证为 `23 passed`，确定性机制演示为 `PASS`。

### 阶段 8：冷启动验证

2026-08-04 在 `C:\Users\37612\Desktop\safe-harness-cold-start` 创建全新 Git clone，并使用 MSYS2 Python 3.14.3 创建独立 `.venv`。没有复制开发目录中的虚拟环境、`.env.local` 或 `.safe-harness`。

严格按照 README 安装 `.[dev]` 后，项目与 pytest 均位于冷启动副本的虚拟环境中。独立复验得到：

```text
23 passed in 3.26s
deterministic mechanism demo: PASS
CLI --help: PASS
git worktree: clean
.env.local: absent
.safe-harness: absent
```

`.venv`、pytest 缓存、egg-info 和 Python 字节码缓存均被 `.gitignore` 正确排除。验证过程不需要 API Key 或网络模型调用。完整记录位于 `COLD_START_VALIDATION.md`。

冷启动记录通过 PR #3 合并到 `main`，合并提交为 `ba8f60f`。PR 的两次 `Tests` 检查均通过，合并后的 `main` 工作流运行 `30920932217` 也成功；功能分支随后删除。

### 阶段 9：JSONL 审计日志

2026-08-05 按照 SPEC 先行原则，在 `agent/jsonl-audit-log` 分支增加可选持久化审计。CLI 使用 `--audit-log` 时，将经过字段白名单和脱敏的事件追加到 workspace 内 `.safe-harness/audit.jsonl`。

实现选择显式开关而非默认落盘，避免用户未授权时产生新的长期记录。每条 JSON 记录包含 schema 版本、UTC 时间、trace ID 和有限事件字段；工具原始 `data`、文件正文以及完整 stdout/stderr 不会写入。文本字段最长 500 字符，多次运行使用不同 trace ID 区分。

审计 writer 复用现有 observer 边界。路径逃逸会在构造时拒绝；文件系统写入失败会被 Harness 转换成 `observer_error`，任务本身继续运行。新增六项测试覆盖脱敏与数据排除、追加多次运行、写入失败隔离、路径围栏、有限工具元数据和 CLI 开关。CLI 帮助测试最初依赖完整路径不换行，首次全量测试因 argparse 自动换行而失败；随后改为验证开关和帮助语义，不再依赖终端宽度。

本地结果：

```text
29 passed
deterministic mechanism demo: PASS
```

## 3. 失败、风险与修正记录

| 现象 | 原因判断 | 修正 | 防回归证据 |
| --- | --- | --- | --- |
| PowerShell 中找不到 `.venv\Scripts\Activate.ps1` | 当前 Python/MSYS2 创建的是 `.venv\bin` 布局 | README 改为直接调用 `.venv\bin\python.exe`，避免依赖激活脚本 | 安装、pytest 与 demo 均可直接运行 |
| 确定性演示快速改写后偶尔受到旧字节码影响 | 错误代码与修复代码长度、时间戳过于接近，可能命中旧缓存 | 让修复后的源文件长度明确变化，并在测试中连续执行演示 | `tests/test_mechanism_demo.py` 连续验证两次 |
| Windows 执行 `ls -la` 抛出 `FileNotFoundError` | 把 Unix 命令当成跨平台目录工具，同时未捕获进程启动错误 | 增加 `list_files`；捕获命令不存在、超时和 OS 启动错误 | `tests/test_tools.py` 与 `tests/test_harness.py` |
| 仅在结束后打印事件，Harness 不够直观 | CLI 只汇总最终历史，没有实时观察接口 | 引入 observer、统一 trace ID 和安全事件渲染 | `tests/test_live_trace.py` 与机制演示输出 |
| 真实 LLM 可能返回自然语言或错误参数 | 模型输出具有不确定性 | 严格 JSON 解析；解析错误作为反馈进入下一轮，不让主循环崩溃 | 动作解析与 Harness 测试 |
| 本地凭据存在误提交或日志泄露风险 | 真实适配器需要 API Key | 仅从本地环境加载，忽略 `.env.local`，错误和 trace 不输出 Key | `.gitignore`、适配器测试、记忆与 trace 脱敏测试 |

## 4. 关键设计决策

### 4.1 为什么不用现成 Agent 框架

A 路线要求证明 Harness 内核由项目自行实现。如果使用高层 AgentExecutor 或 agent runner，主循环、工具调度和治理会被框架隐藏，也无法清楚展示自己的工程贡献。因此本项目只使用 Python 标准库、HTTP 请求等底层能力，主循环与机制均保留在仓库代码中。

### 4.2 为什么 Mock LLM 是核心测试入口

真实 LLM 会受到模型版本、采样、网络和费用影响，不适合充当确定性验收条件。Mock LLM 可以精确安排动作序列，直接证明反馈是否回灌、危险动作是否拦截、审批状态是否正确、最大轮数是否生效。

### 4.3 为什么治理优先于扩大工具数量

工具越多，副作用面越大。项目先限制路径、秘密文件和命令，再扩展工具。`allow / ask / deny` 三态比简单的“能/不能执行”更适合编码场景：安全动作自动执行，危险动作禁止，边界动作交给人判断。

### 4.4 为什么记忆只存摘要

全量保存对话、文件内容和命令输出会扩大隐私风险，也会污染后续上下文。最低版本选择有限摘要、最多三条检索结果和本地 JSONL，使行为可解释、可测试，并为未来替换成更强检索方案保留接口。

### 4.5 为什么实时事件与持久化记忆分开

实时 trace 用于观察当次运行，记忆用于帮助后续任务，审计日志用于保留经过筛选的运行证据。三者目的不同，不能把包含大量工具输出的 trace 直接当作长期记忆。当前审计必须由 `--audit-log` 显式启用，并只保存白名单字段。

## 5. 验证命令与结果

在项目根目录运行：

```powershell
.\.venv\bin\python.exe -m pytest -q
.\.venv\bin\python.exe demos\mechanism_demo.py
```

截至 2026-08-05：

```text
29 passed
deterministic mechanism demo: PASS
```

验证覆盖：结构化动作解析、工具分发、路径与秘密文件治理、命令审批、反馈回灌、最大轮数、真实 LLM 配置的离线校验、策略加载、跨会话记忆、实时 trace、JSONL 审计、跨平台目录查看和命令启动错误处理。

Git/CI 证据：

- GitHub Actions 首次无密钥远程 CI 成功；
- 功能分支 Push CI 与 PR CI 已执行；
- PR #1 已通过完整分支流程合并；
- 历史合并后本地 `main` 得到 `23 passed`；当前审计分支扩展为 `29 passed`，机制演示保持 `PASS`。

## 5. 0.2.0 工程强化阶段（2026-08-05）

本阶段遵循“先规格、后测试与实现、再同步状态”的顺序连续完成：安全 JSONL 审计、统一动作 Schema、无副作用 dry-run、Policy v1 严格校验、命令引号与输出边界、版本化打包入口，以及记忆压缩与审计轮转。每一项均形成独立提交，便于审查和回退。

验证过程中发现 dry-run 虽未执行工具，但默认记忆仍可能写入摘要。该行为与“无副作用预演”的直觉不一致，因此补充了记忆开启条件下的测试，并禁止 dry-run 持久化跨会话记忆。

最终本地证据：

```text
44 passed
deterministic mechanism demo: PASS
compileall: PASS
wheel: safe_coding_agent_harness-0.2.0-py3-none-any.whl
clean wheel install: safe_harness.cli --version -> 0.2.0
```

完整变更、使用方法和保留边界记录在 `HARDENING_SUMMARY.md`。

## 6. 当前限制与后续工作

当前核心 Harness 已成立，但仍有以下边界：

- 记忆检索仅使用关键词重叠，不具备语义检索或长期归档能力；
- JSONL 审计当前为显式启用并已轮转，但尚无并发写锁或查询命令；
- 工具参数已统一为显式 Schema，但尚未导出为独立 JSON Schema 文件；
- 命令已支持引号分词和输出上限，但仍不是操作系统级沙箱；
- dry-run、Policy v1 和 wheel 已完成，尚未覆盖所有 Python/操作系统组合；
- 规格形成与迭代过程已记录在 `SPEC_PROCESS.md`，项目反思已记录在 `REFLECTION.md`，实际阶段与剩余任务已同步到 `PLAN.md`。

## 7. 阶段结论

项目已经证明：即使移除真实 LLM，主循环、工具、治理、反馈、记忆、配置和停机仍可由 Mock LLM 与测试独立验证。真实 LLM 只是可替换的决策部件，安全边界和正确性证据来自 Harness 代码。这与 A 路线“Agent = LLM + Harness”的目标一致。

## 8. Superpowers 合规补强启动（2026-08-05 15:38 +08:00）

### Task SP-01：WebUI brainstorming 与规格基线

- 触发技能：superpowers:using-superpowers、superpowers:brainstorming；
- 关键上下文：课程通用要求、A 路线文档、现有 Harness 源码、44 项测试基线、0.2.0 wheel 和已有过程文档；
- 安全约束：不写实现代码、不伪造旧的 Superpowers/TDD/subagent 证据、不提交未跟踪的课程通用要求文件；
- 人工决策：历史只做回溯映射；重构总 SPEC/PLAN 但不改写历史日志；以 WebUI 作为第一项真实流程任务；采用 GitHub Pages DEMO + 本地 LIVE 双模式；公网预设场景；原生前端；直接调用 Harness；实际使用 Open Design；批准后续 bounded subagent；
- AI 关键建议：公网不运行真实代码、单活动会话、短轮询、事件安全投影、步骤边界取消、本地 Web 防跨站门禁、不同类型 Agent 冷启动；
- 人工修正/质询：要求详细解释双模式、三种公网交互、subagent 和 Open Design 后再作决定；
- 产物：docs/superpowers/specs/2026-08-05-webui-design.md、重构后的 docs/SPEC.md、SPEC_PROCESS 新增第 11 节；
- 当前结果：五节设计均由用户逐节批准；尚未调用 writing-plans，未创建 WebUI 实现代码；
- 规格自审：补足本地请求令牌的内存注入/非持久化协议，并限定 Scripted Mock 使用临时 fixture 工作区，避免误改用户项目；
- 教训：过程合规不能通过补写历史解决；最可信的补强方式是公开旧缺口，并选一个新功能完整执行规格、冷启动、TDD、评审和 PR。

### 后续门禁

1. 用户审阅书面设计与总 SPEC；
2. 调用 superpowers:writing-plans 生成细粒度 PLAN；
3. 使用不同类型陌生 Agent 仅凭 SPEC + PLAN 进行实现前冷启动；
4. 冷启动反馈修订完成后，才能建立 worktree 并开始实现。

### Task SP-02：WebUI writing-plans（2026-08-05）

- 触发技能：superpowers:writing-plans；
- 输入：已批准的 docs/SPEC.md 与 WebUI design、现有源码/测试模式、Open Design 官方 0.17.0 Release/Quickstart、GitHub Pages 官方 Action tags；
- 范围决策：只规划 WebUI 子项目；凭据安全存储、正式包索引发布和学生最终反思保留为独立后续规格；
- 产物：docs/superpowers/plans/2026-08-05-webui-implementation.md，并将 docs/PLAN.md 重组为当前执行入口；
- 任务拆分：11 个实现/交付 Task，包含精确文件、接口、RED/GREEN 命令、依赖、commit 和统一两阶段评审门禁；
- 自审修正：统一 after/after_sequence 边界、移除公网非确定性输出、明确 token/CSP/Host/错误码、补充 Mock 临时工作区，并从 Open Design 官方目录确认 dashboard 模板及 design-brief/frontend-design/design-review skills；
- 自审证据：11 个 Task、120+ 个 checkbox 步骤；双模式、五场景、本地安全、HITL、取消、Open Design、分发和 Superpowers 过程覆盖检查均通过；占位符扫描无结果，git diff --check 无错误；
- 当前结果：计划已写入并完成自审，尚未创建 worktree、派发实现 subagent 或修改生产代码。

### Task SP-03：Open Design 视觉合同（2026-08-05 至 2026-08-06）

- 执行边界：在 `feature/webui` 隔离 worktree 中仅完成 Task 1；未开始 WebUI 生产实现，也未接触工作树外的用户未跟踪文件；
- 工具证据：安装并启动 Open Design 0.17.0；官方 Windows installer 为 319,730,394 bytes，SHA-256 期望值与实际值均为 `822924df6728125a9744b99fa518f0c15842e7c7fff92ceb83c14af73baecac1`；
- 设计输入：Prototype、Realtime dashboard、Neutral Modern 基础系统和克制的深色 developer-tool 方向；时间线为视觉中心；
- 过程证据：提交原始 brief、三条精确 critique prompt 和最终正确性 prompt；保留 accepted/avoided 选择、人工交互检查、ZIP provenance 与导出 hash；完整记录见 `docs/design/OPEN_DESIGN_PROCESS.md`；
- 原生导出：`webui-prototype.html` 与 Open Design ZIP `template.html` byte-identical；`DESIGN.md` 与 ZIP `brand-spec.md` byte-identical；原生 `timeline-review.png` 的 provenance/hash 已保留；
- 响应式复验：Chrome DevTools Protocol 在 DPR 1 下直接设置 1280、768、390 CSS viewport；三档均满足 `innerWidth = clientWidth = scrollWidth`，无越界元素，390px 命中 `max-width:480px`；Edge 最小窗口造成的旧裁剪误报已撤回；
- 审批交互：用户人工确认 Escape 关闭、未勾选时确认禁用、勾选后启用、Cancel 安全退出；
- 技能事实：早期运行曾报告 named skills 不可用并采用等效标准；用户另行报告安装后的 verification-only run 明确加载/执行 `design-brief`、`frontend-design`、`design-review` 且三项通过。该项按 2026-08-06 用户报告记录，不伪造 run ID 或未检查的机器日志；
- 人工批准：2026-08-06 用户明确批准“当前 Safe Coding Agent Harness WebUI 的视觉设计、审批交互及 1280/768/390 三种响应式布局，作为后续实现基准”；
- 产物：`docs/design/DESIGN.md`、`webui-prototype.html`、`webui-overview.png`、`OPEN_DESIGN_PROCESS.md` 及 `docs/design/evidence/` 响应式截图；
- 当前结果：Task 1 视觉门禁通过；下一步仍是不同类型 Agent 冷启动门禁，不能直接开始正式 Task 2–11 实现。

### Task SP-04：不同类型 Agent 冷启动取消与豁免（2026-08-07）

- 选择的 Agent：Claude Code CLI 2.1.92；
- 隔离方式：从 `5120698` 创建 `cold-start/claude-webui` 与 `.worktrees/claude-cold-start`；
- 环境基线：全新 `.venv` 安装 `.[dev]`，`44 passed in 7.53s`，工作树干净且无 `CLAUDE.md`；
- 实际阻塞：原始冷启动提示词提交后，CLI 在模型读取规格前返回 `Not logged in · Please run /login`；API 用量和费用均为 0；
- 产出边界：没有陌生 Agent 问题、分歧解释、测试、代码 diff 或提交，不能宣称完成冷启动；
- 人工决策：用户先取消登录步骤，随后明确决定彻底跳过不同类型 Agent 冷启动；
- 清理：确认临时分支仍在 `5120698` 且无改动后，删除临时 worktree 与分支；
- 处置：更新 SPEC、WebUI design、详细实施计划、总 PLAN、SPEC_PROCESS 和 PROJECT_STATUS。该豁免解除 Task 2 的实施阻塞，但继续作为课程过程合规缺口公开披露。

### Task SP-05：WebUI Task 2 协作式 Harness 取消（2026-08-07）

- 执行边界：仅在 `feature/webui` 隔离 worktree 完成 Task 2；未触及 Task 3+ 生产文件、设计工件、REFLECTION 或用户凭据；
- TDD RED：步骤边界取消测试先以 `AgentHarness.__init__()` 不接受 `should_cancel` 失败；待审批取消测试先以缺少 `AgentHarness.cancel` 失败；
- 实现：增加 `RunStatus.CANCELLED`、可选 `should_cancel` 回调、每次 LLM 决策前的协作式步骤边界检查，以及仅可取消 running/awaiting_approval 状态的显式 `cancel`；取消会清除待审批动作、记录 `cancelled` 事件并持久化终态记忆；
- 范围：取消不会尝试杀死正在运行的 LLM 调用或进程；
- GREEN/回归：两个单测分别通过；`tests/test_web_cancellation.py tests/test_harness.py` 为 11 passed；完整 pytest 为 46 passed（原 44 项基线未减少）；
- 下一项：Task 3，安全 Web 事件投影。

#### 代码质量审查补测（round 1）

- 发现修复：补充 callback 和显式取消的一次性 `cancelled` 事件/MemoryStore 持久化断言，覆盖 running 取消、重复取消以及所有终态的精确 `ValueError("run is already terminal")`；
- 负向证明：临时移除终态持久化导致 3 个新增断言失败；临时移除 `cancel` 的状态保护导致 6 个终态/重复取消断言失败；随后恢复原实现；
- 验证：`test_web_cancellation.py`、`test_harness.py`、`test_memory.py` 合计 22 passed；完整 pytest 为 52 passed；
- 范围：只增加 Task 2 回归测试和同步测试计数文档，未改变取消语义或 Task 3+ 代码。

### Task SP-06：WebUI Task 3 安全事件投影（2026-08-07）

- 执行边界：仅在 `feature/webui` 隔离 worktree 中新增 `web_events.py` 与对应离线测试；没有修改 Task 4+、设计工件、`REFLECTION.md` 或用户凭据；
- TDD RED：初始投影测试因 `safe_harness.web_events` 不存在而失败；随后 bool 作为 `exit_code` 被错误接受、list_files 条目复制 `content`/`authorization` 而失败；待审批测试因缺少 `project_pending_action` 而失败；
- 实现：只投影显式类型化的顶层字段和工具 data 白名单；所有字符串脱敏并限制为 8000 字符；拒绝 bool 整数，list_files 条目只保留 `name`/`type`，绝对路径不投影；未知事件不复制未知字段；
- 审批：`project_pending_action` 仅发布一次性 `approval_id` 和动作特定的安全 target，write_file 永不发布 `content`；
- GREEN/回归：`tests/test_web_events.py` 为 5 passed；完整 `pytest` 为 57 passed；
- 下一项：Task 4，五个真实 Mock 场景与确定性 JSON。

#### 审查修复（round 1）

- 发现修复：区分 path target 与 command target；path 拒绝 POSIX、盘符、UNC 和 current-drive-rooted 绝对形式，command 保留 target 字段但将其中每个绝对路径 token 替换为 `[REDACTED]`；
- 补测：参数化证明完整工具 data 白名单的精确输出和错误类型拒绝、四种绝对 path、相对/绝对 command token、所有 pending ActionKind target 边界，以及所有动态字符串的脱敏/8000 字符上限；
- RED：未修复实现下 32 项事件测试中 6 项失败，分别暴露 current-drive-rooted path 泄露以及五类 command absolute path 泄露/target 遗失；
- 验证：`tests/test_web_events.py` 为 34 passed，`tests/test_tools.py` 为 6 passed，`tests/test_harness.py` 为 9 passed，完整 pytest 为 86 passed；
- 范围：仅修正 Task 3 安全投影及其测试，没有开始 Task 4 或改变 Harness/工具执行语义。

#### 审查修复（round 2）

- 发现修复：path 分类会先剥离平衡单/双引号；command 不再局部替换 token，而是在检测到绝对路径签名（含引号、option 的 `:`/`=`、混合分隔符和外围标点）后将整个浏览器 target 保守替换为 `[REDACTED]`；
- RED：新增的带引号 path、含空格 command、`:`/`=` option、混合分隔符和 pending projection 测试在 round 1 实现上失败，证明先前仍会泄露 path 余段或完整路径；
- 补测：将秘密脱敏与非秘密 8001 字符截断分开，逐字段断言全部动态事件、tool data、entry、pending path/command、trace 和 approval 字符串；
- 验证：`tests/test_web_events.py` 为 45 passed，`tests/test_tools.py` 为 6 passed，`tests/test_harness.py` 为 9 passed，完整 pytest 为 97 passed；
- 范围：仅继续收紧 Task 3 投影边界与证明，不改变 Task 4 或 Harness/工具执行语义。

#### 审查修复（round 3）

- 发现修复：移除难以审查的 command 路径正则，改用显式 token-boundary 扫描；边界涵盖空白、引号、option 分隔符、括号、重定向/分隔操作符和方括号/花括号，单个反斜杠仅在边界处视为 current-drive root；
- path 分类先 `strip()` 再递归移除平衡引号，未平衡外引号保守拒绝；
- RED：round 2 下，带 `<`、`;`、`[`、`{`、`|`、`&`、`>` 的 POSIX path、数字/下划线/点/非 ASCII current-drive root、带外空白的引号 path 仍泄露，且 `src\\app.py`、`.\\relative.py` 被错误隐藏；
- 补测：event/pending 同时覆盖上述不安全边界、pending quoted path 与两种安全 Windows 相对 command；
- 验证：`tests/test_web_events.py` 为 65 passed，`tests/test_tools.py` 为 6 passed，`tests/test_harness.py` 为 9 passed，完整 pytest 为 117 passed；
- 范围：只修正 Task 3 浏览器投影，不改变执行时的 command 解析或 Task 4。

### Task SP-07：WebUI Task 4 确定性公网演示场景（2026-08-07）

- 执行边界：仅在 `feature/webui` 隔离 worktree 完成 Task 4；没有实现 Task 5+，没有修改设计工件、`REFLECTION.md` 或凭据；
- TDD RED/GREEN：目录形状先因缺少 `safe_harness.demo_scenarios` 失败后 1 passed；五项行为先为 5 failed/1 passed 后 6 passed；重复性先因随机 trace 失败后通过；提交目录先因缺少 `scenarios.json` 失败后通过；
- 实现：每个场景使用全新 `TemporaryDirectory`、真实 `AgentHarness`/`Guardrail`/`ToolDispatcher`/`MemoryStore` 与 `ScriptedMockLLM`；测试修复、策略拒绝、人工审批、跨会话记忆和最大步数均来自实际运行；
- 公共安全：trace 统一为 `demo-<scenario-id>`；批准/拒绝从两个新鲜运行产生；公共 payload 不保留 stdout/stderr、时间、秘密或本地绝对路径，只保留安全结果摘要与 exit code；
- 再生成：`demos/build_web_scenarios.py` 以固定顺序和排序键写入 UTF-8 JSON 及单一末尾换行；提交资源与新鲜生成目录相等；
- 复用：`demos/mechanism_demo.py` 改用共享 calculator fixture，原有打印行和断言保持不变；
- 验证：场景与机制测试 9 passed；完整 pytest 125 passed；机制演示输出 `deterministic mechanism demo: PASS`；
- 下一项：Task 5，单活动会话、审批和后台执行。

#### 独立审查修复（round 1，2026-08-08）

- 人工裁决：I1 不扩展为 base-install 可再生成；Task 4 生成器明确属于安装 `.[dev]` 且提供 `python` PATH 命令的开发流程，公网/运行时消费提交 JSON。I2 的 package-data 配置和 installed-wheel resource 验证保持在 Task 9，本轮不修改 `pyproject.toml`；
- I3 补测：移除只依赖 module-scoped catalog 的行为证明，直接创建并 `try/finally` 关闭 runtime，覆盖不同 workspace/真实组件、repair 精确动作链、DENY 零工具结果、独立审批完成/拒绝分支、同 fixture memory seed/新 Harness 加载及 MAX_STEPS；
- I3 负向证明：临时在 DENY 前插入安全 read，新增断言以出现 `tool_result` 失败；临时删除审批 `finish`，新增断言以批准分支落入 `max_steps` 而失败；两处 mutation 随后恢复；
- I4 补测：提交 JSON 与 `json.dumps(..., ensure_ascii=False, indent=2, sort_keys=True) + "\n"` 的 UTF-8 bytes 精确相等，并真实调用 generator 临时输出；显式断言 LF/no-CR/单一末尾换行；
- I4 负向证明：合法 JSON 的非 canonical 双空格仍可解析但 byte test 失败；临时关闭 `sort_keys` 时 source canonical test 通过、generator CLI byte test 失败；mutation 随后恢复；
- 验证：`tests/test_web_scenarios.py` 10 passed；场景与机制测试 11 passed；完整 pytest 127 passed；机制演示、generator byte equality 与 compileall 均为 `PASS`；
- 范围：仅修改 Task 4 测试、模块/生成器说明与三份状态文档；没有修改运行语义、`pyproject.toml`、Task 5+、设计工件、`REFLECTION.md` 或凭据。
- 独立 scoped re-review：I3/I4 均判定 `ADDRESSED`；I1/I2 按用户选择的 A 方案判定 `RESOLVED BY HUMAN SCOPE RULING`；新增 Critical/Important 为 0，Task 4 获得批准；
- 控制端复验：完整 `pytest` 为 127 passed；fresh generator 与提交 JSON 逐字节一致（SHA-256 `738AC6D1C84AE7F6C63EC7ACB2CBAC2911532EDF7A4F45B99BFD7E83C6120B22`、CR 0、单一末尾 LF）；机制演示、compileall 与 `git diff --check 57b2171..11fa7b3` 均通过。

### Task SP-08：WebUI Task 5 线程安全会话状态机（2026-08-08）

- 执行边界：仅在 `feature/webui` 隔离 worktree 中新增 runtime 协议、会话管理器及其离线测试；没有实现 Task 6+，没有修改设计工件、`REFLECTION.md`、凭据、`pyproject.toml` 或 Task 9 package-data；
- TDD RED：快乐路径首先因缺少 `safe_harness.web_sessions` 导入失败；running 与 awaiting_approval 的活动冲突均以 `DID NOT RAISE SessionConflict` 失败；第 21 条终态记录以最旧记录仍可访问失败；审批投影以缺少 `approval_required` 失败，批准/拒绝以 `NotImplementedError` 失败；取消以缺少 `SessionManager.cancel` 失败；worker 异常以状态仍为 running 且线程异常警告失败；终态清理以零次 close 失败；
- 超时负向证明：暂时移除已写入的 `worker.is_alive()` 分支后，`wait` 测试以 `DID NOT RAISE TimeoutError` 失败，恢复后通过；
- 自审 RED：安全 error 事件因缺少 trace 失败；cursor 读取因浅拷贝允许外部篡改内部工具 data 失败；分别增加安全 trace 与深拷贝后通过；
- 实现：`RLock` 保护全部共享字段，活动检查/插入原子化；每次执行使用 daemon worker，协作取消使用 `Event`；一次性审批 ID 在 Harness 调用前失效；事件安全投影后连续编号；终态 runtime 恰好关闭一次，等待审批不关闭；
- GREEN/回归：`tests/test_web_sessions.py` 为 13 passed；完整 `pytest` 为 140 passed；后续仍需 Task 6 提供真实/脚本 runtime factory，Task 7 才接入 HTTP API。

#### 独立审查修复（round 1，2026-08-08）

- 系统化复现：阻塞审批工具时，cancel 无法登记且续跑未看到取消；初始 Thread start 失败留下 running ghost、零 close 且 wait 抛出未启动 join 错误，续跑 start 失败保留不可 join worker；close 抛错时 deny/cancel 返回旧终态而存储状态为 failed；
- 单一根因：I1 是 Harness/tool 与续跑 start 被全局 manager lock 包围；I2 是 worker 在成功 start 前发布且无创建事务回滚/readiness；I3 是同步终态方法在 close 前缓存返回视图；
- TDD RED：I1 的 get/cancel 并发测试为 2 failed；I2 首次注入暴露 subprocess reader-thread 串扰后，将 fake 下移至即时工具边界，得到 initial construct/start 与 continuation start 共 3 failed、constructor working control 1 passed；移除 readiness 等待的 mutation 使并发 `wait` 提前 join 未启动线程；I3 deny/cancel 为 2 failed；
- 修复：审批执行移到 manager lock 外并由 `approval_in_progress` 协调取消；初始创建失败移除记录并 close，续跑由 readiness gate 保护 `wait` 且 start 失败清 worker/安全失败/close；同步终态操作在 close 后返回 fresh view；
- 保留语义：one-active 检查与插入仍原子；approval ID 先失效；无重复工具 dispatch；取消仍为协作式而非强杀；异常只发布固定消息与类名；runtime close 恰好一次；
- GREEN/回归：Task 5 测试 22 passed，完整 pytest 149 passed；范围仍止于 Task 5，未修改 Task 6+、`pyproject.toml`、设计工件、`REFLECTION.md` 或凭据。

#### 独立审查修复（round 2，2026-08-08）

- rereview 裁决：I1/I3 已解决且禁止回退；唯一 Important 是 continuation start-failure 先 set readiness、后 `_fail_record` 的状态发布竞态；
- 系统化复现：用 Event 在 `_fail_record` 入口阻塞，start 失败后并发 `wait` 确定性返回 `running` 且内部 worker 已为 `None`；最终 resolver 才发布 failed 并 close 一次；
- TDD RED：`test_wait_during_continuation_start_failure_never_returns_running_without_worker` 不使用 sleep，以 `expected failed, got running` 失败；
- 最小修复：保留 worker/gate 身份检查；start 失败时先清 worker，再完成失败投影与 terminal cleanup，最后才 set 捕获的 readiness gate；waiter 因而只能看到 started worker 或最终 failed；
- GREEN/回归：新节点 1 passed；I2 相关 7 nodes passed；Task 5 为 23 passed；完整 pytest 为 150 passed；close exactly once、安全失败投影、one-active、一次性审批与协作取消语义保持不变。
- scoped re-review 2：I2 判定 `ADDRESSED`，I1/I3 无回退；修复 diff 新增 Critical/Important 为 0，Task 5 独立审查通过；
- 控制端复验：完整 pytest 150 passed；`compileall -q src tests demos` 与 `git diff --check d2e5fbd..8f6fc72` 均通过，工作树干净。

### Task SP-09：WebUI Task 6 本地 runtime 工厂（2026-08-08）

- 执行边界：仅修改 `web_runtime.py`、新增其测试并同步状态文档；没有实现 Task 7+，没有修改 `pyproject.toml`、Task 9 package-data、设计工件、`REFLECTION.md` 或任何凭据；
- TDD RED：安全配置先因缺少 `LocalRuntimeFactory` 导入失败；scripted 隔离先因缺少 `create_scripted` 失败；清理测试经存续期断言校正后证明无所有权引用会在 close 前丢失 fixture；真实构造、步数边界与 observer 组合共 4 项先因缺少 `create_real` 失败；缺配置分支与 `real_llm_configured` 委托分别以 `LLMRequestError` 和错误 True 结果失败；
- 最小实现：工厂只在构造时解析启动 workspace；真实 runtime 每次创建加载一次 policy/settings，绑定 Guardrail、ToolDispatcher、MemoryStore、AuditLogWriter、取消回调与 1–50 步数边界，real close 为 no-op；
- 隔离与清理：scripted runtime 不向 demo builder 传启动 workspace，只持有 demo close 的 bound method 以维持临时目录所有权，公开 `temporary demo`，终态 close 删除 fixture；真实用户 workspace 不被删除；
- 秘密边界：`safe_config` 只公开四个允许字段，捕获安全的 `LLMRequestError` 并仅返回布尔状态；API key、base URL、model 与绝对 workspace 均不进入返回字典；
- observer：session observer 与 AuditLogWriter 对每个事件分别浅拷贝；即使 session observer 抛错，审计仍接收事件，组合异常交回 AgentHarness 转成 `observer_error`，运行仍完成；
- GREEN/回归：Task 6 配置、隔离、清理和真实构造各节点通过；`tests/test_web_runtime.py tests/test_web_sessions.py` 为 32 passed；完整 pytest 为 159 passed；下一项为 Task 7。

#### Task 6 独立审查修复（round 1，2026-08-08）

- Important I1 根因：`load_settings()` 按设计以 `os.environ` 覆盖 env file；两个缺配置测试以及其他 env-file 来源测试未清理三项进程变量，在有凭据的 shell/CI 中不具备确定性；
- 污染 RED：显式设置 `OPENAI_API_KEY`、`OPENAI_BASE_URL`、`LLM_MODEL` 后运行两项缺配置节点，稳定 `2 failed`，均为期望 False、实际 True；
- 最小测试修复：使用 `monkeypatch.delenv(..., raising=False)` 显式清理三项变量，并覆盖所有实际从测试 env file 加载 settings 的路径；production 零修改；
- 污染 GREEN：两项审查节点 `2 passed`，整个 `tests/test_web_runtime.py` 为 `9 passed`；
- 范围：仅修 I1；M1/M2 保留在 controller 最终审查清单，不扩大实现或测试范围。
- scoped re-review：I1 判定 `ADDRESSED`；污染环境 runtime 测试 9 passed，production diff 为空，新增 Critical/Important 为 0；
- 控制端复验：污染环境 9 passed、完整 pytest 159 passed；Python 3.11 compileall、Task 6 范围 diff 检查与 clean-tree 检查通过；M1/M2 继续作为 deferred Minor 供最终整分支审查分级。

### Task SP-10：WebUI Task 7 仅回环 HTTP API（2026-08-08）

- 执行边界：只新增 `web_api.py`、`web_server.py` 及对应测试并同步三份状态文档；静态资产只消费共享 `web_assets` source，没有创建 Task 8 前端、Task 9 package 配置、凭据存储、设计工件或 `REFLECTION.md`；
- RED 1 / GREEN 1：health/config 首先因 `safe_harness.web_api` 不存在而 collection error；最小冻结请求/响应、进程 token 和两条路由后节点 1 passed；
- RED 2 / GREEN 2：Host/Origin/token/OPTIONS/media type/65536-byte/unknown-field 门禁在最小实现下 10 failed；统一安全门完成后 API 文件 18 passed；
- RED 3 / GREEN 3：两种 create、get/events/audit、approval/cancel、400/404/409 与 cursor 共 13 failed；适配 `SessionManager` 并只序列化 `SessionView`/已投影事件后 33 passed；
- RED 4 / GREEN 4：index 与三类允许资产均以 404 失败；实现四文件 allowlist、resolved-root 检查、只在响应中注入 token 和固定安全头后 41 passed；
- RED 5 / GREEN 5：server 测试先因 `safe_harness.web_server` 不存在而 collection error；固定回环 server 与无 host CLI 后 2 passed；
- 自审 RED/GREEN：config 恶意额外字段与重复 JSON key 为 2 failed 后通过；CLI policy/env 未 resolve 为 1 failed 后通过；真实 socket 的 PUT/PATCH/DELETE/TRACE 为 501 HTML（4 failed，OPTIONS working control passed）后统一为 405 JSON 且日志不含 URL；
- 安全结果：token 仅内存生成且只从请求头读取，固定日志不记录 path/body/header；错误不回显请求；config 二次四字段 allowlist；HTML CSP 为批准值，token 不修改源文件；
- GREEN/回归：`tests/test_web_api.py tests/test_web_server.py` 51 passed；完整 `pytest` 210 passed；后续仍由 Task 8 提供原生双模式前端、Task 9 负责 package-data/delivery。

#### 独立安全审查修复（round 1，2026-08-08）

- systematic debugging 根因：I1/I2 位于 `HTTPMessage` 到应用请求的 adapter 边界，singleton cardinality/framing 在 dict collapse 或空 body 降级中丢失；I3 位于标准库有限 `do_*` 动态分派；I4 位于 dispatch catch 之前的 untrusted parse；I5 是 force-add 绕过 `.superpowers/sdd/.gitignore`；
- I1 RED/GREEN：恶意值后跟合法值的重复 Host/Origin/token 三项均错误返回 200；改为 `get_all` 预检后 3/3 返回固定 403 且不回显；
- I2 RED/GREEN：duplicate、`+1`、`1_0`、negative、malformed Content-Length、Transfer-Encoding、65537、short EOF、header/body slow client 共 10 项全部失败；修复后全部通过；补充 5000 位 Content-Length 确定性 handler abort RED 后以 decimal string cap 比较映射 413；
- I3 RED/GREEN：PROPFIND 与 CONNECT 均为 501 HTML；通用 `do_*` fallback 后均为无 CORS 的固定 405 JSON；
- I4 RED/GREEN：`http://[`、非字符串 header name/value、mode list 与 5000 位 JSON integer 共 5 项均抛异常；显式类型校验、mode guard、JSON ValueError 与外层解析边界后 5/5 固定 400，socket 端到端不 abort 或回显；
- I5 RED/GREEN：`git ls-files --stage` 先确认 ignored report blob 被跟踪；`git rm --cached` 后 tracked `.superpowers` 为空且本地 report 文件仍存在；
- 保留边界：token/loopback/CORS、SessionNotFound/Conflict、静态 allowlist 与 CSP 均未回退；M1/M2/M3 明确保留 deferred；review focused 75 passed，完整 pytest 234 passed。

#### 独立安全审查修复（round 2，2026-08-08）

- I2 RED/GREEN：以 `time.monotonic()` 和 `Event.wait()` 驱动 header/body 两种逐片发送，原实现因每次读取重置 socket timeout 而都返回 200；现在从 handler 进入起建立单调绝对读取 deadline，超时关闭连接，完整 body 到达后立即取消 deadline，三轮重复节点均为 2 passed；
- I3 RED/GREEN：小写 `get`/`head`/`post` 原本分别返回 200/200/201；应用门禁改为大小写敏感的精确 method token 后三者统一固定 405 JSON，通用未知 method fallback 保留，uppercase HEAD 仍为 200 且 wire body 为空；
- I4 RED/GREEN：精确 40,010-byte、20,000 层 JSON 在 direct API 抛 `RecursionError` 且 socket 连接中止；JSON parser 对该解析失败作窄捕获后 direct/socket 均返回不回显的固定 400 `invalid_request`；
- 保留边界：I1/I5 无回退，M1/M2/M3 继续 deferred；focused API/server 80 passed，完整 pytest 239 passed。

#### 独立安全审查修复（round 3，2026-08-08）

- I2-R1 RED/GREEN：确定性 paused-callback 测试让 timer callback 越过等待点、在 expiry 入口前暂停；原实现 read/cancel 后仍被 callback shutdown，虽已进入 dispatch 却得到空 wire response；现在 `reading` 在同一 lock 下原子转为 `complete` 或 `expired`，dispatch 前 cancel+join，read-complete 赢时 callback 只能无副作用退出，expiry 赢时 handler 不 dispatch；
- I2-R2 RED/GREEN：Windows header/body raw drip 均捕获 `ConnectionAbortedError`/`BrokenPipeError` traceback 与绝对 worktree 路径；handler 外层现在仅在同步状态证明本 handler deadline 已进入 `expired` 时抑制预期 `OSError`，无关 dispatch 后 `OSError` working control 仍保留 socketserver traceback；
- 稳定性与回归：竞态及两项 Windows deadline 节点连续五轮各 3 passed；API/server focused 82 passed，完整 pytest 241 passed；I1/I3/I4/I5 未回退，M1/M2/M3 未修改。
- scoped security re-review 3：I2-R1/I2-R2 均判定 `ADDRESSED`，I1/I3/I4/I5 无回退；新增 Critical/Important 为 0，Task 7 审查通过；
- 控制端复验：完整 pytest 241 passed；Python 3.11 compileall、`git diff --check decbc59..b13d2ec`、tracked `.superpowers` 为空与 clean-tree 检查均通过；M1/M2/M3 继续 deferred。

### Task SP-11：WebUI Task 8 原生双模式前端（2026-08-08）

- 执行边界：仅新增 `web_assets/index.html`、`styles.css`、`app.js` 与 `tests/test_web_assets.py`，同步状态文档；没有修改 Task 7 API、Task 9 package-data/CI、批准设计源、`REFLECTION.md` 或凭据；
- 初始视觉依据：完整读取 Task 8 brief、DESIGN、Open Design prototype/process、三档批准截图、Task 4 canonical scenarios 和 Task 7 API contract；初始提交采用批准 token/字体/密度但依 brief 实现桌面 task/timeline/approval 三列；独立审查随后确认其与批准双栏信息架构冲突，fix round 1 的人工 Option A 裁定与修复见 SP-12；
- RED/GREEN 1：HTML test 首先因 `index.html` 缺失得到预期 `FileNotFoundError`；语义化 header/main/aside/section/ol/details/pre/form controls、稳定 IDs、aria-live、原生 dialog 与唯一空 token meta 后节点通过；
- RED/GREEN 2：CSS test 首先因 `styles.css` 缺失得到预期 `FileNotFoundError`；精确 design tokens、状态文字+符号/形状+边框+颜色、初始三列/响应式布局、44px 控件、focus-visible 与 reduced-motion 后节点通过；
- RED/GREEN 3：JS test 首先因 `app.js` 缺失得到预期 `FileNotFoundError`；九个精确函数、相对 endpoint、top-level lexical token、安全 textContent 渲染、DEMO/LOCAL 状态机与 Blob 导出后节点通过；独立审查后明确真正 ES module scope 仍为 deferred M1；
- 真实行为：Chrome 151/CDP 的 DEMO 测试验证五 ID、单 cursor、ASK 暂停、二次确认/ack、批准/拒绝分支、Blob 导出与零 session API；LOCAL 测试使用真实 loopback server 验证一次性 approval POST、约 500ms `after` cadence、token header、audit GET、暂停 cancel response 时精确 `waiting for current step`、最终 cancelled、多个 API response 无 Key/绝对路径且 console exception 为 0；
- 目视 RED/GREEN：三档截图目视发现 disabled primary 在状态切换后仍短暂呈 ALLOW 绿色；computed-style 测试以 `False` RED，systematic debugging 证明 target selector 已命中但 160ms transition 产生中间色，disabled 立即切换 surface 后 GREEN；
- 实际渲染：1280 三列 `260/648/260`，768 单列 `736`，390 单列 `358` 且事件卡 `336`；三档无横向 overflow；真实键盘 Enter/Tab/Space/Escape、dialog 初始/陷阱/返回焦点、可见 focus ring、所有确定性终态、reduced-motion `1e-05s` 均通过；
- GREEN/回归：`tests/test_web_assets.py` 5 passed；`tests/test_web_assets.py tests/test_web_api.py` 54 passed；完整 pytest 246 passed；下一项为 Task 9。

### Task SP-12：WebUI Task 8 fix round 1/5（2026-08-08）

- 审查与裁定：完整读取 `task-8-review.md`、ledger、Task 8 brief、批准 DESIGN/完整 prototype、prior report，并按 receiving-code-review/systematic-debugging/TDD 执行；人工 Option A 明确批准 Open Design 的 `~292px` task/approval 组合侧栏 + 弹性 timeline 双栏覆盖 brief 的三栏语言，Task 8 未经复审前不进入 Task 9；
- I3/I4 RED：tracked Chrome test 在原提交观察到 1280=`260/648/260`、timeline event card=`526`，而权威合同要求 `292/908`、event card=`786`；修为双栏并在 820px 提前堆叠后，1280/899/821/820/769/768/390 exact width 与连续无 overflow GREEN；
- I5 RED：键盘确认批准后 active element 无 ID 且无 ring，键盘拒绝后焦点留在 hidden `reject-button`；为稳定可见 `status-output` 增加程序化焦点入口并在两条决定路径转移焦点后 GREEN；
- I1 RED：controlled delayed/out-of-order transport 实测 max concurrent events=2、restart 被旧 session-1 target/cursor 4 回写、cancel 时审批仍 enabled 并产生第二次 approval POST、cancelled 被旧响应回退 awaiting_approval、terminal 后新增 3 requests；generation、AbortController、single in-flight poll、每次 await 后 identity check、cancel interlock 和 terminal invalidation 后全部 GREEN；
- I2 RED：503 被 UI 合成为 Harness `failed`、Start 被重新启用、Retry 新建第二个 session；invalid JSON/network error 同路。独立 connection-error view 保留 server `running`、Start disabled、`重试连接` 恢复同一 session 后三类 GREEN；另以 fix-induced server-terminal-on-create RED 证明只有 session view 建立 terminal，修复后 `completed` 直接得到“执行完成”且零 event poll；
- 门禁强化：Chrome/Chromium/Edge 支持 `CHROME_PATH`、PATH 和 Windows/macOS known locations；四个核心行为 gate 缺浏览器或 Node 时明确失败，不再 skip。tracked `webui_fix_round_1_browser_check.mjs` 真实执行 production HTML/CSS/JS，仅在外部 fetch 边界提供完整可控响应；
- 目视与截图：重新生成并逐张检查 1280/768/390 pending-approval 截图；Chrome 151/CDP 分别为 `292px 908px`/`78px 786px`、`736px`/`78px 614px`、`358px`/`336px`，三档 `scrollWidth == clientWidth == innerWidth`、overflow=[]、console exception=0；
- GREEN/回归：layout+focus 2 passed；race+transport 2 passed；server-terminal focused 1 passed；assets 9 passed；assets+API 58 passed；完整 pytest 250 passed。Task 8 deferred M1 actual module scope、M2 catalog Retry 与 Task 7 deferred M2/M3 均未实现，等待 scoped re-review。

### Task SP-13：WebUI Task 8 fix round 2/5（2026-08-08）

- scoped rereview 只将 N1 评为新的 blocking Important：取消 POST 在投递前以 `TypeError` 失败后，自动 poll 得到当前代、同 session 的权威 `awaiting_approval`，但 `cancelling` 仍为 true，审批控件与再次取消均永久锁死；N2 connection card 与 N3 terminal modal/focus 维持 deferred Minor；
- strict TDD RED：新增 tracked real-Chrome `cancel-recovery` transport，原 round 1 production 得到 `cancelling=true`、approval hidden/disabled、`retryIssued=false`，测试以行为断言失败而非 driver/setup 失败；
- GREEN：cancel POST 的有效 transport catch 设置独立 `cancelRecoveryPending`；只有当前 generation/session 的后续权威非终态 view 才清除 marker 与 `cancelling`、恢复 pending approval 并启用“重试取消”，终态 view 则直接清 marker 并继续封闭全部动作；正常已投递 cancel 的非终态响应仍保持原 ownership，不提前解锁；
- 浏览器测试实际提交一次恢复后的 approval，再发起第二次 cancel；证明 max active cancel=1、cancel 持有期间 approval/重复 cancel 不新增请求、cancelled 后 700ms request delta=0。既有布局、焦点、乱序隔离、transport 非权威错误和 server terminal gates 全部保持；
- GREEN/回归：focused N1 1 passed；assets 10 passed；assets+API 59 passed；完整 pytest 251 passed。未修改 CSS/HTML、N2/N3、M1/M2、Task 7、Task 9、设计源、`REFLECTION.md` 或凭据，等待 scoped re-review。

### Task SP-14：WebUI Task 8 fix round 2 独立批准与控制端收尾（2026-08-08）

- scoped rereview 复验 N1 focused Chrome gate 为 1 passed，并以额外真实 Chrome 探针覆盖失败前未送达恢复、实际 approval、cancel retry、单 active cancel、动作互锁、正常已投递非终态取消锁、旧 generation abort 响应和 terminal 后零请求；所有断言通过且 `errors=[]`；
- 复审判定 N1 ADDRESSED、无新 Critical/Important，I1–I6 与人工 Option A 双栏合同无回退，Visual/Quality/Task 8 均 APPROVED；N2/N3/M1/M2 保持 deferred Minor，无严重度升级；
- 控制端使用项目 Python 3.14.3 虚拟环境重新运行完整 pytest：251 passed in 59.80s；系统 Python 3.11 compileall、生产与测试 runner 的 Node syntax、`git diff --check 9fce6fa..ebe9588`、跟踪范围和 `.superpowers` 未跟踪检查均通过；
- 控制端逐张查看 1280/768/390 截图，确认批准的桌面双栏、移动端 timeline-first 单栏、事件卡堆叠与无可见裁切/错序；Task 8 正式完成，下一项为 Task 9 交付配置。

### Task SP-15：WebUI Task 9 打包与交付配置（2026-08-08）

- 执行边界：仅修改包版本/entry point/package data、三份 CI workflow、交付契约测试与状态文档；未修改 Task 8 UI/API、设计源、`REFLECTION.md`、凭据或后续 Task 10–11；
- packaging RED：`test_web_assets_and_version_are_installed` 在 baseline 以 actual `0.2.0` 对 expected `0.3.0` 失败；实际 wheel test 以 `safe_coding_agent_harness-0.2.0-py3-none-any.whl` 对 expected 0.3.0 失败；
- packaging GREEN：版本改为 0.3.0，保留 `safe-harness` 并新增 `safe-harness-web`，四类共享资产成为 package data；交付测试真实 build/open/install wheel，使用 no-index target 与 import-path 断言排除 source-tree 假阳性；
- test 调试：第一次 `--no-build-isolation` build 因环境 setuptools 65.5 低于 build-system `>=68` 而无法加载 backend；按计划改用标准 `pip wheel . --no-deps` PEP 517 isolation。METADATA 使用规范 CRLF，测试从错误的 LF-only substring 改为 `splitlines()` 精确字段检查，production 无需修改；
- CI RED/GREEN：缺 GitLab 配置先失败；只增加 `unit-test` 后同一测试只因 Pages 缺失失败；Tests workflow 独立因无 wheel list 失败。Pages、GitLab 与 wheel asset gate 最小实现后完整交付文件 5 passed；
- pipeline 合同：GitLab `unit-test` 运行 pytest/demo；Pages 固定 checkout/setup/configure majors 与 upload/deploy v5，在 pytest/demo/catalog regenerate/diff 后只上传 `src/safe_harness/web_assets`；Tests build 后列出 archive 并以 `grep -F` 对四个精确路径逐项失败；无 secrets、真实 LLM 或应用网络调用；
- artifact：clean 0.3.0 wheel 为 51,213 bytes，SHA-256 `C739221055C5FCFA431A41ACC133E6D13E6BBD3AEB74A4EF8C640CCF7E3DD81E`，四项资产与两个 console scripts 均存在；Python 3.11 `-S` 隔离 no-index install/resource/CLI help smoke 通过并清理临时目录；
- 验证：catalog 重生成 diff 为空且 SHA-256 保持 `738AC6D1C84AE7F6C63EC7ACB2CBAC2911532EDF7A4F45B99BFD7E83C6120B22`；机制演示 `PASS`；交付契约 5 passed；最终精确树完整 pytest 256 passed in 80.85s；Python 3.11 compileall 通过；
- 基线波动：production edit 前完整 pytest 首次得到 250 passed、1 failed，Task 8 Node 在最终 `Browser.close` 报 exit 13 / unsettled top-level await；focused 立即重跑为 1 passed，最终全套也未复现。本任务未修改该 runner，并把波动保留给独立评审；
- 状态：实现者本地验证完成但 Task 9 仍待独立规格/质量评审；尚无 GitLab hosted job、GitHub Pages deployment 或公网 URL 通过记录，不能声称已发布。

### Task SP-16：WebUI Task 9 review fix round 1/5（2026-08-08）

- review reception：完整读取 Task 9 review 与 ledger；确认 I1 成立——GitLab job 的 `python:3.11-slim` 只安装 `.[dev]`，而 full pytest 无条件要求 `node` 与 Chrome/Chromium/Edge，故 demo 不可达；M1/M2/M3 明确保留 deferred 且未修改；
- 额外容器边界：现有 Chrome launch 没有 `--no-sandbox`，GitLab Docker job 默认 root；仅安装 Chromium 仍不足。为保留原安全 runner 与 non-skippable gate，fix 在 root apt/pip 后以 `gosu nobody` 运行 pytest/demo；
- strict RED：先新增交付 contract，要求 apt install line 精确包含 `nodejs`、`chromium`、`gosu`，apt cleanup、non-root HOME/chown 及 provisioning→pytest→demo 顺序；原 `36ef1b9` 以缺少 runtime provisioning 失败（1 failed in 0.11s）；
- GREEN：`.gitlab-ci.yml` 保持 `unit-test`、`python:3.11-slim`、完整 pytest 在 demo 前；新增 apt update/install/cleanup、`nobody` HOME/check-out ownership，以及两条 `gosu nobody` 命令；focused 节点 1 passed in 0.02s，交付文件 6 passed in 7.88s；
- runtime-path 检查：现有 Python discovery 精确包含 `chromium`，Node discovery 使用 `shutil.which("node")`；未修改 Task 8、未 skip/xfail 浏览器测试、未加入凭据/真实 LLM/应用网络；
- 回归：完整 pytest 257 passed in 67.71s；deterministic mechanism demo `PASS`；Python 3.11 compileall 通过；
- 限制：本机无 Docker，无法实际拉起 `python:3.11-slim` 或声称 GitLab hosted 成功；Task 9 fix round 1 等待 scoped re-review，Task 10 仍未开始。

### Task SP-17：WebUI Task 9 review fix round 2/5（2026-08-08）

- review reception：完整读取第一轮 scoped re-review 与 ledger；确认唯一残余 I1 成立——Debian `chromium` 只推荐独立 `chromium-sandbox`，而 `--no-install-recommends` 会排除推荐包；既有 Node/Chromium、non-root HOME/ownership、`gosu` 与 pytest→demo 顺序均保持批准，M1/M2/M3 继续 deferred；
- strict RED：先强化 `test_gitlab_unit_test_provisions_browser_runtimes_before_pytest` 的显式 package-set contract；原 `4f06134` 得到 `missing explicit browser runtime packages: ['chromium-sandbox']`，`1 failed in 0.11s`；
- 最小 GREEN：仅在 `.gitlab-ci.yml` apt install line 加入 `chromium-sandbox`；保留 `--no-install-recommends`、sandboxed Chromium 和 `gosu nobody`，未添加 `--no-sandbox`，未修改 Task 8；focused 节点 `1 passed in 0.01s`，交付文件 `6 passed in 7.25s`；
- 回归：完整 pytest `257 passed in 65.39s`；deterministic mechanism demo `PASS`；Python 3.11 compileall 通过；
- 范围与限制：未修改 M1 wheel grep、M2 Browser.close、M3 README 或后续 Task 10；本机无 Docker，未运行 `python:3.11-slim` container/hosted GitLab，因此只声明本地配置与回归证据，Task 9 等待 scoped re-review。

### Task SP-18：WebUI Task 9 fix round 2 独立批准与控制端收尾（2026-08-08）

- scoped rereview 通过 Debian trixie package relationship 与 in-memory removal mutation 确认显式 `chromium-sandbox` 修复有效；focused delivery 为 6 passed，I1 ADDRESSED，无新 Critical/Important，Task 9 APPROVED；
- 既有 `node`/`chromium` discovery、root apt/pip、non-root `gosu nobody`、HOME/checkout ownership、pytest→demo 顺序及无 `--no-sandbox` 边界保持；M1/M2/M3 无严重度升级并继续 deferred；
- 控制端用项目 Python 3.14.3 虚拟环境重新运行完整 pytest：257 passed in 67.97s；机制演示 PASS；系统 Python 3.11 compileall、场景重生成 diff、Task 9 range diff、跟踪 `.superpowers`/wheel/build 产物检查均通过；
- Task 9 仅标记本地打包/交付配置批准；未运行 Docker、GitLab hosted job、Pages deployment 或公网 URL，远端成功仍待人工授权推送后的 Task 11 证据。下一项为 Task 10。

### Task SP-19：WebUI Task 10 本地端到端集成验证（2026-08-08）

- 执行边界：只新增 `tests/test_web_integration.py`、同步三份状态文档并保留 ignored implementer report；未修改 production、设计源、`REFLECTION.md`、凭据、CI 或 Task 11 文件；
- repair 首次运行事实：bare `python` 指向无 pytest 的 MSYS Python，未收集测试，属于解释器选择错误而非 RED；项目 venv 的第一次行为运行在原 production baseline 上 `1 passed in 1.09s`，所以按 brief 记为 characterization coverage，不伪造 RED；
- repair 合同：真实 `WebApplication`/`SessionManager`/`LocalRuntimeFactory` 使用 temp workspace/policy/missing env，从实际 index HTML 解析 injected token，鉴权 POST `test-repair` 后以 cursor 轮询得到 `run_tests false -> read_file -> write_file -> run_tests true -> finished completed`；序号连续且外层 sentinel 不变；初始“无绝对路径”断言只排除外层 `tmp_path`，没有检查真实 demo runtime 路径；
- approval 首次运行：批准节点 `1 passed in 0.15s`、拒绝节点 `1 passed in 0.21s`，均未改 production；每个分支使用全新 app/manager/runtime，决定前无 `tool_result`，批准后恰好一个结果并完成，拒绝后 `approval_rejected`/denied 且无工具结果；
- cancellation/failure 首次运行：活动工具步骤取消节点 `1 passed in 0.11s`，经鉴权 cancel 后释放工具并在下一 Harness 边界得到 cancelled；throwing LLM 节点 `1 passed in 0.11s`，得到 failed 与单一固定、有界 ERROR。初始 exactly-once close 断言没有先 join worker，独立审查因此不接受其 cleanup 证明；
- 初始稳定性：polling 使用单调 5 秒 deadline 与 10ms condition checks，terminal view 后再做 cursor drain，但没有等待 worker/close completion。初始 focused integration 为 `5 passed in 1.07s`；当时未发现 adapter RED，随后独立审查实际发现 I1 production 投影缺陷与 I2 测试同步缺陷；
- 完整验证：最终精确树 pytest `262 passed in 70.29s`；deterministic mechanism demo `PASS`；Python 3.11 compileall 通过；canonical catalog 重生成 diff 为空且 SHA-256 保持 `738AC6D1C84AE7F6C63EC7ACB2CBAC2911532EDF7A4F45B99BFD7E83C6120B22`；
- clean wheel：从不存在的干净 `dist/` 构建 `safe_coding_agent_harness-0.3.0-py3-none-any.whl`，51,213 bytes，SHA-256 `0E525D37E4E6163255236008E1366CB907D9AFED37BC111AC544263A02326C97`；全新 Python 3.11 OS-temp venv no-index/no-deps 安装后版本为 0.3.0，Web CLI help 成功，安装的 index asset 为 True；临时目录先解析与列出后删除，最终 `Test-Path=False`；
- 状态：Task 10 初始实现提交 `aa37909` 后独立评审判定 NOT APPROVED；两项 Important 进入 fix round 1，Task 11、远端 GitLab/Pages/public URL、deferred Minors 与整分支审查仍未执行或声明完成。

### Task SP-20：WebUI Task 10 review fix round 1/5（2026-08-08）

- review reception：初审两项 Important 均成立。I1 的真实 repair stdout 包含 isolated demo runtime 的绝对 `rootdir`，而初始测试只排除外层 pytest `tmp_path`；I2 的 SessionManager worker 先发布 terminal、随后才 close，初始 API poll 可在 cleanup 前返回。Minor distinctive write-payload string assertion按指令 deferred；
- I1 integration RED：新断言从真实鉴权 stream 的 stdout/stderr 提取 `rootdir:`，以 `PurePosixPath` 与 `PureWindowsPath` 独立分类；baseline 两次 pytest 均返回随机 `C:\...\safe-harness-test-repair-*`，focused 节点 `1 failed`；
- I1 projection RED/GREEN：Windows/POSIX/UNC 的 stdout/stderr 四项先 `4 failed`；最小 production 修复复用既有 absolute-path boundary scanner，在中央 tool-output projection 中只把命中位置至该行结尾替换为 `[REDACTED]`，保留安全前缀、相对路径行与换行，四项及真实 integration 均通过；
- bounded RED/GREEN：路径替换可能把精确 8000 字符输出扩为 8009，新节点先失败；在 replacement 后再次施加 `MAX_WEB_TEXT_CHARS` 后通过，秘密脱敏与确定性序列化上限保持；
- I2 deterministic RED/GREEN：runtime close 由 Event barrier 阻塞时，baseline terminal poll 返回且 `wait_called=False`；helper 现于同一单调 deadline 内调用 manager wait/join、核对 settled status、断言命名 worker 不存活，awaiting approval 也先 join initial worker。cancel/failure 在 close 次数旁显式重复 no-worker 断言；未修改 production lifecycle ordering；
- focused 回归：关键七节点 7 passed；`tests/test_web_events.py tests/test_web_sessions.py tests/test_web_integration.py` 为 99 passed；integration 为 6 passed；最终精确树 full pytest `268 passed in 70.09s`；
- 状态：fix round 1 本地实现完成，等待 scoped re-review。未修改 Minor、SessionManager production、设计源、`REFLECTION.md`、凭据、CI 或 Task 11；未执行或声明任何远端动作。

### Task SP-21：WebUI Task 10 review fix round 2/5（2026-08-08）

- scoped rereview：I2 cleanup 判定 ADDRESSED，本轮保持其 bounded wait/no-worker 合同；I1 仍为 Important OPEN，reviewer 精确证明 ANSI、反引号、`#` 与 ANSI+UNC 前缀可绕过 round 1 command-style boundary；另发现安全 HTTPS 被投影为 `https:[REDACTED]` 的 fix-induced Minor；
- TDD RED：四个 reviewer leak probes、HTTPS 保留和混合多路径/CRLF/secret 合同在 baseline `0b60bb7` 上为 `6 failed, 1 passed`；安全 ANSI/相对路径 working control 直接通过。根因定位为 `_safe_output` 错误复用 `_absolute_path_start`；
- GREEN：仅修改中央 `web_events.py` 的 stdout/stderr 路径投影，新增独立 display-stream scanner；保留 ANSI CSI、HTTP(S)、相对路径、wrapper、前后文、CRLF 与秘密脱敏，绝对 POSIX/drive/rooted/UNC span 替换为 `[REDACTED]`，最后继续限制 8000 字符；command-target 行为与 SessionManager production 均未改；
- mutation/adversarial：临时删除 ANSI boundary 为 `1 failed, 4 passed`，删除 URL exemption 为 `2 failed, 1 passed`，删除 backtick terminator 为 `2 failed, 4 passed`；均立即恢复，fresh reviewer/adversarial/command/I2 cleanup gate 为 `42 passed`；
- 验证：相关 projection/session/integration `107 passed in 3.23s`，integration `6 passed in 1.10s`，最终精确树 `276 passed in 90.23s`；deterministic mechanism demo PASS、Python 3.11 compileall exit 0、catalog regenerate/no-diff exit 0；
- 状态：fix round 2 本地实现完成，等待第二次 scoped re-review。原 distinctive write-payload Minor 继续 deferred；未修改 I2 production lifecycle、设计源、`REFLECTION.md`、凭据、CI、demo 或 Task 11，未执行远端动作。

### Task SP-22：WebUI Task 10 review fix round 3/5（2026-08-09）

- scoped rereview：I2 cleanup 与 direct POSIX/drive/rooted/UNC、ANSI/反引号/`#`、多 span/CRLF、secret-first、8000 上限和 command scanner 均保持；唯一 Important I1 是 round 2 的 whole-token HTTP(S) exemption 会吞掉 query/fragment 或 wrapper 后的 clear local path；原 distinctive write-payload Minor 继续 deferred；
- 系统化根因：`_SAFE_WEB_URL_RE` 匹配至空白/ESC 后一次跳过整个 token，导致 query/fragment 内的 drive/rooted-Windows/UNC 和紧随反引号的 drive path 从未返回 outer output scanner；
- genuine RED：保留新增测试、仅临时恢复 `5678132` 的 URL exemption 后，四个精确 reviewer bypass 与 combined multi-parameter/wrapper case 为 `5 failed`，三项 ordinary remote URL path/query/fragment working controls 为 `3 passed`；立即恢复 fix 后同组 `8 passed`；
- 最小 GREEN：URL regex 只在明确 output wrapper 前结束；对仍属于 URL token 的内容只识别 clear drive、rooted-Windows 与 UNC 起点，并在 `&/#/?` 或 closing wrapper 结束当前替换，以保留普通 HTTP(S) path/query/fragment、相对输出和多个参数；command-target scanner、SessionManager 与 integration lifecycle 未改；
- focused/relevant：`tests/test_web_events.py` 为 `86 passed`；exact repair + I2 cleanup 为 `2 passed in 0.92s`；projection/session/integration 为 `115 passed in 2.38s`；机制演示 PASS、Python 3.11 compileall exit 0、canonical catalog regenerate/no-diff exit 0；
- full pytest：一次完整、未跳过的 sandbox run 在 `58.90s` 内结束，结果为 `276 passed, 8 failed`。其中一项 wheel contract 因 build isolation 尝试联网获取 setuptools 而被 sandbox 拒绝，七项真实 Chromium gate 均在 `Runtime.enable` 前以 process exit 13 结束；repo-local TEMP 单节点复现仍为 exit 13，确认不是 pytest temp 路径或本轮两文件 diff。未弱化或跳过这些门禁，也不声称完整 pytest GREEN；除该 full-pytest 内嵌 contract 外，按本 fix round 指令未另行运行 standalone wheel build；
- 状态：fix round 3 code/docs 已完成本地范围验证，Task 10 仍待第三次 scoped re-review，且最终全套 GREEN 需在允许 Chromium 启动并具备离线 build dependencies 的环境补跑。未修改 `REFLECTION.md`、设计源、CI、凭据或 Task 11，未执行远端动作。

### Task SP-23：WebUI Task 10 第三次复审批准与控制端收尾（2026-08-09）

- scoped re-review 3：I1 判定 ADDRESSED，四个 URL local-path bypass、多参数/wrapper、连续 ANSI、CRLF、truncation 与 ordinary remote URL 均通过独立探针；I2 cleanup barrier 与真实 repair 节点 `2 passed` 且本轮无 lifecycle 改动；无新 Critical/Important，Task 10 APPROVED；
- 新 Minor：nested safe URL query/fragment 值中的 `https://` 可能被末尾 `p:/` 误识别为 drive path 并部分删除；这是输出保真度损失，不是路径泄露。该项与原 distinctive write-payload assertion Minor 一并交 Task 11/whole-branch review；
- 控制端完整复验：沙箱外完整 pytest `284 passed in 84.84s`，证明先前 1 项 wheel isolation 与 7 项 Chromium exit-13 均为受限沙箱环境失败；deterministic mechanism demo `PASS`；显式 Python 3.11.7 compileall、canonical catalog regenerate/no-diff、`git diff --check 88f08bc..HEAD`、跟踪 `.superpowers`/wheel/build 产物检查均通过；
- 提交链：初始 `aa37909`；fix round 1 `0b60bb7`；fix round 2 `5678132`；fix round 3 `e9a7a16`。Task 10 完成并批准；未推送，未运行 hosted GitLab/Pages deployment 或验证公网 URL；下一项为 Task 11。

## 9. WebUI Task 1–11 证据索引（2026-08-10）

本索引只汇总前文、Task reports、review reports、ledger 和 Git 历史已经保存的 durable evidence。Task 1–10 的 implementer/reviewer runtime agent ID 没有统一持久化，所以下表只记录“fresh bounded implementer / independent reviewer”角色，不补造姓名或 ID；同理，除明确记录者外，不把 TDD/review 流程倒推为某次无法核验的 skill invocation。

| Task | 技能/子代理证据 | RED/GREEN 与验证 | review / 人工修改 | commit |
| --- | --- | --- | --- | --- |
| 1 | `using-git-worktrees`/Open Design 流程；fresh bounded implementer + independent reviewer。`design-brief`、`frontend-design`、`design-review` 的 verification-only 执行是 user-reported，未提供 run ID。 | 无 production behavior TDD RED；文件/token/秘密合同审计与 `python -m pytest -q` 44 passed。 | 独立 review PASS；用户人工检查审批交互并批准 1280/768/390 视觉基线。 | `b3d8532`；bookkeeping `5120698` |
| Gate | Claude Code 2.1.92，不是 Codex subagent。 | 未登录，未读规格、未提问、未运行测试、无 diff；控制端前置基线 44 passed 不归因于 Claude。 | 用户明确 waiver；unsatisfied/waived—not passed。 | waiver docs `3e862b1` |
| 2 | Subagent-Driven execution；fresh bounded implementer + independent spec/quality review roles；exact runtime IDs 未记录。 | Durable command: `python -m pytest tests/test_web_cancellation.py::test_cancellation_stops_before_the_next_llm_decision -v`（RED 后同命令 GREEN）；final durable gate `python -m pytest tests/test_web_cancellation.py tests/test_harness.py tests/test_memory.py -q`，focused 22、full 52 passed。 | 初审补足终态/持久化 invariants，scoped re-review APPROVED；无人工代码修改记录。 | `9a2cc32`、`b62104d` |
| 3 | Subagent-Driven/TDD；fresh implementer + 三轮 independent review roles。 | Durable command: `python -m pytest tests/test_web_events.py -q`；import/bool/entry/pending 与三轮 adversarial path RED/GREEN，最终 event 65、full 117 passed。 | 第三轮 scoped re-review APPROVED；无人工代码修改记录。 | `cb2176f`、`0569577`、`8aaaa4a`、`faf032e` |
| 4 | Subagent-Driven/TDD；fresh implementer + independent reviewers。 | Durable command: `.\.venv\bin\python.exe -m pytest tests/test_web_scenarios.py -v`（behavior RED/GREEN）；module/behavior/determinism/catalog 后 review canonical-byte/runtime probes，focused 11、full 127 passed。 | I1/I2 由用户 Option A 作 scope ruling，I3/I4 addressed，APPROVED。 | `57b2171`、`11fa7b3`；bookkeeping `d2e5fbd` |
| 5 | Subagent-Driven/TDD；fresh implementer + 两轮 independent review roles。 | Durable command: `.\.venv\bin\python.exe -m pytest tests/test_web_sessions.py -q`；import/conflict/retention/approval/cancel/failure/close RED/GREEN，review concurrency/start-failure RED/GREEN，full 150 passed。 | 第二轮 scoped re-review APPROVED；无人工代码修改记录。 | `8eda620`、`8960424`、`8f6fc72`；bookkeeping `db2f371` |
| 6 | Subagent-Driven/TDD；fresh implementer + independent reviewer。 | Durable command: `.\.venv\bin\python.exe -m pytest tests/test_web_runtime.py tests/test_web_sessions.py -q`；config/scripted/real factory RED/GREEN，污染环境 `2 failed -> 2 passed`，full 159 passed。 | scoped re-review APPROVED；四类直接回归 coverage Minor deferred。 | `24c77df`、`12e65f9`；bookkeeping `decbc59` |
| 7 | Subagent-Driven/TDD；fresh implementer + 三轮 independent security review roles。 | Durable command: `python -m pytest tests/test_web_api.py tests/test_web_server.py -q`；API/server import、security gate、routes、static、socket 及 framing/deadline/method/JSON/竞态 RED/GREEN，full 241 passed。 | 第三轮 scoped security re-review APPROVED；M1/M2/M3 deferred。 | `223dda0`、`4ec7d67`、`b9e34cb`、`b13d2ec`；bookkeeping `9fce6fa` |
| 8 | Subagent-Driven/TDD；fix entries explicitly record receiving-review/systematic-debugging flow；fresh implementer/review roles。 | Durable command: `pytest -q tests/test_web_assets.py::test_fix_round_one_browser_regressions_cover_exact_responsive_layout`（RED 后 GREEN）；HTML/CSS/JS missing-file、real-Chrome focus/lifecycle/transport/cancel-recovery RED/GREEN，full 251 passed。 | 用户 Option A 裁定批准双栏优先于冲突 brief；second re-review Visual/Quality/Task APPROVED；M1/M2/N2/N3 deferred。 | `26b8892`、`cc9ce63`、`ebe9588`；bookkeeping `498ad12` |
| 9 | Subagent-Driven/TDD + review-fix flow；fresh implementer/review roles。 | Durable commands: `.\.venv\bin\python.exe -m pytest tests/test_delivery_config.py -q`; `.\.venv\bin\python.exe -m pip wheel . --no-deps --wheel-dir dist`；version/wheel/GitLab/Pages/workflow RED/GREEN，full 257 passed。 | second scoped re-review APPROVED locally；README version Minor交 Task 11，wheel shell/Browser.close Minors deferred；无 hosted claim。 | `36ef1b9`、`4f06134`、`e21687a`；bookkeeping `88f08bc` |
| 10 | Subagent-Driven integration/review-fix flow；fresh roles；round 3 takeover审计保留改动而未丢弃。 | Initial five nodes were characterization PASS; durable round-3 command: `.\.venv\bin\python.exe -m pytest tests/test_web_events.py::test_project_event_redacts_clear_local_paths_in_or_after_urls tests/test_web_events.py::test_project_event_preserves_ordinary_remote_url_material tests/test_web_events.py::test_project_event_redacts_multiple_local_url_values_and_wrapped_paths -q`，`5 failed, 3 passed -> 8 passed`；最终控制端 full 284 passed。 | third scoped re-review APPROVED；payload-string assertion 与 nested safe-URL fidelity deferred；无人工代码修改记录。 | `aa37909`、`0b60bb7`、`5678132`、`e9a7a16`；bookkeeping `09d3777` |
| 11 | Fresh bounded documentation implementer；durable evidence has no named skill invocation, so none is claimed. | 文档 contract `0/17 -> 17/17`，diff/tracking/credential audits 通过；binding controller verification on `b2dba39`: 284 passed in 92.00s, demo/3.11.7 compileall/catalog PASS, clean wheel smoke PASS. This is not production TDD. | scoped re-review APPROVED：3 Important ADDRESSED、无新 Critical/Important；Task 11 local scope complete. whole-branch/branch-finishing/PR/remote CI/Pages/public URL 与学生 REFLECTION 仍 pending。 | `b2dba39`；fixes `4479f8f`、`d7b0b9c`、`a3b3aa5` |

### Task SP-24：WebUI Task 11 本地文档与交付准备（2026-08-10）

- 基线/分支：`feature/webui`，`09d3777c2a47e05280621f17aa6ee11c4aa4dbc0`，开始时工作树干净；
- 文件边界：只修改 `README.md`、`docs/PLAN.md`、`docs/SPEC_PROCESS.md`、`docs/AGENT_LOG.md`、`docs/COLD_START_VALIDATION.md`、`docs/DELIVERABLES.md`、`docs/PROJECT_STATUS.md`；production/CI/tests 与 `docs/REFLECTION.md` 不改；
- cold-start：补录 exact prompt、Claude Code 2.1.92、未登录、questions/interpretations/diff/commit 均未记录或无、用户 waiver 与 `3e862b1` before/after；继续标为 unsatisfied/waived—not passed；
- 交付边界：Pages 预期地址为 `https://mikasa-79.github.io/safe-coding-agent-harness/`，但未部署/未验证；本任务不产生 remote commit/run/URL 证据；
- deferred 输入：Task 6/7/8/9 全部未决 Minor 与 Task 10 distinctive payload-string assertion/nested safe-URL fidelity 已进入 README、DELIVERABLES、PLAN 和 PROJECT_STATUS 的 known-limits/whole-branch review 清单；Task 9 README 版本 Minor 已修正；
- 文档 audit：pre-edit `0 passed, 17 failed`，修改后同一检查 `17 passed, 0 failed`；`git diff --check` 通过，只有七份允许文档变化，`REFLECTION.md` diff 为空；
- fresh pytest 事实：bare `python -m pytest -q` 解析到系统 MSYS2 Python 3.14.3 并以 `No module named pytest` 结束；改用 `.\.venv\bin\python.exe` 的 full run 在 182 秒命令超时前输出大量 setup errors，未得到 summary；focused `tests/test_harness.py -x -vv` 将首个错误定位为共享 `pytest-of-37612` temp root 的 `PermissionError`；unique OS-temp focused probe 后续被中断且无可用输出。未将这些结果记为 GREEN；
- wheel：本轮未重建、未 smoke。存在的 ignored wheel 是 2026-08-08 Task 10 产物 `safe_coding_agent_harness-0.3.0-py3-none-any.whl`，51,213 bytes，SHA-256 `0E525D37E4E6163255236008E1366CB907D9AFED37BC111AC544263A02326C97`；只作 provenance 识别，不当作 Task 11 fresh evidence；
- hygiene：tracked `.env`/`.env.local`/`.venv`/`.safe-harness`/`dist` 均为 none；scoped credential regex 三处命中均为 `tests/test_web_events.py` 的 intentional fake fixture，用于证明浏览器投影丢弃 authorization；为防止 scan 自指，本日志不重复 token-shaped fixture literal；
- 实施顺序：先完成本地文档、bounded audit/verification attempts 与 `b2dba39` implementation commit；控制端已完成 binding runtime/wheel verification，随后才生成 formal Task 11 review package 与 whole-branch review，任何修复另行提交。

### Task SP-25：Task 11 evidence reconciliation fix round 1（2026-08-11）

- 初始 review 的三项 Important 均为 documentation evidence reconciliation：post-commit verification/wheel 仍陈旧、Task 2–10 command traceability 过度摘要、以及文档复写 token-shaped fake fixture 导致 credential scan 自指；
- `b2dba39` 的 binding evidence 已回填：`284 passed in 92.00s`、demo PASS、Python 3.11.7 compileall PASS、catalog no-diff PASS；clean-smoke temporary wheel 为 51,965 bytes，SHA-256 `FDB3F30F02C884AED76BEBB387AB4DE824DC8287A3B41889B4CBFC8E20CFE841`，installed 0.3.0/Web help exit 0/index asset true/cleanup true；该临时 wheel 已清理，不是当前 `dist/` 文件；
- detailed smoke boundary：首次 piped-help 尝试因 broken-pipe 行为不计入，随后的 unpiped clean rerun 才是 PASS；2026-08-11 unchanged-commit supplementary controller check 为 `284 passed in 80.18s` 和 demo PASS，不替代 binding run；
- Task 2–10 使用 task reports 中实际留存的命令；若没有 durable skill invocation 则明确为 unavailable，不从流程描述倒推；Task 11 不再宣称 `verification-before-completion` skill；
- Task 11 brief credential command 的实际 scoped count 为 3 个 intentional test-fixture matches，未识别真实凭据；不在任何文档重现 token-shaped fixture literal。whole-branch/remote review 状态保持 pending。

### Task SP-26：Task 11 scoped re-review approval bookkeeping（2026-08-11）

- scoped re-review verdict：三个 Important 全部 ADDRESSED，无新 Critical/Important；Task 11 local documentation/evidence scope APPROVED。fix commit 链为 `4479f8f`、`d7b0b9c`、`a3b3aa5`；
- technical reconsideration：历史 plan 的两个未改示例虽含 bare token-shaped fake literal，但位于七份文档 fix-diff 外且不匹配 Task 11 brief 的精确 regex；它们是 out-of-scope historical context，不推翻本轮 credential finding 的修复；
- exact credential regex 返回 3 个 intentional `tests/test_web_events.py` fixtures。whole-branch review、branch finishing、PR/merge、hosted CI/GitLab/Pages/public URL 与学生最终 `REFLECTION.md` 继续 pending。

## 10. Whole-branch stage 1 acceptance evidence reconciliation（2026-08-11）

- stage 1 review 的三项 Important 均为文档/产物证据一致性，不涉及 production 行为：review 时发现的 `dist/` wheel 是早于安全修复的 51,213-byte artifact，故在验证其解析路径位于本 worktree `dist/` 后只删除该文件；删除后路径不存在。
- `FDB3F30F02C884AED76BEBB387AB4DE824DC8287A3B41889B4CBFC8E20CFE841` 与 51,965 bytes 保留为 Task 11 clean-smoke 的历史临时证据，已在 smoke 后清理，绝不再指称为当前 `dist/` 文件或正式发布物；使用者必须从 reviewed HEAD 重建。
- `SPEC.md` 追加 dated post-implementation amendment，细粒度 plan 追加 immutable-snapshot/checkbox 语义说明。stage 2/final review、branch finishing、remote CI/Pages/public URL、OS-backed credential store、formal publication、waived-unsatisfied cold start 与学生 `REFLECTION.md` 继续 pending。

## 24. Whole-branch final technical fix wave（2026-08-11）

- Binding stage-2 findings: browser projection still exposed absolute paths through real missing-file summaries, parse reasons, backtick/ANSI command targets, and POSIX URL query/fragment values; session status could become terminal before `RuntimeHandle.close()` settled.
- Systematic reproduction confirmed every path on unchanged production. The close-barrier probe observed `completed` while close was blocked, admitted a second session, and changed the first visible status to `failed` after a controlled close failure.
- Genuine RED was captured before production edits: Web-event regressions `5 failed, 86 deselected`; SessionManager cleanup regressions `6 failed, 23 deselected`; real API/audit regressions `3 failed, 5 deselected`. The failures were the named missing behaviors, not collection or fixture errors.
- Minimal projection fix: every allowlisted browser-visible string now follows secret redaction -> absolute-path/URL-value scrubbing -> final 8000-character bound. Backticks and ANSI CSI transitions are command boundaries. HTTP(S) authority/pathnames remain visible while clear absolute POSIX/drive/rooted/UNC query or fragment values redact; relative commands/paths, encoded/relative URL parameters, ANSI formatting, CRLF, and wrappers remain covered.
- Minimal lifecycle fix: records have internal `active`/`finalizing`/`terminal` ownership plus a pending terminal status and cleanup completion event. Finalizing remains publicly nonterminal (`running`), blocks new sessions, and is included by `wait()`. The final status is published once after close, with close failure publishing `failed` as the first terminal view. Initial workers, continuation workers, approval denial, approval-pause cancellation, worker-start failures, and existing approval/cancel races share this path.
- GREEN: Web events `91 passed`; new lifecycle nodes `6 passed`; all SessionManager tests `29 passed`; new API/audit nodes `3 passed`; focused event/session/integration/API `177 passed in 3.50s`; first full browser-inclusive suite `297 passed in 72.14s`. Deterministic demo PASS, explicit Python 3.11 compileall PASS, canonical catalog regenerate/no-diff PASS, and `git diff --check` PASS.
- Final exact-tree rerun after the required status/report update: browser-inclusive pytest `297 passed in 65.52s`; deterministic demo PASS; explicit Python 3.11 compileall PASS; canonical catalog regenerate/no-diff PASS.
- Production/test commit: `5609f0a` (`fix: harden Web projection and cleanup lifecycle`). Scope is only `web_events.py`, `web_sessions.py`, three adjacent Web test files, this required status documentation, and the final technical fix report. No design source, CI, credentials, `REFLECTION.md`, remote, push, PR, or deployment action was changed or claimed.
- One scoped final re-review remains pending. Hosted CI/GitLab/Pages/public URL, formal package publication, OS-backed credential storage, the waived-unsatisfied cold start, branch finishing, and the student-owned reflection remain pending exactly as previously disclosed.

## 25. Whole-branch final technical path fix wave 2（2026-08-14）

- Human authorization was a bounded process exception for only the residual clear POSIX path leak inside HTTP(S) query/fragment values when the path is preceded by punctuation wrappers. Baseline was clean `3251b1371dce0f0b9740faba786d50fee5209482`; no lifecycle, frontend, CI, dependency, or deferred-Minor scope was opened.
- Root-cause probe reproduced `https://example.test/#path=(/home/alice/workspace)` unchanged. `_SAFE_WEB_URL_RE` consumed the complete URL before the outer display scanner could inspect the slash; `_is_url_component_value_start()` then rejected it because `(` was neither the component start nor one of its former `=`, `&`, `;` predecessors.
- Genuine RED preceded production changes. The focused command selecting six direct query/fragment cases (`(`, `[`, `{`) plus one authenticated WebApplication `/events` and `/audit` case returned `7 failed, 99 deselected in 2.54s`; every failure retained the hand-written distinctive POSIX path/root.
- Minimal GREEN in `src/safe_harness/web_events.py` keeps the query/fragment membership check and reuses the existing visible output-boundary predicate for the slash predecessor. Scheme, authority, remote pathname, ordinary parameter/fragment text, direct POSIX values, Windows/UNC handling, nested-safe-URL fidelity behavior, ANSI/wrapper/CRLF handling, secret-first/post-replacement 8000 cap, and the command scanner remain unchanged outside that one decision.
- Added tests are limited to `tests/test_web_events.py` and `tests/test_web_integration.py`; they use literal expected strings and the real projector. The integration node extracts the injected capability token, creates a real Harness session through authenticated WebApplication requests, then serializes fresh complete `/events?after=0` and `/audit` responses separately and proves the distinctive root is absent from both.
- GREEN evidence: focused `7 passed, 99 deselected in 0.17s`; full Web events `97 passed in 0.23s`; related events/sessions/integration/API `184 passed in 4.58s`; browser-inclusive full suite on the final production/test tree `304 passed in 71.99s`; required-status documentation tree rerun `304 passed in 74.21s`. Deterministic mechanism demo PASS, explicit Python 3.11.7 compileall PASS, canonical catalog regenerate/no-diff PASS, and `git diff --check` PASS.
- Production/test commit is `ec6db96` (`fix: redact wrapped POSIX URL values`). The independent report `.superpowers/sdd/2026-08-05-webui-implementation/final-path-fix2-rereview.md` reviewed `3251b13..afe8809`, judged the original residual ADDRESSED, found no new Critical/Important breakage, and returned the total verdict `All findings addressed, no new Critical/Important breakage`.
- Fresh controller closeout on the approved tree: full browser-inclusive pytest `304 passed in 73.65s` (exit 0); deterministic mechanism demo PASS; `py -3.11 --version` reported Python 3.11.7 and compileall exited 0; canonical catalog regenerate/no-diff and `git diff --check` exited 0. The feature worktree was clean before this bookkeeping; `.superpowers`/`dist`/`build`/wheel artifacts were untracked, `docs/REFLECTION.md` had no diff, and the secret-pattern scan identified only known intentional fake test fixtures.
- Controller clean-wheel smoke used a temporary `safe_coding_agent_harness-0.3.0-py3-none-any.whl`, 52,349 bytes, SHA-256 `A74D5F9DDD95878DEA96CA7D3823E4F8DB2DF73A63EC3AAA697E170EFD1831A0`. A fresh Python 3.11 venv installed it with `--no-index --no-deps`; installed version was 0.3.0, installed index asset was `True`, and `safe-harness-web --help` exited 0. The parent-directory/prefix-validated temporary tree was removed with `TEMP_CLEANED=True`; this is historical verification evidence, not a current `dist` file or publication artifact.
- This second fix wave existed only because the user explicitly authorized the bounded exception on 2026-08-14. No push, PR, merge, deployment, hosted CI/Pages/public-URL action, package publication, credential-store work, or `docs/REFLECTION.md` edit occurred.

## 26. 中文确定性场景与公网交付（2026-08-14）

- 在 `fix/chinese-demo-scenarios` 上以真实目录/Chromium 合同取得 `2 failed -> 2 passed`，将五个公开场景的 task/purpose/summary/reason 与可见时间线标签中文化，同时保持 machine-readable scenario/event/action/status/decision 和 audit JSON 合同不变；最终本地完整 pytest 为 `305 passed in 75.13s`。
- 实现提交 `d2bb0c8`、文档提交 `1a5f11a` 经 PR #6 合并为 `9111e0a7`。PR-event Tests 首次通过；branch push 与 merged-main Tests 各有一次 Chrome DevTools 30 秒启动瞬态，均为 `1 failed, 304 passed`，一次有界 failed-job rerun在同一 SHA 上通过，未发生代码变更或门禁放宽。
- Pages run `31780065984` 的 test-and-build/deploy 成功；公网 `scenarios.json` 与 `app.js` 返回 HTTP 200，并确认中文任务、用途、事件序号、治理决策和动作标签已发布。GitHub App 写操作因 integration 403 回退到已认证 `gh` CLI，未扩大凭据或权限范围。

## 27. 最终通用要求收尾（2026-08-14 17:41 +08:00）

- **触发与人工决定**：用户要求“开始最终收尾”。控制端先停止本地 Web 服务并核对未跟踪文件；用户的 `通用要求.md` 保留不动，学生所有的 `docs/REFLECTION.md` 不由 AI 改写。
- **规格/上下文修正**：重新阅读通用要求后发现 Windows 安全凭据存储和可获取的分发产物均为必做，推翻“只是可选增强”的旧判断。先更新失败合同，再写实现；没有把明文 `.env.local` 或仅本地 wheel 伪装成完成。
- **技能与偏离**：沿用 Superpowers 的 TDD、验证后声明和分支收尾纪律；当前 Codex 工具清单没有暴露可直接调用的命名 `test-driven-development` skill，因此本轮没有伪造技能 invocation，偏离已记录在 PLAN。
- **RED**：新增 `tests/test_credentials.py`、安全 settings fallback 和 CI artifact 合同后，聚焦 pytest 在收集阶段以 `ModuleNotFoundError: safe_harness.credential_cli` 失败。失败发生在任何生产文件新增前。
- **GREEN**：实现 Windows Credential Manager generic credential 后端、隐藏 set、非回显 status、clear、默认真实配置安全回退、console script 与 Tests workflow wheel artifact 上传。聚焦矩阵 `22 passed in 9.31s`；真实唯一临时 target smoke 为 `WINDOWS_CREDENTIAL_MANAGER_SMOKE=PASS; CLEANUP=PASS`。
- **安全证据**：完整 Git refs 只含一个已知伪 OpenAI-style fixture，未知 OpenAI-style、GitHub、AWS 与 private-key pattern 均为 0；任何诊断都未输出用户真实 Key。`.env.local` 继续被忽略。
- **基线证据**：变更前 fresh full pytest `305 passed in 85.80s`，机制演示、Python 3.11.7 compileall、catalog no-diff 与 diff check PASS。最终变更树的完整门禁、clean wheel、commit、hosted artifact 和合并证据在本条后续补记。
- **最终本地门禁**：完整 pytest `317 passed in 75.72s`；机制演示 PASS；Python 3.11.7 compileall、catalog no-diff、凭据 status 与 diff check 通过。clean wheel 56,558 bytes、SHA-256 `5C9FD64FE4D718ABA547C3184AB823792E309CD1075BC0DBA3B8311BBE14E14D`；全新 Python 3.11 venv 离线安装后版本 0.3.0、installed index asset `True`，`safe-harness`/`safe-harness-web`/`safe-harness-credentials` 三个入口均通过，临时目录已清理。
- **验证脚本偏差**：第一次组合构建/递归清理命令在执行前被环境策略拒绝；第二次已成功构建 wheel，但使用了不存在的 PowerShell `Select-Object -Single`；续跑时资源检查又因引号剥离产生 `NameError`，所以该资源结果不计。随后使用显式退出码独立重跑得到 asset `True`。PowerShell 拒绝递归清理后，使用固定目录名和父目录相等断言的 Python 清理器完成 `TEMP_CLEANED=True`。这些失败不归因于产品，也未被隐藏。
- **Python 3.11 边界**：额外的 `py -3.11 -m pytest -q` 在 0.5 秒内以 `No module named pytest` 退出，属于全局 3.11 环境未安装开发依赖，不是测试断言失败，故不计为通过或产品失败。3.11 compileall 与全新 wheel 安装均已通过；完整 Python 3.11 测试留给安装 `.[dev]` 的 hosted CI。
- **远端交付**：提交 `c01c1f8` 推送到 `final/compliance-closeout` 并创建 PR #8。branch Tests run `31789808709` 首次通过；PR run `31789857328` 首次只有两个真实浏览器节点因 Chrome DevTools endpoint 未启动失败（`2 failed, 315 passed`），同 SHA failed-job attempt 2 未改代码即通过，包括 artifact upload。
- **Hosted artifact 冷启动**：从 run `31789808709` 下载 `safe-coding-agent-harness-wheel`，wheel 为 56,466 bytes、SHA-256 `47825378138FC7950135A1263A47BB9D12F03B64F04AE2B106D3F0C494B77774`。全新 Python 3.11 venv 使用 `--no-index --no-deps` 安装后版本 0.3.0、installed index asset `True`，三个 console CLI 通过，固定父目录验证后的清理为 `HOSTED_TEMP_CLEANED=True`。
- **合并收尾**：PR #8 在两个最终 check contexts 首次通过后合并为 `efd3233d52eae996e8e32121d864749b91b72509`。merged-main Tests run `31790351072` 与 Pages run `31790351112` 均成功；Tests 的 wheel upload 步骤通过，Pages 公网入口返回 HTTP 200 并保留中文时间线/DEMO MODE。远端功能分支已删除。
- **非阻塞 hosted 注释**：GitHub 对 `actions/upload-artifact@v4` 报告 Node 20 deprecated，并自动强制到 Node 24；步骤实际成功，当前交付合同明确固定 v4，因此本轮不在无失败证据的情况下更改 major。
