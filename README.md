# Safe Coding Agent Harness

一个教学用途的 Coding Agent Harness。它自己实现 agent 主循环、工具分发、工作区围栏、危险命令治理、人工审批状态机，以及测试反馈闭环；真实 LLM 仅是可替换的决策提供者。

## 快速开始

```powershell
python -m venv .venv
.\.venv\bin\python.exe -m pip install -e ".[dev]"
.\.venv\bin\python.exe -m pytest
.\.venv\bin\python.exe demos\mechanism_demo.py
```

上述命令适用于本项目当前使用的 MSYS2 Python（虚拟环境解释器路径为 `.\.venv\bin\python.exe`）。如果你使用从 [python.org](https://www.python.org/) 安装的标准 Windows Python，请使用 `.\.venv\Scripts\python.exe`，或先运行 `.\.venv\Scripts\Activate.ps1` 再使用 `python -m pip`、`python -m pytest` 等命令。

### 冷启动验证

2026-08-04 已在全新 Git clone 和全新虚拟环境中验证上述 MSYS2 Python 流程。验证环境为 Windows PowerShell 与 Python 3.14.3；项目以 editable 模式安装后得到 `23 passed`，确定性机制演示输出 `PASS`，CLI `--help` 正常显示，并且全程不需要 `.env.local` 或 API Key。

完整命令、输出和本地产物检查见 [冷启动验证](docs/COLD_START_VALIDATION.md)。

所有课程交付文档统一收录在 [交付物索引](docs/DELIVERABLES.md)。当前阶段的完整范围与实现决策见 [SPEC](docs/SPEC.md) 和 [PLAN](docs/PLAN.md)；0.2.0 的增强内容、验证证据和剩余边界见 [工程增强总结](docs/HARDENING_SUMMARY.md)。

## Public Demo

已部署并验证的 GitHub Pages 地址：<https://mikasa-79.github.io/safe-coding-agent-harness/>。

PR #5 已合并并发布 WebUI 基线；PR #6 随后将确定性场景的用户可见任务、用途、事件说明和时间线标签改为中文。PR #6 合并提交 `9111e0a7` 的 GitHub `Tests` 与 `Pages` workflow 最终均通过，公网入口返回 HTTP 200、启用 HTTPS，并已直接验证返回中文场景目录和中文时间线标签。

公网页面只发布 `src/safe_harness/web_assets/` 中的静态文件并进入 DEMO MODE。它不运行后端、不接收 API Key、不调用 LLM、不执行工具，也不读取用户文件；五个预设场景来自已提交的确定性 `scenarios.json`。

## Local WebUI

从源码完成 editable 安装后，可在项目根目录启动只绑定 `127.0.0.1` 的本地 WebUI。MSYS2 Python 使用本仓库已验证的 `.venv\bin` 路径：

```powershell
.\.venv\bin\python.exe -m safe_harness.web_server --workspace . --policy config\policy.json --env-file .env.local --port 8765
```

标准 Windows Python 使用 `.venv\Scripts` 路径：

```powershell
.\.venv\Scripts\python.exe -m safe_harness.web_server --workspace . --policy config\policy.json --env-file .env.local --port 8765
```

随后在本机打开 `http://127.0.0.1:8765/`。服务没有 `--host` 参数，workspace 在启动时固定；同一进程只允许一个活动会话。

### WebUI CLI

安装 0.3.0 后也可直接使用 console command：

```powershell
safe-harness-web --workspace . --policy config\policy.json --env-file .env.local --port 8765
```

若虚拟环境未激活，MSYS2 Python 使用 `.\.venv\bin\safe-harness-web.exe`，标准 Windows Python 使用 `.\.venv\Scripts\safe-harness-web.exe`。

### DEMO MODE 与 LOCAL LIVE MODE

| 模式 | 数据与执行边界 | 可用能力 |
| --- | --- | --- |
| DEMO MODE | 浏览器读取静态 `scenarios.json`；无后端、Key、LLM、工具或用户文件访问 | 五个确定性场景的播放、暂停、单步、重启、审批分支和 audit 导出 |
| LOCAL LIVE MODE | 浏览器连接本机 `127.0.0.1` 服务；服务直接调用 `AgentHarness` | Scripted Mock 或真实 LLM 会话、一次性人工审批、事件游标、audit 导出和步骤边界协作式取消 |

### 安全配置状态

本地服务使用进程内随机能力令牌：令牌只注入本地 HTML 响应并通过 `X-Safe-Harness-Token` 请求头发送，不进入 URL、浏览器存储、日志或 JSON 配置响应。Host、Origin、JSON 类型/大小、静态文件白名单、固定 workspace 和单活动会话均由服务端校验。

在目标平台 Windows 上，真实 LLM 的 API Key 默认通过隐藏输入写入 **Windows Credential Manager**；状态检查只回答“已配置/未配置”，更新会覆盖旧值，清除不会回显旧值。`.env.local` 只保存非秘密的 endpoint 与模型名。浏览器只能获知“是否已配置”的布尔值，不会获得 Key、endpoint 或绝对 workspace 路径。

为兼容自动化环境，进程环境变量和旧式 `.env.local` Key 仍具有更高优先级，但二者都属于明文兼容来源：进程环境可能被同权限进程读取，`.env.local` 也可被本机用户读取。正常 Windows 使用流程应保持 `OPENAI_API_KEY=` 为空并使用 Credential Manager；不要把 Key 写入命令参数、提交、截图或聊天。

## 从 0.3.0 wheel 安装

每次 GitHub `Tests` workflow 在完整 pytest 和机制演示通过后都会构建、检查并上传名为 `safe-coding-agent-harness-wheel` 的 wheel artifact。进入仓库的 **Actions → 最新成功 Tests → Artifacts** 即可下载，解压后安装：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-deps .\safe_coding_agent_harness-0.3.0-py3-none-any.whl
.\.venv\Scripts\safe-harness.exe --version
.\.venv\Scripts\safe-harness-web.exe --help
```

也可以从已审查的 HEAD 在源码树中构建同一 wheel。`dist/` 已被忽略，不属于 Git 提交内容：

```powershell
python -m pip wheel . --no-deps --wheel-dir dist
```

标准 Windows Python：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-deps .\dist\safe_coding_agent_harness-0.3.0-py3-none-any.whl
.\.venv\Scripts\safe-harness.exe --version
.\.venv\Scripts\safe-harness-web.exe --help
```

本仓库当前使用的 MSYS2 Python：

```powershell
python -m venv .venv
.\.venv\bin\python.exe -m pip install --no-deps .\dist\safe_coding_agent_harness-0.3.0-py3-none-any.whl
.\.venv\bin\safe-harness.exe --version
.\.venv\bin\safe-harness-web.exe --help
```

CI artifact 是当前选定的包分发渠道，并非 PyPI 包索引发布；下载 artifact 需要进入对应 GitHub Actions 运行。Task 11 的历史 clean-smoke wheel 已清理，不是当前 `dist/` 文件。正式 PyPI 发布仍可作为后续增强，但不再是当前分发链的前提。

## 本地模型配置

复制 `.env.local.example` 为 `.env.local`，填写服务商 endpoint 与模型名，但保持 `OPENAI_API_KEY=` 为空。然后通过隐藏输入把 Key 保存到 Windows Credential Manager：

```powershell
Copy-Item .env.local.example .env.local
.\.venv\bin\python.exe -m safe_harness.credential_cli set
.\.venv\bin\python.exe -m safe_harness.credential_cli status
```

标准 Windows Python 将 `bin` 替换为 `Scripts`。安装 wheel 并激活虚拟环境后，也可以使用：

```powershell
safe-harness-credentials set
safe-harness-credentials status
safe-harness-credentials clear
```

`set` 使用隐藏输入，可用于首次录入或覆盖更新；`status` 不回显 Key；`clear` 删除安全存储中的 Key。真实模式缺少 Key 时会提示运行 `safe-harness-credentials set`。当前安全后端的目标平台是 Windows；Linux/macOS 用户需要使用受控环境变量兼容来源，或后续接入各自的 Secret Service/Keychain。

`OpenAICompatibleLLM` 使用 OpenAI 兼容的 `/v1/chat/completions` 接口，并强制模型返回经过校验的 JSON 动作；即使模型返回格式错误或危险动作，后续解析器与治理层也会拒绝或反馈，而不会直接执行。

当前模型配置示例：

```env
LLM_MODEL=deepseek-v4-pro
```

## 运行真实模型

完成本地配置后，在项目根目录运行：

```powershell
.\.venv\bin\python.exe -m safe_harness.cli "运行测试，并在允许范围内修复失败。" --workspace . --max-steps 5
```

安装完成后也会提供 `safe-harness` 命令入口；可运行 `safe-harness --version` 检查当前版本。当前版本为 `0.3.0`。如果虚拟环境未激活，仍可继续使用上面的 `python -m safe_harness.cli` 形式。

若模型提出非白名单命令，CLI 会明确询问是否批准；输入 `y` 或 `yes` 才会执行，其他输入会拒绝该动作。

## 直观看见 Harness

为 CLI 添加 `--show-events` 后，Harness 会在运行过程中实时展示每一层，而不是只显示最终结果：

```powershell
.\.venv\bin\python.exe -m safe_harness.cli "读取 README.md 后结束" --workspace . --show-events
```

输出格式示例：

```text
[TRACE abc123] Harness run started
[MEMORY abc123] enabled=on; relevant=1
[STEP 1 abc123] LLM -> run_tests
[GUARD abc123] run_tests -> ALLOW
[FEEDBACK abc123] run_tests -> FAIL; exit_code=1
[STEP 2 abc123] LLM -> read_file; target=src/app.py
[GUARD abc123] read_file -> ALLOW
[FEEDBACK abc123] read_file -> PASS
[STOP abc123] completed
```

无需 API Key 的完整可视化演示：

```powershell
.\.venv\bin\python.exe demos\mechanism_demo.py
```

Trace 只显示动作类型、目标、治理决定和结果摘要；写入内容、文件正文和原始工具 `data` 不会显示，常见凭据形态会被脱敏。

## 无副作用预演

想先检查模型会提出哪些动作、治理层会给出什么结论，而不真正执行工具时，使用 `--dry-run`：

```powershell
.\.venv\bin\python.exe -m safe_harness.cli "检查项目并提出修复" --workspace . --show-events --dry-run
```

预演仍会调用已配置的真实 LLM，也会执行 `allow / ask / deny` 判断，但不会读写工具目标、运行测试或命令、进入人工审批，也不会保存跨会话记忆。终端通过 `[DRYRUN]` 标记被跳过的动作；只有显式同时启用 `--audit-log` 时才会保留安全审计事件。

## JSONL 审计日志

需要在运行结束后保留安全事件记录时，增加 `--audit-log`：

```powershell
.\.venv\bin\python.exe -m safe_harness.cli "运行测试并根据反馈修复问题" --workspace demo_workspace --show-events --audit-log
```

日志会追加到该 workspace 的 `.safe-harness/audit.jsonl`。每行都是一个独立 JSON 对象，例如：

```json
{"version": 1, "recorded_at": "2026-08-05T00:00:00Z", "trace_id": "abc123", "event": "governance", "step": 1, "action": "run_tests", "decision": "allow"}
```

审计记录只保留事件类型、步骤、动作、治理决定、结果摘要及有限状态字段。文件正文、原始工具 `data`、完整 stdout/stderr 不会落盘，常见凭据会脱敏，文本字段最多保存 500 个字符。多次运行会追加到同一文件，并可通过 trace ID 分组查看；活跃文件达到 2 MB 前会轮转，最多保留两个备份。审计写入失败会成为 `observer_error`，不会中断 Harness。

`.safe-harness/` 已被 Git 忽略，因此审计日志和跨会话记忆都不会误提交。

Agent 查看目录时使用跨平台结构化动作：

```json
{"kind": "list_files", "arguments": {"path": "."}}
```

该工具由 Python `pathlib` 实现，不依赖 Windows/Linux 的 `dir`、`Get-ChildItem` 或 `ls`。返回值包含文件名与 `file`/`directory` 类型，最多 200 项，并隐藏策略中声明的秘密文件。如果模型仍请求不存在的命令或命令运行超时，Harness 会产生失败反馈供下一轮修正，不会因 `FileNotFoundError` 或超时而崩溃。

## 跨会话记忆

CLI 默认将筛选后的运行摘要保存到当前 workspace 的 `.safe-harness/memory.jsonl`。新任务只会检索最多三条与当前任务关键词相关的记录，并把它们作为 `relevant_memories` 注入模型上下文；文件超过 1000 条时只原子保留最新记录。记忆不会保存文件正文、stdout、stderr 或工具结果中的原始 `data`，常见 API Key、token、password、secret 和 Bearer 凭据会被脱敏。

`.safe-harness/` 已被 Git 忽略。若某次运行不希望读取或保存跨会话记忆，可使用：

```powershell
.\.venv\bin\python.exe -m safe_harness.cli "任务内容" --workspace . --no-memory
```

## 治理策略

[`config/policy.json`](config/policy.json) 是每次运行的声明式权限策略：它以 `version: 1` 声明契约版本，并定义最大轮数、可写目录、命令白名单、秘密文件名，以及拒绝命令的正则规则。未知、缺失或拼错字段会直接导致加载失败，避免静默使用错误配置。CLI 默认读取该文件；可用 `--policy <路径>` 选择另一份策略，或用 `--max-steps <数字>` 临时覆盖轮数。无论策略如何配置，workspace 路径围栏仍由代码强制执行。

## GitHub Pages 架构

GitHub Pages 和本地服务复用同一套原生 HTML/CSS/JavaScript 资源，不引入 npm、前端框架、外部 CDN 或构建步骤。`.github/workflows/pages.yml` 在 Python 3.11 上运行完整 pytest、机制演示、确定性场景重生成与无漂移检查，再把 `src/safe_harness/web_assets` 作为静态 Pages artifact 上传。提交的 `index.html` token 槽保持空值，因此静态站点只能进入 DEMO MODE；本地服务才会在响应副本中注入一次性进程令牌。

Pages workflow 已在 GitHub hosted runner 通过并部署公网 Demo；`.gitlab-ci.yml` 的 `unit-test` job 仅完成本地配置审查，尚无 GitLab hosted 成功记录。

## 持续集成

`.github/workflows/tests.yml` 会在每次 push、pull request 和手动触发时使用 Python 3.11：

```text
安装项目与开发依赖
→ 运行全部离线 pytest
→ 运行确定性机制演示
→ 构建并检查 wheel 中的 Web assets
→ 上传 safe-coding-agent-harness-wheel artifact
```

CI 不加载 `.env.local`，不需要 API Key，也不会调用真实 LLM 或付费接口。当前 `main` 提交 `9584207` 的 GitHub Tests run `31780705175` 与 Pages run `31780705172` 已通过；最终合规提交 `c01c1f8` 的 branch/PR Tests run `31789808709`、`31789857328` 也均通过并上传 wheel artifact。GitLab hosted `unit-test` 仍无远程运行证据。

## 已知限制

- Task 1–11、whole-branch 两阶段复审、路径/清理修复、PR/Pages 交付均已有可追溯证据；最终合规补强的 hosted wheel artifact 仍需等待本分支 CI。
- 不同类型 Agent 规格冷启动未通过：Claude Code 2.1.92 因未登录而没有读取规格、提问或产生 diff；用户明确豁免了门禁，但课程过程项仍未满足。
- Pages URL、GitHub hosted workflow、PR 与 merged-main CI 已验证；GitLab hosted `unit-test` 和正式 PyPI 发布没有远程证据。
- Windows Credential Manager 是当前唯一正式安全后端；Linux Secret Service 与 macOS Keychain 未实现。明文环境变量/`.env.local` Key 只保留兼容性，不是等价安全存储。
- 取消只在 Harness 步骤边界协作式生效，不强杀正在进行的 LLM 请求或工具进程；同一服务进程只允许一个活动会话。
- `scenarios.json` 的开发期重生成需要安装 `.[dev]`，并要求 `PATH` 中存在场景使用的 `python` 命令；运行时和公网交付只消费已提交 JSON。
- 已接受的工程限制包括协作式取消不强杀当前步骤、浏览器启动偶发波动、部分 HTTP/前端边界缺少直接回归，以及嵌套 safe URL 的输出保真度；详见 `docs/PROJECT_STATUS.md`。
- `docs/REFLECTION.md` 保持学生本人负责，本次 WebUI 文档任务没有修改其正文。

## 目录结构

```text
src/safe_harness/
  agent.py, governance.py, tools.py       Harness 内核、治理和工具
  credentials.py, credential_cli.py      Windows 安全凭据与隐藏输入 CLI
  web_events.py                           有界、脱敏的浏览器事件投影
  web_runtime.py, web_sessions.py         本地 runtime 与单活动会话状态机
  web_api.py, web_server.py               鉴权回环 API 与 safe-harness-web CLI
  web_assets/                             Pages/LOCAL 共用的 HTML、CSS、JS、场景 JSON
demos/
  mechanism_demo.py                       无 Key 的确定性机制演示
  build_web_scenarios.py                  开发期场景目录生成器
tests/                                    离线单元、浏览器、交付与端到端测试
.github/workflows/tests.yml               GitHub 测试与 wheel 资产检查
.github/workflows/pages.yml               Pages 测试、构建与部署配置
.gitlab-ci.yml                            课程要求的 unit-test job 配置
submission.jsonc                          课程仓库与部署提交元数据
docs/design/                              Open Design 合同、原型、截图与过程证据
docs/                                     SPEC、PLAN、日志、状态与交付索引
```
