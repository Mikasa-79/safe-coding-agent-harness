# PLAN：Safe Coding Agent Harness 实施计划

> 最近更新：2026-08-14
>
> 当前状态：0.3.0 WebUI 与确定性场景中文化均已完成；PR #5/#6 已合并，合并提交 `9111e0a7` 的 GitHub `Tests`/`Pages` 最终通过，公网 Demo 已通过 HTTPS 发布并直接验证中文内容

## 1. 计划入口

当前唯一的 WebUI 细粒度实施计划：

- docs/superpowers/plans/2026-08-05-webui-implementation.md

该计划包含逐文件职责、精确接口、2–5 分钟动作、先失败测试、预期 RED/GREEN、依赖、提交命令、subagent 边界、两阶段评审和最终验证。本文件只维护跨阶段总览与实际完成状态，避免复制全文后发生漂移。

对应批准规格：

- docs/SPEC.md
- docs/superpowers/specs/2026-08-05-webui-design.md

## 2. 总体目标

自行实现一个可运行、可治理、可观察、可离线测试的 Coding Agent Harness。真实 LLM 只选择下一步动作；主循环、动作解析、工具、治理、反馈、记忆、配置、审计和停机由本项目代码控制。

当前增量的目标是提供同一套前端的双模式 WebUI：GitHub Pages 播放无 Key 的确定性场景，本地回环服务直接调用现有 Harness 并支持审批与协作式取消。

## 3. 已验证历史基线

| 阶段 | 状态 | 主要证据 |
| --- | --- | --- |
| Harness 核心、动作和 Mock LLM | 已完成 | 主循环与严格 JSON 动作测试 |
| 工具、治理、HITL 与反馈 | 已完成 | 路径/命令测试与机制演示 |
| Policy、真实适配器与记忆 | 已完成 | 配置、适配器、记忆测试与人工真实闭环 |
| Trace 与跨平台 list_files | 已完成 | 相关测试和 PR #1 |
| JSONL 审计与工程强化 | 已完成 | 44 passed、dry-run、Schema、轮转、wheel 0.2.0 |
| GitHub Actions 与 PR 历史 | 已完成 | PR #1–#4 与 main CI |
| 0.2.0 安装冷启动 | 已完成 | 新 clone/venv 安装、测试、演示和 wheel 检查 |

上述“安装冷启动”不是课程要求的不同类型 Agent 规格冷启动。2026-08-07 用户明确豁免后者；该决定解除实现门禁，但不能替代或证明课程要求的冷启动。

## 4. WebUI 任务与依赖

| Task | 状态与提交 | 目标 | 主要文件 | 先失败测试 | 依赖 |
| --- | --- | --- | --- | --- | --- |
| 1 | 已完成：`b3d8532`；bookkeeping `5120698` | Open Design 视觉合同与过程证据 | docs/design/* | 文档合同/token/秘密扫描；无 production TDD RED | 已批准设计 |
| 冷启动门禁 | 已豁免/未满足 | Claude Code 2.1.92 未登录，未读取规格或产生 diff；用户于 2026-08-07 决定跳过 | SPEC_PROCESS、SPEC、PLAN | 无有效 Agent 反馈 | Task 1 |
| 2 | 已完成：`9a2cc32`、`b62104d` | Harness 协作式取消；52 项完整 pytest 通过 | models.py、agent.py | test_web_cancellation.py | Task 1 + waiver commit `3e862b1` |
| 3 | 已完成：`cb2176f`、`0569577`、`8aaaa4a`、`faf032e` | 安全 Web 事件投影；round 3 审查修复后 117 项完整 pytest 通过 | web_events.py | test_web_events.py | Task 1 + waiver commit `3e862b1` |
| 4 | 已完成：`57b2171`、`11fa7b3`；bookkeeping `d2e5fbd` | 五个真实 Mock 场景与确定性 JSON；review round 1 后 127 项完整 pytest 通过 | demo_scenarios.py、scenarios.json | test_web_scenarios.py | Task 2、3 |
| 5 | 已完成：`8eda620`、`8960424`、`8f6fc72`；bookkeeping `db2f371` | 单活动会话、审批和后台执行；review round 2 后 150 项完整 pytest 通过 | web_sessions.py、web_runtime.py 协议 | test_web_sessions.py | Task 2、3 |
| 6 | 已完成：`24c77df`、`12e65f9`；bookkeeping `decbc59` | 真实/Mock 运行时工厂与工作区隔离；review round 1 修复 credentialed-process 测试隔离 | web_runtime.py | test_web_runtime.py | Task 4、5 |
| 7 | 已完成：`223dda0`、`4ec7d67`、`b9e34cb`、`b13d2ec`；bookkeeping `9fce6fa` | 回环 HTTP API、进程能力令牌和静态服务；最终控制端完整 pytest 241 passed | web_api.py、web_server.py | test_web_api.py、test_web_server.py | Task 5、6 |
| 8 | 已完成并批准：`26b8892`、`cc9ce63`、`ebe9588`；bookkeeping `498ad12` | 原生双模式前端；fix round 1 六项 Important 与 rereview N1 均按 RED/GREEN 修复，第二轮 scoped re-review 批准，控制端 251 项完整 pytest 通过 | web_assets/index.html、styles.css、app.js | test_web_assets.py、webui_fix_round_1_browser_check.mjs | Task 1、4、7 |
| 9 | 已完成并批准：`36ef1b9`、`4f06134`、`e21687a`；bookkeeping `88f08bc`；远程 `main` 为 `3917232d` | 0.3.0 wheel、Pages 和 GitLab unit-test 配置；GitHub Tests/Pages 已远程通过并发布，GitLab hosted job 仍待执行 | pyproject、workflows、.gitlab-ci.yml | test_delivery_config.py | Task 7、8 |
| 10 | 已完成并批准：`aa37909`、`0b60bb7`、`5678132`、`e9a7a16`；bookkeeping `09d3777` | API 驱动闭环、URL 内 clear local-path 投影、专用 stdout/stderr scanner 与 worker cleanup join；第三次 scoped re-review 批准，控制端完整 pytest 284 passed | test_web_integration.py、test_web_events.py、web_events.py | 初始 characterization；I2 已接受；I1 三轮 genuine RED/GREEN | Task 8、9 |
| 11 | 已完成并批准（local scoped review）：`b2dba39`；fixes `4479f8f`、`d7b0b9c`、`a3b3aa5` | 7-doc contract `17/17`；binding pytest `284 passed in 92.00s`，demo/Python 3.11.7 compileall/catalog PASS，clean wheel smoke PASS；scoped re-review 3 Important 全部 ADDRESSED、无新 Critical/Important；whole-branch/PR/远端证据仍待后续 | README、六份 docs | 文档合同审计 + binding 全验证矩阵；不伪造 TDD RED 或未完成 GREEN | Task 10 |

Task 2 与 Task 3 可在独立 worktree 中并行；其余任务按依赖顺序推进。正式执行前必须调用 superpowers:using-git-worktrees。

## 5. 每项任务的强制闭环

每个实现 Task 都必须完成：

1. 新鲜 bounded subagent 阅读该 Task 与相关 SPEC；
2. 先写测试并运行，保存预期原因一致的 RED；
3. 编写最小实现并运行同一测试，得到 GREEN；
4. 必要重构后运行 focused tests 和完整 pytest；
5. 主 Agent 检查 diff 并独立复验；
6. 新鲜评审上下文先做规格合规检查；
7. 另一新鲜评审上下文再做代码质量检查；
8. 修复 Critical/Important 问题并再次验证；
9. 记录 subagent、人工修改、命令、结果和 commit hash；
10. 更新本文件与 PROJECT_STATUS。

## 6. WebUI 完成判据

- Open Design 0.17.0 原型、DESIGN.md、截图和真实迭代记录获人工批准；
- 不同类型 Agent 冷启动未完成；失败尝试与用户豁免已如实记录，最终交付不宣称该项通过；
- 公网五场景重复运行结果一致，不需要 Key 或后端；
- 本地 Web 仅绑定 127.0.0.1，令牌不进入 URL/存储/日志；
- 实际 Harness 支持真实任务、Scripted Mock、HITL 和 cancelled；
- 同一工作区不能并发两个活动会话；
- 浏览器不获得 Key、认证头、绝对路径或原始 RunState；
- 0.3.0 wheel 包含 Web assets 和 safe-harness-web；
- pytest、机制演示、compileall、场景重生成、wheel 和干净安装全部通过；
- GitHub Actions、.gitlab-ci.yml unit-test、Pages deployment 和公网 URL 有通过证据；
- README、SPEC_PROCESS、AGENT_LOG、COLD_START、DELIVERABLES、PROJECT_STATUS 同步；
- REFLECTION 保持学生本人负责。

## 7. WebUI 之后的课程 P0

WebUI 是独立子项目，不覆盖总 SPEC 中其他强制缺口。WebUI 完成后仍需分别 brainstorming 和 planning：

- 操作系统安全凭据存储、隐藏录入、状态、更新与清除；
- 正式发布 wheel 到选定包管理器并从发布产物冷启动；
- 学生本人完成 1500–2500 字最终 REFLECTION。

## 8. 当前验证基线

在 WebUI 代码开始前必须保持：

~~~text
pytest: 44 passed
deterministic mechanism demo: PASS
wheel: safe-coding-agent-harness 0.2.0 build/install PASS
main CI after PR #4: PASS
~~~

这只是历史基线，不代表新 WebUI、凭据管理或最终课程交付已经完成。

## 9. WebUI Task 4 验证（2026-08-07）

- 五个固定场景均由全新临时 fixture workspace、`ScriptedMockLLM` 与真实 Harness 组件运行产生；
- 公共事件将随机 trace 规范化为 `demo-<scenario-id>`，移除 stdout/stderr、时间与本地绝对路径，并为人工审批保留独立新鲜的批准/拒绝分支；
- 生成器与提交的 `scenarios.json` 相等且可重复生成；`tests/test_web_scenarios.py tests/test_mechanism_demo.py` 为 9 passed；
- 完整 `pytest` 为 125 passed，确定性机制演示继续输出 `PASS`；
- 下一优先项：Task 5，单活动会话、审批和后台执行。

### Task 4 review round 1（2026-08-08）

- 直接 runtime 测试现证明不同临时 workspace、真实 Harness 组件、五个场景的完整动作/终态/隔离/清理语义；
- 提交目录现以 canonical UTF-8 bytes 比较，并由测试真实调用生成器输出路径，断言 LF、无 CR、恰好一个末尾换行和逐字节相等；
- 目录再生成明确是安装 `.[dev]` 且 `PATH` 提供 `python` 命令的开发流程；不声称 zero-dependency base install 可再生成；公网和运行时交付消费已提交 JSON；
- package-data 配置与 installed-wheel resource 验证仍严格归 Task 9，Task 4 不修改 `pyproject.toml`；
- review round 1 后 focused tests 为 11 passed，完整 `pytest` 为 127 passed；Task 5 仍为下一项。
- 独立 scoped re-review 已批准：I3/I4 均为 `ADDRESSED`，I1/I2 按用户选择的 A 方案完成范围裁决，新增 Critical/Important 为 0；控制端复验 127 passed，canonical JSON 字节、机制演示、compileall 和任务范围 diff 检查均通过。

## 10. WebUI Task 5 验证（2026-08-08）

- 线程安全会话状态机支持单活动会话、一次性审批、协作取消、事件游标、20 条终态保留和后台 worker 生命周期；
- 两轮独立修复审查解决审批锁/取消边界、worker 启动失败事务、close 异常视图一致性以及 readiness/failed 原子发布竞态；
- 最终 scoped re-review 判定全部 Important 已解决且无新 Critical/Important；控制端复验完整 pytest 150 passed，compileall 与 Task 5 范围 diff 检查通过；
- 下一优先项：Task 7，回环 HTTP API、请求令牌和静态服务。

## 11. WebUI Task 6 验证（2026-08-08）

- 真实 runtime 固定使用工厂构造时解析的 workspace，并在每次创建时加载一次 policy/settings，组装真实 LLM、治理、工具、记忆与审计组件；
- scripted runtime 只使用 `create_demo_runtime` 的临时 fixture，handle 负责保持其生命周期并在 close 时清理，不接触启动 workspace；
- 浏览器可见配置严格限于 workspace basename、LLM 是否完整配置及 1–50 步数边界，不包含凭据、端点或绝对路径；
- session observer 与 AuditLogWriter 接收独立事件副本，异常仍由 AgentHarness 的既有 observer 隔离边界处理；
- `tests/test_web_runtime.py tests/test_web_sessions.py` 为 32 passed，完整 pytest 为 159 passed；Task 7 仍未开始。
- review round 1 仅修测试隔离：三项 LLM 进程变量显式 neutralize，污染环境下 runtime 测试 9 passed；production 不变，M1/M2 留待最终审查清单。
- scoped re-review 批准 I1 修复且无新 Critical/Important；控制端复验污染环境 9 passed、完整 pytest 159 passed、Python 3.11 compileall 和 Task 6 范围 diff 检查通过；M1/M2 作为 deferred Minor 交最终整分支审查。
- 下一优先项：Task 7，回环 HTTP API、请求令牌和静态服务。

## 12. WebUI Task 7 验证（2026-08-08）

- 新增冻结的 `WebRequest`/`WebResponse`、`WebApplication` 和标准库 `ThreadingHTTPServer` 适配器；服务只绑定 `127.0.0.1`，CLI 不提供 `--host`；
- health 为唯一公开 API；其余 `/api/` 路径必须通过请求头能力令牌，使用 `hmac.compare_digest`，令牌不进入 URL、日志、磁盘或 JSON 响应；
- Host、Origin、method/route、`application/json`、64 KiB、重复/未知 JSON 字段与事件 cursor 均有严格门禁；错误只返回固定 `error.code/message`；
- 会话 API 仅适配 create/get/events/audit/approval/cancel，状态码为 201/200/202/400/404/409；config 再执行四字段输出白名单；
- 静态服务仅允许 `index.html`、`styles.css`、`app.js`、`scenarios.json`，token 只注入 HTML 响应副本；CSP、nosniff、no-referrer 与 cache policy 固定，resolved path 不得逃逸 asset root；
- focused `tests/test_web_api.py tests/test_web_server.py` 在 review round 1 后为 75 passed，完整 `pytest` 为 234 passed；五项 Important 已按 strict TDD 修复，M1/M2/M3 维持 deferred；未实现 Task 8 前端或 Task 9 package-data；下一优先项为 Task 8。
- review round 2 继续以 strict TDD 修复三个 blocking Important：absolute monotonic request-read deadline、大小写敏感的 GET/POST/HEAD token、深层 JSON `RecursionError` 固定 400；I1/I5 保持，M1/M2/M3 不扩展；focused 80 passed，完整 pytest 239 passed。
- review round 3 仅修复 I2 的两个 fix-induced Important：读取完成与 expiry 使用同一 lock/state 原子仲裁并在 dispatch 前同步 timer；仅 deadline-owned Windows `OSError` 静默断连，其他异常继续诊断；竞态/deadline 节点五轮稳定，focused 82 passed，完整 pytest 241 passed，M1/M2/M3 仍 deferred。
- 第三次 scoped security re-review 已批准：I2-R1/I2-R2 均解决，I1/I3/I4/I5 无回退，无新 Critical/Important；控制端复验 241 passed、Python 3.11 compileall、Task 7 范围 diff 与 `.superpowers` 产品跟踪检查通过；下一项为 Task 8。

## 13. WebUI Task 8 验证（2026-08-08）

- 原生 HTML/CSS/JS 实现批准的 restrained dark developer-tool 方向；独立审查发现初始三栏遵循 brief 但冲突于批准 Open Design，人工 Option A 裁定后以约 292px task/approval 组合侧栏 + 弹性时间线双栏为权威，820px 及以下保持 timeline/task/approval 单栏顺序；
- DEMO 验证 version 1 与五个确定性场景，单 cursor 播放在 human-approval 暂停并选择批准/拒绝分支；LOCAL 使用相对 API、请求头 token、real/scripted 精确 payload、500ms `after` 轮询、一次性审批、协作取消与 audit；
- 所有动态事件只用 `document.createElement`/`textContent` 渲染；无 `innerHTML`、`localStorage`、外部 URL、框架、npm 或 CDN；token 保持 top-level lexical binding、不成为 `window` 属性且不持久化，提交源保持唯一空 meta；真正 ES module scope 作为 Task 8 M1 deferred；
- 初始 HTML/CSS/JS 和 disabled transition 的 RED/GREEN 保留；fix round 1 新增 non-skippable tracked Chrome regressions，在原提交上得到布局、批准/拒绝焦点、delayed/out-of-order lifecycle、cancel interlock、terminal silence、restart cleanup 与 transport 假终态的确定 RED 后 GREEN；
- LOCAL 使用 generation + AbortController + single in-flight poll，并在每个 await 后校验 generation/session identity；terminal 仅由 server session view 建立且单调，503/invalid JSON/network error 保持非权威连接错误并可恢复同一 session；
- fix round 2 以真实 Chrome 确定性复现取消 POST 在投递前 `TypeError`、随后同代同 session 权威 `awaiting_approval` 已恢复但控件仍锁死的 N1 RED；新增 cancel-specific recovery marker，仅在该失败后的有效非终态 session view 释放取消锁，实际 approval 与 cancel retry 均可执行，同时保持 action ownership、generation 隔离与 terminal silence；N2/N3 deferred Minor 未修改；
- 1280=`292/908` 双栏，899=`292/527`、821=`292/449`，820/769/768/390 单栏，全部无横向 overflow；批准/拒绝后焦点进入可见 status；资产 10 passed、资产+API 59 passed、完整 pytest 251 passed；
- 第二轮 scoped re-review 以 tracked gate 与额外真实 Chrome 探针确认 N1 已解决，正常非终态取消 ownership、旧代次隔离和 terminal silence 均保持，无新 Critical/Important，Visual/Quality/Task 8 APPROVED；控制端复验 251 passed、compileall、Node syntax、Task 8 diff/跟踪卫生和三档截图目视均通过；Task 8 M1/M2/N2/N3 保持 deferred Minor，下一项为 Task 9。

## 14. WebUI Task 9 交付配置验证（2026-08-08）

- package version 已更新为 `0.3.0`，保留 `safe-harness` 并新增 `safe-harness-web = safe_harness.web_server:main`；四类 `web_assets` 扩展名均显式声明为 package data；
- `tests/test_delivery_config.py` 不只读取 source tree：它实际构建 wheel、检查四个精确 archive path 与两个 console entry、使用 `--no-index --target` 安装，再从隔离 target 导入版本和资源；
- strict TDD 记录包括 source version `0.2.0` RED、实际 `0.2.0` wheel 名 RED、缺少 GitLab 配置 RED、GitLab-only 后缺少 Pages RED，以及既有 GitHub tests workflow 缺 wheel 资产检查 RED；最终交付契约 `5 passed`；
- 新增 GitLab `unit-test` job；Pages 在测试、机制演示、确定性 catalog 重生成与 `git diff --exit-code` 后，只上传共享 `src/safe_harness/web_assets`，并采用计划指定的 action majors；既有 Tests workflow 在构建后列出 wheel 并逐项失败检查四个资产；
- clean wheel 为 `safe_coding_agent_harness-0.3.0-py3-none-any.whl`（51,213 bytes，SHA-256 `C739221055C5FCFA431A41ACC133E6D13E6BBD3AEB74A4EF8C640CCF7E3DD81E`）；Python 3.11 `-S` 的隔离 no-index 安装、资源读取与 Web CLI help 均通过；
- catalog 重生成无 diff，SHA-256 保持 `738AC6D1C84AE7F6C63EC7ACB2CBAC2911532EDF7A4F45B99BFD7E83C6120B22`；机制演示 `PASS`，最终精确树完整 pytest `256 passed in 80.85s`，Python 3.11 compileall 通过；
- 初始 pre-edit 全套基线出现一次 Node `Browser.close` unsettled top-level await（250 passed、1 failed）；立即 focused 重跑通过，Task 9 完成后全套通过，未修改 Task 8。该非复现波动如实保留供独立评审；
- 当前仅声明“已实现并完成本地验证”：尚无 GitLab hosted job、GitHub Pages deployment 或公网 URL 通过记录，Task 9 必须先经独立规格/质量评审，再进入 Task 10。

### Task 9 review fix round 1（2026-08-08）

- 初始独立评审判定 Task 9 NOT APPROVED：唯一 blocking Important I1 是 `python:3.11-slim` 没有 non-skippable WebUI pytest 所需的 Node 与 Chromium，因此 full pytest 会先失败、确定性 demo 无法执行；M1 wheel substring grep、M2 `Browser.close` 波动、M3 README 0.2.0 均按指令保持 deferred；
- 新增 GitLab runtime contract 后，原 `36ef1b9` 以 `GitLab unit-test must provision Node and Chromium before full pytest` 确定失败；实现后 focused 节点 `1 passed in 0.02s`，完整交付文件 `6 passed in 7.88s`；
- `unit-test` 保持 `python:3.11-slim` 与原 job 名；pytest 前安装 Debian `nodejs`、`chromium`、`gosu` 并删除 apt lists。现有测试发现逻辑已接受 `chromium` 与 `node`；
- 既有 Chromium runner 没有 `--no-sandbox`，因此 job 不以 root 执行浏览器测试：root 完成依赖安装后，准备/chown 临时 HOME 与 checkout，再用 `gosu nobody` 依次运行完整 `python -m pytest -q` 和 deterministic demo；没有修改或跳过 Task 8 gate；
- 回归：完整 pytest `257 passed in 67.71s`，机制演示 `PASS`，Python 3.11 compileall 通过；workflow 仍无项目凭据、真实 LLM 或应用网络调用；
- 本机没有 Docker，无法执行 `python:3.11-slim` 容器；GitLab hosted/container 成功仍未验证且不得宣称。fix round 1 只作为 I1 实现证据，Task 9 继续等待 scoped re-review。

### Task 9 review fix round 2（2026-08-08）

- 第一轮 scoped re-review 确认 Node/Chromium、non-root HOME/checkout、`gosu nobody` 和执行顺序均已解决，但保留一个 blocking Important I1：Debian 将 Chromium sandbox 作为独立 `chromium-sandbox` 推荐包，而 job 使用 `--no-install-recommends`，所以原安装集合不能保证现有 sandboxed browser runner 可启动；
- strict TDD：先强化既有 GitLab runtime contract，要求显式安装 `chromium-sandbox`；原 `4f06134` 精确以 `missing explicit browser runtime packages: ['chromium-sandbox']` RED（`1 failed in 0.11s`）；
- 最小 GREEN 只在 apt install line 新增 `chromium-sandbox`，保留 `--no-install-recommends`、non-root `gosu`、未加 `--no-sandbox`，也未触及 Task 8；focused 节点 `1 passed in 0.01s`，完整交付契约 `6 passed in 7.25s`；
- 回归：完整 pytest `257 passed in 65.39s`，机制演示 `PASS`，Python 3.11 compileall 通过；M1 wheel substring grep、M2 `Browser.close` 波动与 M3 README 版本继续 deferred；
- 本机仍无 Docker，不能声明 `python:3.11-slim` container 或 GitLab hosted 成功。fix round 2 已完成本地验证，Task 9 继续等待 scoped re-review。

### Task 9 独立批准与控制端收尾（2026-08-08）

- 第二轮 scoped re-review 通过当前 Debian package metadata 与 removal mutation 确认 `chromium-sandbox` 显式安装有效，I1 ADDRESSED，新增 Critical/Important 为 0；Task 9 本地打包与交付配置 APPROVED；
- 控制端复验完整 pytest `257 passed in 67.97s`、机制演示 `PASS`、Python 3.11 compileall、canonical catalog 无漂移、Task 9 diff/跟踪卫生均通过；
- M1 wheel shell substring、M2 Browser.close 波动与 M3 README 版本继续 deferred；GitLab hosted、Pages deployment 与公网 URL 必须在人工授权 push/merge 后核验，当前不宣称远端成功；下一项为 Task 10。

## 15. WebUI Task 10 端到端集成验证（2026-08-08）

- 真实 `WebApplication` + `SessionManager` + `LocalRuntimeFactory` 使用 temp workspace/policy/missing env；测试从实际 index 响应解析注入 token，经鉴权 session POST 与有界 cursor polling 观察失败测试、读取、写入、通过测试、completed finish 的精确语义顺序。初始测试证明外层 sentinel 不变，但只排除无关外层 `tmp_path`，未覆盖真实 isolated runtime stdout 路径；
- human-approval 的批准与拒绝分支使用两个全新 session/app/manager：决定前没有工具结果；批准恰好执行一次并完成，拒绝产生 `approval_rejected`/denied 且不执行工具；
- controlled fake runtime 的活动工具步骤取消最终为 cancelled；throwing LLM 最终为 failed，只投影单一固定、有界 ERROR。初始 terminal poll 未调用 `SessionManager.wait`，因此紧随其后的 close 次数断言没有同步 worker 完成；
- strict TDD 事实：首个 repair 集成节点在未改 production 的 baseline 上立即 PASS；随后 approval approve/reject、cancel、failure 节点也各自在第一次行为运行直接 PASS。依 brief 不伪造 RED、不修改 production 制造失败，五项均作为现有跨层合同的 characterization/integration coverage；
- 验证：focused integration 5 passed；最终精确树完整 pytest `262 passed in 70.29s`；机制演示 PASS；Python 3.11 compileall 与 canonical catalog regenerate/no-diff 通过；clean 0.3.0 wheel 构建及全新 Python 3.11 no-index venv 的版本/Web help/安装资源 smoke 通过并安全清理；
- 当前门禁：初始独立评审发现两项 Important，均已在 fix round 1 按 genuine RED/GREEN 修复；Task 10 必须通过 scoped re-review 后才能标记批准。Task 11 文档、远端证据、整分支审查与 PR handoff 尚待执行。

## 16. WebUI Task 10 review fix round 1（2026-08-08）

- I1：真实 repair regression 从实际 stdout/stderr 提取 `rootdir:` 并跨平台识别绝对路径，baseline 两次 pytest 均泄露随机 isolated runtime path；中央 projector 现在对 stdout/stderr 逐行保留安全前缀与相对行、仅替换绝对路径后缀，并在替换后再次强制 8000 字符上限；
- I2：Event barrier 证明 terminal API view 可先于 runtime close；integration poll helper 现在在原单调 deadline 内调用 `SessionManager.wait`，核对 settled status 与无存活 session worker。awaiting approval 也先 join initial worker；cancel/failure 的 close/no-worker 断言已同步；production lifecycle 顺序未改；
- RED/GREEN：I1 真实 integration 为 `1 failed -> passed`，stdout/stderr 投影为 `4 failed -> passed`，replacement-bound 为 `8009 != 8000 -> passed`；I2 cleanup barrier 为 `wait_called=False -> passed`；关键节点 7 passed，相关 projection/session/integration 99 passed，focused integration 6 passed；
- 完整回归：最终精确树 pytest `268 passed in 70.09s`；初审 Minor（distinctive write payload string 断言）按 scope deferred。scoped re-review 判定 I2 ADDRESSED；I1 因 ANSI/反引号/`#` 前缀绕过保持 Important OPEN，并新增安全 HTTPS 被误删的 fix-induced Minor。

## 17. WebUI Task 10 review fix round 2（2026-08-08）

- 复审输入：保持 I2 的 bounded `SessionManager.wait`/no-worker 证明不变；I1 必须覆盖 `\x1b[31m/home/...`、反引号包裹路径、`#/home/...` 与 ANSI+UNC，并修复 `https://example.com/packages/tool.whl` 误删；
- RED：reviewer probes、URL 与混合多路径/CRLF/秘密边界在 round 1 production 上为 `6 failed, 1 passed`。根因是任意 tool output 错误复用 command boundary scanner；
- GREEN：新增 stdout/stderr 专用 stream scanner，ANSI CSI 保持且形成格式边界，HTTP(S) URL 保持，绝对 POSIX/Windows/UNC 路径只在 display delimiter/换行范围内替换；相对路径、安全 ANSI 文本、秘密脱敏、原换行与最终 8000 字符上限保持；command scanner 无改动；
- 负向证明：移除 ANSI boundary、URL exemption、反引号 terminator 三个临时 mutation 分别产生 `1 failed`、`2 failed`、`2 failed`，恢复后 adversarial/command/I2 gate `42 passed`；
- 完整回归：相关 projection/session/integration `107 passed in 3.23s`，integration `6 passed in 1.10s`，最终精确树 pytest `276 passed in 90.23s`；机制演示、Python 3.11 compileall 与 catalog regenerate/no-diff 均通过。Task 10 等待第二次 scoped re-review，Task 11 不提前执行。

## 18. WebUI Task 10 review fix round 3（2026-08-09）

- 第二次 scoped re-review 保持 I2 和既有 direct/ANSI/wrapper/CRLF/secret/bound/command 行为，唯一 Important I1 是 whole-token HTTP(S) exemption 会跳过 query/fragment 或 wrapper 后的 clear drive/rooted-Windows/UNC；原 payload-string Minor 继续 deferred；
- RED：只临时恢复 `5678132` URL exemption 后，四个精确 bypass 与 combined multi-parameter/wrapper regression 为 `5 failed`，三个 ordinary remote URL controls 为 `3 passed`；恢复 fix 后同组 `8 passed`；
- GREEN：URL wrapper 终止符把 outer scanner 控制权恢复到反引号/引号等 wrapper；URL token 内部只把 clear drive/rooted-Windows/UNC span 替换为 `[REDACTED]`，并以 query/fragment separator 或 closing wrapper 分段；普通非嵌套 HTTP(S) path/query/fragment 保持，嵌套 URL 值的保真度限制交最终审查；command scanner 和 I2 lifecycle 未改；
- focused/relevant：event `86 passed`，真实 repair + I2 cleanup `2 passed in 0.92s`，projection/session/integration `115 passed in 2.38s`；机制演示 PASS、Python 3.11 compileall、catalog regenerate/no-diff 均通过；
- 完整 sandbox pytest 未获得 GREEN：一次未跳过运行在 `58.90s` 内得到 `276 passed, 8 failed`；一项 wheel test 的 isolated build dependency 网络访问被拒，七项 Chromium gate 在 `Runtime.enable` 前 exit 13，repo-local TEMP 单节点仍复现。未弱化测试或把环境失败记为通过；除该 full-pytest 内嵌 contract 外未另行运行 standalone wheel build。Task 10 等待第三次 scoped re-review，并需在具备浏览器进程权限与离线 build dependencies 的环境补跑完整 GREEN。

## 19. WebUI Task 10 独立批准与控制端收尾（2026-08-09）

- 第三次 scoped re-review 判定 I1 ADDRESSED、I2 无回归，direct/ANSI/wrapper/CRLF/secret/bound/command 行为保持，无新 Critical/Important，Task 10 APPROVED；
- 复审新增 Minor：嵌套于 query/fragment 值中的安全 URL 可能被 drive-path 识别器部分误删；该问题只降低浏览器输出保真度，不造成路径泄露，与原 distinctive write-payload assertion Minor 一并 deferred 到 Task 11/整分支审查；
- 控制端在允许 wheel isolation 与 Chromium 启动的环境重新运行完整 pytest：`284 passed in 84.84s`；确定性机制演示 `PASS`；显式 Python 3.11.7 compileall、canonical catalog regenerate/no-diff、`git diff --check 88f08bc..HEAD`、跟踪 `.superpowers`/wheel/build 产物检查均通过；
- Task 10 完成并批准。下一项为 Task 11；尚未推送、运行 hosted GitLab/Pages deployment 或声明公网 URL 成功。

## 20. WebUI Task 11 本地文档与交付准备（2026-08-10；2026-08-11 evidence reconciliation）

- 从批准基线 `09d3777` 在 `feature/webui` worktree 开始；生产代码、CI、测试和 `docs/REFLECTION.md` 均不修改，范围严格限于 Task 11 指定的七份文档；
- 文档合同 pre-audit 为 `0 passed, 17 failed`：README 仍报告 0.2.0 且缺少九类 WebUI/交付章节，PLAN 没有逐 Task commit matrix，cold-start exact prompt/空结果字段、Task 1–11 证据索引、WebUI deliverable index 与 Task 11 本地状态均未汇总；该审计是文档合同检查，不伪装为 production TDD RED；
- README 现区分历史 0.2.0 安装冷启动与 0.3.0 源码/wheel 路径，并同时给出本仓库实际使用的 `.\.venv\bin\...` MSYS2 路径和标准 Windows `.\.venv\Scripts\...` 路径；
- 预期 Pages URL 固定为 `https://mikasa-79.github.io/safe-coding-agent-harness/`，状态保持 expected/pending；本任务不 push、不创建/合并 PR、不调用 hosted CI/GitLab/Pages，也不访问公网 URL；
- whole-branch review 输入保留 Task 6 的四类直接回归覆盖缺口、Task 7 的三个 HTTP Minor、Task 8 的 M1/M2/N2/N3、Task 9 wheel shell gate/Browser.close 波动，以及 Task 10 distinctive payload-string assertion 和 nested safe-URL fidelity；Task 9 README 0.2.0 Minor 在本任务修正；
- 同一 audit 的 after 结果为 `17 passed, 0 failed`；`git diff --check` 通过，changed-file list 精确为七份允许文档，`docs/REFLECTION.md` diff 为空，tracked `.env`/`.venv`/`.safe-harness`/`dist` 均为空；
- 文档实施提交为 `b2dba39`（`docs: document WebUI delivery evidence`）。控制端 binding 验证：完整 pytest `284 passed in 92.00s`、确定性机制演示 PASS、显式 Python 3.11.7 compileall PASS、canonical catalog regenerate/no-diff PASS；该 92.00s 结果是本 Task 的绑定 full-suite 证据。
- 干净 wheel smoke 通过：临时 `safe_coding_agent_harness-0.3.0-py3-none-any.whl` 为 51,965 bytes，SHA-256 `FDB3F30F02C884AED76BEBB387AB4DE824DC8287A3B41889B4CBFC8E20CFE841`；no-index/no-deps 安装后版本为 0.3.0，`safe-harness-web --help` exit 0，安装后的 `index.html` asset 为 true，受控临时目录 cleanup 为 true。最初的 piped-help 尝试因 broken-pipe 行为不计入结果，随后未管道的 clean rerun 为通过证据；该临时 wheel 已清理，不是当前 `dist/` 文件。
- 2026-08-11 在未变更的 `b2dba39` 上补充复验：完整 pytest `284 passed in 80.18s`，机制演示 PASS；这是 supplementary evidence，不替代 92.00s binding wheel-validation run。
- Task 11 brief 的 scoped credential command 现如实得到 3 个 intentional test-fixture matches（均在 `tests/test_web_events.py`）；本文档不重复其 token-shaped fixture literal，且未发现真实凭据。Claude Code 2.1.92 cold start 仍是 unsatisfied/waived—not passed。此处记录的 implementation 时点，scoped re-review、whole-branch review、branch-finishing 选择和全部远端证据均尚待后续；随后的 scoped re-review approval 见下一条。
- Task 11 fix commits 为 `4479f8f`、`d7b0b9c`、`a3b3aa5`。scoped re-review 判定三个 Important（binding evidence、AGENT_LOG traceability、credential scan）均 ADDRESSED、无新 Critical/Important，故 Task 11 在本地范围内完成并批准。
- 复审技术边界：未改变的历史 plan 示例含 bare token-shaped fake literal，但它们不匹配 Task 11 brief 的精确 credential regex，且在七份文档 fix-diff 之外；因此不构成本轮 finding。精确 regex 实际返回 3 个 `tests/test_web_events.py` intentional test fixtures。whole-branch review、branch finishing、PR/merge、hosted CI/GitLab/Pages/public URL 和学生最终 `REFLECTION.md` 仍 pending。

## 21. Whole-branch stage 1 acceptance evidence reconciliation（2026-08-11）

- stage 1 final acceptance review 发现并修复三项文档/证据完整性问题：删除 `dist/` 中同版本但 pre-security-fix 的 51,213-byte wheel（SHA-256 `0E525D37E4E6163255236008E1366CB907D9AFED37BC111AC544263A02326C97`）；将 51,965-byte `FDB3...E841` wheel 明确为已清理的临时 clean-smoke 历史证据而非当前文件；追加 SPEC 实施后状态修订；并将细粒度计划明确为 immutable approved-plan snapshot。
- 本轮未改 production、tests、CI、设计资产、凭据、`docs/REFLECTION.md` 或远端状态，也未重跑完整 pytest。准确命令、wheel deletion 与验证结果见 ignored SDD `final-acceptance-fix-report.md`。
- stage 2/final whole-branch review、branch finishing、PR/merge、hosted CI/GitLab/Pages/public URL、操作系统安全凭据存储、正式包发布、waived-unsatisfied cold start 与学生最终 `REFLECTION.md` 仍 pending。

## Final technical fix wave（2026-08-11）

- Stage-2 Important 1 is implemented in `5609f0a`: all browser-visible allowlisted free text now uses centralized secret/path scrubbing before bounding; real ToolDispatcher summary, real parse reason, backtick/ANSI command event+approval target, POSIX URL query/fragment, and authenticated `/audit` regressions have genuine RED/GREEN evidence.
- Stage-2 Important 2 is implemented in `5609f0a`: internal finalization remains active/nonterminal until runtime close settles, blocks second creation, participates in `SessionManager.wait`, and atomically publishes either the intended terminal status or first-visible `failed` on cleanup error. Initial, continuation, deny, and approval-cancel terminal paths are covered.
- Local verification after the implementation commit: focused event/session/integration/API `177 passed`; first browser-inclusive full suite `297 passed in 72.14s`; final required-status/report-tree rerun `297 passed in 65.52s`; deterministic demo, explicit Python 3.11 compileall, canonical catalog regenerate/no-diff, and diff hygiene all PASS.
- Live state: implementation and local verification are complete; the single allowed scoped final re-review is pending. Branch finishing, push/PR/merge, hosted CI/GitLab/Pages/public URL, package publication, OS credential storage, waived-unsatisfied cold start, and student `REFLECTION.md` remain pending and are not part of this wave.

## Final technical path fix wave 2（2026-08-14）

- The human authorized one narrow exception after the prior final re-review: fix only punctuation-wrapped POSIX absolute paths in HTTP(S) query/fragment values. Baseline `3251b13` was clean; lifecycle, frontend, CI, dependencies, deferred Minors, remote actions, and `docs/REFLECTION.md` remain out of scope.
- Strict TDD is complete. Before production edits, six literal direct projections covering query and fragment values wrapped by `(`, `[`, and `{`, plus one authenticated `/events` and `/audit` integration node, failed as `7 failed, 99 deselected`. The minimal boundary-predicate change then made the same selection pass as `7 passed, 99 deselected`.
- Production/test commit `ec6db96` changes only `src/safe_harness/web_events.py`, `tests/test_web_events.py`, and `tests/test_web_integration.py`. Full Web events are `97 passed`; the related events/sessions/integration/API matrix is `184 passed`; the final production/test browser-inclusive suite is `304 passed in 71.99s`; the required-status documentation tree rerun is `304 passed in 74.21s`; demo, Python 3.11.7 compileall, catalog no-diff, and diff hygiene pass.
- Independent scoped re-review is complete: `.superpowers/sdd/2026-08-05-webui-implementation/final-path-fix2-rereview.md` judged the original residual ADDRESSED, found no new Critical/Important breakage, and returned `All findings addressed, no new Critical/Important breakage`.
- Fresh controller closeout: full pytest `304 passed in 73.65s` (exit 0), deterministic demo PASS, Python 3.11.7 plus compileall exit 0, catalog regenerate/no-diff exit 0, and diff check clean. The feature worktree was clean before bookkeeping; `.superpowers`/`dist`/`build`/wheel artifacts were not tracked, `REFLECTION.md` was unchanged, and only known intentional fake test fixtures matched the secret scan.
- A temporary clean wheel (`safe_coding_agent_harness-0.3.0-py3-none-any.whl`, 52,349 bytes, SHA-256 `A74D5F9DDD95878DEA96CA7D3823E4F8DB2DF73A63EC3AAA697E170EFD1831A0`) installed into a fresh Python 3.11 venv with `--no-index --no-deps`; version 0.3.0, installed index asset `True`, and Web CLI help exit 0 were verified. Parent/prefix validation preceded cleanup and `TEMP_CLEANED=True`; the wheel is not a current `dist` file or release artifact.
- Local final technical findings are now closed. The second wave was explicitly authorized by the user on 2026-08-14; no push/PR/merge/deploy occurred. Branch finishing, hosted CI/GitLab/Pages/public URL, formal publication, OS-backed credential storage, waived cold-start requirement, and student reflection remain pending.

## Final common-requirements closeout（2026-08-14）

1. **Baseline and gap audit — complete.** Stop the local Web server; run full pytest/demo/3.11 compileall/catalog no-diff/diff check; inspect `通用要求.md`; classify OS credential storage and an obtainable distribution artifact as mandatory rather than optional.
2. **Credential RED — complete.** Add fake-Windows-API store, hidden CLI, secure settings fallback and package-entry tests before production. Exact first RED is collection failure because `safe_harness.credential_cli` does not exist.
3. **Credential GREEN — complete locally.** Add `credentials.py`, `credential_cli.py`, secure-store fallback and `safe-harness-credentials`; focused matrix is `22 passed in 9.31s`; unique real Windows Credential Manager target write/read/delete smoke and cleanup pass.
4. **Wheel distribution contract — complete locally.** After existing wheel asset verification, upload `safe-coding-agent-harness-wheel` with `if-no-files-found: error`; document Actions download/install and Windows secure-Key setup. Hosted artifact remains pending until the branch is pushed.
5. **Submission and evidence — in progress.** Fill `submission.jsonc`; update SPEC/README/PLAN/PROJECT_STATUS/DELIVERABLES/AGENT_LOG without editing student-owned `REFLECTION.md`; preserve the untracked course-source `通用要求.md`.
6. **Final gate — pending.** Run full pytest/demo/compileall/catalog/diff/history-secret scan and clean-wheel install; commit on an isolated final branch; push/PR; require hosted Tests and artifact, then merge and verify main/Pages.

Dependency order is 1 → 2 → 3 → 4 → 5 → 6. The named Superpowers runtime skill was not exposed in this final Codex tool session, so the task follows its TDD/review discipline directly and records that deviation instead of claiming a skill invocation.
