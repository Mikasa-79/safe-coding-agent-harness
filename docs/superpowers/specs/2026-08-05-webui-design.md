# Safe Coding Agent Harness 双模式 WebUI 设计

> 日期：2026-08-05
>
> 状态：用户逐节批准，尚未进入实现
>
> 方法：Superpowers brainstorming
>
> 实施门禁：完成 writing-plans 和陌生类型 Agent 冷启动验证前不得编写实现代码
>
> 2026-08-07 修订：用户明确豁免陌生类型 Agent 冷启动；该项未通过、没有产出规格反馈，只解除实现阻塞并保留为交付合规缺口

## 1. 背景与目标

现有 Safe Coding Agent Harness 已能在 CLI 中展示 LLM 决策、治理判断、工具反馈、人工审批、跨会话记忆与停机状态，但终端输出不利于不了解内部代码的评审者快速理解 Harness 的控制作用。

本功能增加同一套前端、两种能力边界的 WebUI：

- 公网 DEMO MODE：在 GitHub Pages 播放确定性、安全、无需 Key 的预设 Harness 轨迹；
- 本地 LOCAL LIVE MODE：通过本地 Web 适配层直接调用现有 AgentHarness，运行真实任务并处理审批；
- 两种模式共用 HTML、CSS、JavaScript 和事件展示协议；
- 页面明确标识运行模式，不把预设回放伪装成真实 LLM 执行。

核心展示链路为：

~~~text
任务 -> LLM 动作 -> 治理判断 -> 工具执行
                         |
                         v
                  结果反馈 -> 下一步
~~~

## 2. 已批准的关键决策

| 决策 | 选择 | 理由 |
| --- | --- | --- |
| 历史过程 | 回溯映射 + 当前起真实执行 | 不伪造早期 Superpowers 证据 |
| 首次完整 Superpowers 任务 | WebUI | 让 Harness 机制可直观看见 |
| 运行模式 | 公网演示 + 本地真实双模式 | 同时满足公开 URL、真实性和安全性 |
| 公网交互 | 预设场景 | 可重复、可测试、不制造伪智能 |
| 前端工具链 | 原生 HTML/CSS/JavaScript | 不引入 Node.js 或构建步骤 |
| 公网部署 | GitHub Pages | 与现有仓库和 CI 集成 |
| 本地架构 | Web 适配层直接调用 Harness | 不解析 CLI 文本，不复制核心逻辑 |
| 本地 HTTP | Python 标准库优先 | 保持默认运行时零第三方依赖 |
| 实时更新 | 短轮询 | 实现与测试成本低，足够展示秒级动作 |
| 并发 | 同一工作区一个活动会话 | 避免多个 Agent 并发修改同一文件 |
| 取消 | 步骤边界协作式取消 | 不强杀正在写文件或运行测试的操作 |
| UI 设计 | 实际使用 Open Design | 生成原型并记录模板、提示与人工修正 |

## 3. 范围与非目标

### 3.1 范围

- 展示结构化 LLM 动作、治理结论、工具结果、审批、记忆和最终状态；
- 公网提供五个确定性演示场景；
- 本地提交真实任务，选择真实 LLM 或确定性脚本；
- 本地页面批准或拒绝 ASK 动作；
- 查看安全事件和导出会话审计记录；
- 支持任务状态查询与协作式取消；
- Web assets 随 wheel 安装，并由 CI 发布到 GitHub Pages。

### 3.2 非目标

- 公网执行任意代码或调用真实 LLM；
- 多用户账户、远程身份认证或云端保存 Key；
- 在线上传任意仓库并自动修复；
- 完整 IDE、代码编辑器或终端模拟器；
- 自研自然语言规则规划器；
- 系统级远程执行沙箱；
- Web 页面绕过 policy.json 或 Guardrail。

## 4. 总体架构

~~~text
                     同一套 HTML / CSS / JavaScript
                                |
                   +------------+------------+
                   |                         |
             GitHub Pages                本地浏览器
             DEMO MODE                  LOCAL LIVE MODE
                   |                         |
           预设场景 JSON                 HTTP 请求
                   |                         |
           确定性轨迹播放器            本地 Web 适配层
                                             |
                                      直接调用 Python API
                                             |
                                       AgentHarness
                                    +--------+--------+
                                    |        |        |
                                   LLM   Guardrail   Tools
                                             |
                                       受限工作目录
~~~

公网没有 Python 后端、API Key 或命令执行能力。本地服务默认只监听 127.0.0.1，工作区在启动时固定。

## 5. 页面与交互

### 5.1 单页布局

~~~text
+------------------------------------------------------------+
| Safe Coding Agent Harness       [DEMO MODE]   状态：就绪   |
+----------------+---------------------------+---------------+
| 任务与场景      | 执行时间线                | 事件详情       |
|                |                           |               |
| 场景/任务输入   | Harness / LLM / Guard    | 动作 JSON      |
| 运行控制        | Tool / Approval / Stop   | 治理理由       |
|                |                           | 安全工具输出   |
+----------------+---------------------------+---------------+
| 审批区域 / 测试结果 / JSON 审计日志 / 导出                 |
+------------------------------------------------------------+
~~~

窄屏时三个主区域纵向排列。DEMO MODE 与 LOCAL LIVE MODE 标识始终可见。

### 5.2 公网场景

1. 测试失败后修复：pytest 失败、读文件、写修复、再次测试通过、完成；
2. 危险动作被拒绝：Guardrail 返回 DENY，工具不执行；
3. 人工审批：ASK 后暂停，演示批准与拒绝两个分支；
4. 跨会话记忆：加载相关历史并进入决策上下文；
5. 步骤上限终止：未完成时达到 max_steps 并安全停止。

公网支持开始、暂停、下一步、重新开始、播放速度和审计 JSON 导出。公网不提供任意任务输入。

### 5.3 本地真实流程

本地模式提供任务文本、最大步骤数、LLM 模式、只读工作区名称、开始和停止。真实 LLM 接受自由文本；Scripted Mock 必须选择确定性动作脚本，不宣称理解任意任务。

真实 LLM 模式使用服务启动时固定的用户工作区。Scripted Mock 模式不修改该工作区，而是在进程专用的临时演示工作区中创建已知 fixture；页面必须将工作区标为“临时演示”。Mock 会话结束或服务关闭后可以清理该目录。

遇到 ASK 时页面显示工具名、安全参数和治理理由。用户决定前不得执行工具；决定写入审计记录。刷新页面后仍可看到内存中的待审批状态，但不得自动批准。

### 5.4 事件类型

- TRACE：运行和步骤信息；
- LLM_ACTION：结构化动作；
- GOVERNANCE：ALLOW、ASK 或 DENY；
- TOOL_RESULT：安全输出、退出码和成功状态；
- APPROVAL：人工决定；
- MEMORY：记忆加载与保存摘要；
- FINISHED：最终状态；
- ERROR：经过处理的错误。

## 6. 组件与数据模型

### 6.1 组件职责

- LocalWebServer：提供静态资源和版本化 JSON API；
- SessionManager：管理一个活动任务、历史内存会话和后台执行；
- WebEventProjector：对内部事件做字段白名单、脱敏、截断和 JSON 序列化；
- Web assets：单一来源的 HTML、CSS、JavaScript 和场景 JSON；
- 现有 Harness：继续独占决策循环、治理、工具、记忆和审计职责。

### 6.2 会话实体

| 字段 | 约束 |
| --- | --- |
| session_id | 随机且不可预测 |
| task | 有长度上限，不进入公网场景 |
| trace_id | 与 Harness 运行关联 |
| status | running、awaiting_approval、completed、failed、denied、max_steps、cancelled |
| current_step | 非负整数，不超过有效上限 |
| safe_events | 只保存 Web 安全投影 |
| pending_approval | 最多一个，并绑定动作标识 |
| cancellation_requested | 布尔值 |
| timestamps | 创建、更新和结束时间 |

会话只保存在进程内；服务重启后不恢复。长期证据仍由 workspace 内 JSONL 审计负责。

### 6.3 执行与审批

AgentHarness.run 在后台线程运行，observer 将事件加入线程安全队列。遇到 ASK 时保存 RunState；审批接口调用 resolve_approval，若恢复为 running，再调用 continue_run。

取消采用可选停止检查：当前 LLM 请求或工具操作完成后，在下一个决策轮次前进入 cancelled，不强杀正在执行的操作。

## 7. 本地 API

### 7.1 请求令牌交付

静态 index.html 保留一个空的 token bootstrap 槽位。本地服务器返回 index.html 时只在内存中把进程级随机令牌注入响应；GitHub Pages 发布的源文件保持空值并进入 DEMO MODE。

页面只把令牌保存在当前 JavaScript 内存中，通过 X-Safe-Harness-Token 请求头发送。令牌不得进入 URL、localStorage、cookie、审计日志或终端输出。除无敏感信息的 health 检查外，所有 /api/v1 请求都必须校验该请求头。自定义请求头和 application/json 会触发跨源预检，而本地服务不允许跨域，从而阻止其他网页直接调用状态变更接口。

### 7.2 接口

| 方法与路径 | 作用 |
| --- | --- |
| GET /api/v1/health | 检测本地模式和版本 |
| GET /api/v1/config | 返回安全能力、工作区名称和 LLM 配置状态 |
| POST /api/v1/sessions | 创建任务 |
| GET /api/v1/sessions/{id} | 获取会话摘要 |
| GET /api/v1/sessions/{id}/events?after=N | 获取新增安全事件 |
| POST /api/v1/sessions/{id}/approval | 批准或拒绝当前动作 |
| POST /api/v1/sessions/{id}/cancel | 请求协作式取消 |
| GET /api/v1/sessions/{id}/audit | 导出安全审计 JSON |

API 不提供任意文件读取、任意命令执行、Key 查询、工作区切换或 Guardrail 绕过能力。

创建真实会话时请求体包含 task 与受限 max_steps；创建 Mock 会话时包含 scenario_id，不把任意任务解释为脚本。待审批事件包含一次性的 approval_id，审批请求必须回传相同 ID；SessionManager 在决定后立即使其失效，防止重复或过期批准。

## 8. 安全设计

- 仅绑定 127.0.0.1，第一版不提供 0.0.0.0 选项；
- 同源页面和 API，不开放通配 CORS；
- 每次进程生成随机请求令牌，由页面通过自定义头提交；
- 请求令牌只注入本地 HTML 响应并保存在页面内存中，不进入 URL 或持久化浏览器存储；
- 校验 Host，只接受预期本地主机；
- 写请求仅接受 application/json，限制请求体并拒绝未知字段；
- 设置 CSP、X-Content-Type-Options 等浏览器安全头；
- 工作区只能在服务启动时指定；
- 浏览器只知道 real_llm_configured 布尔状态，不得到 Key、认证头或完整配置；
- WebEventProjector 不返回 RunState 原始字典，所有字符串递归脱敏并限制长度；
- 测试输出可以显示但必须截断；文件变化默认显示安全路径和摘要。

## 9. 错误语义

| 情况 | 结果 |
| --- | --- |
| 无效 JSON 或未知字段 | 4xx 安全错误，不创建会话 |
| 已有活动任务 | 409 conflict，不启动第二个任务 |
| 真实 LLM 未配置 | 提示使用 Mock 或配置本地凭据 |
| LLM 请求失败 | 会话 failed，只显示安全摘要 |
| policy 无效 | 不创建 Harness |
| 工具失败 | 作为正常反馈事件交给 Harness |
| 审批过期或重复 | 409 conflict，不执行工具 |
| 用户取消 | 先显示等待当前步骤，再进入 cancelled |
| 后台异常 | 安全 ERROR 事件，不向页面返回 traceback |
| 页面刷新 | 重新查询内存会话，不重启任务 |

## 10. TDD 与验证

每个任务严格执行 Red -> Green -> Refactor，并在 AGENT_LOG 中记录失败测试、最小实现、通过结果和重构回归。

测试层次：

1. WebEventProjector 单元测试：字段白名单、递归脱敏、截断和不可序列化值；
2. SessionManager 测试：单活动会话、事件顺序、审批、取消和异常；
3. HTTP API 测试：令牌、Host、Content-Type、请求限制、状态码和秘密隔离；
4. 静态场景测试：统一 schema、分支、终止状态、资源引用和 wheel 内容；
5. 集成与回归：Scripted Mock 闭环、临时服务、全部 pytest、机制演示、wheel 冷启动和 Pages 构建。

第一版不引入 Node.js 浏览器自动化。核心状态和协议由 Python 自动测试，视觉行为使用明确的人工验收清单。

## 11. Open Design 工作流

Open Design 是外部设计工具，不是本项目运行时依赖。实际使用前安装并接入 Codex，选择 Dashboard/Prototype 模板，依次使用官方 design-brief、frontend-design 和 design-review skills，以 DESIGN.md 定义颜色、排版、间距、状态、组件和可访问性规则。

设计简报必须要求：单页 Harness 仪表盘、原生 HTML/CSS/JavaScript、无框架、示例事件、显著模式标识。原型在独立设计目录迭代，不直接成为生产代码。

至少记录：Open Design 版本、模板、设计系统、关键提示、迭代结果、截图、被否决建议和人工修正。工程实现再依据批准原型通过 TDD 写入正式 Web assets。

## 12. Superpowers 实施流程

历史代码只做回溯映射，不伪造技能、subagent 或 TDD 证据。从本设计起执行真实流程：

1. brainstorming 和逐节用户批准；
2. 写入设计与总 SPEC；
3. writing-plans 生成 2–5 分钟粒度任务；
4. 使用不同类型陌生 Agent，仅凭 SPEC + PLAN 冷启动 1–2 个任务；
5. 根据阻塞点修订规格与计划；
6. 独立 worktree 和 feature PR；
7. bounded subagent 按任务执行 TDD；
8. 每项任务先规格合规评审，再代码质量评审；
9. 独立验证全部测试、演示、wheel 和 Pages；
10. finishing-a-development-branch 决定集成方式。

2026-08-07 流程例外：曾为 Claude Code 2.1.92 创建一次性 worktree 并验证 44 项基线测试，但 Claude Code 因未登录没有读取规格、修改文件或提出问题。用户随后明确决定跳过第 4–5 步。实现可继续执行第 6 步及以后流程；过程文档必须保留该例外，且不得将其计为冷启动完成。

## 13. 验收标准

- 旧测试全部通过，新测试全部通过；
- 公网五个场景可重复完整播放；
- GitHub Pages 提供公开 URL，且不需要 Key；
- 本地 Mock 无 Key 可运行；
- 本地真实模式能运行、等待审批、继续和取消；
- 同一工作区不能并发启动两个任务；
- 页面和 API 不显示 Key、认证头或绝对工作区路径；
- wheel 安装后能启动 WebUI；
- Open Design 过程与人工修正有真实记录；
- 不同类型 Agent 完成规格冷启动并反馈缺陷；
- TDD、两阶段评审、PR 和 CI 有可验证证据；
- PROJECT_STATUS、SPEC_PROCESS、AGENT_LOG、README 和交付清单同步更新。

验收例外：上列“不同类型 Agent 完成规格冷启动”在 2026-08-07 被用户豁免，因此不会作为 WebUI 实现的阻塞项，但仍是未满足的课程过程要求。最终验收只能陈述“已豁免/未完成”，不能陈述“已通过”。

## 14. 风险与未决问题

- Python 标准库 HTTP 实现若导致安全代码过多，需要重新评审依赖策略；
- 协作式取消不能立即终止已经开始的 LLM 请求或子进程；
- 原生前端缺少浏览器自动化，复杂交互回归主要依靠协议测试和人工清单；
- Open Design 尚未实际安装，不能在安装成功前声称已使用；
- 课程要求的安全凭据管理、正式包发布和 .gitlab-ci.yml unit-test job 属于总项目 P0，但不在本 WebUI 功能的实现范围内；
- 公网演示是确定性回放，不代表真实远程 Agent 能力。
