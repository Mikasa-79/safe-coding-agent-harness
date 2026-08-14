# SPEC：Safe Coding Agent Harness

> 规格版本：0.3-draft
>
> 更新日期：2026-08-05
>
> 历史基线：Harness 0.2.0 已验证；双模式 WebUI 当时已批准、尚未实现。当前实施与交付状态见文末“2026-08-11 实施后状态修订”。
>
> 完整要求来源：课程通用要求 + A 路线 Coding Agent Harness 要求

## 1. 问题陈述

编码智能体能够读取和修改文件、运行测试及执行命令。这些动作有真实副作用，只靠提示词要求模型“保持安全”既不能保证其遵守，也无法通过离线测试证明安全性。开发者还需要知道模型做了什么、为什么被允许或拒绝、工具返回了什么，以及任务何时应暂停或停止。

本项目自行实现一个 Safe Coding Agent Harness。LLM 只负责提出下一步结构化动作；主循环、动作校验、工作区工具、确定性治理、人工审批、测试反馈、跨会话记忆、审计与停机均由本仓库代码控制。

目标用户：

- 希望在受限工作区中尝试编码 Agent 的开发者；
- 需要离线、可重复验证 Agent 机制的课程教师和评审者；
- 需要观察治理决策、工具反馈和审批过程的工程学习者。

项目价值不在于替代成熟 IDE，而在于提供一个规模可控、机制透明、可注入 Mock LLM、能够证明安全边界的教学型 Harness。

## 2. 产品状态与范围

### 2.1 已验证基线

版本 0.2.0 已实现并验证：

- 自行实现的多轮 Agent 主循环；
- 单一 Schema 来源驱动的结构化 JSON 动作提示和解析；
- list/read/write/test/command/finish 工具；
- workspace 路径围栏与秘密文件拒绝；
- ALLOW、ASK、DENY 三态治理与 HITL 审批；
- pytest 退出码、stdout、stderr 反馈回灌；
- ScriptedMockLLM 离线确定性测试；
- OpenAI 兼容真实 LLM 适配器；
- Policy v1、实时 Trace、JSONL 审计和跨会话记忆；
- dry-run、CLI、wheel 构建与 GitHub Actions。

当前证据为 44 项离线测试、确定性机制演示 PASS、wheel 构建与干净安装成功。真实 LLM 实验不替代离线验收。

### 2.2 已批准的下一增量

双模式 WebUI：

- GitHub Pages 公网 DEMO MODE 使用预设 JSON 场景；
- 本地 LOCAL LIVE MODE 通过薄 Web 适配层直接调用 AgentHarness；
- 共用原生 HTML、CSS、JavaScript；
- 支持时间线、事件详情、HITL、审计导出和协作式取消；
- 公开演示不调用真实 LLM、不执行命令、不需要 Key。

详细设计见 docs/superpowers/specs/2026-08-05-webui-design.md。

### 2.3 课程强制缺口

以下项目尚未完成，不能在交付状态中标记为完成：

- 操作系统安全存储或等价的凭据管理；
- 隐藏录入、状态查看、更新和清除凭据的用户流程；
- 正式发布到包管理器或其他选定分发渠道；
- .gitlab-ci.yml 中名为 unit-test 的 job；
- GitHub Pages WebUI 公网 URL；
- 不同类型陌生 Agent 对新版 SPEC + PLAN 的实现前冷启动；
- 新阶段真实 subagent、TDD 红绿和两阶段评审证据；
- 学生本人撰写的 1500–2500 字最终 REFLECTION。

> 2026-08-07 过程修订：Claude Code 2.1.92 因未能完成账户登录，未实际进入规格冷启动。用户随后明确决定彻底跳过不同类型 Agent 冷启动。该决定只解除 WebUI 实现阻塞，不构成冷启动通过证据；本项继续作为未满足的课程过程缺口公开披露。

### 2.4 非目标

- 公网任意代码执行或公网真实 LLM 调用；
- 生产级多租户身份认证；
- 系统级沙箱、容器编排或远程执行平台；
- 完整 IDE、编辑器或终端模拟器；
- 多 Agent 产品编排、向量数据库或语义长期记忆；
- 依赖模型自律代替确定性治理。

## 3. 用户故事

每个故事均保持独立价值、可协商范围和客观验收，避免把具体实现细节写成唯一需求。

### US-1：受控执行编码任务

作为开发者，我希望在明确工作区中提交编码任务，让 Agent 只通过受支持动作读写文件和运行测试，从而避免模型直接获得无限制系统权限。

验收：给定受限工作区和 Scripted Mock，Harness 能执行多轮动作；路径逃逸和秘密文件访问被拒绝；结果进入下一轮上下文。

### US-2：离线复现核心机制

作为课程评审者，我希望不配置网络和 API Key 也能运行测试和机制演示，从而客观验证主循环、治理、反馈与停机。

验收：全新环境安装开发依赖后，一条 pytest 命令和机制演示均通过，测试不访问真实 LLM。

### US-3：人工控制敏感动作

作为操作者，我希望白名单外但未明确禁止的命令暂停等待审批，从而在有副作用前作出最终决定。

验收：ASK 动作在批准前不执行；批准后只执行原待批动作；拒绝、重复审批和过期审批均安全终止或返回冲突。

### US-4：直观看见 Harness 循环

作为不了解内部代码的评审者，我希望通过 WebUI 逐步看到 LLM 动作、Guardrail 决定、工具反馈、记忆和停机，从而理解 Harness 不只是 LLM 包装器。

验收：公网五个预设场景可重复播放；页面始终标明 DEMO MODE；本地模式能显示真实会话事件和审批。

### US-5：安全管理自己的 API Key

作为真实 LLM 用户，我希望通过隐藏输入把 Key 保存到操作系统安全存储，并能查看配置状态、更新和清除，从而避免 Key 出现在源码、Git、终端历史和普通明文配置中。

验收：默认安全后端不回显 Key；状态接口只返回已配置与否；更新覆盖旧值；清除后真实模式拒绝启动；测试使用假后端和假凭据。

### US-6：在新机器上安装并运行

作为新用户，我希望通过正式包分发获取项目，按照 README 完成安全凭据配置并启动 CLI/WebUI，从而无需理解仓库内部结构。

验收：选定平台上按文档从发布产物安装成功；版本、CLI、WebUI、Mock 演示和测试/验收命令符合分发说明。

## 4. 功能规约

### 4.1 动作契约与解析

| 项目 | 规约 |
| --- | --- |
| 输入 | 模型返回的单个 JSON 对象 |
| 行为 | 统一 Schema 校验动作类型、顶层字段、arguments 和动作专属参数 |
| 输出 | 不可变 Action 或安全的 ActionParseError |
| 边界 | 不接受 Markdown 包裹、自然语言、未知字段、未知动作或多余参数 |
| 错误 | 解析错误成为运行事件并消耗一步，不直接执行任何工具 |

支持动作：list_files、read_file、write_file、run_tests、run_command、finish。

### 4.2 Agent 主循环

| 项目 | 规约 |
| --- | --- |
| 输入 | task、LLMClient、Guardrail、ToolDispatcher、max_steps、可选 memory/observer/dry_run |
| 行为 | 组织上下文、请求动作、记录决策、治理、执行、反馈并判断停机 |
| 输出 | RunState 和有序事件历史 |
| 边界 | 一轮只处理一个动作；达到步数上限必须停止 |
| 错误 | 模型解析错误可恢复；配置/网络异常转换为安全失败，不暴露 Key |

终止状态至少包括 completed、denied、max_steps、awaiting_approval 和 failed；WebUI 增量增加 cancelled。

### 4.3 工具系统

| 工具 | 输入 | 行为与输出 | 边界与错误 |
| --- | --- | --- | --- |
| list_files | 相对目录 | 最多 200 个结构化名称和类型 | 隐藏秘密文件；不存在或非目录返回失败结果 |
| read_file | 相对 UTF-8 文件 | 返回文件内容给 Harness | 先经 Guardrail；读取失败不崩溃 |
| write_file | 相对路径、内容 | 写入允许目录 | 不允许目录返回失败；秘密/逃逸路径由治理拒绝 |
| run_tests | 无 | 使用当前解释器运行 pytest | 30 秒超时；返回 exit code/stdout/stderr |
| run_command | 命令字符串 | shell=False、平台无关分词 | 危险命令拒绝；非白名单 ASK；输出各限 8000 字符 |
| finish | 无 | 标记任务完成 | 不执行工具 |

### 4.4 治理

- workspace 外路径：DENY；
- .env、.env.local 等策略秘密文件：DENY；
- 匹配删除、联网或依赖安装拒绝规则的命令：DENY；
- 精确位于命令白名单：ALLOW；
- 其他命令：ASK；
- dry-run：记录策略结论但不执行工具、不进入审批、不写记忆。

所有规则由确定性代码和 Policy v1 执行，不能由模型覆盖。

### 4.5 客观反馈

run_tests 和 run_command 返回 ToolResult：ok、summary 和有限 data。测试 exit code 为 0 表示通过，否则失败。反馈进入后续 LLM 上下文，模型不能仅凭自然语言声称“测试通过”。

### 4.6 记忆与审计

跨会话记忆保存任务、终止状态、动作/结果摘要和有限治理决定；不保存文件正文、完整 stdout/stderr 或原始工具 data。最多保留最近 1000 条并原子压缩；检索返回最多三条关键词相关记录。

审计使用版本化 JSONL、UTC 时间和 trace ID。字段采用白名单并脱敏；活动文件 2 MB 时轮转，保留两个备份。observer 失败不能改变 Harness 的任务结论。

### 4.7 真实 LLM 适配

适配器使用 OpenAI 兼容 chat completions 协议，temperature 为 0，系统提示由动作 Schema 生成。API URL、模型和凭据来自本地配置来源；异常信息不得包含认证头或 Key。

目标平台 Windows 默认从 Windows Credential Manager 读取 API Key；`.env.local` 只保存 endpoint 与模型名。进程环境和 `.env.local` Key 继续作为明确警告的兼容覆盖来源，但不属于推荐安全流程。

### 4.8 CLI

CLI 支持 task、workspace、policy、max_steps、show-events、audit-log、dry-run、no-memory 和 version。审批使用显式用户输入。独立 `safe-harness-credentials` 命令提供隐藏 `set`（同时承担首次录入和覆盖更新）、`status` 与 `clear`，任何路径都不得回显 Key。

### 4.9 双模式 WebUI

公网模式只读取经过测试的预设场景 JSON。五个场景为测试修复闭环、危险动作拒绝、人工审批、跨会话记忆和步骤上限。提供逐步播放与审计导出，不接受任意任务。

本地模式由 Python Web 适配层直接调用现有 Harness。默认只监听 127.0.0.1，固定启动工作区，同一工作区一个活动会话；使用短轮询获取事件；ASK 通过 API 恢复；取消在步骤边界生效。

真实 LLM 使用启动时固定的用户工作区。Scripted Mock 只接受 scenario_id，并在进程专用的临时 fixture 工作区运行，不把任意任务伪装成已理解，也不修改用户工作区。

页面与 API 共享安全事件投影，不返回 RunState 原始数据、Key 或绝对工作区路径。

本地服务器在返回 index.html 时将进程级随机请求令牌注入空 bootstrap 槽位。令牌只存在于页面内存并通过自定义请求头发送，不进入 URL、cookie、localStorage、日志或公网静态资源。除安全 health 检查外，API 均校验该令牌。每个 ASK 生成一次性 approval_id，决定后立即失效。

### 4.10 包、CI 与部署

项目以 Python wheel 作为选定分发形态。GitHub `Tests` workflow 在完整验证后构建、检查并上传命名 artifact，README 给出下载与安装流程；正式 PyPI 包索引发布是可选增强，不是当前选定渠道。package data 必须包含 Web assets，并提供 Windows 安全 Key 配置流程。

GitHub Actions 在 push/PR 运行离线测试、机制演示、wheel 构建/检查/上传。`.gitlab-ci.yml` 包含课程指定的 `unit-test` job；GitHub Pages 工作流只发布静态 Demo assets，不注入 API Key。

## 5. 领域与机制设计

### 5.1 Agent = LLM + Harness

~~~text
上下文 -> LLMClient.decide -> Action
                            |
                            v
                       Guardrail
                    /      |      \
                 ALLOW    ASK     DENY
                   |       |        |
                  Tool   Human    Stop
                   |
             ToolResult -> 下一轮上下文
~~~

LLM 是可替换决策部件；Harness 才拥有动作契约、工具能力、安全边界、反馈与停机权。

### 5.2 主角维度

本项目主角维度为治理：路径围栏、秘密文件拒绝、声明式命令策略和 HITL 审批状态机。治理必须在工具执行前发生，并由 Mock LLM 单元测试证明。

### 5.3 可重复性

ScriptedMockLLM 提供固定动作序列；机制演示每次创建临时错误项目，固定重现测试失败、读取、修复、测试通过和 finish，并独立演示 DENY 与 ASK。公网 WebUI 复用确定性事件模型，不依赖模型随机性。

## 6. 非功能性需求

### 6.1 安全

- Key 不进入源码、Git、日志、URL、终端参数或浏览器响应；
- 路径解析后必须仍位于 workspace；
- 所有副作用动作先治理；
- 公网 WebUI 永不执行工具；
- 本地 Web API 使用回环绑定、Host 校验、同源限制、随机令牌、JSON 大小限制和安全头；
- 日志、记忆和 Web 事件都进行字段筛选、脱敏和截断；
- 项目不宣称具备系统级沙箱。

### 6.2 性能

- 单次命令默认最多 30 秒；
- stdout/stderr 单项最多 8000 字符；
- list_files 最多 200 项；
- 记忆加载最多最近 1000 条、返回最多三条；
- 本地 Web 以秒级 Agent 动作为目标，短轮询无需毫秒级实时性。

### 6.3 可用性与可访问性

- CLI 和 WebUI 都能在无 Key 的 Mock 模式工作；
- WebUI 始终显示模式、运行状态、待审批状态和最终状态；
- ALLOW、ASK、DENY 不只依赖颜色，还需文字/图标；
- 支持键盘焦点、合理对比度和减少动画偏好；
- 错误提示描述下一步，不返回 traceback。

### 6.4 可观察性

所有运行有 trace ID；事件按决策、治理、工具、审批、记忆和停机分类。审计 JSONL 可按 trace ID 关联。WebUI 只展示安全投影。

### 6.5 可移植性

目标 Python >= 3.11；文件操作使用 pathlib；命令不依赖 ls/dir；公开页面为静态资源；本地 Web 第一版不要求 Node.js。

## 7. 凭据威胁模型

### 7.1 资产与攻击面

核心资产是 LLM API Key。攻击面包括源码和 Git 历史、聊天/截图、Shell history、.env 明文、进程环境、异常堆栈、审计/记忆、Web API、浏览器开发工具和公网静态文件。

### 7.2 威胁与对策

| 威胁 | 当前对策 | 最终要求 |
| --- | --- | --- |
| Key 被提交 | .gitignore、离线 CI、人工扫描 | 发布前历史扫描与文档化检查 |
| Key 出现在命令历史 | `getpass` 隐藏输入，不接受命令行 Key 参数 | Windows Credential Manager 保存 |
| .env 被读取 | Guardrail 拒绝秘密文件 | .env 仅兼容回退并明确明文风险 |
| Key 出现在日志/错误 | 安全异常、脱敏、字段白名单、凭据专项测试 | 不输出底层敏感异常正文 |
| 浏览器获得 Key | 只返回 configured 布尔值 | 绝不返回明文 |
| 本地恶意网页调用 API | 回环、同源、随机令牌、Host/JSON 校验 | 不放宽回环信任边界 |
| OS 用户读取进程/存储 | Windows Credential Manager；环境变量仅兼容来源 | 无法防御已控制同一 Windows 账户的攻击者 |

### 7.3 已实现的 Windows 凭据流程

首次真实模式检测到缺少 Key 时，安全错误引导运行 `safe-harness-credentials set`；该命令用 `getpass` 隐藏录入并写入 Windows Credential Manager。安全后端保存后仅显示“configured”，重复 set 覆盖更新，clear 删除。自动化测试使用假 Windows API，真实 smoke 使用唯一临时 target 并验证清理。

当前正式支持的安全后端仅为 Windows。Linux Secret Service 与 macOS Keychain 未实现，文档必须把它们列为平台限制；不得把明文环境变量描述成等价安全存储。

## 8. 系统架构

~~~text
CLI --------------------+
                        |
Local Web Adapter ------+--> AgentHarness --> LLMClient
                        |         |             |-- ScriptedMockLLM
Demo Scenario Player    |         |             +-- OpenAICompatibleLLM
  (no backend)          |         |
                        |         +--> Guardrail --> ToolDispatcher
                        |         |
                        |         +--> MemoryStore / AuditLogWriter / Observer
                        |
                        +--> Safe event projection --> CLI Trace / WebUI
~~~

外部系统：OpenAI 兼容 LLM 服务、操作系统凭据存储（待选）、GitHub Actions、GitHub Pages、未来包索引。核心离线测试不依赖这些外部系统。

## 9. 数据模型

| 实体 | 主要字段 | 约束/关系 |
| --- | --- | --- |
| Action | kind、arguments | kind 决定严格参数 schema |
| ToolResult | ok、summary、data | data 有界，Web/审计不得原样暴露 |
| RunState | task、trace_id、status、step、history、pending_action | 一个运行最多一个 pending action |
| HarnessPolicy | version、max_steps、writable_dirs、allowlist、secret names、deny rules | version=1，拒绝未知/缺失字段 |
| MemoryRecord | version、task/status、安全事件摘要 | JSONL，有限加载和检索 |
| AuditEvent | version、recorded_at、trace_id、白名单字段 | JSONL、脱敏、轮转 |
| WebSession | session_id、trace_id、status、events、approval、cancel flag | 进程内、单活动会话 |
| DemoScenario | id、title、purpose、event sequence、branches | 静态、schema 验证、确定性 |
| CredentialReference | provider/service/account、configured status | 不包含可回显 Key；安全后端待定 |

## 10. 技术选型与理由

| 选择 | 理由 |
| --- | --- |
| Python 3.11+ | 标准库足以实现 Harness、HTTP、文件和子进程；便于课程测试 |
| dataclass + Enum | 核心模型轻量、明确、无需高层 Agent 框架 |
| pytest | 适合 Mock/Stub、临时目录和确定性机制测试 |
| JSON/JSONL | 动作、策略、场景和审计可读、可检查、跨语言 |
| OpenAI 兼容协议 | 与具体供应商解耦，真实模型可替换 |
| 原生 HTML/CSS/JS | 无 Node 构建，适合 wheel 与 GitHub Pages 共用资源 |
| Python 标准库 HTTP 优先 | 保持默认运行时零 Web 依赖；复杂度过高时重新评审 |
| GitHub Pages | 安全托管无后端预设演示 |
| Open Design | 使用 dashboard 模板及 design-brief、frontend-design、design-review skills 真实生成/评审原型，以 DESIGN.md 固化视觉契约 |
| Python wheel | 已具备构建基线，适合作为正式分发方向 |

Open Design 是开发期外部工具，不进入项目运行时依赖。实际使用的版本、模板、skill 和人工修改必须记录；未实际调用前不能声称已使用。

## 11. 分发与部署

### 11.1 Wheel

GitHub `Tests` workflow 上传经过完整测试、机制演示和 Web asset 检查的 wheel artifact。README 说明 Python/Windows 前提、artifact 下载/安装、Mock 运行、真实 LLM 安全配置和已知限制；本地 clean-wheel smoke 继续验证资源完整性。

### 11.2 GitHub Pages

CI 从 Python package 中的唯一 Web assets 源发布静态页面。构建不注入 Key，不调用真实 LLM。公开页面必须显示 DEMO MODE 和本地运行说明。

### 11.3 CI

GitHub Actions 负责 push/PR 的 pytest、机制演示、wheel 构建/上传以及 Pages 构建/部署；`.gitlab-ci.yml` 已提供 `unit-test` job。最终提交必须等待当前 main 的 GitHub Tests/Pages 通过；没有 GitLab hosted runner 的事实保持披露。

## 12. 验收标准

### 12.1 Harness 基线

- 移除真实 LLM 后，主循环、治理、反馈、记忆和停机全部可测；
- 危险命令和逃逸路径不执行；
- ASK 必须人工决定；
- 测试失败进入下一轮并能形成失败到通过闭环；
- dry-run 无工具、审批和记忆写入副作用；
- Policy、审计、记忆和命令边界测试通过。

### 12.2 WebUI

- 公网五个场景可重复播放且无 Key；
- 本地 Mock 可运行，本地真实模式可提交任务；
- 页面显示结构化事件、治理理由、测试反馈和最终状态；
- ASK 在页面决定前不执行；
- cancel 在步骤边界产生 cancelled 记录；
- Web API 不返回 Key、认证头、原始 RunState 或绝对工作区路径；
- wheel 安装后能启动本地 WebUI；
- GitHub Pages URL 可访问。

### 12.3 课程过程与交付

- WebUI 先完成批准的 design，再由 writing-plans 生成细任务；
- 不同类型陌生 Agent 只凭 SPEC + PLAN 暴露隐含假设；该项于 2026-08-07 被用户明确豁免，未产生有效冷启动结果；
- 独立 worktree、bounded subagent、TDD 红绿、两阶段评审均有真实记录；
- 安全凭据管理和正式分发完成冷启动；
- GitHub Actions 与 .gitlab-ci.yml unit-test 最终通过；
- REFLECTION 由学生本人撰写并符合字数。

## 13. 风险与未决问题

| 风险/问题 | 当前处理 |
| --- | --- |
| 早期未使用 Superpowers | 只做回溯映射；从 WebUI 阶段开始真实留证 |
| Web 服务被本机恶意网页调用 | 设计回环、同源、令牌、Host 和严格 JSON 门禁 |
| 协作式取消不立即生效 | UI 明示等待当前步骤；不强杀写文件操作 |
| 标准库 HTTP 代码过多 | 实施中以测试和评审为准，必要时走设计变更 |
| 公网演示被误认为真实 Agent | 固定 DEMO MODE 标识和能力说明 |
| 凭据后端跨平台差异 | 当前明确支持 Windows Credential Manager；Linux/macOS 安全后端列为限制 |
| wheel 未发布到 PyPI | GitHub Actions wheel artifact 是当前分发渠道；PyPI 保持可选增强 |
| Open Design 尚未安装 | 先安装、真实生成原型并记录，不能追溯伪造 |
| 浏览器自动化缺失 | 第一版用 Python 协议测试 + 人工视觉清单；复杂后再评审 |
| 当前通用要求文件未纳入 docs | 保留未跟踪源文件，后续决定归档方式，不擅自提交 |
| 现有 REFLECTION 可能不满足本人撰写要求 | 由学生本人重写，AI 仅做明确标注的润色/检查 |

## 14. 规格变更纪律

改变动作、治理边界、记忆/审计内容、反馈、停机、凭据、网络、Web API、分发或持久化时，必须先更新规格和失败测试，再实现。纯内部重构可不改变 SPEC，但必须用回归测试证明外部行为不变。

本规格批准后进入 writing-plans；在计划通过陌生类型 Agent 冷启动验证前，不开始 WebUI 实现。

2026-08-07 修订：上述冷启动前置门禁经用户明确决定被彻底豁免。提交本次 SPEC/PLAN/过程记录修订后，可以继续 WebUI Task 2–11；最终交付必须说明冷启动未完成，不能把豁免描述为验证通过或课程要求已满足。

## 15. 2026-08-11 实施后状态修订

本节是实施后的状态修订，不改写本 SPEC 已批准的历史需求、基线或验收条件。

- 版本 0.3.0 的本地双模式 WebUI 已实现并在本地范围获批；其实现、测试、配置和 Task 1–11 证据索引见 `PLAN.md`、`PROJECT_STATUS.md`、`AGENT_LOG.md` 与 `DELIVERABLES.md`。
- GitLab `unit-test` 配置以及 Task 1–11 的单元测试、任务验证和本地评审证据均已本地完成；这不等同于 GitLab hosted job 已运行成功。
- 该时间点仍待完成的真实开放项包括 whole-branch stage 2/final review、branch finishing、hosted CI/Pages/public URL 证据、操作系统支持的凭据存储、分发、未满足但已豁免的不同类型 Agent 冷启动，以及学生本人完成的 `REFLECTION.md`；后续状态见下一节。

## 16. 2026-08-14 最终合规收尾修订

- Windows Credential Manager 后端、隐藏 `set`、非回显 `status`、覆盖更新与 `clear` 已实现；真实配置在缺少明文 Key 时读取安全后端，显式环境/`.env.local` 只作为有风险的兼容覆盖来源。
- GitHub `Tests` workflow 在 wheel 内容门禁通过后上传 `safe-coding-agent-harness-wheel` artifact；README 给出获取、安装、安全配置和平台限制。
- 提交树与完整 Git refs 的高置信凭据扫描只发现已知伪测试 fixture，没有真实 OpenAI/GitHub/AWS Key 或私钥；`.env.local` 继续被忽略。
- 仍需学生本人最终确认 `REFLECTION.md`；不同类型 Agent 冷启动维持 unsatisfied/waived，GitLab hosted job 无远程证据。它们不得被改写为通过。
