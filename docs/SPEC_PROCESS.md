# SPEC_PROCESS：Safe Coding Agent Harness 规格形成与迭代过程

> 最近更新：2026-08-10
> 对应规格：`SPEC.md`
> 目的：说明项目需求从何而来、如何转化为可测试机制、怎样根据实现证据迭代，以及当前规格仍有哪些缺口。

## 1. SPEC 的输入来源

本项目的规格不是从“做一个能写代码的 AI”这一宽泛想法直接生成，而是由以下四类输入逐步收敛：

1. **课程 A 路线要求**：`docs/AI4SE_Final_Project_A_Coding_Agent_Harness.md`；
2. **项目使用场景**：开发者在受控 workspace 中让 agent 修复小型代码项目，教师或评审能够离线复现实验；
3. **技术约束**：Python、本地运行、无现成高层 agent 框架、真实 LLM 可替换；
4. **运行与测试反馈**：pytest、机制演示、Windows/MSYS2 实际运行、GitHub Actions 和真实 LLM 实验。

课程文件提到还应与“AI4SE 期末项目 · 通用要求”拼接阅读，但该通用要求目前不在仓库 `docs` 中。因此，现有 SPEC 已覆盖 A 路线专属要求；最终提交格式仍需在交付前另行确认。

## 2. 从课程要求提取不可妥协约束

阅读 A 路线后，先提取不能通过提示词或文档替代的硬约束：

- 必须自行实现 agent 主循环；
- 必须提供可注入 Mock LLM 的抽象层；
- 决策、工具、记忆、治理、反馈、配置六个维度都要有最低实现；
- 危险动作拦截和反馈信号必须是确定性代码；
- 移除真实 LLM 后，核心机制仍能离线测试；
- 必须选择一个机制密集的重点维度；
- 必须提交可重复的机制演示。

由此得到项目的核心判据：

```text
如果移除真实 LLM，Harness 的主循环、工具、治理、反馈、记忆和停机
仍能被 Mock LLM 与单元测试验证，机制才算真正实现。
```

这条判据随后成为范围选择和验收标准的依据。

## 3. 问题定义如何收敛

### 3.1 初始问题

编码智能体能读写文件和执行命令，但这些动作具有副作用。只在系统提示中写“不要执行危险命令”既不能保证模型遵守，也无法通过离线测试证明安全性。

### 3.2 收敛后的目标

项目不追求通用自主编程能力，而是实现一个受控、可观察、可测试的最小 Coding Agent Harness：

```text
上下文 -> LLM 决策 -> 动作解析 -> 治理 -> 工具执行
       -> 客观反馈 -> 下一轮决策 -> 停机
```

### 3.3 用户和场景

- 开发者：让 agent 在一个明确 workspace 中修复测试或修改小型项目；
- 教师/评审：不配置网络和真实模型，也能复现治理、反馈和审批行为。

### 3.4 范围控制

为了让机制可在课程项目规模内完整闭环，SPEC 明确排除：

- 网络访问、部署和自动安装依赖；
- 读取 `.env` 或 workspace 外文件；
- 不受约束的自然语言动作；
- 多 agent 编排、向量检索和生产级身份认证。

这些非目标防止项目把时间耗在模型能力或平台集成上，保证主要工程量落在 Harness 内核。

## 4. 领域问题到代码机制的映射

SPEC 按 A 路线要求回答“工具、反馈、危险动作、记忆、重点贡献”五个问题，并将每项转换成代码和验证证据。

| 领域问题 | SPEC 决策 | 代码落点 | 验证方式 |
| --- | --- | --- | --- |
| Agent 能执行什么 | `list_files`、`read_file`、`write_file`、`run_tests`、`run_command`、`finish` | `models.py`、`action_parser.py`、`tools.py` | 动作解析和工具测试 |
| 什么信号说明行为正确 | pytest 退出码、stdout、stderr | `ToolExecutor._run_tests`、`AgentHarness` 反馈回灌 | 先失败、后修复通过的 Mock 闭环 |
| 哪些动作危险 | 路径逃逸、秘密文件、删除及联网命令 | `governance.py` | 直接构造动作并断言 `deny` |
| 哪些动作需要人判断 | 白名单外但未命中拒绝规则的命令 | `awaiting_approval` 状态与 `resolve_approval` | 批准/拒绝状态机测试与演示 |
| 跨会话记住什么 | 任务、状态、动作/结果摘要和有限治理决定 | `memory.py` | 写入、重载、相关检索、脱敏和损坏行测试 |
| 如何声明约束 | JSON 策略控制轮数、写目录、命令和秘密文件 | `policy.py`、`config/policy.json` | 合法/非法策略测试 |
| 哪个维度重点深入 | 治理 | 路径围栏、三态决策、HITL、策略配置 | 不依赖真实 LLM 的确定性测试 |

这张映射用于防止出现“SPEC 写了机制，但仓库中找不到代码和测试”的情况。

## 5. 验收标准如何形成

验收标准采用“输入—可观察结果”的形式，不使用“效果较好”“比较安全”等不可判定描述。

### 5.1 主循环

- 给定预设动作的 Mock LLM，Harness 能完成多轮执行；
- 工具结果进入下一轮上下文；
- 达到 `finish`、拒绝、审批暂停或最大轮数时确定性停止。

### 5.2 治理

- 输入危险删除命令，结果必须为 `deny`，命令不得执行；
- 输入 workspace 外路径或秘密文件路径，结果必须为 `deny`；
- 输入非白名单普通命令，状态必须变为 `awaiting_approval`；
- 只有显式批准后才允许继续执行。

### 5.3 反馈

- 第一次 pytest 失败必须生成 `ok=False` 和非零退出码；
- 失败结果必须被后续轮次看到；
- Mock LLM 随后选择不同动作修复代码；
- 第二次 pytest 返回零退出码，最终状态为 `completed`。

### 5.4 可替换模型

- 同一主循环可以由 `ScriptedMockLLM` 或真实 OpenAI 兼容适配器驱动；
- 离线测试不得依赖 API Key、网络或模型供应商。

这些标准随后落实为 pytest 测试和 `demos/mechanism_demo.py`，形成 SPEC → 代码 → 证据的闭环。

## 6. SPEC 的版本与迭代证据

### 6.1 初版：最小闭环基线

提交 `f5fb071`（2026-07-22）首次加入 `SPEC.md`。初版已经确定：

- 自行实现主循环；
- 严格 JSON 动作；
- 文件、测试和命令工具；
- workspace 围栏与 `allow / ask / deny` 治理；
- pytest 客观反馈；
- 最低记忆和配置；
- Mock LLM 离线验收；
- 治理作为主要贡献。

该版本不是详细实现说明，而是一份范围合同：决定什么必须做、什么明确不做，以及什么结果才算完成。

### 6.2 第一次正式迭代：加入 `list_files`

真实 CLI 在 Windows/MSYS2 环境中尝试执行 `ls -la` 时出现 `FileNotFoundError`。这表明“让模型用 shell 查看目录”同时违反了跨平台性和结构化工具原则。

修正没有停留在代码层，而是同步修改 SPEC：

- 在“本期功能”中加入“列目录”；
- 在工具设计中加入 `list_files(path)`；
- 要求返回结构化文件名和类型；
- 要求隐藏秘密文件；
- 实现改用 `pathlib`，不依赖 `ls`、`dir` 或 `Get-ChildItem`。

对应提交为 `0672a95`（2026-07-26）。这是当前 Git 历史中可直接验证的 SPEC 迭代。

### 6.3 实现增强与规格债务

实时 trace、跨会话记忆细节、命令启动错误处理等能力已经进入代码、README、测试和 `PROJECT_STATUS.md`，但没有全部回填到 `SPEC.md` 的范围与验收标准中。

这不会否定现有实现，但说明早期流程更重视“实现后更新状态”，没有始终执行“行为变化先更新 SPEC”。因此目前应把 `SPEC.md` 理解为核心机制合同，而不是完整产品规格。后续若继续增加审计日志、`--dry-run` 或工具 Schema，应先修改 SPEC，再实现和测试。

### 6.4 第二次正式迭代：JSONL 审计日志

2026-08-05 开始审计日志增强时，先在 SPEC 中加入可选持久化行为、固定 workspace 内路径、字段白名单、脱敏、追加语义和失败隔离，再修改代码。这次迭代修正了第 6.3 节指出的“实现先于规格”问题。

对应实现包括：

- `src/safe_harness/audit.py`：版本化 JSONL writer 和安全字段筛选；
- `--audit-log`：显式启用 `.safe-harness/audit.jsonl`；
- `tests/test_audit.py`：验证秘密与原始数据不落盘、多次运行追加、路径围栏和失败不影响主循环；
- README、PLAN、AGENT_LOG、REFLECTION 与项目状态同步更新。

本地验收基线由 23 项增加到 29 项测试，确定性机制演示继续为 `PASS`。

## 7. 开发过程中谁做什么

### 人的职责

- 选择 A 路线和治理重点；
- 决定范围、非目标和风险容忍度；
- 配置本地模型凭据并处理审批；
- 观察真实运行结果，判断是否达到课程目标；
- 确认 Git、CI、PR 和最终交付。

### 编码智能体的职责

- 阅读课程文档与仓库上下文；
- 将需求拆解为代码、测试和文档候选修改；
- 执行本地测试、演示和 Git 状态检查；
- 根据失败证据提出并实现修正；
- 维护 `AGENT_LOG.md`、`SPEC_PROCESS.md` 和项目状态。

### 交付 Harness 的职责

- 调用 LLM 获得下一步动作；
- 校验、治理并执行动作；
- 将工具结果回灌；
- 管理审批、记忆、事件和停机。

开发智能体可以帮助构建项目，但不能代替交付 Harness 自身的运行机制。这条边界与 A 路线要求保持一致。

## 8. 后续规格变更流程

后续每个改变外部行为的任务采用以下顺序：

1. **提出变更**：说明用户问题、触发证据和非目标；
2. **修改 SPEC**：更新范围、机制设计或验收标准；
3. **建立分支**：使用独立功能或文档分支；
4. **先定义证据**：确定需要新增或修改的测试、演示输出；
5. **实现机制**：保持治理先于工具执行；
6. **本地验证**：运行 pytest 和相关机制演示；
7. **同步文档**：更新根目录 README、`AGENT_LOG.md` 和 `PROJECT_STATUS.md`；
8. **PR 验证**：通过远程 CI 后合并；
9. **合并后复验**：同步 `main` 并再次执行关键命令。

以下变化必须触发 SPEC 更新：

- 新增或删除动作类型；
- 改变 `allow / ask / deny` 边界；
- 改变保存或注入的记忆内容；
- 增加新的客观反馈信号；
- 改变停机条件或最大轮数语义；
- 增加网络、部署、依赖安装等原非目标能力；
- 增加新的持久化数据或秘密处理方式。

纯内部重构且外部行为和验收标准不变时，可以不修改 SPEC，但仍需测试证明行为未改变。

## 9. 当前收敛状态

当前 SPEC 的核心目标已经实现，并由以下证据支持：

```text
44 passed
deterministic mechanism demo: PASS
0.2.0 wheel build and clean install: PASS
真实 LLM：run_tests 失败 -> 读文件 -> 写文件 -> run_tests 通过 -> finish
历史 PR #1/#2/#3：功能分支 -> Push CI -> PR CI -> 合并 main
```

SPEC 尚未宣称项目达到生产级。项目反思已记录在 `REFLECTION.md`，实际阶段已同步到 `PLAN.md`，冷启动证据已记录在 `COLD_START_VALIDATION.md`。审计日志已经按第 8 节流程先更新规格再实现；其他新增外部行为仍应采用同样流程。

## 10. 0.2.0 强化迭代的规格执行结果

本轮增强继续执行第 8 节流程。统一动作 Schema 明确了模型提示和解析器必须共享同一契约；dry-run 明确了工具、审批和记忆写入均不得发生；Policy v1 明确了版本、必填字段和未知字段的失败语义；命令反馈明确了引号解析与 8000 字符上限；持久化规格明确了记忆压缩和审计轮转。

实现过程中唯一需要再次修订语义的是 dry-run 的记忆写入。测试暴露该边界后，SPEC 被收紧为“不持久化跨会话记忆”，随后代码和回归测试同步更新。最终规格证据为 `44 passed`、确定性机制演示 `PASS`、0.2.0 wheel 构建与干净安装成功。

## 11. Superpowers 合规补强与 WebUI brainstorming（2026-08-05）

### 11.1 历史处理原则

读取新增的课程通用要求后，发现早期实现虽然有规格、测试、PR 和冷启动记录，但没有从头真实使用 Superpowers，也缺少课程要求的安全凭据、正式分发、GitLab unit-test job 和公网 WebUI。

用户询问是否可以把历史伪装成“从头到尾都在使用 Superpowers”。主 Agent 明确拒绝虚构过程证据，并提出双轨方案：

- 历史阶段只做有 Git 证据支持的回溯映射；
- 当前起点之后真实执行 Superpowers 并留痕。

用户批准该方案，并进一步确认：主 SPEC 与 PLAN 可以重组，但 AGENT_LOG、SPEC_PROCESS 等历史叙述不能改写旧事实，只能追加新阶段。

### 11.2 关键迭代一：先做哪个合规增量

主 Agent 将缺口分为安全凭据、分发/CI、WebUI 和过程证据。用户选择 WebUI 作为首次完整 Superpowers 实践任务，理由是需要让评审者直观看见 Harness。

随后比较三种 Web 运行边界：

1. 公网确定性演示 + 本地真实运行；
2. 纯静态只读回放；
3. 公网直接运行真实 LLM 和命令。

用户选择第一种。该决策把“公开可访问”与“任意代码执行风险”分开：公网没有 Key 和工具，本地才调用真实 Harness。

### 11.3 关键迭代二：公网是否接受任意任务

比较了三种 DEMO MODE：

- 预设场景；
- 自由输入后关键词匹配；
- 浏览器规则引擎动态生成动作。

用户选择预设场景。关键词匹配和规则引擎虽然更像聊天产品，却会制造并不存在的自然语言理解能力，并增加与 Harness 主线无关的伪规划器。预设场景更透明、可重复且适合自动测试。

### 11.4 关键迭代三：技术与部署边界

用户依次批准：

- 前端不引入 Node.js，使用原生 HTML/CSS/JavaScript；
- 公网部署到 GitHub Pages；
- 本地增加薄 Web 适配层并直接调用 AgentHarness，不启动 CLI 子进程并解析终端文本；
- Python 标准库 HTTP 优先；
- 同一工作区一个活动会话；
- 短轮询更新事件；
- 取消只能在步骤边界协作式生效。

这些决策保持了当前项目零默认运行时依赖的特征，同时承认标准库 HTTP 若造成过多安全代码，需要通过设计变更重新评审。

### 11.5 分节批准

brainstorming 将设计拆为五节并逐节请求批准：

1. 目标、非目标与双模式架构；
2. 页面布局、五个演示场景和 HITL 体验；
3. 会话、API、事件投影与取消语义；
4. 本地 Web 安全、错误处理、TDD 和验收；
5. 历史/新阶段边界、worktree、subagent、冷启动和两阶段评审。

用户逐节批准。批准过程中还要求解释 subagent 和 Open Design；最终确认实际安装并使用 Open Design 生成原生 Web 原型，并明确授权实施阶段使用 bounded subagent 完成细粒度任务及两阶段评审。

### 11.6 AI 建议与人工决策

AI 提出并被采纳：

- 双模式而非公网远程执行；
- 预设场景而非关键词伪智能；
- 同一份 Web assets 服务 Pages 和本地模式；
- 本地 API 不返回 RunState 原始对象；
- 步骤边界取消，不强杀正在写文件的操作；
- 规格冷启动必须使用不同类型 Agent，普通 Codex subagent 不能冒充；
- 历史过程不得倒推伪造。

人工明确选择：

- 在安全凭据、分发与 WebUI 中优先 WebUI；
- 不引入 Node.js 前端工程；
- 使用 GitHub Pages；
- 实际采用 Open Design；
- 允许重构总 SPEC/PLAN，但保持过程历史真实。

### 11.7 当前门禁

批准后的设计已写入 docs/superpowers/specs/2026-08-05-webui-design.md，并据此重构总 SPEC。下一步必须先由用户审阅书面规格，再调用 writing-plans。PLAN 和实现代码在此阶段均不修改。

## 12. writing-plans 细化结果（2026-08-05）

用户明确回复“书面规格批准”后，主 Agent 才触发 superpowers:writing-plans。范围检查确认总 SPEC 含多个后续子系统，因此本次只为已经独立批准的 WebUI 生成计划；安全凭据、包索引正式发布和最终反思继续保留为单独子项目，避免计划暗中扩张。

计划先锁定文件职责，再按依赖拆为 11 个可独立评审任务：Open Design 证据、取消、事件投影、五个场景、会话、运行时、HTTP、前端、打包/CI、集成验证和文档/PR。Task 2 与 Task 3 无共享依赖，可并行；其余按显式接口推进。

计划自审重点修正：

- API 外部查询参数统一为 after，内部方法参数保留 after_sequence；
- 公网场景删除 stdout/stderr 和计时文本，避免临时路径与运行耗时破坏确定性；
- Mock 明确使用临时 fixture 工作区；
- 本地 token 只注入 HTML 响应并保存在页面内存；
- Host、错误码、CSP、请求体上限和审批 ID 采用可测试的具体合同；
- Open Design 固定官方 0.17.0 Windows x64 安装包并验证 SHA-256；
- GitHub Pages Actions 使用写计划时官方仓库的当前 major：configure-pages v6、upload-pages-artifact v5、deploy-pages v5。

完整计划位于 docs/superpowers/plans/2026-08-05-webui-implementation.md。自审确认 11 个 Task 覆盖双模式、五场景、安全、HITL、取消、Open Design、分发和过程证据，未发现 TODO/TBD 类占位符，接口统一为外部 after 与内部 after_sequence。下一门禁是用户选择执行模式；正式代码执行前还必须完成 Task 1 和不同类型 Agent 冷启动。

## 13. 不同类型 Agent 冷启动尝试与用户豁免（2026-08-07）

Task 1 完成后，按批准计划选择 Claude Code 作为不同于 Codex 的陌生 Agent。实际过程如下：

- 检测到 Claude Code CLI 2.1.92；
- 从已批准的 `feature/webui` 头部 `5120698` 创建一次性分支 `cold-start/claude-webui` 和 `.worktrees/claude-cold-start`；
- 新建独立 `.venv`、安装 `.[dev]`，基线结果为 `44 passed in 7.53s`；
- 确认冷启动目录没有 `CLAUDE.md` 或已有代码改动；
- 使用计划中的原始冷启动提示词调用 Claude Code；调用在模型读取规格前返回 `Not logged in · Please run /login`；
- 该调用的 API token 用量和费用均为 0，没有产生问题、解释、测试、代码 diff 或提交；
- 用户因 Claude Code 无法登录而取消尝试，并于 2026-08-07 明确决定彻底跳过该门禁；
- 清理前确认分支仍位于 `5120698` 且工作树无改动，随后删除一次性 worktree 和分支。

因此，这次结果不是冷启动通过，也没有可用于修订接口的陌生 Agent 反馈。用户豁免只允许 WebUI 实现继续，不满足原课程过程要求。后续 PROJECT_STATUS、PLAN、最终交付总结和反思必须持续披露该缺口，不得将它改写成有效的 Claude 验证。

## 14. Task 11 冷启动证据逐字段核对（2026-08-10）

为避免最终交付把“计划要求记录的字段”误写成“实际产生的字段”，本节按原计划逐项核对。

### 14.1 Agent 与原始提示词

- 不同类型 Agent：Claude Code CLI 2.1.92。
- 运行结果：CLI 在模型读取任何规格前返回 `Not logged in · Please run /login`。
- 原计划中的 exact cold-start prompt 如下；这是**提交给 CLI 的计划提示词**，不是成功模型会话的输出：

```text
You are performing a cold-start specification test, not a normal coding assignment. Read only docs/SPEC.md, docs/PLAN.md, docs/superpowers/plans/2026-08-05-webui-implementation.md, and docs/design. Inspect repository code only as needed to attempt Task 2 and Task 3. Do not ask for prior chat history. Follow the written TDD steps exactly. If any interface, expected failure, security rule, or file boundary is ambiguous, stop at that point and ask a precise question instead of guessing. Report: the first ambiguous sentence, your attempted interpretation, every missing prerequisite, and the diff you produced before stopping.
```

### 14.2 实际输出字段

| 计划要求的字段 | 实际证据 |
| --- | --- |
| 规格读取 | 未发生；Claude Code 未登录，未进入模型会话。 |
| 问题 | 未记录/无；不是“没有歧义”，而是 Agent 没有机会提问。 |
| attempted interpretation / misinterpretations | 未记录/无；不得推断或补写。 |
| missing prerequisites | 只观察到 Claude Code 账户未登录；模型未产生自己的 prerequisite 报告。 |
| 测试 | Agent 未运行测试；`44 passed in 7.53s` 是控制端在一次性 worktree 中建立的前置基线，不是 Claude 输出。 |
| produced diff | 无；清理前 worktree 干净，branch 仍位于 `5120698`。 |
| commit | 无。 |

### 14.3 人工决定与 SPEC/PLAN before/after

- 人工决定：用户先取消 `/login` 步骤，随后于 2026-08-07 明确彻底跳过该门禁；一次性 worktree/branch 在确认干净后删除。
- Before：`SPEC.md` 与 `PLAN.md` 把不同类型 Agent 冷启动写为 WebUI implementation 的强制前置门禁，并预期用陌生 Agent 的问题/diff 修订接口。
- After：提交 `3e862b1` 明确写入“豁免只解除实施阻塞，不构成 PASS，课程过程项仍未满足”；Task 2–11 因用户决定可以继续，但最终文档必须披露缺口。
- 由 Agent 反馈导致的 SPEC/PLAN 接口修订：无。此次 before/after 是对失败尝试和用户 waiver 的过程修订，不是由不存在的 Claude 问题、误解或 diff 推导出的技术修订。

因此，Task 11 继续把该门禁标记为 **unsatisfied/waived—not passed**。

## 15. Task 11 verification-evidence reconciliation（2026-08-11）

Task 11 的七份文档实施提交为 `b2dba39`。控制端的 binding 本地验证在该提交上取得完整 pytest `284 passed in 92.00s`、确定性机制演示 PASS、显式 Python 3.11.7 compileall PASS 和 canonical scenario regenerate/no-diff PASS。干净 0.3.0 wheel smoke 的 wheel 为 51,965 bytes，SHA-256 `FDB3F30F02C884AED76BEBB387AB4DE824DC8287A3B41889B4CBFC8E20CFE841`；no-index/no-deps 安装后版本为 0.3.0，Web CLI help exit 0，安装 index asset 为 true，cleanup 为 true。piped-help 的第一次尝试受 broken-pipe 行为影响，不计入 PASS；随后 clean rerun 是绑定证据。

2026-08-11 对未改变的 `b2dba39` 补充运行得到 `284 passed in 80.18s` 和 demo PASS；它仅作 supplementary evidence，不替代绑定 92.00s wheel-validation run。该 reconciliation 不改变不同类型 Agent 冷启动的事实：Claude Code 2.1.92 仍是 **unsatisfied/waived—not passed**；正式 Task 11/whole-branch review 和全部远端证据仍 pending。
