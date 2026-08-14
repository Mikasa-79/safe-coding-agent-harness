# Safe Coding Agent Harness：交付物索引

> 更新日期：2026-08-11
>
> 当前边界：0.3.0 WebUI 本地实现、打包/CI 配置和 Task 11 binding 本地验证已完成；whole-branch stage 1 acceptance evidence 已修复，stage 2/final review、branch finishing、PR、hosted CI 与 Pages 部署待后续

本目录集中保存课程要求、项目规格、实施过程、验证证据和最终总结。仓库根目录 `README.md` 是安装与使用入口；本索引区分“本地已验证产物”和“仍待远端/人工完成的交付项”。

## 1. 建议阅读顺序

1. [`../README.md`](../README.md)：0.3.0 项目简介、Public Demo pending 状态、Local WebUI、wheel 安装、安全边界和已知限制。
2. [`SPEC.md`](SPEC.md)：项目目标、范围、机制设计与验收标准。
3. [`PLAN.md`](PLAN.md)：WebUI Task 1–11、提交链、验证与剩余门禁。
4. [`PROJECT_STATUS.md`](PROJECT_STATUS.md)：当前本地状态、验证证据、deferred Minor 与待办。
5. [`AGENT_LOG.md`](AGENT_LOG.md)：subagent/TDD/review/commit/人工决定的过程记录。
6. [`SPEC_PROCESS.md`](SPEC_PROCESS.md)：SPEC 的形成、迭代与不同类型 Agent waiver 证据。
7. [`COLD_START_VALIDATION.md`](COLD_START_VALIDATION.md)：历史 0.2.0 安装冷启动与未满足的不同类型 Agent 规格冷启动。
8. [`HARDENING_SUMMARY.md`](HARDENING_SUMMARY.md)：0.2.0 工程强化历史基线。
9. [`REFLECTION.md`](REFLECTION.md)：学生本人负责的反思；Task 11 未修改其正文。

## 2. 正式文档

| 文件 | 作用 | 当前状态 |
| --- | --- | --- |
| `SPEC.md` | 定义问题、范围、非目标、机制和验收标准 | WebUI 规格已批准；不同类型 Agent 冷启动仍披露为未满足 |
| `PLAN.md` | 记录阶段、Task 状态、提交链和验证门禁 | Task 1–10 已批准；Task 11 文档与 binding 本地验证完成，待正式评审 |
| `AGENT_LOG.md` | 记录技能/角色、RED/GREEN、review、commit 与人工决定 | 已追加 Task 1–11 可追溯索引 |
| `SPEC_PROCESS.md` | 说明需求收敛、规格迭代与 waiver before/after | 已记录 exact cold-start prompt 与实际空结果字段 |
| `PROJECT_STATUS.md` | 提供当前进度、验证、限制和下一步 | 持续更新；远端项保持 pending |
| `COLD_START_VALIDATION.md` | 区分安装冷启动与不同类型 Agent 规格冷启动 | 0.2.0 安装通过；Claude Code 尝试未满足/已豁免 |
| `REFLECTION.md` | 学生反思 | 学生本人负责；Task 11 未修改正文 |

## 3. Open Design 证据

| 路径 | 内容 | 状态 |
| --- | --- | --- |
| `design/DESIGN.md` | 颜色、间距、字体、组件、focus 与 reduced-motion 合同 | Open Design 0.17.0 导出并获人工批准 |
| `design/webui-prototype.html` | 原生 WebUI 原型 | 已批准 |
| `design/webui-overview.png` 及响应式证据 | 1280/768/390 视觉基线 | 已检查并获人工批准 |
| `design/OPEN_DESIGN_PROCESS.md` | prompts、critique、provenance、人工交互与批准 | 已记录；技能 run ID 缺失处保持 user-reported 边界 |

## 4. WebUI 与交付产物

| 路径 | 交付内容 | 状态 |
| --- | --- | --- |
| `../src/safe_harness/web_assets/index.html` | DEMO/LOCAL 共用语义页面；提交 token 槽为空 | 已打包 |
| `../src/safe_harness/web_assets/styles.css` | 批准设计的响应式与无障碍样式 | 已打包 |
| `../src/safe_harness/web_assets/app.js` | DEMO 播放与 LOCAL API controller | 已打包；module-scope/retry 等 Minor 待 whole-branch review |
| `../src/safe_harness/web_assets/scenarios.json` | 五个确定性公共场景 | 已提交并受 canonical no-diff 检查保护 |
| `../src/safe_harness/web_events.py` | 浏览器事件白名单、脱敏、路径投影和长度限制 | Task 10 三轮修复后批准；两个 Minor 待复审分级 |
| `../src/safe_harness/web_runtime.py` / `web_sessions.py` | 本地真实/Scripted runtime 与单活动会话 | 已批准 |
| `../src/safe_harness/web_api.py` / `web_server.py` | token/Host/JSON/workspace 门禁、静态服务和 Web CLI | 已批准 |
| `../demos/build_web_scenarios.py` | 开发期 canonical catalog 生成器 | 需要 `.[dev]` 与 PATH `python`；运行时只读已提交 JSON |
| `../tests/test_web_*.py` | 取消、投影、场景、会话、runtime、API、server、assets、delivery、integration | 本地完整矩阵覆盖；fresh Task 11 结果见 PROJECT_STATUS |

## 5. 打包、CI 与部署配置

| 路径/产物 | 作用 | 证据边界 |
| --- | --- | --- |
| `../pyproject.toml` | version 0.3.0、`safe-harness`/`safe-harness-web`、Web package data | Task 9 本地批准 |
| `../.github/workflows/tests.yml` | pytest/demo/wheel 与四项 Web asset gate | 本地配置已审查；本分支 hosted run 未执行 |
| `../.github/workflows/pages.yml` | pytest/demo/catalog no-diff 后上传 shared assets 并部署 Pages | 本地配置已审查；deployment 未执行 |
| `../.gitlab-ci.yml` | `unit-test`，显式 Node/Chromium/sandbox，non-root pytest/demo | 本地配置已审查；GitLab hosted job 未执行 |
| 无当前 `dist/` wheel | `dist/` ignored、不跟踪；用户必须从已审查 HEAD 构建 | Task 11 的 51,965-byte、SHA-256 `FDB3F30F02C884AED76BEBB387AB4DE824DC8287A3B41889B4CBFC8E20CFE841` wheel 是已清理的临时 clean-smoke 证据产物：installed 0.3.0、Web help exit 0、installed index asset true、cleanup true。它不是当前文件、提交交付物或正式发布物 |

## 6. 公网地址与远端状态

- 预期 Pages URL：<https://mikasa-79.github.io/safe-coding-agent-harness/>。
- 状态：**expected/pending，未部署、未访问验证**。
- 本 Task 11 实施不 push、不创建/合并 PR、不触发 GitHub/GitLab hosted CI、不部署 Pages，也不访问该 URL。
- 只有人工授权的 push/PR/merge、branch/PR/merged-main CI 与 Pages deployment 全部产生证据后，才能把状态改为 deployed/verified。

## 7. 已知交付缺口与 whole-branch review 输入

- 不同类型 Agent 冷启动：Claude Code 2.1.92 未登录，未读规格、未提问、未产生 diff；user waiver 不等于 PASS。
- 凭据：`.env.local` 是 Git-ignored 明文开发来源，不满足操作系统安全存储要求。
- 分发：当前不交付 `dist/` artifact；从已审查 HEAD 本地构建后再安装。0.3.0 尚未发布到正式包索引。
- Task 6：policy/settings once-load、invalid-step no-load、scripted double-close、simultaneous multi-handle 的直接回归覆盖待分级。
- Task 7：唯一 token meta、HEAD `Content-Length` fidelity、`Content-Type` 参数严格解析待分级。
- Task 8：真正 module scope、catalog Retry、陈旧 connection-error card、外部终态关闭审批/恢复焦点待分级。
- Task 9：workflow wheel shell 子串匹配与一次性 Browser.close exit-13 波动待分级；README 版本 Minor 已在 Task 11 修正。
- Task 10：distinctive repair payload string 直接排除断言与 nested safe-URL 输出保真度待分级。
- Task 11 binding local verification：实施提交 `b2dba39` 后完整 pytest `284 passed in 92.00s`、demo/3.11.7 compileall/catalog PASS，clean wheel smoke PASS；2026-08-11 supplementary controller check 为 `284 passed in 80.18s` 与 demo PASS，不替代 binding run。正式 reviews 仍待进行。
- whole-branch stage 1 acceptance review 与证据修复已完成；stage 2/final review、branch finishing、PR handoff、remote verification 与学生最终 REFLECTION 仍未完成。

## 8. 课程要求原文

| 文件 | 内容 |
| --- | --- |
| [`AI4SE_Final_Project_A_Coding_Agent_Harness.md`](AI4SE_Final_Project_A_Coding_Agent_Harness.md) | A 路线：Coding Agent Harness 项目要求 |
| [`AI4SE_Final_Project_B_应用类项目.md`](AI4SE_Final_Project_B_应用类项目.md) | B 路线：应用类项目要求，仅供对照 |
| [`ADVANCED_LAB_PROJECT.md`](ADVANCED_LAB_PROJECT.md) | Advanced Lab 项目说明 |

API Key、`.env.local`、虚拟环境、缓存、`dist/`、审计日志和跨会话记忆都不属于 tracked 交付内容。
